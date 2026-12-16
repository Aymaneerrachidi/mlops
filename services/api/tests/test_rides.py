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
        payload = {k: quote[k] for k in ("origin", "destination")}
        compare = client.post("/quotes/compare", headers=passenger, json=payload)
        assert compare.json() == {"voiture": 32.51, "taxi": 13.60, "moto": 18.97}
        assert client.post("/quotes/compare", headers=driver_a, json=payload).status_code == 403
        assert client.post("/quotes/compare", headers=passenger, json={**payload, "total_mad": 1}).status_code == 422
        with SessionLocal() as db:
            assert len(db.scalars(select(RideQuote).where(RideQuote.passenger_id == uuid.UUID(passenger_id))).all()) == 1
        assert quote["pricing"] == {"version": "demo-2026-12-v1", "base_mad": 8.0,
            "distance_mad": 19.51, "duration_mad": 5.0, "total_mad": 32.51,
            "currency": "MAD", "kind": "non_official_estimate"}
        assert quote["route"]["kind"] == "calculated_osm_osrm"
        assert client.post("/rides", headers=passenger, json={"quote_id": quote["id"], "total_mad": 1}).status_code == 422
        assert client.post("/daily/contacts",headers=passenger,json={"trusted":outsider_id}).is_success
        arrival = {"quote":quote["id"], "arrival_local":"2099-10-02T12:00"}
        assert client.post("/daily/leave",headers=outsider,json=arrival).status_code == 404
        assert client.post("/daily/leave",headers=passenger,json=arrival).is_success
        ride_response = client.post("/rides", headers=passenger, json={"quote_id": quote["id"],"landmark":"Porte nord"})
        assert ride_response.json()["quote"]["options"]["landmark"] == "Porte nord"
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
        path = f"/rides/{ride_id}"
        assert client.post(path + "/position", headers=loser, json=payload["origin"]).status_code == 403
        assert client.post(path + "/position", headers=winner, json=payload["origin"]).is_success
        assert client.post(path + "/sharing/share", headers=outsider).status_code == 403
        old = client.post(path + "/sharing/share", headers=passenger).json()
        share = client.post(path + "/sharing/share", headers=passenger).json()
        assert client.post("/shared", json=old).status_code == 404
        state = next(r for r in client.get("/rides",headers=passenger).json() if r["id"]==ride_id)
        assert state["link_until"] and state["trusted_tracking"]
        assert client.post(path+"/position/stop",headers=loser).status_code==403
        assert client.post(path+"/position/stop",headers=winner).status_code==204
        assert client.post("/shared",json=share).json()["position"] is None
        assert client.post(path + "/position", headers=winner, json=payload["origin"]).is_success
        assert client.post("/shared", json=share).json()["position"]["latitude"] == 34.02
        assert client.get("/daily",headers=outsider).json()["following"][0]["position"]["latitude"] == 34.02
        assert client.get("/daily",headers=loser).json()["following"] == []
        with SessionLocal() as db:
            tracked = db.get(Ride, uuid.UUID(ride_id))
            tracked.tracking = {**tracked.tracking, "at": (datetime.now(timezone.utc)-timedelta(seconds=65)).isoformat()}
            db.commit()
        assert client.post("/shared", json=share).json()["position"] is None
        assert client.get(path, headers=passenger).json()["tracking"] is None
        assert client.post(path + "/sharing/revoke", headers=passenger).is_success
        assert client.post("/shared", json=share).status_code == 404
        state = next(r for r in client.get("/rides",headers=passenger).json() if r["id"]==ride_id)
        assert state["link_until"] is None and not state["trusted_tracking"]
        assert client.get("/daily",headers=outsider).json()["following"] == []
        assert client.post(f"/rides/{ride_id}/start", headers=winner, json={}).status_code == 409
        assert client.post(f"/rides/{ride_id}/arrive", headers=loser, json={}).status_code == 403
        assert client.post(f"/rides/{ride_id}/arrive", headers=winner, json={}).status_code == 200
        assert client.get(f"/rides/{ride_id}/pin", headers=winner).status_code == 403
        assert client.post(f"/rides/{ride_id}/start", headers=winner, json={}).status_code == 422
        assert client.post(f"/rides/{ride_id}/start", headers=winner, json={"pin": client.get(f"/rides/{ride_id}/pin", headers=passenger).json()["pin"]}).status_code == 200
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
        body = {"quote_id": extra_quote["id"], "departure_local": "2001-01-01T09:00"}
        assert client.post("/rides", headers=passenger, json=body).status_code == 422
        body["departure_local"] = (datetime.now(timezone.utc)+timedelta(days=2)).strftime("%Y-%m-%dT09:00")
        cancel_ride = client.post("/rides", headers=passenger, json=body).json()
        assert cancel_ride["scheduled_at"]
        path = f"/rides/{cancel_ride['id']}"
        assert client.post(path+"/accept", headers=loser, json={}).status_code == 409
        change = {"departure_local": body["departure_local"].replace("09:00","10:00")}
        assert client.post(path+"/schedule", headers=outsider, json=change).status_code == 403
        assert client.post(path+"/schedule", headers=passenger, json=change).status_code == 200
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
