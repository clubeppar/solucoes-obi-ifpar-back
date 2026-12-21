from pydantic import BaseModel, Field, field_validator

from dtos.common import check_year

class YearsDTO(BaseModel):
    """Body of the admin operations that can be limited to some years."""

    years: list[str | int] | None = Field(
        None,
        description="Only these years. Empty or absent means every year",
        examples=[["2025", "2024"]],
    )

    @field_validator("years")
    @classmethod
    def _years(cls, value: list[str | int] | None) -> list[str] | None:
        if not value:
            return None
        try:
            return sorted({check_year(str(year).strip()) for year in value})
        except ValueError:
            raise ValueError('must be a list of years like ["2025", "2024"]') from None

    def year_set(self) -> set[str] | None:
        return set(self.years) if self.years else None

class UpdateUrlsDTO(YearsDTO):
    refresh_existing: bool = Field(
        False,
        description="Also scrape the years already stored (fills new fields such as the exam pdf) "
        "keeping the downloaded flags",
    )
