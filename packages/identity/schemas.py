from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from packages.identity.models import MemberRole


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    id: UUID
    email: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class OrgCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")


class OrgRead(BaseModel):
    id: UUID
    name: str
    slug: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MemberInvite(BaseModel):
    email: EmailStr
    role: MemberRole = MemberRole.analyst


class MemberRead(BaseModel):
    id: UUID
    user_id: UUID
    org_id: UUID
    role: MemberRole
    email: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
