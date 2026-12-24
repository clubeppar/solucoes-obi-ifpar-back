import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from dtos.common import LEVELS, PHASES, check_choice, require_text

SUPPORTED_EXTENSIONS = (".py", ".c", ".cpp", ".c++", ".cc", ".java", ".js")

class ValidateQuestionDTO(BaseModel):
    """Code submitted to be judged against the tests of a problem."""

    # numbers are accepted too: {"year": 2025, "phase": 1}
    model_config = ConfigDict(coerce_numbers_to_str=True)

    year: str = Field(description="Year of the problem", examples=["2025"])
    phase: str = Field(description='Phase: "0", "1", "2", "3" or "cf"', examples=["1"])
    level: str = Field(
        description='Level: "m", "j", "1", "2", "s", "u" or "" (old exams without level)',
        examples=["1"],
    )
    name: str = Field(description="Name of the problem", examples=["fila"])
    filename: str = Field(
        description="File name with the extension of the language, e.g. `fila.cpp`. "
        "In Java it must match the public class name. "
        f"Extensions: {', '.join(SUPPORTED_EXTENSIONS)}",
        examples=["fila.py"],
    )
    file: str = Field(description="Source code", examples=["print(input())"])

    @field_validator("year")
    @classmethod
    def _year(cls, value: str) -> str:
        value = require_text(value.strip())
        if not value.isdigit():
            raise ValueError("not a number")
        return value

    @field_validator("phase")
    @classmethod
    def _phase(cls, value: str) -> str:
        return check_choice(require_text(value.strip().lower()), PHASES)

    @field_validator("level")
    @classmethod
    def _level(cls, value: str) -> str:
        value = value.strip().lower()
        return value if value == "" else check_choice(value, LEVELS)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = require_text(value.strip().lower())
        if not re.fullmatch(r"\w+", value):
            raise ValueError("must contain only letters, numbers and _")
        return value

    @field_validator("filename")
    @classmethod
    def _filename(cls, value: str) -> str:
        value = require_text(value.strip())
        if not value.lower().endswith(SUPPORTED_EXTENSIONS):
            raise ValueError(f"unsupported extension, use one of {list(SUPPORTED_EXTENSIONS)}")
        return value

    @field_validator("file")
    @classmethod
    def _file(cls, value: str) -> str:
        # not stripped: it is the user's code
        if not value.strip():
            raise ValueError("the code is empty")
        return value
