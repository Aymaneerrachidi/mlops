"""Personal settings, moderation, opt-in tracking and aggregate reports."""
import base64
import io
import os
from PIL import Image, ImageOps
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, delete, update, or_, text
from sqlalchemy.orm import Session

from .access import blocked
from .auth_dependencies import current_user, require_role
from .db import get_db
from .models import (BookingMessage, CarpoolBooking, CarpoolTrip, DriverAvailability,
                     Notification, RefreshSession, Ride, RideQuote, Role, Ticket, User, Vehicle)
from .rides import PositionIn, fresh_tracking
from .security import password_hash

router = APIRouter(prefix="/daily")
auth, session = Depends(current_user), Depends(get_db)
admin = Depends(require_role(Role.admin))
active = ("accepted", "driver_arrived", "in_progress")
zone = ZoneInfo("Africa/Casablanca")


def lock_user(db, key):
    return db.scalar(select(User).where(User.id == key).with_for_update().execution_options(populate_existing=True))


def change(user, **values):
    user.preferences = {**user.preferences, **values}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Journey(Strict):
    name: str = Field(min_length=2, max_length=50)
    points: list[PositionIn] = Field(min_length=2, max_length=4)


def solidarity(db, user):
    from sqlalchemy import func
    from sqlalchemy.orm import aliased
    passenger = aliased(User)
    # Keep demonstration activity separate even if a real account joins a simulated trip.
    demo = or_(CarpoolTrip.driver_is_simulated, passenger.is_simulated,
               CarpoolTrip.origin_source=="simulated", CarpoolTrip.destination_source=="simulated")
    rows = db.execute(select(
        func.count(CarpoolTrip.id.distinct()).filter(CarpoolTrip.driver_id == user.id),
        func.count(passenger.id.distinct()).filter(CarpoolTrip.driver_id == user.id),
        func.count().filter(passenger.id == user.id)
    ).select_from(CarpoolTrip).join(CarpoolBooking,CarpoolTrip.id==CarpoolBooking.trip_id)
      .join(passenger, passenger.id==CarpoolBooking.passenger_id)
      .where(CarpoolTrip.student_only, CarpoolTrip.status=="completed", CarpoolBooking.status=="completed",
             CarpoolTrip.contribution_mad==0, demo if user.is_simulated else ~demo,
             or_(CarpoolTrip.driver_id==user.id, passenger.id==user.id))).one()
    journeys, students, received = rows
    levels = [(1,"Premier geste"),(5,"Conducteur solidaire"),(15,"Ami des étudiants"),(30,"Ambassadeur du campus")]
    return dict(journeys=journeys, students=students, received=received,
                badge=next((label for n,label in reversed(levels) if journeys>=n),None),
                remaining=next((n-journeys for n,_ in levels if n>journeys),0))


@router.get("")
def profile(user: User = auth, db: Session = session):
    following = []
    for ride in db.scalars(select(Ride).where(Ride.trusted == str(user.id), Ride.status.in_(active))):
        if not blocked(db, user.id, ride.passenger_id) and not blocked(db, user.id, ride.driver_id):
            following.append(dict(name=db.get(User, ride.passenger_id).full_name,
                                  position=fresh_tracking(ride), simulated=ride.driver_is_simulated))
    return {**user.preferences, "solidarity": solidarity(db,user), "student_pass": user.student_pass, "community": user.community, "following": following,
            "push": bool(user.device_token), "push_enabled": os.getenv("EXPO_PUSH_ENABLED") == "true"}


@router.post("/journey")
def journey(data: Journey, user: User = auth, db: Session = session):
    user = lock_user(db, user.id)
    others = [j for j in user.preferences.get("journeys", []) if j["name"] != data.name]
    change(user, journeys=[data.model_dump(), *others][:10])
    db.commit()


class Remove(Strict):
    name: str


@router.post("/forget")
def forget(data: Remove, user: User = auth, db: Session = session):
    user = lock_user(db, user.id)
    change(user, journeys=[j for j in user.preferences.get("journeys", []) if j["name"] != data.name])
    db.commit()


class Contacts(Strict):
    phone: str = Field(default="", pattern=r"^(?:\+?[0-9]{8,15})?$")
    trusted: uuid.UUID | None = None


