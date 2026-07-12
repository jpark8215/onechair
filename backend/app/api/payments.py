from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.services.stripe import stripe_service
from app.models.stylist import Stylist
from app.core.supabase_auth import get_current_stylist as get_current_active_stylist
from pydantic import BaseModel
from typing import Optional, Dict

router = APIRouter()


class CheckoutSessionCreate(BaseModel):
    amount: int  # Amount in cents
    currency: str = "usd"
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None
    metadata: Optional[Dict[str, str]] = None


@router.post("/payments/create-checkout-session")
async def create_checkout_session(
    checkout_data: CheckoutSessionCreate,
    current_stylist: Stylist = Depends(get_current_active_stylist),
    db: Session = Depends(get_db)
):
    """
    Create a Stripe Checkout session for a payment.
    """
    if not current_stylist.stripe_account_id or not current_stylist.stripe_onboarded:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stylist has not connected Stripe account"
        )
    
    # Create checkout session
    session = stripe_service.create_checkout_session(
        stylist_stripe_account_id=current_stylist.stripe_account_id,
        amount=checkout_data.amount,
        currency=checkout_data.currency,
        success_url=checkout_data.success_url,
        cancel_url=checkout_data.cancel_url,
        metadata=checkout_data.metadata or {}
    )
    
    return {
        "checkout_url": session.url,
        "session_id": session.id
    }
