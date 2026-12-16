"""Offline evaluation only. No identifiers, labels or exact coordinates in the report."""
import json
import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sqlalchemy import text

ZONE = ZoneInfo("Africa/Casablanca")
QUERY = """
 SELECT r.created_at AS request_at, r.scheduled_at, r.started_at, r.completed_at, q.route_duration_s, q.route_distance_m
 FROM rides r JOIN ride_quotes q ON q.id=r.quote_id
 JOIN users p ON p.id=r.passenger_id JOIN users d ON d.id=r.driver_id
 WHERE r.status='completed' AND r.driver_is_simulated IS FALSE
   AND NOT p.is_simulated AND NOT d.is_simulated
   AND q.origin_source='manual' AND q.destination_source='manual'
   AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(q.options->'stops') s WHERE s->>'source'='simulated')
   AND q.origin_latitude BETWEEN 33.88 AND 34.18 AND q.destination_latitude BETWEEN 33.88 AND 34.18
   AND q.origin_longitude BETWEEN -7.0 AND -6.65 AND q.destination_longitude BETWEEN -7.0 AND -6.65
   AND q.route_duration_s > 0 AND q.route_distance_m > 0
   AND r.started_at >= r.created_at AND r.completed_at > r.started_at AND r.completed_at <= now()
   AND p.preferences->>'study_since' IS NOT NULL AND d.preferences->>'study_since' IS NOT NULL
   AND r.created_at >= CAST(p.preferences->>'study_since' AS timestamptz)
   AND r.created_at >= CAST(d.preferences->>'study_since' AS timestamptz)
 ORDER BY r.started_at
"""


MIN_RIDES = 300
MIN_DAYS = 30


def readiness(db):
    row = db.execute(text("""
        SELECT count(*) AS rides,
               count(DISTINCT (request_at AT TIME ZONE 'Africa/Casablanca')::date) AS days
        FROM (""" + QUERY + """) eligible
    """)).one()
    return dict(rides=row.rides, days=row.days, min_rides=MIN_RIDES, min_days=MIN_DAYS)


def evaluate(rows):
    # Predictions evaluated at reservation, never using actual pickup time as input.
    rows = sorted(rows, key=lambda r: r.request_at)
    dates = sorted({r.request_at.astimezone(ZONE).date() for r in rows})
    report = dict(eligible=len(rows), days=len(dates), target="duree_reelle_minutes",
                  source="start_complete_buttons", prediction_at="reservation",
                  status="insufficient_data", deployed=False)
    if len(rows) < MIN_RIDES or len(dates) < MIN_DAYS:
        return report
    def midnight(day):
        return datetime.combine(day, datetime.min.time(), tzinfo=ZONE)

    a, b = [midnight(dates[int(len(dates)*q)]) for q in (.6, .8)]
    parts = [[r for r in rows if r.completed_at < a],
             [r for r in rows if a <= r.request_at and r.completed_at < b],
             [r for r in rows if r.request_at >= b]]
    report["split_sizes"] = list(map(len, parts))
    report["excluded_cross_boundary"] = len(rows) - sum(report["split_sizes"])
    if min(report["split_sizes"]) < 40:
        return report

    def arrays(items):
        x, y = [], []
        for r in items:
            t = (r.scheduled_at or r.request_at).astimezone(ZONE)
            x.append([float(r.route_duration_s)/60, float(r.route_distance_m)/1000, t.hour, t.weekday()])
            y.append((r.completed_at.astimezone(timezone.utc) - r.started_at.astimezone(timezone.utc)).total_seconds()/60)
        return np.array(x), np.array(y)

    (x,y),(v,w),(t,z) = map(arrays,parts)
    models = {"linear":LinearRegression(), "forest":RandomForestRegressor(n_estimators=80, random_state=42),
              "boosting":GradientBoostingRegressor(random_state=42)}
    # Reserve validation for interval calibration. Compare on the last training days.
    boundary = midnight(dates[int(len(dates)*.48)])
    fit = np.array([r.completed_at < boundary for r in parts[0]])
    hold = np.array([r.request_at >= boundary for r in parts[0]])
    if fit.sum() < 40 or hold.sum() < 10:
        return report
    scores = {"router": float(mean_absolute_error(y[hold],x[hold,0]))}
    for name, model in models.items():
        model.fit(x[fit], y[fit])
        scores[name] = float(mean_absolute_error(y[hold], np.maximum(0,model.predict(x[hold]))))
    name = min(scores, key=scores.get)
    if name == "router":
        cal, pred = v[:,0], t[:,0]
    else:
        candidate = models[name].fit(x,y)
        cal, pred = [np.maximum(0,candidate.predict(batch)) for batch in (v,t)]
    residual = np.sort(abs(cal-w))
    width = float(residual[min(len(w), math.ceil(.9*(len(w)+1)))-1])
    errors = abs(pred-z)
    router_errors = abs(t[:, 0] - z)
    def breakdown(groups):
        return {label: {"count": int(mask.sum()), "mae": float(errors[mask].mean()),
                        "router_mae": float(router_errors[mask].mean())}
                for label, mask in groups if mask.sum() >= 5}

    segments = breakdown([("under_5km", t[:, 1] < 5), ("5km_or_more", t[:, 1] >= 5)])
    by_hour = breakdown([(str(h), t[:, 2] == h) for h in range(24)])
    return dict(**{**report,"status":"offline_only"}, selection_mae=scores, winner=name,
                router_test_mae=float(router_errors.mean()), by_local_hour=by_hour,
                gain_minutes=float(router_errors.mean() - errors.mean()),
                p90_error_minutes=float(np.quantile(errors, .90)),
                test_mae=float(errors.mean()), nominal_90_half_width_minutes=width,
                observed_coverage=float(np.mean(errors<=width)), segments=segments)


if __name__ == "__main__":
    from .db import SessionLocal
    with SessionLocal() as db:
        print(json.dumps(evaluate(db.execute(text(QUERY)).all()), indent=2))
