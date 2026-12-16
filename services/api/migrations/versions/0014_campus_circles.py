"""Opt-in weekly campus groups, with independently booked trips."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0014_campus_circles"
down_revision = "0013_campus_request"


def upgrade():
    op.create_table("campus_circles",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False, unique=True),
        sa.Column("origin", JSONB, nullable=False),
        sa.Column("campus", JSONB, nullable=False),
        sa.Column("dates", JSONB, nullable=False),
        sa.Column("simulated", sa.Boolean(), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False, index=True))
    op.create_table("campus_members",
        sa.Column("circle_id", sa.UUID(), sa.ForeignKey("campus_circles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True),
        sa.Column("volunteer", sa.Boolean(), nullable=False))
    op.add_column("carpool_trips", sa.Column("circle_id", sa.UUID(), sa.ForeignKey("campus_circles.id", ondelete="SET NULL")))
    op.create_index("ix_carpool_trips_circle_id", "carpool_trips", ["circle_id"])


def downgrade():
    op.drop_column("carpool_trips", "circle_id")
    op.drop_table("campus_members")
    op.drop_table("campus_circles")
