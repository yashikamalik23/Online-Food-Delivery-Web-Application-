from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...database import get_db
from ...deps import get_current_admin
from ...models import Order, Product, User
from ...models.order import OrderStatusEnum
from ...schemas import AdminOrderItemOut, AdminOrderOut, OrderStatusUpdate, Page

router = APIRouter()


def _serialize_order(order: Order, product_map: dict) -> AdminOrderOut:
    return AdminOrderOut(
        id=order.id,
        user_id=order.user_id,
        user_name=order.user.name if order.user else None,
        user_email=order.user.email if order.user else None,
        status=order.status,
        total=order.total,
        delivery_address=order.delivery_address,
        created_at=order.created_at,
        items=[
            AdminOrderItemOut(
                product_id=i.product_id,
                product_name=product_map.get(i.product_id),
                quantity=i.quantity,
                unit_price=i.unit_price,
            )
            for i in order.items
        ],
    )


async def _build_product_map(db: AsyncSession, orders: List[Order]) -> dict:
    product_ids = {item.product_id for o in orders for item in o.items}
    product_map: dict = {}
    if product_ids:
        pres = await db.execute(select(Product).where(Product.id.in_(product_ids)))
        for p in pres.scalars().all():
            product_map[p.id] = p.name
    return product_map


@router.get("/", response_model=Page[AdminOrderOut])
async def admin_list_orders(
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> Page[AdminOrderOut]:
    base = select(Order)
    if status_filter:
        base = base.where(Order.status == status_filter)

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()

    stmt = (
        base.options(selectinload(Order.items), selectinload(Order.user))
        .order_by(Order.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await db.execute(stmt)
    orders = list(result.scalars().unique().all())
    product_map = await _build_product_map(db, orders)
    items = [_serialize_order(o, product_map) for o in orders]
    pages = (total + per_page - 1) // per_page if per_page else 1
    return Page(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.get("/{order_id}", response_model=AdminOrderOut)
async def admin_get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> AdminOrderOut:
    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items), selectinload(Order.user))
    )
    result = await db.execute(stmt)
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    product_map = await _build_product_map(db, [order])
    return _serialize_order(order, product_map)


@router.patch("/{order_id}/status", response_model=AdminOrderOut)
async def admin_update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> AdminOrderOut:
    valid = {s.value for s in OrderStatusEnum}
    if payload.status not in valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Allowed: {', '.join(sorted(valid))}",
        )
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = payload.status
    await db.commit()

    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items), selectinload(Order.user))
    )
    result = await db.execute(stmt)
    order = result.scalar_one()
    product_map = await _build_product_map(db, [order])
    return _serialize_order(order, product_map)
