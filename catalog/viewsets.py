import csv
import io

from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.models import Role

from .models import Category, Product, ProductStatus, Tag
from .permissions import IsPlatformAdmin, IsVendorRole
from .serializers import (
    CategorySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ProductWriteSerializer,
    ReviewSerializer,
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


class ProductViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"

    def get_permissions(self):
        if self.action == "list" and self.request.query_params.get("mine") == "1":
            return [IsAuthenticated(), IsVendorRole()]
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("reviews",):
            if self.request.method == "GET":
                return [AllowAny()]
            return [IsAuthenticated()]
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsVendorRole()]
        if self.action in ("moderate",):
            return [IsPlatformAdmin()]
        if self.action in ("export_csv", "import_csv"):
            return [IsVendorRole()]
        return super().get_permissions()

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ProductWriteSerializer
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductListSerializer

    def get_queryset(self):
        base = Product.objects.select_related("vendor", "category").prefetch_related("tags")
        user = self.request.user

        if self.action == "list":
            if (
                user.is_authenticated
                and self.request.query_params.get("mine") == "1"
                and getattr(user, "role", None) == Role.VENDOR
            ):
                return base.filter(vendor=user).order_by("-created_at")
            qs = base.filter(status=ProductStatus.PUBLISHED)
            q = self.request.query_params.get("q")
            if q:
                qs = qs.filter(
                    Q(title__icontains=q)
                    | Q(description__icontains=q)
                    | Q(tags__name__icontains=q)
                ).distinct()
            cat = self.request.query_params.get("category")
            if cat:
                qs = qs.filter(category__slug=cat)
            vendor = self.request.query_params.get("vendor")
            if vendor:
                qs = qs.filter(vendor_id=vendor)
            min_p = self.request.query_params.get("min_price")
            max_p = self.request.query_params.get("max_price")
            if min_p:
                qs = qs.filter(price__gte=min_p)
            if max_p:
                qs = qs.filter(price__lte=max_p)
            min_r = self.request.query_params.get("min_rating")
            if min_r:
                qs = qs.filter(rating_average__gte=min_r)
            sort = self.request.query_params.get("sort", "")
            if sort == "bestselling":
                qs = qs.order_by("-sales_count", "-created_at")
            elif sort == "price_asc":
                qs = qs.order_by("price")
            elif sort == "price_desc":
                qs = qs.order_by("-price")
            elif sort == "rating":
                qs = qs.order_by("-rating_average", "-rating_count")
            return qs

        if self.action == "retrieve":
            if user.is_authenticated and getattr(user, "role", None) == Role.VENDOR:
                return base.filter(
                    Q(status=ProductStatus.PUBLISHED) | Q(vendor=user)
                )
            return base.filter(status=ProductStatus.PUBLISHED)

        if user.is_authenticated and getattr(user, "role", None) == Role.VENDOR:
            if self.action in ("export_csv", "import_csv", "update", "partial_update", "destroy"):
                return base.filter(vendor=user)
            return base.filter(vendor=user)
        if user.is_authenticated and user.is_platform_admin():
            return base
        return base.none()

    def perform_create(self, serializer):
        serializer.save(vendor=self.request.user)

    def perform_destroy(self, instance):
        if instance.vendor_id != self.request.user.id and not self.request.user.is_platform_admin():
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied()
        instance.delete()

    @action(detail=True, methods=["get", "post"], url_path="reviews")
    def reviews(self, request, slug=None):
        product = self.get_object()
        if request.method == "GET":
            revs = product.reviews.select_related("user").all()[:100]
            return Response(ReviewSerializer(revs, many=True).data)
        ser = ReviewSerializer(
            data=request.data,
            context={"request": request, "product": product},
        )
        ser.is_valid(raise_exception=True)
        ser.save(product=product)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformAdmin])
    def moderate(self, request, slug=None):
        product = Product.objects.get(slug=slug)
        new_status = request.data.get("status")
        reason = request.data.get("rejection_reason", "")
        if new_status not in dict(ProductStatus.choices):
            return Response({"detail": "Invalid status"}, status=400)
        product.status = new_status
        product.rejection_reason = reason
        product.save(update_fields=["status", "rejection_reason", "updated_at"])
        return Response(ProductDetailSerializer(product).data)

    @action(detail=False, methods=["get"])
    def export_csv(self, request):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="products.csv"'
        w = csv.writer(response)
        w.writerow(
            [
                "title",
                "description",
                "price",
                "status",
                "category_slug",
                "tags",
            ]
        )
        for p in self.get_queryset():
            tags = "|".join(t.name for t in p.tags.all())
            w.writerow(
                [
                    p.title,
                    p.description,
                    str(p.price),
                    p.status,
                    p.category.slug if p.category else "",
                    tags,
                ]
            )
        return response

    @action(detail=False, methods=["post"])
    def import_csv(self, request):
        f = request.FILES.get("file")
        if not f:
            return Response({"detail": "Missing file"}, status=400)
        data = f.read().decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(data))
        created = 0
        for row in reader:
            title = (row.get("title") or "").strip()
            if not title:
                continue
            p = Product(
                vendor=request.user,
                title=title,
                description=(row.get("description") or "").strip(),
                price=row.get("price") or "0",
                status=ProductStatus.DRAFT,
            )
            p.save()
            tags = (row.get("tags") or "").split("|")
            for tn in tags:
                tn = tn.strip()
                if not tn:
                    continue
                t, _ = Tag.objects.get_or_create(name=tn, defaults={"slug": ""})
                p.tags.add(t)
            created += 1
        return Response({"created": created})
