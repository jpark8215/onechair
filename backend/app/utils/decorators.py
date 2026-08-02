"""
Helper functions for common validation patterns.
"""
from fastapi import HTTPException, status
from app.models.stylist import Stylist


def check_google_calendar_connected(stylist: Stylist) -> None:
    """
    Check if stylist has connected Google Calendar.
    
    Raises HTTPException if not connected.
    """
    if not stylist.google_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar not connected. Please connect your Google Calendar first."
        )


def check_stripe_connected(stylist: Stylist) -> None:
    """
    Check if stylist has connected Stripe.
    
    Raises HTTPException if not connected.
    """
    if not stylist.stripe_account_id or not stylist.stripe_onboarded:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stripe Connect not connected. Please connect your Stripe account first."
        )


def check_google_calendar_id_set(stylist: Stylist) -> None:
    """
    Check if stylist has selected a Google Calendar.
    
    Raises HTTPException if not set.
    """
    if not stylist.google_calendar_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google Calendar ID not set. Please select a calendar first."
        )
