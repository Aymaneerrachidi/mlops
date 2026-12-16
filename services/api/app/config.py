from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    private_pilot: bool = False
    assignment_mode: str = "direct"
    database_url: str
    jwt_secret: str
    cors_origins: str = "http://localhost:5173"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    osrm_base_url: str = "https://router.project-osrm.org"
    model_config = SettingsConfigDict(env_file="../../.env", extra="ignore")

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def settings() -> Settings:
    value = Settings()
    if value.jwt_secret.startswith("CHANGE_ME") or len(value.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be replaced with at least 32 characters")
    if value.assignment_mode != "direct":
        raise RuntimeError("Only direct assignment is supported")
    return value
