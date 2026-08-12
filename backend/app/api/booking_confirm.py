import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.appointment import Appointment
from app.models.booking_token import BookingToken
from app.models.service import Service
from app.models.stylist import Stylist
from app.services.token_service import resolve_token, create_token
from app.services.notification_service import send_cancellation_emails, send_reschedule_emails
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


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


class RescheduleRequest(BaseModel):
    new_start_time: datetime


def check_48_hour_policy(appointment: Appointment) -> tuple[bool, Optional[str]]:
    """
    Check if the appointment can be modified based on the 48-hour policy.
    
    Returns:
        Tuple of (can_modify, error_message)
    """
    now = datetime.now(timezone.utc)
    time_until_appointment = appointment.start_time - now
    
    if time_until_appointment < timedelta(hours=48):
        hours_remaining = time_until_appointment.total_seconds() / 3600
        if hours_remaining < 0:
            return False, "This appointment has already passed."
        return False, f"Appointments can only be modified up to 48 hours before the scheduled time. Your appointment is in {hours_remaining:.1f} hours."
    
    return True, None


@router.get("/booking/confirm/{token}")
async def get_appointment_details(token: str, db: Session = Depends(get_db)):
    """
    Get appointment details for a magic link token.
    """
    booking_token = resolve_token(token, db)
    if not booking_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Link expired or invalid"
        )
    
    appointment = db.query(Appointment).filter(
        Appointment.id == booking_token.appointment_id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    stylist = db.query(Stylist).filter(Stylist.id == appointment.stylist_id).first()
    if not stylist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stylist not found"
        )
    
    # Format start_time in stylist's timezone
    from zoneinfo import ZoneInfo
    try:
        tz = ZoneInfo(stylist.timezone)
        formatted_time = appointment.start_time.astimezone(tz).strftime("%B %d, %Y at %I:%M %p %Z")
    except Exception as e:
        logger.warning(f"Failed to format time in stylist timezone: {e}")
        formatted_time = appointment.start_time.strftime("%B %d, %Y at %I:%M %p UTC")
    
    # Check 48-hour policy
    can_modify, policy_message = check_48_hour_policy(appointment)
    
    # Build magic link URL
    magic_link = f"{settings.FRONTEND_URL}/booking/confirm/{token}"
    
    return {
        "appointment_id": str(appointment.id),
        "client_name": appointment.client_name,
        "service_name": appointment.service_name or appointment.service_description or "Service",
        "stylist_name": stylist.name,
        "stylist_email": stylist.email,
        "start_time": appointment.start_time.isoformat(),
        "formatted_time": formatted_time,
        "status": appointment.status,
        "magic_link": magic_link,
        "can_modify": can_modify,
        "policy_message": policy_message,
    }


@router.post("/booking/confirm/{token}/cancel")
async def cancel_appointment(token: str, db: Session = Depends(get_db)):
    """
    Cancel an appointment via magic link.
    """
    booking_token = resolve_token(token, db)
    if not booking_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Link expired or invalid"
        )
    
    appointment = db.query(Appointment).filter(
        Appointment.id == booking_token.appointment_id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    if appointment.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel a completed appointment"
        )
    
    if appointment.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Appointment is already cancelled"
        )
    
    # Check 48-hour policy
    can_modify, policy_message = check_48_hour_policy(appointment)
    if not can_modify:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=policy_message
        )
    
    # Cancel appointment and expire token
    appointment.status = "cancelled"
    booking_token.expires_at = datetime.now(timezone.utc)
    db.commit()
    
    # Send cancellation emails
    stylist = db.query(Stylist).filter(Stylist.id == appointment.stylist_id).first()
    if stylist:
        asyncio.create_task(
            send_cancellation_emails(
                appointment=appointment,
                stylist=stylist,
                db=db
            )
        )
    
    return {"status": "cancelled", "appointment_id": str(appointment.id)}


@router.post("/booking/confirm/{token}/reschedule")
async def reschedule_appointment(
    token: str,
    reschedule_data: RescheduleRequest,
    db: Session = Depends(get_db)
):
    """
    Reschedule an appointment via magic link.
    """
    booking_token = resolve_token(token, db)
    if not booking_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Link expired or invalid"
        )
    
    appointment = db.query(Appointment).filter(
        Appointment.id == booking_token.appointment_id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    if appointment.status in ("cancelled", "completed"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reschedule a {appointment.status} appointment"
        )
    
    # Check 48-hour policy
    can_modify, policy_message = check_48_hour_policy(appointment)
    if not can_modify:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=policy_message
        )
    
    # Validate new time is in the future
    if reschedule_data.new_start_time < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New appointment time must be in the future"
        )
    
    # Calculate new end time based on service duration
    old_start_time = appointment.start_time
    old_end_time = appointment.end_time
    duration = old_end_time - old_start_time
    new_end_time = reschedule_data.new_start_time + duration
    
    # Check for overlap with existing appointments (excluding current appointment)
    if check_appointment_overlap(
        appointment.stylist_id,
        reschedule_data.new_start_time,
        new_end_time,
        db,
        exclude_appointment_id=str(appointment.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested time slot conflicts with an existing appointment"
        )
    
    # Update appointment
    appointment.start_time = reschedule_data.new_start_time
    appointment.end_time = new_end_time
    appointment.status = "rescheduled"
    
    # Generate new token
    new_plaintext_token, _ = create_token(
        appointment_id=str(appointment.id),
        appointment_start_time=appointment.start_time,
        db=db
    )
    
    # Expire old token
    booking_token.expires_at = datetime.now(timezone.utc)
    
    db.commit()
    db.refresh(appointment)
    
    # Send reschedule emails
    stylist = db.query(Stylist).filter(Stylist.id == appointment.stylist_id).first()
    if stylist:
        new_magic_link = f"/booking/confirm/{new_plaintext_token}"
        asyncio.create_task(
            send_reschedule_emails(
                appointment=appointment,
                stylist=stylist,
                old_time=old_start_time,
                new_magic_link=new_magic_link,
                db=db
            )
        )
    
    return {
        "status": "rescheduled",
        "appointment_id": str(appointment.id),
        "new_start_time": appointment.start_time.isoformat(),
        "new_end_time": appointment.end_time.isoformat(),
        "new_magic_link": f"{settings.FRONTEND_URL}/booking/confirm/{new_plaintext_token}"
    }
