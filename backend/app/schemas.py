from __future__ import annotations

import enum
import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from app.models import MembershipRole


class SignUpRequest(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    firm_name: str | None = Field(default=None, min_length=1, max_length=160)
    invitation_token: str | None = Field(default=None, min_length=20, max_length=200)

    @model_validator(mode="after")
    def require_firm_name_for_new_practice(self) -> SignUpRequest:
        if self.invitation_token is None and self.firm_name is None:
            raise ValueError("firm_name is required when signing up without an invite")
        return self

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()

    @field_validator("display_name", "firm_name")
    @classmethod
    def trim_names(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("name must not be blank")
        return trimmed


class LoginRequest(BaseModel):
    email: EmailStr
    password: SecretStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    display_name: str


class FirmRead(BaseModel):
    id: uuid.UUID
    name: str
    role: MembershipRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
    firms: list[FirmRead]


class ClientWorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        return value.strip()


class ClientWorkspaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    firm_id: uuid.UUID
    name: str
    created_at: datetime


class AssignmentCreate(BaseModel):
    user_id: uuid.UUID


class InvitationRole(str, enum.Enum):
    ADMIN = "admin"
    ACCOUNTANT = "accountant"
    CLIENT = "client"


class InvitationCreate(BaseModel):
    email: EmailStr
    role: InvitationRole

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()


class InvitationAccept(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class InvitationRead(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: InvitationRole
    invitation_token: str
    expires_at: datetime
