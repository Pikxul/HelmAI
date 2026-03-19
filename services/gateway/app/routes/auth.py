"""Authentication routes — login, refresh, user management."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from shared.middleware.auth import (
    create_token_response,
    get_current_user,
    hash_password,
    require_role,
    verify_password,
)
from shared.schemas.auth import (
    TokenPayload,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserRole,
)

router = APIRouter()

# ─── In-memory user store (replace with Firestore in production) ───
_users: dict[str, Any] = {
    "admin-001": {
        "id": "admin-001",
        "email": "admin@helmai.io",
        "full_name": "HelmAI Admin",
        "role": UserRole.SUPER_ADMIN,
        "department": "Platform",
        "password_hash": hash_password("admin123456"),
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
        "last_login": None,
    }
}


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin) -> TokenResponse:
    """Authenticate and return JWT tokens."""
    user = None
    for u in _users.values():
        if u["email"] == payload.email:
            user = u
            break

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    user["last_login"] = datetime.now(timezone.utc)
    return create_token_response(user["id"], user["email"], user["role"])


@router.post(
    "/register",
    response_model=UserResponse,
    dependencies=[Depends(require_role(UserRole.SUPER_ADMIN))],
)
async def register_user(payload: UserCreate) -> UserResponse:
    """Register a new user (admin only)."""
    for u in _users.values():
        if u["email"] == payload.email:
            raise HTTPException(status_code=409, detail="Email already registered")

    user_id = str(uuid4())
    now = datetime.now(timezone.utc)
    _users[user_id] = {
        "id": user_id,
        "email": payload.email,
        "full_name": payload.full_name,
        "role": payload.role,
        "department": payload.department,
        "password_hash": hash_password(payload.password),
        "is_active": True,
        "created_at": now,
        "last_login": None,
    }

    return UserResponse(
        id=user_id,
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        department=payload.department,
        created_at=now,
    )


@router.get("/me", response_model=UserResponse)
async def get_profile(
    current_user: Annotated[TokenPayload, Depends(get_current_user)],
) -> UserResponse:
    """Get current user profile."""
    user = _users.get(current_user.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserResponse(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        role=user["role"],
        department=user.get("department"),
        is_active=user["is_active"],
        created_at=user["created_at"],
        last_login=user.get("last_login"),
    )
