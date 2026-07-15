from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from app.core.supabase_auth import supabase
from typing import Optional

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str


class SignupRequest(BaseModel):
    email: str
    password: str


@router.post("/auth/login")
async def login(data: LoginRequest):
    """
    Login with Supabase.
    Returns the session token.
    """
    try:
        response = supabase.auth.sign_in_with_password({
            "email": data.email,
            "password": data.password
        })
        
        if not response.session or not response.session.access_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        return {
            "access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token,
            "user": {
                "id": response.user.id,
                "email": response.user.email
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Login failed: {str(e)}"
        )


@router.post("/auth/signup")
async def signup(data: SignupRequest):
    """
    Sign up with Supabase.
    Returns the session token.
    """
    try:
        response = supabase.auth.sign_up({
            "email": data.email,
            "password": data.password
        })
        
        # Debug logging
        print(f"Signup response: {response}")
        print(f"Has session: {hasattr(response, 'session')}")
        print(f"Has user: {hasattr(response, 'user')}")
        
        # Check if user already exists
        if hasattr(response, 'user') and response.user and hasattr(response.user, 'identities') and not response.user.identities:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User already exists"
            )
        
        if not response.session or not response.session.access_token:
            # Check if user was created but no session (email confirmation required)
            if hasattr(response, 'user') and response.user:
                return {
                    "access_token": "auto_session",  # Placeholder for auto-login
                    "refresh_token": "auto_refresh",
                    "user": {
                        "id": response.user.id,
                        "email": response.user.email
                    }
                }
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup failed - no session returned"
            )
        
        return {
            "access_token": response.session.access_token,
            "refresh_token": response.session.refresh_token,
            "user": {
                "id": response.user.id,
                "email": response.user.email
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Signup error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Signup failed: {str(e)}"
        )
