"""Carpool trips, bookings and audit events.

Revision ID: 0003_carpool
Revises: fc257b0cdc88
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_carpool"
down_revision = "fc257b0cdc88"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("carpool_trips",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("driver_id", sa.UUID(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("vehicle_id", sa.UUID(), sa.ForeignKey("vehicles.id"), nullable=False),
        sa.Column("origin_label", sa.String(160), nullable=False),
        sa.Column("origin_latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("origin_longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("origin_source", sa.String(20), nullable=False),
        sa.Column("destination_label", sa.String(160), nullable=False),
        sa.Column("destination_latitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("destination_longitude", sa.Numeric(9, 6), nullable=False),
        sa.Column("destination_source", sa.String(20), nullable=False),
        sa.Column("departure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("seats_total", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_mad", sa.Numeric(10, 2), nullable=False),
        sa.Column("contribution_mad", sa.Numeric(10, 2), nullable=False),
        sa.Column("share_rule_version", sa.String(40), nullable=False),
        sa.Column("conditions", sa.String(1000), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("driver_is_simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)))
    op.create_index("ix_carpool_trips_driver_id", "carpool_trips", ["driver_id"])
    op.create_index("ix_carpool_trips_departure_at", "carpool_trips", ["departure_at"])
    op.create_index("ix_carpool_trips_status", "carpool_trips", ["status"])
    op.execute("CREATE INDEX ix_carpool_origin_geo ON carpool_trips USING GIST ((ST_SetSRID(ST_MakePoint(origin_longitude, origin_latitude), 4326)::geography))")
    op.execute("CREATE INDEX ix_carpool_destination_geo ON carpool_trips USING GIST ((ST_SetSRID(ST_MakePoint(destination_longitude, destination_latitude), 4326)::geography))")
    op.create_table("carpool_bookings",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("trip_id", sa.UUID(), sa.ForeignKey("carpool_trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("passenger_id", sa.UUID(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancellation_reason", sa.String(240)),
        sa.UniqueConstraint("trip_id", "passenger_id"))
    op.create_index("ix_carpool_bookings_trip_id", "carpool_bookings", ["trip_id"])
    op.create_index("ix_carpool_bookings_passenger_id", "carpool_bookings", ["passenger_id"])
    op.create_index("ix_carpool_bookings_status", "carpool_bookings", ["status"])
    op.create_table("carpool_events",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("trip_id", sa.UUID(), sa.ForeignKey("carpool_trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("booking_id", sa.UUID(), sa.ForeignKey("carpool_bookings.id", ondelete="CASCADE")),
        sa.Column("actor_id", sa.UUID(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("reason", sa.String(240)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_carpool_events_trip_id", "carpool_events", ["trip_id"])


def downgrade():
    op.drop_table("carpool_events")
    op.drop_table("carpool_bookings")
    op.drop_table("carpool_trips")
