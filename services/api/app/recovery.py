import hashlib
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .db import get_db
from .models import User, RefreshSession
from .security import password_hash

router = APIRouter()


class Address(BaseModel):
    email: EmailStr


class Reset(Address):
    code: str = Field(min_length=25, max_length=80)
    password: str = Field(min_length=12, max_length=128)


@router.post("/auth/recover")
def recover(data: Address, db: Session = Depends(get_db)):
    if not os.getenv("SMTP_HOST") or not os.getenv("SMTP_FROM"):
        raise HTTPException(503, "Envoi par e-mail non configuré")
    user = db.scalar(select(User).where(User.email==data.email.lower(),User.is_active).with_for_update())
    now = datetime.now(timezone.utc)
    if not user or (user.reset_until and user.reset_until>now+timedelta(minutes=14)):
        return
    code = secrets.token_urlsafe(28)
    message = EmailMessage()
    message["Subject"] = "Dini Meak · Récupération de compte"
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = user.email
    message.set_content(f"Code à usage unique valable 15 minutes\n{code}")
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"],587,timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD",""))
            smtp.send_message(message)
    except OSError:
        raise HTTPException(503, "Envoi indisponible") from None
    user.reset_hash = hashlib.sha256(code.encode()).hexdigest()
    user.reset_until = now+timedelta(minutes=15)
    db.commit()


@router.post("/auth/reset")
def reset(data: Reset, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    user = db.scalar(select(User).where(User.email==data.email.lower(),User.is_active,
        User.reset_hash==hashlib.sha256(data.code.encode()).hexdigest(),User.reset_until>now).with_for_update())
    if not user:
        raise HTTPException(422,"Code invalide ou expiré")
    user.password_hash = password_hash.hash(data.password)
    user.reset_hash = user.reset_until = None
    db.execute(update(RefreshSession).where(RefreshSession.user_id==user.id).values(revoked_at=now))
    db.commit()
