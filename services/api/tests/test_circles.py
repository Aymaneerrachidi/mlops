from datetime import datetime, timedelta, timezone
import uuid
from sqlalchemy import select
from app.carpools import CASABLANCA
from app.models import User, Notification
from test_demo_cards import demo


def test_circles(demo):
    c, db, passenger, student, driver, other = demo
    now = datetime.now(timezone.utc)
    start = (now + timedelta(days=3)).astimezone(CASABLANCA).replace(hour=8,minute=15)
    req = dict(origin=dict(label="Gare test", source="simulated", latitude=34.02, longitude=-6.84),
               departure_local=start.strftime("%Y-%m-%dT%H:%M"))
    campus = dict(label="Campus test", source="simulated", latitude=33.985, longitude=-6.86)
    def create():
        return c.post("/circles?weeks=16", headers=passenger, json=req)
    assert create().status_code == 403
    student.student_pass = dict(status="approved", id=str(uuid.uuid4()), campus=campus,
                                until=(now+timedelta(days=150)).isoformat())
    db.commit()
    key = create().json()["id"]
    assert create().json()["id"] == key
    path = "/circles/" + key
    assert c.get("/circles", headers=other).json() == []
    assert c.post(path+"/join",headers=other).status_code == 404
    assert c.post(path+"/join?volunteer=true",headers=passenger).status_code == 403
    peer = db.get(User,uuid.UUID(c.get("/me",headers=other).json()["id"]))
    peer.student_pass = {**student.student_pass,"id":str(uuid.uuid4())}
    db.commit()
    assert c.post(path+"/join",headers=other).is_success
    row, = c.get("/circles",headers=driver).json()
    assert row["students"] == 2 and row["volunteers"] == 0 and len(row["dates"])==16
    assert all(d["local"].endswith("08:15") for d in row["dates"])
    vehicle = c.post("/vehicles",headers=driver,json=dict(plate="CC-"+uuid.uuid4().hex[:10],
                     make="Test", model="Auto", seats=2)).json()
    offer = dict(**req, destination=campus, student_only=True, circle_id=key, estimated_cost_mad=25,
                 vehicle_id=vehicle["id"], weeks=4, contribution_mad=0, seats=2)
    def post(**extra):
        return c.post("/carpools", headers=driver, json={**offer,**extra})
    assert post().status_code == 403
    assert c.post(path+"/join?volunteer=true",headers=driver).is_success
    assert post(student_only=False).status_code == 422
    assert post(departure_local=req["departure_local"][:-2]+"20").status_code==422
    assert post().status_code == 201
    assert post().status_code == 200
    notices = db.scalars(select(Notification).where(Notification.kind=="circle_offer",
                         Notification.user_id==student.id)).all()
    assert len(notices)==1
    rows = c.get(path+"/offers",headers=passenger).json()
    assert len(rows)==4 and not any(r["bookings"] for r in rows)
    assert c.post("/carpools/"+rows[0]["id"]+"/series",headers=passenger,
                  json=dict(quantity=1,trips=[r["id"] for r in rows])).status_code == 201
    assert c.post(path+"/leave",headers=passenger).is_success
    assert c.get(path+"/offers",headers=passenger).status_code==403
    assert len(c.get("/carpools/bookings/mine",headers=passenger).json())==4
    assert c.post(path+"/leave",headers=driver).is_success
    assert c.get("/circles",headers=other).json()[0]["volunteers"]==0
