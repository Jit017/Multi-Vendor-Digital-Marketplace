from django.conf import settings


def cart_count(request):
    if not request.user.is_authenticated:
        n = 0
    else:
        from .models import Cart

        try:
            cart = Cart.objects.get(user=request.user)
            n = sum(item.quantity for item in cart.items.all())
        except Cart.DoesNotExist:
            n = 0
    return {
        "cart_item_count": n,
        "STRIPE_PUBLISHABLE_KEY": settings.STRIPE_PUBLISHABLE_KEY,
        "STRIPE_LIVE_MODE": settings.STRIPE_LIVE_MODE,
    }
