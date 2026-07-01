from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class SelfRegisterRole(str, Enum):
    """Roles a user is allowed to self-select at registration time.

    Admin accounts are intentionally excluded here to prevent privilege
    escalation via the public /auth/register endpoint. Admins are created via
    the admin-only user management endpoint or the bootstrap script.
    """

    SUPERVISOR = "supervisor"
    STUDENT = "student"


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: SelfRegisterRole = SelfRegisterRole.STUDENT


class UserCreateByAdmin(BaseModel):
    """Admin-only user creation, allows setting any role including admin."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: UserRole = UserRole.STUDENT
    is_active: bool = True


class UserSelfUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserAdminUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
