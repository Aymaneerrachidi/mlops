import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.main import app
from app.models import DriverAvailability, Ride, RideEvent, RideQuote, User, Vehicle


def test_ride_flow_and_single_acceptance(monkeypatch):
    monkeypatch.setattr("app.rides.calculate_route", lambda *args: {
        "provider": "test-router", "distance_m": 6000, "duration_s": 600,
        "geometry": {"type": "LineString", "coordinates": [[-6.84, 34.02], [-6.8, 34.04]]},
        "steps": [{"road": "Avenue test", "distance_m": 6000}],
    })
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:20]
    password = "strong-test-password-123"

    def account(role):
        email = f"{role}-{uuid.uuid4().hex}@example.com"
        response = client.post("/auth/register", json={"email": email, "password": password,
                                "full_name": role.title(), "roles": [role]})
        assert response.status_code == 201, response.text
        data = response.json()
        return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}

    ids = []
    try:
        passenger_id, passenger = account("passenger"); ids.append(passenger_id)
        driver_a_id, driver_a = account("driver"); ids.append(driver_a_id)
        driver_b_id, driver_b = account("driver"); ids.append(driver_b_id)
        outsider_id, outsider = account("passenger"); ids.append(outsider_id)
        with SessionLocal() as db:
            for driver_id in (driver_a_id, driver_b_id):
                db.get(User, uuid.UUID(driver_id)).is_simulated = True
            db.commit()
        for n, (driver_id, headers) in enumerate(((driver_a_id, driver_a), (driver_b_id, driver_b))):
            vehicle = client.post("/vehicles", headers=headers, json={"plate": f"TEST-{suffix}-{n}",
                "make": "Demo", "model": "Vehicle", "seats": 4})
            assert vehicle.status_code == 201, vehicle.text
            ready = client.put("/driver/availability", headers=headers, json={"is_available": True,
                "vehicle_id": vehicle.json()["id"], "latitude": 34.02, "longitude": -6.84,
                "position_source": "simulated"})
            assert ready.status_code == 200, ready.text
        quote_response = client.post("/quotes", headers=passenger, json={
            "origin": {"label": "Départ test", "latitude": 34.02, "longitude": -6.84, "source": "simulated"},
            "destination": {"label": "Arrivée test", "latitude": 34.04, "longitude": -6.80, "source": "simulated"}})
        assert quote_response.status_code == 201, quote_response.text
        quote = quote_response.json()
        assert quote["pricing"] == {"version": "demo-2026-12-v1", "base_mad": 8.0,
            "distance_mad": 12.0, "duration_mad": 5.0, "total_mad": 25.0,
            "currency": "MAD", "kind": "non_official_estimate"}
        assert quote["route"]["kind"] == "calculated_osm_osrm"
        assert client.post("/rides", headers=passenger, json={"quote_id": quote["id"], "total_mad": 1}).status_code == 422
        ride_response = client.post("/rides", headers=passenger, json={"quote_id": quote["id"]})
        assert ride_response.status_code == 201, ride_response.text
        ride_id = ride_response.json()["id"]
        assert client.post("/rides", headers=passenger, json={"quote_id": quote["id"]}).status_code == 409
        assert client.get(f"/rides/{ride_id}", headers=outsider).status_code == 403
        assert client.post(f"/rides/{ride_id}/arrive", headers=passenger, json={}).status_code == 403

        def accept(headers):
            return client.post(f"/rides/{ride_id}/accept", headers=headers, json={})

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(accept, (driver_a, driver_b)))
        assert sorted(result.status_code for result in results) == [200, 409], [result.text for result in results]
        winner = driver_a if results[0].status_code == 200 else driver_b
        loser = driver_b if winner is driver_a else driver_a
        assert client.post(f"/rides/{ride_id}/start", headers=winner, json={}).status_code == 409
        assert client.post(f"/rides/{ride_id}/arrive", headers=loser, json={}).status_code == 403
        assert client.post(f"/rides/{ride_id}/arrive", headers=winner, json={}).status_code == 200
        assert client.post(f"/rides/{ride_id}/start", headers=winner, json={}).status_code == 200
        assert client.post(f"/rides/{ride_id}/cancel", headers=passenger, json={"reason": "Test"}).status_code == 403
        completed = client.post(f"/rides/{ride_id}/complete", headers=winner, json={})
        assert completed.status_code == 200
        assert completed.json()["status"] == "completed"
        assert completed.json()["driver_is_simulated"] is True
        assert [event["to_status"] for event in completed.json()["events"]] == ["requested", "accepted", "driver_arrived", "in_progress", "completed"]
        assert client.post(f"/rides/{ride_id}/cancel", headers=passenger, json={"reason": "Test"}).status_code == 409
        assert client.get("/driver/availability", headers=winner).json()["is_available"] is False
        extra_quote = client.post("/quotes", headers=passenger, json={
            "origin": {"label": "Départ test", "latitude": 34.02, "longitude": -6.84, "source": "simulated"},
            "destination": {"label": "Arrivée test", "latitude": 34.04, "longitude": -6.80, "source": "simulated"}}).json()
        cancel_ride = client.post("/rides", headers=passenger, json={"quote_id": extra_quote["id"]}).json()
        cancelled = client.post(f"/rides/{cancel_ride['id']}/cancel", headers=passenger, json={"reason": "Changement de plan"})
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"
        expired_quote = client.post("/quotes", headers=passenger, json={
            "origin": {"label": "Départ test", "latitude": 34.02, "longitude": -6.84, "source": "simulated"},
            "destination": {"label": "Arrivée test", "latitude": 34.04, "longitude": -6.80, "source": "simulated"}}).json()
        with SessionLocal() as db:
            db.get(RideQuote, uuid.UUID(expired_quote["id"])).valid_until = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()
        assert client.post("/rides", headers=passenger, json={"quote_id": expired_quote["id"]}).status_code == 409
    finally:
        with SessionLocal() as db:
            db.execute(delete(RideEvent).where(RideEvent.actor_id.in_([uuid.UUID(i) for i in ids])))
            quote_ids = db.scalars(select(RideQuote.id).where(RideQuote.passenger_id.in_([uuid.UUID(i) for i in ids]))).all()
            if quote_ids:
                db.execute(delete(Ride).where(Ride.quote_id.in_(quote_ids)))
                db.execute(delete(RideQuote).where(RideQuote.id.in_(quote_ids)))
            db.execute(delete(DriverAvailability).where(DriverAvailability.driver_id.in_([uuid.UUID(i) for i in ids])))
            db.execute(delete(Vehicle).where(Vehicle.driver_id.in_([uuid.UUID(i) for i in ids])))
            db.execute(delete(User).where(User.id.in_([uuid.UUID(i) for i in ids])))
            db.commit()