@router.post("/contacts")
def contacts(data: Contacts, user: User = auth, db: Session = session):
    user = lock_user(db, user.id)
    if data.trusted:
        other = db.get(User, data.trusted)
        if not other or not other.is_active or data.trusted == user.id or blocked(db, user.id, other.id):
            raise HTTPException(422, "Contact indisponible")
    target = str(data.trusted) if data.trusted else None
    if user.preferences.get("trusted") != target:
        db.execute(update(Ride).where(Ride.passenger_id == user.id).values(trusted=None))
    change(user, phone=data.phone, trusted=target)
    db.commit()


class Block(Strict):
    target: uuid.UUID
    enabled: bool


@router.post("/block")
def block(data: Block, user: User = auth, db: Session = session):
    user = lock_user(db, user.id)
    if data.target == user.id or not db.get(User, data.target):
        raise HTTPException(422, "Compte invalide")
    keys = set(user.preferences.get("blocked", []))
    if data.enabled:
        keys.add(str(data.target))
        if user.preferences.get("trusted") == str(data.target):
            change(user, trusted=None)
        for actor, viewer in ((user.id, data.target), (data.target, user.id)):
            db.execute(update(Ride).where(or_(Ride.passenger_id == actor, Ride.driver_id == actor),
                                          Ride.trusted == str(viewer)).values(trusted=None))
    else:
        keys.discard(str(data.target))
    change(user, blocked=sorted(keys))
    db.commit()


class Request(Strict):
    community: str = Field(default="", max_length=80)
    vehicle: uuid.UUID | None = None


@router.post("/review")
def review(data: Request, user: User = auth, db: Session = session):
    user = lock_user(db, user.id)
    if not data.community and not data.vehicle:
        raise HTTPException(422, "Précisez l’établissement ou le véhicule")
    if data.vehicle:
        vehicle = db.get(Vehicle, data.vehicle)
        if not vehicle or not vehicle.is_active or vehicle.driver_id != user.id:
            raise HTTPException(403, "Véhicule non autorisé")
    change(user, review={**data.model_dump(mode="json"), "id": str(uuid.uuid4())})
    db.commit()


@router.get("/reviews")
def reviews(_: User = admin, db: Session = session):
    result = []
    for u in db.scalars(select(User).where(User.is_active, User.preferences["review"]["id"].astext.is_not(None))):
        req = u.preferences["review"]
        car = db.get(Vehicle, uuid.UUID(req["vehicle"])) if req.get("vehicle") else None
        result.append({**req, "user": u.id, "name": u.full_name, "email": u.email, "plate": car.plate if car else None})
    return result


class Decision(Strict):
    user: uuid.UUID
    request: uuid.UUID
    approve: bool


@router.post("/decision")
def decide(data: Decision, actor: User = admin, db: Session = session):
    u = lock_user(db, data.user)
    req = u.preferences.get("review") if u else None
    if not req or req["id"] != str(data.request) or not u.is_active or actor.id == u.id:
        raise HTTPException(409, "Dossier indisponible")
    if data.approve:
        if req["community"]:
            u.community = req["community"].casefold()
        if req["vehicle"]:
            vehicle = db.get(Vehicle, uuid.UUID(req["vehicle"]))
            if not vehicle or not vehicle.is_active or vehicle.driver_id != u.id:
                raise HTTPException(409, "Véhicule indisponible")
            change(u, approved_vehicle=req["vehicle"])
    change(u, review=None)
    db.add(Notification(user_id=u.id, kind="review", title="Vérification acceptée" if data.approve else "Vérification refusée"))
    db.commit()


class Incident(Strict):
    ride: uuid.UUID
    detail: str = Field(min_length=4, max_length=1200)


@router.post("/incident")
def incident(data: Incident, user: User = auth, db: Session = session):
    ride = db.get(Ride, data.ride)
    if not ride or user.id not in (ride.driver_id, ride.passenger_id):
        raise HTTPException(403, "Accès refusé")
    db.add(Ticket(owner=user.id, subject="Incident course", body=f"{ride.id} · {data.detail}"))
    db.commit()


def earnings_summary(items):
    from decimal import Decimal

    gross = sum((q.total_mad for _, q in items), Decimal(0))
    paid = sum((q.total_mad for r, q in items if r.paid_at), Decimal(0))

    def expense(key):
        values = [(q.options or {}).get(key) for _, q in items]
        if None in values:
            return None
        return sum((Decimal(str(value)) for value in values), Decimal(0))

    fuel = expense("fuel_mad")
    maintenance = expense("maintenance_mad")
    known = fuel is not None and maintenance is not None
    return {"count": len(items), "gross": float(gross), "paid": float(paid),
            "fuel": float(fuel) if fuel is not None else None,
            "maintenance": float(maintenance) if maintenance is not None else None,
            "after_fuel": float(gross - fuel) if fuel is not None else None,
            "paid_after_costs": float(paid - fuel - maintenance) if known else None}


