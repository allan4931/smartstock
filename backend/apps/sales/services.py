import uuid
from collections import defaultdict
from decimal import Decimal as D, InvalidOperation
from django.db import transaction
from django.utils import timezone
from accounting import ledger
from accounting.models import JournalEntry
from accounting.services import post_entry
from customers.models import Customer
from inventory.models import Product
from inventory.services import record_movement
from .calc import compute_sale, resolve_payments
from .models import Sale, SaleItem, SalePayment

class SaleError(Exception):
    pass

PAY = {"cash": "cash", "card": "bank", "credit": "credit"}  # payment method -> ledger payment key

@transaction.atomic
def complete_sale(org, user, items, payments, discount_pct, client_id, customer_id=None):
    """One transaction: validate stock and payments, record the sale, reduce inventory, post the journal entry. All or nothing."""
    if not client_id:
        raise SaleError("client_id is required.")
    done = Sale.objects.filter(organisation=org, client_id=client_id).first()
    if done:
        return done, False  # duplicate submission or offline re-sync: return the original sale
    want = defaultdict(D)
    try:
        for i in items:
            qty = D(str(i["quantity"]))
            if qty <= 0:
                raise SaleError("Quantity must be positive.")
            want[int(i["product"])] += qty
    except (KeyError, ValueError, InvalidOperation, TypeError):
        raise SaleError("Invalid items.")
    if not want:
        raise SaleError("The cart is empty.")
    prods = {p.id: p for p in Product.objects.select_for_update().filter(organisation=org, id__in=sorted(want), archived=False)}
    if len(prods) != len(want):
        raise SaleError("Unknown or archived product.")
    for pid, qty in want.items():
        if prods[pid].quantity < qty:
            raise SaleError("Not enough stock for %s." % prods[pid].name)
    t = compute_sale([(want[i], prods[i].selling_price, prods[i].avg_cost) for i in want], org.tax_rate, discount_pct)
    if t["total"] <= 0:
        raise SaleError("The sale total must be above zero.")
    try:
        pays = resolve_payments(t["total"], payments)
    except ValueError as e:
        raise SaleError(str(e))
    customer = None
    if any(m == "credit" for m, _ in pays):
        customer = Customer.objects.select_for_update().filter(organisation=org, pk=customer_id).first() if customer_id else None
        if not customer:
            raise SaleError("Choose a customer for a credit sale.")
    number = "S%s-%s" % (timezone.now().strftime("%y%m%d"), uuid.uuid4().hex[:6].upper())
    sale = Sale.objects.create(organisation=org, number=number, client_id=client_id, payment_method=pays[0][0] if len(pays) == 1 else "split",
        customer=customer, subtotal=t["subtotal"], discount=t["discount"], tax=t["tax"], total=t["total"], cogs=t["cogs"], created_by=user)
    for method, amount in pays:
        SalePayment.objects.create(sale=sale, method=method, amount=amount)
    for pid, qty in want.items():
        p = prods[pid]
        SaleItem.objects.create(sale=sale, product=p, quantity=qty, unit_price=p.selling_price, unit_cost=p.avg_cost)
        record_movement(org.id, pid, "sale", -qty, user, reference=number, reason="sale")
    if customer:
        customer.balance += sum(a for m, a in pays if m == "credit")  # only the credit part is owed
        customer.save(update_fields=["balance"])
    post_entry(org.id, ledger.sale_entry(t["net"], t["tax"], t["cogs"], {PAY[m]: a for m, a in pays}), "sale", number, user)
    return sale, True

@transaction.atomic
def refund_sale(org, user, sale_id):
    """Full refund: a mirror journal entry (the original is never edited) and the goods go back into stock at their sale cost."""
    sale = Sale.objects.select_for_update().filter(organisation=org, pk=sale_id).first()
    if not sale:
        raise SaleError("Sale not found.")
    if sale.status != "completed":
        raise SaleError("This sale has already been refunded.")
    credit = sum((p.amount for p in sale.payments.all() if p.method == "credit"), D(0))
    if sale.customer_id and credit > 0:  # a refunded credit sale reduces what the customer owes (below zero means the store owes them)
        c = Customer.objects.select_for_update().get(pk=sale.customer_id)
        c.balance -= credit
        c.save(update_fields=["balance"])
    orig = JournalEntry.objects.get(organisation=org, kind="sale", reference=sale.number)
    lines = [(l.account, l.debit, l.credit) for l in orig.lines.all()]
    post_entry(org.id, ledger.reverse(lines), "refund", sale.number + "-R", user, memo="Refund of " + sale.number, reverses=orig)
    for it in sale.items.all():
        record_movement(org.id, it.product_id, "receipt", it.quantity, user, unit_cost=it.unit_cost, reference=sale.number + "-R")
    sale.status = "refunded"
    sale.save(update_fields=["status"])
    return sale
