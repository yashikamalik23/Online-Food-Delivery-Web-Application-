from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Order, User
from ..services.stripe import get_stripe_client

router = APIRouter()


@router.get("/status/{order_id}")
async def get_payment_status(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return {"order_id": order.id, "status": order.status}


@router.post("/confirm/{order_id}")
async def confirm_payment(
    order_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Client-side confirmation after Stripe redirect. Looks up the Stripe session
    and flips order status to 'paid' if the session is paid. Used as a fallback
    when no webhook is configured.
    """
    result = await db.execute(
        select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.status != "pending":
        return {"order_id": order.id, "status": order.status}
    if not order.stripe_session_id:
        return {"order_id": order.id, "status": order.status}

    stripe = get_stripe_client()
    try:
        session = stripe.checkout.Session.retrieve(order.stripe_session_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Stripe lookup failed: {e}")
    if session.payment_status == "paid":
        order.status = "paid"
        await db.commit()
    return {"order_id": order.id, "status": order.status}


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(default=None, alias="stripe-signature"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Stripe webhook endpoint.
    Configure in Stripe Dashboard with event: checkout.session.completed
    Set STRIPE_WEBHOOK_SECRET in .env (signing secret from the webhook config).
    """
    settings = get_settings()
    stripe = get_stripe_client()
    payload = await request.body()

    if settings.stripe_webhook_secret:
        try:
            event = stripe.Webhook.construct_event(
                payload, stripe_signature, settings.stripe_webhook_secret
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid webhook: {e}")
    else:
        # No secret configured — parse insecurely (dev only)
        import json as _json
        event = _json.loads(payload)

    event_type = event["type"] if isinstance(event, dict) else event.type
    data_obj = (event["data"]["object"] if isinstance(event, dict) else event.data.object)

    if event_type == "checkout.session.completed":
        session_id = data_obj.get("id") if isinstance(data_obj, dict) else data_obj.id
        result = await db.execute(select(Order).where(Order.stripe_session_id == session_id))
        order = result.scalar_one_or_none()
        if order and order.status == "pending":
            order.status = "paid"
            await db.commit()
        return {"received": True, "updated_order": getattr(order, "id", None)}

    return {"received": True, "ignored_event": event_type}
