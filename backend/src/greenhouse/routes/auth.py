"""Login endpoint issuing JWT access tokens."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from greenhouse import auth as auth_module
from greenhouse.config import Settings
from greenhouse.deps import get_current_user_model, get_db, get_settings, rate_limit_login
from greenhouse.models import User
from greenhouse.schemas import LoginIn, RegisterIn, RegisterOut, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=RegisterOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit_login)])
async def register(
    payload: RegisterIn,
    db: Session = Depends(get_db),
) -> RegisterOut:
    """Public registration for new users with least-privilege (viewer) access."""
    # Check if username is taken
    existing_username = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if existing_username is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # Check if email is taken (if email provided)
    if payload.email:
        existing_email = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
        if existing_email is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email address already registered",
            )

    # Unconditionally enforce least-privilege 'viewer' role and provision unique device API key
    import secrets

    new_user = User(
        username=payload.username,
        password_hash=auth_module.hash_password(payload.password),
        role="viewer",
        full_name=payload.full_name,
        email=payload.email,
        api_key=secrets.token_hex(16),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return RegisterOut.model_validate(new_user)


@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit_login)])
async def login(
    payload: LoginIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenOut:
    """Exchange a username/password for a short-lived JWT access token."""
    user = db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none()
    if user is None or not auth_module.verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = auth_module.create_access_token(
        username=user.username,
        role=user.role,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.jwt_expire_minutes,
    )
    return TokenOut(access_token=token, role=user.role, username=user.username, api_key=user.api_key)


@router.get("/me", response_model=UserOut)
async def get_me(
    current_user: User = Depends(get_current_user_model),
) -> UserOut:
    """Return profile and personal device pairing key for the authenticated user."""
    return UserOut.model_validate(current_user)


@router.post("/rotate-key", response_model=UserOut)
async def rotate_device_key(
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> UserOut:
    """Generate a fresh 32-character hexadecimal device API key, invalidating the previous key."""
    import secrets

    current_user.api_key = secrets.token_hex(16)
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)

