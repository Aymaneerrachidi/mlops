from typing import Any
from threading import Lock
from time import monotonic, sleep

_gate = Lock()
_next_request = 0.0


def pace_demo_server(endpoint: str):
    global _next_request
    if endpoint != "https://router.project-osrm.org":
        return
    with _gate:
        delay = _next_request - monotonic()
        if delay > 3:
            raise HTTPException(503, "Routeur occupé, réessayez dans quelques secondes")
        _next_request = max(monotonic(), _next_request) + 1.05
    if delay > 0:
        sleep(delay)


import httpx
from fastapi import HTTPException

from .config import settings


def calculate_route(origin_lat: float, origin_lon: float, destination_lat: float, destination_lon: float, stops=()) -> dict[str, Any]:
    endpoint = settings().osrm_base_url.rstrip("/")
    pace_demo_server(endpoint)
    points = [f"{origin_lon},{origin_lat}", *(f"{s.longitude},{s.latitude}" for s in stops),
              f"{destination_lon},{destination_lat}"]
    url = endpoint + "/route/v1/driving/" + ";".join(points)
    try:
        response = httpx.get(url, params={"overview": "full", "geometries": "geojson", "steps": "true"},
                             headers={"User-Agent": "DiniMeak-UniversityPilot/0.1"}, timeout=12)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=503, detail="Service d'itinéraire indisponible") from None
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise HTTPException(status_code=422, detail="Aucun itinéraire routier trouvé")
    route = payload["routes"][0]
    if route.get("distance", 0) <= 0 or route.get("duration", 0) <= 0:
        raise HTTPException(status_code=422, detail="Itinéraire invalide")
    steps = [{"road": step.get("name") or "Voie sans nom", "distance_m": round(step.get("distance", 0), 1)}
             for leg in route.get("legs", []) for step in leg.get("steps", []) if step.get("distance", 0) > 0]
    return {"provider": endpoint, "distance_m": route["distance"], "duration_s": route["duration"],
            "geometry": route["geometry"], "steps": steps}
