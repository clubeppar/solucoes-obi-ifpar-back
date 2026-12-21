from pydantic import BaseModel, Field

class LoginDTO(BaseModel):
    """Credentials of the admin, defined by ADMIN_USERNAME and ADMIN_PASSWORD in the .env"""

    username: str = Field(examples=["admin"])
    password: str = Field(examples=["********"])
