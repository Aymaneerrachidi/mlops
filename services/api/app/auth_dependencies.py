"""Shared authentication and role checks for API routers."""
import uuid
from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .config import settings
from .db import get_db
from .models import RefreshSession, Role, User

bearer = HTTPBearer(auto_error=False)


def load_user(db: Session, user_id: uuid.UUID) -> User | None:
    return db.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentification requise")
    try:
        payload = jwt.decode(credentials.credentials, settings().jwt_secret, algorithms=["HS256"])
        if payload.get("type") != "access":
            raise ValueError("wrong token type")
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
        session = db.get(RefreshSession, session_id)
        if session is None or session.user_id != user_id or session.revoked_at is not None or session.expires_at <= datetime.now(timezone.utc):
            raise ValueError("revoked session")
        user = load_user(db, user_id)
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Session invalide") from None
    if user is None or not user.is_active or (settings().private_pilot and user.is_simulated):
        raise HTTPException(status_code=401, detail="Session invalide")
    db.info["actor"] = user.id
    return user


def require_role(role: Role):
    def check(user: User = Depends(current_user)) -> User:
        if role not in {item.role for item in user.roles}:
            raise HTTPException(status_code=403, detail="Accès refusé")
        return user
    return check
