from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.core.security import CurrentUser, Db
from app.models import Order, OrderStatus, Role
from app.schemas import Message, OrderCreate, OrderOut, OrderUpdate, Page

router = APIRouter(prefix="/orders", tags=["Orders"])

NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")


def _get_owned(order_id: str, user, db) -> Order:
    """Admins see everything; everyone else only their own rows.

    A row that isn't yours returns 404, not 403, so nobody can discover which
    ids exist by watching the status code.
    """
    order = db.get(Order, order_id)
    if order is None:
        raise NOT_FOUND
    if user.role is not Role.admin and order.user_id != user.id:
        raise NOT_FOUND
    return order


@router.post(
    "",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an order",
    description="The owner is taken from your token. You cannot create an order in someone else's name.",
)
def create_order(payload: OrderCreate, user: CurrentUser, db: Db) -> Order:
    order = Order(user_id=user.id, **payload.model_dump())
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.get(
    "",
    response_model=Page,
    summary="List orders",
    description="Paginated and filterable. Regular users see only their own orders; admins see all of them.",
)
def list_orders(
    user: CurrentUser,
    db: Db,
    status_filter: OrderStatus | None = Query(None, alias="status", description="Filter by order status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Page:
    stmt = select(Order)
    if user.role is not Role.admin:
        stmt = stmt.where(Order.user_id == user.id)
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset)).all()
    return Page(items=[OrderOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.get(
    "/{order_id}",
    response_model=OrderOut,
    summary="Get one order",
    description="Returns **404** if the order isn't yours, so ids can't be probed.",
    responses={404: {"model": Message, "description": "Order not found"}},
)
def get_order(order_id: str, user: CurrentUser, db: Db) -> Order:
    return _get_owned(order_id, user, db)


@router.put(
    "/{order_id}",
    response_model=OrderOut,
    summary="Update an order",
    description="Partial update: send only the fields you want to change.",
    responses={404: {"model": Message, "description": "Order not found"}},
)
def update_order(order_id: str, payload: OrderUpdate, user: CurrentUser, db: Db) -> Order:
    order = _get_owned(order_id, user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(order, field, value)
    db.commit()
    db.refresh(order)
    return order


@router.delete(
    "/{order_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an order",
    description="Returns 204 with an empty body, which is what REST clients expect.",
    responses={404: {"model": Message, "description": "Order not found"}},
)
def delete_order(order_id: str, user: CurrentUser, db: Db) -> None:
    db.delete(_get_owned(order_id, user, db))
    db.commit()
