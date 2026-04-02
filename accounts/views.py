import stripe
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import CustomerRegisterForm, VendorRegisterForm, save_vendor
from .models import VendorProfile


def register_customer(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        form = CustomerRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created.")
            return redirect("home")
    else:
        form = CustomerRegisterForm()
    return render(request, "accounts/register_customer.html", {"form": form})


def register_vendor(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        form = VendorRegisterForm(request.POST)
        if form.is_valid():
            if not settings.STRIPE_SECRET_KEY:
                messages.error(
                    request,
                    "Stripe is not configured. Set STRIPE_TEST_SECRET_KEY.",
                )
                return render(request, "accounts/register_vendor.html", {"form": form})
            user, vp = save_vendor(form)
            stripe.api_key = settings.STRIPE_SECRET_KEY
            account = stripe.Account.create(
                type="express",
                country="US",
                email=user.email or None,
                capabilities={
                    "card_payments": {"requested": True},
                    "transfers": {"requested": True},
                },
                business_type="individual",
                metadata={"user_id": str(user.id)},
            )
            vp.stripe_account_id = account.id
            vp.save(update_fields=["stripe_account_id"])
            login(request, user)
            refresh = request.build_absolute_uri(reverse("vendor_connect_refresh"))
            ret = request.build_absolute_uri(reverse("vendor_connect_return"))
            link = stripe.AccountLink.create(
                account=account.id,
                refresh_url=refresh,
                return_url=ret,
                type="account_onboarding",
            )
            return redirect(link.url)
    else:
        form = VendorRegisterForm()
    return render(request, "accounts/register_vendor.html", {"form": form})


def vendor_connect_return(request):
    messages.info(
        request,
        "Stripe onboarding submitted. An administrator must approve your vendor account before you can sell.",
    )
    return redirect("vendor_dashboard")


def vendor_connect_refresh(request):
    if not request.user.is_authenticated:
        return redirect("login")
    try:
        vp = request.user.vendor_profile
    except VendorProfile.DoesNotExist:
        return redirect("home")
    if not settings.STRIPE_SECRET_KEY or not vp.stripe_account_id:
        return redirect("vendor_dashboard")
    stripe.api_key = settings.STRIPE_SECRET_KEY
    refresh = request.build_absolute_uri(reverse("vendor_connect_refresh"))
    ret = request.build_absolute_uri(reverse("vendor_connect_return"))
    link = stripe.AccountLink.create(
        account=vp.stripe_account_id,
        refresh_url=refresh,
        return_url=ret,
        type="account_onboarding",
    )
    return redirect(link.url)


class MarketplaceLoginView(LoginView):
    template_name = "accounts/login.html"


class MarketplaceLogoutView(LogoutView):
    next_page = "/"