@router.get("/earnings")
def earnings(user: User = Depends(require_role(Role.driver)), db: Session = session):
    today = datetime.now(zone).date()
    start = today - timedelta(days=today.weekday())
    rows = db.execute(select(Ride, RideQuote).join(RideQuote).where(
        Ride.driver_id == user.id, Ride.status == "completed",
        Ride.completed_at >= datetime.combine(start, datetime.min.time(), tzinfo=zone))).all()
    return {"day": earnings_summary([(r,q) for r,q in rows if r.completed_at.astimezone(zone).date() == today]),
            "week": earnings_summary(rows)}


@router.get("/demand")
def demand(user: User = Depends(require_role(Role.driver)), db: Session = session):
    # Suppress small cells and exclude demo accounts, simulated positions and exact coordinates.
    rows = db.execute(text("""
        SELECT floor(q.origin_latitude * 50)/50 + .01 AS latitude,
               floor(q.origin_longitude * 50)/50 + .01 AS longitude, count(*) AS requests
          FROM rides r JOIN ride_quotes q ON r.quote_id=q.id JOIN users u ON u.id=r.passenger_id
         WHERE r.created_at >= now() - interval '28 days' AND NOT u.is_simulated
           AND q.origin_source != 'simulated' AND q.destination_source != 'simulated'
           AND r.driver_is_simulated IS NOT TRUE
         GROUP BY 1,2 HAVING count(DISTINCT r.passenger_id)>=5 ORDER BY 3 DESC LIMIT 60
    """)).mappings()
    cells = [dict(row) for row in rows]
    for cell in cells:
        cell["latitude"] = float(cell["latitude"])
        cell["longitude"] = float(cell["longitude"])
    return cells


class Device(Strict):
    token: str = Field(default="", pattern=r"^(?:(?:Expo|Exponent)PushToken\[[a-zA-Z0-9_-]{10,160}\])?$")


@router.post("/push")
def push(data: Device, user: User = auth, db: Session = session):
    if data.token and os.getenv("EXPO_PUSH_ENABLED") != "true":
        raise HTTPException(503, "Envoi Expo désactivé")
    user = lock_user(db, user.id)
    user.device_token = data.token or None
    change(user, push_since=datetime.now(timezone.utc).isoformat())
    db.commit()


