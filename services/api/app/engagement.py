"""Booking conversations, in-app notifications, ratings and non-payment receipts."""
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth_dependencies import current_user
from .config import settings
from .db import get_db
from .models import (BookingMessage, CarpoolBooking, CarpoolRating, CarpoolTrip, Notification,
                     Ride, RideQuote, RideRating, Role, User)

router = APIRouter(tags=["Suivi et échanges"])


class MessageIn(BaseModel):
    nonce: str | None = Field(None, min_length=8, max_length=80)
    model_config = ConfigDict(extra="forbid")
    body: str = Field(min_length=1, max_length=2000)


class RatingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


def conversation(db: Session, kind: str, booking_id: uuid.UUID, user: User):
    if kind == "ride":
        booking = db.get(Ride, booking_id)
        if booking is None:
            raise HTTPException(404, "Course introuvable")
        if booking.driver_id is None:
            raise HTTPException(409, "Messagerie disponible après acceptation")
        participants = (booking.passenger_id, booking.driver_id)
        column = BookingMessage.ride_id
    elif kind == "carpool":
        booking = db.get(CarpoolBooking, booking_id)
        if booking is None:
            raise HTTPException(404, "Réservation introuvable")
        trip = db.get(CarpoolTrip, booking.trip_id)
        participants = (booking.passenger_id, trip.driver_id)
        column = BookingMessage.carpool_booking_id
    else:
        raise HTTPException(422, "Type de réservation invalide")
    if user.id not in participants:
        raise HTTPException(403, "Accès refusé")
    return booking, participants[0] if user.id == participants[1] else participants[1], column


def message_out(item: BookingMessage) -> dict:
    return {"id": str(item.id), "sender_id": str(item.sender_id), "recipient_id": str(item.recipient_id),
            "body": item.body, "created_at": item.created_at.isoformat()}


