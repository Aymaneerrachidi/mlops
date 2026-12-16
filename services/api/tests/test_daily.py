import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.everyday import dispatch
from app.main import app
from app.models import (CarpoolTrip, CarpoolEvent, Notification, Role, User, UserRole, Vehicle)


def test_daily_permissions_and_privacy(monkeypatch):
    client = TestClient(app)
    ids = []
    password = uuid.uuid4().hex

    def new(role):
        response = client.post("/auth/register", json={"full_name": "Test", "email": f"{uuid.uuid4()}@example.com",
            "roles": [role], "password": password})
        assert response.is_success
        ids.append(uuid.UUID(response.json()["user"]["id"]))
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    try:
        driver, student, other, admin = (new("driver"), new("passenger"), new("passenger"), new("passenger"))
        with SessionLocal() as db:
            db.add(UserRole(user_id=ids[-1], role=Role.admin))
            db.commit()
        car = client.post("/vehicles", headers=driver, json={"make":"Test","model":"Auto",
            "plate":uuid.uuid4().hex[:14],"seats":3}).json()["id"]
        assert client.get("/daily/reviews", headers=driver).status_code == 403
        assert client.get("/daily/demand", headers=driver).is_success
        assert client.get("/daily/forecast", headers=driver).is_success
        assert client.get("/daily/quality", headers=admin).is_success
        assert client.get("/daily/quality", headers=other).status_code == 403
        assert client.post("/daily/study",headers=driver,json={"enabled":True}).is_success
        assert client.get("/daily",headers=driver).json()["study_since"]
        invalid = client.post("/daily/push",headers=other,json={"token":password})
        assert invalid.status_code == 422 and password not in invalid.text
        assert client.get("/daily/demand", headers=student).status_code == 403
        assert client.get("/daily/earnings", headers=driver).json()["day"]["count"] == 0
        monkeypatch.setenv("REQUIRE_VERIFIED_DRIVERS","true")
        points = [dict(label="Test A",latitude=34.02,longitude=-6.84,source="simulated"),
                  dict(label="Test B",latitude=34.04,longitude=-6.81,source="simulated")]
        route = dict(origin=points[0],destination=points[1])
        payload = dict(**route,vehicle_id=car,seats=1,estimated_cost_mad=60,contribution_mad=20,
            departure_local=(datetime.now(ZoneInfo("Africa/Casablanca"))+timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"))
        assert client.post("/carpools",headers=driver,json=payload).status_code == 403
        for i,person in enumerate([driver, student]):
            assert client.post("/daily/review",headers=person,json={"community":"Campus Test","vehicle":car if not i else None}).is_success
            req = client.get("/daily",headers=person).json()["review"]
            decision = {"user":str(ids[i]),"request":req["id"],"approve":True}
            assert client.post("/daily/decision",headers=person,json=decision).status_code == 403
            assert client.post("/daily/decision",headers=admin,json=decision).is_success
            assert client.post("/daily/decision",headers=admin,json=decision).status_code == 409
        trip = client.post("/carpools",headers=driver,json={**payload,"community_only":True})
        assert trip.status_code == 201, trip.text
        path = "/carpools/"+trip.json()["id"]
        assert client.get(path,headers=student).is_success
        assert client.get(path,headers=other).status_code == 403
        assert client.post(path+"/bookings",headers=other).status_code == 403
        # A simulated photo exercises the private review flow without personal data.
        import base64
        import io
        from PIL import Image
        image = io.BytesIO()
        Image.new("RGB", (64,64), "green").save(image, "JPEG")
        proof = base64.b64encode(image.getvalue()).decode()
        apply = lambda photo: client.post("/daily/student", headers=student, json={"campus":points[1],"proof":photo})
        assert apply("not-a-valid-photo").status_code == 422
        dossier = apply(proof).json()
        assert dossier["status"] == "pending" and "proof" not in dossier
        review_path = "/daily/students/" + str(ids[1])
        assert client.get(review_path+"/proof", headers=driver).status_code == 403
        assert client.get(review_path+"/proof", headers=admin).json()["proof"]
        assert any(r["id"]==dossier["id"] for r in client.get("/daily/students",headers=admin).json())
        def offer(days, price=0, destination=points[1]):
            return client.post("/carpools",headers=driver,json={**payload,"student_only":True,
                "destination":destination,"contribution_mad":price,
                "departure_local":(datetime.now(ZoneInfo("Africa/Casablanca"))+timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")})
        assert offer(3,1).status_code == 422
        free = offer(3).json()
        assert free["student_only"] and free["cost_share"]["contribution_mad"] == 0
        request = "/carpools/"+free["id"]+"/bookings"
        assert client.post(request,headers=student).status_code == 403
        decision = {"request":dossier["id"],"approve":True}
        assert client.post(review_path,headers=student,json=decision).status_code == 403
        assert client.post(review_path,headers=admin,json=decision).is_success
        assert client.get(review_path+"/proof",headers=admin).status_code == 404
        assert client.post(review_path,headers=admin,json=decision).status_code == 409
        assert client.post(request,headers=other).status_code == 403
        assert client.post(request+"?quantity=2",headers=student).status_code == 422
        far = offer(4,0,{**points[1],"latitude":34.09}).json()
        assert client.post("/carpools/"+far["id"]+"/bookings",headers=student).status_code == 403
        assert free["id"] in [t["id"] for t in client.get("/carpools/campus",headers=student).json()]
        b = client.post(request,headers=student).json()
        assert client.post(request,headers=student).json()["id"] == b["id"]
        booking = "/carpool-bookings/"+b["id"]
        assert client.post(booking+"/accept",headers=driver).is_success
        assert client.post(booking+"/cancel",headers=student,json={"reason":"Test"}).is_success
        assert client.get("/daily",headers=driver).json()["solidarity"]["journeys"] == 0
        finished = offer(6).json()
        finish_path = "/carpools/"+finished["id"]
        booked = client.post(finish_path+"/bookings",headers=student).json()
        assert client.post("/carpool-bookings/"+booked["id"]+"/accept",headers=driver).is_success
        with SessionLocal() as db:
            db.get(CarpoolTrip,uuid.UUID(finished["id"])).departure_at=datetime.now(ZoneInfo("UTC"))-timedelta(hours=1)
            db.commit()
        assert client.post(finish_path+"/complete",headers=driver).is_success
        assert client.post("/cash/carpool/"+booked["id"],headers=driver).status_code == 409
        assert client.get("/daily",headers=driver).json()["solidarity"]["journeys"] == 0
        with SessionLocal() as db:
            for person in ids[:2]:
                db.get(User,person).is_simulated=True
            db.commit()
        assert client.get("/daily",headers=driver).json()["solidarity"]["badge"] == "Premier geste"
        assert client.get("/daily",headers=student).json()["solidarity"]["received"] == 1
        def routing(*args):
            return {"duration_s":600+60*len(args[-1]),"distance_m":5000+300*len(args[-1]),"geometry":{}}
        monkeypatch.setattr("app.carpools.calculate_route",routing)
        assert client.post(path+"/detour",headers=student,json=route).json()["minutes"] == 2
        assert client.post("/daily/block",headers=driver,json={"target":str(ids[1]),"enabled":True}).is_success
        assert client.post(path+"/bookings",headers=student).status_code == 403
        assert client.post("/daily/journey",headers=student,json={"name":"Cours","points":points}).is_success
        assert "journeys" not in client.get("/daily",headers=other).json()
        assert client.post("/daily/contacts",headers=student,json={"trusted":str(ids[2])}).is_success
        monkeypatch.setenv("EXPO_PUSH_ENABLED","true")
        token = "ExpoPushToken["+uuid.uuid4().hex+"]"
        assert client.post("/daily/push",headers=student,json={"token":token}).is_success
        assert token not in client.get("/daily",headers=student).text
        with SessionLocal() as db:
            item = Notification(user_id=ids[1], title="Test confidentiel", kind="test")
            db.add(item)
            db.commit()
            from types import SimpleNamespace
            import app.everyday as daily
            def send(url, **kwargs):
                assert "confidentiel" not in str(kwargs["json"])
                return SimpleNamespace(raise_for_status=lambda:SimpleNamespace(json=lambda:{"data":[{"status":"ok"}]}))
            monkeypatch.setattr(daily,"httpx",SimpleNamespace(post=send,HTTPError=Exception))
            dispatch(db)
            assert db.get(Notification,item.id).push_state == "submitted"
        assert client.post("/daily/close",headers=student,json={"password":"wrong","confirm":"SUPPRIMER"}).status_code == 403
        assert client.post("/daily/close",headers=student,json={"password":password,"confirm":"SUPPRIMER"}).is_success
        assert client.get("/me",headers=student).status_code == 401
    finally:
        with SessionLocal() as db:
            trips = select(CarpoolTrip.id).where(CarpoolTrip.driver_id.in_(ids))
            db.execute(delete(CarpoolEvent).where(CarpoolEvent.trip_id.in_(trips)))
            db.execute(delete(CarpoolTrip).where(CarpoolTrip.driver_id.in_(ids)))
            db.execute(delete(Vehicle).where(Vehicle.driver_id.in_(ids)))
            db.execute(delete(User).where(User.id.in_(ids)))
            db.commit()


def test_offline_evaluation_synthetic_only():
    """In-memory plumbing test. These observations never enter the study."""
    from types import SimpleNamespace
    from app.local_evaluation import evaluate

    start = datetime(2025, 1, 1, 8, tzinfo=ZoneInfo("Africa/Casablanca"))
    rows = []
    for day in range(40):
        for hour in range(10):
            t = start + timedelta(days=day, hours=hour)
            rows.append(SimpleNamespace(request_at=t, scheduled_at=None, started_at=t, completed_at=t + timedelta(minutes=10+hour),
                                        route_duration_s=600, route_distance_m=1000+hour*1000))
    assert evaluate(rows[:290])["status"] == "insufficient_data"
    report = evaluate(rows)
    assert report["status"] == "offline_only" and not report["deployed"]
    assert report["split_sizes"] == [240, 80, 80]
    assert set(report["selection_mae"]) == {"router", "linear", "forest", "boosting"}
    assert 0 <= report["observed_coverage"] <= 1
    assert sum(s["count"] for s in report["segments"].values()) == 80

    assert report["gain_minutes"] == report["router_test_mae"] - report["test_mae"]
    assert sum(s["count"] for s in report["by_local_hour"].values()) == 80
    rows[239].completed_at = rows[240].request_at
    rows[399].scheduled_at = rows[399].request_at + timedelta(hours=1)
    moved = evaluate(list(reversed(rows)))
    assert moved["excluded_cross_boundary"] == 1
    assert moved["split_sizes"] == [239, 80, 80]
    assert moved["by_local_hour"]["17"]["count"] == 7
    assert "18" not in moved["by_local_hour"]
