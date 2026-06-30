from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.security import encrypt_token, decrypt_token
from app.services.google_maps import google_maps_service

router = APIRouter()


class TwilioCredentialsUpdate(BaseModel):
    account_sid: Optional[str] = None
    auth_token: Optional[str] = None
    messaging_service_sid: Optional[str] = None


class GoogleMapsOAuthUpdate(BaseModel):
    code: str  # OAuth authorization code


@router.patch("/stylists/me/twilio")
async def update_twilio_credentials(
    credentials: TwilioCredentialsUpdate,
    stylist_id: str  # TODO: Replace with auth dependency
):
    """
    Update Twilio credentials for the current stylist.
    Credentials are encrypted before storage.
    """
    # TODO: Implement database update
    # This would:
    # 1. Encrypt account_sid and auth_token
    # 2. Update the stylist record in database
    # 3. Return success/error
    
    encrypted_sid = encrypt_token(credentials.account_sid) if credentials.account_sid else None
    encrypted_token = encrypt_token(credentials.auth_token) if credentials.auth_token else None
    
    # Placeholder - implement actual DB update
    return {
        "message": "Twilio credentials updated",
        "messaging_service_sid": credentials.messaging_service_sid
    }


@router.get("/stylists/me/twilio")
async def get_twilio_credentials(stylist_id: str):
    """
    Get Twilio credentials for the current stylist (masked).
    Returns masked values for security.
    """
    # TODO: Implement database query
    # This would:
    # 1. Fetch stylist record from database
    # 2. Decrypt credentials
    # 3. Return masked values (e.g., AC************ for SID)
    
    return {
        "account_sid": "AC************",  # Masked
        "auth_token": "********",  # Masked
        "messaging_service_sid": "MG..."  # Actual value or masked
    }


@router.delete("/stylists/me/twilio")
async def delete_twilio_credentials(stylist_id: str):
    """
    Remove Twilio credentials for the current stylist.
    """
    # TODO: Implement database update to clear credentials
    return {"message": "Twilio credentials removed"}


@router.post("/stylists/me/google-maps/oauth")
async def connect_google_maps(
    oauth_data: GoogleMapsOAuthUpdate,
    stylist_id: str  # TODO: Replace with auth dependency
):
    """
    Connect Google Maps OAuth for the current stylist.
    Exchanges authorization code for access and refresh tokens.
    """
    # Exchange code for tokens
    tokens = await google_maps_service.exchange_code_for_tokens(oauth_data.code)
    
    # Encrypt tokens before storage
    encrypted_access = encrypt_token(tokens["access_token"])
    encrypted_refresh = encrypt_token(tokens["refresh_token"])
    
    # Calculate expiry time
    from datetime import datetime, timedelta
    expires_in = tokens.get("expires_in", 3600)
    expiry_time = datetime.utcnow() + timedelta(seconds=expires_in)
    
    # TODO: Update stylist record in database with encrypted tokens and expiry
    # This would store:
    # - google_maps_access_token = encrypted_access
    # - google_maps_refresh_token = encrypted_refresh
    # - google_maps_token_expiry = expiry_time
    
    return {
        "message": "Google Maps connected successfully",
        "expires_at": expiry_time.isoformat()
    }


@router.delete("/stylists/me/google-maps/oauth")
async def disconnect_google_maps(stylist_id: str):
    """
    Remove Google Maps OAuth for the current stylist.
    """
    # TODO: Implement database update to clear Google Maps tokens
    return {"message": "Google Maps disconnected"}
