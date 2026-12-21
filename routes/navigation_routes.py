from fastapi import APIRouter, Query

from services import navigation_services

router = APIRouter(prefix="/nav", tags=["Navigation"])

@router.get("/tree")
def get_tree(
    version: str | None = Query(
        None,
        description="Version the client already has cached. If it is the current one, "
        "`tree` is omitted and `unchanged` is true",
    ),
):
    """
    Returns all the years, phases, levels and problems at once, so the client
    can navigate without new requests.

    - `data.version`: hash of the current data, use it to cache the tree
    - `data.unchanged`: whether the given `version` is still the current one
    - `data.tree` (only when `unchanged` is false): list of
      `{year, phases: [{phase, levels: [{level, problems: [{name, available, pdf}]}]}]}`,
      years in descending order. `pdf` is the url of the exam PDF or null
    """
    return navigation_services.nav_tree(version)

@router.get("/years")
def get_years():
    """List of the years stored in the server: `{anos: [...]}`."""
    return navigation_services.nav_years()

@router.get("/years/{year}/phases")
def get_phases(year: str):
    """
    Phases of a year: `{ano, fases: [...]}`.

    400 when the year is invalid, 404 when it is not in the server.
    """
    return navigation_services.nav_phases(year)

@router.get("/years/{year}/phases/{phase}/levels")
def get_levels(year: str, phase: str):
    """
    Levels of a phase: `{ano, fase, niveis: [...]}`.

    400 when the year or phase is invalid, 404 when not in the server.
    """
    return navigation_services.nav_levels(year, phase)

@router.get("/years/{year}/phases/{phase}/levels//problems", summary="Get Problems Without Level")
def get_problems_without_level(year: str, phase: str):
    """Same as the route below, for old exams whose problems have no level (empty level)."""
    return navigation_services.nav_problems(year, phase, "")

@router.get("/years/{year}/phases/{phase}/levels/{level}/problems")
def get_problems(year: str, phase: str, level: str):
    """
    Problems of a level: `{ano, fase, nivel, questoes: [[name, available], ...]}`.
    `available` tells whether the server has the answers (tests) of the problem.

    400 when the year, phase or level is invalid, 404 when not in the server.
    """
    return navigation_services.nav_problems(year, phase, level)

@router.get(
    "/years/{year}/phases/{phase}/levels//problems/{problem}",
    summary="Get Problem Without Level",
)
def get_problem_without_level(year: str, phase: str, problem: str):
    """Same as the route below, for old exams whose problems have no level (empty level)."""
    return navigation_services.nav_problem(year, phase, "", problem)

@router.get("/years/{year}/phases/{phase}/levels/{level}/problems/{problem}")
def get_problem(year: str, phase: str, level: str, problem: str):
    """
    One problem: `{ano, fase, nivel, questao, url, flag, pdf}`.

    - `url`: answer zip at the OBI website
    - `flag`: whether the server has the answers of the problem
    - `pdf`: url of the exam PDF at the OBI website (null if not found)

    400 when a parameter is invalid, 404 when not in the server.
    """
    return navigation_services.nav_problem(year, phase, level, problem)
