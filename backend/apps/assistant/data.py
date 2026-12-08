"""Collects real figures for the assistant. A section is only gathered when the member holds the matching permission."""
from datetime import datetime, time, timedelta, timezone as dt_timezone
from django.db.models import Sum
from accounting.reporting import profit_and_loss
from customers.models import Customer
from expenses.models import Expense
from inventory.models import Product
from sales.models import SaleItem
from suppliers.models import Supplier
from .context import clean_text, money, pct_change, required_permissions

def _start(d):
    return datetime.combine(d, time.min, tzinfo=dt_timezone.utc)

def gather_sections(org_id, member, today):
    need, out = required_permissions(), []
    this_start = today.replace(day=1)
    last_start = (this_start - timedelta(days=1)).replace(day=1)
    a, b, c = _start(last_start), _start(this_start), _start(today + timedelta(days=1))

    if member.can(need["finance"]):
        cur, prev = profit_and_loss(org_id, b, c), profit_and_loss(org_id, a, b)
        def line(label, p):
            return "%s: revenue %s, cost of goods sold %s, gross profit %s, expenses %s, net profit %s" % (
                label, money(p["revenue"]), money(p["cogs"]), money(p["gross_profit"]), money(p["expenses"]), money(p["net_profit"]))
        out.append(("Profit and loss (from posted accounting entries)", [
            line("This month so far (%s to %s)" % (this_start, today), cur), line("Last month (%s to %s)" % (last_start, this_start - timedelta(days=1)), prev),
            "Change in revenue vs last month (this month is only partly complete): " + pct_change(cur["revenue"], prev["revenue"]),
            "Change in net profit vs last month (this month is only partly complete): " + pct_change(cur["net_profit"], prev["net_profit"])]))
    if member.can(need["expenses"]):
        def by_cat(start, end):
            rows = Expense.objects.filter(organisation_id=org_id, created_at__gte=start, created_at__lt=end).values("category").annotate(t=Sum("amount")).order_by("-t")[:8]
            return ["%s %s" % (clean_text(r["category"], 60), money(r["t"])) for r in rows]
        out.append(("Expenses by category", ["This month: " + ("; ".join(by_cat(b, c)) or "none recorded"), "Last month: " + ("; ".join(by_cat(a, b)) or "none recorded")]))
    if member.can(need["sales"]):
        since = _start(today - timedelta(days=30))
        sold = SaleItem.objects.filter(sale__organisation_id=org_id, sale__status="completed", sale__created_at__gte=since).values("product_id", "product__name").annotate(q=Sum("quantity")).order_by("-q")
        top = ["%s (%s units)" % (clean_text(r["product__name"], 60), r["q"].normalize()) for r in sold[:5]]
        sold_ids = {r["product_id"] for r in sold}
        slow = Product.objects.filter(organisation_id=org_id, archived=False, quantity__gt=0).exclude(id__in=sold_ids).order_by("name")[:5]
        out.append(("Sales, last 30 days", ["Best sellers by units: " + ("; ".join(top) or "no sales"), "In stock but not sold in 30 days: " + ("; ".join(clean_text(p.name, 60) for p in slow) or "none")]))
    if member.can(need["inventory"]):
        items = list(Product.objects.filter(organisation_id=org_id, archived=False)[:5000])
        low = [p for p in items if 0 < p.quantity <= p.min_level]
        out_of = [p for p in items if p.quantity <= 0]
        out.append(("Inventory now", ["Active products: %d" % len(items), "Inventory value at average cost: " + money(sum(p.quantity * p.avg_cost for p in items)),
            "Out of stock (%d): %s" % (len(out_of), "; ".join(clean_text(p.name, 60) for p in out_of[:10]) or "none"),
            "Low stock (%d): %s" % (len(low), "; ".join("%s (%s left, minimum %s)" % (clean_text(p.name, 60), p.quantity.normalize(), p.min_level.normalize()) for p in low[:10]) or "none")]))
    if member.can(need["debts"]):
        rows = list(Customer.objects.filter(organisation_id=org_id, balance__gt=0).order_by("-balance")[:5])
        total = Customer.objects.filter(organisation_id=org_id, balance__gt=0).aggregate(t=Sum("balance"))["t"] or 0
        out.append(("Customers who owe money", ["Total owed by customers: " + money(total), "Largest balances: " + ("; ".join("%s %s" % (clean_text(r.name, 60), money(r.balance)) for r in rows) or "none")]))
    if member.can(need["payables"]):
        rows = list(Supplier.objects.filter(organisation_id=org_id, balance__gt=0).order_by("-balance")[:5])
        total = Supplier.objects.filter(organisation_id=org_id, balance__gt=0).aggregate(t=Sum("balance"))["t"] or 0
        out.append(("Money owed to suppliers", ["Total owed to suppliers: " + money(total), "Largest balances: " + ("; ".join("%s %s" % (clean_text(r.name, 60), money(r.balance)) for r in rows) or "none")]))
    return out
