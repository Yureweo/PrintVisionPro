"""Employee profile, direct permissions, printer assignments and invitations."""
from alembic import op
import sqlalchemy as sa
revision="6c1e9b0f2a41"
down_revision="b2434a4de4ef"
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("department",sa.String(120),nullable=True))
        b.add_column(sa.Column("slack_username",sa.String(80),nullable=True))
    op.create_table("user_permissions",
        sa.Column("user_id",sa.Integer(),nullable=False),
        sa.Column("permission_id",sa.Integer(),nullable=False),
        sa.ForeignKeyConstraint(["user_id"],["users.id"],ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["permission_id"],["permissions.id"],ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id","permission_id"))
    op.create_table("printer_assignments",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("user_id",sa.Integer(),nullable=False),
        sa.Column("printer_id",sa.Integer(),nullable=False),
        sa.Column("assigned_by",sa.Integer(),nullable=True),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["user_id"],["users.id"],ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["printer_id"],["printers.id"],ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_by"],["users.id"],ondelete="SET NULL"),
        sa.UniqueConstraint("user_id","printer_id",name="uq_printer_assignment"))
    op.create_index("ix_printer_assignments_user_id","printer_assignments",["user_id"])
    op.create_index("ix_printer_assignments_printer_id","printer_assignments",["printer_id"])
    op.create_table("invitation_tokens",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("user_id",sa.Integer(),nullable=False),
        sa.Column("token_hash",sa.String(64),nullable=False,unique=True),
        sa.Column("expires_at",sa.DateTime(),nullable=False),
        sa.Column("used_at",sa.DateTime(),nullable=True),
        sa.Column("revoked_at",sa.DateTime(),nullable=True),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.ForeignKeyConstraint(["user_id"],["users.id"],ondelete="CASCADE"))
    op.create_index("ix_invitation_tokens_user_id","invitation_tokens",["user_id"])

def downgrade():
    op.drop_index("ix_invitation_tokens_user_id",table_name="invitation_tokens")
    op.drop_table("invitation_tokens")
    op.drop_index("ix_printer_assignments_printer_id",table_name="printer_assignments")
    op.drop_index("ix_printer_assignments_user_id",table_name="printer_assignments")
    op.drop_table("printer_assignments")
    op.drop_table("user_permissions")
    with op.batch_alter_table("users") as b:
        b.drop_column("slack_username")
        b.drop_column("department")
