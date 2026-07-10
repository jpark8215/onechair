"""
Supabase authentication dependencies for FastAPI endpoints.
"""
from dataclasses import dataclass

from fastapi import Header, HTTPException, status, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.models.stylist import Stylist
from supabase import create_client, Client
from typing import Optional


supabase: Client = create_client(
    settings.SUPABASE_URL,
    settings.SUPABASE_SERVICE_ROLE_KEY
)


@dataclass
class AuthUser:
    id: str
    email: str


def _extract_bearer_token(authorization: Optional[str]) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format",
        )
    return authorization.replace("Bearer ", "")


def verify_supabase_token(token: str) -> AuthUser:
    try:
        user = supabase.auth.get_user(token)
        if not user or not user.user or not user.user.email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            )
        return AuthUser(id=user.user.id, email=user.user.email)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}",
        )


async def get_auth_user(authorization: Optional[str] = Header(None)) -> AuthUser:
    token = _extract_bearer_token(authorization)
    return verify_supabase_token(token)


async def get_current_stylist(
    auth_user: AuthUser = Depends(get_auth_user),
    db: Session = Depends(get_db),
) -> Stylist:
    stylist = db.query(Stylist).filter(Stylist.email == auth_user.email).first()
    if not stylist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stylist profile not found. Complete onboarding first.",
        )
    return stylist


async def get_current_active_stylist(
    current_stylist: Stylist = Depends(get_current_stylist),
) -> Stylist:
    return current_stylist
