from typing import Any

import httpx
from fastapi import HTTPException

from .config import settings


def calculate_route(origin_lat: float, origin_lon: float, destination_lat: float, destination_lon: float) -> dict[str, Any]:
    endpoint = settings().osrm_base_url.rstrip("/")
    url = f"{endpoint}/route/v1/driving/{origin_lon},{origin_lat};{destination_lon},{destination_lat}"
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
