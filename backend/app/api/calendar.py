from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from app.core.database import get_db
from app.services.google_calendar import google_calendar_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


class CalendarEventCreate(BaseModel):
    summary: str
    description: str
    start_time: datetime
    end_time: datetime
    attendee_email: Optional[str] = None


class AvailabilityCheck(BaseModel):
    start_time: datetime
    end_time: datetime


@router.post("/calendar/events")
async def create_calendar_event(
    event_data: CalendarEventCreate,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Create an event in the stylist's Google Calendar.
    """
    if not current_stylist.google_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar not connected"
        )
    
    # Get valid access token (refreshes if needed)
    access_token = await google_calendar_service.get_valid_access_token(current_stylist, db)
    
    # Create event
    if not current_stylist.google_calendar_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar ID not set. Please select a calendar first."
        )
    
    event = await google_calendar_service.create_calendar_event(
        access_token=access_token,
        calendar_id=current_stylist.google_calendar_id,
        summary=event_data.summary,
        description=event_data.description,
        start_time=event_data.start_time,
        end_time=event_data.end_time,
        attendee_email=event_data.attendee_email
    )
    
    return {
        "message": "Event created successfully",
        "event_id": event.get("id"),
        "event_link": event.get("htmlLink")
    }


@router.post("/calendar/check-availability")
async def check_availability(
    availability_data: AvailabilityCheck,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Check if a time slot is available in the stylist's Google Calendar.
    """
    if not current_stylist.google_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar not connected"
        )
    
    # Get valid access token
    access_token = await google_calendar_service.get_valid_access_token(current_stylist, db)
    
    # Check availability
    if not current_stylist.google_calendar_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar ID not set. Please select a calendar first."
        )
    
    is_available = await google_calendar_service.check_availability(
        access_token=access_token,
        calendar_id=current_stylist.google_calendar_id,
        start_time=availability_data.start_time,
        end_time=availability_data.end_time
    )
    
    return {
        "available": is_available,
        "start_time": availability_data.start_time,
        "end_time": availability_data.end_time
    }
