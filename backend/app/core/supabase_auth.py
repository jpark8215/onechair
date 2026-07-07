"""
Supabase authentication dependencies for FastAPI endpoints.
"""
from fastapi import Header, HTTPException, status, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.models.stylist import Stylist
from supabase import create_client, Client
from typing import Optional


# Initialize Supabase client
supabase: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY
)


async def get_current_stylist(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> Stylist:
    """
    Get the current authenticated stylist from Supabase auth token.
    
    Args:
        authorization: Authorization header with Bearer token
        db: Database session
        
    Returns:
        Stylist model instance
        
    Raises:
        HTTPException: If authentication fails
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing"
        )
    
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format"
        )
    
    token = authorization.replace("Bearer ", "")
    
    try:
        # Verify token with Supabase
        user = supabase.auth.get_user(token)
        
        if not user or not user.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token"
            )
        
        # Get stylist by email from Supabase user
        stylist = db.query(Stylist).filter(
            Stylist.email == user.user.email
        ).first()
        
        if not stylist:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stylist not found"
            )
        
        return stylist
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}"
        )


async def get_current_active_stylist(
    current_stylist: Stylist = Depends(get_current_stylist)
) -> Stylist:
    """
    Get the current active stylist (additional check if needed).
    Currently just returns the stylist, but can be extended for status checks.
    """
    return current_stylist
