import os
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Fetch DB URL from .env, with a fallback just in case
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://postgres:password@localhost/rezolve_ai"
)

try:
    # Create the SQLAlchemy engine
    engine = create_engine(SQLALCHEMY_DATABASE_URL)
    
    # Create a configured "Session" class
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    # Base class for our models to inherit from
    Base = declarative_base()
    logging.info("Database engine initialized successfully.")
    
except Exception as e:
    logging.critical(f"Failed to initialize database engine: {e}")
    engine = None
    SessionLocal = None
    Base = None

def get_db():
    """
    Dependency function to yield a database session for FastAPI endpoints.
    Ensures the session is closed after the request is finished.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()