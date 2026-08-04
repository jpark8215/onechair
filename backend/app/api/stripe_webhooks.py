from fastapi import APIRouter, Request, HTTPException, status, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.services import stripe_service, google_calendar_service, resend_service
from app.models.appointment import Appointment
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.models.webhook_log import WebhookLog
from datetime import datetime, timedelta

router = APIRouter()


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    signature_header = request.headers.get("stripe-signature")

    if not signature_header:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing stripe-signature header")

    try:
        event = stripe_service.verify_webhook_signature(payload, signature_header, settings.STRIPE_WEBHOOK_SECRET)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid webhook signature: {e}")

    event_id = event.get("id")
    webhook_log = None
    if event_id:
        if db.query(WebhookLog).filter(WebhookLog.webhook_type == "stripe", WebhookLog.webhook_id == event_id).first():
            return {"status": "success", "message": "Already processed"}
        webhook_log = WebhookLog(webhook_type="stripe", webhook_id=event_id, processed="processing")
        db.add(webhook_log)
        db.commit()

    try:
        if event["type"] == "checkout.session.completed":
            await _handle_checkout_completed(event["data"]["object"], db)
        if webhook_log:
            webhook_log.processed = "completed"
            db.commit()
    except Exception as e:
        if webhook_log:
            webhook_log.processed = "failed"
            webhook_log.error_message = str(e)
            db.commit()
        raise

    return {"status": "success"}


async def _handle_checkout_completed(session: dict, db: Session):
    conversation_id = session.get("metadata", {}).get("conversation_id")
    if not conversation_id:
        return

    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return

    stylist = db.query(Stylist).filter(Stylist.id == conversation.stylist_id).first()
    if not stylist:
        return

    collected = conversation.collected
    start_time = None
    end_time = None
    if "start_time" in collected:
        try:
            start_time = datetime.fromisoformat(collected["start_time"])
        except Exception:
            pass
    if "end_time" in collected:
        try:
            end_time = datetime.fromisoformat(collected["end_time"])
        except Exception:
            pass

    # Resolve or create service record
    from app.models.service import Service
    service_name = collected.get("service", "Service")
    service = db.query(Service).filter(
        Service.stylist_id == stylist.id, Service.name == service_name
    ).first()
    if not service:
        service = Service(
            stylist_id=stylist.id,
            name=service_name,
            description="Booked via chat",
            duration_minutes=collected.get("service_duration_minutes", 60),
            price_cents=int(session.get("amount_total", 2000)),
        )
        db.add(service)
        db.commit()
        db.refresh(service)

    appointment = Appointment(
        stylist_id=stylist.id,
        conversation_id=conversation.id,
        client_name=collected.get("client_name", "Unknown"),
        client_phone=collected.get("client_phone", ""),
        service_name=service_name,
        service_description=service.description if service.description else f"{service_name} ({service.duration_minutes} min)",
        start_time=start_time or datetime.now(timezone.utc),
        end_time=end_time or (datetime.now(timezone.utc) + timedelta(hours=1)),
        status="confirmed",
        deposit_amount=session.get("amount_total", 0) / 100,
        deposit_status="paid",
        deposit_method="stripe",
        stripe_payment_intent=session.get("payment_intent"),
        stripe_checkout_session=session.get("id"),
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    # Google Calendar event
    if stylist.google_refresh_token and stylist.google_calendar_id and start_time and end_time:
        try:
            access_token = await google_calendar_service.get_valid_access_token(stylist, db)
            cal_event = await google_calendar_service.create_calendar_event(
                access_token=access_token,
                calendar_id=stylist.google_calendar_id,
                summary=f"{service_name} — {collected.get('client_name', 'Client')}",
                description=(
                    f"Client: {collected.get('client_name', '')}\n"
                    f"Phone: {collected.get('client_phone', '')}\n"
                    f"Email: {collected.get('client_email', '')}"
                ),
                start_time=start_time,
                end_time=end_time,
                attendee_email=collected.get("client_email"),
            )
            appointment.google_event_id = cal_event.get("id")
            db.commit()
        except Exception as e:
            print(f"Calendar event failed: {e}")

    # Email notifications
    client_email = collected.get("client_email", "")
    start_str = start_time.strftime("%A, %b %d at %-I:%M %p") if start_time else collected.get("requested_datetime", "TBD")

    if client_email:
        await resend_service.send_email(
            to=client_email,
            subject=f"Confirmed: {service_name} with {stylist.name}",
            html=resend_service.booking_confirmation_html(
                client_name=collected.get("client_name", ""),
                service=service_name,
                stylist_name=stylist.name,
                start_time=start_str,
                deposit_amount=appointment.deposit_amount or 0,
            ),
        )

    await resend_service.send_email(
        to=stylist.email,
        subject=f"New booking: {service_name} — {collected.get('client_name', 'Client')}",
        html=resend_service.new_booking_alert_html(
            client_name=collected.get("client_name", ""),
            client_email=client_email,
            client_phone=collected.get("client_phone", ""),
            service=service_name,
            start_time=start_str,
        ),
    )

    conversation.state = "BOOKED"
    db.commit()
