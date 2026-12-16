from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from .config import settings
from .auth_dependencies import current_user, load_user, require_role
from .db import get_db
from .models import PilotInvitation, RefreshSession, Role, User, UserRole
from .schemas import LoginIn, ProfilePatch, RefreshIn, RegisterIn, TokensOut, UserOut
from .security import issue_tokens, password_hash, public_user, token_digest

import asyncio
import logging
from contextlib import asynccontextmanager
from .db import SessionLocal


def expire_due_rides():
    from .rides import expire_requests, expire_locations
    with SessionLocal() as db:
        expire_requests(db)
        expire_locations(db)
        from .everyday import dispatch
        dispatch(db)


async def watch_rides():
    while True:
        try:
            await asyncio.to_thread(expire_due_rides)
        except Exception:
            logging.getLogger(__name__).warning("Échec du contrôle des courses, reprise dans 30 s")
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app):
    from .demo_drivers import watch
    workers = [asyncio.create_task(watch_rides())]
    if not settings().private_pilot:
        workers.append(asyncio.create_task(watch()))
    try:
        yield
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)


from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(lifespan=lifespan, title="Dini Meak API", version="1.5.0")


@app.exception_handler(RequestValidationError)
async def invalid_input(request, error):
    return JSONResponse(status_code=422, content={"detail":"Données invalides. Vérifiez les champs et le format."})


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

app.add_middleware(CORSMiddleware, allow_origins=settings().origins,
                   allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "PUT"],
                   allow_headers=["Authorization", "Content-Type"])
@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Base indisponible") from None
    return {"status": "ok", "database": "ok"}


@app.post("/auth/register", response_model=TokensOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    roles = set(data.roles)
    if Role.admin in roles:
        raise HTTPException(status_code=403, detail="Le rôle administrateur ne peut pas être demandé")
    if settings().private_pilot:
        if not data.pilot_consent:
            raise HTTPException(403, "Acceptez les conditions de l’essai privé.")
        digest = token_digest((data.invitation or "").strip().lower())
        invite = db.get(PilotInvitation, digest, with_for_update=True)
        now = datetime.now(timezone.utc)
        if (not invite or invite.used_at or invite.expires_at <= now or
                (Role.driver in roles and not invite.allows_driver)):
            raise HTTPException(403, "Invitation invalide, expirée, utilisée ou incompatible avec ce rôle.")
        invite.used_at = now
    user = User(email=str(data.email).lower(), password_hash=password_hash.hash(data.password),
                full_name=data.full_name.strip())
    user.roles = [UserRole(role=role) for role in roles]
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Adresse déjà utilisée") from None
    return issue_tokens(db, load_user(db, user.id))


@app.post("/auth/login", response_model=TokensOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).options(selectinload(User.roles)).where(User.email == str(data.email).lower()))
    if settings().private_pilot and user and user.is_simulated:
        raise HTTPException(401, "Compte de démonstration exclu du pilote")
    if user is None or not password_hash.verify(data.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    return issue_tokens(db, user)


@app.post("/auth/refresh", response_model=TokensOut)
def refresh(data: RefreshIn, db: Session = Depends(get_db)):
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_digest(data.refresh_token)).with_for_update())
    now = datetime.now(timezone.utc)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Session expirée")
    user = load_user(db, session.user_id)
    if user is None or not user.is_active or (settings().private_pilot and user.is_simulated):
        raise HTTPException(status_code=401, detail="Session expirée")
    session.revoked_at = now
    db.commit()
    return issue_tokens(db, user)


@app.post("/auth/logout", status_code=204)
def logout(data: RefreshIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_digest(data.refresh_token),
                                                       RefreshSession.user_id == user.id).with_for_update())
    if session is not None and session.revoked_at is None:
        user.device_token = None
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()


@app.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return public_user(user)


@app.patch("/me/profile", response_model=UserOut)
def update_profile(data: ProfilePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if data.full_name is not None:
        user.full_name = data.full_name.strip()
    if "phone" in data.model_fields_set:
        user.phone = data.phone
    db.commit()
    return public_user(user)


@app.get("/driver/portal")
def driver_portal(user: User = Depends(require_role(Role.driver))):
    return {"message": "Espace conducteur", "user_id": str(user.id)}


@app.get("/admin/users", response_model=list[UserOut])
def admin_users(_: User = Depends(require_role(Role.admin)), db: Session = Depends(get_db)):
    users = db.scalars(select(User).options(selectinload(User.roles)).where(User.demo_key.is_(None)).order_by(User.created_at.desc()).limit(100)).all()
    return [public_user(user) for user in users]


from .rides import router as rides_router  # noqa: E402
app.include_router(rides_router)

from .carpools import booking_router, router as carpools_router  # noqa: E402
app.include_router(carpools_router)
app.include_router(booking_router)
from .circles import router as circle_router  # noqa: E402
app.include_router(circle_router)

from .ml_inference import router as ml_router  # noqa: E402
app.include_router(ml_router)

from .engagement import router as engagement_router  # noqa: E402
from .administration import router as administration_router  # noqa: E402
app.include_router(engagement_router)
app.include_router(administration_router)

from .monitoring import router as monitoring_router, instrument  # noqa: E402
app.include_router(monitoring_router)
app.middleware("http")(instrument)

from .mobility import router as mobility_router
app.include_router(mobility_router)

from .recovery import router as recovery_router
app.include_router(recovery_router)

from .everyday import router as daily_router
app.include_router(daily_router)

from .cards import router as cards_router
from .demo_drivers import router as demo_router
app.include_router(cards_router)
app.include_router(demo_router)
