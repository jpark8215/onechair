from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist
from app.utils import build_oauth_url, exchange_oauth_code
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


@router.get("/auth/stripe/oauth-url")
async def get_stripe_oauth_url():
    """
    Get the Stripe Connect OAuth URL for the stylist to initiate the OAuth flow.
    """
    oauth_url = build_oauth_url(
        auth_endpoint="https://connect.stripe.com/oauth/authorize",
        client_id=settings.STRIPE_CLIENT_ID,
        redirect_uri=f"{settings.FRONTEND_URL}/auth/stripe/callback",
        scope="read_write"
    )
    
    return {"oauth_url": oauth_url}


class StripeOAuthCode(BaseModel):
    code: str


@router.post("/auth/stripe/callback")
async def stripe_oauth_callback(
    oauth_data: StripeOAuthCode,
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Handle Stripe Connect OAuth callback.
    Exchanges authorization code for account ID and onboards the stylist.
    """
    # Exchange code for account ID
    token_data = await exchange_oauth_code(
        token_endpoint="https://connect.stripe.com/oauth/token",
        code=oauth_data.code,
        client_id=settings.STRIPE_CLIENT_ID,
        client_secret=settings.STRIPE_PLATFORM_SECRET_KEY,
        redirect_uri=f"{settings.FRONTEND_URL}/auth/stripe/callback"
    )
    
    stripe_account_id = token_data.get("stripe_user_id")
    
    if not stripe_account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to retrieve Stripe account ID"
        )
    
    # Update stylist record
    current_stylist.stripe_account_id = stripe_account_id
    current_stylist.stripe_onboarded = True
    current_stylist.stripe_onboarding_complete = True
    
    db.commit()
    db.refresh(current_stylist)
    
    return {
        "message": "Stripe Connect connected successfully",
        "stripe_account_id": stripe_account_id
    }


@router.delete("/auth/stripe/disconnect")
async def stripe_oauth_disconnect(
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Disconnect Stripe Connect from the stylist account.
    """
    current_stylist.stripe_account_id = None
    current_stylist.stripe_onboarded = False
    current_stylist.stripe_onboarding_complete = False
    
    db.commit()
    db.refresh(current_stylist)
    
    return {"message": "Stripe Connect disconnected successfully"}
