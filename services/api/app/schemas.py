from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from .models import Role


class RegisterIn(BaseModel):
    invitation: str | None = Field(default=None, max_length=64)
    pilot_consent: bool = False
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    roles: list[Role] = Field(default_factory=lambda: [Role.passenger], min_length=1)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class ProfilePatch(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)


class UserOut(BaseModel):
    private_pilot: bool = False
    id: UUID
    email: EmailStr
    full_name: str
    phone: str | None
    roles: list[Role]
    is_active: bool
    is_simulated: bool
    created_at: datetime


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
