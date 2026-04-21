from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    # Ensure models are registered.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Simple migration for the `name` column (helps when the `users` table already exists).
    # If you add more fields later, consider using Alembic; for now keep it beginner-friendly.
    with engine.begin() as conn:
        exists = conn.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = 'users' AND column_name = 'name'
                """
            )
        ).fetchone()
        if not exists:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN name VARCHAR(255) NOT NULL DEFAULT ''"
                )
            )
