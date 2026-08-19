import os
import logging
from typing import Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "sqlite:///./nexus_ai.db"

def initialize_database_engine(url: Optional[str]):
    """
    Instantiates an operational SQLAlchemy engine with proactive connection validation.
    Falls back gracefully to embedded SQLite if remote database instances are unreachable.
    """
    if url and not url.startswith("sqlite"):
        try:
            eng = create_engine(url, pool_pre_ping=True)
            with eng.connect() as conn:
                pass
            logging.info(f"Database engine connected to: {url.split('@')[-1]}")
            return eng
        except Exception as e:
            logging.warning(f"Remote database unreachable ({e}), switching to local SQLite database.")
    
    local_url = "sqlite:///./nexus_ai.db"
    logging.info("Initializing local SQLite storage engine.")
    return create_engine(local_url, connect_args={"check_same_thread": False})

engine = initialize_database_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """
    Yields a thread-safe SQLAlchemy database session instance for FastAPI endpoints.
    Guarantees session cleanup and connection release upon request completion.
    """
    if SessionLocal is None:
        yield None
        return
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()