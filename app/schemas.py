from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import OrderStatus, Role

# --------------------------------------------------------------------------- auth


class UserCreate(BaseModel):
    email: EmailStr = Field(description="Must be unique. Checked against the database.")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128, description="Hashed with bcrypt before storage.")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"email": "sara@example.com", "full_name": "Sara Ahmed", "password": "correct-horse-9"}
        }
    )


class UserLogin(BaseModel):
    email: EmailStr
    password: str

    model_config = ConfigDict(
        json_schema_extra={"example": {"email": "sara@example.com", "password": "correct-horse-9"}}
    )


class UserOut(BaseModel):
    """Note what is missing: the password hash never leaves the server."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the access token expires.")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
                "expires_in": 1800,
            }
        }
    )


class RefreshRequest(BaseModel):
    refresh_token: str


# --------------------------------------------------------------------------- orders


class OrderCreate(BaseModel):
    item_name: str = Field(min_length=1, max_length=200)
    quantity: int = Field(gt=0, le=1000, description="Must be at least 1. A negative quantity is rejected with 422.")
    total: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

    model_config = ConfigDict(
        json_schema_extra={"example": {"item_name": "Mechanical keyboard", "quantity": 2, "total": "249.98"}}
    )


class OrderUpdate(BaseModel):
    item_name: str | None = Field(default=None, min_length=1, max_length=200)
    quantity: int | None = Field(default=None, gt=0, le=1000)
    total: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    status: OrderStatus | None = None


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    item_name: str
    quantity: int
    total: Decimal
    status: OrderStatus
    created_at: datetime


class Page(BaseModel):
    """Every list endpoint is paginated. No endpoint can return your whole table."""

    items: list[OrderOut]
    total: int
    limit: int
    offset: int


class Message(BaseModel):
    detail: str
