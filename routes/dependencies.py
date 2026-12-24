from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from dtos.auth_dto import AuthDTO
from services import admin_services

# auto_error=False: a missing header becomes our own 401 {"message": ...}.
# It also adds the "Authorize" button to the interactive docs (/docs).
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Token returned by `POST /admin/login`, sent as `Authorization: Bearer <token>`",
)

def require_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> AuthDTO:
    """Validates the admin token; the route only runs when it is valid."""
    return admin_services.authenticate(credentials.credentials if credentials else None)

# use as a parameter type: `def route(claims: AdminClaims): ...`
AdminClaims = Annotated[AuthDTO, Depends(require_admin)]
