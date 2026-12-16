"""Explicit, isolated demo scenarios. No participation in ordinary dispatch."""
import asyncio
import base64
import math
from functools import lru_cache
from pathlib import Path
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth_dependencies import require_role
from .config import settings
from . import demo_motion
from .db import get_db, SessionLocal
from .models import DriverAvailability, Ride, RideQuote, Role, User, UserRole, Vehicle
from .rides import accept_ride, driver_transition, event, locked_ride, pin_for, offer_names, ride_out
from .security import password_hash

router = APIRouter(tags=["Simulation"])


def permitted(user):
    return user.is_active and user.is_simulated and not settings().private_pilot and not user.demo_key


@lru_cache(maxsize=2)
def portrait(name: str) -> str:
    return base64.b64encode(Path(__file__).with_name(name.lower()+".jpg").read_bytes()).decode("ascii")


def vehicle_info(category, name):
    return {
        "moto": ("Peugeot", "Kisbee 50", 1),
        "voiture": ("Dacia", "Logan", 4) if name == "Salma" else ("Renault", "Clio", 4),
        "taxi": ("Taxi", "Démo", 3),
    }[category]


@router.get("/quotes/{quote_id}/demo-drivers")
def nearby(quote_id: uuid.UUID, user: User = Depends(require_role(Role.passenger)),
           db: Session = Depends(get_db)):
    if not permitted(user):
        raise HTTPException(403, "Simulation inaccessible")
    quote = db.get(RideQuote, quote_id)
    if not quote or quote.passenger_id != user.id:
        raise HTTPException(404, "Devis introuvable")
    lat, lon = float(quote.origin_latitude), float(quote.origin_longitude)
    candidates = []
    # Deterministic offsets from pickup, never telemetry or a road distance.
    for name, north, east in (("Nabil", .003, .004), ("Salma", -.007, -.008)):
        make, model, _ = vehicle_info(quote.options.get("category", "voiture"), name)
        a = math.sin(math.radians(north)/2)**2 + math.cos(math.radians(lat)) * math.cos(
            math.radians(lat+north)) * math.sin(math.radians(east)/2)**2
        # Profile history, ratings and approach times are demonstration fixtures.
        trips, rating, minutes = (348, 4.86, 3) if name == "Nabil" else (1256, 4.97, 5)
        candidates.append({"trips": trips, "rating": rating, "minutes": minutes, "name": name, "avatar": portrait(name), "vehicle": make+" "+model,
                           "distance_m": round(12742000 * math.asin(math.sqrt(a))),
                           "position": {"label": name, "source": "simulated",
                                        "latitude": lat+north, "longitude": lon+east}})
    return candidates


def bot(db, passenger, category, refusal):
    # Serialize concurrent requests from the same demo passenger.
    key = passenger.id.hex + ("-no" if refusal else "-yes") + category
    driver = db.scalar(select(User).where(User.demo_key == key))
    name = "Nabil" if refusal else "Salma"
    make, model, seats = vehicle_info(category, name)
    if driver:
        driver.full_name = name
        driver.avatar = portrait(name)
        vehicle = db.scalar(select(Vehicle).where(Vehicle.driver_id == driver.id))
        if vehicle:
            vehicle.make, vehicle.model = make, model
            if vehicle.plate.startswith("BOT-"):
                vehicle.plate = "DM-" + driver.id.hex[:6].upper()
        return driver
    driver = User(email=uuid.uuid4().hex+"@bots.invalid", demo_key=key, is_simulated=True,
                  full_name=name, avatar=portrait(name),
                  password_hash=password_hash.hash(secrets.token_urlsafe(48)),
                  roles=[UserRole(role=Role.driver)])
    db.add(driver)
    db.flush()
    vehicle = Vehicle(driver_id=driver.id, category=category, plate="DM-"+driver.id.hex[:6].upper(),
                      make=make, model=model, seats=seats)
    db.add(vehicle)
    db.flush()
    db.add(DriverAvailability(driver_id=driver.id, vehicle_id=vehicle.id, is_available=False,
                              position_source="simulated"))
    db.flush()
    return driver


@router.post("/rides/{ride_id}/offers/{name}")
def choose_offer(ride_id: uuid.UUID, name: str, user: User = Depends(require_role(Role.passenger)),
                 db: Session = Depends(get_db)):
    ride = locked_ride(db, ride_id)
    if not permitted(user) or ride.passenger_id != user.id or ride.demo_mode != "offers":
        raise HTTPException(403, "Offre inaccessible")
    if ride.status == "accepted" and db.get(User, ride.driver_id).full_name == name:
        return ride_out(db, ride)
    if name not in offer_names(ride):
        raise HTTPException(409, "Offre indisponible")
    passenger = db.get(User, user.id, with_for_update=True)
    category = db.get(RideQuote, ride.quote_id).options.get("category", "voiture")
    driver = bot(db, passenger, category, name == "Nabil")
    ready = db.get(DriverAvailability, driver.id, with_for_update=True)
    if (not driver.is_active or not driver.is_simulated or not ready or
            db.scalar(select(Ride.id).where(Ride.driver_id == driver.id,
                      Ride.status.in_(("accepted", "driver_arrived", "in_progress"))))):
        raise HTTPException(409, "Ce conducteur est déjà en course")
    candidate = next(c for c in nearby(ride.quote_id, user, db) if c["name"] == name)
    ride.tracking = demo_motion.pickup(db.get(RideQuote, ride.quote_id), candidate)
    ready.is_available = True
    db.flush()
    return accept_ride(ride.id, driver, db)


