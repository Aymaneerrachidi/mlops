import uuid
import hmac
from .config import settings
from . import demo_motion
from .models import FuelReading
from .access import blocked, check_driver


def pin_for(ride):
    digest = hmac.digest(settings().jwt_secret.encode(), b"ride-pin:" + ride.id.bytes, "sha256")
    return str(int.from_bytes(digest, "big") % 1000000).zfill(6)




from datetime import datetime, timedelta, timezone
from decimal import Decimal
from .fares import fare, money
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import get_db
from .models import DriverAvailability, Notification, PricingParameters, Ride, RideEvent, RideQuote, Role, User, Vehicle
from .routing import calculate_route
from .auth_dependencies import current_user, require_role

router = APIRouter()


class PositionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=2, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: Literal["manual", "simulated"]

    @field_validator("source")
    @classmethod
    def check_source(cls, value):
        if settings().private_pilot and value == "simulated":
            raise ValueError("Les positions simulées sont exclues de cet essai")
        return value


class StartIn(BaseModel):
    pin: str = ""


Category = Literal["voiture", "taxi", "moto"]


class QuoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: PositionIn
    destination: PositionIn
    stops: list[PositionIn] = Field(default_factory=list, max_length=2)
    category: Category = "voiture"


class RideIn(BaseModel):
    demo_mode: Literal["accept", "decline", "retry", "offers"] | None = None
    landmark: str = Field(default="", max_length=140)
    model_config = ConfigDict(extra="forbid")
    quote_id: uuid.UUID
    departure_local: str | None = None


class VehicleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Category = "voiture"
    plate: str = Field(min_length=3, max_length=32)
    make: str = Field(min_length=2, max_length=80)
    model: str = Field(min_length=1, max_length=80)
    seats: int = Field(ge=1, le=8)


class AvailabilityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_available: bool
    vehicle_id: uuid.UUID | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    position_source: Literal["manual", "simulated"] | None = None

    @field_validator("position_source")
    @classmethod
    def check_source(cls, value):
        if settings().private_pilot and value == "simulated":
            raise ValueError("Les positions simulées sont exclues de cet essai")
        return value


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=240)


class SimulationIn(BaseModel):
    is_simulated: bool


def vehicle_out(vehicle: Vehicle) -> dict:
    return {"category": vehicle.category, "id": str(vehicle.id), "driver_id": str(vehicle.driver_id), "plate": vehicle.plate,
            "make": vehicle.make, "model": vehicle.model, "seats": vehicle.seats,
            "is_active": vehicle.is_active}


def presence_cutoff():
    return datetime.now(timezone.utc) - timedelta(seconds=60)


def is_online(item):
    return bool(item and item.is_available and
                (not settings().private_pilot or item.updated_at >= presence_cutoff()))


def availability_out(item: DriverAvailability | None) -> dict:
    if item is None:
        return {"is_available": False, "vehicle_id": None, "latitude": None, "longitude": None, "position_source": None}
    return {"is_available": is_online(item), "vehicle_id": str(item.vehicle_id) if item.vehicle_id else None,
            "latitude": float(item.latitude) if item.latitude is not None else None,
            "longitude": float(item.longitude) if item.longitude is not None else None,
            "position_source": item.position_source}


def quote_out(quote: RideQuote) -> dict:
    return {"options": quote.options, "id": str(quote.id), "origin": {"label": quote.origin_label, "latitude": float(quote.origin_latitude),
                                            "longitude": float(quote.origin_longitude), "source": quote.origin_source},
            "destination": {"label": quote.destination_label, "latitude": float(quote.destination_latitude),
                            "longitude": float(quote.destination_longitude), "source": quote.destination_source},
            "route": {"provider": quote.route_provider, "distance_m": float(quote.route_distance_m),
                      "duration_s": float(quote.route_duration_s), "geometry": quote.route_geometry,
                      "steps": quote.route_steps, "kind": "calculated_osm_osrm",
                      "duration_source": "routing_fallback", "model_version": None,
                      "fallback_reason": "Aucun modèle de durée Rabat–Salé validé sur des trajets observés"},
            "pricing": {"version": quote.pricing_version, "base_mad": float(quote.base_mad),
                        "distance_mad": float(quote.distance_mad), "duration_mad": float(quote.duration_mad),
                        "total_mad": float(quote.total_mad), "currency": "MAD", "kind": "non_official_estimate"},
            "created_at": quote.created_at.isoformat(), "valid_until": quote.valid_until.isoformat()}


