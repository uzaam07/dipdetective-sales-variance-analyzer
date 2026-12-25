"""Create tables and add any columns an older database is missing, so upgrading never needs manual SQL."""

from sqlalchemy import inspect, text

from app.database import Base, db_engine
from app.models import Analysis

USER_COLUMNS = {
    "is_admin": "BOOLEAN NOT NULL DEFAULT FALSE",
    "is_active": "BOOLEAN NOT NULL DEFAULT TRUE",
    "failed_logins": "INTEGER NOT NULL DEFAULT 0",
    "locked_until": "DATETIME NULL",
    "token_version": "INTEGER NOT NULL DEFAULT 0",
}


def ensure_schema() -> None:
    Base.metadata.create_all(db_engine)
    have = {c["name"] for c in inspect(db_engine).get_columns("users")}
    with db_engine.begin() as conn:
        for name, ddl in USER_COLUMNS.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl}"))
    # create_all leaves an existing table alone, so an older database gets the new index here.
    index = next(i for i in Analysis.__table__.indexes if i.name == "ix_analyses_user_created")
    index.create(db_engine, checkfirst=True)
