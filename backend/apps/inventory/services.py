from decimal import Decimal
from django.db import transaction
from .costing import weighted_average
from .models import Product, StockMovement

class StockError(Exception):
    pass

@transaction.atomic
def record_movement(org_id, product_id, kind, qty, user, unit_cost=None, reference="", reason=""):
    """qty is positive for receipts and negative for stock out. Row-locked so concurrent sales cannot oversell."""
    p = Product.objects.select_for_update().get(pk=product_id, organisation_id=org_id)
    qty = Decimal(qty)
    if kind not in ("receipt", "sale") and not reason:
        raise StockError("A reason is required.")
    prev, new = p.quantity, p.quantity + qty
    if new < 0:
        raise StockError("Insufficient stock.")
    if kind == "receipt":
        cost = Decimal(unit_cost)
        p.avg_cost = weighted_average(prev, p.avg_cost, qty, cost)
    p.quantity = new
    p.save(update_fields=["quantity", "avg_cost"])
    return StockMovement.objects.create(organisation_id=org_id, product=p, kind=kind, quantity=qty,
        unit_cost=p.avg_cost if kind != "receipt" else cost, previous_balance=prev, new_balance=new,
        reference=reference, reason=reason, user=user)


@transaction.atomic
def adjust_to(org_id, product_id, counted, user, reason):
    """Physical count: sets stock to the counted quantity and records the difference as a movement."""
    p = Product.objects.select_for_update().get(pk=product_id, organisation_id=org_id)
    diff = Decimal(counted) - p.quantity
    if diff == 0:
        raise StockError("The count matches the stock on record.")
    return record_movement(org_id, product_id, "adjustment", diff, user, reason=reason)
