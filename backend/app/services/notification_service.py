import logging
import asyncio
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from app.models.appointment import Appointment
from app.models.stylist import Stylist
from app.models.conversation import Conversation
from app.services.resend import resend_service
from app.core.config import settings

logger = logging.getLogger(__name__)


async def send_booking_confirmation(
    appointment: Appointment,
    stylist: Stylist,
    magic_link: str,
    db: Session
) -> bool:
    """
    Send booking confirmation email to the client.
    
    Args:
        appointment: The appointment that was booked
        stylist: The stylist
        magic_link: The magic link for the client to manage their appointment
        db: Database session
        
    Returns:
        True if email was sent successfully, False otherwise
    """
    try:
        # Get client email from conversation
        conversation = db.query(Conversation).filter(
            Conversation.id == appointment.conversation_id
        ).first()
        
        if not conversation:
            logger.error(f"No conversation found for appointment {appointment.id}")
            return False
        
        client_email = conversation.collected.get("client_email") if conversation.collected else None
        if not client_email:
            logger.error(f"No client email found for appointment {appointment.id}")
            return False
        
        # Format start_time in stylist's timezone
        from zoneinfo import ZoneInfo
        try:
            tz = ZoneInfo(stylist.timezone)
            formatted_time = appointment.start_time.astimezone(tz).strftime("%B %d, %Y at %I:%M %p %Z")
        except Exception as e:
            logger.warning(f"Failed to format time in stylist timezone: {e}")
            formatted_time = appointment.start_time.strftime("%B %d, %Y at %I:%M %p UTC")
        
        # Build magic link URL
        full_magic_link = f"{settings.FRONTEND_URL}{magic_link}"
        
        # Send email
        html = resend_service.booking_confirmation_html(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_time,
            deposit_amount=float(appointment.deposit_amount) if appointment.deposit_amount else 0,
            magic_link=full_magic_link
        )
        
        text = resend_service.booking_confirmation_text(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_time,
            deposit_amount=float(appointment.deposit_amount) if appointment.deposit_amount else 0,
            magic_link=full_magic_link
        )
        
        return await resend_service.send_email(
            to=client_email,
            subject=f"Appointment Confirmed with {stylist.name}",
            html=html,
            text=text
        )
    except Exception as e:
        logger.error(f"Failed to send booking confirmation: {e}")
        return False


async def send_cancellation_emails(
    appointment: Appointment,
    stylist: Stylist,
    db: Session,
    refund_amount: float = 0,
    refund_reason: str = "no_refund"
) -> bool:
    """
    Send cancellation emails to both client and stylist.
    
    Args:
        appointment: The appointment that was cancelled
        stylist: The stylist
        db: Database session
        refund_amount: Amount refunded to customer
        refund_reason: Reason for refund (full_refund, partial_refund, no_refund)
        
    Returns:
        True if emails were sent successfully, False otherwise
    """
    try:
        # Get client email from conversation
        conversation = db.query(Conversation).filter(
            Conversation.id == appointment.conversation_id
        ).first()
        
        if not conversation:
            logger.error(f"No conversation found for appointment {appointment.id}")
            return False
        
        client_email = conversation.collected.get("client_email") if conversation.collected else None
        if not client_email:
            logger.error(f"No client email found for appointment {appointment.id}")
            return False
        
        # Format start_time in stylist's timezone
        from zoneinfo import ZoneInfo
        try:
            tz = ZoneInfo(stylist.timezone)
            formatted_time = appointment.start_time.astimezone(tz).strftime("%B %d, %Y at %I:%M %p %Z")
        except Exception as e:
            logger.warning(f"Failed to format time in stylist timezone: {e}")
            formatted_time = appointment.start_time.strftime("%B %d, %Y at %I:%M %p UTC")
        
        # Format refund message
        refund_message = ""
        if refund_amount > 0:
            if refund_reason == "full_refund":
                refund_message = f"A full refund of ${refund_amount:.2f} has been processed to your original payment method."
            elif refund_reason == "partial_refund":
                refund_message = f"A partial refund of ${refund_amount:.2f} has been processed to your original payment method."
        else:
            refund_message = "According to our cancellation policy, no refund is available for this cancellation."
        
        # Send emails in parallel
        client_html = resend_service.cancellation_client_html(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_time,
            refund_message=refund_message
        )
        
        client_text = resend_service.cancellation_client_text(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_time
        )
        
        stylist_html = resend_service.cancellation_stylist_html(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            start_time=formatted_time
        )
        
        stylist_text = resend_service.cancellation_stylist_text(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            start_time=formatted_time
        )
        
        results = await asyncio.gather(
            resend_service.send_email(
                to=client_email,
                subject=f"Appointment Cancelled with {stylist.name}",
                html=client_html,
                text=client_text
            ),
            resend_service.send_email(
                to=stylist.email,
                subject=f"Appointment Cancelled: {appointment.client_name}",
                html=stylist_html,
                text=stylist_text
            ),
            return_exceptions=True
        )
        
        # Return True if both succeeded
        return all(isinstance(r, bool) and r for r in results)
    except Exception as e:
        logger.error(f"Failed to send cancellation emails: {e}")
        return False


