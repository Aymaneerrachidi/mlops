import base64
import io
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.db import engine, get_db
from app.demo_drivers import dispatch_one
from app.main import app
from app.models import User


@pytest.fixture()
def demo(monkeypatch):
    monkeypatch.setattr("app.rides.calculate_route", lambda *args: {
        "provider":"test", "geometry":{"type":"LineString","coordinates":[[-6.84,34.02],[-6.8,34.04]]},
        "steps":[], "distance_m":6000, "duration_s":600})
    monkeypatch.setattr("app.demo_motion.calculate_route", lambda lat, lon, y, x: {
        "geometry": {"coordinates": [[lon,lat],[lon,y],[x,y]]}})
    with engine.connect() as conn:
        tx = conn.begin()
        db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
        app.dependency_overrides[get_db] = lambda: db
        client = TestClient(app)
        def account(role):
            result = client.post("/auth/register", json={"full_name":"Compte test","roles":[role],
                "email":f"{uuid.uuid4()}@example.com", "password":uuid.uuid4().hex}).json()
            return {"Authorization":"Bearer "+result["access_token"]}, db.get(User, uuid.UUID(result["user"]["id"]))
        try:
            passenger, person = account("passenger")
            driver, _ = account("driver")
            other, _ = account("passenger")
            yield client, db, passenger, person, driver, other
        finally:
            app.dependency_overrides.pop(get_db)
            db.close()
            tx.rollback()


