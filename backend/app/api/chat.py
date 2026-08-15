"""
Web chat conversation state machine.

Collects: service → date/time → name → phone → email → confirm → payment.
Called by the public /book/{slug}/chat endpoint.
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.models.appointment import Appointment
from app.models.service import Service
from app.services import gemini_service, google_calendar_service, stripe_service, resend_service
from app.utils import parse_datetime
import logging
import re
import pytz
from dateutil import parser

logger = logging.getLogger(__name__)


def check_appointment_overlap(
    stylist_id: str, 
    start_time: datetime, 
    end_time: datetime, 
    db: Session,
    exclude_appointment_id: str = None
) -> bool:
    """
    Check if there's an existing appointment that overlaps with the given time range.
    
    Args:
        stylist_id: The stylist's ID
        start_time: Start of the time range to check
        end_time: End of the time range to check
        db: Database session
        exclude_appointment_id: Optional appointment ID to exclude from check (for rescheduling)
    
    Returns:
        True if there's an overlap, False otherwise
    """
    query = db.query(Appointment).filter(
        Appointment.stylist_id == stylist_id,
        Appointment.status.in_(["confirmed", "tentative", "rescheduled"])
    )
    
    # Exclude specific appointment if provided (for rescheduling)
    if exclude_appointment_id:
        query = query.filter(Appointment.id != exclude_appointment_id)
    
    # Check for overlapping appointments
    # Two appointments overlap if: (StartA < EndB) and (EndA > StartB)
    overlapping = query.filter(
        Appointment.start_time < end_time,
        Appointment.end_time > start_time
    ).first()
    
    return overlapping is not None


def parse_natural_language_time(time_str: str, stylist_timezone: str = None, duration_minutes: int = 60) -> tuple[datetime, datetime]:
    """
    Parse natural language time expressions like "sunday 2pm", "tomorrow at 3pm", etc.
    Returns (start_time, end_time) as datetime objects in UTC.
    Uses stylist's timezone for parsing if provided.
    Uses duration_minutes for the appointment duration (defaults to 60 minutes).
    """
    try:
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
            
            end_time = parsed_time + timedelta(minutes=duration_minutes)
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
            hour = 9  # Default to 9am (working hours start) if no time specified
        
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
        
        # Validate and adjust to working hours (9am-9pm)
        hour_local = start_time.hour
        if hour_local < 9:
            # If before 9am, move to 9am same day
            start_time = start_time.replace(hour=9, minute=0)
        elif hour_local >= 21:
            # If after 9pm, move to 9am next day
            start_time = (start_time + timedelta(days=1)).replace(hour=9, minute=0)
        
        # If the requested time is today and has already passed, schedule for next week
        if day_offset == 0 and start_time < now_actual:
            start_time = start_time + timedelta(days=7)
        
        # Use service duration instead of default 1 hour
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Convert to UTC for storage
        start_time_utc = start_time.astimezone(timezone.utc)
        end_time_utc = end_time.astimezone(timezone.utc)
        
        return start_time_utc, end_time_utc
        
    except Exception as e:
        logger.error(f"Failed to parse time string '{time_str}': {e}")
        # Fallback to tomorrow at 9am in stylist's timezone
        tz = pytz.timezone(stylist_timezone) if stylist_timezone else timezone.utc
        now = datetime.now(tz)
        start_time = now + timedelta(days=1)
        start_time = start_time.replace(hour=9, minute=0, second=0, microsecond=0)
        end_time = start_time + timedelta(minutes=duration_minutes)
        start_time_utc = start_time.astimezone(timezone.utc)
        end_time_utc = end_time.astimezone(timezone.utc)
        return start_time_utc, end_time_utc


# Make datetime available at module level for fallback
from datetime import datetime, timedelta, timezone

# States in order
STATES = [
    "INIT",
    "COLLECTING_SERVICE",
    "COLLECTING_DATETIME",
    "COLLECTING_NAME",
    "COLLECTING_PHONE",
    "COLLECTING_EMAIL",
    "CONFIRMING",
    "AWAITING_PAYMENT",
    "TENTATIVE",
    "BOOKED",
    "CONFLICT",
]


async def process_message(
    conversation: Conversation,
    user_message: str,
    stylist: Stylist,
    db: Session,
) -> tuple[str, str]:
    """
    Process one user message and return (reply, new_state).
    Appends both turns to conversation.history and commits.
    """
    from datetime import datetime as dt

    state = conversation.state

    # __init__ is the internal trigger to start the conversation — don't record it
    is_init_trigger = user_message == "__init__"

    if not is_init_trigger:
        history = list(conversation.history or [])
        history.append({"role": "user", "content": user_message})
        conversation.history = history
    conversation.last_message_at = dt.utcnow()
    collected = dict(conversation.collected or {})

    if state == "INIT":
        reply = await _handle_init(conversation, stylist, db)
    elif state == "COLLECTING_SERVICE":
        reply = await _handle_service(conversation, user_message, stylist, db)
    elif state == "COLLECTING_DATETIME":
        reply = await _handle_datetime(conversation, user_message, stylist, db)
    elif state == "COLLECTING_NAME":
        reply = _handle_name(conversation, user_message, db)
    elif state == "COLLECTING_PHONE":
        reply = _handle_phone(conversation, user_message, db)
    elif state == "COLLECTING_EMAIL":
        reply = _handle_email(conversation, user_message, db)
    elif state == "CONFIRMING":
        reply = await _handle_confirm(conversation, user_message, stylist, db)
    elif state == "AWAITING_PAYMENT":
        reply = "Please complete your deposit using the link above to confirm your spot."
    elif state == "TENTATIVE":
        reply = "Your booking request is being processed. The stylist will contact you to schedule the appointment and arrange the payment."
    elif state == "BOOKED":
        reply = "You're all set! Check your email for confirmation details."
    elif state == "CONFLICT":
        reply = "There was a scheduling conflict with your booking. The stylist will contact you to reschedule. Your payment has been processed."
    else:
        reply = await _ai_fallback(conversation, user_message, stylist)

    # Append assistant reply
    history = list(conversation.history)
    history.append({"role": "assistant", "content": reply})
    conversation.history = history
    db.commit()

    return reply, conversation.state


# ── Helper functions ────────────────────────────────────────────────────────

async def _create_appointment_from_conversation(
    conversation: Conversation,
    stylist: Stylist,
    db: Session,
    deposit_paid: bool = False,
    stripe_session_id: str = None,
    payment_intent: str = None,
) -> Appointment:
    """
    Create an appointment from a completed conversation, handle calendar integration and email notifications.
    """
    collected = conversation.collected
    
    # Parse start/end times from natural language
    start_time = None
    end_time = None
    
    # Try to get time from various possible fields
    time_input = collected.get("requested_datetime") or collected.get("time") or collected.get("appointment_time")
    duration_minutes = collected.get("service_duration_minutes", 60)
    if time_input:
        try:
            start_time, end_time = parse_natural_language_time(time_input, stylist.timezone, duration_minutes)
            logger.info(f"Parsed time '{time_input}' (in {stylist.timezone} timezone) to {start_time} - {end_time}")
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
    
    # Final fallback: tomorrow at 9am in stylist's timezone
    if not start_time:
        import pytz
        tz = pytz.timezone(stylist.timezone) if stylist.timezone else timezone.utc
        now = datetime.now(tz)
        # Get tomorrow at midnight, then add 9 hours
        tomorrow_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        start_time = tomorrow_midnight + timedelta(hours=9)
        end_time = start_time + timedelta(minutes=duration_minutes)
        # Convert to UTC for storage
        start_time = start_time.astimezone(timezone.utc)
        end_time = end_time.astimezone(timezone.utc)
        logger.warning(f"No valid time found, using default: {start_time} - {end_time}")
    
    # Validate time is within working hours (9am-9pm) in stylist's timezone
    if stylist.timezone:
        try:
            import pytz
            tz = pytz.timezone(stylist.timezone)
            start_time_local = start_time.astimezone(tz)
            hour_local = start_time_local.hour
            
            # Working hours: 9 AM to 9 PM (21:00)
            if hour_local < 9 or hour_local >= 21:
                logger.warning(f"Requested time {start_time} ({hour_local}:00 in {stylist.timezone}) is outside working hours (9am-9pm)")
                # Adjust to next available time within working hours
                if hour_local < 9:
                    # If before 9am, move to 9am same day
                    start_time_local = start_time_local.replace(hour=9, minute=0, second=0, microsecond=0)
                else:
                    # If after 9pm, move to 9am next day
                    start_time_local = (start_time_local + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
                
                # Recalculate end time and convert back to UTC
                end_time_local = start_time_local + timedelta(minutes=duration_minutes)
                start_time = start_time_local.astimezone(timezone.utc)
                end_time = end_time_local.astimezone(timezone.utc)
                logger.info(f"Adjusted time to working hours: {start_time} - {end_time}")
        except Exception as e:
            logger.warning(f"Failed to validate working hours: {e}")
            # If timezone conversion fails, proceed with original time
    
    # Resolve or create service record
    service_name = collected.get("service_name") or collected.get("service", "Service")
    service = db.query(Service).filter(
        Service.stylist_id == stylist.id, Service.name == service_name
    ).first()
    if not service:
        service = Service(
            stylist_id=stylist.id,
            name=service_name,
            description="Booked via chat",
            duration_minutes=collected.get("service_duration_minutes", 60),
            price_cents=collected.get("service_price_cents") or stylist.default_deposit_amount,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
    
    # Calculate deposit amount
    deposit_amount = stylist.default_deposit_amount if deposit_paid else 0
    
    # Create appointment
    logger.info(f"DEBUG CHAT: Creating appointment with start_time={start_time}, end_time={end_time}")
    if not start_time or not end_time:
        logger.error(f"DEBUG CHAT: Missing times, using fallback to now()")
        start_time = datetime.now(timezone.utc)
        end_time = start_time + timedelta(hours=1)
        
    appointment = Appointment(
        stylist_id=stylist.id,
        conversation_id=conversation.id,
        client_name=collected.get("client_name", "Unknown"),
        client_phone=collected.get("client_phone", ""),
        service_name=service_name,
        service_description=service.description if service.description else f"{service_name} ({service.duration_minutes} min)",
        start_time=start_time,
        end_time=end_time,
        status="confirmed" if deposit_paid else "tentative",
        conflict_reason=None,
        deposit_amount=deposit_amount / 100 if deposit_amount else 0,
        deposit_status="paid" if deposit_paid else "pending",
        deposit_method="stripe" if deposit_paid else "manual",
        stripe_payment_intent=payment_intent,
        stripe_checkout_session=stripe_session_id,
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    
    # Google Calendar event
    logger.info(f"Calendar check: has_token={bool(stylist.google_refresh_token)}, has_calendar_id={bool(stylist.google_calendar_id)}, has_start_time={bool(start_time)}, has_end_time={bool(end_time)}")
    if stylist.google_refresh_token and stylist.google_calendar_id and start_time and end_time:
        try:
            logger.info(f"Creating calendar event for {start_time} - {end_time}")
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
                appointment_id=str(appointment.id)
            )
            appointment.google_event_id = cal_event.get("id")
            db.commit()
            logger.info(f"Created Google calendar event {cal_event.get('id')}")
        except Exception as e:
            logger.error(f"Calendar event failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
    else:
        logger.warning(f"Skipping calendar event: has_token={bool(stylist.google_refresh_token)}, has_calendar_id={bool(stylist.google_calendar_id)}, has_start_time={bool(start_time)}, has_end_time={bool(end_time)}")
    
    # Email notifications
    client_email = collected.get("client_email", "")
    start_str = start_time.strftime("%A, %b %d at %-I:%M %p") if start_time else collected.get("requested_datetime", "TBD")
    
    # Send confirmation email to client
    if client_email:
        try:
            if deposit_paid:
                # Confirmed appointment with deposit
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
            else:
                # Tentative appointment without deposit
                await resend_service.send_email(
                    to=client_email,
                    subject=f"Booking Request: {service_name} with {stylist.name}",
                    html=resend_service.tentative_booking_html(
                        client_name=collected.get("client_name", ""),
                        service=service_name,
                        stylist_name=stylist.name,
                        start_time=start_str,
                    ),
                )
        except Exception as e:
            logger.error(f"Client email failed: {e}")
    
    # Send alert email to stylist
    try:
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
    except Exception as e:
        logger.error(f"Stylist email failed: {e}")
    
    return appointment


async def _find_alternative_times(
    original_request: str, 
    stylist: Stylist, 
    db: Session, 
    duration_minutes: int,
    access_token: str
) -> tuple[str, list]:
    """
    Find alternative time slots when requested time is unavailable.
    Checks same day alternative times and following week same time.
    Returns a tuple of (message, structured_suggestions).
    """
    try:
        tz = pytz.timezone(stylist.timezone) if stylist.timezone else timezone.utc
        now = datetime.now(tz)
        
        # Parse the original request to understand the preferred day and time
        parsed_start, parsed_end = parse_natural_language_time(original_request, stylist.timezone, duration_minutes)
        
        suggestions = []
        structured_suggestions = []
        
        # Try same day, different hours (2pm -> 3pm, 4pm, etc.)
        # Convert parsed_start to local timezone for hour manipulation
        parsed_start_local = parsed_start.astimezone(tz)
        original_hour = parsed_start_local.hour
        for hour_offset in [1, 2, -1, -2]:  # Try later first, then earlier
            try:
                alt_hour = original_hour + hour_offset
                if 9 <= alt_hour <= 18:  # Business hours
                    alt_start_local = parsed_start_local.replace(hour=alt_hour, minute=0, second=0, microsecond=0)
                    alt_end_local = alt_start_local + timedelta(minutes=duration_minutes)
                    
                    if alt_start_local > now:
                        available = await google_calendar_service.check_availability(
                            access_token=access_token,
                            calendar_id=stylist.google_calendar_id,
                            start_time=alt_start_local.astimezone(timezone.utc),
                            end_time=alt_end_local.astimezone(timezone.utc),
                        )
                        if available:
                            time_str = alt_start_local.strftime("%-I:%M %p")
                            day_str = alt_start_local.strftime("%A, %b %d")
                            display_str = f"{day_str} at {time_str}"
                            suggestions.append(display_str)
                            structured_suggestions.append({
                                "display": display_str,
                                "start_time": alt_start_local.astimezone(timezone.utc).isoformat(),
                                "end_time": alt_end_local.astimezone(timezone.utc).isoformat()
                            })
                            break  # Found one good alternative
            except Exception:
                continue
        
        # Try same time for the next 2-3 weeks
        if not suggestions:
            for week_offset in [7, 14, 21]:  # Next 3 weeks
                try:
                    future_start = parsed_start + timedelta(days=week_offset)
                    future_end = parsed_end + timedelta(days=week_offset)
                    
                    available = await google_calendar_service.check_availability(
                        access_token=access_token,
                        calendar_id=stylist.google_calendar_id,
                        start_time=future_start.astimezone(timezone.utc),
                        end_time=future_end.astimezone(timezone.utc),
                    )
                    if available:
                        # Convert back to stylist's timezone for display
                        future_start_local = future_start.astimezone(tz)
                        time_str = future_start_local.strftime("%-I:%M %p")
                        day_str = future_start_local.strftime("%A, %b %d")
                        display_str = f"{day_str} at {time_str}"
                        suggestions.append(display_str)
                        structured_suggestions.append({
                            "display": display_str,
                            "start_time": future_start.astimezone(timezone.utc).isoformat(),
                            "end_time": future_end.astimezone(timezone.utc).isoformat()
                        })
                        if len(suggestions) >= 2:  # Limit to 2 suggestions
                            break
                except Exception:
                    continue
        
        # Try different day same week
        if not suggestions:
            for day_offset in range(1, 7):  # Try next 6 days
                try:
                    alt_start_local = parsed_start_local + timedelta(days=day_offset)
                    alt_start_local = alt_start_local.replace(hour=original_hour, minute=0, second=0, microsecond=0)
                    alt_end_local = alt_start_local + timedelta(minutes=duration_minutes)
                    
                    available = await google_calendar_service.check_availability(
                        access_token=access_token,
                        calendar_id=stylist.google_calendar_id,
                        start_time=alt_start_local.astimezone(timezone.utc),
                        end_time=alt_end_local.astimezone(timezone.utc),
                    )
                    if available:
                        time_str = alt_start_local.strftime("%-I:%M %p")
                        day_str = alt_start_local.strftime("%A, %b %d")
                        display_str = f"{day_str} at {time_str}"
                        suggestions.append(display_str)
                        structured_suggestions.append({
                            "display": display_str,
                            "start_time": alt_start_local.astimezone(timezone.utc).isoformat(),
                            "end_time": alt_end_local.astimezone(timezone.utc).isoformat()
                        })
                        break
                except Exception:
                    continue
        
        if suggestions:
            message = f"Here are some available alternatives: {', '.join(suggestions)}. Or choose another time."
            return message, structured_suggestions
        else:
            return "", []
            
    except Exception as e:
        logger.error(f"Error finding alternative times: {e}")
        return "", []


# ── State handlers ─────────────────────────────────────────────────────────


async def _handle_init(
    conversation: Conversation, stylist: Stylist, db: Session
) -> str:
    conversation.state = "COLLECTING_SERVICE"
    db.commit()
    bot = stylist.bot_name or f"{stylist.name}'s Assistant"
    services = stylist.services or []
    if services:
        # Number services and show duration
        service_list = "\n".join([
            f"{i+1}. {s.get('name', '')} ({s.get('duration_minutes', 60)} min)"
            for i, s in enumerate(services[:6])
        ])
        return (
            f"Hi! I'm {bot}.\nWhat service can I book for you today?\n\n"
            f"We offer:\n{service_list}\n\n"
            f"Reply with the service name or number."
        )
    return f"Hi! I'm {bot}.\nWhat service can I book for you today?"


async def _handle_service(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    # Try to match against known services (case-insensitive or by number)
    services = stylist.services or []
    matched = None
    msg_lower = message.lower().strip()
    
    # First try to match by number
    try:
        service_num = int(msg_lower)
        if 1 <= service_num <= len(services):
            matched = services[service_num - 1]
    except ValueError:
        # Not a number, try by name
        for s in services:
            if s.get("name", "").lower() in msg_lower or msg_lower in s.get("name", "").lower():
                matched = s
                break

    if not matched:
        # User didn't select a valid service, ask them to choose from available options
        if services:
            service_list = "\n".join([
                f"{i+1}. {s.get('name', '')} ({s.get('duration_minutes', 60)} min)"
                for i, s in enumerate(services[:6])
            ])
            return (
                f"Please choose from our available services:\n{service_list}\n\n"
                f"Reply with the service name or number."
            )
        else:
            return "No services are currently available. Please contact the stylist directly."

    collected = dict(conversation.collected)
    collected["service"] = matched["name"]
    collected["service_name"] = matched["name"]  # Store as service_name for consistency
    collected["service_duration_minutes"] = matched.get("duration_minutes", 60)
    collected["service_price_cents"] = matched.get("price_cents")
    conversation.collected = collected
    conversation.state = "COLLECTING_DATETIME"
    db.commit()
    return "What date and time works for you?" + "\n" + "(e.g. \"Friday at 2pm\" or \"12/15 at 11am\")"


async def _handle_datetime(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    collected = dict(conversation.collected)
    duration_minutes = collected.get("service_duration_minutes", 60)
    
    # Check if user is accepting a suggested alternative time
    if "suggested_alternatives" in collected:
        message_lower = message.lower().strip()
        alternatives = collected["suggested_alternatives"]
        
        # Check if user is accepting with "ok", "yes", or selects a specific alternative
        if message_lower in ["ok", "yes", "y", "sure", "sounds good", "perfect"]:
            # Use the first suggested alternative
            if alternatives:
                alt = alternatives[0]
                collected["requested_datetime"] = alt["display"]
                collected["start_time"] = alt["start_time"]
                collected["end_time"] = alt["end_time"]
                collected.pop("suggested_alternatives", None)
                conversation.collected = collected
                logger.info(f"User accepted alternative time: {alt['display']}")
                
                # Skip ahead if other data is already collected
                if collected.get("client_name") and collected.get("client_phone") and collected.get("client_email"):
                    conversation.state = "CONFIRMING"
                    db.commit()
                    service = collected.get("service", "your service")
                    dt_str = alt["display"]
                    name = collected.get("client_name", "")
                    email = collected.get("client_email", "")
                    return (
                        f"Almost done! Let me confirm:\n\n"
                        f"• Service: {service}\n"
                        f"• When: {dt_str}\n"
                        f"• Name: {name}\n"
                        f"• Email: {email}\n\n"
                        f"Reply **yes** (or y/confirm) to confirm, or **no** (or n/change) to modify."
                    )
                elif collected.get("client_name") and collected.get("client_phone"):
                    conversation.state = "COLLECTING_EMAIL"
                    db.commit()
                    return "And your email address? I'll send a confirmation there."
                elif collected.get("client_name"):
                    conversation.state = "COLLECTING_PHONE"
                    db.commit()
                    return "What's a good phone number for you?"
                
                conversation.state = "COLLECTING_NAME"
                db.commit()
                return "Got it! What's your name?"
        
        # Check if user is selecting a specific alternative by time (e.g., "3pm", "4pm")
        for alt in alternatives:
            alt_display_lower = alt["display"].lower()
            if any(time_word in message_lower for time_word in alt_display_lower.split()):
                collected["requested_datetime"] = alt["display"]
                collected["start_time"] = alt["start_time"]
                collected["end_time"] = alt["end_time"]
                collected.pop("suggested_alternatives", None)
                conversation.collected = collected
                logger.info(f"User selected alternative time: {alt['display']}")
                
                # Skip ahead if other data is already collected
                if collected.get("client_name") and collected.get("client_phone") and collected.get("client_email"):
                    conversation.state = "CONFIRMING"
                    db.commit()
                    service = collected.get("service", "your service")
                    dt_str = alt["display"]
                    name = collected.get("client_name", "")
                    email = collected.get("client_email", "")
                    return (
                        f"Almost done! Let me confirm:\n\n"
                        f"• Service: {service}\n"
                        f"• When: {dt_str}\n"
                        f"• Name: {name}\n"
                        f"• Email: {email}\n\n"
                        f"Reply **yes** (or y/confirm) to confirm, or **no** (or n/change) to modify."
                    )
                elif collected.get("client_name") and collected.get("client_phone"):
                    conversation.state = "COLLECTING_EMAIL"
                    db.commit()
                    return "And your email address? I'll send a confirmation there."
                elif collected.get("client_name"):
                    conversation.state = "COLLECTING_PHONE"
                    db.commit()
                    return "What's a good phone number for you?"
                
                conversation.state = "COLLECTING_NAME"
                db.commit()
                return "Got it! What's your name?"
        
        # Clear suggestions and ask for a new time
        collected.pop("suggested_alternatives", None)
        conversation.collected = collected
        db.commit()
        logger.info(f"User rejected alternatives, asking for new time")
        return "What other time would work for you?"
    
    # Parse time with service duration
    parsed = parse_natural_language_time(message, stylist.timezone, duration_minutes)

    if parsed:
        start_time, end_time = parsed
        collected["requested_datetime"] = message
        collected["start_time"] = start_time.isoformat()
        collected["end_time"] = end_time.isoformat()

        # Availability check - both Google Calendar and database
        is_available = True
        conflict_source = None
        
        # First check database for existing appointments
        if check_appointment_overlap(stylist.id, start_time, end_time, db):
            is_available = False
            conflict_source = "database"
            logger.warning(f"Database overlap detected for {start_time} - {end_time}")
        
        # Then check Google Calendar if connected
        if is_available and stylist.google_refresh_token and stylist.google_calendar_id:
            try:
                access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                calendar_available = await google_calendar_service.check_availability(
                    access_token=access_token,
                    calendar_id=stylist.google_calendar_id,
                    start_time=start_time,
                    end_time=end_time,
                )
                if not calendar_available:
                    is_available = False
                    conflict_source = "google_calendar"
                    logger.warning(f"Google Calendar overlap detected for {start_time} - {end_time}")
            except Exception as e:
                logger.error(f"Google Calendar availability check failed: {e}")
                # Don't fail the booking if calendar check fails, but log it
                # Proceed with database check result
        
        if not is_available:
            # Format the requested time for display
            try:
                import pytz
                tz = pytz.timezone(stylist.timezone) if stylist.timezone else timezone.utc
                requested_time_str = start_time.astimezone(tz).strftime("%A, %b %d at %-I:%M %p")
            except Exception:
                requested_time_str = message
            
            # Try to find alternative times if we have a valid calendar token
            alternatives = ""
            structured_alternatives = []
            if conflict_source == "google_calendar" and stylist.google_refresh_token and stylist.google_calendar_id:
                try:
                    access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                    alternatives, structured_alternatives = await _find_alternative_times(
                        message, stylist, db, duration_minutes, access_token
                    )
                except Exception as e:
                    logger.error(f"Failed to find alternative times: {e}", exc_info=True)
            
            # Clear time fields but keep other collected data
            collected.pop("requested_datetime", None)
            collected.pop("start_time", None)
            collected.pop("end_time", None)
            
            # Store structured alternatives for user to accept
            if structured_alternatives:
                collected["suggested_alternatives"] = structured_alternatives
            
            conversation.collected = collected
            conversation.state = "COLLECTING_DATETIME"
            db.commit()
            
            if alternatives:
                return f"Sorry, {requested_time_str} is already booked. {alternatives}"
            else:
                return f"Sorry, {requested_time_str} is already booked — do you have another time in mind?"

    else:
        collected["requested_datetime"] = message
        logger.warning(f"Failed to parse time '{message}', proceeding without availability check")

    conversation.collected = collected
    
    # Skip ahead if other data is already collected
    if collected.get("client_name") and collected.get("client_phone") and collected.get("client_email"):
        conversation.state = "CONFIRMING"
        db.commit()
        service = collected.get("service", "your service")
        dt_str = collected.get("requested_datetime", "your requested time")
        name = collected.get("client_name", "")
        email = collected.get("client_email", "")
        return (
            f"Almost done! Let me confirm:\n\n"
            f"• Service: {service}\n"
            f"• When: {dt_str}\n"
            f"• Name: {name}\n"
            f"• Email: {email}\n\n"
            f"Reply **yes** (or y/confirm) to confirm, or **no** (or n/change) to modify."
        )
    elif collected.get("client_name") and collected.get("client_phone"):
        conversation.state = "COLLECTING_EMAIL"
        db.commit()
        return "And your email address? I'll send a confirmation there."
    elif collected.get("client_name"):
        conversation.state = "COLLECTING_PHONE"
        db.commit()
        return "What's a good phone number for you?"
    
    conversation.state = "COLLECTING_NAME"
    db.commit()
    return "Got it! What's your name?"


def _handle_name(conversation: Conversation, message: str, db: Session) -> str:
    collected = dict(conversation.collected)
    collected["client_name"] = message.strip()
    conversation.collected = collected
    conversation.client_name = message.strip()
    conversation.state = "COLLECTING_PHONE"
    db.commit()
    return "What's a good phone number for you?"


def _handle_phone(conversation: Conversation, message: str, db: Session) -> str:
    digits = re.sub(r"\D", "", message)
    if len(digits) < 10:
        return "Please enter a valid phone number (10+ digits)."
    collected = dict(conversation.collected)
    collected["client_phone"] = digits
    conversation.collected = collected
    conversation.client_phone = digits
    conversation.state = "COLLECTING_EMAIL"
    db.commit()
    return "And your email address? I'll send a confirmation there."


def _handle_email(conversation: Conversation, message: str, db: Session) -> str:
    email = message.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return "That doesn't look like a valid email. Could you double-check?"
    collected = dict(conversation.collected)
    collected["client_email"] = email
    conversation.collected = collected
    conversation.client_email = email
    conversation.state = "CONFIRMING"
    db.commit()

    service = collected.get("service", "your service")
    dt_str = collected.get("requested_datetime", "your requested time")
    name = collected.get("client_name", "")
    return (
        f"Almost done! Let me confirm:\n\n"
        f"• Service: {service}\n"
        f"• When: {dt_str}\n"
        f"• Name: {name}\n"
        f"• Email: {email}\n\n"
        f"Reply **yes** (or y/confirm) to confirm, or **no** (or n/change) to modify."
    )


async def _handle_confirm(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    if message.lower().strip() in ("yes", "y", "confirm", "confirmed", "yep", "sure"):
        if not stylist.stripe_account_id or not stylist.stripe_onboarded:
            # Create appointment directly for non-Stripe stylists
            try:
                from app.services.booking_finalization import finalize_booking
                await finalize_booking(
                    conversation=conversation,
                    stylist=stylist,
                    db=db
                )
                conversation.state = "TENTATIVE"
                db.commit()
                return (
                    "Your booking request has been received! The stylist will contact you to schedule the appointment and arrange the payment. "
                    "Check your email for details."
                )
            except Exception as e:
                logger.error("Failed to create appointment: %s", e)
                conversation.state = "TENTATIVE"
                db.commit()
                return (
                    "Your booking request has been received! The stylist will contact you to schedule the appointment and arrange the payment. "
                    "Check your email for details."
                )

        from app.models.service import Service

        collected = conversation.collected
        deposit = stylist.default_deposit_amount
        deposit_dollars = deposit / 100

        # Check availability before creating payment session
        is_available = True
        conflict_message = None
        
        # Parse the time from collected data
        time_input = collected.get("requested_datetime") or collected.get("time") or collected.get("appointment_time")
        duration_minutes = collected.get("service_duration_minutes", 60)
        
        if time_input:
            logger.info(f"Checking availability for time: {time_input}")
            start_time, end_time = parse_natural_language_time(time_input, stylist.timezone, duration_minutes)
            
            # First check database for existing appointments
            if check_appointment_overlap(stylist.id, start_time, end_time, db):
                is_available = False
                conflict_message = f"Sorry, this time is no longer available. Please choose a different time."
                logger.warning(f"Database overlap detected for {time_input}")
            
            # Then check Google Calendar if connected
            if is_available and stylist.google_refresh_token and stylist.google_calendar_id:
                try:
                    access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                    calendar_available = await google_calendar_service.check_availability(
                        access_token=access_token,
                        calendar_id=stylist.google_calendar_id,
                        start_time=start_time,
                        end_time=end_time,
                    )
                    logger.info(f"Google Calendar availability check result: {calendar_available}")
                    if not calendar_available:
                        is_available = False
                        # Format the requested time for display
                        try:
                            import pytz
                            tz = pytz.timezone(stylist.timezone) if stylist.timezone else timezone.utc
                            requested_time_str = start_time.astimezone(tz).strftime("%A, %b %d at %-I:%M %p")
                        except Exception:
                            requested_time_str = time_input
                        
                        # Try to find alternative times
                        alternatives, structured_alternatives = await _find_alternative_times(
                            time_input, stylist, db, duration_minutes, access_token
                        )
                        if alternatives:
                            conflict_message = f"Sorry, {requested_time_str} is no longer available. {alternatives}"
                            # Store structured alternatives for user to accept
                            if structured_alternatives:
                                collected["suggested_alternatives"] = structured_alternatives
                        else:
                            conflict_message = f"Sorry, {requested_time_str} is no longer available. Please choose a different time."
                        logger.warning(f"Google Calendar overlap detected for {time_input}")
                except Exception as e:
                    logger.error(f"Google Calendar availability check failed: {e}", exc_info=True)
                    # If check fails, proceed but warn user
                    conflict_message = "I couldn't verify availability with Google Calendar. Please proceed, but the stylist will confirm the time."

        if not is_available:
            # Don't create payment session, ask user to choose different time
            # Clear only time-related fields, keep other collected data
            collected = dict(collected)
            collected.pop("requested_datetime", None)
            collected.pop("start_time", None)
            collected.pop("end_time", None)
            conversation.state = "COLLECTING_DATETIME"
            conversation.collected = collected
            db.commit()
            return conflict_message

        try:
            service_name = collected.get("service_name") or collected.get("service", "Appointment")
            service_obj = (
                db.query(Service)
                .filter(Service.stylist_id == stylist.id, Service.name == service_name)
                .first()
            )

            session = stripe_service.create_checkout_session(
                stylist_stripe_account_id=stylist.stripe_account_id,
                amount=deposit,
                metadata={"conversation_id": str(conversation.id)},
            )

            collected = dict(collected)
            collected["stripe_session_id"] = session.id
            conversation.collected = collected
            conversation.state = "AWAITING_PAYMENT"
            db.commit()

            return (
                f"Great! One last step — a ${deposit_dollars:.2f} deposit to secure your spot:\n\n"
                f"Click here to complete your payment: {session.url}\n\n"
                f"You'll get a confirmation email once payment is complete."
            )
        except Exception as e:
            logger.error("Stripe checkout failed: %s", e)
            # Fallback to direct appointment creation
            try:
                await _create_appointment_from_conversation(
                    conversation=conversation,
                    stylist=stylist,
                    db=db,
                    deposit_paid=False,
                )
                conversation.state = "TENTATIVE"
                db.commit()
                return "Your booking request has been received! The stylist will contact you to schedule the appointment and arrange the payment. Check your email for details."
            except Exception as fallback_error:
                logger.error("Fallback appointment creation failed: %s", fallback_error)
                conversation.state = "TENTATIVE"
                db.commit()
                return "Your booking request has been received! The stylist will contact you to schedule the appointment and arrange the payment. Check your email for details."

    elif message.lower().strip() in ("no", "n", "change", "nope"):
        conversation.state = "COLLECTING_SERVICE"
        conversation.collected = {}
        db.commit()
        services = stylist.services or []
        if services:
            service_list = "\n".join([
                f"{i+1}. {s.get('name', '')} ({s.get('duration_minutes', 60)} min)"
                for i, s in enumerate(services[:6])
            ])
            return (
                "No problem — let's start over. What service are you looking for?\n\n"
                f"We offer:\n{service_list}\n\n"
                f"Reply with the service name or number."
            )
        else:
            return "No problem — let's start over. What service are you looking for?"
    else:
        return "Please reply **yes** (or y/confirm) to confirm, or **no** (or n/change) to modify."


async def _ai_fallback(
    conversation: Conversation, message: str, stylist: Stylist
) -> str:
    try:
        instruction = gemini_service.get_booking_system_instruction(
            {"name": stylist.name, "services": stylist.services}
        )
        messages = gemini_service.build_conversation_messages(
            conversation.history, message, {"name": stylist.name, "services": stylist.services}
        )
        return await gemini_service.generate_response(messages, instruction)
    except Exception as e:
        logger.error(f"AI fallback failed: {e}")
        return "I'm having trouble understanding. Could you please rephrase that or start over with your service selection?"
