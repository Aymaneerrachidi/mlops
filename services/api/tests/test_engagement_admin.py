import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.main import app
from app.models import (BookingMessage, CarpoolBooking, CarpoolEvent, CarpoolRating, CarpoolTrip,
                        DriverAvailability, FuelReading, Notification, PricingParameters,
                        Ride, RideEvent, RideQuote, RideRating, Role, User, UserRole, Vehicle)


def test_passenger_driver_admin_engagement_and_permissions(monkeypatch):
    monkeypatch.setattr("app.rides.calculate_route", lambda *args: {
        "provider": "test-router", "distance_m": 6000, "duration_s": 600,
        "geometry": {"type": "LineString", "coordinates": [[-6.84, 34.02], [-6.8, 34.04]]},
        "steps": []})
    client = TestClient(app)
    ids = []
    pricing_version = f"test-{uuid.uuid4().hex[:16]}"
    original_version = None

    def account(role):
        response = client.post("/auth/register", json={"email": f"eng-{uuid.uuid4()}@example.com",
            "password": "strong-test-password-123", "full_name": role.title(), "roles": [role]})
        assert response.status_code == 201, response.text
        result = response.json()
        ids.append(uuid.UUID(result["user"]["id"]))
        return result["user"]["id"], {"Authorization": f"Bearer {result['access_token']}"}

    try:
        passenger_id, passenger = account("passenger")
        driver_id, driver = account("driver")
        _, outsider = account("passenger")
        admin_id, admin = account("passenger")
        with SessionLocal() as db:
            db.add(UserRole(user_id=uuid.UUID(admin_id), role=Role.admin)); db.commit()
        assert client.get("/admin/indicators", headers=passenger).status_code == 403
        study = client.get("/admin/indicators", headers=admin).json()["study"]
        assert study == {"rides": 0, "days": 0, "min_rides": 300, "min_days": 30}
        vehicle = client.post("/vehicles", headers=driver, json={"plate": f"E-{uuid.uuid4().hex[:18]}",
            "make": "Test", "model": "Auto", "seats": 4}).json()
        assert client.get("/admin/vehicles", headers=admin).status_code == 200
        assert client.patch(f"/admin/vehicles/{vehicle['id']}", headers=passenger, json={"is_active": False}).status_code == 403
        assert client.put("/driver/availability", headers=driver, json={"is_available": True,
            "vehicle_id": vehicle["id"], "latitude": 34.02, "longitude": -6.84,
            "position_source": "simulated"}).status_code == 200
        place_a = {"label": "Rabat test", "latitude": 34.02, "longitude": -6.84, "source": "simulated"}
        place_b = {"label": "Salé test", "latitude": 34.04, "longitude": -6.80, "source": "simulated"}
        quote = client.post("/quotes", headers=passenger, json={"origin": place_a, "destination": place_b}).json()
        ride = client.post("/rides", headers=passenger, json={"quote_id": quote["id"]}).json()
        ride_id = ride["id"]
        assert client.post(f"/rides/{ride_id}/ratings", headers=passenger, json={"score": 5}).status_code == 409
        assert client.get(f"/rides/{ride_id}/receipt", headers=passenger).status_code == 409
        assert client.get(f"/conversations/ride/{ride_id}/messages", headers=passenger).status_code == 409
        assert client.post(f"/rides/{ride_id}/accept", headers=driver).status_code == 200
        assert client.patch(f"/admin/vehicles/{vehicle['id']}", headers=admin, json={"is_active": False}).status_code == 409
        assert client.get(f"/conversations/ride/{ride_id}/messages", headers=outsider).status_code == 403
        assert client.post(f"/conversations/ride/{ride_id}/messages", headers=passenger, json={"body": "  Bonjour  "}).status_code == 201
        assert client.get(f"/conversations/ride/{ride_id}/messages", headers=driver).json()[0]["body"] == "Bonjour"
        notice = client.get("/notifications", headers=driver).json()
        assert any(item["kind"] == "message" for item in notice)
        assert client.post(f"/notifications/{notice[0]['id']}/read", headers=passenger).status_code == 403
        assert client.post(f"/notifications/{notice[0]['id']}/read", headers=driver).json()["read_at"]
        assert client.post(f"/notifications/{notice[0]['id']}/read", headers=driver).json()["read_at"]
        for action in ("arrive", "start", "complete"):
            assert client.post(f"/rides/{ride_id}/{action}", headers=driver, json={"pin": client.get(f"/rides/{ride_id}/pin", headers=passenger).json()["pin"]} if action=="start" else {}).status_code == 200
        assert client.post(f"/rides/{ride_id}/ratings", headers=outsider, json={"score": 4}).status_code == 403
        assert client.post(f"/rides/{ride_id}/ratings", headers=passenger, json={"score": 6}).status_code == 422
        assert client.post(f"/rides/{ride_id}/ratings", headers=passenger, json={"score": 5, "comment": "Bien"}).status_code == 201
        assert client.post(f"/rides/{ride_id}/ratings", headers=passenger, json={"score": 4}).status_code == 409
        assert client.post(f"/rides/{ride_id}/ratings", headers=driver, json={"score": 4}).status_code == 201
        assert len(client.get(f"/rides/{ride_id}/ratings", headers=passenger).json()) == 2
        receipt = client.get(f"/rides/{ride_id}/receipt", headers=passenger).json()
        assert receipt["payment_status"] == "not_recorded" and receipt["total_estimated_mad"] == quote["pricing"]["total_mad"]
        assert client.get(f"/rides/{ride_id}/receipt", headers=outsider).status_code == 403
        assert any(item["id"] == ride_id for item in client.get("/history", headers=driver).json()["rides"])

        departure = (datetime.now(ZoneInfo("Africa/Casablanca")) + timedelta(days=2)).replace(hour=12, minute=30)
        trip = client.post("/carpools", headers=driver, json={"origin": place_a, "destination": place_b,
            "departure_local": departure.strftime("%Y-%m-%dT%H:%M"), "seats": 1,
            "vehicle_id": vehicle["id"], "estimated_cost_mad": "60.00",
            "contribution_mad": "30.00", "conditions": "Test"}).json()
        booking = client.post(f"/carpools/{trip['id']}/bookings", headers=passenger).json()
        booking_id = booking["id"]
        assert client.get(f"/carpool-bookings/{booking_id}/receipt", headers=passenger).status_code == 409
        assert client.get(f"/carpool-bookings/{booking_id}/receipt", headers=outsider).status_code == 403
        assert client.post(f"/conversations/carpool/{booking_id}/messages", headers=outsider, json={"body": "Non"}).status_code == 403
        assert client.post(f"/conversations/carpool/{booking_id}/messages", headers=driver, json={"body": "À demain"}).status_code == 201
        assert client.post(f"/carpool-bookings/{booking_id}/accept", headers=driver).status_code == 200
        assert client.get(f"/carpool-bookings/{booking_id}/receipt", headers=passenger).json()["payment_status"] == "not_recorded"
        assert any(item["id"] == booking_id for item in client.get("/history", headers=driver).json()["carpool_bookings"])
        assert client.post(f"/carpool-bookings/{booking_id}/ratings", headers=passenger, json={"score": 5}).status_code == 409
        assert client.post(f"/carpools/{trip['id']}/complete", headers=driver).status_code == 409
        with SessionLocal() as db:
            db.get(CarpoolTrip, uuid.UUID(trip["id"])).departure_at = datetime.now(timezone.utc) - timedelta(hours=1)
            db.commit()
        assert client.post(f"/carpools/{trip['id']}/complete", headers=passenger).status_code == 403
        completed_trip = client.post(f"/carpools/{trip['id']}/complete", headers=driver)
        assert completed_trip.status_code == 200 and completed_trip.json()["status"] == "completed"
        assert completed_trip.json()["bookings"][0]["status"] == "completed"
        assert client.post(f"/carpools/{trip['id']}/complete", headers=driver).status_code == 409
        assert client.post(f"/carpool-bookings/{booking_id}/ratings", headers=outsider, json={"score": 5}).status_code == 403
        assert client.post(f"/carpool-bookings/{booking_id}/ratings", headers=passenger, json={"score": 5}).status_code == 201
        assert client.post(f"/carpool-bookings/{booking_id}/ratings", headers=passenger, json={"score": 4}).status_code == 409
        assert client.post(f"/carpool-bookings/{booking_id}/ratings", headers=driver, json={"score": 4}).status_code == 201
        assert len(client.get(f"/carpool-bookings/{booking_id}/ratings", headers=driver).json()) == 2
        assert "aucun paiement" in client.get(f"/carpool-bookings/{booking_id}/receipt", headers=driver).json()["note"]
        assert client.patch(f"/admin/vehicles/{vehicle['id']}", headers=admin, json={"is_active": False}).json()["is_active"] is False
        assert client.patch(f"/admin/vehicles/{vehicle['id']}", headers=admin, json={"is_active": True}).json()["is_active"] is True

        prices = client.get("/admin/pricing", headers=admin).json()
        original_version = next(item["version"] for item in prices if item["is_active"])
        created = client.post("/admin/pricing", headers=admin, json={"version": pricing_version,
            "base_mad": 9, "per_km_mad": 2, "per_minute_mad": 0.5, "quote_valid_minutes": 10})
        assert created.status_code == 201 and created.json()["is_active"] is False
        assert client.post("/admin/pricing", headers=admin, json={"version": pricing_version,
            "base_mad": 9, "per_km_mad": 2, "per_minute_mad": 0.5, "quote_valid_minutes": 10}).status_code == 409
        assert client.post(f"/admin/pricing/{pricing_version}/activate", headers=admin).json()["is_active"] is True
        assert client.post(f"/admin/pricing/{original_version}/activate", headers=admin).json()["is_active"] is True
        assert client.post("/admin/fuel-readings", headers=passenger, json={}).status_code == 403
        assert client.post("/admin/fuel-readings", headers=admin, json={"fuel_type": "diesel",
            "price_mad_per_litre": "12.345", "observed_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "source_name": "Test déclaré", "evidence_kind": "simulated"}).status_code == 422
        fuel = client.post("/admin/fuel-readings", headers=admin, json={"fuel_type": "diesel",
            "price_mad_per_litre": "12.345", "observed_at": datetime.now(timezone.utc).isoformat(),
            "source_name": "Test déclaré", "evidence_kind": "simulated"})
        assert fuel.status_code == 201, fuel.text
        assert fuel.json()["evidence_kind"] == "simulated"
        assert client.get("/admin/reservations", headers=admin).json()["rides"]
        assert client.get("/admin/indicators", headers=admin).json()["fuel_readings"] >= 1
    finally:
        with SessionLocal() as db:
            if original_version:
                for item in db.scalars(select(PricingParameters)).all():
                    item.is_active = item.version == original_version
            db.execute(delete(BookingMessage).where(BookingMessage.sender_id.in_(ids)))
            db.execute(delete(Notification).where(Notification.user_id.in_(ids)))
            db.execute(delete(RideRating).where(RideRating.author_id.in_(ids)))
            db.execute(delete(CarpoolRating).where(CarpoolRating.author_id.in_(ids)))
            db.execute(delete(FuelReading).where(FuelReading.created_by.in_(ids)))
            trip_ids = db.scalars(select(CarpoolTrip.id).where(CarpoolTrip.driver_id.in_(ids))).all()
            if trip_ids:
                db.execute(delete(CarpoolEvent).where(CarpoolEvent.trip_id.in_(trip_ids)))
                db.execute(delete(CarpoolBooking).where(CarpoolBooking.trip_id.in_(trip_ids)))
                db.execute(delete(CarpoolTrip).where(CarpoolTrip.id.in_(trip_ids)))
            quote_ids = db.scalars(select(RideQuote.id).where(RideQuote.passenger_id.in_(ids))).all()
            if quote_ids:
                ride_ids = db.scalars(select(Ride.id).where(Ride.quote_id.in_(quote_ids))).all()
                db.execute(delete(RideEvent).where(RideEvent.ride_id.in_(ride_ids)))
                db.execute(delete(Ride).where(Ride.id.in_(ride_ids)))
                db.execute(delete(RideQuote).where(RideQuote.id.in_(quote_ids)))
            db.execute(delete(DriverAvailability).where(DriverAvailability.driver_id.in_(ids)))
            db.execute(delete(Vehicle).where(Vehicle.driver_id.in_(ids)))
            db.execute(delete(User).where(User.id.in_(ids)))
            db.execute(delete(PricingParameters).where(PricingParameters.version == pricing_version))
            db.commit()
