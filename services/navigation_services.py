from dtos.common import LEVELS, PHASES
from errors import ContentNotFound, InvalidField
from services import answers_data

def validate(year=None, phase=None, level=None, problem=None):
    JSON_DATA = answers_data.get_data()

    if year:
        if not year.isdigit():
            raise InvalidField("Invalid year format")
        if year not in JSON_DATA:
            raise ContentNotFound("Year not found")

    if phase:
        if phase not in PHASES:
            raise InvalidField("Invalid phase format")
        if phase not in JSON_DATA[year]:
            raise ContentNotFound("Phase not found")

    # level may be "" (old exams without level), so None means "not given"
    if level is not None:
        if level and level not in LEVELS:
            raise InvalidField("Invalid level format")
        if level not in JSON_DATA[year][phase]:
            raise ContentNotFound("Level not found")

    if problem:
        if problem not in JSON_DATA[year][phase][level]:
            raise ContentNotFound("Problem not found")

    return None

# order in which levels are shown (youngest to oldest); unknown ones go last
LEVEL_ORDER = {"m": 0, "j": 1, "0": 2, "1": 3, "2": 4, "3": 5, "s": 6, "u": 7}
PHASE_ORDER = {"0": 0, "1": 1, "2": 2, "3": 3, "cf": 4}

# Bump when the shape of the tree changes (e.g. a new field), so clients drop
# the tree they cached even if the questions themselves did not change.
# 2: problems have "pdf"
TREE_FORMAT_VERSION = "2"

def is_available(info: dict) -> bool:
    """Whether the server has the answers of a problem."""
    return bool(info.get("downloaded"))

def build_tree(data: dict) -> list[dict]:
    """
    Converts the json into nested lists. Lists keep the order on the client
    (JS objects reorder numeric keys like "2025" or "1").
    """
    tree = []
    for year in sorted(data, key=lambda y: int(y) if y.isdigit() else -1, reverse=True):
        phases = []
        for phase in sorted(data[year], key=lambda p: (PHASE_ORDER.get(p, 99), p)):
            levels = []
            for level in sorted(data[year][phase], key=lambda l: (LEVEL_ORDER.get(l, 99), l)):
                problems = [
                    {"name": name, "available": is_available(info), "pdf": info.get("pdf")}
                    for name, info in data[year][phase][level].items()
                ]
                levels.append({"level": level, "problems": problems})
            phases.append({"phase": phase, "levels": levels})
        tree.append({"year": year, "phases": phases})
    return tree

def nav_tree(version: str | None = None) -> dict:
    """
    Returns every year, phase, level and problem in a single response.
    If ``version`` is the current one, the tree is not sent again.
    """
    data = answers_data.get_data()
    current_version = f"{TREE_FORMAT_VERSION}.{answers_data.get_version()}"

    if version and version == current_version:
        return {"data": {"version": current_version, "unchanged": True}}

    return {
        "data": {
            "version": current_version,
            "unchanged": False,
            "tree": build_tree(data),
        }
    }

def nav_years() -> dict[str, str | list[str]]:
    JSON_DATA = answers_data.get_data()

    answer_url_years = list(JSON_DATA.keys())

    return {"anos": answer_url_years}

def nav_phases(year: str) -> dict[str, str | list[str]]:
    validate(year)
    JSON_DATA = answers_data.get_data()
    
    answer_url_phases = list(JSON_DATA[year].keys())

    return {
        "ano": year,
        "fases": answer_url_phases
    }

def nav_levels(year: str, phase: str) -> dict[str, str | list[str]]:
    validate(year, phase)
    JSON_DATA = answers_data.get_data()

    answer_url_levels = list(JSON_DATA[year][phase].keys())

    return {
        "ano": year,
        "fase": phase,
        "niveis": answer_url_levels
    }

def nav_problems(year: str, phase: str, level: str) -> dict[str, str | list[str]]:
    validate(year, phase, level)
    JSON_DATA = answers_data.get_data()

    answer_url_problems = [
        (name, is_available(info))
        for name, info in JSON_DATA[year][phase][level].items()
    ]

    return {
        "ano": year,
        "fase": phase,
        "nivel": level,
        "questoes": answer_url_problems
    }

def nav_problem(year: str, phase: str, level: str, problem: str) -> dict[str, str]:
    validate(year, phase, level, problem)
    JSON_DATA = answers_data.get_data()

    info = JSON_DATA[year][phase][level][problem]

    return {
        "ano": year,
        "fase": phase,
        "nivel": level,
        "questao": problem,
        "url": info["zip"],
        "flag": is_available(info),
        "pdf": info.get("pdf"),
    }
