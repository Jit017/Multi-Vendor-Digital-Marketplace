import secrets
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    VENDOR = "vendor", "Vendor"
    ADMIN = "admin", "Platform Admin"


class User(AbstractUser):
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        db_index=True,
    )

    def is_vendor(self) -> bool:
        return self.role == Role.VENDOR

    def is_platform_admin(self) -> bool:
        return self.role == Role.ADMIN or self.is_superuser

    def has_purchased(self, product_id) -> bool:
        from commerce.models import Purchase

        return Purchase.objects.filter(
            user=self,
            product_id=product_id,
            is_active=True,
        ).exists()

    def has_valid_download_token(self, product_id, token: str | None) -> bool:
        from commerce.models import Purchase

        if not token:
            return False
        try:
            token_uuid = uuid.UUID(str(token))
        except (ValueError, TypeError):
            return False
        return Purchase.objects.filter(
            user=self,
            product_id=product_id,
            is_active=True,
            download_token=token_uuid,
        ).exists()


class VendorApprovalStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class VendorProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="vendor_profile",
    )
    business_name = models.CharField(max_length=255)
    tax_id = models.CharField(max_length=64, blank=True)
    stripe_account_id = models.CharField(max_length=255, blank=True)
    approval_status = models.CharField(
        max_length=20,
        choices=VendorApprovalStatus.choices,
        default=VendorApprovalStatus.PENDING,
        db_index=True,
    )
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.business_name} ({self.user.username})"

    @property
    def can_sell(self) -> bool:
        return (
            self.approval_status == VendorApprovalStatus.APPROVED
            and bool(self.stripe_account_id)
        )
