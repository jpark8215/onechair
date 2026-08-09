from fastapi import APIRouter, Request, HTTPException, status, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.services import stripe_service, google_calendar_service, resend_service
from app.models.appointment import Appointment
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.models.webhook_log import WebhookLog
from datetime import datetime, timedelta, timezone
import logging
import re
from dateutil import parser
from dateutil.relativedelta import relativedelta

logger = logging.getLogger(__name__)

router = APIRouter()


def parse_natural_language_time(time_str: str, stylist_timezone: str = None) -> tuple[datetime, datetime]:
    """
    Parse natural language time expressions like "sunday 2pm", "tomorrow at 3pm", etc.
    Returns (start_time, end_time) as datetime objects in UTC.
    Uses stylist's timezone for parsing if provided.
    """
    try:
        import pytz
        
        # Use stylist's timezone if provided, otherwise UTC
        tz = pytz.timezone(stylist_timezone) if stylist_timezone else timezone.utc
        now_actual = datetime.now(tz)
        now = now_actual.replace(minute=0, second=0, microsecond=0)
        
        # Try using dateutil parser first
        try:
            parsed_time = parser.parse(time_str, fuzzy=True, default=now)
            if parsed_time.tzinfo is None:
                parsed_time = tz.localize(parsed_time)
            
            # If the parsed time is today and has already passed, schedule for next week
            if parsed_time.date() == now_actual.date() and parsed_time < now_actual:
                parsed_time = parsed_time + timedelta(days=7)
            
            end_time = parsed_time + timedelta(hours=1)  # Default 1 hour duration
            # Convert to UTC for storage
            start_time_utc = parsed_time.astimezone(timezone.utc)
            end_time_utc = end_time.astimezone(timezone.utc)
            return start_time_utc, end_time_utc
        except Exception as e:
            logger.debug(f"dateutil parser failed: {e}")
        
        # Fallback to simple pattern matching
        time_str_lower = time_str.lower().strip()
        
        # Common time patterns
        time_patterns = {
            r'(\d+)\s*am': lambda m: int(m.group(1)),
            r'(\d+)\s*pm': lambda m: int(m.group(1)) + 12,
            r'(\d+):(\d+)\s*am': lambda m: int(m.group(1)) + int(m.group(2))/60,
            r'(\d+):(\d+)\s*pm': lambda m: int(m.group(1)) + 12 + int(m.group(2))/60,
        }
        
        # Extract hour
        hour = None
        for pattern, extractor in time_patterns.items():
            match = re.search(pattern, time_str_lower)
            if match:
                hour = extractor(match)
                break
        
        if hour is None:
            hour = 10  # Default to 10am if no time specified
        
        # Extract day
        day_offset = 0
        if 'today' in time_str_lower:
            day_offset = 0
        elif 'tomorrow' in time_str_lower:
            day_offset = 1
        elif 'monday' in time_str_lower:
            day_offset = (0 - now.weekday()) % 7
        elif 'tuesday' in time_str_lower:
            day_offset = (1 - now.weekday()) % 7
        elif 'wednesday' in time_str_lower:
            day_offset = (2 - now.weekday()) % 7
        elif 'thursday' in time_str_lower:
            day_offset = (3 - now.weekday()) % 7
        elif 'friday' in time_str_lower:
            day_offset = (4 - now.weekday()) % 7
        elif 'saturday' in time_str_lower:
            day_offset = (5 - now.weekday()) % 7
        elif 'sunday' in time_str_lower:
            day_offset = (6 - now.weekday()) % 7
        
        # If it's Sunday today and they said "sunday", assume next Sunday
        if day_offset == 0 and 'sunday' in time_str_lower and now.weekday() == 6:
            day_offset = 7
        
        # Calculate start time in stylist's timezone
        # First get today's date at midnight in stylist's timezone
        today_midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        # Add day offset and hour
        start_time = today_midnight + timedelta(days=day_offset, hours=hour)
        
        # If the requested time is today and has already passed, schedule for next week
        if day_offset == 0 and start_time < now_actual:
            start_time = start_time + timedelta(days=7)
        
        # Default 1 hour duration
        end_time = start_time + timedelta(hours=1)
        
        # Convert to UTC for storage
        start_time_utc = start_time.astimezone(timezone.utc)
        end_time_utc = end_time.astimezone(timezone.utc)
        
        return start_time_utc, end_time_utc
        
    except Exception as e:
        logger.error(f"Failed to parse time string '{time_str}': {e}")
        # Fallback to tomorrow at 10am in stylist's timezone
        import pytz
        tz = pytz.timezone(stylist_timezone) if stylist_timezone else timezone.utc
        now = datetime.now(tz)
        start_time = now + timedelta(days=1)
        start_time = start_time.replace(hour=10, minute=0, second=0, microsecond=0)
        end_time = start_time + timedelta(hours=1)
        start_time_utc = start_time.astimezone(timezone.utc)
        end_time_utc = end_time.astimezone(timezone.utc)
        return start_time_utc, end_time_utc


