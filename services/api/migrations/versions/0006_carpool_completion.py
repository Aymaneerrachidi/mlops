"""Record completed carpools and participant ratings."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_carpool_completion"
down_revision = "0005_engagement_admin"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("carpool_trips", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table("carpool_ratings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("booking_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("carpool_bookings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("booking_id", "author_id", name="uq_carpool_rating_author"),
        sa.CheckConstraint("score BETWEEN 1 AND 5", name="ck_carpool_rating_score"))
    op.create_index("ix_carpool_ratings_booking_id", "carpool_ratings", ["booking_id"])


def downgrade():
    op.drop_index("ix_carpool_ratings_booking_id", "carpool_ratings")
    op.drop_table("carpool_ratings")
    op.drop_column("carpool_trips", "completed_at")
