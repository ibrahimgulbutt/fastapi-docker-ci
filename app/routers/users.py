from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.security import AdminUser, CurrentUser, Db, hash_password
from app.models import User
from app.schemas import UserOut

router = APIRouter(tags=["Users"])


@router.get(
    "/users/me",
    response_model=UserOut,
    summary="Get my profile",
    description="Reads the user id out of the JWT, so there is no `?user_id=` to tamper with.",
)
def read_me(user: CurrentUser) -> User:
    return user


@router.patch(
    "/users/me",
    response_model=UserOut,
    summary="Update my profile",
    description="Only the fields you send are changed. A new password is re-hashed, never stored raw.",
)
def update_me(
    user: CurrentUser,
    db: Db,
    full_name: str | None = None,
    password: str | None = None,
) -> User:
    if full_name is not None:
        user.full_name = full_name
    if password is not None:
        user.password_hash = hash_password(password)
    db.commit()
    db.refresh(user)
    return user


@router.get(
    "/users",
    response_model=list[UserOut],
    summary="List all users (admin only)",
    description="Guarded by `require_admin`. A normal user's token gets a 403 here.",
    responses={403: {"description": "Admin access required"}},
)
def list_users(
    _: AdminUser,
    db: Db,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)))
