import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .carpool_rules import SHARE_RULE_VERSION, maximum_contribution
from .db import get_db
from .auth_dependencies import current_user, require_role
from .models import CarpoolBooking, CarpoolEvent, CarpoolTrip, Notification, Role, User, Vehicle
from .rides import PositionIn

router = APIRouter(prefix="/carpools", tags=["Covoiturage"])
booking_router = APIRouter(prefix="/carpool-bookings", tags=["Covoiturage"])
CASABLANCA = ZoneInfo("Africa/Casablanca")


class TripIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: PositionIn
    destination: PositionIn
    departure_local: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    seats: int = Field(ge=1, le=8)
    vehicle_id: uuid.UUID
    estimated_cost_mad: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    contribution_mad: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    conditions: str = Field(default="", max_length=1000)


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=240)


def local_to_utc(value: str) -> datetime:
    try:
        local = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise HTTPException(422, "Date et heure invalides") from None
    first = local.replace(tzinfo=CASABLANCA, fold=0)
    second = local.replace(tzinfo=CASABLANCA, fold=1)
    if first.utcoffset() != second.utcoffset():
        raise HTTPException(422, "Heure locale ambiguë ou inexistante à Casablanca")
    utc = first.astimezone(timezone.utc)
    if utc.astimezone(CASABLANCA).replace(tzinfo=None) != local:
        raise HTTPException(422, "Heure locale inexistante à Casablanca")
    return utc


def accepted_count(db: Session, trip_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(CarpoolBooking).where(
        CarpoolBooking.trip_id == trip_id, CarpoolBooking.status.in_(["accepted", "completed"]))) or 0


def add_event(db: Session, trip: CarpoolTrip, actor: User, action: str,
              booking: CarpoolBooking | None = None, reason: str | None = None):
    db.add(CarpoolEvent(trip_id=trip.id, booking_id=booking.id if booking else None,
                        actor_id=actor.id, action=action, reason=reason))
    if booking is not None:
        recipient = trip.driver_id if actor.id == booking.passenger_id else booking.passenger_id
        db.add(Notification(user_id=recipient, kind="carpool_status", title=f"Réservation : {action}",
                            target_type="carpool", target_id=booking.id))


def locked_trip(db: Session, trip_id: uuid.UUID) -> CarpoolTrip:
    trip = db.scalar(select(CarpoolTrip).where(CarpoolTrip.id == trip_id).with_for_update())
    if trip is None:
        raise HTTPException(404, "Covoiturage introuvable")
    return trip


def booking_out(db: Session, booking: CarpoolBooking) -> dict:
    passenger = db.get(User, booking.passenger_id)
    events = db.scalars(select(CarpoolEvent).where(CarpoolEvent.booking_id == booking.id)
                        .order_by(CarpoolEvent.created_at, CarpoolEvent.id)).all()
    return {"id": str(booking.id), "trip_id": str(booking.trip_id), "passenger_id": str(booking.passenger_id),
            "passenger_name": passenger.full_name, "status": booking.status,
            "created_at": booking.created_at.isoformat(),
            "decided_at": booking.decided_at.isoformat() if booking.decided_at else None,
            "cancelled_at": booking.cancelled_at.isoformat() if booking.cancelled_at else None,
            "cancellation_reason": booking.cancellation_reason,
            "events": [{"action": event.action, "reason": event.reason,
                        "created_at": event.created_at.isoformat()} for event in events]}


