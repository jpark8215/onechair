from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import encrypt_token
from app.services.google_calendar import google_calendar_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


class GoogleOAuthCode(BaseModel):
    code: str


@router.get("/auth/google/oauth-url")
async def get_google_oauth_url():
    """
    Get the Google OAuth URL for the user to initiate the OAuth flow.
    """
    from app.core.config import settings
    from urllib.parse import urlencode
    
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "scope": "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.calendarlist.readonly",
        "response_type": "code",
        "access_type": "offline",
        "prompt": "consent"
    }
    
    oauth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    
    return {"oauth_url": oauth_url}


@router.post("/auth/google/callback")
async def google_oauth_callback(
    oauth_data: GoogleOAuthCode,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Handle Google OAuth callback.
    Exchanges authorization code for tokens and stores them in the stylist record.
    """
    # Exchange code for tokens
    tokens = await google_calendar_service.exchange_code_for_tokens(oauth_data.code)
    
    # Encrypt tokens before storage
    encrypted_refresh = encrypt_token(tokens["refresh_token"])
    encrypted_access = encrypt_token(tokens["access_token"])
    
    # Calculate token expiry
    from datetime import datetime, timedelta
    expires_at = datetime.utcnow() + timedelta(seconds=tokens.get("expires_in", 3600))
    
    # Update stylist record
    current_stylist.google_refresh_token = encrypted_refresh
    current_stylist.google_access_token = encrypted_access
    current_stylist.google_token_expires_at = expires_at
    
    # Calendar ID will be set separately via calendar selection endpoint
    current_stylist.google_calendar_id = None
    
    db.commit()
    db.refresh(current_stylist)
    
    return {
        "message": "Google Calendar connected successfully. Please select a calendar.",
        "calendar_id": current_stylist.google_calendar_id
    }


@router.delete("/auth/google/disconnect")
async def google_oauth_disconnect(
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Disconnect Google Calendar from the stylist account.
    """
    current_stylist.google_refresh_token = None
    current_stylist.google_calendar_id = None
    
    db.commit()
    db.refresh(current_stylist)
    
    return {"message": "Google Calendar disconnected successfully"}


@router.get("/auth/google/calendars")
async def list_google_calendars(
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    List all Google calendars for the authenticated stylist.
    """
    if not current_stylist.google_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar not connected"
        )
    
    try:
        access_token = await google_calendar_service.get_valid_access_token(current_stylist, db)
        calendars = await google_calendar_service.list_calendars(access_token)
        return {"calendars": calendars}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch calendars: {str(e)}"
        )


class UpdateCalendarId(BaseModel):
    calendar_id: str


@router.put("/auth/google/calendar")
async def update_google_calendar(
    calendar_data: UpdateCalendarId,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Update the stylist's selected Google Calendar ID.
    """
    current_stylist.google_calendar_id = calendar_data.calendar_id
    db.commit()
    db.refresh(current_stylist)
    
    return {
        "message": "Calendar updated successfully",
        "calendar_id": current_stylist.google_calendar_id
    }
