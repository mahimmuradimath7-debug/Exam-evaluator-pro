import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

settings = get_settings()

if settings.database_url.startswith("sqlite"):
    os.makedirs("data", exist_ok=True)
    engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def ensure_schema():
    """Add new columns safely to existing databases without migrations."""
    inspector = inspect(engine)
    if not inspector.has_table("questions"):
        return
    cols = {c["name"] for c in inspector.get_columns("questions")}
    with engine.begin() as conn:
        if "choice_group" not in cols:
            conn.execute(text("ALTER TABLE questions ADD COLUMN choice_group VARCHAR(40) NOT NULL DEFAULT ''"))
        if "choice_option" not in cols:
            conn.execute(text("ALTER TABLE questions ADD COLUMN choice_option VARCHAR(20) NOT NULL DEFAULT ''"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
