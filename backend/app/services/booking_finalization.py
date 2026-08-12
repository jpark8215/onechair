import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.appointment import Appointment
from app.models.conversation import Conversation
from app.models.stylist import Stylist
from app.services.token_service import create_token
from app.services.notification_service import send_booking_confirmation
from app.core.config import settings

logger = logging.getLogger(__name__)


def _get_or_create_appointment(
    conversation: Conversation,
    stylist: Stylist,
    db: Session
) -> Appointment:
    """
    Get an existing appointment for the conversation, or create a new one.
    
    This avoids duplicate appointment creation on webhook retry.
    
    Args:
        conversation: The conversation
        stylist: The stylist
        db: Database session
        
    Returns:
        The appointment (existing or newly created)
    """
    # Check for existing appointment
    existing_appointment = db.query(Appointment).filter(
        Appointment.conversation_id == conversation.id
    ).first()
    
    if existing_appointment:
        return existing_appointment
    
    # Create new appointment from conversation data
    collected = conversation.collected or {}
    
    # Parse start_time and end_time if they're ISO strings
    start_time = collected.get("start_time")
    end_time = collected.get("end_time")
    
    if start_time and isinstance(start_time, str):
        try:
            start_time = datetime.fromisoformat(start_time)
            if start_time.tzinfo is None:
                start_time = start_time.replace(tzinfo=timezone.utc)
        except Exception as e:
            logger.error(f"Failed to parse start_time: {e}")
            start_time = None
    
    if end_time and isinstance(end_time, str):
        try:
            end_time = datetime.fromisoformat(end_time)
            if end_time.tzinfo is None:
                end_time = end_time.replace(tzinfo=timezone.utc)
        except Exception as e:
            logger.error(f"Failed to parse end_time: {e}")
            end_time = None
    
    appointment = Appointment(
        stylist_id=stylist.id,
        conversation_id=conversation.id,
        client_name=collected.get("client_name", "Unknown"),
        client_phone=collected.get("client_phone", ""),
        client_location=collected.get("client_location"),
        service_name=collected.get("service_name") or collected.get("service"),
        service_description=collected.get("service_description"),
        start_time=start_time,
        end_time=end_time,
        status="confirmed",
        deposit_amount=collected.get("deposit_amount", 0),
        deposit_status="paid" if collected.get("deposit_paid") else "pending",
        deposit_method="stripe" if collected.get("deposit_paid") else "manual",
        stripe_payment_intent=collected.get("payment_intent"),
        stripe_checkout_session=collected.get("stripe_session_id"),
    )
    
    db.add(appointment)
    db.flush()
    
    return appointment


async def finalize_booking(
    conversation: Conversation,
    stylist: Stylist,
    db: Session
) -> Appointment:
    """
    Finalize a booking by creating the appointment, generating a token,
    and sending the confirmation email.
    
    Args:
        conversation: The conversation containing booking details
        stylist: The stylist
        db: Database session
        
    Returns:
        The finalized appointment
    """
    try:
        # Get or create appointment
        appointment = _get_or_create_appointment(conversation, stylist, db)
        
        # Generate token
        plaintext_token, _ = create_token(
            appointment_id=str(appointment.id),
            appointment_start_time=appointment.start_time,
            db=db
        )
        
        # Commit both appointment and token
        db.commit()
        db.refresh(appointment)
        
        # Build magic link
        magic_link = f"/booking/confirm/{plaintext_token}"
        
        # Fire-and-forget email notification
        asyncio.create_task(
            send_booking_confirmation(
                appointment=appointment,
                stylist=stylist,
                magic_link=magic_link,
                db=db
            )
        )
        
        logger.info(f"Booking finalized for appointment {appointment.id}")
        return appointment
        
    except Exception as e:
        logger.error(f"Failed to finalize booking: {e}")
        db.rollback()
        raise
