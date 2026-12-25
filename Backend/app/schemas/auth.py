from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserRead


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleRequest(BaseModel):
    credential: str = Field(min_length=1, max_length=4096)
    password: str | None = Field(default=None, min_length=1, max_length=128)  # only to connect an existing account


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
