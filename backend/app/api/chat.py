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

logger = logging.getLogger(__name__)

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
    "BOOKED",
    "ENDED",
    "CANCELLED",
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
    elif state == "BOOKED":
        reply = "You're all set! Check your email for confirmation details."
    elif state == "ENDED":
        reply = "This conversation has ended. Please start a new booking to continue."
    elif state == "CANCELLED":
        reply = "This booking has been cancelled. Please start a new booking if you'd like to reschedule."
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
    
    # Parse start/end times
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
            price_cents=collected.get("service_price_cents") or stylist.default_deposit_amount,
        )
        db.add(service)
        db.commit()
        db.refresh(service)
    
    # Calculate deposit amount
    deposit_amount = stylist.default_deposit_amount if deposit_paid else 0
    
    # Create appointment
    appointment = Appointment(
        stylist_id=stylist.id,
        conversation_id=conversation.id,
        client_name=collected.get("client_name", "Unknown"),
        client_phone=collected.get("client_phone", ""),
        service_name=service_name,
        service_description=service.description if service.description else f"{service_name} ({service.duration_minutes} min)",
        start_time=start_time or datetime.now(timezone.utc),
        end_time=end_time or (datetime.now(timezone.utc) + timedelta(hours=1)),
        status="confirmed" if deposit_paid else "tentative",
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
            logger.error(f"Calendar event failed: {e}")
    
    # Email notifications
    client_email = collected.get("client_email", "")
    start_str = start_time.strftime("%A, %b %d at %-I:%M %p") if start_time else collected.get("requested_datetime", "TBD")
    
    # Send confirmation email to client
    if client_email:
        try:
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


# ── State handlers ─────────────────────────────────────────────────────────


async def _handle_init(
    conversation: Conversation, stylist: Stylist, db: Session
) -> str:
    conversation.state = "COLLECTING_SERVICE"
    db.commit()
    bot = stylist.bot_name or f"{stylist.name}'s Assistant"
    services = stylist.services or []
    if services:
        names = ", ".join(s.get("name", "") for s in services[:6])
        return (
            f"Hi! I'm {bot}. What service can I book for you today?\n\n"
            f"We offer: {names}"
        )
    return f"Hi! I'm {bot}. What service can I book for you today?"


async def _handle_service(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    # Try to match against known services (case-insensitive)
    services = stylist.services or []
    matched = None
    msg_lower = message.lower()
    for s in services:
        if s.get("name", "").lower() in msg_lower or msg_lower in s.get("name", "").lower():
            matched = s
            break

    collected = dict(conversation.collected)
    collected["service"] = matched["name"] if matched else message.strip()
    if matched:
        collected["service_duration_minutes"] = matched.get("duration_minutes", 60)
        collected["service_price_cents"] = matched.get("price_cents")
    conversation.collected = collected
    conversation.state = "COLLECTING_DATETIME"
    db.commit()
    return "What date and time works for you? (e.g. \"Friday at 2pm\" or \"Dec 15 at 11am\")"


async def _handle_datetime(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    parsed = parse_datetime(message)
    collected = dict(conversation.collected)

    if parsed:
        start_time, end_time = parsed
        collected["requested_datetime"] = message
        collected["start_time"] = start_time.isoformat()
        collected["end_time"] = end_time.isoformat()

        # Availability check if calendar is connected
        if stylist.google_refresh_token and stylist.google_calendar_id:
            try:
                access_token = await google_calendar_service.get_valid_access_token(stylist, db)
                available = await google_calendar_service.check_availability(
                    access_token=access_token,
                    calendar_id=stylist.google_calendar_id,
                    start_time=start_time,
                    end_time=end_time,
                )
                if not available:
                    conversation.collected = collected
                    db.commit()
                    return "That slot is already booked — do you have another time in mind?"
            except Exception:
                pass  # proceed if calendar check fails

    else:
        collected["requested_datetime"] = message

    conversation.collected = collected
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
        f"Reply **yes** to confirm or **no** to change something."
    )


async def _handle_confirm(
    conversation: Conversation, message: str, stylist: Stylist, db: Session
) -> str:
    if message.lower().strip() in ("yes", "y", "confirm", "confirmed", "yep", "sure"):
        if not stylist.stripe_account_id or not stylist.stripe_onboarded:
            # Create appointment directly for non-Stripe stylists
            try:
                await _create_appointment_from_conversation(
                    conversation=conversation,
                    stylist=stylist,
                    db=db,
                    deposit_paid=False,
                )
                conversation.state = "BOOKED"
                db.commit()
                return (
                    "You're confirmed! The stylist will be in touch to arrange payment. "
                    "Check your email for details."
                )
            except Exception as e:
                logger.error("Failed to create appointment: %s", e)
                conversation.state = "BOOKED"
                db.commit()
                return (
                    "You're confirmed! The stylist will be in touch to arrange payment. "
                    "Check your email for details."
                )

        from app.models.service import Service

        collected = conversation.collected
        deposit = stylist.default_deposit_amount
        deposit_dollars = deposit / 100

        try:
            service_name = collected.get("service", "Appointment")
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
                f"{session.url}\n\n"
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
                conversation.state = "BOOKED"
                db.commit()
                return "You're confirmed! Check your email for details."
            except Exception as fallback_error:
                logger.error("Fallback appointment creation failed: %s", fallback_error)
                conversation.state = "BOOKED"
                db.commit()
                return "You're confirmed! Check your email for details."

    elif message.lower().strip() in ("no", "n", "change", "nope"):
        conversation.state = "COLLECTING_SERVICE"
        conversation.collected = {}
        db.commit()
        services = stylist.services or []
        names = ", ".join(s.get("name", "") for s in services[:6]) if services else ""
        return (
            "No problem — let's start over. What service are you looking for?"
            + (f" We offer: {names}" if names else "")
        )
    else:
        return "Please reply **yes** to confirm or **no** to change something."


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