def trip_out(db: Session, trip: CarpoolTrip, viewer: User) -> dict:
    driver = db.get(User, trip.driver_id)
    vehicle = db.get(Vehicle, trip.vehicle_id)
    count = accepted_count(db, trip.id)
    bookings = db.scalars(select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id)
                          .order_by(CarpoolBooking.created_at)).all() if viewer.id == trip.driver_id else db.scalars(
                          select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id,
                                                        CarpoolBooking.passenger_id == viewer.id)).all()
    events = db.scalars(select(CarpoolEvent).where(CarpoolEvent.trip_id == trip.id,
                        CarpoolEvent.booking_id.is_(None)).order_by(CarpoolEvent.created_at, CarpoolEvent.id)).all()
    return {"id": str(trip.id), "driver_id": str(trip.driver_id), "driver_name": driver.full_name,
            "driver_is_simulated": trip.driver_is_simulated,
            "vehicle": {"id": str(vehicle.id), "make": vehicle.make, "model": vehicle.model,
                        "plate": vehicle.plate, "seats": vehicle.seats},
            "origin": {"label": trip.origin_label, "latitude": float(trip.origin_latitude),
                       "longitude": float(trip.origin_longitude), "source": trip.origin_source},
            "destination": {"label": trip.destination_label, "latitude": float(trip.destination_latitude),
                            "longitude": float(trip.destination_longitude), "source": trip.destination_source},
            "departure_at": trip.departure_at.isoformat(), "seats_total": trip.seats_total,
            "seats_accepted": count, "seats_remaining": trip.seats_total - count,
            "cost_share": {"estimated_cost_mad": float(trip.estimated_cost_mad),
                           "contribution_mad": float(trip.contribution_mad),
                           "maximum_contribution_mad": float(maximum_contribution(trip.estimated_cost_mad, trip.seats_total)),
                           "version": trip.share_rule_version, "currency": "MAD",
                           "cost_source": "driver_declared", "kind": "cost_share_not_fare"},
            "conditions": trip.conditions, "status": trip.status, "created_at": trip.created_at.isoformat(),
            "cancelled_at": trip.cancelled_at.isoformat() if trip.cancelled_at else None,
            "completed_at": trip.completed_at.isoformat() if trip.completed_at else None,
            "bookings": [booking_out(db, item) for item in bookings],
            "events": [{"action": event.action, "reason": event.reason,
                        "created_at": event.created_at.isoformat()} for event in events]}