async def send_reschedule_emails(
    appointment: Appointment,
    stylist: Stylist,
    old_time: datetime,
    new_magic_link: str,
    db: Session
) -> bool:
    """
    Send reschedule emails to both client and stylist.
    
    Args:
        appointment: The appointment that was rescheduled
        stylist: The stylist
        old_time: The original appointment start time
        new_magic_link: The new magic link for the client
        db: Database session
        
    Returns:
        True if emails were sent successfully, False otherwise
    """
    try:
        # Get client email from conversation
        conversation = db.query(Conversation).filter(
            Conversation.id == appointment.conversation_id
        ).first()
        
        if not conversation:
            logger.error(f"No conversation found for appointment {appointment.id}")
            return False
        
        client_email = conversation.collected.get("client_email") if conversation.collected else None
        if not client_email:
            logger.error(f"No client email found for appointment {appointment.id}")
            return False
        
        # Format times in stylist's timezone
        from zoneinfo import ZoneInfo
        try:
            tz = ZoneInfo(stylist.timezone)
            formatted_old_time = old_time.astimezone(tz).strftime("%B %d, %Y at %I:%M %p %Z")
            formatted_new_time = appointment.start_time.astimezone(tz).strftime("%B %d, %Y at %I:%M %p %Z")
        except Exception as e:
            logger.warning(f"Failed to format time in stylist timezone: {e}")
            formatted_old_time = old_time.strftime("%B %d, %Y at %I:%M %p UTC")
            formatted_new_time = appointment.start_time.strftime("%B %d, %Y at %I:%M %p UTC")
        
        # Build new magic link URL
        full_magic_link = f"{settings.FRONTEND_URL}{new_magic_link}"
        
        # Send emails in parallel
        client_html = resend_service.booking_confirmation_html(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_new_time,
            deposit_amount=float(appointment.deposit_amount) if appointment.deposit_amount else 0,
            magic_link=full_magic_link
        )
        
        client_text = resend_service.booking_confirmation_text(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            stylist_name=stylist.name,
            start_time=formatted_new_time,
            deposit_amount=float(appointment.deposit_amount) if appointment.deposit_amount else 0,
            magic_link=full_magic_link
        )
        
        stylist_html = resend_service.reschedule_stylist_html(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            old_time=formatted_old_time,
            new_time=formatted_new_time
        )
        
        stylist_text = resend_service.reschedule_stylist_text(
            client_name=appointment.client_name,
            service=appointment.service_name or appointment.service_description or "Service",
            old_time=formatted_old_time,
            new_time=formatted_new_time
        )
        
        results = await asyncio.gather(
            resend_service.send_email(
                to=client_email,
                subject=f"Appointment Rescheduled with {stylist.name}",
                html=client_html,
                text=client_text
            ),
            resend_service.send_email(
                to=stylist.email,
                subject=f"Appointment Rescheduled: {appointment.client_name}",
                html=stylist_html,
                text=stylist_text
            ),
            return_exceptions=True
        )
        
        # Return True if both succeeded
        return all(isinstance(r, bool) and r for r in results)
    except Exception as e:
        logger.error(f"Failed to send reschedule emails: {e}")
        return False
