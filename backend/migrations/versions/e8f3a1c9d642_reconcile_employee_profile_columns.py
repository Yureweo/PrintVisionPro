"""Reconcile employee profile columns for partially upgraded databases.

Revision ID: e8f3a1c9d642
Revises: d7a2f9c1b604

This forward-only migration repairs schema drift where the RBAC migration was
already stamped as applied but one or both nullable profile columns are absent.
"""
from alembic import op
import sqlalchemy as sa

revision = "e8f3a1c9d642"
down_revision = "d7a2f9c1b604"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())
    if "users" not in existing_tables:
        raise RuntimeError("Cannot reconcile employee profile: users table is missing")

    existing_columns = {
        column["name"] for column in inspector.get_columns("users")
    }

    # Both fields are optional profile metadata. Nullable additions preserve
    # all existing user rows and do not change authentication behavior.
    if "department" not in existing_columns:
        op.add_column("users", sa.Column("department", sa.String(length=120), nullable=True))

    if "slack_username" not in existing_columns:
        op.add_column("users", sa.Column("slack_username", sa.String(length=80), nullable=True))


def downgrade():
    # Intentionally retain the nullable profile columns on downgrade so that
    # a rollback cannot silently destroy employee profile data.
    pass
