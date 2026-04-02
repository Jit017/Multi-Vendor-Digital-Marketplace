from decimal import Decimal

from django.conf import settings

from accounts.models import VendorProfile

from .models import Cart, Order, OrderLine, OrderStatus


def validate_cart_for_checkout(cart) -> tuple[bool, str]:
    for item in cart.items.select_related("product__vendor"):
        try:
            vp = VendorProfile.objects.get(user_id=item.product.vendor_id)
        except VendorProfile.DoesNotExist:
            return False, f"Vendor unavailable for {item.product.title}"
        if not vp.can_sell:
            return False, f"Product unavailable: {item.product.title}"
    return True, ""


def create_order_from_cart(user):
    cart = Cart.objects.prefetch_related("items__product__vendor").get(user=user)
    if not cart.items.exists():
        return None
    ok, err = validate_cart_for_checkout(cart)
    if not ok:
        raise ValueError(err)
    subtotal = Decimal("0")
    for item in cart.items.all():
        subtotal += item.product.price * item.quantity
    tax_rate = Decimal(str(settings.DEFAULT_TAX_RATE))
    tax = (subtotal * tax_rate / Decimal("100")).quantize(Decimal("0.01"))
    total = subtotal + tax
    order = Order.objects.create(
        user=user,
        status=OrderStatus.PENDING_PAYMENT,
        subtotal=subtotal,
        tax=tax,
        total=total,
    )
    for item in cart.items.all():
        line_total = item.product.price * item.quantity
        OrderLine.objects.create(
            order=order,
            product=item.product,
            vendor=item.product.vendor,
            unit_price=item.product.price,
            quantity=item.quantity,
            line_total=line_total,
        )
    return order