@router.get("/webhooks/stripe/test")
async def test_webhook():
    """Test endpoint to verify webhook route is accessible"""
    return {"status": "webhook endpoint is accessible", "message": "Stripe webhooks are working"}


@router.post("/webhooks/stripe/manual-trigger")
async def manual_webhook_trigger(
    conversation_id: str,
    db: Session = Depends(get_db)
):
    """
    Manual trigger for testing webhook processing without actual Stripe webhooks.
    Call this endpoint after completing a test payment to simulate the webhook.
    """
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    stylist = db.query(Stylist).filter(Stylist.id == conversation.stylist_id).first()
    if not stylist:
        raise HTTPException(status_code=404, detail="Stylist not found")

    # Simulate a completed session object
    session = {
        "id": f"test_session_{conversation_id}",
        "payment_intent": f"test_pi_{conversation_id}",
        "amount_total": stylist.default_deposit_amount,
        "metadata": {"conversation_id": conversation_id}
    }

    try:
        await _handle_checkout_completed(session, db)
        return {"status": "success", "message": "Appointment created manually"}
    except Exception as e:
        logger.error(f"Manual webhook trigger failed: {e}")
        raise HTTPException(status_code=500, detail=f"Manual trigger failed: {str(e)}")


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    signature_header = request.headers.get("stripe-signature")

    logger.info(f"Webhook received: signature present: {bool(signature_header)}, payload size: {len(payload)}")

    # For local development, skip signature verification if not set
    if settings.STRIPE_WEBHOOK_SECRET and signature_header:
        try:
            event = stripe_service.verify_webhook_signature(payload, signature_header, settings.STRIPE_WEBHOOK_SECRET)
            logger.info(f"Webhook verified: event type={event.get('type')}, event id={event.get('id')}")
        except ValueError as e:
            logger.error(f"Webhook signature verification failed: {e}")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid webhook signature: {e}")
    else:
        logger.warning("Skipping signature verification (no secret or signature)")
        # Parse the payload directly for local development
        import json
        try:
            event = json.loads(payload.decode('utf-8'))
            logger.info(f"Parsed event without verification: event type={event.get('type')}")
        except Exception as e:
            logger.error(f"Failed to parse webhook payload: {e}")
            raise HTTPException(status_code=400, detail="Invalid payload")

    event_id = event.get("id")
    webhook_log = None
    if event_id:
        if db.query(WebhookLog).filter(WebhookLog.webhook_type == "stripe", WebhookLog.webhook_id == event_id).first():
            logger.info(f"Webhook {event_id} already processed, skipping")
            return {"status": "success", "message": "Already processed"}
        webhook_log = WebhookLog(webhook_type="stripe", webhook_id=event_id, processed="processing")
        db.add(webhook_log)
        db.commit()

    try:
        event_type = event.get("type", "unknown")
        logger.info(f"Received webhook event: {event_type}")
        
        if event_type == "checkout.session.completed":
            logger.info("Processing checkout.session.completed event")
            await _handle_checkout_completed(event["data"]["object"], db)
            logger.info("checkout.session.completed processed successfully")
        else:
            logger.info(f"Ignoring event type: {event_type}")
        if webhook_log:
            webhook_log.processed = "completed"
            db.commit()
    except Exception as e:
        import traceback
        logger.error(f"Webhook processing error: {e}")
        logger.error(traceback.format_exc())
        if webhook_log:
            webhook_log.processed = "failed"
            webhook_log.error_message = str(e)
            db.commit()
        raise

    return {"status": "success"}