def fresh_tracking(ride: Ride):
    if ride.demo_mode == "offers":
        state = demo_motion.state(ride)
        return state["position"] if state else None
    if ride.status not in ("accepted", "driver_arrived", "in_progress") or not ride.tracking:
        return None
    try:
        if datetime.fromisoformat(ride.tracking["at"]) > presence_cutoff():
            return ride.tracking
    except (KeyError, TypeError, ValueError):
        pass
    return None


def offer_names(ride: Ride) -> list[str]:
    """Synthetic responses, reconstructed from server time across refreshes."""
    if ride.demo_mode != "offers" or ride.status != "requested" or settings().private_pilot:
        return []
    age = (datetime.now(timezone.utc) - ride.created_at).total_seconds()
    return [name for name, delay in (("Nabil", 1), ("Salma", 3)) if delay <= age < 1200]


def ride_out(db: Session, ride: Ride) -> dict:
    quote = db.get(RideQuote, ride.quote_id)
    driver = db.get(User, ride.driver_id) if ride.driver_id else None
    events = db.scalars(select(RideEvent).where(RideEvent.ride_id == ride.id).order_by(RideEvent.created_at, RideEvent.id)).all()
    return {"demo_offers": offer_names(ride), "demo_mode":ride.demo_mode, "demo_declined":bool(ride.demo_mode and ride.declined), "scheduled_at": ride.scheduled_at, "paid": bool(ride.paid_at),
            "link_until": ride.share_until if ride.sharing and ride.share_until and ride.share_until > datetime.now(timezone.utc) else None,
            "trusted_tracking": bool(ride.trusted),
            "tracking": fresh_tracking(ride), "demo_motion": demo_motion.state(ride),
            "vehicle": vehicle_out(db.get(Vehicle, ride.vehicle_id)) if ride.vehicle_id else None,
            "id": str(ride.id), "status": ride.status, "passenger_id": str(ride.passenger_id),
            "driver_id": str(ride.driver_id) if ride.driver_id else None,
            "driver_name": driver.full_name if driver else None, "driver_is_simulated": ride.driver_is_simulated,
            "vehicle_id": str(ride.vehicle_id) if ride.vehicle_id else None, "quote": quote_out(quote),
            "created_at": ride.created_at.isoformat(), "accepted_at": ride.accepted_at.isoformat() if ride.accepted_at else None,
            "arrived_at": ride.arrived_at.isoformat() if ride.arrived_at else None,
            "started_at": ride.started_at.isoformat() if ride.started_at else None,
            "completed_at": ride.completed_at.isoformat() if ride.completed_at else None,
            "cancelled_at": ride.cancelled_at.isoformat() if ride.cancelled_at else None,
            "cancellation_reason": ride.cancellation_reason,
            "events": [{"from_status": item.from_status, "to_status": item.to_status,
                        "reason": item.reason, "created_at": item.created_at.isoformat()} for item in events]}


def event(db: Session, ride: Ride, actor: User, new_status: str, reason: str | None = None):
    old_status = ride.status
    ride.status = new_status
    db.add(RideEvent(ride_id=ride.id, actor_id=actor.id, from_status=old_status,
                     to_status=new_status, reason=reason))
    for recipient in {ride.passenger_id, ride.driver_id} - {None, actor.id}:
        db.add(Notification(user_id=recipient, kind="ride_status", title=({"driver_arrived": f"{actor.full_name} vous attend au départ",
                            "completed": "Vous êtes à destination"}.get(new_status, f"Course : {new_status}")
                            if ride.demo_mode == "offers" else f"Course : {new_status}"),
                            target_type="ride", target_id=ride.id))


