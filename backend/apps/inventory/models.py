from decimal import Decimal
from django.conf import settings
from django.db import models

class Category(models.Model):
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE)
    name = models.CharField(max_length=120)
    archived = models.BooleanField(default=False)

class Product(models.Model):
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=64)
    barcode = models.CharField(max_length=64, blank=True)
    unit = models.CharField(max_length=20, default="unit")
    selling_price = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    avg_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0)  # weighted average cost
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)   # changed only via movements
    min_level = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    archived = models.BooleanField(default=False)  # archive, never delete, products with history
    class Meta:
        unique_together = ("organisation", "sku")

class StockMovement(models.Model):
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField(max_length=20)  # receipt, damage, expired, lost, usage, sample, adjustment
    quantity = models.DecimalField(max_digits=14, decimal_places=3)  # signed
    unit_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0)
    previous_balance = models.DecimalField(max_digits=14, decimal_places=3)
    new_balance = models.DecimalField(max_digits=14, decimal_places=3)
    reference = models.CharField(max_length=80, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