def dispatch_one(db, now):
    if settings().private_pilot:
        return
    ride = db.scalar(select(Ride).where(
        Ride.status == "requested", Ride.demo_mode.in_(["accept", "decline", "retry"]),
        Ride.scheduled_at.is_(None), Ride.created_at <= now-timedelta(seconds=3),
        Ride.created_at > now-timedelta(minutes=20)
    ).order_by(Ride.created_at).with_for_update(skip_locked=True).limit(1))
    if not ride:
        return
    passenger = db.get(User, ride.passenger_id, with_for_update=True)
    if not permitted(passenger):
        return
    category = db.get(RideQuote, ride.quote_id).options.get("category", "voiture")
    refuse = ride.demo_mode in ("decline", "retry") and not ride.declined
    driver = bot(db, passenger, category, refuse)
    if refuse:
        ride.declined = [str(driver.id)]
        if ride.demo_mode == "decline":
            ride.demo_mode = "refused"
        event(db, ride, driver, "requested", "Nabil · refus simulé")
        db.commit()
        return
    ready = db.get(DriverAvailability, driver.id, with_for_update=True)
    if (not driver.is_active or not driver.is_simulated or not ready or
            db.scalar(select(Ride.id).where(Ride.driver_id == driver.id,
                      Ride.status.in_(("accepted","driver_arrived","in_progress"))))):
        ride.demo_mode = "refused"
        event(db, ride, driver, "requested", "Conducteur indisponible")
        db.commit()
        return
    try:
        ready.is_available = True
        db.flush()
        accept_ride(ride.id, driver, db)
    except HTTPException:
        ready.is_available = False
        ride.demo_mode = "refused"
        event(db, ride, driver, "requested", "Conducteur indisponible")
        db.commit()


def progress_one(db, now):
    if settings().private_pilot:
        return
    ride = db.scalar(select(Ride).where(
        Ride.demo_mode == "offers", Ride.tracking.is_not(None),
        ((Ride.status == "accepted") & (Ride.accepted_at <= now-timedelta(seconds=demo_motion.PICKUP_SECONDS))) |
        ((Ride.status == "in_progress") & (Ride.started_at <= now-timedelta(seconds=demo_motion.TRIP_SECONDS)))
    ).order_by(Ride.accepted_at).with_for_update(skip_locked=True).limit(1))
    if not ride or not demo_motion.state(ride, now):
        return
    passenger, driver = db.get(User, ride.passenger_id), db.get(User, ride.driver_id)
    if not (permitted(passenger) and driver.is_simulated and driver.demo_key
            and driver.demo_key.startswith(passenger.id.hex)):
        return
    if ride.status == "accepted":
        driver_transition(db, ride.id, driver, "accepted", "driver_arrived", "arrived_at")
    else:
        driver_transition(db, ride.id, driver, "in_progress", "completed", "completed_at")


def tick():
    with SessionLocal() as db:
        progress_one(db, datetime.now(timezone.utc))
    with SessionLocal() as db:
        dispatch_one(db, datetime.now(timezone.utc))


async def watch():
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.getLogger(__name__).warning("Simulation indisponible, nouvelle tentative")
        await asyncio.sleep(3)


@router.post("/rides/{ride_id}/demo/{action}")
def advance(ride_id: uuid.UUID, action: str, user: User = Depends(require_role(Role.passenger)),
            db: Session = Depends(get_db)):
    ride = locked_ride(db, ride_id)
    if not permitted(user) or ride.passenger_id != user.id or not ride.demo_mode:
        raise HTTPException(403, "Simulation inaccessible")
    if ride.demo_mode == "offers" and action != "start":
        raise HTTPException(409, "Cette étape est automatique")
    if action == "retry" and ride.demo_mode == "refused" and ride.status == "requested":
        ride.demo_mode = "accept"
        db.commit()
        return {"status": "requested"}
    driver = db.get(User, ride.driver_id) if ride.driver_id else None
    if not driver or not driver.is_simulated or not driver.demo_key or not driver.demo_key.startswith(user.id.hex):
        raise HTTPException(409, "Aucun conducteur affecté")
    steps = {"arrive": ("accepted", "driver_arrived", "arrived_at"),
             "start": ("driver_arrived", "in_progress", "started_at"),
             "complete": ("in_progress", "completed", "completed_at")}
    if action not in steps:
        raise HTTPException(409, "Étape indisponible")
    return driver_transition(db, ride.id, driver, *steps[action], pin=pin_for(ride))
