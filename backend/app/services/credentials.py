"""
Service for retrieving stylist-specific credentials.

This module provides functions to get decrypted credentials for a stylist,
falling back to platform defaults if the stylist hasn't configured their own.
"""
from app.core.security import decrypt_token
from app.core.config import settings
from typing import Optional, Dict, Any


async def get_stylist_twilio_credentials(stylist: Any) -> Dict[str, str]:
    """
    Get Twilio credentials for a stylist.
    
    Priority:
    1. Stylist's own credentials (if configured)
    2. Platform defaults from environment variables
    
    Args:
        stylist: Stylist model instance
        
    Returns:
        Dict with account_sid, auth_token, messaging_service_sid
    """
    # If stylist has their own Twilio account configured
    if stylist.twilio_account_sid and stylist.twilio_auth_token:
        return {
            "account_sid": decrypt_token(stylist.twilio_account_sid),
            "auth_token": decrypt_token(stylist.twilio_auth_token),
            "messaging_service_sid": stylist.twilio_messaging_service_sid or settings.TWILIO_MESSAGING_SERVICE_SID
        }
    
    # Fall back to platform defaults
    if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
        return {
            "account_sid": settings.TWILIO_ACCOUNT_SID,
            "auth_token": settings.TWILIO_AUTH_TOKEN,
            "messaging_service_sid": settings.TWILIO_MESSAGING_SERVICE_SID
        }
    
    raise ValueError("No Twilio credentials available - neither stylist nor platform has configured them")


async def get_stylist_google_credentials(stylist: Any) -> Dict[str, str]:
    """
    Get Google Calendar credentials for a stylist.
    
    Each stylist must connect their own Google Calendar via OAuth.
    The refresh token is stored encrypted in the database.
    
    Args:
        stylist: Stylist model instance
        
    Returns:
        Dict with calendar_id and refresh_token (decrypted)
    """
    if not stylist.google_refresh_token:
        raise ValueError("Stylist has not connected Google Calendar")
    
    return {
        "calendar_id": stylist.google_calendar_id,
        "refresh_token": decrypt_token(stylist.google_refresh_token)
    }


async def get_stylist_stripe_credentials(stylist: Any) -> Dict[str, str]:
    """
    Get Stripe credentials for a stylist.
    
    Each stylist must connect their own Stripe account via Stripe Connect.
    The stripe_account_id is stored in the database.
    
    Args:
        stylist: Stylist model instance
        
    Returns:
        Dict with stripe_account_id
    """
    if not stylist.stripe_account_id or not stylist.stripe_onboarded:
        raise ValueError("Stylist has not connected Stripe account")
    
    return {
        "stripe_account_id": stylist.stripe_account_id
    }
