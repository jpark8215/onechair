from fastapi import APIRouter, Request, HTTPException, status, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.services.stripe import stripe_service
from app.models.appointment import Appointment
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.models.webhook_log import WebhookLog
from app.services.google_calendar import google_calendar_service
from datetime import datetime, timedelta
from app.core.security import decrypt_token

router = APIRouter()


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Handle Stripe webhook events for payment confirmations.
    """
    payload = await request.body()
    signature_header = request.headers.get("stripe-signature")
    
    if not signature_header:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing stripe-signature header"
        )
    
    # Verify webhook signature
    try:
        event = stripe_service.verify_webhook_signature(
            payload,
            signature_header,
            settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid webhook signature: {e}"
        )
    
    # Check idempotency - prevent duplicate processing
    event_id = event.get("id")
    if event_id:
        existing_log = db.query(WebhookLog).filter(
            WebhookLog.webhook_type == "stripe",
            WebhookLog.webhook_id == event_id
        ).first()
        
        if existing_log:
            # Already processed, return success
            return {"status": "success", "message": "Webhook already processed"}
        
        # Log the webhook for idempotency
        webhook_log = WebhookLog(
            webhook_type="stripe",
            webhook_id=event_id,
            processed="processing"
        )
        db.add(webhook_log)
        db.commit()
    
    # Handle the event
    try:
        if event["type"] == "checkout.session.completed":
            await handle_checkout_session_completed(event["data"]["object"], db)
        
        # Mark as processed
        if event_id:
            webhook_log.processed = "completed"
            db.commit()
    except Exception as e:
        # Mark as failed
        if event_id:
            webhook_log.processed = "failed"
            webhook_log.error_message = str(e)
            db.commit()
        raise
    
    return {"status": "success"}


async def handle_checkout_session_completed(session: dict, db: Session):
    """
    Handle successful checkout session completion.
    Creates appointment and calendar event.
    """
    metadata = session.get("metadata", {})
    conversation_id = metadata.get("conversation_id")
    
    if not conversation_id:
        return
    
    # Get conversation
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()
    
    if not conversation:
        return
    
    # Get stylist
    stylist = db.query(Stylist).filter(
        Stylist.id == conversation.stylist_id
    ).first()
    
    if not stylist:
        return
    
    # Extract collected data
    collected = conversation.collected
    
    # Parse datetime
    start_time = None
    end_time = None
    if "start_time" in collected:
        try:
            start_time = datetime.fromisoformat(collected["start_time"])
        except:
            pass
    if "end_time" in collected:
        try:
            end_time = datetime.fromisoformat(collected["end_time"])
        except:
            pass
    
    # Create appointment
    # For now, create a default "custom" service if it doesn't exist
    from app.models.service import Service
    service_name = collected.get("service", "Service")
    
    # Try to find existing service by name for this stylist
    service = db.query(Service).filter(
        Service.stylist_id == stylist.id,
        Service.name == service_name
    ).first()
    
    # If not found, create a default custom service
    if not service:
        service = Service(
            stylist_id=stylist.id,
            name=service_name,
            description="Custom service from conversation",
            duration_minutes=60,
            price_cents=int(session.get("amount_total", 2000))
        )
        db.add(service)
        db.commit()
        db.refresh(service)
    
    appointment = Appointment(
        stylist_id=stylist.id,
        conversation_id=conversation.id,
        client_name=collected.get("client_name", "Unknown"),
        client_phone=conversation.customer_phone,
        client_location=collected.get("zip_code"),
        client_distance_miles=collected.get("distance_miles"),
        service_id=service.id,
        service_description=service.description,
        start_time=start_time or datetime.utcnow(),
        end_time=end_time or (datetime.utcnow() + timedelta(hours=1)),
        status="confirmed",
        deposit_amount=session.get("amount_total", 0) / 100,
        deposit_status="paid",
        deposit_method="stripe",
        stripe_payment_intent=session.get("payment_intent"),
        stripe_checkout_session=session.get("id")
    )
    
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    
    # Create calendar event if connected
    if stylist.google_refresh_token and start_time and end_time:
        try:
            if not stylist.google_calendar_id:
                print(f"Calendar ID not set for stylist {stylist.id}, skipping calendar event creation")
            else:
                access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                calendar_event = await google_calendar_service.create_calendar_event(
                    access_token=access_token,
                    calendar_id=stylist.google_calendar_id,
                    summary=f"{collected.get('service', 'Appointment')} - {collected.get('client_name', 'Client')}",
                    description=f"Appointment for {collected.get('client_name', 'Client')}\nPhone: {conversation.customer_phone}",
                    start_time=start_time,
                    end_time=end_time,
                    attendee_email=None
                )
                
                # Update appointment with Google event ID
                appointment.google_event_id = calendar_event.get("id")
                db.commit()
        except Exception as e:
            print(f"Failed to create calendar event: {e}")
    
    # Update conversation state
    conversation.state = "BOOKED"
    db.commit()


