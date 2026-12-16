import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionLocal
from app.main import app
from app.models import (Audit, DriverAvailability, PilotInvitation, RefreshSession,
                        User, UserRole, Vehicle)
from app.security import token_digest


def test_pilot_invites_presence_and_permissions(monkeypatch):
    monkeypatch.setattr(settings(), "private_pilot", True)
    client = TestClient(app)
    codes = [secrets.token_hex(10) for _ in range(3)]
    hashes = [token_digest(code) for code in codes]
    now = datetime.now(timezone.utc)
    emails = [uuid.uuid4().hex + "@example.com" for _ in range(3)]
    with SessionLocal() as db:
        for i, digest in enumerate(hashes):
            db.add(PilotInvitation(digest=digest, allows_driver=i == 1,
                                   expires_at=now + timedelta(hours=-1 if i == 2 else 1)))
        db.commit()

    def register(i, role="passenger", code=0, consent=True):
        return client.post("/auth/register", json={
            "email": emails[i], "password": secrets.token_urlsafe(18),
            "roles": [role], "full_name": "Test pilote",
            "invitation": codes[code], "pilot_consent": consent})

    try:
        assert register(0, consent=False).status_code == 403
        assert register(0, code=2).status_code == 403
        assert register(0, "driver").status_code == 403
        assert register(0, "admin", 1).status_code == 403
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = list(pool.map(register, [0, 1]))
        assert sorted(r.status_code for r in attempts) == [201, 403]
        p = next(r.json() for r in attempts if r.status_code == 201)
        d = register(2, "driver", 1).json()
        assert p["user"]["private_pilot"] and not d["user"]["is_simulated"]
        passenger = {"Authorization": "Bearer " + p["access_token"]}
        driver = {"Authorization": "Bearer " + d["access_token"]}
        assert client.post("/driver/heartbeat", headers=passenger).status_code == 403
        assert client.post(f"/cash/ride/{uuid.uuid4()}", headers=driver).status_code == 403
        vehicle = client.post("/vehicles", headers=driver, json={
            "plate": uuid.uuid4().hex[:12], "make": "Test", "model": "Test", "seats": 3}).json()
        ready = {"is_available": True, "vehicle_id": vehicle["id"], "latitude": 34,
                 "longitude": -6.8, "position_source": "simulated"}
        assert client.put("/driver/availability", headers=driver, json=ready).status_code == 422
        ready["position_source"] = "manual"
        assert client.put("/driver/availability", headers=driver, json=ready).status_code == 200
        assert client.post("/driver/heartbeat", headers=driver).status_code == 204
        key = uuid.UUID(d["user"]["id"])
        with SessionLocal() as db:
            db.get(DriverAvailability, key).updated_at = now - timedelta(seconds=65)
            db.commit()
        assert not client.get("/driver/availability", headers=driver).json()["is_available"]
        assert client.post("/driver/heartbeat", headers=driver).status_code == 409
        assert client.get("/rides/available", headers=driver).json() == []
    finally:
        with SessionLocal() as db:
            ids = db.scalars(select(User.id).where(User.email.in_(emails))).all()
            for model, field in [(DriverAvailability, DriverAvailability.driver_id), (Vehicle, Vehicle.driver_id),
                                 (UserRole, UserRole.user_id), (RefreshSession, RefreshSession.user_id),
                                 (Audit, Audit.actor), (User, User.id)]:
                db.execute(delete(model).where(field.in_(ids)))
            db.execute(delete(PilotInvitation).where(PilotInvitation.digest.in_(hashes)))
            db.commit()
