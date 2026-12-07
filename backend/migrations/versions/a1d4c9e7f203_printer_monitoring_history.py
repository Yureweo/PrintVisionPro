"""Add printer monitoring configuration, capability and status history."""
from alembic import op
import sqlalchemy as sa
revision="a1d4c9e7f203"
down_revision="6c1e9b0f2a41"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("printer_monitoring_configs",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("printer_id",sa.Integer(),nullable=False,unique=True),
        sa.Column("protocol",sa.Enum("snmpv3","snmpv2c","ipp",name="monitoring_protocol"),nullable=False),
        sa.Column("port",sa.Integer(),nullable=False,server_default="161"),
        sa.Column("username",sa.String(120),nullable=True),
        sa.Column("auth_protocol",sa.String(30),nullable=True),
        sa.Column("auth_key_encrypted",sa.Text(),nullable=True),
        sa.Column("privacy_protocol",sa.String(30),nullable=True),
        sa.Column("privacy_key_encrypted",sa.Text(),nullable=True),
        sa.Column("community_encrypted",sa.Text(),nullable=True),
        sa.Column("enabled",sa.Boolean(),nullable=False,server_default=sa.false()),
        sa.Column("timeout_seconds",sa.Integer(),nullable=False,server_default="3"),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.Column("updated_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["printer_id"],["printers.id"],ondelete="CASCADE"))
    op.create_table("printer_status_history",
        sa.Column("id",sa.BigInteger(),primary_key=True),
        sa.Column("printer_id",sa.Integer(),nullable=False),
        sa.Column("status",sa.String(24),nullable=False),
        sa.Column("metrics",sa.JSON(),nullable=False),
        sa.Column("error_code",sa.String(120),nullable=True),
        sa.Column("error_description",sa.String(500),nullable=True),
        sa.Column("collected_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["printer_id"],["printers.id"],ondelete="CASCADE"))
    op.create_index("ix_printer_status_history_printer_id","printer_status_history",["printer_id"])
    op.create_index("ix_printer_status_history_collected_at","printer_status_history",["collected_at"])
    op.create_table("printer_capabilities",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("printer_id",sa.Integer(),nullable=False),
        sa.Column("capability",sa.String(120),nullable=False),
        sa.Column("supported",sa.Boolean(),nullable=False),
        sa.Column("details",sa.JSON(),nullable=True),
        sa.Column("checked_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["printer_id"],["printers.id"],ondelete="CASCADE"),
        sa.UniqueConstraint("printer_id","capability",name="uq_printer_capability"))

def downgrade():
    op.drop_table("printer_capabilities")
    op.drop_index("ix_printer_status_history_collected_at",table_name="printer_status_history")
    op.drop_index("ix_printer_status_history_printer_id",table_name="printer_status_history")
    op.drop_table("printer_status_history")
    op.drop_table("printer_monitoring_configs")
    sa.Enum(name="monitoring_protocol").drop(op.get_bind(),checkfirst=True)
