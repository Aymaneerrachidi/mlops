"""Idempotent, explicitly simulated demo fixtures; credentials stay local."""
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from .carpool_rules import SHARE_RULE_VERSION
from .db import SessionLocal
from .models import CarpoolTrip, DriverAvailability, Role, User, UserRole, Vehicle
from .security import password_hash


def seed() -> None:
    from .config import settings
    if settings().private_pilot:
        raise RuntimeError("Données simulées interdites en pilote privé")
    output = Path(os.environ.get("DEMO_CREDENTIALS_PATH", "demo-private/credentials.json"))
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        credentials = json.loads(output.read_text(encoding="utf-8"))
    else:
        credentials = {role: {"email": f"demo-{role}@example.com", "password": secrets.token_urlsafe(24)}
                       for role in ("passenger", "driver", "admin", "dual")}
        fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(credentials, stream, indent=2)

    changed_credentials = False
    with SessionLocal() as db:
        users = {}
        for name, values in credentials.items():
            old_email = values["email"]
            if old_email.endswith("@dini.invalid"):
                values["email"] = f"demo-{name}@example.com"
                changed_credentials = True
            user = db.scalar(select(User).where(User.email == values["email"]))
            if user is None and old_email != values["email"]:
                user = db.scalar(select(User).where(User.email == old_email))
                if user is not None:
                    user.email = values["email"]
            if user is None:
                user = User(email=values["email"], full_name=f"Démo {name}",
                            password_hash=password_hash.hash(values["password"]), is_simulated=True)
                roles = [Role.passenger, Role.driver] if name == "dual" else [Role(name)]
                user.roles = [UserRole(role=role) for role in roles]
                db.add(user)
                db.flush()
            users[name] = user
        driver = users["driver"]
        vehicle = db.scalar(select(Vehicle).where(Vehicle.plate == "DEMO-RS-001"))
        if vehicle is None:
            vehicle = Vehicle(driver_id=driver.id, plate="DEMO-RS-001", make="Véhicule",
                              model="de démonstration", seats=4, is_active=True)
            db.add(vehicle)
            db.flush()
        if db.get(DriverAvailability, driver.id) is None:
            db.add(DriverAvailability(driver_id=driver.id, vehicle_id=vehicle.id,
                                      is_available=True, latitude=Decimal("34.020882"),
                                      longitude=Decimal("-6.841650"), position_source="simulated"))
        future = db.scalar(select(CarpoolTrip).where(CarpoolTrip.driver_id == driver.id,
                                                    CarpoolTrip.status == "published",
                                                    CarpoolTrip.departure_at > datetime.now(timezone.utc)))
        if future is None:
            db.add(CarpoolTrip(driver_id=driver.id, vehicle_id=vehicle.id,
                origin_label="Rabat centre (simulé)", origin_latitude=Decimal("34.020882"),
                origin_longitude=Decimal("-6.841650"), origin_source="simulated",
                destination_label="Salé centre (simulé)", destination_latitude=Decimal("34.053100"),
                destination_longitude=Decimal("-6.798460"), destination_source="simulated",
                departure_at=datetime.now(timezone.utc) + timedelta(days=3), seats_total=3,
                estimated_cost_mad=Decimal("80.00"), contribution_mad=Decimal("20.00"),
                share_rule_version=SHARE_RULE_VERSION, conditions="Démonstration uniquement",
                status="published", driver_is_simulated=True))
        db.commit()
    if changed_credentials:
        output.write_text(json.dumps(credentials, indent=2), encoding="utf-8")
    print(f"Demo data ready. Credentials file: {output}")


if __name__ == "__main__":
    seed()
