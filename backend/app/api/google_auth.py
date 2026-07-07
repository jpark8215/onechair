from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import encrypt_token
from app.services.google_calendar import google_calendar_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_active_stylist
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
        "scope": "https://www.googleapis.com/auth/calendar.events",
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
    
    # Encrypt refresh token before storage
    encrypted_refresh = encrypt_token(tokens["refresh_token"])
    
    # Update stylist record
    current_stylist.google_refresh_token = encrypted_refresh
    
    # TODO: Store calendar ID - for now use 'primary'
    current_stylist.google_calendar_id = "primary"
    
    db.commit()
    db.refresh(current_stylist)
    
    return {
        "message": "Google Calendar connected successfully",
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