def dispatch(db):
    if os.getenv("EXPO_PUSH_ENABLED") != "true":
        return
    rows = db.execute(select(Notification, User).join(User).where(User.is_active,
        User.device_token.is_not(None), Notification.read_at.is_(None), Notification.push_state.is_(None),
        Notification.created_at > datetime.now(timezone.utc)-timedelta(minutes=10))
        .order_by(Notification.created_at).limit(30).with_for_update(skip_locked=True)).all()
    batch = []
    for item, owner in rows:
        if item.created_at < datetime.fromisoformat(owner.preferences["push_since"]):
            item.push_state = "skipped"
        else:
            batch.append((item, owner))
    if batch:
        headers = {}
        if os.getenv("EXPO_ACCESS_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["EXPO_ACCESS_TOKEN"]
        try:
            result = httpx.post("https://exp.host/--/api/v2/push/send", headers=headers, timeout=6,
                json=[{"to": u.device_token, "title": "Dini Meak", "body": "Nouvelle activité dans votre compte"}
                      for _, u in batch]).raise_for_status().json()["data"]
            for (item, owner), ticket in zip(batch, result, strict=True):
                item.push_state = "submitted" if ticket.get("status") == "ok" else "rejected"
                if ticket.get("details", {}).get("error") == "DeviceNotRegistered":
                    owner.device_token = None
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            db.rollback()
            return
    db.commit()


class Close(BaseModel):
    password: str = Field(max_length=128)
    confirm: Literal["SUPPRIMER"]


@router.post("/close")
def close(data: Close, user: User = auth, db: Session = session):
    u = lock_user(db, user.id)
    if Role.admin in {r.role for r in u.roles} or not password_hash.verify(data.password, u.password_hash):
        raise HTTPException(403, "Clôture refusée")
    if (db.scalar(select(Ride.id).where(or_(Ride.driver_id == u.id, Ride.passenger_id == u.id),
                                       Ride.status.in_((*active,"requested")))) or
            db.scalar(select(CarpoolTrip.id).where(CarpoolTrip.driver_id == u.id, CarpoolTrip.status == "published")) or
            db.scalar(select(CarpoolBooking.id).where(CarpoolBooking.passenger_id == u.id,
                                                      CarpoolBooking.status.in_(("requested","accepted"))))):
        raise HTTPException(409, "Terminez ou annulez vos réservations et annonces avant la clôture")
    db.execute(delete(RefreshSession).where(RefreshSession.user_id == u.id))
    db.execute(delete(DriverAvailability).where(DriverAvailability.driver_id == u.id))
    db.execute(delete(Notification).where(Notification.user_id == u.id))
    db.execute(delete(Ticket).where(Ticket.owner == u.id))
    db.execute(delete(BookingMessage).where(BookingMessage.sender_id == u.id))
    db.execute(update(Ride).where(Ride.trusted == str(u.id)).values(trusted=None))
    for v in db.scalars(select(Vehicle).where(Vehicle.driver_id == u.id)):
        v.plate, v.make, v.model, v.is_active = uuid.uuid4().hex, "-", "-", False
    u.is_active = False
    u.password_hash = password_hash.hash(secrets.token_urlsafe(32))
    u.email = f"{uuid.uuid4().hex}@deleted.example.org"
    u.full_name, u.preferences, u.places = "Compte fermé", {}, {}
    from .models import CircleMember
    db.execute(delete(CircleMember).where(CircleMember.user_id == u.id))
    u.campus_request = None
    u.student_pass = u.student_proof = u.avatar = None
    u.reset_hash = u.reset_until = u.phone = u.device_token = u.community = None
    db.commit()



class Consent(Strict):
    enabled: bool


@router.post("/study")
def consent(data: Consent, user: User = auth, db: Session = session):
    user = lock_user(db,user.id)
    change(user, study_since=datetime.now(timezone.utc).isoformat() if data.enabled else None)
    db.commit()


@router.get("/quality")
def quality(_: User = admin, db: Session = session):
    from .local_evaluation import QUERY
    eligible = db.scalar(text("SELECT count(*) FROM (" + QUERY + ") eligible"))
    # A repeated request can be a retry. No automatic penalty.
    repeated = db.scalar(text("""
        SELECT count(*) FROM (
        SELECT r.passenger_id, date_trunc('hour',r.created_at)
        FROM rides r JOIN users u ON u.id=r.passenger_id
        WHERE r.created_at > now() - interval '24 hours' AND NOT u.is_simulated
        GROUP BY 1,2 HAVING count(*) >= 5) bursts
    """))
    return {"eligible":eligible,"bursts":repeated}


class Arrival(Strict):
    quote: uuid.UUID
    arrival_local: str
    buffer: int = Field(default=10, ge=0, le=120)


@router.post("/leave")
def leave(data: Arrival, user: User = auth, db: Session = session):
    from .carpools import local_to_utc
    q = db.get(RideQuote, data.quote)
    if not q or q.passenger_id != user.id:
        raise HTTPException(404, "Devis inconnu")
    seconds = float(q.route_duration_s)
    target = local_to_utc(data.arrival_local)
    start = (target - timedelta(seconds=seconds, minutes=data.buffer)).replace(second=0,microsecond=0)
    if start <= datetime.now(timezone.utc):
        raise HTTPException(422, "Arrivée trop proche pour ce trajet et cette marge")
    return {"departure":start, "buffer":data.buffer, "source":"route_without_traffic"}


@router.get("/forecast")
def forecast(user: User = Depends(require_role(Role.driver)), db: Session = session):
    from .carpools import local_to_utc
    start = datetime.now(zone).replace(minute=0,second=0,microsecond=0,tzinfo=None)+timedelta(hours=1)
    windows = [start-timedelta(weeks=i) for i in range(5)]
    def stamp(t):
        return local_to_utc(t.strftime("%Y-%m-%dT%H:%M"))
    for t in windows:
        if stamp(t+timedelta(hours=1))-stamp(t) != timedelta(hours=1):
            raise HTTPException(422,"Heure locale non comparable")
    rows = db.execute(text("""
        WITH weeks AS (SELECT unnest(CAST(:starts AS timestamptz[])) AS start_at)
        SELECT floor(q.origin_latitude*50)/50+.01 AS latitude,
               floor(q.origin_longitude*50)/50+.01 AS longitude,
               count(*)/4.0 AS requests
          FROM weeks w JOIN rides r ON r.created_at >= w.start_at AND r.created_at < w.start_at+interval '1 hour'
          JOIN ride_quotes q ON q.id=r.quote_id JOIN users u ON u.id=r.passenger_id
         WHERE NOT u.is_simulated AND r.driver_is_simulated IS NOT TRUE
           AND q.origin_source='manual' AND q.destination_source='manual'
         GROUP BY 1,2 HAVING count(DISTINCT w.start_at)=4 AND count(DISTINCT r.passenger_id)>=5
         ORDER BY 3 DESC LIMIT 60
    """), {"starts":[stamp(t) for t in windows[1:]]}).mappings()
    return {"start":stamp(start),"cells":[{k:float(v) for k,v in row.items()} for row in rows]}


class StudentApplication(Strict):
    campus: PositionIn
    proof: str = Field(min_length=12, max_length=2800000, repr=False)


def clean_proof(value, size=1600):
    try:
        raw = base64.b64decode(value, validate=True)
        with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]) as photo:
            if photo.width * photo.height > 20000000 or getattr(photo, "is_animated", False):
                raise ValueError
            photo.draft("RGB", (1600, 1600))
            img = ImageOps.exif_transpose(photo).convert("RGB")
            img.thumbnail((size, size))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=84)
            return base64.b64encode(out.getvalue()).decode("ascii")
    except (ValueError, SyntaxError, OSError, Image.DecompressionBombError):
        raise HTTPException(422, "Photo JPEG ou PNG invalide ou trop grande") from None


