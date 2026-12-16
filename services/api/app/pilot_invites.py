"""Issue a single local batch without printing codes to stdout."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import os
import secrets

from .config import settings
from .db import SessionLocal
from .models import PilotInvitation
from .security import token_digest


def issue(passengers, drivers):
    if not settings().private_pilot or not 0 <= passengers <= 30 or not 0 <= drivers <= 30:
        raise SystemExit("Mode pilote requis. Maximum 30 invitations par rôle.")
    folder = Path("/invitations")
    end = datetime.now(timezone.utc) + timedelta(hours=24)
    target = folder / ("lot-" + secrets.token_hex(4) + ".txt")
    lines = ["Dini Meak · essai privé sans paiement", "Expiration UTC " + end.isoformat()]
    with SessionLocal() as db:
        for driver, count in [(False, passengers), (True, drivers)]:
            for i in range(count):
                code = secrets.token_hex(10)
                db.add(PilotInvitation(digest=token_digest(code), expires_at=end, allows_driver=driver))
                role = "Conducteur et passager" if driver else "Passager"
                lines.append(f"{role} {i+1}    {code}")
        db.flush()
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
            out.write("\n".join(lines))
        db.commit()
    print("Lot créé dans le dossier privé des invitations", target.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--passengers", type=int, default=1)
    parser.add_argument("--drivers", type=int, default=1)
    args = parser.parse_args()
    issue(args.passengers, args.drivers)
