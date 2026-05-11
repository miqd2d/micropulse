from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy import delete as sql_delete

from app.database import get_db
from app.models.user import User
from app.core.security import hash_password, verify_password, create_access_token
from app.core.auth import get_current_active_user

import uuid
from datetime import datetime, timezone

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Register ──────────────────────────────────────────────────
@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: dict,
    db: AsyncSession = Depends(get_db),
):
    email     = payload.get("email", "").strip().lower()
    password  = payload.get("password", "")
    full_name = payload.get("full_name", "").strip()

    if not email or not password or not full_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="email, password, and full_name are required",
        )

    # Check duplicate email
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        id              = str(uuid.uuid4()),
        email           = email,
        hashed_password = hash_password(password),
        full_name       = full_name,
        is_active       = True,
        created_at      = datetime.now(timezone.utc),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(data={"sub": user.id})

    return {
        "access_token": access_token,
        "token_type":   "bearer",
        "user": {
            "id":        user.id,
            "email":     user.email,
            "full_name": user.full_name,
        },
    }


# ── Login ─────────────────────────────────────────────────────
@router.post("/login")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    email = form_data.username.strip().lower()   # OAuth2 form uses 'username'

    result = await db.execute(select(User).where(User.email == email))
    user   = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is deactivated",
        )

    access_token = create_access_token(data={"sub": user.id})

    return {
        "access_token": access_token,
        "token_type":   "bearer",
        "user": {
            "id":        user.id,
            "email":     user.email,
            "full_name": user.full_name,
        },
    }


# ── Get current user ──────────────────────────────────────────
@router.get("/me")
async def get_me(
    current_user: User = Depends(get_current_active_user),
):
    return {
        "id":         current_user.id,
        "email":      current_user.email,
        "full_name":  current_user.full_name,
        "is_active":  current_user.is_active,
        "created_at": current_user.created_at.isoformat(),
    }


# ── Update profile ────────────────────────────────────────────
@router.put("/me")
async def update_me(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if "full_name" in payload:
        current_user.full_name = payload["full_name"].strip()
    if "email" in payload:
        new_email = payload["email"].strip().lower()
        # Check not taken by another user
        existing = await db.execute(
            select(User).where(User.email == new_email, User.id != current_user.id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already in use",
            )
        current_user.email = new_email

    await db.commit()
    await db.refresh(current_user)

    return {
        "id":        current_user.id,
        "email":     current_user.email,
        "full_name": current_user.full_name,
    }


# ── Change password ───────────────────────────────────────────
@router.put("/change-password")
async def change_password(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    old_password = payload.get("old_password", "")
    new_password = payload.get("new_password", "")

    if not verify_password(old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    if len(new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New password must be at least 8 characters",
        )

    current_user.hashed_password = hash_password(new_password)
    await db.commit()

    return {"message": "Password updated successfully"}


# ── DELETE /auth/me Route ───────────────────────────────────────────
@router.delete("/me", status_code=status.HTTP_200_OK)
async def delete_account(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Permanently delete the current user and all their data (cascade)."""
    await db.delete(current_user)
    await db.commit()
    return {"message": "Account deleted successfully"}