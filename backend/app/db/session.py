from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import database_url


def make_engine(url: str | None = None):
    """Create an engine. A URL argument makes isolated test databases possible."""
    return create_engine(url or database_url(), pool_pre_ping=True)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
