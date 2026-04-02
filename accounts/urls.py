from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register_customer, name="register"),
    path("register/vendor/", views.register_vendor, name="register_vendor"),
    path("login/", views.MarketplaceLoginView.as_view(), name="login"),
    path("logout/", views.MarketplaceLogoutView.as_view(), name="logout"),
    path("vendor/connect/return/", views.vendor_connect_return, name="vendor_connect_return"),
    path("vendor/connect/refresh/", views.vendor_connect_refresh, name="vendor_connect_refresh"),
]
