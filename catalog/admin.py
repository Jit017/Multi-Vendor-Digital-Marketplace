from django.contrib import admin

from .models import Category, Product, ProductStatus, Review, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "vendor", "status", "price", "sales_count", "created_at")
    list_filter = ("status", "category")
    search_fields = ("title", "description", "vendor__username")
    raw_id_fields = ("vendor",)
    filter_horizontal = ("tags",)
    inlines = [ReviewInline]
    actions = ["publish_products", "pending_review_products"]

    @admin.action(description="Publish selected products")
    def publish_products(self, request, queryset):
        queryset.update(status=ProductStatus.PUBLISHED)

    @admin.action(description="Send selected to pending review")
    def pending_review_products(self, request, queryset):
        queryset.update(status=ProductStatus.PENDING_REVIEW)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "created_at")
    raw_id_fields = ("product", "user")
