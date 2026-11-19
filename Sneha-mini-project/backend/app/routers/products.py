from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..models import Category, Product
from ..schemas import CategoryOut, ProductOut

router = APIRouter()


@router.get("/categories", response_model=List[CategoryOut])
async def list_categories(db: AsyncSession = Depends(get_db)) -> List[CategoryOut]:
    result = await db.execute(select(Category).where(Category.is_active.is_(True)))
    return list(result.scalars().all())


@router.get("/", response_model=List[ProductOut])
async def list_products(
    category_id: Optional[int] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> List[ProductOut]:
    stmt = (
        select(Product)
        .options(selectinload(Product.category))
        .where(Product.available.is_(True))
    )
    if category_id is not None:
        stmt = stmt.where(Product.category_id == category_id)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(Product.name.ilike(like))
    result = await db.execute(stmt)
    return list(result.scalars().unique().all())


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)) -> ProductOut:
    stmt = select(Product).where(Product.id == product_id).options(selectinload(Product.category))
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product
