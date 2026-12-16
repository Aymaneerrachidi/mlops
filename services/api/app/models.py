import enum
import uuid
from datetime import datetime

from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Role(str, enum.Enum):
    passenger = "passenger"
    driver = "driver"
    admin = "admin"


class PilotInvitation(Base):
    __tablename__ = "pilot_invitations"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    allows_driver: Mapped[bool] = mapped_column(Boolean)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Card(Base):
    __tablename__ = "verification_cards"
    owner = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    purpose = mapped_column(String(16), primary_key=True)
    digest = mapped_column(String(64), nullable=False, unique=True)
    subject = mapped_column(UUID(as_uuid=True), nullable=True)
    expires = mapped_column(DateTime(timezone=True), nullable=False)


class User(Base):
    avatar = mapped_column(Text, nullable=True, deferred=True)
    demo_key = mapped_column(String(48), nullable=True, unique=True)
    campus_request = mapped_column(JSONB(none_as_null=True), nullable=True)
    student_pass = mapped_column(JSONB, nullable=True)
    student_proof = mapped_column(Text, nullable=True, deferred=True)
    preferences = mapped_column(JSONB, server_default='{}', nullable=False)
    community = mapped_column(String(80), nullable=True)
    device_token = mapped_column(String(200), nullable=True)
    places = mapped_column(JSONB, server_default='{}', nullable=False)
    reset_hash = mapped_column(String(64), nullable=True)
    reset_until = mapped_column(DateTime(timezone=True), nullable=True)
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    roles: Mapped[list["UserRole"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"))
    user: Mapped[User] = relationship(back_populates="roles")


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Vehicle(Base):
    category = mapped_column(String(16), server_default='voiture', nullable=False)
    __tablename__ = "vehicles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plate: Mapped[str] = mapped_column(String(32), unique=True)
    make: Mapped[str] = mapped_column(String(80))
    model: Mapped[str] = mapped_column(String(80))
    seats: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DriverAvailability(Base):
    __tablename__ = "driver_availability"
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    position_source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PricingParameters(Base):
    __tablename__ = "pricing_parameters"
    version: Mapped[str] = mapped_column(String(40), primary_key=True)
    base_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    per_km_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    per_minute_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    quote_valid_minutes: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class RideQuote(Base):
    options = mapped_column(JSONB, server_default='{}', nullable=False)
    __tablename__ = "ride_quotes"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    passenger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    origin_label: Mapped[str] = mapped_column(String(160))
    destination_label: Mapped[str] = mapped_column(String(160))
    origin_latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    origin_longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    destination_latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    destination_longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    origin_source: Mapped[str] = mapped_column(String(20))
    destination_source: Mapped[str] = mapped_column(String(20))
    route_provider: Mapped[str] = mapped_column(String(80))
    route_distance_m: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    route_duration_s: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    route_geometry: Mapped[dict] = mapped_column(JSONB)
    route_steps: Mapped[list] = mapped_column(JSONB)
    pricing_version: Mapped[str] = mapped_column(ForeignKey("pricing_parameters.version"))
    base_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    distance_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    duration_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Ride(Base):
    demo_mode = mapped_column(String(16), nullable=True)
    trusted = mapped_column(String(36), nullable=True)
    scheduled_at = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at = mapped_column(DateTime(timezone=True), nullable=True)
    attempts = mapped_column(Integer, server_default='0', nullable=False)
    sharing = mapped_column(String(64), nullable=True)
    share_until = mapped_column(DateTime(timezone=True), nullable=True)
    tracking = mapped_column(JSONB, nullable=True)
    declined = mapped_column(JSONB, server_default='[]', nullable=False)
    __tablename__ = "rides"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ride_quotes.id"), unique=True)
    passenger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    driver_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), index=True)
    driver_is_simulated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)


