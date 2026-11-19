from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...database import get_db
from ...deps import get_current_admin
from ...models import Category, Product, User
from ...schemas import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    Page,
    ProductCreate,
    ProductOut,
    ProductUpdate,
)

router = APIRouter()


def _paginate(items, total, page, per_page):
    pages = (total + per_page - 1) // per_page if per_page else 1
    return Page(items=items, total=total, page=page, per_page=per_page, pages=pages)


# ---------- Products ----------


@router.get("/", response_model=Page[ProductOut])
async def admin_list_products(
    search: Optional[str] = Query(None),
    category_id: Optional[int] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> Page[ProductOut]:
    base = select(Product)
    if category_id is not None:
        base = base.where(Product.category_id == category_id)
    if search:
        like = f"%{search}%"
        base = base.where(or_(Product.name.ilike(like), Product.description.ilike(like)))

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one()

    stmt = (
        base.options(selectinload(Product.category))
        .order_by(Product.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    result = await db.execute(stmt)
    items = list(result.scalars().unique().all())
    return _paginate(items, total, page, per_page)


@router.post("/", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def admin_create_product(
    payload: ProductCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> ProductOut:
    cat = await db.get(Category, payload.category_id)
    if not cat:
        raise HTTPException(status_code=400, detail="Invalid category_id")
    product = Product(**payload.model_dump())
    db.add(product)
    await db.commit()
    stmt = select(Product).where(Product.id == product.id).options(selectinload(Product.category))
    res = await db.execute(stmt)
    return res.scalar_one()


@router.patch("/{product_id}", response_model=ProductOut)
async def admin_update_product(
    product_id: int,
    payload: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> ProductOut:
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data:
        cat = await db.get(Category, data["category_id"])
        if not cat:
            raise HTTPException(status_code=400, detail="Invalid category_id")
    for k, v in data.items():
        setattr(product, k, v)
    await db.commit()
    stmt = select(Product).where(Product.id == product.id).options(selectinload(Product.category))
    res = await db.execute(stmt)
    return res.scalar_one()


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> None:
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    await db.delete(product)
    await db.commit()
    return None


# ---------- Categories ----------


@router.get("/categories/", response_model=List[CategoryOut])
async def admin_list_categories(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> List[CategoryOut]:
    result = await db.execute(select(Category).order_by(Category.id.asc()))
    return list(result.scalars().all())


@router.post("/categories/", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def admin_create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> CategoryOut:
    existing = await db.execute(select(Category).where(Category.slug == payload.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Slug already exists")
    cat = Category(**payload.model_dump())
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return cat


@router.patch("/categories/{category_id}", response_model=CategoryOut)
async def admin_update_category(
    category_id: int,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> CategoryOut:
    cat = await db.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    await db.commit()
    await db.refresh(cat)
    return cat


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
) -> None:
    cat = await db.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    res = await db.execute(select(Product).where(Product.category_id == category_id).limit(1))
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Category has products; remove them first")
    await db.delete(cat)
    await db.commit()
    return None
