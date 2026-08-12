from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import httpx
import logging
import uuid
from app.core.database import get_db
from app.core.config import settings
from app.core.security import encrypt_token
from app.services import google_calendar_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist
from app.utils import build_oauth_url, exchange_oauth_code
from pydantic import BaseModel
from typing import Optional

logger = logging.getLogger(__name__)
router = APIRouter()


class GoogleOAuthCode(BaseModel):
    code: str


@router.get("/auth/google/oauth-url")
async def get_google_oauth_url():
    """
    Get the Google OAuth URL for the user to initiate the OAuth flow.
    """
    from app.core.config import settings
    
    # Use the configured GOOGLE_REDIRECT_URI for consistency
    redirect_uri = settings.GOOGLE_REDIRECT_URI
    
    oauth_url = build_oauth_url(
        auth_endpoint="https://accounts.google.com/o/oauth2/v2/auth",
        client_id=settings.GOOGLE_CLIENT_ID,
        redirect_uri=redirect_uri,
        scope="https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.calendarlist.readonly",
        additional_params={
            "access_type": "offline",
            "prompt": "consent"
        }
    )
    
    return {"oauth_url": oauth_url}


@router.post("/auth/google/callback")
async def google_oauth_callback(
    oauth_data: GoogleOAuthCode,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Handle Google OAuth callback.
    Exchanges authorization code for tokens and stores them in the stylist record.
    """
    logger.info(f"Processing Google OAuth callback for stylist {current_stylist.id}")
    
    try:
        # Exchange code for tokens
        tokens = await exchange_oauth_code(
            token_endpoint="https://oauth2.googleapis.com/token",
            code=oauth_data.code,
            client_id=settings.GOOGLE_CLIENT_ID,
            client_secret=settings.GOOGLE_CLIENT_SECRET,
            redirect_uri=settings.GOOGLE_REDIRECT_URI
        )
        logger.info("Successfully exchanged OAuth code for tokens")
    except Exception as e:
        logger.error(f"Failed to exchange OAuth code: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to exchange OAuth code: {str(e)}"
        )
    
    # Encrypt tokens before storage
    encrypted_refresh = encrypt_token(tokens["refresh_token"])
    encrypted_access = encrypt_token(tokens["access_token"])
    
    # Calculate token expiry
    from datetime import timezone
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    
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
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Disconnect Google Calendar from the stylist account.
    """
    logger.info(f"Disconnecting Google Calendar for stylist {current_stylist.id}")
    
    current_stylist.google_refresh_token = None
    current_stylist.google_access_token = None
    current_stylist.google_token_expires_at = None
    current_stylist.google_calendar_id = None
    
    db.commit()
    db.refresh(current_stylist)
    
    logger.info(f"Successfully disconnected Google Calendar for stylist {current_stylist.id}")
    return {"message": "Google Calendar disconnected successfully"}


@router.get("/auth/google/calendars")
async def list_google_calendars(
    current_stylist: Stylist = Depends(get_current_stylist),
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
        logger.info(f"Fetching calendars for stylist {current_stylist.id}")
        access_token = await google_calendar_service.get_valid_access_token(current_stylist, db)
        calendars = await google_calendar_service.list_calendars(access_token)
        logger.info(f"Successfully fetched {len(calendars)} calendars for stylist {current_stylist.id}")
        return {"calendars": calendars}
    except Exception as e:
        logger.error(f"Failed to fetch calendars for stylist {current_stylist.id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch calendars: {str(e)}"
        )


class UpdateCalendarId(BaseModel):
    calendar_id: str


@router.put("/auth/google/calendar")
async def update_google_calendar(
    calendar_data: UpdateCalendarId,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Update the stylist's selected Google Calendar ID and set up webhook for sync.
    """
    logger.info(f"Updating Google Calendar ID to {calendar_data.calendar_id} for stylist {current_stylist.id}")
    
    current_stylist.google_calendar_id = calendar_data.calendar_id
    
    # Set up webhook for calendar sync
    try:
        webhook_url = f"{settings.APP_URL}/api/webhooks/calendar"
        channel_id = str(uuid.uuid4())
        channel_token = getattr(settings, 'GOOGLE_WEBHOOK_VERIFICATION_TOKEN', None)
        
        access_token = await google_calendar_service.get_valid_access_token(current_stylist, db)
        watch_response = await google_calendar_service.watch_calendar_events(
            access_token=access_token,
            calendar_id=calendar_data.calendar_id,
            webhook_url=webhook_url,
            channel_id=channel_id,
            channel_token=channel_token
        )
        
        # Store webhook channel info
        current_stylist.webhook_channel_id = channel_id
        current_stylist.webhook_channel_expiration = datetime.now(timezone.utc) + timedelta(seconds=int(watch_response.get("expiration", 0) / 1000))
        
        logger.info(f"Successfully set up webhook channel {channel_id} for stylist {current_stylist.id}")
    except Exception as e:
        logger.error(f"Failed to set up webhook for calendar sync: {e}", exc_info=True)
        # Don't fail the calendar selection if webhook setup fails
        # The calendar will still work, just without real-time sync
    
    db.commit()
    db.refresh(current_stylist)
    
    logger.info(f"Successfully updated Google Calendar ID for stylist {current_stylist.id}")
    return {
        "message": "Calendar updated successfully",
        "calendar_id": current_stylist.google_calendar_id,
        "webhook_enabled": current_stylist.webhook_channel_id is not None
    }
