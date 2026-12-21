from typing import Annotated

from fastapi import APIRouter, Query

from dtos.validate_search_dto import ValidateSearchDTO
from services.search_services import search

router = APIRouter(prefix="/search", tags=["Search"])

# "/search/" is the documented path; "/search" answers too (no redirect)
@router.get("/")
@router.get("", include_in_schema=False)
def search_question(query: Annotated[ValidateSearchDTO, Query()]):
    """
    Searches the problems. Every filter is optional and they are combined.

    Returns `{data: {year: {phase: {level: {problem: {zip, downloaded, pdf}}}}}}`
    with only the branches that match. Empty `data` means no match.
    """
    return search(query)
