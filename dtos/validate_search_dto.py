from pydantic import BaseModel, Field, field_validator

from dtos.common import LEVELS, PHASES, check_choice

class ValidateSearchDTO(BaseModel):
    """Filters of the search. Every filter is optional and they are combined."""

    year: str | None = Field(None, description="Exactly this year", examples=["2025"])
    phase: str | None = Field(None, description='Exactly this phase ("0" to "3" or "cf")', examples=["1"])
    level: str | None = Field(None, description="Exactly this level", examples=["j"])
    problem: str | None = Field(None, description="Problems whose name starts with this text", examples=["fi"])

    @field_validator("year")
    @classmethod
    def _year(cls, value: str | None) -> str | None:
        if value and not value.isdigit():
            raise ValueError("not a number")
        return value or None

    @field_validator("phase")
    @classmethod
    def _phase(cls, value: str | None) -> str | None:
        return check_choice(value, PHASES) if value else None

    @field_validator("level")
    @classmethod
    def _level(cls, value: str | None) -> str | None:
        return check_choice(value, LEVELS) if value else None

    @field_validator("problem")
    @classmethod
    def _problem(cls, value: str | None) -> str | None:
        return value or None
