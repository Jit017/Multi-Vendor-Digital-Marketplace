from collections import defaultdict
from decimal import Decimal

import stripe
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import VendorProfile
from catalog.models import Product
from commerce.models import Cart, Order, OrderStatus, Purchase, VendorSaleNotification

stripe.api_key = settings.STRIPE_SECRET_KEY


def create_checkout_session(order: Order, success_url: str, cancel_url: str):
    line_items = []
    for line in order.lines.select_related("product"):
        line_items.append(
            {
                "price_data": {
                    "currency": "usd",
                    "unit_amount": int(
                        (line.unit_price * Decimal("100")).quantize(Decimal("1"))
                    ),
                    "product_data": {"name": line.product.title[:120]},
                },
                "quantity": line.quantity,
            }
        )
    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=order.user.email or None,
        line_items=line_items,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={"order_id": str(order.id)},
    )
    order.stripe_checkout_session_id = session.id
    order.save(update_fields=["stripe_checkout_session_id"])
    return session


def _vendor_share_cents(line_total: Decimal, fee_percent: float) -> int:
    share = line_total * (Decimal("100") - Decimal(str(fee_percent))) / Decimal("100")
    return int((share * Decimal("100")).quantize(Decimal("1")))


def fulfill_checkout_session(session_id: str) -> bool:
    session = stripe.checkout.Session.retrieve(
        session_id,
        expand=["payment_intent.latest_charge"],
    )
    order_id = session.metadata.get("order_id")
    if not order_id:
        return False
    try:
        order = Order.objects.prefetch_related(
            "lines__product", "lines__vendor"
        ).get(id=int(order_id))
    except (Order.DoesNotExist, ValueError):
        return False
    if order.status == OrderStatus.PAID:
        return True

    pi = session.payment_intent
    if isinstance(pi, str):
        pi = stripe.PaymentIntent.retrieve(pi, expand=["latest_charge"])
    if not pi:
        return False
    charge_id = ""
    if getattr(pi, "latest_charge", None):
        ch = pi.latest_charge
        charge_id = ch if isinstance(ch, str) else ch.id

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status == OrderStatus.PAID:
            return True
        order.status = OrderStatus.PAID
        order.stripe_payment_intent_id = pi.id if pi else ""
        order.stripe_charge_id = charge_id
        order.paid_at = timezone.now()
        order.save(
            update_fields=[
                "status",
                "stripe_payment_intent_id",
                "stripe_charge_id",
                "paid_at",
            ]
        )

        for line in order.lines.all():
            Purchase.objects.get_or_create(
                user=order.user,
                product=line.product,
                order=order,
                defaults={"is_active": True},
            )
            Product.objects.filter(pk=line.product_id).update(
                sales_count=F("sales_count") + line.quantity
            )
            vendor_share = line.line_total * (
                Decimal("100") - Decimal(str(settings.PLATFORM_FEE_PERCENT))
            ) / Decimal("100")
            VendorSaleNotification.objects.create(
                vendor=line.vendor,
                order=order,
                product=line.product,
                quantity=line.quantity,
                amount=vendor_share,
            )

        Cart.objects.filter(user=order.user).delete()

    if charge_id:
        by_vendor: dict = defaultdict(Decimal)
        for line in order.lines.select_related("vendor"):
            by_vendor[line.vendor_id] += line.line_total

        for vid, gross in by_vendor.items():
            try:
                vp = VendorProfile.objects.get(user_id=vid)
            except VendorProfile.DoesNotExist:
                continue
            if not vp.stripe_account_id:
                continue
            amount_cents = _vendor_share_cents(gross, settings.PLATFORM_FEE_PERCENT)
            if amount_cents <= 0:
                continue
            try:
                stripe.Transfer.create(
                    amount=amount_cents,
                    currency="usd",
                    destination=vp.stripe_account_id,
                    source_transaction=charge_id,
                    metadata={"order_id": str(order.id)},
                )
            except stripe.error.StripeError:
                pass

    return True


def revoke_purchases_for_charge(charge_id: str) -> None:
    if not charge_id:
        return
    order = Order.objects.filter(stripe_charge_id=charge_id).first()
    if not order:
        ch = stripe.Charge.retrieve(charge_id)
        pi = ch.payment_intent
        if not pi:
            return
        pi_id = pi if isinstance(pi, str) else pi.id
        order = Order.objects.filter(stripe_payment_intent_id=pi_id).first()
    if not order:
        return
    order.status = OrderStatus.REFUNDED
    order.save(update_fields=["status"])
    Purchase.objects.filter(order=order).update(is_active=False)