async def _handle_checkout_completed(session: dict, db: Session):
    conversation_id = session.get("metadata", {}).get("conversation_id")
    if not conversation_id:
        logger.warning("No conversation_id in session metadata")
        return

    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        logger.warning(f"Conversation {conversation_id} not found")
        return

    stylist = db.query(Stylist).filter(Stylist.id == conversation.stylist_id).first()
    if not stylist:
        logger.warning(f"Stylist not found for conversation {conversation_id}")
        return

    collected = conversation.collected
    logger.info(f"Conversation collected data: {collected}")
    
    # Get service duration
    duration_minutes = collected.get("service_duration_minutes", 60)
    
    # Parse start/end times from natural language
    start_time = None
    end_time = None
    
    # Try to get time from various possible fields
    time_input = collected.get("requested_datetime") or collected.get("time") or collected.get("appointment_time")
    if time_input:
        try:
            start_time, end_time = parse_natural_language_time(time_input, stylist.timezone, duration_minutes)
        except Exception as e:
            logger.error(f"Failed to parse time '{time_input}': {e}")
    
    # Fallback to ISO format if available
    if not start_time and "start_time" in collected:
        try:
            start_time = datetime.fromisoformat(collected["start_time"])
            if start_time.tzinfo is None:
                start_time = start_time.replace(tzinfo=timezone.utc)
        except Exception as e:
            logger.error(f"Failed to parse start_time: {e}")
    
    if not end_time and "end_time" in collected:
        try:
            end_time = datetime.fromisoformat(collected["end_time"])
            if end_time.tzinfo is None:
                end_time = end_time.replace(tzinfo=timezone.utc)
        except Exception as e:
            logger.error(f"Failed to parse end_time: {e}")
    
    # Final fallback: tomorrow at 10am in stylist's timezone
    if not start_time:
        import pytz
        tz = pytz.timezone(stylist.timezone) if stylist.timezone else timezone.utc
        now = datetime.now(tz)
        # Get tomorrow at midnight, then add 10 hours
        tomorrow_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        start_time = tomorrow_midnight + timedelta(hours=10)
        end_time = start_time + timedelta(minutes=duration_minutes)
        # Convert to UTC for storage
        start_time = start_time.astimezone(timezone.utc)
        end_time = end_time.astimezone(timezone.utc)
        logger.warning(f"No valid time found, using default: {start_time} - {end_time}")
    
    # Check availability if calendar is connected
    is_available = True
    conflict_reason = None
    if stylist.google_refresh_token and stylist.google_calendar_id and start_time and end_time:
        try:
            access_token = await google_calendar_service.get_valid_access_token(stylist, db)
            is_available = await google_calendar_service.check_availability(
                access_token=access_token,
                calendar_id=stylist.google_calendar_id,
                start_time=start_time,
                end_time=end_time,
            )
            if not is_available:
                conflict_reason = "Time slot conflict with existing calendar event"
                logger.warning(f"Time slot {start_time} - {end_time} is no longer available")
        except Exception as e:
            logger.error(f"Availability check failed: {e}")
            # If check fails, proceed cautiously but flag for review
            conflict_reason = "Availability check failed - manual review required"
            is_available = False
    else:
        logger.info("Skipping availability check: calendar not connected or times missing")
        # If no calendar connected, we can't check availability, so assume available
        # but note this in case of issues
        is_available = True
    
    # Resolve or create service record
    from app.models.service import Service
    service_name = collected.get("service", "Service")
    service = db.query(Service).filter(
        Service.stylist_id == stylist.id, Service.name == service_name
    ).first()
    if not service:
        try:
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
        except Exception as e:
            logger.error(f"Failed to create service: {e}")
            service = None

    # Create appointment
    try:
        # Ensure we have valid times before creating appointment
        if not start_time or not end_time:
            logger.error(f"Missing times, using current time as fallback")
            start_time = datetime.now(timezone.utc)
            end_time = start_time + timedelta(minutes=duration_minutes)
            
        appointment = Appointment(
            stylist_id=stylist.id,
            conversation_id=conversation.id,
            client_name=collected.get("client_name", "Unknown"),
            client_phone=collected.get("client_phone", ""),
            service_name=service_name,
            service_description=service.description if service else f"{service_name} (60 min)",
            start_time=start_time,
            end_time=end_time,
            status="confirmed" if is_available else "conflict",
            conflict_reason=conflict_reason,
            deposit_amount=session.get("amount_total", 0) / 100,
            deposit_status="paid",
            deposit_method="stripe",
            stripe_payment_intent=session.get("payment_intent"),
            stripe_checkout_session=session.get("id"),
        )
        db.add(appointment)
        db.commit()
        db.refresh(appointment)
        logger.info(f"Created appointment {appointment.id} for conversation {conversation_id} with start_time={appointment.start_time}")
    except Exception as e:
        logger.error(f"Failed to create appointment: {e}")
        raise

    # Google Calendar event (only create if no conflict)
    logger.info(f"Google Calendar check: has_token={bool(stylist.google_refresh_token)}, has_calendar_id={bool(stylist.google_calendar_id)}, has_start_time={bool(start_time)}, has_end_time={bool(end_time)}, is_available={is_available}")
    if is_available and stylist.google_refresh_token and stylist.google_calendar_id and start_time and end_time:
        try:
            logger.info("Attempting Google Calendar integration")
            access_token = await google_calendar_service.get_valid_access_token(stylist, db)
            logger.info(f"Got access token, creating calendar event for {start_time} - {end_time}")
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
            logger.info(f"Created Google calendar event {cal_event.get('id')}")
        except Exception as e:
            logger.error(f"Calendar event failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
    else:
        if not is_available:
            logger.warning(f"Skipping Google Calendar event creation due to conflict")
        else:
            logger.warning(f"Skipping Google Calendar: has_token={bool(stylist.google_refresh_token)}, has_calendar_id={bool(stylist.google_calendar_id)}, has_start_time={bool(start_time)}, has_end_time={bool(end_time)}")

    # Email notifications
    client_email = collected.get("client_email", "")
    logger.info(f"Email check: client_email={client_email}, is_available={is_available}")
    start_str = start_time.strftime("%A, %b %d at %-I:%M %p") if start_time else collected.get("requested_datetime", "TBD")

    if client_email:
        try:
            if is_available:
                logger.info(f"Attempting to send confirmation email to {client_email}")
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
                logger.info(f"Sent confirmation email to {client_email}")
            else:
                # This should rarely happen now since we check before payment
                logger.warning(f"Sending conflict email to {client_email} (should be rare)")
                await resend_service.send_email(
                    to=client_email,
                    subject=f"Scheduling Conflict: {service_name} with {stylist.name}",
                    html=resend_service.booking_conflict_html(
                        client_name=collected.get("client_name", ""),
                        service=service_name,
                        stylist_name=stylist.name,
                        start_time=start_str,
                        conflict_reason=conflict_reason or "Time slot no longer available",
                    ),
                )
                logger.info(f"Sent conflict email to {client_email}")
        except Exception as e:
            logger.error(f"Failed to send client email: {e}")
            import traceback
            logger.error(traceback.format_exc())
    else:
        logger.warning("Skipping client email: no client_email available")

    try:
        if is_available:
            logger.info(f"Attempting to send booking alert to stylist {stylist.email}")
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
            logger.info(f"Sent booking alert to stylist {stylist.email}")
        else:
            # This should rarely happen now since we check before payment
            logger.warning(f"Sending conflict alert to stylist {stylist.email} (should be rare)")
            await resend_service.send_email(
                to=stylist.email,
                subject=f"CONFLICT: {service_name} — {collected.get('client_name', 'Client')}",
                html=resend_service.stylist_conflict_alert_html(
                    client_name=collected.get("client_name", ""),
                    client_email=client_email,
                    client_phone=collected.get("client_phone", ""),
                    service=service_name,
                    start_time=start_str,
                    conflict_reason=conflict_reason or "Time slot no longer available",
                ),
            )
            logger.info(f"Sent conflict alert to stylist {stylist.email}")
    except Exception as e:
        logger.error(f"Failed to send stylist email: {e}")
        import traceback
        logger.error(traceback.format_exc())

    # Set conversation state based on availability
    if is_available:
        conversation.state = "BOOKED"
        logger.info(f"Conversation {conversation_id} marked as BOOKED")
    else:
        conversation.state = "CONFLICT"
        logger.warning(f"Conversation {conversation_id} marked as CONFLICT due to availability issue")
    
    db.commit()
