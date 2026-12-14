"""Explicitly scoped NYC experiment; never use it silently for Morocco."""
import hashlib
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .auth_dependencies import current_user
from .db import get_db
from .models import ModelPrediction, User

router = APIRouter(prefix="/ml", tags=["ML expérimental"])
SERVING = Path(__file__).resolve().parents[3] / "ml" / "serving"
FEATURES = ["PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday"]


class EstimateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pickup_zone_id: int = Field(ge=1, le=263)
    dropoff_zone_id: int = Field(ge=1, le=263)
    pickup_at_utc: datetime


def checksum(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


@lru_cache(maxsize=4)
def load_verified(path_string: str, expected_sha256: str, modified_ns: int):
    path = Path(path_string)
    if checksum(path) != expected_sha256:
        raise ValueError("artifact checksum mismatch")
    return joblib.load(path)


def metadata() -> dict:
    path = SERVING / "metadata.json"
    if not path.is_file():
        raise HTTPException(503, "Modèle et repli indisponibles : métadonnées absentes")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("domain") != "NYC_TLC" or value.get("validated_for_morocco") is not False:
            raise ValueError("unexpected model domain")
        return value
    except (ValueError, KeyError):
        raise HTTPException(503, "Métadonnées du modèle invalides") from None


@router.get("/status")
def status(_: User = Depends(current_user)):
    info = metadata()
    return {"domain": info["domain"], "validated_for_morocco": False,
            "registry_name": info["registry_name"], "registry_version": info["registry_version"],
            "selected_model": info["selected_model"], "model_snapshot_present": (SERVING / "model.joblib").is_file(),
            "fallback_snapshot_present": (SERVING / "fallback.joblib").is_file()}


@router.post("/nyc-duration/estimate")
def estimate(data: EstimateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.pickup_at_utc.utcoffset() is None:
        raise HTTPException(422, "pickup_at_utc doit porter un fuseau ou Z")
    info = metadata()
    local = data.pickup_at_utc.astimezone(ZoneInfo("America/New_York"))
    row = pd.DataFrame([{"PULocationID": data.pickup_zone_id, "DOLocationID": data.dropoff_zone_id,
                         "pickup_hour": local.hour, "pickup_weekday": local.weekday()}], columns=FEATURES)
    model_path = SERVING / "model.joblib"
    fallback_path = SERVING / "fallback.joblib"
    fallback_reason = None
    try:
        model = load_verified(str(model_path), info["model_sha256"], model_path.stat().st_mtime_ns)
        model_name = info["selected_model"]
        source = "registered_model_snapshot"
    except (OSError, ValueError, KeyError, ImportError, AttributeError) as exc:
        fallback_reason = f"Modèle retenu indisponible ({type(exc).__name__})"
        try:
            model = load_verified(str(fallback_path), info["fallback_sha256"], fallback_path.stat().st_mtime_ns)
        except (OSError, ValueError, KeyError, ImportError, AttributeError):
            raise HTTPException(503, f"{fallback_reason} ; repli indisponible") from None
        model_name = info["fallback_name"]
        source = "simple_reference_fallback"
    prediction = max(0.0, float(model.predict(row)[0]))
    changes = []
    if source == "registered_model_snapshot":
        for feature in FEATURES:
            alternate = row.copy()
            alternate.loc[0, feature] = info["reference_values"][feature]
            alternate_prediction = max(0.0, float(model.predict(alternate)[0]))
            changes.append({"feature": feature, "reference_value": info["reference_values"][feature],
                            "delta_minutes": prediction - alternate_prediction})
    served_version = str(info["registry_version"]) if source == "registered_model_snapshot" else f"sha256:{info['fallback_sha256'][:12]}"
    saved = ModelPrediction(user_id=user.id, domain="NYC_TLC", source=source,
                            served_version=served_version, features=row.iloc[0].to_dict(),
                            predicted_minutes=round(prediction, 4))
    db.add(saved)
    db.commit()
    return {"prediction_id": str(saved.id), "predicted_minutes": prediction, "source": source, "model_name": model_name,
            "registry_name": info["registry_name"], "registry_version": info["registry_version"],
            "served_version": served_version,
            "domain": "NYC_TLC", "validated_for_morocco": False,
            "fallback_reason": fallback_reason,
            "explanation": {"method": "one_feature_at_a_time_reference_replacement" if changes else "constant_median",
                            "additive": False, "feature_changes": changes}}
