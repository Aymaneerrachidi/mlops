"""A QR is an opaque one-time code. Proof images are never shared."""
import base64
import hashlib
import io
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import qrcode
import zxingcpp
from fastapi import APIRouter, Depends, HTTPException
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .access import blocked
from .auth_dependencies import current_user
from .db import get_db
from .everyday import clean_proof
from .models import Card, User, Role, Ride
from .rides import driver_transition, locked_ride, pin_for

router = APIRouter(prefix="/cards", tags=["Cartes et profils"])
auth, session = Depends(current_user), Depends(get_db)


class Photo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo: str | None = Field(max_length=2800000, repr=False)


class Issue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: Literal["profile", "student", "pickup"]
    ride: uuid.UUID | None = None


class Scan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    photo: str | None = Field(None, max_length=2800000, repr=False)
    code: str | None = Field(None, max_length=32, repr=False)
    ride: uuid.UUID | None = None


def public_card(person):
    return dict(name=person.full_name, avatar=person.avatar, simulated=person.is_simulated,
                roles=[r.role.value for r in person.roles])


@router.get("/me")
def my_card(user: User = auth):
    return public_card(user)


@router.post("/photo")
def update_photo(data: Photo, user: User = auth, db: Session = session):
    user.avatar = clean_proof(data.photo, size=384) if data.photo is not None else None
    db.execute(delete(Card).where(Card.owner == user.id))
    db.commit()
    return public_card(user)


def student(user):
    info = user.student_pass or {}
    if info.get("status") != "approved" or datetime.fromisoformat(info["until"]) <= datetime.now(timezone.utc):
        raise HTTPException(403, "Pass étudiant absent ou expiré")
    return info


@router.post("/issue")
def issue(data: Issue, user: User = auth, db: Session = session):
    subject = None
    if data.purpose == "student":
        subject = uuid.UUID(student(user)["id"])
    elif data.purpose == "pickup":
        if not data.ride:
            raise HTTPException(422, "Course requise")
        ride = locked_ride(db, data.ride)
        if ride.passenger_id != user.id or ride.status != "driver_arrived":
            raise HTTPException(403, "Attendez votre conducteur")
        subject = ride.id
    code = secrets.token_hex(8).upper()
    until = datetime.now(timezone.utc) + timedelta(minutes=3)
    values = dict(digest=hashlib.sha256(code.encode()).hexdigest(), subject=subject, expires=until)
    db.execute(insert(Card).values(owner=user.id, purpose=data.purpose, **values)
               .on_conflict_do_update(index_elements=["owner", "purpose"], set_=values))
    buf = io.BytesIO()
    qrcode.make("DM1-" + code).convert("RGB").save(buf, "JPEG", quality=98)
    db.commit()
    return dict(code=code, image=base64.b64encode(buf.getvalue()).decode(), expires=until)


@router.post("/verify")
def verify(data: Scan, user: User = auth, db: Session = session):
    if bool(data.code) == bool(data.photo):
        raise HTTPException(422, "Choisissez une photo ou un code")
    code = (data.code or "").strip().upper().replace(" ", "")
    if data.photo:
        with Image.open(io.BytesIO(base64.b64decode(clean_proof(data.photo)))) as image:
            symbol = zxingcpp.read_barcode(image, formats=zxingcpp.BarcodeFormat.QRCode)
            if not symbol or not symbol.valid or not symbol.text.startswith("DM1-"):
                raise HTTPException(422, "QR illisible. Cadrez le carré entier ou saisissez le code.")
            code = symbol.text
    digest = hashlib.sha256(code.removeprefix("DM1-").encode()).hexdigest()
    # Lock the ride before the card, matching the issuance order.
    ride = locked_ride(db, data.ride) if data.ride else None
    card = db.scalar(select(Card).where(Card.digest == digest).with_for_update())
    if not card or card.expires <= datetime.now(timezone.utc):
        raise HTTPException(410, "Code expiré, remplacé ou déjà utilisé")
    owner = db.get(User, card.owner)
    if not owner.is_active or blocked(db, owner.id, user.id) or owner.id == user.id:
        raise HTTPException(403, "Vérification non autorisée")
    if card.purpose == "pickup":
        if not ride or ride.id != card.subject or ride.driver_id != user.id or ride.passenger_id != owner.id:
            raise HTTPException(403, "Utilisez le QR de cette course avec le conducteur affecté")
        db.delete(card)
        driver_transition(db, ride.id, user, "driver_arrived", "in_progress", "started_at", pin_for(ride))
        return {"purpose": "pickup"}
    if ride:
        raise HTTPException(422, "Présentez le QR de départ")
    result = {"purpose": card.purpose, **public_card(owner)}
    if card.purpose == "student":
        if not {r.role for r in user.roles} & {Role.driver, Role.admin}:
            raise HTTPException(403, "Contrôle réservé au conducteur ou à l’administration")
        info = student(owner)
        if str(card.subject) != info["id"]:
            raise HTTPException(410, "Pass remplacé")
        result.update(campus=info["campus"]["label"], until=info["until"])
    db.delete(card)
    db.commit()
    return result


@router.post("/revoke")
def revoke(data: Issue, user: User = auth, db: Session = session):
    db.execute(delete(Card).where(Card.owner == user.id, Card.purpose == data.purpose))
    db.commit()
    return {"revoked": True}


@router.get("/ride/{ride_id}")
def counterpart(ride_id: uuid.UUID, user: User = auth, db: Session = session):
    ride = db.get(Ride, ride_id)
    if (not ride or ride.status not in {"accepted", "driver_arrived", "in_progress"}
            or user.id not in (ride.passenger_id, ride.driver_id)):
        raise HTTPException(404, "Profil indisponible")
    other = db.get(User, ride.driver_id if user.id == ride.passenger_id else ride.passenger_id)
    if not other or not other.is_active or blocked(db, user.id, other.id):
        raise HTTPException(404, "Profil indisponible")
    return {"name": other.full_name, "avatar": other.avatar, "simulated": other.is_simulated}
