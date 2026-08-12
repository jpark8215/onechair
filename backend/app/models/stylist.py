from sqlalchemy import Column, String, Boolean, DateTime, JSON, Float, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
import uuid
from datetime import datetime, timezone


class Stylist(Base):
    __tablename__ = "stylists"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    phone = Column(String, nullable=False)
    timezone = Column(String, nullable=False)
    location_city = Column(String, nullable=False)
    location_lat = Column(Float, nullable=True)
    location_lng = Column(Float, nullable=True)
    services = Column(JSON, nullable=False, default=list)
    policies = Column(JSON, nullable=False, default=dict)
    working_hours = Column(JSON, nullable=False, default=dict)
    default_deposit_amount = Column(Integer, nullable=False, default=2000)  # cents

    # Booking page
    slug = Column(String, unique=True, nullable=True, index=True)
    bot_name = Column(String, nullable=True)  # auto-generated, stylist-editable

    # Stripe Connect
    stripe_account_id = Column(String, nullable=True)
    stripe_onboarded = Column(Boolean, default=False)
    stripe_onboarding_complete = Column(Boolean, default=False)

    # Google Calendar
    google_calendar_id = Column(String, nullable=True)
    google_refresh_token = Column(Text, nullable=True)   # encrypted
    google_access_token = Column(Text, nullable=True)    # encrypted
    google_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    webhook_channel_id = Column(String, nullable=True)  # Google webhook channel ID
    webhook_channel_expiration = Column(DateTime(timezone=True), nullable=True)
    calendar_sync_token = Column(String, nullable=True)  # For incremental sync

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
