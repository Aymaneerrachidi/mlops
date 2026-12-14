"""Messages, notifications, ratings and dated fuel readings."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_engagement_admin"
down_revision = "0004_carpool_publish_retry"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("booking_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ride_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rides.id", ondelete="CASCADE"), nullable=True),
        sa.Column("carpool_booking_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("carpool_bookings.id", ondelete="CASCADE"), nullable=True),
        sa.Column("sender_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("body", sa.String(2000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("(ride_id IS NOT NULL) <> (carpool_booking_id IS NOT NULL)", name="ck_message_one_booking"))
    op.create_index("ix_booking_messages_ride_id", "booking_messages", ["ride_id"])
    op.create_index("ix_booking_messages_carpool_booking_id", "booking_messages", ["carpool_booking_id"])
    op.create_table("notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False), sa.Column("title", sa.String(160), nullable=False),
        sa.Column("target_type", sa.String(24), nullable=True), sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_table("ride_ratings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ride_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rides.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False), sa.Column("comment", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("ride_id", "author_id", name="uq_ride_rating_author"),
        sa.CheckConstraint("score BETWEEN 1 AND 5", name="ck_ride_rating_score"))
    op.create_index("ix_ride_ratings_ride_id", "ride_ratings", ["ride_id"])
    op.create_table("fuel_readings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("fuel_type", sa.String(30), nullable=False),
        sa.Column("price_mad_per_litre", sa.Numeric(10, 3), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_name", sa.String(160), nullable=False), sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("evidence_kind", sa.String(20), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("price_mad_per_litre > 0", name="ck_fuel_price_positive"))


def downgrade():
    op.drop_table("fuel_readings")
    op.drop_index("ix_ride_ratings_ride_id", "ride_ratings")
    op.drop_table("ride_ratings")
    op.drop_index("ix_notifications_user_id", "notifications")
    op.drop_table("notifications")
    op.drop_index("ix_booking_messages_carpool_booking_id", "booking_messages")
    op.drop_index("ix_booking_messages_ride_id", "booking_messages")
    op.drop_table("booking_messages")
