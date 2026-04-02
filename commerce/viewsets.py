import csv
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncDay, TruncMonth
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import VendorApprovalStatus, VendorProfile
from catalog.models import Product, ProductStatus
from catalog.permissions import IsApprovedVendor, IsPlatformAdmin

from .models import Cart, CartItem, Order, OrderLine, OrderStatus, VendorSaleNotification
from .serializers import CartItemWriteSerializer, CartSerializer


def _vendor_analytics_data(vendor):
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)
    year_ago = now - timedelta(days=365)

    base = OrderLine.objects.filter(
        vendor=vendor,
        order__status=OrderStatus.PAID,
    )

    def bucket(qs, trunc, start):
        return list(
            qs.filter(order__paid_at__gte=start)
            .annotate(b=trunc("order__paid_at"))
            .values("b")
            .annotate(revenue=Sum("line_total"), units=Sum("quantity"))
            .order_by("b")
        )

    weekly = bucket(base, TruncDay, week_ago)
    monthly = bucket(base, TruncDay, month_ago)
    yearly = bucket(base, TruncMonth, year_ago)

    totals = base.filter(order__paid_at__gte=year_ago).aggregate(
        revenue=Sum("line_total"),
        units=Sum("quantity"),
        orders=Count("order_id", distinct=True),
    )
    revenue = totals["revenue"] or Decimal("0")
    units = totals["units"] or 0
    order_count = totals["orders"] or 0
    aov = (revenue / order_count) if order_count else Decimal("0")

    return {
        "weekly": weekly,
        "monthly": monthly,
        "yearly": yearly,
        "metrics": {
            "total_revenue": str(revenue),
            "units_sold": units,
            "order_count": order_count,
            "average_order_value": str(aov.quantize(Decimal("0.01"))),
        },
    }


class CartViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    queryset = Cart.objects.all()

    def list(self, request):
        cart, _ = Cart.objects.prefetch_related(
            "items__product"
        ).get_or_create(user=request.user)
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def add(self, request):
        ser = CartItemWriteSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        cart, _ = Cart.objects.get_or_create(user=request.user)
        pid = ser.validated_data["product_id"]
        qty = ser.validated_data["quantity"]
        item, created = CartItem.objects.get_or_create(
            cart=cart,
            product_id=pid,
            defaults={"quantity": qty},
        )
        if not created:
            item.quantity += qty
            item.save(update_fields=["quantity"])
        cart = Cart.objects.prefetch_related("items__product").get(pk=cart.pk)
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def set_quantity(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        pid = request.data.get("product_id")
        qty = int(request.data.get("quantity", 1))
        if qty < 1:
            CartItem.objects.filter(cart=cart, product_id=pid).delete()
        else:
            CartItem.objects.filter(cart=cart, product_id=pid).update(quantity=qty)
        cart = Cart.objects.prefetch_related("items__product").get(pk=cart.pk)
        return Response(CartSerializer(cart).data)

    @action(detail=False, methods=["post"])
    def remove(self, request):
        cart, _ = Cart.objects.prefetch_related("items__product").get_or_create(
            user=request.user
        )
        pid = request.data.get("product_id")
        CartItem.objects.filter(cart=cart, product_id=pid).delete()
        cart = Cart.objects.prefetch_related("items__product").get(pk=cart.pk)
        return Response(CartSerializer(cart).data)


class VendorAnalyticsViewSet(viewsets.ViewSet):
    permission_classes = [IsApprovedVendor]
    queryset = Order.objects.none()

    def list(self, request):
        return Response(_vendor_analytics_data(request.user))

    @action(detail=False, methods=["get"])
    def export_csv(self, request):
        data = _vendor_analytics_data(request.user)
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="analytics.csv"'
        w = csv.writer(response)
        w.writerow(["period", "bucket", "revenue", "units"])
        for row in data.get("weekly", []):
            w.writerow(["weekly", row.get("b"), row.get("revenue"), row.get("units")])
        for row in data.get("monthly", []):
            w.writerow(["monthly", row.get("b"), row.get("revenue"), row.get("units")])
        for row in data.get("yearly", []):
            w.writerow(["yearly", row.get("b"), row.get("revenue"), row.get("units")])
        m = data.get("metrics", {})
        w.writerow(["totals", "", m.get("total_revenue"), m.get("units_sold")])
        return response

    @action(detail=False, methods=["get"])
    def export_pdf(self, request):
        vendor = request.user
        data = _vendor_analytics_data(vendor)
        buf = HttpResponse(content_type="application/pdf")
        buf["Content-Disposition"] = 'attachment; filename="analytics.pdf"'
        p = canvas.Canvas(buf, pagesize=letter)
        y = 750
        p.drawString(50, y, f"Sales analytics — {vendor.username}")
        y -= 30
        m = data.get("metrics", {})
        p.drawString(50, y, f"Total revenue: {m.get('total_revenue', '0')}")
        y -= 20
        p.drawString(50, y, f"Units sold: {m.get('units_sold', 0)}")
        y -= 20
        p.drawString(50, y, f"Avg order value: {m.get('average_order_value', '0')}")
        p.showPage()
        p.save()
        return buf


class VendorNotificationViewSet(viewsets.ViewSet):
    permission_classes = [IsApprovedVendor]
    queryset = VendorSaleNotification.objects.none()

    def list(self, request):
        since = request.query_params.get("since")
        qs = VendorSaleNotification.objects.filter(vendor=request.user).order_by("-id")[
            :50
        ]
        if since:
            try:
                qs = VendorSaleNotification.objects.filter(
                    vendor=request.user,
                    pk__gt=int(since),
                ).order_by("-id")[:50]
            except ValueError:
                pass
        return Response(
            [
                {
                    "id": n.id,
                    "product": n.product.title,
                    "amount": str(n.amount),
                    "quantity": n.quantity,
                    "created_at": n.created_at.isoformat(),
                }
                for n in qs
            ]
        )

    @action(detail=False, methods=["post"])
    def mark_read(self, request):
        VendorSaleNotification.objects.filter(
            vendor=request.user, read_at__isnull=True
        ).update(read_at=timezone.now())
        return Response({"ok": True})


class PlatformStatsViewSet(viewsets.ViewSet):
    permission_classes = [IsPlatformAdmin]
    queryset = Order.objects.none()

    def list(self, request):
        paid_orders = Order.objects.filter(status=OrderStatus.PAID)
        agg = paid_orders.aggregate(
            revenue=Sum("total"),
            count=Count("id"),
        )
        return Response(
            {
                "paid_orders": agg["count"] or 0,
                "gross_revenue": str(agg["revenue"] or Decimal("0")),
                "published_products": Product.objects.filter(
                    status=ProductStatus.PUBLISHED
                ).count(),
                "pending_vendor_approvals": VendorProfile.objects.filter(
                    approval_status=VendorApprovalStatus.PENDING
                ).count(),
            }
        )
