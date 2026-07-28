"""
db.py
Sets up the SQLAlchemy engine, session factory, and declarative base
used across the Talk2SQL application.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, declarative_base

from config import config

# Engine talks to MySQL through PyMySQL.
engine = create_engine(
    config.SQLALCHEMY_DATABASE_URI,
    pool_pre_ping=True,   # avoids "MySQL server has gone away" errors
    pool_recycle=280,
    echo=False,
)

# Thread-safe session, used throughout the Flask request lifecycle.
SessionLocal = scoped_session(
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
)

Base = declarative_base()


def init_db():
    """Create all tables that don't already exist."""
    import models  # noqa: F401  (ensures models are registered on Base)
    Base.metadata.create_all(bind=engine)


def get_session():
    """Return the current scoped session."""
    return SessionLocal
