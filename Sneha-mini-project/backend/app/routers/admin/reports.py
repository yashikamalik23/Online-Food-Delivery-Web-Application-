from datetime import datetime, timedelta
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...deps import get_current_admin
from ...models import Category, Order, OrderItem, Product, User
from ...schemas import (
    CategorySalesPoint,
    SalesReportResponse,
    TimeSeriesPoint,
    TopProductPoint,
)
from .dashboard import _build_stats

router = APIRouter()


PAID_STATUSES = ("paid", "preparing", "out_for_delivery", "delivered")


def _range_to_days(range_key: str) -> int:
    mapping = {"weekly": 7, "monthly": 30, "yearly": 365, "daily": 1}
    if range_key not in mapping:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid range. Allowed: {', '.join(mapping.keys())}",
        )
    return mapping[range_key]


@router.get("/sales", response_model=SalesReportResponse)
async def sales_report(
    range: str = Query("weekly"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> SalesReportResponse:
    days = _range_to_days(range)
    start = datetime.utcnow().date() - timedelta(days=days - 1)

    # Time series
    bucket_label = "d"
    stmt = (
        select(
            func.date(Order.created_at).label(bucket_label),
            func.count(Order.id),
            func.coalesce(func.sum(Order.total), 0),
        )
        .where(Order.created_at >= start, Order.status.in_(PAID_STATUSES))
        .group_by(bucket_label)
        .order_by(bucket_label)
    )
    res = await db.execute(stmt)
    by_day = {str(row[0]): (row[1], Decimal(row[2])) for row in res.all()}

    series: List[TimeSeriesPoint] = []
    for i in range(days):
        d = start + timedelta(days=i)
        key = str(d)
        c, r = by_day.get(key, (0, Decimal("0.00")))
        series.append(TimeSeriesPoint(date=key, orders=c, revenue=r))

    # By category
    cat_stmt = (
        select(
            Category.name,
            func.count(OrderItem.id),
            func.coalesce(func.sum(OrderItem.unit_price * OrderItem.quantity), 0),
        )
        .join(Product, Product.id == OrderItem.product_id)
        .join(Category, Category.id == Product.category_id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.created_at >= start, Order.status.in_(PAID_STATUSES))
        .group_by(Category.name)
        .order_by(func.coalesce(func.sum(OrderItem.unit_price * OrderItem.quantity), 0).desc())
    )
    cat_res = await db.execute(cat_stmt)
    by_category = [
        CategorySalesPoint(category=name, orders=c, revenue=Decimal(r))
        for (name, c, r) in cat_res.all()
    ]

    # Top products
    top_stmt = (
        select(
            Product.id,
            Product.name,
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(func.sum(OrderItem.unit_price * OrderItem.quantity), 0),
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.created_at >= start, Order.status.in_(PAID_STATUSES))
        .group_by(Product.id, Product.name)
        .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc())
        .limit(8)
    )
    top_res = await db.execute(top_stmt)
    top_products = [
        TopProductPoint(product_id=pid, name=n, qty_sold=q, revenue=Decimal(r))
        for (pid, n, q, r) in top_res.all()
    ]

    summary = await _build_stats(db)

    return SalesReportResponse(
        range=range,
        series=series,
        by_category=by_category,
        top_products=top_products,
        summary=summary,
    )
