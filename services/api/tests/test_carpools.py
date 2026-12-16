import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.main import app
from app.models import CarpoolBooking, CarpoolEvent, CarpoolTrip, User, Vehicle


def test_carpool_search_seats_retries_and_cancellation():
    client = TestClient(app)
    ids = []
    vehicle_id = None
    def account(role):
        response = client.post("/auth/register", json={"email": f"carpool-{uuid.uuid4()}@example.com",
            "password": "strong-test-password-123", "full_name": role.title(), "roles": [role]})
        assert response.status_code == 201, response.text
        result = response.json()
        ids.append(uuid.UUID(result["user"]["id"]))
        return result["user"]["id"], {"Authorization": f"Bearer {result['access_token']}"}

    try:
        driver_id, driver = account("driver")
        passenger_a_id, passenger_a = account("passenger")
        passenger_b_id, passenger_b = account("passenger")
        _, passenger_c = account("passenger")
        _, outsider = account("passenger")
        vehicle_response = client.post("/vehicles", headers=driver, json={"plate": f"CP-{uuid.uuid4().hex[:16]}",
            "make": "Test", "model": "Auto", "seats": 2})
        assert vehicle_response.status_code == 201, vehicle_response.text
        vehicle_id = uuid.UUID(vehicle_response.json()["id"])
        departure = (datetime.now(ZoneInfo("Africa/Casablanca")) + timedelta(days=2)).replace(hour=12, minute=30)
        payload = {"origin": {"label": "Rabat test", "latitude": 34.02088, "longitude": -6.84165, "source": "simulated"},
                   "destination": {"label": "Salé test", "latitude": 34.04380, "longitude": -6.79834, "source": "simulated"},
                   "departure_local": departure.strftime("%Y-%m-%dT%H:%M"), "seats": 1,
                   "vehicle_id": str(vehicle_id), "estimated_cost_mad": "60.00",
                   "contribution_mad": "30.00", "conditions": "Point de rencontre indiqué"}
        weekly = {**payload, "weeks": 3, "departure_local": (departure+timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")}
        assert client.post("/carpools", headers=driver, json={**weekly, "community_only": True}).status_code == 403
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: client.post("/carpools", headers=driver, json=weekly), range(2)))
        assert sorted(r.status_code for r in responses) == [200,201]
        assert len({r.json()["series"] for r in responses}) == 1
        days = responses[0].json()["departures"]
        assert len(days) == 3
        assert all(datetime.fromisoformat(t).astimezone(ZoneInfo("Africa/Casablanca")).hour == 12 for t in days)
        assert client.post("/carpools", headers=driver, json={**payload, "weeks": 2}).status_code == 409
        assert len(client.get("/carpools/mine", headers=driver).json()) == 3
        series_path = "/carpools/"+responses[0].json()["id"]+"/series"
        choices = client.get(series_path,headers=passenger_a).json()
        assert len(choices)==3
        series_request = {"quantity":1,"trips":[t["id"] for t in choices]}
        assert client.post(series_path,headers=passenger_b,json={**series_request,"quantity":2}).status_code==409
        assert not client.get("/carpools/bookings/mine",headers=passenger_b).json()
        with ThreadPoolExecutor(max_workers=2) as pool:
            sent = list(pool.map(lambda _:client.post(series_path,headers=passenger_a,json=series_request),range(2)))
        assert sorted(r.status_code for r in sent)==[200,201]
        assert len(client.get("/carpools/bookings/mine",headers=passenger_a).json())==3
        too_high = {**payload, "contribution_mad": "30.01"}
        assert client.post("/carpools", headers=driver, json=too_high).status_code == 422
        assert client.post("/carpools", headers=passenger_a, json=payload).status_code == 403
        with ThreadPoolExecutor(max_workers=2) as pool:
            publications = list(pool.map(lambda _: client.post("/carpools", headers=driver, json=payload), range(2)))
        assert sorted(item.status_code for item in publications) == [200, 201], [item.text for item in publications]
        assert publications[0].json()["id"] == publications[1].json()["id"]
        trip = publications[0].json()
        trip_id = trip["id"]
        retry = client.post("/carpools", headers=driver, json=payload)
        assert retry.status_code == 200 and retry.json()["id"] == trip_id
        assert client.post("/carpools", headers=driver, json={**payload, "conditions": "Autres conditions"}).status_code == 409
        assert trip["cost_share"]["kind"] == "cost_share_not_fare"
        assert trip["cost_share"]["cost_source"] == "driver_declared"
        assert trip["cost_share"]["maximum_contribution_mad"] == 30.0
        assert trip["origin"]["source"] == "simulated"
        search = {"origin_latitude": 34.02088, "origin_longitude": -6.84165,
                  "destination_latitude": 34.04380, "destination_longitude": -6.79834,
                  "radius_m": 500, "departure_day": departure.date().isoformat()}
        assert any(item["id"] == trip_id for item in client.get("/carpools/search", headers=passenger_a, params=search).json())
        before = {**search, "departure_after_local": f"{departure.date().isoformat()}T12:00"}
        after = {**search, "departure_after_local": f"{departure.date().isoformat()}T13:00"}
        assert any(item["id"] == trip_id for item in client.get("/carpools/search", headers=passenger_a, params=before).json())
        assert all(item["id"] != trip_id for item in client.get("/carpools/search", headers=passenger_a, params=after).json())
        far = {**search, "origin_latitude": 33.5}
        assert all(item["id"] != trip_id for item in client.get("/carpools/search", headers=passenger_a, params=far).json())

        with ThreadPoolExecutor(max_workers=2) as pool:
            retries = list(pool.map(lambda _: client.post(f"/carpools/{trip_id}/bookings", headers=passenger_a), range(2)))
        assert sorted(result.status_code for result in retries) == [200, 201]
        assert retries[0].json()["id"] == retries[1].json()["id"]
        first_id = retries[0].json()["id"]
        second = client.post(f"/carpools/{trip_id}/bookings", headers=passenger_b)
        assert second.status_code == 201
        second_id = second.json()["id"]
        third = client.post(f"/carpools/{trip_id}/bookings", headers=passenger_c)
        assert third.status_code == 201
        third_id = third.json()["id"]
        assert client.post(f"/carpool-bookings/{third_id}/refuse", headers=passenger_c).status_code == 403
        assert client.post(f"/carpool-bookings/{third_id}/refuse", headers=driver).json()["status"] == "refused"
        assert client.post(f"/carpool-bookings/{third_id}/refuse", headers=driver).json()["status"] == "refused"
        assert client.post(f"/carpools/{trip_id}/bookings", headers=driver).status_code == 403
        assert client.post(f"/carpool-bookings/{first_id}/accept", headers=passenger_a).status_code == 403
        with ThreadPoolExecutor(max_workers=2) as pool:
            decisions = list(pool.map(lambda booking_id: client.post(f"/carpool-bookings/{booking_id}/accept", headers=driver), (first_id, second_id)))
        assert sorted(result.status_code for result in decisions) == [200, 409]
        accepted_id = first_id if decisions[0].status_code == 200 else second_id
        waiting_id = second_id if accepted_id == first_id else first_id
        accepted_passenger = passenger_a if accepted_id == first_id else passenger_b
        assert client.post(f"/carpool-bookings/{accepted_id}/accept", headers=driver).status_code == 200
        assert client.get(f"/carpools/{trip_id}", headers=driver).json()["seats_remaining"] == 0
        assert all(item["id"] != trip_id for item in client.get("/carpools/search", headers=passenger_a, params=search).json())
        assert client.post(f"/carpool-bookings/{accepted_id}/cancel", headers=outsider, json={"reason": "Non autorisé"}).status_code == 403
        cancelled = client.post(f"/carpool-bookings/{accepted_id}/cancel", headers=accepted_passenger, json={"reason": "Changement de plan"})
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"
        assert client.post(f"/carpool-bookings/{accepted_id}/cancel", headers=accepted_passenger, json={"reason": "Nouvel essai"}).status_code == 200
        assert client.get(f"/carpools/{trip_id}", headers=driver).json()["seats_remaining"] == 1
        assert client.post(f"/carpool-bookings/{waiting_id}/accept", headers=driver).status_code == 200
        assert client.post(f"/carpool-bookings/{accepted_id}/accept", headers=driver).status_code == 409
        assert client.post(f"/carpools/{trip_id}/bookings", headers=accepted_passenger).json()["status"] == "cancelled"
        assert client.get("/carpools/bookings/mine", headers=passenger_a).status_code == 200
        assert client.get("/carpools/mine", headers=driver).status_code == 200
        cancelled_trip = client.post(f"/carpools/{trip_id}/cancel", headers=driver, json={"reason": "Trajet annulé"})
        assert cancelled_trip.status_code == 200
        assert cancelled_trip.json()["status"] == "cancelled"
        assert cancelled_trip.json()["seats_remaining"] == 1
        assert all(item["status"] == "cancelled" for item in cancelled_trip.json()["bookings"] if item["id"] == waiting_id)
        assert client.post(f"/carpools/{trip_id}/cancel", headers=driver, json={"reason": "Répétition"}).status_code == 200
        assert client.post(f"/carpool-bookings/{waiting_id}/accept", headers=driver).status_code == 409
        assert all(item["id"] != trip_id for item in client.get("/carpools/search", headers=passenger_b, params=search).json())
    finally:
        with SessionLocal() as db:
            trip_ids = db.scalars(select(CarpoolTrip.id).where(CarpoolTrip.driver_id.in_(ids))).all()
            if trip_ids:
                db.execute(delete(CarpoolEvent).where(CarpoolEvent.trip_id.in_(trip_ids)))
                db.execute(delete(CarpoolBooking).where(CarpoolBooking.trip_id.in_(trip_ids)))
                db.execute(delete(CarpoolTrip).where(CarpoolTrip.id.in_(trip_ids)))
            if vehicle_id:
                db.execute(delete(Vehicle).where(Vehicle.id == vehicle_id))
            if ids:
                db.execute(delete(User).where(User.id.in_(ids)))
            db.commit()