class RideEvent(Base):
    __tablename__ = "ride_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ride_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    from_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_status: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CampusCircle(Base):
    __tablename__ = "campus_circles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    origin: Mapped[dict] = mapped_column(JSONB)
    campus: Mapped[dict] = mapped_column(JSONB)
    dates: Mapped[list] = mapped_column(JSONB)
    simulated: Mapped[bool] = mapped_column(Boolean)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class CircleMember(Base):
    __tablename__ = "campus_members"
    circle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("campus_circles.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    volunteer: Mapped[bool] = mapped_column(Boolean)


class CarpoolTrip(Base):
    circle_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("campus_circles.id", ondelete="SET NULL"), index=True)
    student_only = mapped_column(Boolean, server_default="false", nullable=False)
    community = mapped_column(String(80), nullable=True)
    series = mapped_column(String(36), nullable=True)
    stops = mapped_column(JSONB, server_default='[]', nullable=False)
    __tablename__ = "carpool_trips"
    __table_args__ = (UniqueConstraint("driver_id", "vehicle_id", "departure_at", name="uq_carpool_driver_vehicle_departure"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id"))
    origin_label: Mapped[str] = mapped_column(String(160))
    origin_latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    origin_longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    origin_source: Mapped[str] = mapped_column(String(20))
    destination_label: Mapped[str] = mapped_column(String(160))
    destination_latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    destination_longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    destination_source: Mapped[str] = mapped_column(String(20))
    departure_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    seats_total: Mapped[int] = mapped_column(Integer)
    estimated_cost_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    contribution_mad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    share_rule_version: Mapped[str] = mapped_column(String(40))
    conditions: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), index=True)
    driver_is_simulated: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CarpoolBooking(Base):
    quantity = mapped_column(Integer, server_default='1', nullable=False)
    paid_at = mapped_column(DateTime(timezone=True), nullable=True)
    __tablename__ = "carpool_bookings"
    __table_args__ = (UniqueConstraint("trip_id", "passenger_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carpool_trips.id", ondelete="CASCADE"), index=True)
    passenger_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)


class CarpoolEvent(Base):
    __tablename__ = "carpool_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carpool_trips.id", ondelete="CASCADE"), index=True)
    booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("carpool_bookings.id", ondelete="CASCADE"), nullable=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BookingMessage(Base):
    nonce = mapped_column(String(80), nullable=True)
    __tablename__ = "booking_messages"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ride_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rides.id", ondelete="CASCADE"), nullable=True, index=True)
    carpool_booking_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("carpool_bookings.id", ondelete="CASCADE"), nullable=True, index=True)
    sender_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    recipient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Notification(Base):
    push_state = mapped_column(String(24), nullable=True)
    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(160))
    target_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RideRating(Base):
    __tablename__ = "ride_ratings"
    __table_args__ = (UniqueConstraint("ride_id", "author_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ride_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    recipient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    score: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FuelReading(Base):
    __tablename__ = "fuel_readings"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    fuel_type: Mapped[str] = mapped_column(String(30))
    price_mad_per_litre: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_name: Mapped[str] = mapped_column(String(160))
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    evidence_kind: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarpoolRating(Base):
    __tablename__ = "carpool_ratings"
    __table_args__ = (UniqueConstraint("booking_id", "author_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("carpool_bookings.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    recipient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    score: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelPrediction(Base):
    __tablename__ = "model_predictions"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    domain: Mapped[str] = mapped_column(String(32))
    served_version: Mapped[str] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(40))
    features: Mapped[dict] = mapped_column(JSONB)
    predicted_minutes: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actual_minutes: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    actual_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actual_source_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Ticket(Base):
    __tablename__ = "tickets"
    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject = mapped_column(String(30), nullable=False)
    body = mapped_column(String(1500), nullable=False)
    answer = mapped_column(String(1500))
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())


class Audit(Base):
    __tablename__ = "admin_audit"
    id = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor = mapped_column(UUID(as_uuid=True), nullable=False)
    action = mapped_column(String(250), nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())
