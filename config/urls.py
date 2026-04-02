from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from catalog.viewsets import CategoryViewSet, ProductViewSet
from commerce import views_pages
from commerce.viewsets import (
    CartViewSet,
    PlatformStatsViewSet,
    VendorAnalyticsViewSet,
    VendorNotificationViewSet,
)
from commerce.webhooks import stripe_webhook

router = DefaultRouter()
router.register(r"products", ProductViewSet, basename="product")
router.register(r"categories", CategoryViewSet, basename="category")
router.register(r"cart", CartViewSet, basename="cart")
router.register(r"vendor/analytics", VendorAnalyticsViewSet, basename="vendor-analytics")
router.register(
    r"vendor/notifications", VendorNotificationViewSet, basename="vendor-notifications"
)
router.register(r"platform/stats", PlatformStatsViewSet, basename="platform-stats")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("api/", include(router.urls)),
    path("webhooks/stripe/", stripe_webhook, name="stripe_webhook"),
    path("", views_pages.home, name="home"),
    path("products/", views_pages.product_list, name="product_list"),
    path("products/<slug:slug>/", views_pages.product_detail, name="product_detail"),
    path("vendors/<int:vendor_id>/", views_pages.vendor_storefront, name="vendor_store"),
    path("cart/", views_pages.cart_page, name="cart"),
    path("checkout/", views_pages.checkout_start, name="checkout"),
    path("checkout/success/", views_pages.checkout_success, name="checkout_success"),
    path("purchases/", views_pages.purchases, name="purchases"),
    path(
        "download/<int:product_id>/",
        views_pages.download_product,
        name="download_product",
    ),
    path(
        "payment-required/<int:product_id>/",
        views_pages.payment_required,
        name="payment_required",
    ),
    path("vendor/", views_pages.vendor_dashboard, name="vendor_dashboard"),
    path("vendor/products/", views_pages.vendor_products, name="vendor_products"),
    path("vendor/analytics/", views_pages.vendor_analytics, name="vendor_analytics_page"),
    path("platform/", views_pages.admin_dashboard, name="admin_dashboard"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
