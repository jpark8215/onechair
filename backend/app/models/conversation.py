from sqlalchemy import Column, String, DateTime, JSON, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stylist_id = Column(UUID(as_uuid=True), ForeignKey("stylists.id"), nullable=False, index=True)
    channel = Column(String, default="sms")
    customer_phone = Column(String, nullable=False, index=True)
    customer_zip = Column(String, nullable=True)
    state = Column(String, nullable=False, default="INIT")
    collected = Column(JSON, nullable=False, default=dict)
    history = Column(JSON, nullable=False, default=list)
    last_message_at = Column(DateTime(timezone=True), default=datetime.utcnow, index=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow)
