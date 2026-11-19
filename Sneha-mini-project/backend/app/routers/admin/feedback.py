from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...database import get_db
from ...deps import get_current_admin
from ...models import Feedback, User
from ...schemas import FeedbackOutWithUser, Page

router = APIRouter()


@router.get("/", response_model=Page[FeedbackOutWithUser])
async def admin_list_feedback(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> Page[FeedbackOutWithUser]:
    total = (await db.execute(select(func.count(Feedback.id)))).scalar_one()
    stmt = (
        select(Feedback, User)
        .join(User, User.id == Feedback.user_id)
        .order_by(Feedback.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await db.execute(stmt)
    rows = result.all()
    items = [
        FeedbackOutWithUser(
            id=fb.id,
            user_id=fb.user_id,
            order_id=fb.order_id,
            rating=fb.rating,
            subject=fb.subject,
            message=fb.message,
            created_at=fb.created_at,
            user_name=u.name,
            user_email=u.email,
        )
        for fb, u in rows
    ]
    pages = (total + per_page - 1) // per_page if per_page else 1
    return Page(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.delete("/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_feedback(
    feedback_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> None:
    fb = await db.get(Feedback, feedback_id)
    if not fb:
        raise HTTPException(status_code=404, detail="Feedback not found")
    await db.delete(fb)
    await db.commit()
    return None
