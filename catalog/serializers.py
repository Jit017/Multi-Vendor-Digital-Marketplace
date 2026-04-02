from rest_framework import serializers

from accounts.models import VendorProfile
from commerce.models import Purchase

from .models import Category, Product, ProductStatus, Review, Tag


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    vendor_username = serializers.CharField(source="vendor.username", read_only=True)

    class Meta:
        model = Product
        fields = (
            "id",
            "title",
            "slug",
            "description",
            "price",
            "preview_image",
            "status",
            "sales_count",
            "rating_average",
            "rating_count",
            "category",
            "vendor_username",
            "created_at",
        )


class ProductDetailSerializer(ProductListSerializer):
    tags = TagSerializer(many=True, read_only=True)
    sample_file = serializers.FileField(read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ("tags", "sample_file", "updated_at")


class ProductWriteSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        allow_null=True,
        required=False,
    )
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = Product
        fields = (
            "title",
            "description",
            "price",
            "category",
            "tags",
            "digital_file",
            "preview_image",
            "sample_file",
            "status",
        )

    def create(self, validated_data):
        tags = validated_data.pop("tags", [])
        validated_data["vendor"] = self.context["request"].user
        instance = super().create(validated_data)
        if tags:
            instance.tags.set(tags)
        return instance

    def update(self, instance, validated_data):
        tags = validated_data.pop("tags", None)
        instance = super().update(instance, validated_data)
        if tags is not None:
            instance.tags.set(tags)
        return instance

    def validate(self, attrs):
        request = self.context["request"]
        user = request.user
        status_val = attrs.get("status", getattr(self.instance, "status", None))
        file_val = attrs.get("digital_file", getattr(self.instance, "digital_file", None))
        if status_val in (
            ProductStatus.PENDING_REVIEW,
            ProductStatus.PUBLISHED,
        ) and not file_val:
            raise serializers.ValidationError(
                {"digital_file": "Required before submitting or publishing."}
            )
        if status_val in (ProductStatus.PENDING_REVIEW, ProductStatus.PUBLISHED):
            try:
                vp = user.vendor_profile
            except VendorProfile.DoesNotExist:
                raise serializers.ValidationError(
                    {"status": "Complete vendor onboarding first."}
                )
            if not vp.can_sell:
                raise serializers.ValidationError(
                    {"status": "Admin must approve your vendor account before selling."}
                )
        return attrs

    def validate_status(self, value):
        user = self.context["request"].user
        if user.is_platform_admin():
            return value
        if value in (ProductStatus.PUBLISHED, ProductStatus.PENDING_REVIEW):
            return value
        if value == ProductStatus.REJECTED:
            raise serializers.ValidationError("Invalid status transition.")
        return value


class ReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Review
        fields = ("id", "username", "rating", "comment", "created_at")
        read_only_fields = ("id", "username", "created_at")

    def validate(self, attrs):
        product = self.context.get("product")
        request = self.context["request"]
        if product and not Purchase.objects.filter(
            user=request.user,
            product=product,
            is_active=True,
        ).exists():
            raise serializers.ValidationError(
                "You can only review products you have purchased."
            )
        return attrs

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        return super().create(validated_data)
