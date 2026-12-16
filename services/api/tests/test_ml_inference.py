import json
import shutil
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app import ml_inference
from app.db import SessionLocal
from app.main import app
from app.models import User


def test_nyc_model_version_explanation_and_explicit_fallback(tmp_path, monkeypatch):
    client = TestClient(app)
    response = client.post("/auth/register", json={"email": f"ml-{uuid.uuid4()}@example.com",
        "password": "strong-test-password-123", "full_name": "ML Test", "roles": ["passenger"]})
    assert response.status_code == 201, response.text
    user_id = uuid.UUID(response.json()["user"]["id"])
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    for name in ("metadata.json", "model.joblib", "fallback.joblib"):
        shutil.copy2(ml_inference.SERVING / name, tmp_path / name)
    snapshot = ml_inference.SERVING / "men"
    monkeypatch.setattr(ml_inference, "SERVING", tmp_path)
    payload = {"pickup_zone_id": 161, "dropoff_zone_id": 236, "pickup_at_utc": "2024-03-15T16:00:00Z"}
    try:
        address = {"address": "02 rue ait baha commune sidi belyout"}
        assert client.post("/ml/region", json=address).status_code == 401
        assert client.post("/ml/region", json=address, headers=headers).status_code == 503
        shutil.copytree(snapshot, tmp_path / "men")
        result = client.post("/ml/region", json=address, headers=headers).json()
        assert result["region"] == "Casablanca-Settat" and result["evidence"]
        assert client.post("/ml/region", json={"address":"الرباط"}, headers=headers).status_code == 422
        (tmp_path / "men/region.joblib").write_bytes(b"invalid")
        assert client.post("/ml/region", json=address, headers=headers).status_code == 503
        normal = client.post("/ml/nyc-duration/estimate", json=payload, headers=headers)
        assert normal.status_code == 200, normal.text
        result = normal.json()
        assert result["source"] == "registered_model_snapshot"
        assert result["served_version"] == str(result["registry_version"])
        assert result["registry_version"] == json.loads((tmp_path / "metadata.json").read_text())["registry_version"]
        assert result["domain"] == "NYC_TLC" and result["validated_for_morocco"] is False
        assert result["predicted_minutes"] >= 0
        assert len(result["explanation"]["feature_changes"]) == 4
        assert result["explanation"]["additive"] is False
        assert client.post("/ml/nyc-duration/estimate", json={**payload, "pickup_at_utc": "2024-03-15T16:00:00"}, headers=headers).status_code == 422
        (tmp_path / "model.joblib").unlink()
        fallback = client.post("/ml/nyc-duration/estimate", json=payload, headers=headers)
        assert fallback.status_code == 200
        assert fallback.json()["source"] == "simple_reference_fallback"
        assert fallback.json()["served_version"].startswith("sha256:")
        assert fallback.json()["fallback_reason"]
        assert fallback.json()["explanation"]["method"] == "constant_median"
        (tmp_path / "fallback.joblib").unlink()
        assert client.post("/ml/nyc-duration/estimate", json=payload, headers=headers).status_code == 503
    finally:
        with SessionLocal() as db:
            db.execute(delete(User).where(User.id == user_id))
            db.commit()
