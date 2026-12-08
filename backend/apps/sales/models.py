from django.conf import settings
from django.db import models

class Sale(models.Model):
    organisation = models.ForeignKey("organisations.Organisation", on_delete=models.PROTECT)
    number = models.CharField(max_length=40)
    client_id = models.CharField(max_length=64)  # sent by the browser/offline queue so a retry cannot duplicate a sale
    payment_method = models.CharField(max_length=20)
    customer = models.ForeignKey("customers.Customer", null=True, blank=True, on_delete=models.PROTECT)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2)
    cogs = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=12, default="completed")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["organisation", "client_id"], name="uniq_sale_client_id")]

class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("inventory.Product", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)  # snapshot at time of sale
    unit_cost = models.DecimalField(max_digits=14, decimal_places=4)   # snapshot of weighted average cost

class SalePayment(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=10)  # cash, card, credit
    amount = models.DecimalField(max_digits=14, decimal_places=2)
