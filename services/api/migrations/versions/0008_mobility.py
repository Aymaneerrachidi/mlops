from alembic import op
from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from app.models import Ticket, Audit

revision = '0008_mobility'
down_revision = '0007_model_monitoring'


def upgrade():
    op.add_column('vehicles', Column('category', String(16), server_default='voiture', nullable=False))
    op.add_column('ride_quotes', Column('options', JSONB, server_default='{}', nullable=False))
    op.add_column('rides', Column('scheduled_at', DateTime(timezone=True), nullable=True))
    op.add_column('rides', Column('paid_at', DateTime(timezone=True), nullable=True))
    op.add_column('rides', Column('attempts', Integer, server_default='0', nullable=False))
    op.add_column('rides', Column('sharing', String(64), nullable=True))
    op.add_column('rides', Column('share_until', DateTime(timezone=True), nullable=True))
    op.add_column('rides', Column('tracking', JSONB, nullable=True))
    op.add_column('rides', Column('declined', JSONB, server_default='[]', nullable=False))
    op.add_column('carpool_trips', Column('stops', JSONB, server_default='[]', nullable=False))
    op.add_column('carpool_bookings', Column('quantity', Integer, server_default='1', nullable=False))
    op.add_column('carpool_bookings', Column('paid_at', DateTime(timezone=True), nullable=True))
    op.add_column('users', Column('places', JSONB, server_default='{}', nullable=False))
    op.add_column('users', Column('reset_hash', String(64), nullable=True))
    op.add_column('users', Column('reset_until', DateTime(timezone=True), nullable=True))
    op.add_column('booking_messages', Column('nonce', String(80), nullable=True))
    Ticket.__table__.create(op.get_bind())
    Audit.__table__.create(op.get_bind())
    op.execute("UPDATE carpool_trips SET status='published' WHERE status='open' AND driver_is_simulated AND conditions='Démonstration uniquement'")


def downgrade():
    op.drop_table('admin_audit')
    op.drop_table('tickets')
    op.drop_column('booking_messages', 'nonce')
    op.drop_column('users', 'reset_until')
    op.drop_column('users', 'reset_hash')
    op.drop_column('users', 'places')
    op.drop_column('carpool_bookings', 'paid_at')
    op.drop_column('carpool_bookings', 'quantity')
    op.drop_column('carpool_trips', 'stops')
    op.drop_column('rides', 'declined')
    op.drop_column('rides', 'tracking')
    op.drop_column('rides', 'share_until')
    op.drop_column('rides', 'sharing')
    op.drop_column('rides', 'attempts')
    op.drop_column('rides', 'paid_at')
    op.drop_column('rides', 'scheduled_at')
    op.drop_column('ride_quotes', 'options')
    op.drop_column('vehicles', 'category')
