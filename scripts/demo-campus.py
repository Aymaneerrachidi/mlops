"""Two isolated local browser sessions. Never pass credentials in command arguments."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# Morocco reverted to GMT on 20 September 2026. Support outdated Windows tzdata.
ZONE = timezone.utc if datetime.now(timezone.utc) >= datetime(2026,9,20,1,tzinfo=timezone.utc) else ZoneInfo("Africa/Casablanca")
API = "http://127.0.0.1:8000"
WEB = "http://127.0.0.1:5173"


def enter(browser, role):
    values = json.loads((ROOT/"demo-private/credentials.json").read_text(encoding="utf8"))[role]
    context = browser.new_context(no_viewport=True, service_workers="block")
    page = context.new_page()
    page.goto(WEB, wait_until="domcontentloaded")
    if page.url.rstrip("/") != WEB:
        raise RuntimeError("Adresse de démonstration incorrecte")
    page.locator("input[type=email]").fill(values["email"])
    page.locator("input[type=password]").fill(values["password"])
    with page.expect_response(lambda r: r.url == API+"/auth/login" and r.request.method=="POST") as result:
        page.locator("input[type=password]").press("Enter")
    if not result.value.ok or not result.value.json()["user"]["is_simulated"]:
        raise RuntimeError("Compte de démonstration requis")
    page.get_by_role("button", name="Profil", exact=True).first.wait_for()
    return page, {"Authorization":"Bearer "+result.value.json()["access_token"]}


def offer(page, headers, days=1, time="08:15"):
    vehicles = page.request.get(API+"/vehicles/me",headers=headers).json()
    car = next(v for v in vehicles if v["is_active"] and v["plate"]=="DEMO-RS-001")
    tomorrow = datetime.now(ZONE) + timedelta(days=days)
    data = dict(vehicle_id=car["id"],seats=2,student_only=True,estimated_cost_mad=30,
                contribution_mad=0,departure_local=tomorrow.strftime("%Y-%m-%dT")+time,
                conditions="Démo solidaire · rendez-vous devant la gare · aucun paiement",
                origin=dict(label="Gare Rabat Ville", latitude=34.0166, longitude=-6.8364, source="simulated"),
                destination=dict(label="Campus démo Agdal",latitude=33.985,longitude=-6.86,source="simulated"))
    result = page.request.post(API+"/carpools",headers=headers,data=data)
    if not result.ok:
        raise RuntimeError(f"Départ indisponible ({result.status}). Vérifier le véhicule et l’horaire.")
    return result.json()


if __name__ == "__main__":
    with sync_playwright() as p:
        executable = next((Path.home()/"AppData/Local/ms-playwright").rglob("chrome.exe"),None)
        browser = p.chromium.launch(headless=False,executable_path=str(executable) if executable else None)
        driver, headers = enter(browser,"driver")
        offer(driver,headers)
        driver.reload(wait_until="domcontentloaded")
        passenger, _ = enter(browser,"passenger")
        for page in [driver,passenger]:
            page.get_by_role("button",name="Covoiturage",exact=True).first.click()
        driver.get_by_role("button",name="Mes trajets",exact=True).first.click()
        shortcut = passenger.locator(".menu").filter(has_text="Mon campus").first
        try:
            shortcut.click(timeout=10000)
            passenger.get_by_role("button",name="Voir les places gratuites",exact=True).first.click(timeout=10000)
            passenger.get_by_role("button",name="Demander ma place gratuite",exact=True).first.scroll_into_view_if_needed(timeout=4500)
        except Error:
            print("Vérifiez le pass dans Profil ou les demandes dans Activité.")
        print("Deux fenêtres de démonstration. Fermez les deux pour quitter.")
        while browser.contexts and any(c.pages for c in browser.contexts):
            try:
                next(c for c in browser.contexts if c.pages).pages[0].wait_for_timeout(500)
            except Error:
                continue