@router.post("", status_code=201)
def publish(data: TripIn, response: Response, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    departure = local_to_utc(data.departure_local)
    if abs(data.origin.latitude - data.destination.latitude) < 0.00001 and abs(data.origin.longitude - data.destination.longitude) < 0.00001:
        raise HTTPException(422, "Départ et destination doivent différer")
    vehicle = db.get(Vehicle, data.vehicle_id)
    if vehicle is None or vehicle.driver_id != user.id or not vehicle.is_active:
        raise HTTPException(403, "Véhicule non autorisé")
    if data.seats > vehicle.seats:
        raise HTTPException(422, "Les places dépassent la capacité du véhicule")
    ceiling = maximum_contribution(data.estimated_cost_mad, data.seats)
    if data.contribution_mad > ceiling:
        raise HTTPException(422, f"Contribution supérieure au plafond de partage ({ceiling} MAD)")
    def same_publication(existing: CarpoolTrip) -> bool:
        return (existing.origin_label == data.origin.label.strip()
                and existing.destination_label == data.destination.label.strip()
                and existing.origin_latitude == Decimal(str(data.origin.latitude))
                and existing.origin_longitude == Decimal(str(data.origin.longitude))
                and existing.destination_latitude == Decimal(str(data.destination.latitude))
                and existing.destination_longitude == Decimal(str(data.destination.longitude))
                and existing.origin_source == data.origin.source and existing.destination_source == data.destination.source
                and existing.seats_total == data.seats and existing.estimated_cost_mad == data.estimated_cost_mad
                and existing.contribution_mad == data.contribution_mad and existing.conditions == data.conditions.strip())
    def existing_publication() -> CarpoolTrip | None:
        return db.scalar(select(CarpoolTrip).where(CarpoolTrip.driver_id == user.id,
            CarpoolTrip.vehicle_id == vehicle.id, CarpoolTrip.departure_at == departure))
    existing = existing_publication()
    if existing:
        if not same_publication(existing):
            raise HTTPException(409, "Un autre trajet utilise déjà ce véhicule à cet horaire")
        response.status_code = 200
        return trip_out(db, existing, user)
    if departure <= datetime.now(timezone.utc):
        raise HTTPException(422, "Le départ doit être dans le futur")
    trip = CarpoolTrip(driver_id=user.id, vehicle_id=vehicle.id,
        origin_label=data.origin.label.strip(), origin_latitude=Decimal(str(data.origin.latitude)),
        origin_longitude=Decimal(str(data.origin.longitude)), origin_source=data.origin.source,
        destination_label=data.destination.label.strip(), destination_latitude=Decimal(str(data.destination.latitude)),
        destination_longitude=Decimal(str(data.destination.longitude)), destination_source=data.destination.source,
        departure_at=departure, seats_total=data.seats, estimated_cost_mad=data.estimated_cost_mad,
        contribution_mad=data.contribution_mad, share_rule_version=SHARE_RULE_VERSION,
        conditions=data.conditions.strip(), status="published", driver_is_simulated=user.is_simulated)
    db.add(trip)
    try:
        db.flush(); add_event(db, trip, user, "published")
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = existing_publication()
        if existing and same_publication(existing):
            response.status_code = 200
            return trip_out(db, existing, user)
        raise HTTPException(409, "Un autre trajet utilise déjà ce véhicule à cet horaire") from None
    db.refresh(trip)
    return trip_out(db, trip, user)


@router.get("/search")
def search(origin_latitude: float = Query(ge=-90, le=90), origin_longitude: float = Query(ge=-180, le=180),
           destination_latitude: float = Query(ge=-90, le=90), destination_longitude: float = Query(ge=-180, le=180),
           radius_m: int = Query(default=3000, ge=100, le=20000), departure_day: date | None = None,
           departure_after_local: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$"),
           user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    day_start = local_to_utc(f"{departure_day.isoformat()}T00:00") if departure_day else now
    day_end = local_to_utc(f"{(departure_day + timedelta(days=1)).isoformat()}T00:00") if departure_day else None
    if departure_after_local:
        day_start = max(day_start, local_to_utc(departure_after_local))
    rows = db.execute(text("""
        SELECT id FROM carpool_trips
        WHERE status = 'published' AND departure_at > :now AND departure_at >= :day_start
          AND (:day_end IS NULL OR departure_at < :day_end)
          AND ST_DWithin(ST_SetSRID(ST_MakePoint(origin_longitude, origin_latitude), 4326)::geography,
                         ST_SetSRID(ST_MakePoint(:origin_lon, :origin_lat), 4326)::geography, :radius)
          AND ST_DWithin(ST_SetSRID(ST_MakePoint(destination_longitude, destination_latitude), 4326)::geography,
                         ST_SetSRID(ST_MakePoint(:destination_lon, :destination_lat), 4326)::geography, :radius)
        ORDER BY departure_at LIMIT 50
    """), {"now": now, "day_start": day_start, "day_end": day_end, "origin_lon": origin_longitude,
           "origin_lat": origin_latitude, "destination_lon": destination_longitude,
           "destination_lat": destination_latitude, "radius": radius_m}).all()
    trips = [db.get(CarpoolTrip, row.id) for row in rows]
    return [trip_out(db, trip, user) for trip in trips if accepted_count(db, trip.id) < trip.seats_total]


@router.get("/mine")
def mine(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    trips = db.scalars(select(CarpoolTrip).where(CarpoolTrip.driver_id == user.id)
                       .order_by(CarpoolTrip.departure_at.desc()).limit(50)).all()
    return [trip_out(db, trip, user) for trip in trips]


@router.get("/bookings/mine")
def my_bookings(user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    trip_ids = db.scalars(select(CarpoolBooking.trip_id).where(CarpoolBooking.passenger_id == user.id)
                          .order_by(CarpoolBooking.created_at.desc()).limit(50)).all()
    return [trip_out(db, db.get(CarpoolTrip, trip_id), user) for trip_id in trip_ids]


@router.get("/{trip_id}")
def get_trip(trip_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    trip = db.get(CarpoolTrip, trip_id)
    if trip is None:
        raise HTTPException(404, "Covoiturage introuvable")
    if trip.status != "published" and user.id != trip.driver_id and not db.scalar(select(CarpoolBooking.id).where(
            CarpoolBooking.trip_id == trip.id, CarpoolBooking.passenger_id == user.id)):
        raise HTTPException(403, "Accès refusé")
    return trip_out(db, trip, user)


@router.post("/{trip_id}/bookings")
def request_booking(trip_id: uuid.UUID, response: Response,
                    user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    trip = locked_trip(db, trip_id)
    if trip.driver_id == user.id:
        raise HTTPException(403, "Impossible de réserver son propre trajet")
    existing = db.scalar(select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id,
                                                       CarpoolBooking.passenger_id == user.id))
    if existing:
        response.status_code = 200
        return booking_out(db, existing)
    if trip.status != "published" or trip.departure_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Trajet indisponible")
    if accepted_count(db, trip.id) >= trip.seats_total:
        raise HTTPException(409, "Plus de places disponibles")
    booking = CarpoolBooking(trip_id=trip.id, passenger_id=user.id, status="requested")
    db.add(booking); db.flush(); add_event(db, trip, user, "requested", booking)
    db.commit(); db.refresh(booking)
    response.status_code = 201
    return booking_out(db, booking)


@router.post("/{trip_id}/cancel")
def cancel_trip(trip_id: uuid.UUID, data: CancelIn, user: User = Depends(require_role(Role.driver)),
                db: Session = Depends(get_db)):
    trip = locked_trip(db, trip_id)
    if trip.driver_id != user.id:
        raise HTTPException(403, "Seul le conducteur du trajet peut l'annuler")
    if trip.status == "cancelled":
        return trip_out(db, trip, user)
    if trip.departure_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Le départ est passé")
    now = datetime.now(timezone.utc)
    trip.status = "cancelled"; trip.cancelled_at = now
    add_event(db, trip, user, "trip_cancelled", reason=data.reason.strip())
    bookings = db.scalars(select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id,
                         CarpoolBooking.status.in_(["requested", "accepted"]))).all()
    for booking in bookings:
        booking.status = "cancelled"; booking.cancelled_at = now
        booking.cancellation_reason = data.reason.strip()
        add_event(db, trip, user, "cancelled_by_driver", booking, data.reason.strip())
    db.commit(); db.refresh(trip)
    return trip_out(db, trip, user)


@router.post("/{trip_id}/complete")
def complete_trip(trip_id: uuid.UUID, user: User = Depends(require_role(Role.driver)),
                  db: Session = Depends(get_db)):
    trip = locked_trip(db, trip_id)
    if trip.driver_id != user.id:
        raise HTTPException(403, "Seul le conducteur du trajet peut le terminer")
    if trip.status != "published":
        raise HTTPException(409, "Trajet non publié")
    now = datetime.now(timezone.utc)
    if trip.departure_at > now:
        raise HTTPException(409, "Le départ est encore futur")
    trip.status = "completed"; trip.completed_at = now
    add_event(db, trip, user, "trip_completed")
    bookings = db.scalars(select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id,
                         CarpoolBooking.status.in_(["requested", "accepted"]))).all()
    for booking in bookings:
        if booking.status == "accepted":
            booking.status = "completed"
            add_event(db, trip, user, "completed", booking)
        else:
            booking.status = "refused"
            add_event(db, trip, user, "refused_at_departure", booking, "Demande non acceptée avant le départ")
    db.commit(); db.refresh(trip)
    return trip_out(db, trip, user)


def transition_booking(db: Session, booking_id: uuid.UUID, user: User, action: str,
                       reason: str | None = None) -> dict:
    # Always lock the trip first; all seat-changing paths use this order.
    trip_id = db.scalar(select(CarpoolBooking.trip_id).where(CarpoolBooking.id == booking_id))
    if trip_id is None:
        raise HTTPException(404, "Réservation introuvable")
    trip = locked_trip(db, trip_id)
    booking = db.scalar(select(CarpoolBooking).where(CarpoolBooking.id == booking_id).with_for_update())
    if action in ("accepted", "refused") and trip.driver_id != user.id:
        raise HTTPException(403, "Seul le conducteur peut décider")
    if action == "cancelled" and user.id not in (trip.driver_id, booking.passenger_id):
        raise HTTPException(403, "Accès refusé")
    if booking.status == action:
        return booking_out(db, booking)
    if trip.status != "published" or trip.departure_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Trajet indisponible")
    if action in ("accepted", "refused") and booking.status != "requested":
        raise HTTPException(409, "Seule une demande en attente peut être décidée")
    if action == "cancelled" and booking.status not in ("requested", "accepted"):
        raise HTTPException(409, "Réservation déjà terminée")
    if action == "accepted" and accepted_count(db, trip.id) >= trip.seats_total:
        raise HTTPException(409, "Plus de places disponibles")
    booking.status = action
    now = datetime.now(timezone.utc)
    if action in ("accepted", "refused"):
        booking.decided_at = now
    else:
        booking.cancelled_at = now; booking.cancellation_reason = reason
    add_event(db, trip, user, action, booking, reason)
    db.commit(); db.refresh(booking)
    return booking_out(db, booking)


@booking_router.post("/{booking_id}/accept")
def accept(booking_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return transition_booking(db, booking_id, user, "accepted")


@booking_router.post("/{booking_id}/refuse")
def refuse(booking_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return transition_booking(db, booking_id, user, "refused")


@booking_router.post("/{booking_id}/cancel")
def cancel_booking(booking_id: uuid.UUID, data: CancelIn, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    return transition_booking(db, booking_id, user, "cancelled", data.reason.strip())
