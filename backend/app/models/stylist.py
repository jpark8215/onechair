from sqlalchemy import Column, String, Boolean, DateTime, JSON, Float, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
import uuid
from datetime import datetime


class Stylist(Base):
    __tablename__ = "stylists"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    # Auth handled by Supabase Auth, no password stored locally
    phone = Column(String, nullable=False)  # stylist's personal number
    timezone = Column(String, nullable=False, default="America/Chicago")
    location_city = Column(String, nullable=False)
    location_lat = Column(Float, nullable=True)
    location_lng = Column(Float, nullable=True)
    services = Column(JSON, nullable=False, default=list)
    policies = Column(JSON, nullable=False, default=dict)
    working_hours = Column(JSON, nullable=False, default=dict)
    default_deposit_amount = Column(Integer, nullable=False, default=2000)  # in cents, default $20
    stripe_account_id = Column(String, nullable=True)
    stripe_onboarded = Column(Boolean, default=False)
    stripe_onboarding_complete = Column(Boolean, default=False)
    google_calendar_id = Column(String, nullable=True)
    google_refresh_token = Column(Text, nullable=True)  # encrypted
    google_access_token = Column(Text, nullable=True)  # encrypted
    google_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    # Twilio credentials (per-stylist if they have their own account)
    twilio_account_sid = Column(Text, nullable=True)  # encrypted
    twilio_auth_token = Column(Text, nullable=True)  # encrypted
    twilio_messaging_service_sid = Column(String, nullable=True)
    front_office_number = Column(String, nullable=True)  # Twilio number
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow)
