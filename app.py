"""
Entrypoint of the API.

Development:  uvicorn app:app --reload --port 5000
Production:   uvicorn app:app --host 0.0.0.0 --port $PORT

Interactive documentation: /docs (Swagger UI) and /redoc.
"""
import sys
from pathlib import Path

# makes "import services", "import scripts"... work wherever the server starts
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from config import settings  # noqa: E402
from errors import register_error_handlers  # noqa: E402
from routes import register_routes  # noqa: E402

class CollapseLeadingSlashes:
    """
    Serves "//nav/tree" as "/nav/tree".

    A backend url configured with a trailing slash (``https://host/``) makes the
    frontend request paths starting with "//". Only the leading slashes are
    merged: "levels//problems" (empty level) is a real route.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("//"):
            path = "/" + scope["path"].lstrip("/")
            scope = {**scope, "path": path, "raw_path": path.encode()}
        await self.app(scope, receive, send)

DESCRIPTION = """
API of [Soluções OBI IFPAR](https://github.com/clubeppar): browse the problems of
the Olimpíada Brasileira de Informática (OBI) and judge solutions against their
official tests.

Errors always answer `{"message": "..."}`. Admin routes need the token of
`POST /admin/login` (use the **Authorize** button).
"""

TAGS = [
    {"name": "Navigation", "description": "Years, phases, levels and problems stored in the server"},
    {"name": "Search", "description": "Search the problems by year, phase, level and name"},
    {"name": "Questions", "description": "Judge a solution against the tests of a problem"},
    {"name": "Admin", "description": "Update the problems and answers from the OBI site (needs login)"},
    {"name": "Status", "description": "Server status"},
]

app = FastAPI(
    title="Soluções OBI IFPAR",
    description=DESCRIPTION,
    version="2.0.0",
    openapi_tags=TAGS,
)

# order matters: the error middleware must be inside CORS (added after it)
register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(CollapseLeadingSlashes)

register_routes(app)

@app.get("/", tags=["Status"])
def root():
    """Name of the API and where its documentation is."""
    return {"name": app.title, "version": app.version, "docs": "/docs"}

@app.get("/api/hello", tags=["Status"])
def hello():
    """Used by the frontend to wake up the server."""
    return {"message": "Hello World by FastAPI!"}
