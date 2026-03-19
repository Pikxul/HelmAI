"""Authentication and authorization schemas."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field


class UserRole(str, Enum):
    """RBAC roles for HelmAI."""

    SUPER_ADMIN = "SUPER_ADMIN"
    POLICY_ADMIN = "POLICY_ADMIN"
    AUDITOR = "AUDITOR"
    VIEWER = "VIEWER"


class UserLogin(BaseModel):
    """Login request."""

    email: EmailStr
    password: str = Field(min_length=8)


class UserCreate(BaseModel):
    """User creation request."""

    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=100)
    role: UserRole = UserRole.VIEWER
    department: str | None = None


class UserResponse(BaseModel):
    """User profile response."""

    id: str
    email: str
    full_name: str
    role: UserRole
    department: str | None = None
    is_active: bool = True
    created_at: datetime
    last_login: datetime | None = None


class TokenPayload(BaseModel):
    """JWT token payload."""

    sub: str  # user ID
    email: str
    role: UserRole
    exp: datetime
    iat: datetime
    jti: str  # unique token ID


class TokenResponse(BaseModel):
    """Authentication token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
