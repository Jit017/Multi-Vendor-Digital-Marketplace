from rest_framework import permissions

from accounts.models import Role, VendorProfile


class IsApprovedVendor(permissions.BasePermission):
    def has_permission(self, request, view):
        u = request.user
        if not u.is_authenticated or u.role != Role.VENDOR:
            return False
        try:
            return u.vendor_profile.can_sell
        except VendorProfile.DoesNotExist:
            return False


class IsPlatformAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.is_platform_admin()
        )


class IsVendorRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == Role.VENDOR
