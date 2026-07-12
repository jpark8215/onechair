from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.core.security import encrypt_token, decrypt_token
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist
from app.models.stylist import Stylist
from sqlalchemy.orm import Session
from app.core.database import get_db

router = APIRouter()


class TwilioCredentialsUpdate(BaseModel):
    account_sid: Optional[str] = None
    auth_token: Optional[str] = None
    messaging_service_sid: Optional[str] = None


@router.patch("/stylists/me/twilio")
async def update_twilio_credentials(
    credentials: TwilioCredentialsUpdate,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Update Twilio credentials for the current stylist.
    Credentials are encrypted before storage.
    """
    encrypted_sid = encrypt_token(credentials.account_sid) if credentials.account_sid else None
    encrypted_token = encrypt_token(credentials.auth_token) if credentials.auth_token else None
    
    # Update stylist record
    current_stylist.twilio_account_sid = encrypted_sid
    current_stylist.twilio_auth_token = encrypted_token
    current_stylist.twilio_messaging_service_sid = credentials.messaging_service_sid
    
    db.commit()
    db.refresh(current_stylist)
    
    return {
        "message": "Twilio credentials updated",
        "messaging_service_sid": credentials.messaging_service_sid
    }


@router.get("/stylists/me/twilio")
async def get_twilio_credentials(
    current_stylist: Stylist = Depends(get_current_active_stylist)
):
    """
    Get Twilio credentials for the current stylist (masked).
    Returns masked values for security.
    """
    # Mask account_sid
    account_sid = None
    if current_stylist.twilio_account_sid:
        decrypted_sid = decrypt_token(current_stylist.twilio_account_sid)
        account_sid = decrypted_sid[:2] + "************" + decrypted_sid[-2:] if len(decrypted_sid) > 4 else "AC************"
    
    # Mask auth_token
    auth_token = "********" if current_stylist.twilio_auth_token else None
    
    return {
        "account_sid": account_sid,
        "auth_token": auth_token,
        "messaging_service_sid": current_stylist.twilio_messaging_service_sid
    }


@router.delete("/stylists/me/twilio")
async def delete_twilio_credentials(
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Remove Twilio credentials for the current stylist.
    """
    current_stylist.twilio_account_sid = None
    current_stylist.twilio_auth_token = None
    current_stylist.twilio_messaging_service_sid = None
    
    db.commit()
    db.refresh(current_stylist)
    
    return {"message": "Twilio credentials removed"}
