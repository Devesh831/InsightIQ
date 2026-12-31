import os
from functools import lru_cache


@lru_cache
def database_url() -> str:
    """Return configured DB URL, defaulting to the local PostgreSQL service."""
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://insightiq:change-me@localhost:5432/insightiq",
    )
