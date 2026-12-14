"""Prevent duplicate carpool publication at the same vehicle departure.

Revision ID: 0004_carpool_publish_retry
Revises: 0003_carpool
"""
from alembic import op

revision = "0004_carpool_publish_retry"
down_revision = "0003_carpool"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint("uq_carpool_driver_vehicle_departure", "carpool_trips",
                                ["driver_id", "vehicle_id", "departure_at"])


def downgrade():
    op.drop_constraint("uq_carpool_driver_vehicle_departure", "carpool_trips", type_="unique")
