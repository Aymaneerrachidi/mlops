import hashlib
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth_dependencies import current_user, require_role
from .db import get_db
from .models import Audit, CarpoolBooking, CarpoolTrip, DriverAvailability, Ride, Role, Ticket, User, Vehicle
from .rides import PositionIn, QuoteIn, locked_ride, pin_for, schedule_time
from .config import settings
from .rides import presence_cutoff, fresh_tracking
from .access import blocked
from .routing import calculate_route

router = APIRouter()
auth = Depends(current_user)
session = Depends(get_db)
admin = Depends(require_role(Role.admin))
active = ("accepted", "driver_arrived", "in_progress")


def now():
    return datetime.now(timezone.utc)


class Geo(BaseModel):
    q: str = Field("", max_length=140)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


@router.post("/geo")
def geo(data: Geo, user: User = auth):
    params = {"lat":data.lat, "lon":data.lon, "lang":"ar" if data.q and any("ء" <= c <= "ي" for c in data.q) else "fr", "limit":6 if data.q else 1}
    if data.q:
        params.update(q=data.q, countrycode="MA")
    try:
        response = httpx.get(os.getenv("PHOTON_URL","https://photon.komoot.io").rstrip("/") +
                             ("/api/" if data.q else "/reverse/"), params=params,
                             headers={"User-Agent":"DiniMeak/1.0"}, timeout=9)
        response.raise_for_status()
        results = []
        for feature in response.json()["features"]:
            p = feature["properties"]
            lon, lat = feature["geometry"]["coordinates"]
            address = ", ".join(dict.fromkeys(filter(None, [p.get(k) for k in ("name","street","district","city","state")])))
            if address:
                results.append(dict(label=address[:160], latitude=lat, longitude=lon, source="manual"))
        return results
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Recherche indisponible. Réessayez ou choisissez sur la carte.") from None


@router.post("/route")
def preview(data: QuoteIn, user: User = auth):
    return calculate_route(data.origin.latitude, data.origin.longitude, data.destination.latitude,
                           data.destination.longitude, data.stops)


@router.get("/fleet")
def fleet(user: User = auth, db: Session = session):
    return [{"category":v.category, "seats":v.seats, "demo":u.is_simulated}
            for v,u in db.execute(select(Vehicle,User).join(User,User.id == Vehicle.driver_id)
                .join(DriverAvailability,DriverAvailability.vehicle_id == Vehicle.id)
                .where(Vehicle.is_active, User.is_active, DriverAvailability.is_available,
                       Vehicle.driver_id != user.id,
                       DriverAvailability.updated_at >= presence_cutoff() if settings().private_pilot else True))
            if not blocked(db, user.id, u.id) and (os.getenv("REQUIRE_VERIFIED_DRIVERS","false").lower() != "true"
                or u.preferences.get("approved_vehicle") == str(v.id))]


class Place(PositionIn):
    name: str = Field(min_length=1,max_length=40)


@router.get("/places")
def places(user: User = auth):
    return user.places


@router.post("/places")
def save(data: Place, user: User = auth, db: Session = session):
    value = data.model_dump(exclude={"name"})
    saved = dict(user.places)
    if data.name == "_recent":
        saved["_recent"] = [value]+[x for x in saved.get("_recent",[]) if x != value][:5]
    else:
        saved[data.name] = value
    user.places = saved
    db.commit()
    return saved


@router.get("/rides/{key}/pin")
def pin(key: uuid.UUID, user: User = auth, db: Session = session):
    ride = locked_ride(db,key)
    if user.id != ride.passenger_id or ride.status not in active[:2]:
        raise HTTPException(403)
    return {"pin":pin_for(ride)}


class Schedule(BaseModel):
    departure_local: str


@router.post("/rides/{key}/schedule")
def change(key: uuid.UUID, data: Schedule, user: User = auth, db: Session = session):
    ride = locked_ride(db,key)
    if user.id != ride.passenger_id or not ride.scheduled_at or ride.scheduled_at <= now() or ride.status != "requested":
        raise HTTPException(403)
    ride.scheduled_at = schedule_time(data.departure_local)
    db.commit()
    return ride.scheduled_at


