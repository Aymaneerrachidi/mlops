import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .config import settings
from .models import RefreshSession, User
from .schemas import TokensOut, UserOut

password_hash = PasswordHash.recommended()


def public_user(user: User) -> UserOut:
    return UserOut(private_pilot=settings().private_pilot, id=user.id, email=user.email, full_name=user.full_name, phone=user.phone,
                   roles=sorted((item.role for item in user.roles), key=lambda r: r.value),
                   is_active=user.is_active, is_simulated=user.is_simulated, created_at=user.created_at)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_tokens(db: Session, user: User) -> TokensOut:
    now = datetime.now(timezone.utc)
    refresh = secrets.token_urlsafe(48)
    session = RefreshSession(id=uuid.uuid4(), user_id=user.id, token_hash=token_digest(refresh),
                             expires_at=now + timedelta(days=settings().refresh_token_days))
    db.add(session)
    db.commit()
    access = jwt.encode({"sub": str(user.id), "sid": str(session.id), "type": "access", "iat": now,
                         "exp": now + timedelta(minutes=settings().access_token_minutes)},
                        settings().jwt_secret, algorithm="HS256")
    return TokensOut(access_token=access, refresh_token=refresh, user=public_user(user))
