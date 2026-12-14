import uuid

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db import SessionLocal
from app.main import app
from app.models import Role, User, UserRole


def test_prediction_observation_permissions_and_metrics():
    client = TestClient(app)
    ids = []

    def register():
        result = client.post("/auth/register", json={"email": f"mon-{uuid.uuid4()}@example.com",
            "password": "strong-test-password-123", "full_name": "Monitor Test", "roles": ["passenger"]})
        assert result.status_code == 201, result.text
        ids.append(uuid.UUID(result.json()["user"]["id"]))
        return {"Authorization": f"Bearer {result.json()['access_token']}"}

    try:
        owner, outsider, admin = register(), register(), register()
        with SessionLocal() as db:
            db.add(UserRole(user_id=ids[2], role=Role.admin))
            db.commit()
        prediction = client.post("/ml/nyc-duration/estimate", headers=owner, json={
            "pickup_zone_id": 161, "dropoff_zone_id": 236,
            "pickup_at_utc": "2024-03-15T16:00:00Z"})
        assert prediction.status_code == 200, prediction.text
        prediction_id = prediction.json()["prediction_id"]
        assert client.get(f"/ml/predictions/{prediction_id}", headers=outsider).status_code == 403
        assert client.get(f"/ml/predictions/{prediction_id}", headers=owner).status_code == 200
        actual = {"actual_minutes": 15.0, "actual_kind": "simulated", "source_note": "test simulated"}
        assert client.post(f"/ml/predictions/{prediction_id}/actual", headers=owner, json=actual).status_code == 403
        assert client.get("/admin/monitoring", headers=owner).status_code == 403
        before = client.get("/admin/monitoring", headers=admin).json()
        assert before["drift"]["status"] == "insufficient_data"
        assert client.post(f"/ml/predictions/{prediction_id}/actual", headers=admin, json=actual).status_code == 200
        assert client.post(f"/ml/predictions/{prediction_id}/actual", headers=admin, json=actual).status_code == 200
        assert client.post(f"/ml/predictions/{prediction_id}/actual", headers=admin,
                           json={**actual, "actual_minutes": 16.0}).status_code == 409
        after = client.get("/admin/monitoring", headers=admin).json()
        assert after["simulated_durations_total"] >= 1
        assert after["mae_by_source"] == before["mae_by_source"]
        second = client.post("/ml/nyc-duration/estimate", headers=owner, json={
            "pickup_zone_id": 161, "dropoff_zone_id": 236,
            "pickup_at_utc": "2024-03-15T16:00:00Z"}).json()
        observed = {"actual_minutes": 15.0, "actual_kind": "observed", "source_note": "test observation recorded"}
        assert client.post(f"/ml/predictions/{second['prediction_id']}/actual", headers=admin,
                           json=observed).status_code == 200
        measured = client.get("/admin/monitoring", headers=admin).json()
        group = next(item for item in measured["mae_by_source"] if item["source"] == second["source"]
                     and item["served_version"] == second["served_version"])
        assert group["n"] >= 1 and group["mae_minutes"] >= 0
        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "dini_api_requests_total" in metrics.text
        assert "dini_monitoring_database_available 1.0" in metrics.text
    finally:
        with SessionLocal() as db:
            db.execute(delete(User).where(User.id.in_(ids)))
            db.commit()
