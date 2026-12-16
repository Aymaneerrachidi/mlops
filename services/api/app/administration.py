"""Server-authorized administrative catalogue and indicators."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth_dependencies import require_role
from .db import get_db
from .models import (CarpoolBooking, CarpoolTrip, FuelReading, PricingParameters,
                     Ride, Role, User, Vehicle)
from .rides import vehicle_out

router = APIRouter(prefix="/admin", tags=["Administration"])


class PricingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9._-]+$")
    base_mad: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    per_km_mad: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    per_minute_mad: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    quote_valid_minutes: int = Field(ge=1, le=120)


class FuelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fuel_type: Literal["diesel", "essence", "autre"]
    price_mad_per_litre: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    observed_at: datetime
    source_name: str = Field(min_length=2, max_length=160)
    source_url: HttpUrl | None = None
    evidence_kind: Literal["observed", "declared", "simulated"]


class VehicleStateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: bool


def pricing_out(item: PricingParameters):
    return {"version": item.version, "base_mad": float(item.base_mad),
            "per_km_mad": float(item.per_km_mad), "per_minute_mad": float(item.per_minute_mad),
            "quote_valid_minutes": item.quote_valid_minutes, "is_active": item.is_active,
            "currency": "MAD", "kind": "demo_parameters_not_official_fare"}


@router.get("/pricing")
def pricing(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    return [pricing_out(item) for item in db.scalars(select(PricingParameters).order_by(PricingParameters.version.desc())).all()]


@router.post("/pricing", status_code=201)
def create_pricing(data: PricingIn, _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    item = PricingParameters(**data.model_dump(), is_active=False)
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Version déjà utilisée") from None
    return pricing_out(item)


@router.post("/pricing/{version}/activate")
def activate_pricing(version: str, _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    rows = db.scalars(select(PricingParameters).with_for_update()).all()
    target = next((item for item in rows if item.version == version), None)
    if target is None:
        raise HTTPException(404, "Version introuvable")
    for item in rows:
        item.is_active = item.version == version
    db.commit()
    return pricing_out(target)


def fuel_out(item: FuelReading):
    return {"id": str(item.id), "fuel_type": item.fuel_type,
            "price_mad_per_litre": float(item.price_mad_per_litre), "observed_at": item.observed_at.isoformat(),
            "source_name": item.source_name, "source_url": item.source_url,
            "evidence_kind": item.evidence_kind, "created_at": item.created_at.isoformat()}


@router.get("/fuel-readings")
def fuel_readings(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    return [fuel_out(item) for item in db.scalars(select(FuelReading).order_by(FuelReading.observed_at.desc()).limit(200)).all()]


@router.post("/fuel-readings", status_code=201)
def create_fuel(data: FuelIn, user: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    if data.observed_at.utcoffset() is None or data.observed_at.astimezone(timezone.utc) > datetime.now(timezone.utc):
        raise HTTPException(422, "Date passée avec fuseau requise")
    item = FuelReading(fuel_type=data.fuel_type, price_mad_per_litre=data.price_mad_per_litre,
                       observed_at=data.observed_at.astimezone(timezone.utc), source_name=data.source_name.strip(),
                       source_url=str(data.source_url) if data.source_url else None,
                       evidence_kind=data.evidence_kind, created_by=user.id)
    db.add(item); db.commit(); db.refresh(item)
    return fuel_out(item)


@router.get("/vehicles")
def vehicles(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    return [vehicle_out(item) for item in db.scalars(select(Vehicle).order_by(Vehicle.created_at.desc()).limit(200)).all()]


@router.patch("/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: uuid.UUID, data: VehicleStateIn,
                   _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    item = db.scalar(select(Vehicle).where(Vehicle.id == vehicle_id).with_for_update())
    if item is None:
        raise HTTPException(404, "Véhicule introuvable")
    if not data.is_active:
        active_ride = db.scalar(select(Ride.id).where(Ride.vehicle_id == item.id,
            Ride.status.in_(["accepted", "driver_arrived", "in_progress"])).limit(1))
        future_carpool = db.scalar(select(CarpoolTrip.id).where(CarpoolTrip.vehicle_id == item.id,
            CarpoolTrip.status == "published", CarpoolTrip.departure_at > datetime.now(timezone.utc)).limit(1))
        if active_ride or future_carpool:
            raise HTTPException(409, "Véhicule utilisé par une réservation active")
    item.is_active = data.is_active
    db.commit()
    return vehicle_out(item)


@router.get("/reservations")
def reservations(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    rides = db.scalars(select(Ride).order_by(Ride.created_at.desc()).limit(100)).all()
    bookings = db.scalars(select(CarpoolBooking).order_by(CarpoolBooking.created_at.desc()).limit(100)).all()
    return {"rides": [{"id": str(item.id), "passenger_id": str(item.passenger_id),
                       "driver_id": str(item.driver_id) if item.driver_id else None,
                       "status": item.status, "created_at": item.created_at.isoformat()} for item in rides],
            "carpool_bookings": [{"id": str(item.id), "trip_id": str(item.trip_id),
                                  "passenger_id": str(item.passenger_id), "status": item.status,
                                  "created_at": item.created_at.isoformat()} for item in bookings]}


@router.get("/indicators")
def indicators(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    from .local_evaluation import readiness
    ride_counts = dict(db.execute(select(Ride.status, func.count()).group_by(Ride.status)).all())
    booking_counts = dict(db.execute(select(CarpoolBooking.status, func.count()).group_by(CarpoolBooking.status)).all())
    return {"study": readiness(db), "users": db.scalar(select(func.count()).select_from(User).where(User.demo_key.is_(None))),
            "vehicles": db.scalar(select(func.count()).select_from(Vehicle)),
            "carpool_trips": db.scalar(select(func.count()).select_from(CarpoolTrip)),
            "fuel_readings": db.scalar(select(func.count()).select_from(FuelReading)),
            "rides_by_status": ride_counts, "carpool_bookings_by_status": booking_counts,
            "kind": "database_counts_not_financial_revenue"}
