from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from typing import Optional
from app.core.database import get_db
from app.models.appointment import Appointment
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist
from pydantic import BaseModel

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


class AppointmentUpdate(BaseModel):
    status: Optional[str] = None
    conflict_reason: Optional[str] = None


class AppointmentReschedule(BaseModel):
    new_start_time: datetime
    new_end_time: datetime


@router.get("/appointments")
async def list_appointments(
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db),
    status_filter: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """
    List appointments for the current stylist.
    Can filter by status (confirmed, cancelled, completed, etc.)
    """
    query = db.query(Appointment).filter(
        Appointment.stylist_id == current_stylist.id
    )
    
    if status_filter:
        query = query.filter(Appointment.status == status_filter)
    
    # Order by start time descending (newest first)
    query = query.order_by(Appointment.start_time.desc())
    
    appointments = query.offset(offset).limit(limit).all()
    
    return {
        "appointments": appointments,
        "count": len(appointments),
        "offset": offset,
        "limit": limit
    }


@router.get("/appointments/{appointment_id}")
async def get_appointment(
    appointment_id: str,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Get a specific appointment by ID.
    """
    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.stylist_id == current_stylist.id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    return appointment


@router.patch("/appointments/{appointment_id}")
async def update_appointment(
    appointment_id: str,
    update_data: AppointmentUpdate,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Update appointment status or notes.
    """
    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.stylist_id == current_stylist.id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    if update_data.status:
        appointment.status = update_data.status
    if update_data.conflict_reason is not None:
        appointment.conflict_reason = update_data.conflict_reason

    db.commit()
    db.refresh(appointment)
    
    return appointment


@router.post("/appointments/{appointment_id}/reschedule")
async def reschedule_appointment(
    appointment_id: str,
    reschedule_data: AppointmentReschedule,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Reschedule an appointment to a new time.
    """
    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.stylist_id == current_stylist.id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    # Check 48-hour policy
    can_modify, policy_message = check_48_hour_policy(appointment)
    if not can_modify:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=policy_message
        )
    
    # Check for overlap with existing appointments (excluding current appointment)
    if check_appointment_overlap(
        current_stylist.id, 
        reschedule_data.new_start_time, 
        reschedule_data.new_end_time, 
        db,
        exclude_appointment_id=appointment_id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested time slot conflicts with an existing appointment"
        )
    
    # Update times
    appointment.start_time = reschedule_data.new_start_time
    appointment.end_time = reschedule_data.new_end_time
    appointment.status = "rescheduled"

    db.commit()
    db.refresh(appointment)
    
    return appointment


@router.delete("/appointments/{appointment_id}")
async def cancel_appointment(
    appointment_id: str,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Cancel an appointment.
    """
    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.stylist_id == current_stylist.id
    ).first()
    
    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )
    
    # Check 48-hour policy
    can_modify, policy_message = check_48_hour_policy(appointment)
    if not can_modify:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=policy_message
        )
    
    appointment.status = "cancelled"
    db.commit()
    db.refresh(appointment)
    
    return {"message": "Appointment cancelled", "appointment_id": appointment_id}
