import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from .models import CarpoolRating
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .carpool_rules import SHARE_RULE_VERSION, maximum_contribution
from .db import get_db
from .auth_dependencies import current_user, require_role
from .models import CarpoolBooking, CarpoolEvent, CarpoolTrip, Notification, Role, User, Vehicle
from .rides import PositionIn
from .access import blocked, can_join, check_driver
from .routing import calculate_route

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
    weeks: int = Field(default=1, ge=1, le=8)
    community_only: bool = False
    student_only: bool = False
    circle_id: uuid.UUID | None = None
    estimated_cost_mad: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    contribution_mad: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    stops: list[PositionIn] = Field(default_factory=list, max_length=2)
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
    return db.scalar(select(func.sum(CarpoolBooking.quantity)).select_from(CarpoolBooking).where(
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
    return {"quantity": booking.quantity, "paid": bool(booking.paid_at), "id": str(booking.id), "trip_id": str(booking.trip_id), "passenger_id": str(booking.passenger_id),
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
    average, reviews = db.execute(select(func.avg(CarpoolRating.score),func.count()).where(
        CarpoolRating.recipient_id==trip.driver_id)).one()
    return {"community": trip.community, "series": trip.series, "rating":float(average) if average else None, "reviews":reviews, "stops": trip.stops, "id": str(trip.id), "driver_id": str(trip.driver_id), "driver_name": driver.full_name,
            "driver_is_simulated": trip.driver_is_simulated,
            "vehicle": {"id": str(vehicle.id), "make": vehicle.make, "model": vehicle.model,
                        "plate": vehicle.plate, "seats": vehicle.seats},
            "origin": {"label": trip.origin_label, "latitude": float(trip.origin_latitude),
                       "longitude": float(trip.origin_longitude), "source": trip.origin_source},
            "destination": {"label": trip.destination_label, "latitude": float(trip.destination_latitude),
                            "longitude": float(trip.destination_longitude), "source": trip.destination_source},
            "departure_at": trip.departure_at.isoformat(), "seats_total": trip.seats_total,
            "seats_accepted": count, "seats_remaining": trip.seats_total - count,
            "student_only": trip.student_only, "cost_share": {"estimated_cost_mad": float(trip.estimated_cost_mad),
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


class CampusRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: PositionIn
    departure_local: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def active_request(student, now):
    req = student.campus_request
    info = student.student_pass or {}
    if (not req or not student.is_active or info.get("status") != "approved"
            or req["pass_id"] != info.get("id")):
        return None
    at = datetime.fromisoformat(req["at"])
    if now < at < datetime.fromisoformat(info["until"]):
        return req
    return None


def campus_matches(student, trip):
    from math import radians, sin, cos, asin, sqrt
    req = active_request(student, datetime.now(timezone.utc))
    if not req or not trip.student_only or abs(datetime.fromisoformat(req["at"]) - trip.departure_at) > timedelta(minutes=15):
        return False
    origin = req["origin"]
    a, b = radians(origin["latitude"]), radians(float(trip.origin_latitude))
    delta = radians(origin["longitude"] - float(trip.origin_longitude))
    h = sin((a-b)/2)**2 + cos(a)*cos(b)*sin(delta/2)**2
    return 12742000 * asin(sqrt(min(1, h))) <= 500


def campus_students(db, driver):
    now = datetime.now(timezone.utc)
    for student in db.scalars(select(User).where(User.campus_request.is_not(None),
            User.id != driver.id, User.is_active, User.is_simulated == driver.is_simulated)):
        req = active_request(student, now)
        if req and not blocked(db, student.id, driver.id):
            yield student, req


@router.get("/campus-request")
def my_request(user: User = Depends(require_role(Role.passenger))):
    return active_request(user, datetime.now(timezone.utc))


@router.post("/campus-request")
def post_request(data: CampusRequestIn, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    user = db.get(User, user.id, populate_existing=True, with_for_update=True)
    info = user.student_pass or {}
    at = local_to_utc(data.departure_local)
    now = datetime.now(timezone.utc)
    if info.get("status") != "approved" or at >= datetime.fromisoformat(info["until"]):
        raise HTTPException(403, "Pass étudiant valide requis pour ce départ")
    if not now < at <= now + timedelta(days=14):
        raise HTTPException(422, "Choisissez un départ dans les 14 prochains jours")
    campus = info["campus"]
    if (abs(data.origin.latitude - campus["latitude"]) < .00001 and
            abs(data.origin.longitude - campus["longitude"]) < .00001):
        raise HTTPException(422, "Choisissez un départ différent du campus")
    req = dict(origin=data.origin.model_dump(), at=at.isoformat(), pass_id=info["id"])
    old = active_request(user, now)
    if old:
        if all(old[k] == v for k, v in req.items()):
            return old
        raise HTTPException(409, "Retirez la demande précédente avant de la remplacer")
    user.campus_request = dict(**req, id=str(uuid.uuid4()))
    db.commit()
    return user.campus_request


@router.post("/campus-request/{request_id}/withdraw")
def withdraw_request(request_id: uuid.UUID, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    user = db.get(User, user.id, populate_existing=True, with_for_update=True)
    if user.campus_request and user.campus_request["id"] == str(request_id):
        user.campus_request = None
        db.commit()
    return {"withdrawn": True}


@router.get("/campus-board")
def campus_board(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    groups = {}
    for student, req in campus_students(db, user):
        origin, dest = req["origin"], student.student_pass["campus"]
        key = (req["at"], origin["latitude"], origin["longitude"], dest["latitude"], dest["longitude"])
        row = groups.setdefault(key, dict(origin=origin, destination=dest, at=req["at"],
            local=datetime.fromisoformat(req["at"]).astimezone(CASABLANCA).strftime("%Y-%m-%dT%H:%M"),
            count=0, simulated=student.is_simulated))
        row["count"] += 1
    return sorted(groups.values(), key=lambda g: g["at"])


@router.post("", status_code=201)
def publish(data: TripIn, response: Response, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    departure = local_to_utc(data.departure_local)
    if abs(data.origin.latitude - data.destination.latitude) < 0.00001 and abs(data.origin.longitude - data.destination.longitude) < 0.00001:
        raise HTTPException(422, "Départ et destination doivent différer")
    if data.student_only and (data.contribution_mad != 0 or data.community_only):
        raise HTTPException(422, "Départ solidaire réservé aux étudiants à 0 MAD, sans restriction de groupe")
    if data.community_only and not user.community:
        raise HTTPException(403, "Communauté à faire valider dans Profil")
    community = user.community if data.community_only else None
    check_driver(user, data.vehicle_id)
    vehicle = db.scalar(select(Vehicle).where(Vehicle.id == data.vehicle_id).with_for_update())
    if vehicle is None or vehicle.driver_id != user.id or not vehicle.is_active:
        raise HTTPException(403, "Véhicule non autorisé")
    if data.seats > vehicle.seats:
        raise HTTPException(422, "Les places dépassent la capacité du véhicule")
    ceiling = maximum_contribution(data.estimated_cost_mad, data.seats)
    if data.contribution_mad > ceiling:
        raise HTTPException(422, f"Contribution supérieure au plafond de partage ({ceiling} MAD)")
    def same_publication(existing: CarpoolTrip) -> bool:
        return (existing.circle_id == data.circle_id and existing.student_only == data.student_only and existing.community == community and existing.stops == [s.model_dump() for s in data.stops] and existing.origin_label == data.origin.label.strip()
                and existing.destination_label == data.destination.label.strip()
                and existing.origin_latitude == Decimal(str(data.origin.latitude)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                and existing.origin_longitude == Decimal(str(data.origin.longitude)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                and existing.destination_latitude == Decimal(str(data.destination.latitude)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                and existing.destination_longitude == Decimal(str(data.destination.longitude)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                and existing.origin_source == data.origin.source and existing.destination_source == data.destination.source
                and existing.seats_total == data.seats and existing.estimated_cost_mad == data.estimated_cost_mad
                and existing.contribution_mad == data.contribution_mad and existing.conditions == data.conditions.strip())
    local = datetime.strptime(data.departure_local, "%Y-%m-%dT%H:%M")
    departures = [local_to_utc((local + timedelta(weeks=i)).isoformat(timespec="minutes"))
                  for i in range(data.weeks)]
    recipients = []
    if data.circle_id:
        from .circles import check_series
        recipients = check_series(db, user, data, departures)
    previous = db.scalars(select(CarpoolTrip).where(CarpoolTrip.driver_id == user.id,
        CarpoolTrip.vehicle_id == vehicle.id, CarpoolTrip.departure_at.in_(departures))
        .order_by(CarpoolTrip.departure_at)).all()
    if previous:
        if (len(previous) != data.weeks or not all(map(same_publication, previous))
                or (data.weeks > 1 and (not previous[0].series or
                    db.scalar(select(func.count()).select_from(CarpoolTrip).where(
                        CarpoolTrip.series == previous[0].series)) != data.weeks
                    or any(t.series != previous[0].series for t in previous)))):
            raise HTTPException(409, "Horaire déjà utilisé. Aucun nouveau départ ajouté.")
        response.status_code = 200
        return {**trip_out(db, previous[0], user), "departures": departures}
    if departure <= datetime.now(timezone.utc):
        raise HTTPException(422, "Le départ doit être dans le futur")
    series = str(uuid.uuid4()) if data.weeks > 1 else None
    trips = []
    for departure in departures:
        trip = CarpoolTrip(circle_id=data.circle_id, student_only=data.student_only, community=community, series=series, driver_id=user.id, vehicle_id=vehicle.id,
            origin_label=data.origin.label.strip(), origin_latitude=Decimal(str(data.origin.latitude)),
            origin_longitude=Decimal(str(data.origin.longitude)), origin_source=data.origin.source,
            destination_label=data.destination.label.strip(), destination_latitude=Decimal(str(data.destination.latitude)),
            destination_longitude=Decimal(str(data.destination.longitude)), destination_source=data.destination.source,
            departure_at=departure, seats_total=data.seats, estimated_cost_mad=data.estimated_cost_mad,
            contribution_mad=data.contribution_mad, share_rule_version=SHARE_RULE_VERSION,
            stops=[s.model_dump() for s in data.stops], conditions=data.conditions.strip(), status="published", driver_is_simulated=user.is_simulated)
        db.add(trip)
        trips.append(trip)
    try:
        db.flush()
        for student in recipients:
            n = sum(can_join(db, student, t) for t in trips)
            if n:
                db.add(Notification(user_id=student.id, kind="circle_offer",
                    title=f"Cercles campus · {n} départ(s) gratuit(s) à consulter dans Covoiturage"))
        for trip in trips:
            add_event(db, trip, user, "published")
            if trip.student_only:
                for student, _ in campus_students(db, user):
                    if student not in recipients and campus_matches(student, trip) and can_join(db, student, trip):
                        local = trip.departure_at.astimezone(CASABLANCA).strftime("%d/%m à %H:%M")
                        db.add(Notification(user_id=student.id, kind="campus_match",
                            title=f"Offre gratuite le {local} · Covoiturage → Mon campus"))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Conflit de publication") from None
    return {**trip_out(db, trips[0], user), "departures": departures}


@router.get("/campus")
def campus_offers(user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    rows = db.scalars(select(CarpoolTrip).where(CarpoolTrip.student_only, CarpoolTrip.status == "published",
        CarpoolTrip.driver_id != user.id, CarpoolTrip.departure_at > datetime.now(timezone.utc))
        .order_by(CarpoolTrip.departure_at))
    offers = []
    for t in rows:
        if can_join(db, user, t) and accepted_count(db, t.id) < t.seats_total:
            offers.append({**trip_out(db, t, user), "campus_match": campus_matches(user, t)})
    offers.sort(key=lambda x: not x["campus_match"])
    return offers[:20]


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
          AND (CAST(:day_end AS timestamptz) IS NULL OR departure_at < :day_end)
          AND ST_DWithin(ST_SetSRID(ST_MakePoint(origin_longitude, origin_latitude), 4326)::geography,
                         ST_SetSRID(ST_MakePoint(:origin_lon, :origin_lat), 4326)::geography, :radius)
          AND ST_DWithin(ST_SetSRID(ST_MakePoint(destination_longitude, destination_latitude), 4326)::geography,
                         ST_SetSRID(ST_MakePoint(:destination_lon, :destination_lat), 4326)::geography, :radius)
        ORDER BY departure_at LIMIT 50
    """), {"now": now, "day_start": day_start, "day_end": day_end, "origin_lon": origin_longitude,
           "origin_lat": origin_latitude, "destination_lon": destination_longitude,
           "destination_lat": destination_latitude, "radius": radius_m}).all()
    trips = [db.get(CarpoolTrip, row.id) for row in rows]
    return [trip_out(db, trip, user) for trip in trips if can_join(db, user, trip) and accepted_count(db, trip.id) < trip.seats_total]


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
    if (trip.status != "published" or not can_join(db, user, trip)) and user.id != trip.driver_id and not db.scalar(select(CarpoolBooking.id).where(
            CarpoolBooking.trip_id == trip.id, CarpoolBooking.passenger_id == user.id)):
        raise HTTPException(403, "Accès refusé")
    return trip_out(db, trip, user)


@router.post("/{trip_id}/bookings")
def request_booking(trip_id: uuid.UUID, response: Response, quantity: int = Query(1, ge=1, le=8),
                    user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    trip = locked_trip(db, trip_id)
    if not can_join(db, user, trip):
        raise HTTPException(403, "Trajet inaccessible")
    if trip.student_only and quantity != 1:
        raise HTTPException(422, "Une place par pass étudiant")
    if trip.driver_id == user.id:
        raise HTTPException(403, "Impossible de réserver son propre trajet")
    existing = db.scalar(select(CarpoolBooking).where(CarpoolBooking.trip_id == trip.id,
                                                       CarpoolBooking.passenger_id == user.id))
    if existing:
        response.status_code = 200
        return booking_out(db, existing)
    if trip.status != "published" or trip.departure_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "Trajet indisponible")
    if accepted_count(db, trip.id) + quantity > trip.seats_total:
        raise HTTPException(409, "Plus de places disponibles")
    booking = CarpoolBooking(quantity=quantity, trip_id=trip.id, passenger_id=user.id, status="requested")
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
    if action == "accepted" and trip.student_only:
        db.get(User, booking.passenger_id, populate_existing=True, with_for_update=True)
    if action == "accepted" and not can_join(db, db.get(User, booking.passenger_id), trip):
        raise HTTPException(403, "Réservation inaccessible")
    if action == "accepted" and accepted_count(db, trip.id) + booking.quantity > trip.seats_total:
        raise HTTPException(409, "Plus de places disponibles")
    if action == "accepted" and trip.student_only:
        student = db.get(User, booking.passenger_id)
        if campus_matches(student, trip):
            student.campus_request = None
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


class DetourIn(BaseModel):
    origin: PositionIn
    destination: PositionIn


@router.post("/{trip_id}/detour")
def detour(trip_id: uuid.UUID, data: DetourIn, user: User = Depends(require_role(Role.passenger)),
           db: Session = Depends(get_db)):
    trip = db.get(CarpoolTrip, trip_id)
    if not trip or trip.status != "published" or not can_join(db, user, trip):
        raise HTTPException(404, "Trajet indisponible")
    endpoints = (float(trip.origin_latitude), float(trip.origin_longitude),
                 float(trip.destination_latitude), float(trip.destination_longitude))
    stops = [PositionIn(**s) for s in trip.stops]
    direct = calculate_route(*endpoints, stops)
    via = calculate_route(*endpoints, [data.origin, *stops, data.destination])
    return {"minutes": round((via["duration_s"]-direct["duration_s"])/60, 1),
            "km": round((via["distance_m"]-direct["distance_m"])/1000, 2),
            "geometry": via["geometry"]}


class SeriesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trips: list[uuid.UUID] = Field(min_length=2, max_length=8)
    quantity: int = Field(ge=1, le=8)


@router.get("/{trip_id}/series")
def series_options(trip_id: uuid.UUID, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    start = db.get(CarpoolTrip, trip_id)
    if not start or not start.series or start.driver_id == user.id or not can_join(db, user, start):
        raise HTTPException(404, "Série inaccessible")
    booked = select(CarpoolBooking.trip_id).where(CarpoolBooking.passenger_id == user.id)
    rows = db.scalars(select(CarpoolTrip).where(CarpoolTrip.series == start.series,
        CarpoolTrip.departure_at >= start.departure_at, CarpoolTrip.departure_at > datetime.now(timezone.utc),
        CarpoolTrip.status == "published", ~CarpoolTrip.id.in_(booked)).order_by(CarpoolTrip.departure_at)).all()
    return [dict(id=t.id, departure_at=t.departure_at, free=t.seats_total-accepted_count(db,t.id)) for t in rows if can_join(db, user, t)]


@router.post("/{trip_id}/series")
def request_series(trip_id: uuid.UUID, data: SeriesRequest, response: Response,
                   user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    # Lock every occurrence in stable order before creating any requests.
    trips = db.scalars(select(CarpoolTrip).where(CarpoolTrip.id.in_(data.trips))
                       .order_by(CarpoolTrip.id).with_for_update()).all()
    if (len(trips) != len(data.trips) or trip_id not in data.trips or not trips[0].series
            or any(t.series != trips[0].series for t in trips)):
        raise HTTPException(422, "Sélection de dates invalide")
    if data.quantity != 1 and any(t.student_only for t in trips):
        raise HTTPException(422, "Une place par pass étudiant")
    if any(t.driver_id == user.id or not can_join(db,user,t) for t in trips):
        raise HTTPException(403, "Série inaccessible")
    existing = db.scalars(select(CarpoolBooking).where(CarpoolBooking.trip_id.in_(data.trips),
                          CarpoolBooking.passenger_id == user.id)).all()
    if existing:
        if len(existing) == len(trips) and all(b.quantity == data.quantity and b.status in ("requested","accepted") for b in existing):
            return {"requests": len(existing)}
        raise HTTPException(409, "Certaines dates ont déjà une réservation. Actualisez la recherche.")
    now = datetime.now(timezone.utc)
    if any(t.status != "published" or t.departure_at <= now or
           accepted_count(db,t.id) + data.quantity > t.seats_total for t in trips):
        raise HTTPException(409, "Une date est indisponible. Aucune demande envoyée.")
    for trip in trips:
        booking = CarpoolBooking(quantity=data.quantity,trip_id=trip.id,passenger_id=user.id,status="requested")
        db.add(booking)
        db.flush()
        add_event(db,trip,user,"requested",booking)
    db.commit()
    response.status_code = 201
    return {"requests":len(trips)}
