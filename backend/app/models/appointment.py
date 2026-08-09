from sqlalchemy import Column, String, DateTime, JSON, Numeric, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
import uuid
from datetime import datetime, timezone


class Appointment(Base):
    __tablename__ = "appointments"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stylist_id = Column(UUID(as_uuid=True), ForeignKey("stylists.id"), nullable=False, index=True)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=True, index=True)
    client_name = Column(String, nullable=False)
    client_phone = Column(String, nullable=False)
    client_location = Column(String, nullable=True)
    client_distance_miles = Column(Numeric(10, 2), nullable=True)
    service_name = Column(String, nullable=True)
    service_description = Column(Text, nullable=True)
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True), nullable=False)
    status = Column(String, nullable=False, default="tentative")
    conflict_reason = Column(String, nullable=True)
    deposit_amount = Column(Numeric(10, 2), nullable=True)
    deposit_status = Column(String, nullable=True)
    deposit_method = Column(String, nullable=True)
    stripe_payment_intent = Column(String, nullable=True)
    stripe_checkout_session = Column(String, nullable=True)
    google_event_id = Column(String, nullable=True)
    reminder_sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