def test_photo_and_scanned_cards(demo):
    client, db, passenger, person, driver, other = demo
    stream = io.BytesIO()
    Image.new("RGB",(510,510),"blue").save(stream,"PNG")
    assert client.post("/cards/photo", headers=passenger, json={"photo":"xyz"}).status_code == 422
    assert client.post("/cards/photo", headers=passenger, json={
        "photo":base64.b64encode(stream.getvalue()).decode()}).json()["avatar"]
    def issue(purpose):
        return client.post("/cards/issue", headers=passenger, json={"purpose":purpose})
    assert issue("student").status_code == 403
    first = issue("profile").json()
    next_code = issue("profile").json()
    assert client.post("/cards/verify", headers=driver, json={"code":first["code"]}).status_code == 410
    result = client.post("/cards/verify", headers=driver, json={"photo":next_code["image"]}).json()
    assert result["avatar"] and "email" not in result and "phone" not in result
    assert client.post("/cards/verify", headers=driver, json={"code":next_code["code"]}).status_code == 410
    person.student_pass = {"status":"approved","id":str(uuid.uuid4()),"campus":{"label":"Agdal"},
        "until":(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}
    db.commit()
    code = {"code":issue("student").json()["code"]}
    assert client.post("/cards/verify", headers=other, json=code).status_code == 403
    assert client.post("/cards/verify", headers=driver, json=code).json()["campus"] == "Agdal"
    assert client.post("/cards/photo", headers=passenger, json={"photo":None}).json()["avatar"] is None


def request(client, passenger, mode=None):
    payload = {"origin":{"latitude":34.02,"longitude":-6.84,"label":"Rabat","source":"simulated"},
               "destination":{"latitude":34.04,"longitude":-6.8,"label":"Salé","source":"simulated"}}
    q = client.post("/quotes",headers=passenger,json=payload).json()
    return client.post("/rides",headers=passenger,json={"quote_id":q["id"], "demo_mode":mode})


@pytest.mark.parametrize("mode", ["accept","decline","retry"])
def test_demo_isolated(demo, mode):
    client, db, passenger, person, driver, other = demo
    assert request(client, other, mode).status_code == 403
    person.is_simulated = True
    db.commit()
    created = request(client, passenger, mode).json()
    key = created["id"]
    preview = "/quotes/" + created["quote"]["id"] + "/demo-drivers"
    assert client.get(preview, headers=other).status_code == 403
    candidates = client.get(preview, headers=passenger).json()
    assert [d["name"] for d in candidates] == ["Nabil", "Salma"]
    assert 450 < candidates[0]["distance_m"] < 550 < candidates[1]["distance_m"]
    for d in candidates:
        assert d["position"]["source"] == "simulated"
        Image.open(io.BytesIO(base64.b64decode(d["avatar"]))).verify()
    url = "/rides/"+key
    assert client.post(url+"/accept",headers=driver).status_code == 403
    now = datetime.now(timezone.utc)+timedelta(seconds=10)
    dispatch_one(db,now)
    if mode != "accept":
        first = client.get(url,headers=passenger).json()
        assert first["demo_declined"] and first["status"]=="requested"
        if mode=="decline":
            assert client.post(url+"/demo/retry",headers=passenger).is_success
        dispatch_one(db,now)
    result = client.get(url,headers=passenger).json()
    assert result["driver_name"] == "Salma"
    assert client.get("/cards/ride/"+key, headers=passenger).json()["avatar"] == candidates[1]["avatar"]
    assert result["status"]=="accepted" and result["driver_is_simulated"]
    assert client.post(url+"/demo/start",headers=passenger).status_code == 409
    assert client.post(url+"/demo/arrive",headers=other).status_code == 403
    for action in ("arrive","start","complete"):
        assert client.post(url+"/demo/"+action,headers=passenger).is_success


def test_qr_starts_only_assigned_ride(demo):
    client, db, passenger, person, driver, other = demo
    key = request(client, passenger).json()["id"]
    url = "/rides/"+key
    car = client.post("/vehicles", headers=driver, json={"make":"Test","model":"Auto",
        "plate":uuid.uuid4().hex[:14],"seats":3}).json()["id"]
    client.put("/driver/availability",headers=driver,json={"is_available":True,"vehicle_id":car,
        "latitude":34.02,"longitude":-6.84,"position_source":"manual"})
    assert client.post(url+"/accept",headers=driver).is_success
    card = "/cards/ride/" + key
    assert client.get(card, headers=other).status_code == 404
    assert set(client.get(card, headers=driver).json()) == {"avatar", "name", "simulated"}
    body = {"purpose":"pickup","ride":key}
    assert client.post("/cards/issue",headers=passenger,json=body).status_code == 403
    assert client.post(url+"/arrive",headers=driver).is_success
    scan = {"ride":key,"photo":client.post("/cards/issue",headers=passenger,json=body).json()["image"]}
    assert client.post("/cards/verify",headers=other,json=scan).status_code == 403
    assert client.post("/cards/verify",headers=driver,json=scan).is_success
    assert client.get(url,headers=passenger).json()["status"]=="in_progress"
    assert client.post("/cards/verify",headers=driver,json=scan).status_code==410
    assert client.post(url+"/complete",headers=driver).is_success
    assert client.get(card, headers=passenger).status_code == 404


@pytest.mark.parametrize("name", ["Nabil", "Salma"])
def test_passenger_chooses_offer(demo, name):
    from app.models import Ride
    client, db, passenger, person, driver, other = demo
    assert request(client, other, "offers").status_code == 403
    person.is_simulated = True
    db.commit()
    created = request(client, passenger, "offers").json()
    url = "/rides/" + created["id"]
    pick = url + "/offers/" + name
    assert created["demo_offers"] == []
    assert client.post(pick, headers=other).status_code == 403
    assert client.post(pick, headers=passenger).status_code == 409
    ride = db.get(Ride, uuid.UUID(created["id"]))
    # Worker queries must never advance a different session's demonstration
    # when the test moves its clock forward.
    from sqlalchemy import event
    from sqlalchemy.orm import with_loader_criteria
    test_ride_id = ride.id

    @event.listens_for(db, "do_orm_execute")
    def isolate_worker(statement):
        if statement.is_select:
            statement.statement = statement.statement.options(
                with_loader_criteria(Ride, Ride.id == test_ride_id)
            )

    ride.created_at -= timedelta(seconds=8)
    db.commit()
    dispatch_one(db, datetime.now(timezone.utc))
    waiting = client.get(url, headers=passenger).json()
    assert waiting["demo_offers"] == ["Nabil", "Salma"] and waiting["driver_id"] is None
    assert client.post(url+"/offers/unknown", headers=passenger).status_code == 409
    chosen = client.post(pick, headers=passenger).json()
    assert chosen["driver_name"] == name and chosen["status"] == "accepted"
    assert chosen["quote"]["pricing"] == created["quote"]["pricing"]
    assert client.post(pick, headers=passenger).json()["driver_id"] == chosen["driver_id"]
    rival = "Nabil" if name == "Salma" else "Salma"
    assert client.post(url+"/offers/"+rival, headers=passenger).status_code == 409

    from app.demo_drivers import progress_one
    from app.demo_motion import state
    assert chosen["demo_motion"]["remaining"] > 0
    halfway = state(ride, ride.accepted_at+timedelta(seconds=12))
    assert 0 < halfway["remaining_m"] < halfway["distance_m"]
    assert client.post(url+"/demo/start", headers=passenger).status_code == 409
    assert client.post(url+"/demo/arrive", headers=passenger).status_code == 409
    progress_one(db, ride.accepted_at+timedelta(seconds=25))
    assert ride.status == "driver_arrived"
    assert client.post(url+"/demo/start", headers=other).status_code == 403
    assert client.post(url+"/demo/start", headers=passenger).is_success
    assert ride.status == "in_progress"
    assert state(ride,ride.started_at+timedelta(seconds=24))["position"]["latitude"] == pytest.approx(34.03)
    progress_one(db, ride.started_at+timedelta(seconds=50))
    assert ride.status == "completed" and state(ride) is None


def test_approach_fallback_and_distance_interpolation(monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app import demo_motion

    def unavailable(*args):
        raise HTTPException(503, "Route indisponible")

    monkeypatch.setattr(demo_motion, "calculate_route", unavailable)
    q = SimpleNamespace(origin_latitude=34.02, origin_longitude=-6.84)
    plan = demo_motion.pickup(q, {"minutes":3, "position":{"latitude":34.03,"longitude":-6.84}})
    assert plan["fallback"] and plan["path"][-1] == [-6.84, 34.02]
    now = datetime.now(timezone.utc)
    ride = SimpleNamespace(demo_mode="offers", status="accepted", accepted_at=now,
        tracking=demo_motion.leg([[0,0],[0,.001],[0,.01]], 24, 180))
    snapshot = demo_motion.state(ride, now+timedelta(seconds=12))
    assert snapshot["position"]["latitude"] == pytest.approx(.005)
    ride.status = "cancelled"
    assert demo_motion.state(ride) is None
