from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
from app.core.database import get_db
from app.models.appointment import Appointment
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_active_stylist
from pydantic import BaseModel

router = APIRouter()


class AppointmentUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None


class AppointmentReschedule(BaseModel):
    new_start_time: datetime
    new_end_time: datetime


@router.get("/appointments")
async def list_appointments(
    current_stylist: Stylist = Depends(get_current_active_stylist),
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
    current_stylist: Stylist = Depends(get_current_active_stylist),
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
    current_stylist: Stylist = Depends(get_current_active_stylist),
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
    
    if update_data.notes:
        appointment.notes = update_data.notes
    
    appointment.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(appointment)
    
    return appointment


@router.post("/appointments/{appointment_id}/reschedule")
async def reschedule_appointment(
    appointment_id: str,
    reschedule_data: AppointmentReschedule,
    current_stylist: Stylist = Depends(get_current_active_stylist),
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
    
    # Update times
    appointment.start_time = reschedule_data.new_start_time
    appointment.end_time = reschedule_data.new_end_time
    appointment.status = "rescheduled"
    appointment.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(appointment)
    
    return appointment


@router.delete("/appointments/{appointment_id}")
async def cancel_appointment(
    appointment_id: str,
    current_stylist: Stylist = Depends(get_current_active_stylist),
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
    
    appointment.status = "cancelled"
    appointment.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(appointment)
    
    return {"message": "Appointment cancelled", "appointment_id": appointment_id}
