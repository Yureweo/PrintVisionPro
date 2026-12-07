"""Add warehouse thresholds, alert state and persistent settings."""
from alembic import op
import sqlalchemy as sa
revision="d7a2f9c1b604"
down_revision="c4e6a19b7d20"
branch_labels=None
depends_on=None

def upgrade():
 op.create_table("warehouse_thresholds",
  sa.Column("id",sa.Integer(),primary_key=True),
  sa.Column("cartridge_model",sa.String(120),nullable=False),
  sa.Column("color",sa.String(20),nullable=False),
  sa.Column("minimum_stock",sa.Integer(),nullable=False,server_default="0"),
  sa.Column("compatible_printer_models",sa.JSON(),nullable=True),
  sa.Column("refill_deadline_days",sa.Integer(),nullable=False,server_default="14"),
  sa.Column("updated_at",sa.DateTime(),nullable=False),
  sa.UniqueConstraint("cartridge_model","color",name="uq_warehouse_threshold_model_color"))
 op.create_table("warehouse_alerts",
  sa.Column("id",sa.Integer(),primary_key=True),
  sa.Column("alert_key",sa.String(190),nullable=False,unique=True),
  sa.Column("cartridge_model",sa.String(120),nullable=False),
  sa.Column("color",sa.String(20),nullable=False),
  sa.Column("available_stock",sa.Integer(),nullable=False),
  sa.Column("status",sa.String(20),nullable=False),
  sa.Column("created_at",sa.DateTime(),nullable=False),
  sa.Column("resolved_at",sa.DateTime(),nullable=True))
 op.create_table("system_settings",
  sa.Column("id",sa.Integer(),primary_key=True),
  sa.Column("key",sa.String(120),nullable=False,unique=True),
  sa.Column("value_json",sa.JSON(),nullable=False),
  sa.Column("updated_by",sa.Integer(),nullable=True),
  sa.Column("updated_at",sa.DateTime(),nullable=False),
  sa.ForeignKeyConstraint(["updated_by"],["users.id"],ondelete="SET NULL"))

def downgrade():
 op.drop_table("system_settings")
 op.drop_table("warehouse_alerts")
 op.drop_table("warehouse_thresholds")
