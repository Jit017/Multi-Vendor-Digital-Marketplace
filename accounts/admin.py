from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, VendorProfile


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (("Role", {"fields": ("role",)}),)
    list_display = ("username", "email", "role", "is_staff", "is_active")
    list_filter = ("role", "is_staff", "is_active")


@admin.register(VendorProfile)
class VendorProfileAdmin(admin.ModelAdmin):
    list_display = (
        "business_name",
        "user",
        "approval_status",
        "stripe_account_id",
        "created_at",
    )
    list_filter = ("approval_status",)
    list_editable = ("approval_status",)
    search_fields = ("business_name", "user__username", "user__email")
    raw_id_fields = ("user",)
