from decimal import Decimal
from typing import List

import stripe

from ..config import get_settings


def get_stripe_client() -> stripe:
    settings = get_settings()
    stripe.api_key = settings.stripe_secret_key
    return stripe


def create_checkout_session(
    order_id: int,
    line_items: List[dict],
) -> stripe.checkout.Session:
    settings = get_settings()
    stripe_client = get_stripe_client()

    base = str(settings.frontend_url).rstrip("/")
    session = stripe_client.checkout.Session.create(
        payment_method_types=["card"],
        mode="payment",
        line_items=line_items,
        success_url=f"{base}/order-success?order_id={order_id}&session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{base}/cart",
    )
    return session


def build_line_items_from_cart(cart_items: List[dict]) -> List[dict]:
    """
    cart_items: [{\"name\": str, \"price\": Decimal, \"quantity\": int}]
    Stripe expects amount in cents as int.
    """

    line_items: List[dict] = []
    for item in cart_items:
        price: Decimal = item["price"]
        quantity: int = item["quantity"]
        line_items.append(
            {
                "price_data": {
                    "currency": "inr",
                    "product_data": {"name": item["name"]},
                    "unit_amount": int(price * 100),
                },
                "quantity": quantity,
            }
        )
    return line_items

