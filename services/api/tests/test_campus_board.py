import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from types import SimpleNamespace
from app.carpools import campus_matches
from app.models import Notification, User
from test_demo_cards import demo


def test_campus_board(demo):
    client, db, passenger, student, driver, other = demo
    base = "/carpools/campus-request"
    board = "/carpools/campus-board"
    now = datetime.now(timezone.utc)
    local = (now + timedelta(days=1)).astimezone(ZoneInfo("Africa/Casablanca")).replace(hour=8, minute=30)
    stop = dict(label="Gare test", latitude=34.02, longitude=-6.83, source="simulated")
    campus = dict(label="Campus test", latitude=33.985, longitude=-6.86, source="simulated")
    data = dict(origin=stop, departure_local=local.strftime("%Y-%m-%dT%H:%M"))
    def post(headers=passenger, **extra):
        return client.post(base, headers=headers, json={**data, **extra})
    assert post().status_code == post(driver).status_code == 403
    assert client.get(board, headers=other).status_code == 403
    student.student_pass = dict(status="approved", id=str(uuid.uuid4()), campus=campus,
                                until=(now + timedelta(days=10)).isoformat())
    db.commit()
    assert post(destination=campus).status_code == 422
    assert post(departure_local="2020-01-01T08:30").status_code == 422
    assert post(departure_local=(local + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M")).status_code == 403
    first = post().json()
    check = SimpleNamespace(student_only=True, origin_latitude=stop["latitude"],
                            origin_longitude=stop["longitude"],
                            departure_at=datetime.fromisoformat(first["at"])+timedelta(minutes=15))
    assert campus_matches(student, check)
    check.departure_at += timedelta(seconds=1)
    assert not campus_matches(student, check)
    check.departure_at -= timedelta(minutes=15)
    check.origin_latitude += .01
    assert not campus_matches(student, check)
    assert post().json() == first
    other_user = db.get(User, uuid.UUID(client.get("/me", headers=other).json()["id"]))
    other_user.student_pass = {**student.student_pass,"id":str(uuid.uuid4())}
    db.commit()
    second = post(other).json()
    assert client.get(board, headers=driver).json()[0]["count"] == 2
    client.post(base + "/" + second["id"] + "/withdraw", headers=other)
    assert post(origin=campus).status_code == 422
    assert post(origin={**stop,"latitude":34.04}).status_code == 409
    withdraw = base + "/" + first["id"] + "/withdraw"
    client.post(withdraw, headers=other)
    assert client.get(base, headers=passenger).json() == first
    client.post(withdraw, headers=passenger)
    assert client.get(board, headers=driver).json() == []
    assert post().json()["id"] != first["id"]
    client.post(withdraw, headers=passenger)
    row, = client.get(board, headers=driver).json()
    assert set(row) == {"origin","destination","at","local","count","simulated"}
    assert row["count"] == 1 and row["local"] == data["departure_local"]
    vehicle = client.post("/vehicles", headers=driver, json=dict(plate="CP-"+uuid.uuid4().hex[:10],
        make="Test", model="Auto", seats=2)).json()
    trip = dict(**data, destination=campus, student_only=True, estimated_cost_mad=30,
                contribution_mad=0, vehicle_id=vehicle["id"], seats=1)
    assert client.post("/carpools", headers=driver, json={**trip,"contribution_mad":5}).status_code == 422
    result = client.post("/carpools", headers=driver, json=trip)
    assert result.status_code == 201, result.text
    assert client.post("/carpools", headers=driver, json=trip).status_code == 200
    alert, = db.scalars(select(Notification).where(Notification.user_id == student.id, Notification.kind == "campus_match"))
    assert "08:30" in alert.title
    found, = client.get("/carpools/campus", headers=passenger).json()
    assert found["campus_match"] and not found["bookings"]
    booking = client.post("/carpools/"+found["id"]+"/bookings", headers=passenger, json={}).json()
    assert client.post("/carpool-bookings/"+booking["id"]+"/accept", headers=driver).is_success
    assert client.get(board, headers=driver).json() == []
