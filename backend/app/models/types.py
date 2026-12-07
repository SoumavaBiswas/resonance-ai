"""Cross-database portable SQLAlchemy column types (PostgreSQL + SQLite)."""

from sqlalchemy import JSON
from sqlalchemy.dialects import postgresql

JSONBType = JSON().with_variant(postgresql.JSONB(astext_type=None), "postgresql")
