from dotenv import load_dotenv
import hmac
import os
from datetime import datetime, timedelta, timezone
from flask import request
import jwt
from scripts import get_urls
from scripts import download_answers
from scripts import update_urls
from scripts import add_by_link
from functools import wraps
from dtos.login_dto import LoginDTO
from dtos.auth_dto import AuthDTO
from errors.unauthorized import Unauthorized
from errors.forbidden import Forbidden
from errors.invalid_field import InvalidField
from errors.missing_field import MissingField
from errors.conflict import Conflict
from errors.content_not_found import ContentNotFound
from dtos.add_questions_by_link_dto import AddQuestionsByLinkDTO
from services import answers_data
from services.jobs import JobManager, JobAlreadyRunning

load_dotenv()

JWT_SECRET_KEY = os.getenv("ADMIN_JWT_SECRET_KEY")
JWT_EXPIRES_HOURS = float(os.getenv("ADMIN_JWT_EXPIRES_HOURS", "8"))

if JWT_SECRET_KEY is None:
    print("Include in the .env the ADMIN_JWT_SECRET_KEY")
    exit(1)

# admin credentials come only from the .env (to change them, edit it and restart the server)
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
if not ADMIN_PASSWORD:
    print("Include in the .env the ADMIN_PASSWORD")
    exit(1)

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
if not ADMIN_USERNAME:
    ADMIN_USERNAME = "admin"
    print("ADMIN_USERNAME is not in the .env, using the default username \"admin\"")

jwt_count = 0

def _same(given, expected: str) -> bool:
    # constant time comparison (does not reveal how many characters matched)
    return isinstance(given, str) and hmac.compare_digest(given.encode(), expected.encode())

def is_admin(username, password) -> bool:
    # both are always compared, so a wrong username takes as long as a wrong password
    user_ok = _same(username, ADMIN_USERNAME)
    pass_ok = _same(password, ADMIN_PASSWORD)
    return user_ok and pass_ok

def login(data: LoginDTO):
    global jwt_count
    # returns a new token that authorizes admin for the given username and password
    # match username and password with the ones stored in the global variables
    data = data or {}
    username = data.get("username")
    if username is None:
        raise MissingField("Missing \"username\" field in body")
    password = data.get("password")
    if password is None:
        raise MissingField("Missing \"password\" field in body")
    
    if is_admin(username, password):
        # send a token to the user for auth
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=JWT_EXPIRES_HOURS)
        payload: AuthDTO = {
            "username": username,
            "role": "admin",
            "sub": str(jwt_count),
            "iat": now,
            "exp": expires_at,
        }
        
        jwt_count += 1
        
        return {
            "token": jwt.encode(payload, key=JWT_SECRET_KEY, algorithm="HS256"),
            "expires_at": expires_at.isoformat(),
        }, 200
    else:
        raise Unauthorized("Incorrect username or password")


def requires_admin(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        #TODO: add an error message to the thingies
        auth_header = request.headers.get('Authorization', type=str)
        if not auth_header:
            raise Unauthorized("Missing \"Authorization\" header")
        parts = auth_header.split() # should be: ['Bearer', jwt]
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise Unauthorized("Authorization header value is not a Bearer token")
        
        token = parts[1]
        try:
            # signatures and "exp" are auto-verified
            decoded: AuthDTO = jwt.decode(
                token,
                key=JWT_SECRET_KEY,
                algorithms=["HS256"],
                options={"require": ["exp"]},
            )
        except jwt.ExpiredSignatureError:
            raise Unauthorized("JWT has expired, login again")
        except jwt.InvalidSignatureError:
            raise Forbidden("JWT signature is invalid")
        except jwt.InvalidTokenError:
            raise Unauthorized("JWT is invalid")
        
        if decoded.get("role") != "admin":
            raise Forbidden("Authorization JWT token is not admin")
        
        return func(*args, **kwargs)
    
    return wrapper

# Admin operations run as background jobs (they may take minutes): starting
# one answers 202 with the job, the client follows it with get_job/current_job
jobs = JobManager(on_finish=lambda job: answers_data.invalidate())

def _start_job(kind: str, params: dict, func) -> tuple[dict, int]:
    try:
        job = jobs.start(kind, params, func)
    except JobAlreadyRunning as e:
        raise Conflict(
            "Another admin operation is still running, wait for it to finish",
            payload={"job": e.job.to_dict()},
        )
    return {"job": job.to_dict()}, 202

def _parse_years(years) -> set[str] | None:
    if not years:
        return None
    if not isinstance(years, list) or not all(isinstance(y, (str, int)) and str(y).isdigit() and len(str(y)) == 4 for y in years):
        raise InvalidField("Invalid field \"years\", must be a list of years like [\"2025\", \"2024\"]")
    return {str(y) for y in years}

@requires_admin
def verify():
    # requires_admin already validated the token; it is decoded again only to return its data
    token = request.headers["Authorization"].split()[1]
    decoded = jwt.decode(token, key=JWT_SECRET_KEY, algorithms=["HS256"])
    return {
        "username": decoded.get("username"),
        "expires_at": datetime.fromtimestamp(decoded["exp"], tz=timezone.utc).isoformat(),
    }, 200

@requires_admin
def get_job(job_id: str):
    job = jobs.get(job_id)
    if job is None:
        raise ContentNotFound("Job not found (the server may have restarted)")
    return {"job": job.to_dict()}, 200

@requires_admin
def current_job():
    job = jobs.current()
    return {"job": job.to_dict() if job else None}, 200

@requires_admin
def clear_urls(years):
    years = _parse_years(years)
    return _start_job(
        "clear_urls",
        {"years": sorted(years) if years else None},
        lambda report: get_urls.main(years, progress=report),
    )

@requires_admin
def download_zips(years):
    years = _parse_years(years)
    return _start_job(
        "download_zips",
        {"years": sorted(years) if years else None},
        lambda report: download_answers.main(years, progress=report),
    )

@requires_admin
def modernize_urls(years, refresh_existing: bool = False):
    years = _parse_years(years)
    return _start_job(
        "update_urls",
        {"years": sorted(years) if years else None, "refresh_existing": refresh_existing},
        lambda report: update_urls.main(years, refresh_existing=refresh_existing, progress=report),
    )

@requires_admin
def add_questions_by_link(body: dict):
    # validated here (after requires_admin) so unauthenticated calls get 401 first,
    # and before the job so invalid fields get 400 right away
    data = AddQuestionsByLinkDTO(
        body.get("year"),
        body.get("phase"),
        body.get("url"),
        body.get("download", False),
    )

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
