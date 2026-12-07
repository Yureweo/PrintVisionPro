"""Safely add authentication columns to an existing MySQL database.

Run from the repository root:
    python scripts/migrate_auth_schema.py

This migration only adds missing authentication columns and the recovery_codes
table. It does not drop, rename, or rewrite existing application data.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import inspect, text
from app import create_app
from app.extensions import db
from app.models import RecoveryCode


USER_COLUMNS = {
    "failed_login_attempts": "INT NOT NULL DEFAULT 0",
    "locked_until": "DATETIME NULL",
    "totp_secret_encrypted": "TEXT NULL",
    "totp_enabled": "BOOLEAN NOT NULL DEFAULT FALSE",
    "last_login_at": "DATETIME NULL",
}


def migrate():
    app = create_app()
    with app.app_context():
        engine = db.engine
        inspector = inspect(engine)
        if "users" not in inspector.get_table_names():
            raise SystemExit(
                "The users table does not exist. Initialize the existing application "
                "database schema first; this script only upgrades an existing schema."
            )

        existing = {column["name"] for column in inspector.get_columns("users")}
        for name, definition in USER_COLUMNS.items():
            if name not in existing:
                # Names and definitions are fixed constants above, never user input.
                with engine.begin() as connection:
                    connection.execute(
                        text(f"ALTER TABLE users ADD COLUMN {name} {definition}")
                    )
                print(f"Added users.{name}")
            else:
                print(f"Already present: users.{name}")

        RecoveryCode.__table__.create(bind=engine, checkfirst=True)
        print("Verified recovery_codes table.")
        print("Authentication schema migration completed. Existing rows were preserved.")


if __name__ == "__main__":
    migrate()
