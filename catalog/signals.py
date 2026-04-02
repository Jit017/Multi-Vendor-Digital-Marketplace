from decimal import Decimal

from django.db.models import Avg, Count
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Review


@receiver(post_save, sender=Review)
def refresh_product_rating(sender, instance, **kwargs):
    product = instance.product
    agg = product.reviews.aggregate(avg=Avg("rating"), cnt=Count("id"))
    product.rating_average = Decimal(str(round(agg["avg"] or 0, 2)))
    product.rating_count = agg["cnt"] or 0
    product.save(update_fields=["rating_average", "rating_count"])


@receiver(post_delete, sender=Review)
def refresh_product_rating_delete(sender, instance, **kwargs):
    product = instance.product
    agg = product.reviews.aggregate(avg=Avg("rating"), cnt=Count("id"))
    product.rating_average = Decimal(str(round(agg["avg"] or 0, 2)))
    product.rating_count = agg["cnt"] or 0
    product.save(update_fields=["rating_average", "rating_count"])
