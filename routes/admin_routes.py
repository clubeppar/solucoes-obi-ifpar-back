from fastapi import APIRouter

from dtos.add_questions_by_link_dto import AddQuestionsByLinkDTO
from dtos.admin_jobs_dto import UpdateUrlsDTO, YearsDTO
from dtos.login_dto import LoginDTO
from routes.dependencies import AdminClaims
from services import admin_services

router = APIRouter(prefix="/admin", tags=["Admin"])

JOB_RESPONSES = {
    400: {"description": "Invalid field"},
    401: {"description": "Missing, invalid or expired token"},
    403: {"description": "Invalid signature or not an admin token"},
    409: {"description": "Another job is running (its data is in `job`)"},
}

@router.post("/login", responses={401: {"description": "Incorrect username or password"}})
def login(credentials: LoginDTO):
    """
    Returns `{token, expires_at}`. Send the token in the other admin routes as
    `Authorization: Bearer <token>` (in /docs, use the "Authorize" button).
    """
    return admin_services.login(credentials.username, credentials.password)

@router.get("/verify", responses={401: JOB_RESPONSES[401], 403: JOB_RESPONSES[403]})
def verify(claims: AdminClaims):
    """Checks whether the token is still valid: `{username, expires_at}` (ISO 8601, UTC)."""
    return admin_services.verify(claims)

@router.post("/clear_urls", status_code=202, responses=JOB_RESPONSES)
def clear_urls(claims: AdminClaims, body: YearsDTO | None = None):
    """
    Scrapes the years again from scratch: their problems are replaced and every
    `downloaded` flag is reset (the other years are kept).
    The job result is `{years, problems}`.

    Same as `python scripts/get_urls.py [years...]`.

    Runs in background: the answer is `202 {job}` right away, follow it with
    `GET /admin/jobs/{job_id}`. Only one job runs at a time (`409 {message, job}`).
    """
    return admin_services.clear_urls(body.year_set() if body else None)

@router.post("/download_zips", status_code=202, responses=JOB_RESPONSES)
def download_zips(claims: AdminClaims, body: YearsDTO | None = None):
    """
    Downloads and extracts the answer zips (tests) not downloaded yet.
    The job result is `{downloaded, errors}`.

    Same as `python scripts/download_answers.py [years...]`.

    Runs in background: the answer is `202 {job}` right away, follow it with
    `GET /admin/jobs/{job_id}`. Only one job runs at a time (`409 {message, job}`).
    """
    return admin_services.download_zips(body.year_set() if body else None)

@router.post("/update_urls", status_code=202, responses=JOB_RESPONSES)
def update_urls(claims: AdminClaims, body: UpdateUrlsDTO | None = None):
    """
    Scrapes the years of the OBI site that are not in the server yet. With
    `refresh_existing`, the stored years are scraped again too (fills new fields
    such as the exam `pdf`) keeping the `downloaded` flags.
    The job result is `{years, problems}`.

    Same as `python scripts/update_urls.py [years...] [--refresh]`.

    Runs in background: the answer is `202 {job}` right away, follow it with
    `GET /admin/jobs/{job_id}`. Only one job runs at a time (`409 {message, job}`).
    """
    body = body or UpdateUrlsDTO()
    return admin_services.update_urls_job(body.year_set(), body.refresh_existing)

@router.post("/add_questions_by_link", status_code=202, responses=JOB_RESPONSES)
def add_questions_by_link(claims: AdminClaims, body: AddQuestionsByLinkDTO):
    """
    Scrapes one OBI page given by its link and adds its problems. Meant for
    pages out of the usual "provas passadas" pattern, e.g.
    `https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/`.
    Levels and exam PDFs are read from the page headings ("Nível ...").

    The job result is `{year, phase, problems, download}`: `problems` has
    `{level, name, zip, pdf, new}` for each problem found (`new` is false when
    it was already stored) and `download` (only with `download`) is
    `{downloaded, errors}`. The job fails if the page is not reachable or has no zip.

    Same as `python scripts/add_by_link.py <year> <phase> <url>`.

    Runs in background: the answer is `202 {job}` right away, follow it with
    `GET /admin/jobs/{job_id}`. Only one job runs at a time (`409 {message, job}`).
    """
    return admin_services.add_questions_by_link(body)

@router.get("/jobs/current", responses={401: JOB_RESPONSES[401], 403: JOB_RESPONSES[403]})
def current_job(claims: AdminClaims):
    """
    The running job or, if none is running, the last one started (`null` if no
    job was started since the server started). Lets the admin panel find a job
    again after a reload.
    """
    return admin_services.current_job()

@router.get(
    "/jobs/{job_id}",
    responses={
        401: JOB_RESPONSES[401],
        403: JOB_RESPONSES[403],
        404: {"description": "Job not found (finished long ago or the server restarted)"},
    },
)
def get_job(job_id: str, claims: AdminClaims):
    """
    State of a background job started by the admin routes:

    - `job.id`, `job.kind` (`update_urls`, `download_zips`, `clear_urls` or `add_questions_by_link`)
    - `job.params`: parameters the job was started with
    - `job.status`: `running`, `done` or `failed`
    - `job.progress`: `{stage, current, total}` (`current`/`total` may be null)
    - `job.result`: result when `done` (depends on `kind`)
    - `job.error`: error message when `failed`
    - `job.started_at`, `job.finished_at`: ISO 8601 (UTC), `finished_at` is null while running
    """
    return admin_services.get_job(job_id)
