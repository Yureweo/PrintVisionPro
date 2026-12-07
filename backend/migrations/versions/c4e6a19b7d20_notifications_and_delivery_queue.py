"""Add persistent in-app notifications and delivery queue."""
from alembic import op
import sqlalchemy as sa
revision="c4e6a19b7d20"
down_revision="a1d4c9e7f203"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("notifications",
      sa.Column("id",sa.BigInteger(),primary_key=True),
      sa.Column("recipient_user_id",sa.Integer(),nullable=False),
      sa.Column("dedupe_key",sa.String(190),nullable=False,unique=True),
      sa.Column("severity",sa.Enum("info","warning","critical",name="notification_severity"),nullable=False),
      sa.Column("title",sa.String(180),nullable=False),
      sa.Column("message",sa.Text(),nullable=False),
      sa.Column("entity_type",sa.String(80),nullable=True),
      sa.Column("entity_id",sa.String(80),nullable=True),
      sa.Column("read_at",sa.DateTime(),nullable=True),
      sa.Column("created_at",sa.DateTime(),nullable=False),
      sa.ForeignKeyConstraint(["recipient_user_id"],["users.id"],ondelete="CASCADE"))
    op.create_index("ix_notifications_recipient_user_id","notifications",["recipient_user_id"])
    op.create_index("ix_notifications_created_at","notifications",["created_at"])
    op.create_table("notification_deliveries",
      sa.Column("id",sa.BigInteger(),primary_key=True),
      sa.Column("notification_id",sa.BigInteger(),nullable=False),
      sa.Column("channel",sa.String(20),nullable=False),
      sa.Column("status",sa.String(20),nullable=False),
      sa.Column("attempt_count",sa.Integer(),nullable=False),
      sa.Column("last_error",sa.String(500),nullable=True),
      sa.Column("next_attempt_at",sa.DateTime(),nullable=False),
      sa.Column("delivered_at",sa.DateTime(),nullable=True),
      sa.Column("created_at",sa.DateTime(),nullable=False),
      sa.ForeignKeyConstraint(["notification_id"],["notifications.id"],ondelete="CASCADE"),
      sa.UniqueConstraint("notification_id","channel",name="uq_notification_delivery_channel"))
    op.create_index("ix_notification_deliveries_due","notification_deliveries",["status","next_attempt_at"])
    op.create_table("notification_preferences",
      sa.Column("id",sa.Integer(),primary_key=True),
      sa.Column("user_id",sa.Integer(),nullable=False),
      sa.Column("channel",sa.String(20),nullable=False),
      sa.Column("enabled",sa.Boolean(),nullable=False),
      sa.ForeignKeyConstraint(["user_id"],["users.id"],ondelete="CASCADE"),
      sa.UniqueConstraint("user_id","channel",name="uq_notification_preference"))

def downgrade():
    op.drop_table("notification_preferences")
    op.drop_index("ix_notification_deliveries_due",table_name="notification_deliveries")
    op.drop_table("notification_deliveries")
    op.drop_index("ix_notifications_created_at",table_name="notifications")
    op.drop_index("ix_notifications_recipient_user_id",table_name="notifications")
    op.drop_table("notifications")
