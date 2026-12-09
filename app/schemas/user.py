from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.user import UserRole


class UserCreate(BaseModel):
    """
    Shape of data required to register a new user.

    EmailStr automatically validates the email format -- garbage like
    "not-an-email" gets rejected with a 422 before it ever reaches your
    route logic. Field(min_length=8) similarly enforces a basic password
    rule without you writing manual if-checks.
    """
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserRoleUpdate(BaseModel):
    role: UserRole


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """
    Shape of data sent back to the client after registration/lookup.

    Notice hashed_password is NOT here -- this is the schema that
    guarantees password hashes never leak into an API response, even
    by accident, because Pydantic only serializes fields you explicitly
    list.
    """
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: int
    created_at: datetime

    class Config:
        # Lets Pydantic build this schema directly from a SQLAlchemy
        # model instance (e.g. UserResponse.model_validate(user_obj))
        # instead of requiring a plain dict.
        from_attributes = True


class Token(BaseModel):
    """Shape of the response returned from /login."""
    access_token: str
    token_type: str = "bearer"
