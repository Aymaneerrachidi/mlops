import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import get_db
from .models import DriverAvailability, Notification, PricingParameters, Ride, RideEvent, RideQuote, Role, User, Vehicle
from .routing import calculate_route
from .auth_dependencies import current_user, require_role

router = APIRouter()
MONEY = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


class PositionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=2, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: Literal["manual", "simulated"]


class QuoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: PositionIn
    destination: PositionIn


class RideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quote_id: uuid.UUID


class VehicleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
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


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=240)


class SimulationIn(BaseModel):
    is_simulated: bool


def vehicle_out(vehicle: Vehicle) -> dict:
    return {"id": str(vehicle.id), "driver_id": str(vehicle.driver_id), "plate": vehicle.plate,
            "make": vehicle.make, "model": vehicle.model, "seats": vehicle.seats,
            "is_active": vehicle.is_active}


def availability_out(item: DriverAvailability | None) -> dict:
    if item is None:
        return {"is_available": False, "vehicle_id": None, "latitude": None, "longitude": None, "position_source": None}
    return {"is_available": item.is_available, "vehicle_id": str(item.vehicle_id) if item.vehicle_id else None,
            "latitude": float(item.latitude) if item.latitude is not None else None,
            "longitude": float(item.longitude) if item.longitude is not None else None,
            "position_source": item.position_source}


