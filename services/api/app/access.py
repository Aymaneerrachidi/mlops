import os
from datetime import datetime
from math import radians, sin, cos, asin, sqrt
from fastapi import HTTPException
from .models import User


def blocked(db, left, right):
    if not left or not right or left == right:
        return False
    return (str(right) in db.get(User, left).preferences.get("blocked", []) or
            str(left) in db.get(User, right).preferences.get("blocked", []))


def check_driver(user, vehicle_id):
    if os.getenv("REQUIRE_VERIFIED_DRIVERS", "false").lower() == "true" and (
        not vehicle_id or user.preferences.get("approved_vehicle") != str(vehicle_id)
    ):
        raise HTTPException(403, "Véhicule et conducteur à faire valider")


def eligible(user, trip):
    info = user.student_pass or {}
    if not user.is_active or info.get("status") != "approved" or trip.departure_at >= datetime.fromisoformat(info["until"]):
        return False
    campus = info["campus"]
    a, b = radians(campus["latitude"]), radians(float(trip.destination_latitude))
    delta = radians(campus["longitude"] - float(trip.destination_longitude))
    h = sin((a-b)/2)**2 + cos(a)*cos(b)*sin(delta/2)**2
    return 12742000 * asin(sqrt(min(1, h))) <= 500


def can_join(db, user, trip):
    if trip.student_only and not eligible(user, trip):
        return False
    driver = db.get(User, trip.driver_id)
    return (driver.is_active and not blocked(db, user.id, trip.driver_id)
            and (not trip.community or driver.community == trip.community == user.community))
