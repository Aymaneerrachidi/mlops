"""Recurring campus schedules. A membership never reserves a seat."""
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .access import blocked, eligible, can_join
from .auth_dependencies import current_user, require_role
from .carpools import CASABLANCA, CampusRequestIn, local_to_utc, accepted_count, trip_out
from .db import get_db
from .models import CampusCircle, CircleMember, CarpoolTrip, Role, User

router = APIRouter(prefix="/circles", tags=["Cercles campus"])


def future(circle):
    now = datetime.now(timezone.utc)
    return [at for value in circle.dates if (at := datetime.fromisoformat(value)) > now]


def student_allowed(user, circle, at):
    return eligible(user, SimpleNamespace(departure_at=at,
        destination_latitude=circle.campus["latitude"], destination_longitude=circle.campus["longitude"]))


def people(db, circle, viewer):
    dates = future(circle)
    if not dates:
        return []
    members = db.execute(select(User, CircleMember.volunteer).join(CircleMember, CircleMember.user_id == User.id)
        .where(CircleMember.circle_id == circle.id, User.is_active, User.is_simulated == viewer.is_simulated))
    return [(person, driver) for person, driver in members if not blocked(db, viewer.id, person.id)
            and (driver or student_allowed(person, circle, dates[0]))]


def describe(db, circle, viewer):
    dates = future(circle)
    roles = {r.role for r in viewer.roles}
    if not dates or circle.simulated != viewer.is_simulated:
        return None
    student = Role.passenger in roles and student_allowed(viewer, circle, dates[0])
    if not student and Role.driver not in roles:
        return None
    members = people(db, circle, viewer)
    count = sum(not volunteer for _, volunteer in members)
    mode = next(("driver" if volunteer else "student" for u, volunteer in members if u.id == viewer.id), None)
    if not count and not mode:
        return None
    published = set(db.scalars(select(CarpoolTrip.departure_at).where(
        CarpoolTrip.circle_id == circle.id, CarpoolTrip.driver_id == viewer.id, CarpoolTrip.status == "published")))
    return dict(id=circle.id, origin=circle.origin, destination=circle.campus, students=count,
        volunteers=len(members)-count, membership=mode, can_study=student,
        simulated=circle.simulated, total=len(circle.dates),
        dates=[dict(at=d, local=d.astimezone(CASABLANCA).strftime("%Y-%m-%dT%H:%M"), posted=d in published) for d in dates])


def load_circle(db, key, user):
    circle = db.get(CampusCircle, key, with_for_update=True)
    if not circle or not describe(db, circle, user):
        raise HTTPException(404, "Cercle indisponible")
    return circle


@router.get("")
def directory(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(CampusCircle).where(CampusCircle.ends_at > datetime.now(timezone.utc),
        CampusCircle.simulated == user.is_simulated))
    return sorted([item for c in rows if (item := describe(db,c,user))],
                  key=lambda item: (not item["membership"],item["dates"][0]["at"]))


def enroll(db, circle, user, volunteer):
    old = db.get(CircleMember, (circle.id,user.id))
    if old and old.volunteer != volunteer:
        raise HTTPException(409, "Quittez ce cercle avant de changer de rôle")
    if not old:
        db.add(CircleMember(circle_id=circle.id, user_id=user.id, volunteer=volunteer))
    db.commit()
    return {"id":circle.id}


@router.post("")
def create(data: CampusRequestIn, weeks: int = 8, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    if weeks not in (4,8,16):
        raise HTTPException(422, "Choisissez 4, 8 ou 16 semaines")
    start = local_to_utc(data.departure_local)
    now = datetime.now(timezone.utc)
    if not now < start <= now + timedelta(days=28):
        raise HTTPException(422, "Premier départ dans les 28 prochains jours")
    local = start.astimezone(CASABLANCA)
    dates = [local_to_utc((local+timedelta(weeks=i)).strftime("%Y-%m-%dT%H:%M")) for i in range(weeks)]
    info = user.student_pass or {}
    if info.get("status") != "approved" or dates[-1] >= datetime.fromisoformat(info["until"]):
        raise HTTPException(403, "Pass étudiant requis jusqu’au dernier départ")
    campus = info["campus"]
    origin = data.origin.model_dump()
    if abs(origin["latitude"]-campus["latitude"])<.00001 and abs(origin["longitude"]-campus["longitude"])<.00001:
        raise HTTPException(422, "Choisissez un départ différent du campus")
    key = [user.is_simulated, data.departure_local, weeks,
           *[round(p[k],5) for p in (origin,campus) for k in ("latitude","longitude")]]
    digest = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    db.execute(insert(CampusCircle).values(fingerprint=digest, origin=origin, campus=campus,
        simulated=user.is_simulated, dates=[d.isoformat() for d in dates], ends_at=dates[-1])
        .on_conflict_do_nothing(index_elements=["fingerprint"]))
    circle = db.scalar(select(CampusCircle).where(CampusCircle.fingerprint == digest).with_for_update())
    if any(blocked(db,user.id,uid) for uid in db.scalars(select(CircleMember.user_id).where(CircleMember.circle_id==circle.id))):
        raise HTTPException(409, "Choisissez un autre point ou un autre horaire")
    return enroll(db,circle,user,False)


@router.post("/{key}/join")
def join(key: uuid.UUID, volunteer: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    circle = load_circle(db,key,user)
    required = Role.driver if volunteer else Role.passenger
    if required not in {r.role for r in user.roles} or (not volunteer and not student_allowed(user,circle,future(circle)[0])):
        raise HTTPException(403, "Rôle ou pass incompatible")
    if any(blocked(db,user.id,uid) for uid in db.scalars(select(CircleMember.user_id).where(CircleMember.circle_id==key))):
        raise HTTPException(409, "Cercle indisponible")
    return enroll(db,circle,user,volunteer)


@router.post("/{key}/leave")
def leave(key: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = db.get(CircleMember,(key,user.id),with_for_update=True)
    if member:
        db.delete(member)
        db.commit()
    return {"left":True}


@router.get("/{key}/offers")
def offers(key: uuid.UUID, user: User = Depends(require_role(Role.passenger)), db: Session = Depends(get_db)):
    circle = db.get(CampusCircle,key)
    member = db.get(CircleMember,(key,user.id))
    if not circle or not member or member.volunteer or circle.simulated != user.is_simulated:
        raise HTTPException(403, "Rejoignez le cercle comme étudiant")
    rows = db.scalars(select(CarpoolTrip).where(CarpoolTrip.circle_id==key, CarpoolTrip.status=="published",
        CarpoolTrip.departure_at>datetime.now(timezone.utc)).order_by(CarpoolTrip.departure_at))
    return [trip_out(db,t,user) for t in rows if t.driver_id!=user.id and can_join(db,user,t)
            and accepted_count(db,t.id)<t.seats_total]


def check_series(db,user,data,dates):
    circle = load_circle(db,data.circle_id,user)
    members = people(db,circle,user)
    if not any(vol and u.id==user.id for u,vol in members):
        raise HTTPException(403, "Rejoignez le cercle comme conducteur")
    if (not data.student_only or data.origin.model_dump()!=circle.origin or data.destination.model_dump()!=circle.campus
            or not set(dates).issubset(future(circle)) or not any(not v for _,v in members)):
        raise HTTPException(422, "Vérifiez les points, les dates et les étudiants du cercle")
    return [person for person,vol in members if not vol]
