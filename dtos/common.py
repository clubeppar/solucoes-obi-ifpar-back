"""Values and validation helpers shared by the DTOs and services."""
from pydantic_core import PydanticCustomError

PHASES = ("cf", "0", "1", "2", "3")
# "" is accepted where noted: some old exams have problems without level
LEVELS = ("m", "j", "0", "1", "2", "s", "u")

def missing() -> PydanticCustomError:
    # an empty value is reported like an absent one: 'Missing field "name"'
    return PydanticCustomError("missing", "Field required")

def require_text(value: str) -> str:
    if not value:
        raise missing()
    return value

def check_choice(value: str, choices: tuple[str, ...]) -> str:
    if value not in choices:
        raise ValueError(f"not in {list(choices)}")
    return value

def check_year(value: str) -> str:
    if not (value.isdigit() and len(value) == 4):
        raise ValueError("must be a year like 2026")
    return value
