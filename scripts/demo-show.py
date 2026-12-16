"""Local demo. Reuse a free campus offer when available. Never book on behalf of a passenger."""
import argparse
import runpy
from pathlib import Path
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright, Error

demo = runpy.run_path(str(Path(__file__).with_name("demo-campus.py")))
API = demo["API"]


def prepare(browser, admin=False):
    driver, dh = demo["enter"](browser, "driver")
    passenger, ph = demo["enter"](browser, "passenger")
    def offers():
        result = passenger.request.get(API+"/carpools/campus", headers=ph)
        if not result.ok:
            raise RuntimeError("Campus inaccessible")
        return result.json()

    zone = demo["ZONE"]
    today = datetime.now(zone)
    free = next((t for t in offers() if t["driver_is_simulated"] and t["vehicle"]["plate"]=="DEMO-RS-001"
                 and t["seats_remaining"] and not t["bookings"]
                 and datetime.fromisoformat(t["departure_at"]) > today + timedelta(hours=10)), None)
    if not free:
        mine = driver.request.get(API+"/carpools/mine", headers=dh)
        if not mine.ok:
            raise RuntimeError("Départs du conducteur indisponibles")
        occupied = [datetime.fromisoformat(t["departure_at"]) for t in mine.json()]
        for hour in (10, 12, 14, 16, 18):
            slot = (today + timedelta(days=2)).replace(hour=hour,minute=40,second=0,microsecond=0)
            if all(abs((slot-t).total_seconds()) >= 3600 for t in occupied):
                published = demo["offer"](driver, dh, days=2, time=slot.strftime("%H:%M"))
                break
        else:
            raise RuntimeError("Aucun horaire libre pour la démonstration")
        free = next((t for t in offers() if t["id"] == published["id"]), None)
    if free:
        print("Campus", datetime.fromisoformat(free["departure_at"]).astimezone(zone).strftime("%d/%m/%Y %H:%M"),
              "| places restantes", free["seats_remaining"])
    else:
        print("Vérifiez le pass et les demandes du compte démo.")
    driver.get_by_role("button",name="Profil",exact=True).first.click()
    driver.get_by_role("button",name="Photo et codes QR").first.click()
    driver.get_by_role("button",name="Vérifier un QR",exact=True).first.wait_for()
    if admin:
        account, ah = demo["enter"](browser,"admin")
        assert account.request.get(API+"/admin/users",headers=ah).ok
        account.get_by_role("button",name="Administration",exact=True).first.click()
    passenger.bring_to_front()
    return passenger, driver


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin",action="store_true")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        binary = "chrome-headless-shell.exe" if args.check else "chrome.exe"
        executable = next((Path.home()/"AppData/Local/ms-playwright").rglob(binary),None)
        browser = pw.chromium.launch(headless=args.check,executable_path=str(executable) if executable else None)
        passenger, driver = prepare(browser, args.admin)
        print("Sessions de démonstration prêtes.")
        while not args.check and browser.is_connected() and any(c.pages for c in browser.contexts):
            try:
                next(c for c in browser.contexts if c.pages).pages[0].wait_for_timeout(500)
            except (Error, StopIteration):
                continue
        browser.close()
