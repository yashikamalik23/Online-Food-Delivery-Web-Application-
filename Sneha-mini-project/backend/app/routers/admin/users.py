from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...deps import get_current_admin
from ...models import Order, User
from ...schemas import AdminUserOut, Page, UserStatusUpdate

router = APIRouter()


@router.get("/", response_model=Page[AdminUserOut])
async def admin_list_users(
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
) -> Page[AdminUserOut]:
    base = select(User)
    if search:
        like = f"%{search}%"
        base = base.where(or_(User.email.ilike(like), User.name.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()

    stmt = (
        base.order_by(User.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await db.execute(stmt)
    users = list(result.scalars().all())

    user_ids = [u.id for u in users]
    counts: dict = {}
    spent: dict = {}
    if user_ids:
        agg_stmt = (
            select(
                Order.user_id,
                func.count(Order.id),
                func.coalesce(func.sum(Order.total), 0),
            )
            .where(Order.user_id.in_(user_ids))
            .group_by(Order.user_id)
        )
        agg_res = await db.execute(agg_stmt)
        for uid, c, s in agg_res.all():
            counts[uid] = c
            spent[uid] = s

    items = [
        AdminUserOut(
            id=u.id,
            email=u.email,
            name=u.name,
            phone=u.phone,
            address=u.address,
            role=u.role,
            is_active=u.is_active,
            created_at=u.created_at,
            total_orders=counts.get(u.id, 0),
            total_spent=Decimal(spent.get(u.id, 0)),
        )
        for u in users
    ]
    pages = (total + per_page - 1) // per_page if per_page else 1
    return Page(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.patch("/{user_id}/status", response_model=AdminUserOut)
async def admin_set_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
) -> AdminUserOut:
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot change your own active status")
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = payload.is_active
    await db.commit()
    return AdminUserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        phone=user.phone,
        address=user.address,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
) -> None:
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete another admin")
    await db.delete(user)
    await db.commit()
    return None
