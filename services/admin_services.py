"""
Admin authentication (JWT) and the admin operations (background jobs).

Nothing here depends on the web framework: the routes extract the token and
the request body and call these functions.
"""
import hmac
from datetime import datetime, timedelta, timezone

import jwt

from config import settings
from dtos.add_questions_by_link_dto import AddQuestionsByLinkDTO
from dtos.auth_dto import AuthDTO
from errors import Conflict, ContentNotFound, Forbidden, Unauthorized
from scripts import add_by_link, download_answers, get_urls, update_urls
from services import answers_data
from services.jobs import JobAlreadyRunning, JobManager

JWT_ALGORITHM = "HS256"

jwt_count = 0

def _same(given, expected: str) -> bool:
    # constant time comparison (does not reveal how many characters matched)
    return isinstance(given, str) and hmac.compare_digest(given.encode(), expected.encode())

def is_admin(username, password) -> bool:
    # both are always compared, so a wrong username takes as long as a wrong password
    user_ok = _same(username, settings.admin_username)
    pass_ok = _same(password, settings.admin_password)
    return user_ok and pass_ok

def login(username: str, password: str) -> dict:
    """Returns a new token for the admin, or raises ``Unauthorized``."""
    global jwt_count

    if not is_admin(username, password):
        raise Unauthorized("Incorrect username or password")

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.jwt_expires_hours)
    payload: AuthDTO = {
        "username": username,
        "role": "admin",
        "sub": str(jwt_count),
        "iat": now,
        "exp": expires_at,
    }
    jwt_count += 1

    return {
        "token": jwt.encode(payload, key=settings.jwt_secret_key, algorithm=JWT_ALGORITHM),
        "expires_at": expires_at.isoformat(),
    }

def authenticate(token: str | None) -> AuthDTO:
    """
    Validates an admin token (signature, expiration and role) and returns its claims.

    :raises Unauthorized: missing, invalid or expired token
    :raises Forbidden: wrong signature or not an admin token
    """
    if not token:
        raise Unauthorized('Missing "Authorization" header with a Bearer token')

    try:
        # signatures and "exp" are auto-verified
        claims: AuthDTO = jwt.decode(
            token,
            key=settings.jwt_secret_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp"]},
        )
    except jwt.ExpiredSignatureError:
        raise Unauthorized("JWT has expired, login again") from None
    except jwt.InvalidSignatureError:
        raise Forbidden("JWT signature is invalid") from None
    except jwt.InvalidTokenError:
        raise Unauthorized("JWT is invalid") from None

    if claims.get("role") != "admin":
        raise Forbidden("Authorization JWT token is not admin")

    return claims

def verify(claims: AuthDTO) -> dict:
    return {
        "username": claims.get("username"),
        "expires_at": datetime.fromtimestamp(claims["exp"], tz=timezone.utc).isoformat(),
    }

# Admin operations run as background jobs (they may take minutes): starting
# one answers 202 with the job, the client follows it with get_job/current_job
jobs = JobManager(on_finish=lambda job: answers_data.invalidate())

def _start_job(kind: str, params: dict, func) -> dict:
    try:
        job = jobs.start(kind, params, func)
    except JobAlreadyRunning as e:
        raise Conflict(
            "Another admin operation is still running, wait for it to finish",
            payload={"job": e.job.to_dict()},
        ) from None
    return {"job": job.to_dict()}

def get_job(job_id: str) -> dict:
    job = jobs.get(job_id)
    if job is None:
        raise ContentNotFound("Job not found (the server may have restarted)")
    return {"job": job.to_dict()}

def current_job() -> dict:
    job = jobs.current()
    return {"job": job.to_dict() if job else None}

def clear_urls(years: set[str] | None) -> dict:
    return _start_job(
        "clear_urls",
        {"years": sorted(years) if years else None},
        lambda report: get_urls.main(years, progress=report),
    )

def download_zips(years: set[str] | None) -> dict:
    return _start_job(
        "download_zips",
        {"years": sorted(years) if years else None},
        lambda report: download_answers.main(years, progress=report),
    )

def update_urls_job(years: set[str] | None, refresh_existing: bool = False) -> dict:
    return _start_job(
        "update_urls",
        {"years": sorted(years) if years else None, "refresh_existing": refresh_existing},
        lambda report: update_urls.main(years, refresh_existing=refresh_existing, progress=report),
    )

def add_questions_by_link(data: AddQuestionsByLinkDTO) -> dict:
    def run(report):
        # add_by_link.PageError (page not reachable) ends the job as failed
        result = add_by_link.main(data.year, data.phase, data.url, progress=report)

        if not result["problems"]:
            raise ValueError("No answer zip (.zip) was found in this page")

        if data.download:
            result["download"] = download_answers.main({data.year}, progress=report)

        return result

    return _start_job(
        "add_questions_by_link",
        {"year": data.year, "phase": data.phase, "url": data.url, "download": data.download},
        run,
    )
