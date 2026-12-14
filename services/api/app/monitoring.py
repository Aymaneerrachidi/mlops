"""Availability, API traffic and scoped NYC experiment quality signals."""
import json
import math
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter as PromCounter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth_dependencies import current_user, require_role
from .db import get_db
from .models import ModelPrediction, Role, User

router = APIRouter(tags=["Surveillance"])
REFERENCE = Path(__file__).resolve().parents[3] / "ml/monitoring_reference.json"
REQUESTS = PromCounter("dini_api_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("dini_api_request_duration_seconds", "HTTP duration", ["method", "route"],
                    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10))
MODEL_INFO = Gauge("dini_model_snapshot_info", "Serving snapshot metadata", ["domain", "served_version", "source"])
DRIFT = Gauge("dini_model_input_psi", "Input PSI vs NYC training", ["feature"])
DRIFT_ROWS = Gauge("dini_model_input_window_rows", "NYC prediction rows in current drift window")
MAE = Gauge("dini_model_observed_mae_minutes", "MAE on recorded observed durations", ["source", "served_version"])
MAE_ROWS = Gauge("dini_model_observed_rows", "Observed duration rows", ["source", "served_version"])
DATA_OK = Gauge("dini_monitoring_database_available", "Monitoring database read succeeded")


class ActualIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    actual_minutes: float = Field(gt=0, le=1440)
    actual_kind: Literal["observed", "simulated"]
    source_note: str = Field(min_length=4, max_length=240)


def prediction_out(item: ModelPrediction) -> dict:
    return {"id": str(item.id), "domain": item.domain, "source": item.source,
            "served_version": item.served_version, "features": item.features,
            "predicted_minutes": float(item.predicted_minutes), "created_at": item.created_at.isoformat(),
            "actual_minutes": float(item.actual_minutes) if item.actual_minutes is not None else None,
            "actual_kind": item.actual_kind, "actual_source_note": item.actual_source_note,
            "observed_at": item.observed_at.isoformat() if item.observed_at else None}