@router.post("/rides/{key}/decline")
def decline(key: uuid.UUID, user: User = Depends(require_role(Role.driver)), db: Session = session):
    ride = locked_ride(db,key)
    if ride.demo_mode or ride.status != "requested" or ride.passenger_id == user.id:
        raise HTTPException(409)
    ride.declined = list(set(ride.declined+[str(user.id)]))
    db.commit()


@router.post("/rides/{key}/position")
def position(key: uuid.UUID, data: PositionIn, user: User = auth, db: Session = session):
    ride = locked_ride(db,key)
    if user.id != ride.driver_id or ride.status not in active:
        raise HTTPException(403)
    ride.tracking = dict(data.model_dump(), at=now().isoformat())
    db.commit()


@router.post("/rides/{key}/position/stop", status_code=204)
def stop_tracking(key: uuid.UUID, user: User = auth, db: Session = session):
    ride = locked_ride(db,key)
    if ride.driver_id != user.id:
        raise HTTPException(403)
    ride.tracking = None
    db.commit()


@router.post("/rides/{key}/sharing/{action}")
def share(key: uuid.UUID, action: Literal["share","revoke"], user: User = auth, db: Session = session):
    ride = locked_ride(db,key)
    if user.id != ride.passenger_id or ride.status not in active:
        raise HTTPException(403)
    token = secrets.token_urlsafe(32)
    ride.sharing = hashlib.sha256(token.encode()).hexdigest() if action=="share" else None
    if action == "revoke":
        ride.trusted = None
    ride.share_until = now()+timedelta(hours=2) if ride.sharing else None
    db.commit()
    return {"token":token if ride.sharing else None}


class Token(BaseModel):
    token: str


@router.post("/shared")
def shared(data: Token, db: Session = session):
    ride = db.scalar(select(Ride).where(Ride.sharing==hashlib.sha256(data.token.encode()).hexdigest(),
                     Ride.share_until>now(), Ride.status.in_(active)))
    if not ride:
        raise HTTPException(404,"Lien expiré ou révoqué")
    return {"status":ride.status,"position":fresh_tracking(ride),"simulated":ride.driver_is_simulated}


@router.post("/cash/{kind}/{key}")
def cash(kind: Literal["ride","carpool"], key: uuid.UUID, user: User = auth, db: Session = session):
    if settings().private_pilot:
        raise HTTPException(403, "Aucun règlement pendant le pilote")
    item = db.get(Ride if kind=="ride" else CarpoolBooking,key,with_for_update=True)
    if not item:
        raise HTTPException(404)
    driver = item.driver_id if kind=="ride" else db.get(CarpoolTrip,item.trip_id).driver_id
    if driver != user.id or item.status != "completed":
        raise HTTPException(403)
    if kind == "carpool" and db.get(CarpoolTrip, item.trip_id).student_only:
        raise HTTPException(409, "Trajet solidaire sans règlement")
    item.paid_at = item.paid_at or now()
    db.commit()
    return item.paid_at


class Report(BaseModel):
    subject: Literal["Assistance","Signalement"]
    body: str = Field(min_length=3,max_length=1500)


@router.post("/tickets")
def report(data: Report, user: User = auth, db: Session = session):
    db.add(Ticket(owner=user.id, **data.model_dump()))
    db.commit()


@router.get("/tickets")
def tickets(user: User = auth, db: Session = session):
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if Role.admin not in [r.role for r in user.roles]:
        query = query.where(Ticket.owner==user.id)
    return db.scalars(query.limit(100)).all()


@router.post("/tickets/{key}")
def answer(key: uuid.UUID, data: Report, user: User = admin, db: Session = session):
    ticket = db.get(Ticket,key)
    if not ticket:
        raise HTTPException(404)
    ticket.answer = data.body
    db.commit()


@router.get("/admin/audit")
def journal(user: User = admin, db: Session = session):
    return db.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(100)).all()
