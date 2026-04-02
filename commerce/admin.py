from django.contrib import admin

from .models import Cart, CartItem, Dispute, Order, OrderLine, Purchase, VendorSaleNotification


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    raw_id_fields = ("product",)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    inlines = [CartItemInline]
    raw_id_fields = ("user",)


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    extra = 0
    raw_id_fields = ("product", "vendor")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "status", "total", "created_at", "paid_at")
    list_filter = ("status",)
    raw_id_fields = ("user",)
    inlines = [OrderLineInline]
    search_fields = ("stripe_checkout_session_id", "stripe_payment_intent_id")


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "order", "is_active", "created_at")
    list_filter = ("is_active",)
    raw_id_fields = ("user", "product", "order")


@admin.register(VendorSaleNotification)
class VendorSaleNotificationAdmin(admin.ModelAdmin):
    list_display = ("vendor", "product", "amount", "read_at", "created_at")
    list_filter = ("read_at",)
    raw_id_fields = ("vendor", "order", "product")


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ("order", "status", "opened_by", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("order", "opened_by")
