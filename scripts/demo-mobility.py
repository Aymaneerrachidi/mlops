"""Test HTTP local. Produit une course de démo persistante et un covoiturage annulé."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import httpx

credentials = json.loads(Path("demo-private/credentials.json").read_text())
client = httpx.Client(base_url="http://127.0.0.1:8000", timeout=20)


def login(name):
    result = client.post("/auth/login", json=credentials[name]).raise_for_status().json()
    assert result["user"]["is_simulated"]
    return {"Authorization": "Bearer " + result["access_token"]}


def call(headers, path, data=None, method=None):
    result = client.request(method or ("GET" if data is None else "POST"), path, headers=headers, json=data)
    if result.is_error:
        print(path.split("?")[0], result.status_code)
        result.raise_for_status()
    return result.json()


p, d = login("passenger"), login("driver")
a, b = [call(p,"/geo",dict(q=q, lat=34.03, lon=-6.83))[0] for q in ("Rabat Ville","Sale Tabriquet")]
print(a["label"],b["label"])
print("Reverse",len(call(p,"/geo",dict(lat=a["latitude"],lon=a["longitude"]))))
vehicle = next(v for v in call(d,"/vehicles/me") if v["plate"]=="DEMO-RS-001")
ready = dict(vehicle_id=vehicle["id"], is_available=True, latitude=a["latitude"],
             longitude=a["longitude"], position_source="simulated")
call(d,"/driver/availability",ready,"PUT")
route = dict(origin=a,destination=b,stops=[])
q = call(p,"/quotes",dict(**route,category="voiture"))
assert len(q["route"]["geometry"]["coordinates"])>2
print("OSRM",q["route"]["distance_m"],"m")
ride = call(p,"/rides",dict(quote_id=q["id"]))
path = "/rides/"+ride["id"]
assert any(r["id"]==ride["id"] for r in call(d,"/rides/available"))
call(d,path+"/accept",{})
call(d,path+"/position",dict(a,source="simulated"))
link = call(p,path+"/sharing/share",{})
assert call({}, "/shared", link)["position"]["source"]=="simulated"
call(p,path+"/sharing/revoke",{})
assert client.post("/shared",json=link).status_code==404
call(d,path+"/arrive",{})
call(d,path+"/start",call(p,path+"/pin"))
call(d,path+"/complete",{})
assert call(p,path+"/receipt")["payment_status"]=="not_recorded"
call(d,"/cash/ride/"+ride["id"],{})
assert call(p,path+"/receipt")["payment_status"]=="cash_received"
call(d,"/driver/availability",ready,"PUT")
print("Trajet, partage révoqué, PIN, reçu espèces OK")
departure = (datetime.now(ZoneInfo("Africa/Casablanca"))+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
trip = call(d,"/carpools",dict(**route,vehicle_id=vehicle["id"],departure_local=departure,
            seats=2,estimated_cost_mad=60,contribution_mad=20,conditions="Essai simulé"))
cid = "/carpools/"+trip["id"]
found = client.get("/carpools/search",headers=p,params={k+"_"+axis:v[axis] for k,v in
                   (("origin",a),("destination",b)) for axis in ("latitude","longitude")}).raise_for_status().json()
assert any(t["id"]==trip["id"] for t in found)
book = call(p,cid+"/bookings?quantity=2",{})
bp = "/carpool-bookings/"+book["id"]
call(d,bp+"/accept",{})
assert call(p,cid)["seats_remaining"]==0
call(p,bp+"/cancel",dict(reason="Test terminé"))
assert call(p,cid)["seats_remaining"]==2
call(d,cid+"/cancel",dict(reason="Test terminé"))
print("Covoiturage 2 → 0 → 2 OK")