@router.get("/conversations/{kind}/{booking_id}/messages")
def messages(kind: Literal["ride", "carpool"], booking_id: uuid.UUID,
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    _, _, column = conversation(db, kind, booking_id, user)
    items = db.scalars(select(BookingMessage).where(column == booking_id)
                       .order_by(BookingMessage.created_at, BookingMessage.id).limit(200)).all()
    return [message_out(item) for item in items]


@router.post("/conversations/{kind}/{booking_id}/messages", status_code=201)
def send_message(kind: Literal["ride", "carpool"], booking_id: uuid.UUID, data: MessageIn,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    from .access import blocked
    booking, recipient, _ = conversation(db, kind, booking_id, user)
    if blocked(db, user.id, recipient):
        raise HTTPException(403, "Messagerie bloquée")
    if booking.status in ("cancelled", "refused"):
        raise HTTPException(409, "Conversation fermée")
    body = data.body.strip()
    if not body:
        raise HTTPException(422, "Message vide")
    if data.nonce:
        db.scalar(select(User.id).where(User.id == user.id).with_for_update())
        previous = db.scalar(select(BookingMessage).where(BookingMessage.sender_id == user.id,
                             BookingMessage.nonce == data.nonce))
        if previous:
            if booking_id not in (previous.ride_id, previous.carpool_booking_id) or previous.body != body:
                raise HTTPException(409, "Identifiant déjà utilisé")
            return message_out(previous)
    item = BookingMessage(nonce=data.nonce, sender_id=user.id, recipient_id=recipient, body=body,
                          ride_id=booking_id if kind == "ride" else None,
                          carpool_booking_id=booking_id if kind == "carpool" else None)
    db.add(item)
    db.add(Notification(user_id=recipient, kind="message", title="Nouveau message de réservation",
                        target_type=kind, target_id=booking_id))
    db.commit(); db.refresh(item)
    return message_out(item)


def notification_out(item: Notification) -> dict:
    return {"id": str(item.id), "kind": item.kind, "title": item.title,
            "target_type": item.target_type, "target_id": str(item.target_id) if item.target_id else None,
            "created_at": item.created_at.isoformat(), "read_at": item.read_at.isoformat() if item.read_at else None}


@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [notification_out(item) for item in db.scalars(select(Notification).where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(100)).all()]


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(Notification, notification_id)
    if item is None:
        raise HTTPException(404, "Notification introuvable")
    if item.user_id != user.id:
        raise HTTPException(403, "Accès refusé")
    if item.read_at is None:
        item.read_at = datetime.now(timezone.utc)
        db.commit()
    return notification_out(item)


def rating_out(item: RideRating) -> dict:
    return {"id": str(item.id), "ride_id": str(item.ride_id), "author_id": str(item.author_id),
            "recipient_id": str(item.recipient_id), "score": item.score, "comment": item.comment,
            "created_at": item.created_at.isoformat()}


@router.get("/rides/{ride_id}/ratings")
def ride_ratings(ride_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if ride is None:
        raise HTTPException(404, "Course introuvable")
    if user.id not in (ride.passenger_id, ride.driver_id) and Role.admin not in {r.role for r in user.roles}:
        raise HTTPException(403, "Accès refusé")
    return [rating_out(item) for item in db.scalars(select(RideRating).where(RideRating.ride_id == ride_id)
            .order_by(RideRating.created_at, RideRating.id)).all()]


@router.post("/rides/{ride_id}/ratings", status_code=201)
def rate_ride(ride_id: uuid.UUID, data: RatingIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ride = db.scalar(select(Ride).where(Ride.id == ride_id).with_for_update())
    if ride is None:
        raise HTTPException(404, "Course introuvable")
    if ride.status != "completed" or ride.driver_id is None:
        raise HTTPException(409, "Évaluation possible après une course terminée")
    if user.id not in (ride.passenger_id, ride.driver_id):
        raise HTTPException(403, "Accès refusé")
    if db.scalar(select(RideRating.id).where(RideRating.ride_id == ride_id, RideRating.author_id == user.id)):
        raise HTTPException(409, "Évaluation déjà enregistrée")
    recipient = ride.driver_id if user.id == ride.passenger_id else ride.passenger_id
    item = RideRating(ride_id=ride_id, author_id=user.id, recipient_id=recipient,
                      score=data.score, comment=data.comment.strip() or None if data.comment else None)
    db.add(item)
    db.add(Notification(user_id=recipient, kind="rating", title="Nouvelle évaluation de course",
                        target_type="ride", target_id=ride_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Évaluation déjà enregistrée") from None
    db.refresh(item)
    return rating_out(item)


@router.get("/rides/{ride_id}/receipt")
def ride_receipt(ride_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ride = db.get(Ride, ride_id)
    if ride is None:
        raise HTTPException(404, "Course introuvable")
    if user.id not in (ride.passenger_id, ride.driver_id):
        raise HTTPException(403, "Accès refusé")
    if ride.status != "completed":
        raise HTTPException(409, "Récapitulatif disponible après la course")
    quote = db.get(RideQuote, ride.quote_id)
    return {"reference": str(ride.id), "kind": "ride_summary_not_payment_receipt",
            "payment_status": "cash_received" if ride.paid_at else "not_recorded", "currency": "MAD", "completed_at": ride.completed_at.isoformat(),
            "origin": quote.origin_label, "destination": quote.destination_label,
            "pricing_version": quote.pricing_version, "base_mad": float(quote.base_mad),
            "distance_mad": float(quote.distance_mad), "duration_mad": float(quote.duration_mad),
            "total_estimated_mad": float(quote.total_mad), "note": "Essai privé gratuit. Montant indicatif, rien à payer." if settings().private_pilot else "Espèces reçues selon le conducteur" if ride.paid_at else "Montant du devis estimatif, non officiel ; aucun paiement attesté."}


@router.get("/carpool-bookings/{booking_id}/receipt")
def carpool_receipt(booking_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    booking = db.get(CarpoolBooking, booking_id)
    if booking is None:
        raise HTTPException(404, "Réservation introuvable")
    trip = db.get(CarpoolTrip, booking.trip_id)
    if user.id not in (booking.passenger_id, trip.driver_id):
        raise HTTPException(403, "Accès refusé")
    if booking.status not in ("accepted", "completed") or trip.status not in ("published", "completed"):
        raise HTTPException(409, "Récapitulatif indisponible")
    return {"reference": str(booking.id), "kind": "carpool_booking_summary_not_payment_receipt",
            "payment_status": "cash_received" if booking.paid_at else "not_recorded", "currency": "MAD", "departure_at": trip.departure_at.isoformat(),
            "origin": trip.origin_label, "destination": trip.destination_label,
            "share_rule_version": trip.share_rule_version, "contribution_mad": float(trip.contribution_mad)*booking.quantity,
            "note": "Essai privé gratuit. Montant indicatif, rien à payer." if settings().private_pilot else "Espèces reçues selon le conducteur" if booking.paid_at else "Contribution proposée ; trajet déclaré terminé par le conducteur sans vérification indépendante ; aucun paiement attesté." if trip.status == "completed" else
                    "Contribution proposée par le conducteur ; aucun paiement ni trajet effectué attesté."}


def carpool_rating_out(item: CarpoolRating) -> dict:
    return {"id": str(item.id), "booking_id": str(item.booking_id), "author_id": str(item.author_id),
            "recipient_id": str(item.recipient_id), "score": item.score, "comment": item.comment,
            "created_at": item.created_at.isoformat()}


@router.get("/carpool-bookings/{booking_id}/ratings")
def carpool_ratings(booking_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    booking = db.get(CarpoolBooking, booking_id)
    if booking is None:
        raise HTTPException(404, "Réservation introuvable")
    trip = db.get(CarpoolTrip, booking.trip_id)
    if user.id not in (booking.passenger_id, trip.driver_id):
        raise HTTPException(403, "Accès refusé")
    return [carpool_rating_out(item) for item in db.scalars(select(CarpoolRating)
            .where(CarpoolRating.booking_id == booking_id).order_by(CarpoolRating.created_at, CarpoolRating.id)).all()]


@router.post("/carpool-bookings/{booking_id}/ratings", status_code=201)
def rate_carpool(booking_id: uuid.UUID, data: RatingIn,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    booking = db.scalar(select(CarpoolBooking).where(CarpoolBooking.id == booking_id).with_for_update())
    if booking is None:
        raise HTTPException(404, "Réservation introuvable")
    trip = db.get(CarpoolTrip, booking.trip_id)
    if booking.status != "completed" or trip.status != "completed":
        raise HTTPException(409, "Évaluation possible après un covoiturage terminé")
    if user.id not in (booking.passenger_id, trip.driver_id):
        raise HTTPException(403, "Accès refusé")
    if db.scalar(select(CarpoolRating.id).where(CarpoolRating.booking_id == booking_id,
                                                CarpoolRating.author_id == user.id)):
        raise HTTPException(409, "Évaluation déjà enregistrée")
    recipient = trip.driver_id if user.id == booking.passenger_id else booking.passenger_id
    item = CarpoolRating(booking_id=booking_id, author_id=user.id, recipient_id=recipient,
                         score=data.score, comment=data.comment.strip() or None if data.comment else None)
    db.add(item)
    db.add(Notification(user_id=recipient, kind="rating", title="Nouvelle évaluation de covoiturage",
                        target_type="carpool", target_id=booking_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Évaluation déjà enregistrée") from None
    db.refresh(item)
    return carpool_rating_out(item)


@router.get("/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rides = db.scalars(select(Ride).where(or_(Ride.passenger_id == user.id, Ride.driver_id == user.id))
                       .order_by(Ride.created_at.desc()).limit(100)).all()
    bookings = db.scalars(select(CarpoolBooking).join(CarpoolTrip, CarpoolBooking.trip_id == CarpoolTrip.id)
                          .where(or_(CarpoolBooking.passenger_id == user.id, CarpoolTrip.driver_id == user.id))
                          .order_by(CarpoolBooking.created_at.desc()).limit(100)).all()
    trips = db.scalars(select(CarpoolTrip).where(CarpoolTrip.driver_id == user.id)
                       .order_by(CarpoolTrip.created_at.desc()).limit(100)).all()
    return {"rides": [{"id": str(r.id), "status": r.status, "created_at": r.created_at.isoformat()} for r in rides],
            "carpool_bookings": [{"id": str(b.id), "trip_id": str(b.trip_id), "status": b.status,
                                   "created_at": b.created_at.isoformat()} for b in bookings],
            "carpool_trips": [{"id": str(t.id), "status": t.status,
                                "created_at": t.created_at.isoformat()} for t in trips]}
