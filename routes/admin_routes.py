from flask import request, Blueprint 
from services import admin_services

admin_BP = Blueprint("admin", __name__, url_prefix="/admin")

@admin_BP.route("/login", methods=["POST"])
def login():
    """
    :<json string username: Username for the admin
    :<json string password: Password for the admin

    :status 200: Login was sucessful and auth token is returned
    :>json string token: JWT for admin authorization
    
    :status 401: Incorrect username or password
    """
    data, status = admin_services.login(request.get_json(silent=True))
    return data, status

@admin_BP.route("/verify", methods=["GET"])
def verify():
    """
    Checks whether the token is still valid (e.g. a token saved by the client).

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 200: Token is valid
    :>json string username: Username of the token
    :>json string expires_at: When the token expires (ISO 8601, UTC)
    :status 401: Missing, invalid or expired token
    :status 403: Invalid signature or not an admin token
    """
    data, status = admin_services.verify()
    return data, status

@admin_BP.route("/clear_urls", methods=["POST"])
def clear_urls():
    """
    Gets all the answer urls from the OBI website automatically and resets
    their install flag

    :<json list[string] years (optional): years of OBI that the service will get

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 202: Job started (it runs in background), follow it with
                 :http:get:`/admin/jobs/(job_id)`. The job result is ``{years, problems}``
    :>json object job: The job (see :http:get:`/admin/jobs/(job_id)`)
    :status 400: Invalid field
    :status 403: Invalid auth token or was unauthorized
    :status 409: Another job is running (its data is in ``job``)
    """
    body = request.get_json(silent=True) or {}
    years: list[str] | None = body.get("years") or None

    data, status = admin_services.clear_urls(years)
    return data, status

@admin_BP.route("/download_zips", methods=["POST"])
def download_zips():
    """
    Downloads all the answer sheets zips listed at the urls from the json
    and unzips them to use for the server.
    Only downloads zips with ``flag`` set to false 

    :<json list[string] years (optional): years of OBI that the service will download

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 202: Job started (it runs in background), follow it with
                 :http:get:`/admin/jobs/(job_id)`. The job result is ``{downloaded, errors}``
    :>json object job: The job (see :http:get:`/admin/jobs/(job_id)`)
    :status 400: Invalid field
    :status 403: Invalid auth token or was unauthorized
    :status 409: Another job is running (its data is in ``job``)
    """
    body = request.get_json(silent=True) or {}
    years: list[str] | None = body.get("years") or None

    data, status = admin_services.download_zips(years)
    return data, status

@admin_BP.route("/update_urls", methods=["POST"])
def modernize_urls():
    """
    Gets all the answer urls from the OBI website automatically that haven't 
    been grabbed yet. Set their flags to 'false', if there are any

    :<json list[string] years (optional): years of OBI that the service will get
    :<json boolean refresh_existing (optional): also scrape the years already
        stored (fills new fields such as the exam ``pdf``) keeping the
        ``downloaded`` flags. Default false

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 202: Job started (it runs in background), follow it with
                 :http:get:`/admin/jobs/(job_id)`. The job result is ``{years, problems}``
    :>json object job: The job (see :http:get:`/admin/jobs/(job_id)`)
    :status 400: Invalid field
    :status 403: Invalid auth token or was unauthorized
    :status 409: Another job is running (its data is in ``job``)
    """
    body = request.get_json(silent=True) or {}
    years: list[str] | None = body.get("years") or None

    refresh_existing = bool(body.get("refresh_existing", False))

    data, status = admin_services.modernize_urls(years, refresh_existing)
    return data, status

@admin_BP.route("/add_questions_by_link", methods=["POST"])
def add_questions_by_link():
    """
    Scrapes one OBI page given by its link and adds its problems to the
    server. Meant for pages out of the usual "provas passadas" pattern, e.g.
    ``https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/``.
    Levels and exam PDFs are read from the page headings ("Nível ...").

    :<json int|string year: Year of the problems (e.g. 2026)
    :<json int|string phase: Phase of the problems: 0, 1, 2, 3 or "cf"
    :<json string url: Link of the page (only olimpiada.ic.unicamp.br)
    :<json boolean download (optional): also download the answer zips of
        that year right after. Default false

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 202: Job started (it runs in background), follow it with
                 :http:get:`/admin/jobs/(job_id)`. The job result is ``{year, phase, problems, download}``:
                 ``problems`` has ``{level, name, zip, pdf, new}`` for each
                 problem found (``new`` is false when it was already stored)
                 and ``download`` (only with ``download``) is ``{downloaded, errors}``.
                 The job fails if the page is not reachable or has no zip
    :>json object job: The job (see :http:get:`/admin/jobs/(job_id)`)
    :status 400: Invalid field
    :status 403: Invalid auth token or was unauthorized
    :status 409: Another job is running (its data is in ``job``)
    """
    body = request.get_json(silent=True) or {}

    result, status = admin_services.add_questions_by_link(body)
    return result, status

@admin_BP.route("/jobs/current", methods=["GET"])
def current_job():
    """
    The running job or, if none is running, the last one started. Lets the
    admin panel find a job again after a reload.

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 200: Returns the job (``null`` if no job was started since the server started)
    :>json object job: See :http:get:`/admin/jobs/(job_id)`
    """
    data, status = admin_services.current_job()
    return data, status

@admin_BP.route("/jobs/<string:job_id>", methods=["GET"])
def get_job(job_id: str):
    """
    State of a background job started by the admin routes.

    :param string job_id: ``job.id`` returned when the job was started

    :reqheader Authorization: Bearer token given by :http:post:`/admin/login`

    :status 200: Returns the job
    :>json string job.id: Job id
    :>json string job.kind: ``update_urls``, ``download_zips``, ``clear_urls`` or ``add_questions_by_link``
    :>json object job.params: Parameters the job was started with
    :>json string job.status: ``running``, ``done`` or ``failed``
    :>json object job.progress: ``{stage, current, total}`` (``current``/``total`` may be null)
    :>json object job.result: Result when ``done`` (depends on ``kind``)
    :>json string job.error: Error message when ``failed``
    :>json string job.started_at: ISO 8601 (UTC)
    :>json string job.finished_at: ISO 8601 (UTC), null while running
    :status 404: Job not found (finished long ago or the server restarted)
    """
    data, status = admin_services.get_job(job_id)
    return data, status
