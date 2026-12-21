"""
Settings read from the environment (and from the ``.env`` file, if present).

Every environment variable used by the server is read here, once, so the rest
of the code imports ``settings`` instead of calling ``os.getenv`` around.
(The command line scripts in ``scripts/`` don't need it.)
See ``.env.example`` for a template.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent

load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://clubeppar.github.io",
    "https://g-aleixo.github.io",
)

class SettingsError(RuntimeError):
    """A required environment variable is missing or invalid."""

def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SettingsError(f"Include in the .env the {name} (see .env.example)")
    return value

def _list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return tuple(item.strip() for item in value.split(",") if item.strip())

def _number(name: str, default: float, cast=float):
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        return cast(value)
    except ValueError:
        raise SettingsError(f"{name} must be a number, got {value!r}") from None

@dataclass(frozen=True)
class Settings:
    # admin account (changed only by editing the .env and restarting)
    admin_username: str
    admin_password: str
    jwt_secret_key: str
    jwt_expires_hours: float

    # origins allowed to call the API from a browser
    cors_origins: tuple[str, ...]

    # how many submissions are judged at the same time (the others wait)
    max_concurrent_submissions: int

def load_settings() -> Settings:
    username = os.getenv("ADMIN_USERNAME", "").strip()
    if not username:
        username = "admin"
        print('ADMIN_USERNAME is not in the .env, using the default username "admin"')

    return Settings(
        admin_username=username,
        admin_password=_required("ADMIN_PASSWORD"),
        jwt_secret_key=_required("ADMIN_JWT_SECRET_KEY"),
        jwt_expires_hours=_number("ADMIN_JWT_EXPIRES_HOURS", 8.0),
        cors_origins=_list("CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
        max_concurrent_submissions=max(1, _number("MAX_CONCURRENT_SUBMISSIONS", 4, int)),
    )

settings = load_settings()
