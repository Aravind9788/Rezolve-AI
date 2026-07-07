from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from db.database import Base

class Session(Base):
    """Tracks the current state of a user's conversation."""
    __tablename__ = "sessions"

    session_id = Column(String, primary_key=True, index=True) # UUID for web, Phone Number for WhatsApp
    platform = Column(String, index=True) # 'web' or 'whatsapp'
    state = Column(String, default="NEW") # 'NEW', 'ASKED_NAME', 'ASKED_EMAIL', 'ASKED_PHONE', 'CHATTING'
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships to link data
    lead = relationship("Lead", back_populates="session", uselist=False, cascade="all, delete-orphan")
    chat_messages = relationship("ChatHistory", back_populates="session", cascade="all, delete-orphan")


class Lead(Base):
    """Stores the extracted user contact information and initial inquiry."""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.session_id"))
    
    name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    initial_inquiry = Column(Text, nullable=True) # Store their very first question here

    session = relationship("Session", back_populates="lead")


class ChatHistory(Base):
    """Stores the actual back-and-forth conversation for the LLM context."""
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.session_id"))
    
    role = Column(String) # 'user' or 'assistant'
    content = Column(Text)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("Session", back_populates="chat_messages")