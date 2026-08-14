import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.models.booking_token import BookingToken


def generate_token() -> Tuple[str, str]:
    """
    Generate a cryptographically random token and its SHA-256 hash.
    
    Returns:
        Tuple of (plaintext_token, token_hash)
    """
    plaintext = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    return plaintext, token_hash


def create_token(
    appointment_id: str, 
    appointment_start_time: datetime, 
    db: Session
) -> Tuple[str, BookingToken]:
    """
    Create a new booking token for an appointment.
    
    Invalidates any existing token for the appointment by setting its expires_at to now.
    Sets the new token's expires_at to 24 hours before the appointment start time.
    
    Args:
        appointment_id: UUID of the appointment
        appointment_start_time: When the appointment starts (timezone-aware)
        db: Database session
        
    Returns:
        Tuple of (plaintext_token, BookingToken)
    """
    # Invalidate any existing token for this appointment
    existing_token = db.query(BookingToken).filter(
        BookingToken.appointment_id == appointment_id
    ).first()
    
    if existing_token:
        existing_token.expires_at = datetime.now(timezone.utc)
        db.flush()
    
    # Calculate expires_at (24 hours before appointment, but not in the past)
    expires_at = appointment_start_time - timedelta(hours=24)
    now = datetime.now(timezone.utc)
    if expires_at <= now:
        expires_at = now
    
    # Generate new token
    plaintext, token_hash = generate_token()
    
    # Create and store token
    booking_token = BookingToken(
        token_hash=token_hash,
        appointment_id=appointment_id,
        expires_at=expires_at
    )
    db.add(booking_token)
    db.flush()
    
    return plaintext, booking_token


def resolve_token(plaintext: str, db: Session) -> Optional[BookingToken]:
    """
    Resolve a plaintext token to its BookingToken record.
    
    Returns None if the token is invalid, expired, or not found.
    
    Args:
        plaintext: The plaintext token from the magic link
        db: Database session
        
    Returns:
        BookingToken if valid and unexpired, None otherwise
    """
    token_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    
    booking_token = db.query(BookingToken).filter(
        BookingToken.token_hash == token_hash
    ).first()
    
    if not booking_token:
        return None
    
    # Check if expired
    if booking_token.expires_at < datetime.now(timezone.utc):
        return None
    
    return booking_token


def resolve_token_ignore_expiration(plaintext: str, db: Session) -> Optional[BookingToken]:
    """
    Resolve a plaintext token to its BookingToken record, ignoring expiration.
    
    This is used for expired tokens to still retrieve appointment information.
    
    Args:
        plaintext: The plaintext token from the magic link
        db: Database session
        
    Returns:
        BookingToken if token exists (even if expired), None otherwise
    """
    token_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    
    booking_token = db.query(BookingToken).filter(
        BookingToken.token_hash == token_hash
    ).first()
    
    return booking_token
