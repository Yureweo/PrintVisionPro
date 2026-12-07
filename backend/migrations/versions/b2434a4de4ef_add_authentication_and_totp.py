"""Add authentication and TOTP (safe for partially pre-applied local schemas).

Revision ID: b2434a4de4ef
Revises: 804d92c144de
"""
from alembic import op
import sqlalchemy as sa

revision = "b2434a4de4ef"
down_revision = "804d92c144de"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _columns(table):
    return {item["name"] for item in _inspector().get_columns(table)}


def _tables():
    return set(_inspector().get_table_names())


def _indexes(table):
    return {item["name"] for item in _inspector().get_indexes(table)}


def _has_printer_fk():
    return any(item.get("constrained_columns") == ["printer_id"]
               for item in _inspector().get_foreign_keys("cartridges"))


def upgrade():
    # Some developer databases had parts of this migration applied manually
    # while alembic_version remained at 804d92c144de. Add only missing effects.
    if "recovery_codes" not in _tables():
        op.create_table(
            "recovery_codes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("code_hash", sa.String(length=255), nullable=False),
            sa.Column("used_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    if "ix_recovery_codes_user_id" not in _indexes("recovery_codes"):
        op.create_index("ix_recovery_codes_user_id", "recovery_codes", ["user_id"], unique=False)

    cartridge_columns = _columns("cartridges")
    if "printer_id" not in cartridge_columns:
        op.add_column("cartridges", sa.Column("printer_id", sa.Integer(), nullable=True))
    if "compatible_printer_models" not in cartridge_columns:
        op.add_column("cartridges", sa.Column("compatible_printer_models", sa.JSON(), nullable=True))
    if "ix_cartridges_printer_id" not in _indexes("cartridges"):
        op.create_index("ix_cartridges_printer_id", "cartridges", ["printer_id"], unique=False)
    if not _has_printer_fk():
        op.create_foreign_key(
            "fk_cartridges_printer_id_printers", "cartridges", "printers",
            ["printer_id"], ["id"], ondelete="RESTRICT",
        )

    user_columns = _columns("users")
    additions = [
        ("failed_login_attempts", sa.Integer(), False, "0"),
        ("locked_until", sa.DateTime(), True, None),
        ("totp_secret_encrypted", sa.Text(), True, None),
        ("totp_enabled", sa.Boolean(), False, "0"),
        ("last_login_at", sa.DateTime(), True, None),
    ]
    for name, column_type, nullable, default in additions:
        if name not in user_columns:
            column = sa.Column(name, column_type, nullable=nullable)
            if default is not None:
                column.server_default = sa.text(default)
            op.add_column("users", column)


def downgrade():
    tables = _tables()
    if "cartridges" in tables:
        for fk in _inspector().get_foreign_keys("cartridges"):
            if fk.get("constrained_columns") == ["printer_id"] and fk.get("name"):
                op.drop_constraint(fk["name"], "cartridges", type_="foreignkey")
        if "ix_cartridges_printer_id" in _indexes("cartridges"):
            op.drop_index("ix_cartridges_printer_id", table_name="cartridges")
        cols = _columns("cartridges")
        if "compatible_printer_models" in cols:
            op.drop_column("cartridges", "compatible_printer_models")
        if "printer_id" in cols:
            op.drop_column("cartridges", "printer_id")
    if "users" in tables:
        cols = _columns("users")
        for name in ("last_login_at", "totp_enabled", "totp_secret_encrypted", "locked_until", "failed_login_attempts"):
            if name in cols:
                op.drop_column("users", name)
    if "recovery_codes" in tables:
        if "ix_recovery_codes_user_id" in _indexes("recovery_codes"):
            op.drop_index("ix_recovery_codes_user_id", table_name="recovery_codes")
        op.drop_table("recovery_codes")
