"""Accelerated playback for passenger-selected demo rides only."""
from bisect import bisect_left
from datetime import datetime, timezone, timedelta
import math

from fastapi import HTTPException
from .routing import calculate_route

PICKUP_SECONDS = 24
TRIP_SECONDS = 48


def leg(points, seconds, normal_seconds, fallback=False):
    # Distances along the polyline, not a fixed delay per vertex.
    distances = [0.]
    for (x, y), (xx, yy) in zip(points, points[1:]):
        metres = 111195 * math.hypot((xx-x)*math.cos(math.radians(y)), yy-y)
        distances.append(distances[-1]+metres)
    return dict(path=points, metres=distances, seconds=seconds,
                estimate=round(float(normal_seconds)), fallback=fallback)


def pickup(quote, candidate):
    p = candidate["position"]
    x, y = float(quote.origin_longitude), float(quote.origin_latitude)
    try:
        route = calculate_route(p["latitude"], p["longitude"], y, x)
        points = route["geometry"]["coordinates"]
        if len(points) >= 2:
            return leg(points, PICKUP_SECONDS, candidate["minutes"]*60)
    except HTTPException:
        pass
    return leg([[p["longitude"], p["latitude"]], [x, y]], PICKUP_SECONDS,
               candidate["minutes"]*60, fallback=True)


def trip(quote):
    return leg(quote.route_geometry["coordinates"], TRIP_SECONDS, quote.route_duration_s)


def state(ride, now=None):
    if (ride.demo_mode != "offers" or not ride.tracking or "path" not in ride.tracking
            or ride.status not in ("accepted", "driver_arrived", "in_progress")):
        return None
    plan = ride.tracking
    start = ride.started_at if ride.status == "in_progress" else ride.accepted_at
    now = now or datetime.now(timezone.utc)
    duration = plan["seconds"]
    elapsed = min(duration, max(0., (now-start).total_seconds()))
    if ride.status == "driver_arrived":
        elapsed = duration
    distances = plan["metres"]
    offset = distances[-1]*elapsed/duration
    i = max(1, min(len(distances)-1, bisect_left(distances, offset)))
    f = (offset-distances[i-1])/max(1e-8, distances[i]-distances[i-1])
    a, b = plan["path"][i-1:i+1]
    pos = dict(longitude=a[0]+f*(b[0]-a[0]), latitude=a[1]+f*(b[1]-a[1]),
               label="Véhicule simulé", source="simulated", at=now.isoformat())
    return dict(position=pos, remaining=duration-elapsed, seconds=duration,
                remaining_m=round(distances[-1]-offset), distance_m=round(distances[-1]),
                eta=(start+timedelta(seconds=plan["estimate"])).isoformat(),
                fallback=plan["fallback"],
                approach=plan["path"] if ride.status != "in_progress" else None)