def locked_ride(db: Session, ride_id: uuid.UUID) -> Ride:
    ride = db.scalar(select(Ride).where(Ride.id == ride_id).with_for_update())
    if ride is None:
        raise HTTPException(status_code=404, detail="Course introuvable")
    return ride


@router.post("/vehicles", status_code=201)
def create_vehicle(data: VehicleIn, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    if data.category == "moto" and data.seats != 1:
        raise HTTPException(422, "Une moto transporte un passager")
    vehicle = Vehicle(category=data.category, driver_id=user.id, plate=data.plate.strip().upper(), make=data.make.strip(),
                      model=data.model.strip(), seats=data.seats)
    db.add(vehicle)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Immatriculation déjà enregistrée") from None
    return vehicle_out(vehicle)


@router.get("/vehicles/me")
def my_vehicles(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return [vehicle_out(item) for item in db.scalars(select(Vehicle).where(Vehicle.driver_id == user.id).order_by(Vehicle.created_at)).all()]


@router.post("/driver/heartbeat", status_code=204)
def heartbeat(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    item = db.get(DriverAvailability, user.id, with_for_update=True)
    if not is_online(item):
        raise HTTPException(409, "Disponibilité expirée. Repassez en ligne.")
    item.updated_at = datetime.now(timezone.utc)
    db.commit()


@router.get("/driver/availability")
def get_availability(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return availability_out(db.get(DriverAvailability, user.id))


@router.put("/driver/availability")
def set_availability(data: AvailabilityIn, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    if data.is_available:
        check_driver(user, data.vehicle_id)
    if data.is_available and (data.vehicle_id is None or data.latitude is None or data.longitude is None or data.position_source is None):
        raise HTTPException(status_code=422, detail="Véhicule et position avec source requis")
    vehicle = db.get(Vehicle, data.vehicle_id) if data.vehicle_id else None
    if data.vehicle_id and (vehicle is None or vehicle.driver_id != user.id or not vehicle.is_active):
        raise HTTPException(status_code=403, detail="Véhicule non autorisé")
    item = db.scalar(select(DriverAvailability).where(DriverAvailability.driver_id == user.id).with_for_update())
    if item is None:
        item = DriverAvailability(driver_id=user.id)
        db.add(item)
    active = db.scalar(select(Ride.id).where(Ride.driver_id == user.id, Ride.status.in_(["accepted", "driver_arrived", "in_progress"])).limit(1))
    if active and data.is_available:
        raise HTTPException(status_code=409, detail="Course active : disponibilité impossible")
    item.updated_at = datetime.now(timezone.utc)
    item.is_available = data.is_available
    if settings().private_pilot and not data.is_available:
        item.latitude = item.longitude = item.position_source = None
    item.vehicle_id = data.vehicle_id if data.vehicle_id else item.vehicle_id
    if data.latitude is not None and data.longitude is not None:
        item.latitude = Decimal(str(data.latitude)); item.longitude = Decimal(str(data.longitude))
        item.position_source = data.position_source
    db.commit()
    return availability_out(item)


def pricing_context(data: QuoteIn, db: Session):
    if abs(data.origin.latitude - data.destination.latitude) < 0.00001 and abs(data.origin.longitude - data.destination.longitude) < 0.00001:
        raise HTTPException(status_code=422, detail="Départ et destination doivent différer")
    route = calculate_route(data.origin.latitude, data.origin.longitude,
                            data.destination.latitude, data.destination.longitude, *([data.stops] if data.stops else []))
    params = db.scalar(select(PricingParameters).where(PricingParameters.is_active.is_(True)).order_by(PricingParameters.version.desc()))
    if params is None:
        raise HTTPException(status_code=503, detail="Paramètres de prix indisponibles")
    now = datetime.now(timezone.utc)
    readings = {}
    for kind in ("diesel", "essence"):
        readings[kind] = db.scalar(select(FuelReading).where(
            FuelReading.fuel_type == kind, FuelReading.observed_at <= now,
            FuelReading.observed_at >= now - timedelta(days=30),
        ).order_by(FuelReading.observed_at.desc(), FuelReading.created_at.desc(), FuelReading.id.desc()).limit(1))
    return route, params, readings, now


def build_quote(data, user, route, params, readings, now):
    base, distance, duration, details = fare(data.category, route, params, readings)
    options = {"stops": [s.model_dump() for s in data.stops], "category": data.category, **details}
    return RideQuote(options=options, passenger_id=user.id, origin_label=data.origin.label.strip(), destination_label=data.destination.label.strip(),
                      origin_latitude=Decimal(str(data.origin.latitude)), origin_longitude=Decimal(str(data.origin.longitude)),
                      destination_latitude=Decimal(str(data.destination.latitude)), destination_longitude=Decimal(str(data.destination.longitude)),
                      origin_source=data.origin.source, destination_source=data.destination.source,
                      route_provider=route["provider"], route_distance_m=Decimal(str(route["distance_m"])),
                      route_duration_s=Decimal(str(route["duration_s"])), route_geometry=route["geometry"],
                      route_steps=route["steps"], pricing_version=params.version, base_mad=base,
                      distance_mad=distance, duration_mad=duration, total_mad=money(base + distance + duration),
                      valid_until=now + timedelta(minutes=params.quote_valid_minutes))


@router.post("/quotes/compare")
def compare_quotes(data: QuoteIn, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    context = pricing_context(data, db)
    return {category: float(build_quote(data.model_copy(update={"category": category}), user, *context).total_mad)
            for category in ("voiture", "taxi", "moto")}


@router.post("/quotes", status_code=201)
def create_quote(data: QuoteIn, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    quote = build_quote(data, user, *pricing_context(data, db))
    db.add(quote); db.commit(); db.refresh(quote)
    return quote_out(quote)


@router.post("/rides", status_code=201)
def request_ride(data: RideIn, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    quote = db.scalar(select(RideQuote).where(RideQuote.id == data.quote_id).with_for_update())
    if quote is None or quote.passenger_id != user.id:
        raise HTTPException(status_code=404, detail="Devis introuvable")
    if quote.valid_until <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="Devis expiré")
    if db.scalar(select(Ride.id).where(Ride.quote_id == quote.id)):
        raise HTTPException(status_code=409, detail="Devis déjà utilisé")
    scheduled = schedule_time(data.departure_local) if data.departure_local else None
    if data.landmark.strip():
        quote.options = {**quote.options, "landmark": data.landmark.strip()}
    if data.demo_mode and (settings().private_pilot or not user.is_simulated or scheduled or user.demo_key):
        raise HTTPException(403, "Simulation réservée aux courses immédiates des comptes démo")
    ride = Ride(demo_mode=data.demo_mode, scheduled_at=scheduled, quote_id=quote.id, passenger_id=user.id, status="requested")
    db.add(ride); db.flush()
    db.add(RideEvent(ride_id=ride.id, actor_id=user.id, from_status=None, to_status="requested"))
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.get("/rides/available")
def available_rides(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    expire_requests(db)
    ready = db.get(DriverAvailability, user.id)
    if not is_online(ready):
        return []
    vehicle = db.get(Vehicle, ready.vehicle_id)
    if not vehicle or not vehicle.is_active:
        return []
    now = datetime.now(timezone.utc)
    rides = db.scalars(select(Ride).join(RideQuote).where(
        Ride.status == "requested", Ride.demo_mode.is_(None), Ride.passenger_id != user.id,
        or_(Ride.scheduled_at == None, Ride.scheduled_at <= now + timedelta(minutes=15)),
        ~Ride.declined.contains([str(user.id)]),
        or_(RideQuote.options["category"].astext == vehicle.category,
            (RideQuote.options == {}) & (vehicle.category == "voiture"))
    ).order_by(Ride.created_at).limit(50)).all()
    check_driver(user, vehicle.id)
    return [ride_out(db, item) for item in rides if not blocked(db, user.id, item.passenger_id)]


@router.get("/rides")
def list_rides(user: User = Depends(current_user), db: Session = Depends(get_db)):
    roles = {item.role for item in user.roles}
    expire_requests(db)
    statement = select(Ride).order_by(Ride.created_at.desc()).limit(50)
    if Role.admin not in roles:
        statement = statement.where(or_(Ride.passenger_id == user.id, Ride.driver_id == user.id))
    return [ride_out(db, item) for item in db.scalars(statement).all()]


@router.get("/rides/{ride_id}")
def get_ride(ride_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if ride is None:
        raise HTTPException(status_code=404, detail="Course introuvable")
    if user.id not in (ride.passenger_id, ride.driver_id) and Role.admin not in {item.role for item in user.roles}:
        raise HTTPException(status_code=403, detail="Accès refusé")
    return ride_out(db, ride)


@router.post("/rides/{ride_id}/accept")
def accept_ride(ride_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    ride = locked_ride(db, ride_id)
    if bool(ride.demo_mode) != bool(user.demo_key):
        raise HTTPException(403, "Course inaccessible")
    if (ride.scheduled_at or ride.created_at) < datetime.now(timezone.utc)-timedelta(minutes=20):
        raise HTTPException(409, "Demande expirée")
    if ride.status != "requested":
        raise HTTPException(status_code=409, detail="Course déjà prise ou indisponible")
    if ride.passenger_id == user.id:
        raise HTTPException(status_code=403, detail="Impossible d'accepter sa propre course")
    availability = db.scalar(select(DriverAvailability).where(DriverAvailability.driver_id == user.id).with_for_update())
    if not is_online(availability) or availability.vehicle_id is None:
        raise HTTPException(status_code=409, detail="Conducteur indisponible")
    vehicle = db.get(Vehicle, availability.vehicle_id)
    if vehicle is None or vehicle.driver_id != user.id or not vehicle.is_active:
        raise HTTPException(status_code=409, detail="Véhicule indisponible")
    if (str(user.id) in ride.declined or vehicle.category != db.get(RideQuote, ride.quote_id).options.get("category","voiture")
            or (ride.scheduled_at and ride.scheduled_at > datetime.now(timezone.utc)+timedelta(minutes=15))):
        raise HTTPException(409, "Demande non disponible")
    check_driver(user, vehicle.id)
    if blocked(db, user.id, ride.passenger_id):
        raise HTTPException(403, "Demande inaccessible")
    passenger = db.get(User, ride.passenger_id)
    contact = passenger.preferences.get("trusted")
    if contact and contact != str(user.id):
        recipient = db.get(User, uuid.UUID(contact))
        if recipient and recipient.is_active and not blocked(db, passenger.id, recipient.id) and not blocked(db, user.id, recipient.id):
            ride.trusted = contact
            db.add(Notification(user_id=recipient.id, kind="trusted", title="Suivi disponible dans Profil", target_id=ride.id))
    ride.driver_id = user.id; ride.vehicle_id = vehicle.id; ride.driver_is_simulated = user.is_simulated
    ride.accepted_at = datetime.now(timezone.utc)
    event(db, ride, user, "accepted")
    availability.is_available = False
    if settings().private_pilot:
        availability.latitude = availability.longitude = availability.position_source = None
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


def driver_transition(db: Session, ride_id: uuid.UUID, user: User, expected: str, next_status: str, stamp: str, pin=None):
    ride = locked_ride(db, ride_id)
    if ride.driver_id != user.id:
        raise HTTPException(status_code=403, detail="Seul le conducteur affecté peut effectuer cette action")
    if ride.status != expected:
        raise HTTPException(status_code=409, detail=f"Transition impossible depuis {ride.status}")
    if next_status == "in_progress":
        if ride.scheduled_at and ride.scheduled_at > datetime.now(timezone.utc):
            raise HTTPException(409, "Attendez l’heure de départ")
        if ride.attempts >= 5:
            raise HTTPException(429, "PIN bloqué. Annulez et réservez de nouveau.")
        if not hmac.compare_digest((pin or "").encode(), pin_for(ride).encode()):
            ride.attempts += 1
            db.commit()
            raise HTTPException(422, "PIN incorrect")
    if ride.demo_mode == "offers" and next_status == "in_progress":
        ride.tracking = demo_motion.trip(db.get(RideQuote, ride.quote_id))
    setattr(ride, stamp, datetime.now(timezone.utc))
    if next_status == "completed":
        ride.tracking = ride.sharing = ride.share_until = ride.trusted = None
    event(db, ride, user, next_status)
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.post("/rides/{ride_id}/arrive")
def arrive(ride_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return driver_transition(db, ride_id, user, "accepted", "driver_arrived", "arrived_at")


@router.post("/rides/{ride_id}/start")
def start(ride_id: uuid.UUID, data: StartIn, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return driver_transition(db, ride_id, user, "driver_arrived", "in_progress", "started_at", data.pin)


@router.post("/rides/{ride_id}/complete")
def complete(ride_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return driver_transition(db, ride_id, user, "in_progress", "completed", "completed_at")


@router.post("/rides/{ride_id}/cancel")
def cancel(ride_id: uuid.UUID, data: CancelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ride = locked_ride(db, ride_id)
    roles = {item.role for item in user.roles}
    if ride.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="Course déjà terminée")
    is_admin = Role.admin in roles
    if not is_admin and user.id != ride.passenger_id and user.id != ride.driver_id:
        raise HTTPException(status_code=403, detail="Accès refusé")
    if ride.status == "in_progress" and not is_admin:
        raise HTTPException(status_code=403, detail="Annulation en cours réservée à l'administration")
    ride.tracking = ride.sharing = ride.share_until = ride.trusted = None
    ride.cancelled_at = datetime.now(timezone.utc)
    ride.cancellation_reason = data.reason.strip()
    event(db, ride, user, "cancelled", data.reason.strip())
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.patch("/admin/users/{user_id}/simulation")
def mark_simulation(user_id: uuid.UUID, data: SimulationIn,
                    _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    if settings().private_pilot:
        raise HTTPException(403, "Simulation désactivée")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    target.is_simulated = data.is_simulated
    db.commit()
    return {"user_id": str(target.id), "is_simulated": target.is_simulated}


def schedule_time(value):
    from .carpools import local_to_utc
    result = local_to_utc(value)
    if result <= datetime.now(timezone.utc):
        raise HTTPException(422, "Choisissez une heure future")
    return result


def expire_locations(db):
    if not settings().private_pilot:
        return
    cutoff = presence_cutoff()
    for availability in db.scalars(select(DriverAvailability).where(
            DriverAvailability.is_available, DriverAvailability.updated_at < cutoff
    ).with_for_update(skip_locked=True)):
        availability.is_available = False
        availability.latitude = availability.longitude = availability.position_source = None
    for ride in db.scalars(select(Ride).where(
            Ride.status.in_(["accepted", "driver_arrived", "in_progress"]),
            Ride.tracking["at"].astext < cutoff.isoformat()
    ).with_for_update(skip_locked=True)):
        ride.tracking = None
    db.commit()


def expire_requests(db):
    now = datetime.now(timezone.utc)
    due = db.scalars(select(Ride).where(Ride.status=="requested",
        func.coalesce(Ride.scheduled_at, Ride.created_at) < now-timedelta(minutes=20))
        .with_for_update(skip_locked=True).limit(100)).all()
    for ride in due:
        ride.cancelled_at = now
        ride.cancellation_reason = "Demande expirée sans conducteur"
        event(db,ride,db.get(User,ride.passenger_id),"cancelled",ride.cancellation_reason)
        db.add(Notification(user_id=ride.passenger_id,kind="ride_status",title=ride.cancellation_reason,
                            target_type="ride",target_id=ride.id))
    if due:
        db.commit()