def quote_out(quote: RideQuote) -> dict:
    return {"id": str(quote.id), "origin": {"label": quote.origin_label, "latitude": float(quote.origin_latitude),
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


def ride_out(db: Session, ride: Ride) -> dict:
    quote = db.get(RideQuote, ride.quote_id)
    driver = db.get(User, ride.driver_id) if ride.driver_id else None
    events = db.scalars(select(RideEvent).where(RideEvent.ride_id == ride.id).order_by(RideEvent.created_at, RideEvent.id)).all()
    return {"id": str(ride.id), "status": ride.status, "passenger_id": str(ride.passenger_id),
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
        db.add(Notification(user_id=recipient, kind="ride_status", title=f"Course : {new_status}",
                            target_type="ride", target_id=ride.id))


def locked_ride(db: Session, ride_id: uuid.UUID) -> Ride:
    ride = db.scalar(select(Ride).where(Ride.id == ride_id).with_for_update())
    if ride is None:
        raise HTTPException(status_code=404, detail="Course introuvable")
    return ride


@router.post("/vehicles", status_code=201)
def create_vehicle(data: VehicleIn, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    vehicle = Vehicle(driver_id=user.id, plate=data.plate.strip().upper(), make=data.make.strip(),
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


@router.get("/driver/availability")
def get_availability(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return availability_out(db.get(DriverAvailability, user.id))


@router.put("/driver/availability")
def set_availability(data: AvailabilityIn, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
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
    item.is_available = data.is_available
    item.vehicle_id = data.vehicle_id if data.vehicle_id else item.vehicle_id
    if data.latitude is not None and data.longitude is not None:
        item.latitude = Decimal(str(data.latitude)); item.longitude = Decimal(str(data.longitude))
        item.position_source = data.position_source
    db.commit()
    return availability_out(item)


@router.post("/quotes", status_code=201)
def create_quote(data: QuoteIn, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    if abs(data.origin.latitude - data.destination.latitude) < 0.00001 and abs(data.origin.longitude - data.destination.longitude) < 0.00001:
        raise HTTPException(status_code=422, detail="Départ et destination doivent différer")
    route = calculate_route(data.origin.latitude, data.origin.longitude,
                            data.destination.latitude, data.destination.longitude)
    params = db.scalar(select(PricingParameters).where(PricingParameters.is_active.is_(True)).order_by(PricingParameters.version.desc()))
    if params is None:
        raise HTTPException(status_code=503, detail="Paramètres de prix indisponibles")
    distance = money((Decimal(str(route["distance_m"])) / Decimal("1000")) * params.per_km_mad)
    duration = money((Decimal(str(route["duration_s"])) / Decimal("60")) * params.per_minute_mad)
    now = datetime.now(timezone.utc)
    quote = RideQuote(passenger_id=user.id, origin_label=data.origin.label.strip(), destination_label=data.destination.label.strip(),
                      origin_latitude=Decimal(str(data.origin.latitude)), origin_longitude=Decimal(str(data.origin.longitude)),
                      destination_latitude=Decimal(str(data.destination.latitude)), destination_longitude=Decimal(str(data.destination.longitude)),
                      origin_source=data.origin.source, destination_source=data.destination.source,
                      route_provider=route["provider"], route_distance_m=Decimal(str(route["distance_m"])),
                      route_duration_s=Decimal(str(route["duration_s"])), route_geometry=route["geometry"],
                      route_steps=route["steps"], pricing_version=params.version, base_mad=params.base_mad,
                      distance_mad=distance, duration_mad=duration, total_mad=money(params.base_mad + distance + duration),
                      valid_until=now + timedelta(minutes=params.quote_valid_minutes))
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
    ride = Ride(quote_id=quote.id, passenger_id=user.id, status="requested")
    db.add(ride); db.flush()
    db.add(RideEvent(ride_id=ride.id, actor_id=user.id, from_status=None, to_status="requested"))
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.get("/rides/available")
def available_rides(user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    rides = db.scalars(select(Ride).where(Ride.status == "requested", Ride.passenger_id != user.id).order_by(Ride.created_at).limit(50)).all()
    return [ride_out(db, item) for item in rides]


@router.get("/rides")
def list_rides(user: User = Depends(current_user), db: Session = Depends(get_db)):
    roles = {item.role for item in user.roles}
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
    if ride.status != "requested":
        raise HTTPException(status_code=409, detail="Course déjà prise ou indisponible")
    if ride.passenger_id == user.id:
        raise HTTPException(status_code=403, detail="Impossible d'accepter sa propre course")
    availability = db.scalar(select(DriverAvailability).where(DriverAvailability.driver_id == user.id).with_for_update())
    if availability is None or not availability.is_available or availability.vehicle_id is None:
        raise HTTPException(status_code=409, detail="Conducteur indisponible")
    vehicle = db.get(Vehicle, availability.vehicle_id)
    if vehicle is None or vehicle.driver_id != user.id or not vehicle.is_active:
        raise HTTPException(status_code=409, detail="Véhicule indisponible")
    ride.driver_id = user.id; ride.vehicle_id = vehicle.id; ride.driver_is_simulated = user.is_simulated
    ride.accepted_at = datetime.now(timezone.utc)
    event(db, ride, user, "accepted")
    availability.is_available = False
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


def driver_transition(db: Session, ride_id: uuid.UUID, user: User, expected: str, next_status: str, stamp: str):
    ride = locked_ride(db, ride_id)
    if ride.driver_id != user.id:
        raise HTTPException(status_code=403, detail="Seul le conducteur affecté peut effectuer cette action")
    if ride.status != expected:
        raise HTTPException(status_code=409, detail=f"Transition impossible depuis {ride.status}")
    setattr(ride, stamp, datetime.now(timezone.utc))
    event(db, ride, user, next_status)
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.post("/rides/{ride_id}/arrive")
def arrive(ride_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return driver_transition(db, ride_id, user, "accepted", "driver_arrived", "arrived_at")


@router.post("/rides/{ride_id}/start")
def start(ride_id: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = Depends(get_db)):
    return driver_transition(db, ride_id, user, "driver_arrived", "in_progress", "started_at")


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
    ride.cancelled_at = datetime.now(timezone.utc)
    ride.cancellation_reason = data.reason.strip()
    event(db, ride, user, "cancelled", data.reason.strip())
    db.commit(); db.refresh(ride)
    return ride_out(db, ride)


@router.patch("/admin/users/{user_id}/simulation")
def mark_simulation(user_id: uuid.UUID, data: SimulationIn,
                    _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    target.is_simulated = data.is_simulated
    db.commit()
    return {"user_id": str(target.id), "is_simulated": target.is_simulated}
