"""Safe, non-destructive schema migration helper for SQLite and PostgreSQL.

Adds newly introduced columns to existing installations WITHOUT dropping tables
or erasing user records.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# Table -> list of (column_name, sqlite_sql_type, postgres_sql_type)
_REQUIRED_COLUMNS = {
    "user_profiles": [
        ("donor_discovery_enabled", "BOOLEAN NOT NULL DEFAULT 1", "BOOLEAN NOT NULL DEFAULT TRUE"),
        ("notify_browser_future", "BOOLEAN NOT NULL DEFAULT 0", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ("is_verified_donor", "BOOLEAN NOT NULL DEFAULT 0", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ],
    "blood_requests": [
        ("is_verified_by_admin", "BOOLEAN NOT NULL DEFAULT 0", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ("verified_at", "DATETIME", "TIMESTAMPTZ"),
    ],
    "hospitals": [
        ("facility_type", "VARCHAR(30) NOT NULL DEFAULT 'Hospital'", "VARCHAR(30) NOT NULL DEFAULT 'Hospital'"),
        ("submitted_by_user_id", "INTEGER", "INTEGER"),
        ("registration_notes", "TEXT", "TEXT"),
    ],
    "donor_availability": [
        ("last_seen_at", "DATETIME", "TIMESTAMPTZ"),
    ],
}


def run_safe_migrations(engine: Engine) -> int:
    """Ensure all upgraded columns exist on pre-existing tables. Returns count added."""
    inspector = inspect(engine)
    is_sqlite = engine.dialect.name == "sqlite"
    added = 0

    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table_name, columns in _REQUIRED_COLUMNS.items():
            if table_name not in existing_tables:
                continue
            current_cols = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, sqlite_def, pg_def in columns:
                if col_name in current_cols:
                    continue
                col_sql = sqlite_def if is_sqlite else pg_def
                # Safe: table and column names are hardcoded constants above.
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_sql}"))
                added += 1
    return added
