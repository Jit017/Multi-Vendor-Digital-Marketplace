from decimal import Decimal

from rest_framework import serializers

from catalog.models import Product, ProductStatus

from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    product_title = serializers.CharField(source="product.title", read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    unit_price = serializers.DecimalField(
        source="product.price",
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "product",
            "product_title",
            "product_slug",
            "quantity",
            "unit_price",
            "line_total",
        )
        read_only_fields = ("id", "product_title", "product_slug", "unit_price")

    def get_line_total(self, obj):
        return obj.product.price * obj.quantity


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "items", "subtotal", "updated_at")

    def get_subtotal(self, obj):
        return str(obj.subtotal())


class CartItemWriteSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate_product_id(self, pid):
        try:
            p = Product.objects.get(pk=pid, status=ProductStatus.PUBLISHED)
        except Product.DoesNotExist:
            raise serializers.ValidationError("Invalid product.")
        user = self.context["request"].user
        from accounts.models import VendorProfile

        try:
            vp = VendorProfile.objects.get(user_id=p.vendor_id)
        except VendorProfile.DoesNotExist:
            raise serializers.ValidationError("Product unavailable.")
        if not vp.can_sell:
            raise serializers.ValidationError("Product unavailable.")
        return pid
