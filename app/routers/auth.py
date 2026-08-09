from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.config import settings
from app.core.security import (
    Db,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.schemas import Message, RefreshRequest, TokenPair, UserCreate, UserLogin, UserOut

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account",
    description="Passwords are hashed with **bcrypt** before they touch the database. "
    "Duplicate emails are rejected with a 409.",
    responses={409: {"model": Message, "description": "Email already registered"}},
)
def register(payload: UserCreate, db: Db) -> User:
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenPair,
    summary="Log in and get tokens",
    description="Returns a short-lived **access token** and a longer-lived **refresh token**. "
    "Wrong email and wrong password give the identical error, so accounts can't be enumerated.",
    responses={401: {"model": Message, "description": "Incorrect email or password"}},
)
def login(payload: UserLogin, db: Db) -> TokenPair:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return TokenPair(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Trade a refresh token for a new access token",
    description="Keeps users logged in without storing their password anywhere on the client.",
    responses={401: {"model": Message, "description": "Invalid or expired refresh token"}},
)
def refresh(payload: RefreshRequest, db: Db) -> TokenPair:
    user_id = decode_token(payload.refresh_token, expected="refresh")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")
    return TokenPair(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
