from pydantic import BaseModel, ConfigDict, Field, field_validator

from dtos.common import PHASES, check_choice, check_year, require_text
from scripts.add_by_link import ALLOWED_HOST, is_allowed_url

class AddQuestionsByLinkDTO(BaseModel):
    """An OBI page out of the usual "provas passadas" pattern and where its problems belong."""

    # numbers are accepted too: {"year": 2026, "phase": 1}
    model_config = ConfigDict(coerce_numbers_to_str=True)

    year: str = Field(description="Year of the problems", examples=["2026"])
    phase: str = Field(description='Phase of the problems: "0", "1", "2", "3" or "cf"', examples=["1"])
    url: str = Field(
        description=f"Link of the page (only {ALLOWED_HOST})",
        examples=["https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/"],
    )
    download: bool = Field(False, description="Also download the answer zips of that year right after")

    @field_validator("year")
    @classmethod
    def _year(cls, value: str) -> str:
        return check_year(require_text(value.strip()))

    @field_validator("phase")
    @classmethod
    def _phase(cls, value: str) -> str:
        return check_choice(require_text(value.strip().lower()), PHASES)

    @field_validator("url")
    @classmethod
    def _url(cls, value: str) -> str:
        value = require_text(value.strip())
        if not is_allowed_url(value):
            raise ValueError(f"must be a link of {ALLOWED_HOST}")
        return value
