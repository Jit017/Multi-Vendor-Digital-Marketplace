from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.models import Role, VendorProfile

User = get_user_model()
from catalog.models import Product, ProductStatus

from .models import Cart, Order, Purchase
from .order_flow import create_order_from_cart
from .stripe_service import create_checkout_session, fulfill_checkout_session


def home(request):
    products = Product.objects.filter(status=ProductStatus.PUBLISHED).order_by(
        "-sales_count"
    )[:8]
    return render(request, "storefront/home.html", {"products": products})


def product_list(request):
    return render(request, "storefront/product_list.html")


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related("vendor", "category").prefetch_related("tags"),
        slug=slug,
        status=ProductStatus.PUBLISHED,
    )
    return render(request, "storefront/product_detail.html", {"product": product})


def vendor_storefront(request, vendor_id):
    vendor = get_object_or_404(User, pk=vendor_id, role=Role.VENDOR)
    products = Product.objects.filter(
        vendor=vendor,
        status=ProductStatus.PUBLISHED,
    )
    return render(
        request,
        "storefront/vendor_store.html",
        {"vendor": vendor, "products": products},
    )


@login_required
def cart_page(request):
    return render(request, "storefront/cart.html")


@login_required
def checkout_start(request):
    try:
        cart = Cart.objects.prefetch_related("items__product").get(user=request.user)
    except Cart.DoesNotExist:
        messages.warning(request, "Your cart is empty.")
        return redirect("cart")
    if not cart.items.exists():
        messages.warning(request, "Your cart is empty.")
        return redirect("cart")
    if not settings.STRIPE_SECRET_KEY:
        messages.error(request, "Payments are not configured.")
        return redirect("cart")
    try:
        order = create_order_from_cart(request.user)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("cart")
    success = request.build_absolute_uri(reverse("checkout_success"))
    success = success + "?session_id={CHECKOUT_SESSION_ID}"
    cancel = request.build_absolute_uri(reverse("cart"))
    session = create_checkout_session(order, success, cancel)
    return redirect(session.url, permanent=False)


@login_required
def checkout_success(request):
    sid = request.GET.get("session_id")
    if sid:
        fulfill_checkout_session(sid)
    messages.success(request, "Thank you! Your purchases are available in your library.")
    return redirect("purchases")


@login_required
def purchases(request):
    qs = (
        Purchase.objects.filter(user=request.user, is_active=True)
        .select_related("product")
        .order_by("-created_at")
    )
    return render(request, "storefront/purchases.html", {"purchases": qs})


@login_required
def payment_required(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    return render(
        request,
        "storefront/payment_required.html",
        {"product": product},
    )


@login_required
def download_product(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if not request.user.has_purchased(product_id):
        return redirect("payment_required", product_id=product_id)
    token = request.GET.get("token")
    if token and not request.user.has_valid_download_token(product_id, token):
        return HttpResponseForbidden("Invalid download link.")
    purchase = Purchase.objects.filter(
        user=request.user,
        product_id=product_id,
        is_active=True,
    ).first()
    if not purchase:
        return redirect("payment_required", product_id=product_id)
    if not product.digital_file:
        raise Http404()
    f = product.digital_file.open("rb")
    resp = FileResponse(
        f,
        as_attachment=True,
        filename=product.digital_file.name.rsplit("/", 1)[-1],
    )
    return resp


@login_required
def vendor_dashboard(request):
    if getattr(request.user, "role", None) != Role.VENDOR:
        messages.error(request, "Vendor access only.")
        return redirect("home")
    try:
        vp = request.user.vendor_profile
    except VendorProfile.DoesNotExist:
        return redirect("register_vendor")
    return render(
        request,
        "vendor/dashboard.html",
        {"vendor_profile": vp},
    )


@login_required
def vendor_products(request):
    if getattr(request.user, "role", None) != Role.VENDOR:
        return redirect("home")
    return render(request, "vendor/products.html")


@login_required
def vendor_analytics(request):
    if getattr(request.user, "role", None) != Role.VENDOR:
        return redirect("home")
    try:
        vp = request.user.vendor_profile
        if not vp.can_sell:
            messages.info(request, "Complete onboarding and wait for admin approval.")
    except VendorProfile.DoesNotExist:
        pass
    return render(request, "vendor/analytics.html")


@login_required
def admin_dashboard(request):
    if not request.user.is_platform_admin():
        return HttpResponseForbidden()
    return render(request, "admin_dashboard/stats.html")