@router.post("/student")
def apply_student(data: StudentApplication, user: User = Depends(require_role(Role.passenger)), db: Session = session):
    proof = clean_proof(data.proof)
    u = lock_user(db, user.id)
    info = u.student_pass or {}
    now = datetime.now(timezone.utc)
    if info.get("status") == "pending" or (info.get("status") == "approved" and datetime.fromisoformat(info["until"]) > now):
        raise HTTPException(409, "Dossier déjà en cours ou approuvé")
    from .models import CircleMember
    db.execute(delete(CircleMember).where(CircleMember.user_id == u.id, ~CircleMember.volunteer))
    u.campus_request = None
    u.student_pass = dict(id=str(uuid.uuid4()), status="pending", campus=data.campus.model_dump(), submitted=now.isoformat())
    u.student_proof = proof
    db.commit()
    return u.student_pass


@router.get("/students")
def student_queue(_: User = admin, db: Session = session):
    return [dict(**u.student_pass, user=u.id, name=u.full_name, simulated=u.is_simulated)
            for u in db.scalars(select(User).where(User.student_pass["status"].astext=="pending")
                                .order_by(User.student_pass["submitted"].astext).limit(30))]


@router.get("/students/{key}/proof")
def student_photo(key: uuid.UUID, _: User = admin, db: Session = session):
    from fastapi.responses import JSONResponse
    u = db.get(User, key)
    if not u or not u.student_proof or (u.student_pass or {}).get("status") != "pending":
        raise HTTPException(404, "Justificatif indisponible")
    return JSONResponse({"proof":u.student_proof, "id":u.student_pass["id"]}, headers={"Cache-Control":"no-store"})


class StudentDecision(Strict):
    request: uuid.UUID
    approve: bool


@router.post("/students/{key}")
def assess_student(key: uuid.UUID, data: StudentDecision, actor: User = admin, db: Session = session):
    if key == actor.id:
        raise HTTPException(403, "Auto-validation interdite")
    u = lock_user(db, key)
    if not u or not u.student_proof or (u.student_pass or {}).get("id") != str(data.request):
        raise HTTPException(409, "Dossier déjà traité ou remplacé")
    now = datetime.now(timezone.utc)
    status = "approved" if data.approve else "refused"
    u.student_pass = dict(**{k:v for k,v in u.student_pass.items() if k != "status"},
                          status=status, decided=now.isoformat(),
                          until=(now+timedelta(days=180)).isoformat() if data.approve else None)
    u.student_proof = None
    db.add(Notification(user_id=u.id, kind="student_pass", title="Pass étudiant accepté" if data.approve else "Pass étudiant refusé"))
    db.commit()
    return u.student_pass
