from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...database import get_db
from ...deps import get_current_admin
from ...models import Feedback, Order, Product, User
from ...schemas import (
    AdminOrderItemOut,
    AdminOrderOut,
    DashboardResponse,
    DashboardStats,
    TimeSeriesPoint,
)

router = APIRouter()


PAID_STATUSES = ("paid", "preparing", "out_for_delivery", "delivered")


async def _build_stats(db: AsyncSession) -> DashboardStats:
    total_users = (await db.execute(select(func.count(User.id)))).scalar_one() or 0
    total_orders = (await db.execute(select(func.count(Order.id)))).scalar_one() or 0
    total_products = (await db.execute(select(func.count(Product.id)))).scalar_one() or 0

    revenue = (
        await db.execute(
            select(func.coalesce(func.sum(Order.total), 0)).where(Order.status.in_(PAID_STATUSES))
        )
    ).scalar_one() or 0

    pending = (
        await db.execute(select(func.count(Order.id)).where(Order.status == "pending"))
    ).scalar_one() or 0
    paid = (
        await db.execute(select(func.count(Order.id)).where(Order.status == "paid"))
    ).scalar_one() or 0
    delivered = (
        await db.execute(select(func.count(Order.id)).where(Order.status == "delivered"))
    ).scalar_one() or 0

    paid_orders_count = (
        await db.execute(select(func.count(Order.id)).where(Order.status.in_(PAID_STATUSES)))
    ).scalar_one() or 0
    avg_value = (Decimal(revenue) / paid_orders_count) if paid_orders_count else Decimal("0.00")

    fb_count = (await db.execute(select(func.count(Feedback.id)))).scalar_one() or 0
    avg_rating_raw = (
        await db.execute(select(func.coalesce(func.avg(Feedback.rating), 0.0)))
    ).scalar_one() or 0.0

    return DashboardStats(
        total_users=total_users,
        total_orders=total_orders,
        total_products=total_products,
        total_revenue=Decimal(revenue),
        pending_orders=pending,
        paid_orders=paid,
        delivered_orders=delivered,
        avg_order_value=avg_value.quantize(Decimal("0.01")),
        feedback_count=fb_count,
        avg_rating=round(float(avg_rating_raw), 2),
    )


async def _build_series(db: AsyncSession, days: int = 7) -> List[TimeSeriesPoint]:
    start = datetime.utcnow().date() - timedelta(days=days - 1)
    stmt = (
        select(
            func.date(Order.created_at).label("d"),
            func.count(Order.id),
            func.coalesce(func.sum(Order.total), 0),
        )
        .where(Order.created_at >= start, Order.status.in_(PAID_STATUSES))
        .group_by("d")
        .order_by("d")
    )
    res = await db.execute(stmt)
    by_day = {str(row[0]): (row[1], Decimal(row[2])) for row in res.all()}

    out: List[TimeSeriesPoint] = []
    for i in range(days):
        d = start + timedelta(days=i)
        key = str(d)
        c, r = by_day.get(key, (0, Decimal("0.00")))
        out.append(TimeSeriesPoint(date=key, orders=c, revenue=r))
    return out


@router.get("/", response_model=DashboardResponse)
async def admin_dashboard(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> DashboardResponse:
    stats = await _build_stats(db)

    # Recent 8 orders
    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.user))
        .order_by(Order.created_at.desc())
        .limit(8)
    )
    result = await db.execute(stmt)
    orders = list(result.scalars().unique().all())

    product_ids = {item.product_id for o in orders for item in o.items}
    product_map: dict = {}
    if product_ids:
        pres = await db.execute(select(Product).where(Product.id.in_(product_ids)))
        for p in pres.scalars().all():
            product_map[p.id] = p.name

    recent = [
        AdminOrderOut(
            id=o.id,
            user_id=o.user_id,
            user_name=o.user.name if o.user else None,
            user_email=o.user.email if o.user else None,
            status=o.status,
            total=o.total,
            delivery_address=o.delivery_address,
            created_at=o.created_at,
            items=[
                AdminOrderItemOut(
                    product_id=i.product_id,
                    product_name=product_map.get(i.product_id),
                    quantity=i.quantity,
                    unit_price=i.unit_price,
                )
                for i in o.items
            ],
        )
        for o in orders
    ]

    series = await _build_series(db, 7)
    return DashboardResponse(stats=stats, recent_orders=recent, sales_last_7_days=series)