@router.get("/ml/predictions/{prediction_id}")
def get_prediction(prediction_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(ModelPrediction, prediction_id)
    if item is None:
        raise HTTPException(404, "Prédiction introuvable")
    if item.user_id != user.id and Role.admin not in {role.role for role in user.roles}:
        raise HTTPException(403, "Accès refusé")
    return prediction_out(item)


@router.post("/ml/predictions/{prediction_id}/actual")
def record_actual(prediction_id: uuid.UUID, data: ActualIn,
                  _: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    item = db.scalar(select(ModelPrediction).where(ModelPrediction.id == prediction_id).with_for_update())
    if item is None:
        raise HTTPException(404, "Prédiction introuvable")
    if item.actual_minutes is not None:
        if (float(item.actual_minutes) == round(data.actual_minutes, 4) and
                item.actual_kind == data.actual_kind and item.actual_source_note == data.source_note.strip()):
            return prediction_out(item)
        raise HTTPException(409, "Durée déjà enregistrée ; correction administrative distincte requise")
    item.actual_minutes = round(data.actual_minutes, 4)
    item.actual_kind = data.actual_kind
    item.actual_source_note = data.source_note.strip()
    item.observed_at = datetime.now(timezone.utc)
    db.commit()
    return prediction_out(item)


def psi(reference_counts: dict[str, int], categories: list[str], values: list[int]) -> float:
    live = Counter(str(value) if str(value) in categories else "other" for value in values)
    names = list(reference_counts)
    reference_n = sum(reference_counts.values())
    live_n = len(values)
    smoothing = 0.5
    result = 0.0
    for name in names:
        expected = (reference_counts[name] + smoothing) / (reference_n + smoothing * len(names))
        actual = (live[name] + smoothing) / (live_n + smoothing * len(names))
        result += (actual - expected) * math.log(actual / expected)
    return result


def snapshot(db: Session) -> dict:
    from .ml_inference import SERVING, metadata

    try:
        info = metadata()
        version = str(info["registry_version"])
        primary_present = (SERVING / "model.joblib").is_file()
        fallback_present = (SERVING / "fallback.joblib").is_file()
        model = {"domain": info["domain"], "registry_name": info["registry_name"],
                 "registry_version": info["registry_version"], "selected_model": info["selected_model"],
                 "validated_for_morocco": False, "primary_snapshot_present": primary_present,
                 "fallback_snapshot_present": fallback_present}
        model_state = "available" if primary_present else "fallback_only" if fallback_present else "unavailable"
    except HTTPException:
        version = None
        model = None
        model_state = "unavailable"
    total = db.scalar(select(func.count()).select_from(ModelPrediction)) or 0
    observed = db.scalars(select(ModelPrediction).where(ModelPrediction.actual_kind == "observed")
                          .order_by(ModelPrediction.created_at.desc()).limit(5000)).all()
    groups: dict[tuple[str, str], list[float]] = {}
    for item in observed:
        groups.setdefault((item.source, item.served_version), []).append(
            abs(float(item.predicted_minutes) - float(item.actual_minutes)))
    mae = [{"source": source, "served_version": served, "n": len(errors),
            "mae_minutes": sum(errors) / len(errors), "low_support": len(errors) < 30}
           for (source, served), errors in sorted(groups.items())]
    simulated = db.scalar(select(func.count()).select_from(ModelPrediction)
                          .where(ModelPrediction.actual_kind == "simulated")) or 0
    drift: dict = {"status": "reference_unavailable", "rows": 0, "features": {}, "domain": "NYC_TLC"}
    if version and REFERENCE.is_file():
        try:
            reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
            if reference["domain"] != "NYC_TLC":
                raise ValueError("Unexpected drift domain")
            recent = db.scalars(select(ModelPrediction).where(ModelPrediction.domain == "NYC_TLC",
                ModelPrediction.source == "registered_model_snapshot", ModelPrediction.served_version == version)
                .order_by(ModelPrediction.created_at.desc()).limit(500)).all()
            drift = {"status": "insufficient_data", "rows": len(recent), "minimum_rows": reference["minimum_live_rows"],
                     "reference_rows": reference["sample_rows"], "reference_sha256": reference["source_sha256"],
                     "threshold": reference["psi_alert_threshold"], "features": {}, "domain": "NYC_TLC"}
            if len(recent) >= reference["minimum_live_rows"]:
                for feature, config in reference["features"].items():
                    score = psi(config["counts"], config["categories"], [item.features[feature] for item in recent])
                    drift["features"][feature] = {"psi": score, "above_demo_threshold": score >= reference["psi_alert_threshold"]}
                drift["status"] = "measured"
        except (ValueError, KeyError, OSError):
            drift = {"status": "reference_invalid", "rows": 0, "features": {}, "domain": "NYC_TLC"}
    return {"model_status": model_state, "model": model, "predictions_total": total,
            "observed_durations_recent": len(observed), "simulated_durations_total": simulated,
            "mae_by_source": mae, "drift": drift,
            "note": "NYC experiment only; observed labels require administrator provenance; simulated labels excluded from MAE"}


@router.get("/admin/monitoring")
def admin_monitoring(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    return snapshot(db)


@router.get("/metrics", include_in_schema=False)
def metrics(db: Session = Depends(get_db)):
    try:
        report = snapshot(db)
        DATA_OK.set(1)
        MODEL_INFO.clear()
        if report["model"]:
            MODEL_INFO.labels(report["model"]["domain"], str(report["model"]["registry_version"]),
                              "registered_model_snapshot").set(1)
        DRIFT.clear()
        DRIFT_ROWS.set(report["drift"]["rows"])
        for feature in ("PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday"):
            item = report["drift"]["features"].get(feature)
            if item:
                DRIFT.labels(feature).set(item["psi"])
        MAE.clear()
        MAE_ROWS.clear()
        for item in report["mae_by_source"]:
            MAE.labels(item["source"], item["served_version"]).set(item["mae_minutes"])
            MAE_ROWS.labels(item["source"], item["served_version"]).set(item["n"])
    except Exception:
        DATA_OK.set(0)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


async def instrument(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        template = route.path if route is not None else "unmatched"
        REQUESTS.labels(request.method, template, str(status)).inc()
        LATENCY.labels(request.method, template).observe(time.perf_counter() - started)
