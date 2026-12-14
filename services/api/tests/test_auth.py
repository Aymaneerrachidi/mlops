import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import SessionLocal
from app.main import app
from app.models import Role, User, UserRole
from app.security import password_hash


def test_identity_lifecycle():
    client = TestClient(app)
    email = f"test-{uuid.uuid4().hex}@example.com"
    passenger_email = f"passenger-{uuid.uuid4().hex}@example.com"
    admin_email = f"admin-{uuid.uuid4().hex}@example.com"
    password = "test-password-123456"
    try:
        assert client.get("/health").json() == {"status": "ok", "database": "ok"}
        response = client.post("/auth/register", json={"email": email, "password": password,
                        "full_name": "Test Conducteur", "roles": ["passenger", "driver"]})
        assert response.status_code == 201, response.text
        session = response.json()
        assert set(session["user"]["roles"]) == {"passenger", "driver"}
        access = {"Authorization": f"Bearer {session['access_token']}"}
        assert client.get("/me", headers=access).status_code == 200
        assert client.get("/driver/portal", headers=access).status_code == 200
        assert client.get("/admin/users", headers=access).status_code == 403
        passenger_response = client.post("/auth/register", json={"email": passenger_email,
            "password": password, "full_name": "Test Passager", "roles": ["passenger"]})
        assert passenger_response.status_code == 201
        passenger_access = {"Authorization": f"Bearer {passenger_response.json()['access_token']}"}
        assert client.get("/driver/portal", headers=passenger_access).status_code == 403
        assert client.get("/me").status_code == 401
        assert client.patch("/me/profile", headers=access, json={"phone": "+212600000000"}).json()["phone"] == "+212600000000"
        assert client.post("/auth/register", json={"email": admin_email, "password": password,
                           "full_name": "Faux Admin", "roles": ["admin"]}).status_code == 403
        rotated_response = client.post("/auth/refresh", json={"refresh_token": session["refresh_token"]})
        assert rotated_response.status_code == 200
        rotated = rotated_response.json()
        assert client.post("/auth/refresh", json={"refresh_token": session["refresh_token"]}).status_code == 401
        assert client.get("/me", headers=access).status_code == 401
        assert client.post("/auth/logout", headers={"Authorization": f"Bearer {rotated['access_token']}"},
                           json={"refresh_token": rotated["refresh_token"]}).status_code == 204
        assert client.post("/auth/refresh", json={"refresh_token": rotated["refresh_token"]}).status_code == 401
        assert client.get("/me", headers={"Authorization": f"Bearer {rotated['access_token']}"}).status_code == 401
        assert client.post("/auth/login", json={"email": email, "password": password}).status_code == 200
        with SessionLocal() as db:
            admin = User(email=admin_email, full_name="Admin Test", password_hash=password_hash.hash(password))
            admin.roles = [UserRole(role=Role.admin)]
            db.add(admin)
            db.commit()
        admin_login = client.post("/auth/login", json={"email": admin_email, "password": password})
        assert admin_login.status_code == 200
        assert client.get("/admin/users", headers={"Authorization": f"Bearer {admin_login.json()['access_token']}"}).status_code == 200
    finally:
        with SessionLocal() as db:
            for address in (email, passenger_email, admin_email):
                user = db.scalar(select(User).where(User.email == address))
                if user:
                    db.delete(user)
            db.commit()
