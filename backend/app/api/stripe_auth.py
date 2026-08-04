from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist
from pydantic import BaseModel
from typing import Optional
import stripe

router = APIRouter()


class StripeOAuthCode(BaseModel):
    code: str


# Initialize Stripe with platform secret key
stripe.api_key = settings.STRIPE_PLATFORM_SECRET_KEY


@router.get("/auth/stripe/account-link")
async def create_stripe_account_link(
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Create a Stripe Account Link for embedded onboarding.
    If the stylist doesn't have a Stripe account yet, create one first.
    """
    # Create or retrieve Stripe Connect account
    if not current_stylist.stripe_account_id:
        try:
            # Use a placeholder URL for development if APP_URL is localhost
            business_url = settings.APP_URL
            if "localhost" in business_url or "127.0.0.1" in business_url:
                business_url = "https://onechair.app"  # Placeholder for development
            
            account = stripe.Account.create(
                type="express",
                country="US",
                capabilities={
                    "transfers": {"requested": True},
                    "card_payments": {"requested": True},
                },
                business_type="individual",
                business_profile={
                    "url": business_url,
                    "mcc": "7298", # Beauty and barber shops
                },
            )
            current_stylist.stripe_account_id = account.id
            db.commit()
        except stripe.error.StripeError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Failed to create Stripe account: {str(e)}"
            )

    try:
        # Create account link for onboarding
        account_link = stripe.AccountLink.create(
            account=current_stylist.stripe_account_id,
            refresh_url=f"{settings.FRONTEND_URL}/dashboard?stripe_onboarding=refresh",
            return_url=f"{settings.FRONTEND_URL}/dashboard?stripe_onboarding=complete",
            type="account_onboarding",
        )
        
        return {
            "account_link_url": account_link.url,
            "stripe_account_id": current_stylist.stripe_account_id
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create account link: {str(e)}"
        )


@router.post("/auth/stripe/verify-onboarding")
async def verify_stripe_onboarding(
    current_stylist: Stylist = Depends(get_current_stylist),
    db: Session = Depends(get_db)
):
    """
    Verify if the stylist has completed Stripe onboarding.
    """
    if not current_stylist.stripe_account_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No Stripe account found"
        )

    try:
        account = stripe.Account.retrieve(current_stylist.stripe_account_id)
        
        # Check if onboarding is complete
        is_complete = (
            account.details_submitted and 
            account.charges_enabled and 
            account.payouts_enabled
        )
        
        if is_complete:
            current_stylist.stripe_onboarded = True
            current_stylist.stripe_onboarding_complete = True
            db.commit()
        
        return {
            "onboarding_complete": is_complete,
            "details_submitted": account.details_submitted,
            "charges_enabled": account.charges_enabled,
            "payouts_enabled": account.payouts_enabled,
        }
    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to verify onboarding: {str(e)}"
        )


@router.post("/auth/stripe/callback")
async def stripe_oauth_callback(
    oauth_data: StripeOAuthCode,
    db: Session = Depends(get_db)
):
    """
    Handle Stripe OAuth callback (if using OAuth flow instead of account links).
    For now, this is a placeholder since we use account links.
    """
    # This endpoint exists for compatibility but Stripe Connect uses account links
    # rather than OAuth callback flow in this implementation
    return {"message": "Stripe uses account links, not OAuth callback"}


@router.delete("/auth/stripe/disconnect")
async def stripe_disconnect(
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
