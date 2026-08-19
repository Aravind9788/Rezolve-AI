from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from db.database import Base

class Session(Base):
    """
    Tracks active multi-channel conversation sessions and state progressions.
    Maintains relational links to associated leads and chat message logs.
    """
    __tablename__ = "sessions"

    session_id = Column(String, primary_key=True, index=True)
    platform = Column(String, index=True)
    state = Column(String, default="NEW")
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    lead = relationship("Lead", back_populates="session", uselist=False, cascade="all, delete-orphan")
    chat_messages = relationship("ChatHistory", back_populates="session", cascade="all, delete-orphan")


class Lead(Base):
    """
    Stores contact profiles and initial conversational inquiries captured from users.
    Maps explicitly to originating session identifiers for customer record management.
    """
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.session_id"))
    
    name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    initial_inquiry = Column(Text, nullable=True)

    session = relationship("Session", back_populates="lead")


class ChatHistory(Base):
    """
    Records conversational message sequences between users and the AI assistant.
    Provides chronological context frames for conversational memory retrieval.
    """
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("sessions.session_id"))
    
    role = Column(String)
    content = Column(Text)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("Session", back_populates="chat_messages")