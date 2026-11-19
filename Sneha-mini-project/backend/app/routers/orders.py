from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..deps import get_current_user
from ..models import Order, OrderItem, Product, User
from ..schemas import CheckoutResponse, OrderCreate, OrderOut
from ..services import stripe as stripe_service

router = APIRouter()


@router.post("/checkout", response_model=CheckoutResponse, status_code=status.HTTP_201_CREATED)
async def create_order_and_checkout(
    payload: OrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CheckoutResponse:
    if not payload.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty",
        )

    # Fetch products and calculate total
    product_ids = [item.product_id for item in payload.items]
    result = await db.execute(select(Product).where(Product.id.in_(product_ids)))
    products = {p.id: p for p in result.scalars().all()}

    if len(products) != len(product_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more products not found",
        )

    total = Decimal("0.00")
    order_items: List[OrderItem] = []
    cart_line_items: List[dict] = []

    for item in payload.items:
        product = products[item.product_id]
        if not product.available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product {product.name} is not available",
            )
        line_total = Decimal(product.price) * item.quantity
        total += line_total
        order_items.append(
            OrderItem(
                product_id=product.id,
                quantity=item.quantity,
                unit_price=product.price,
            )
        )
        cart_line_items.append(
            {
                "name": product.name,
                "price": Decimal(product.price),
                "quantity": item.quantity,
            }
        )

    order = Order(
        user_id=current_user.id,
        status="pending",
        total=total,
        delivery_address=payload.delivery_address,
    )
    db.add(order)
    await db.flush()  # get order.id

    for oi in order_items:
        oi.order_id = order.id
        db.add(oi)

    line_items = stripe_service.build_line_items_from_cart(cart_line_items)
    session = stripe_service.create_checkout_session(order.id, line_items)

    order.stripe_session_id = session.id
    await db.commit()
    await db.refresh(order)

    return CheckoutResponse(checkout_url=session.url, order_id=order.id)


@router.get("/me", response_model=List[OrderOut])
async def list_my_orders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[OrderOut]:
    result = await db.execute(
        select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())
    )
    orders = result.scalars().unique().all()
    return orders


@router.get("/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderOut:
    result = await db.execute(select(Order).where(Order.id == order_id, Order.user_id == current_user.id))
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order

