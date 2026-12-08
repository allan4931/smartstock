from . import ledger
from .models import JournalLine

def profit_and_loss(org_id, start=None, end=None):
    """Profit and loss from posted journal lines in [start, end). Whole entries only, so it always balances."""
    qs = JournalLine.objects.filter(entry__organisation_id=org_id)
    if start:
        qs = qs.filter(entry__created_at__gte=start)
    if end:
        qs = qs.filter(entry__created_at__lt=end)
    by = {}
    for l in qs.values("entry_id", "account", "debit", "credit"):
        by.setdefault(l["entry_id"], []).append((l["account"], l["debit"], l["credit"]))
    return ledger.profit_and_loss(list(by.values()))


def _group(qs):
    by = {}
    for l in qs.values("entry_id", "account", "debit", "credit"):
        by.setdefault(l["entry_id"], []).append((l["account"], l["debit"], l["credit"]))
    return list(by.values())

def balance_sheet(org_id, end=None):
    """Assets, liabilities and equity from every entry posted before `end`."""
    qs = JournalLine.objects.filter(entry__organisation_id=org_id)
    if end:
        qs = qs.filter(entry__created_at__lt=end)
    return ledger.balance_sheet(_group(qs))

def cash_flow(org_id, start, end):
    from django.db.models import Sum
    from .models import JournalEntry
    prior = JournalLine.objects.filter(entry__organisation_id=org_id, entry__created_at__lt=start, account__in=ledger.CASH_ACCOUNTS).aggregate(d=Sum("debit"), c=Sum("credit"))
    opening = (prior["d"] or 0) - (prior["c"] or 0)
    entries = JournalEntry.objects.filter(organisation_id=org_id, created_at__gte=start, created_at__lt=end).prefetch_related("lines")
    return ledger.cash_flow([(e.kind, [(l.account, l.debit, l.credit) for l in e.lines.all()]) for e in entries], opening)


def trial_balance(org_id, end=None):
    qs = JournalLine.objects.filter(entry__organisation_id=org_id)
    if end:
        qs = qs.filter(entry__created_at__lt=end)
    return ledger.trial_balance_rows(_group(qs))


def statement_sections(org_id, first, last):
    """The three statements as PDF sections for [first, last] (dates, both included, UTC)."""
    from datetime import datetime, time, timedelta, timezone as tz
    start = datetime.combine(first, time.min, tzinfo=tz.utc)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=tz.utc)
    p, b, c = profit_and_loss(org_id, start, end), balance_sheet(org_id, end), cash_flow(org_id, start, end)
    labels = {"sale": "Cash from sales", "refund": "Refunds paid", "expense": "Expenses paid", "purchase": "Stock bought and paid",
              "customer_payment": "Payments from customers", "supplier_payment": "Payments to suppliers", "manual": "Manual journal entries"}
    return [
        {"heading": "Profit and loss, %s to %s" % (first, last), "bold_last_row": True,
         "rows": [["Revenue", p["revenue"]], ["Cost of goods sold", p["cogs"]], ["Gross profit", p["gross_profit"]], ["Expenses", p["expenses"]], ["Net profit", p["net_profit"]]]},
        {"heading": "Balance sheet as at %s" % last, "bold_last_row": True,
         "rows": [["Assets", b["assets"]], ["Liabilities", b["liabilities"]], ["Equity (profit kept in the business)", b["equity"]]]},
        {"heading": "Cash flow, %s to %s" % (first, last), "bold_last_row": True,
         "rows": [["Opening cash and bank", c["opening"]]] + [[labels.get(k, k), v] for k, v in c["by_kind"].items()] + [["Net change in cash", c["net_change"]], ["Closing cash and bank", c["closing"]]],
         "note": "Calculated from posted accounting entries. Dates are UTC days. All cash movements are shown as operating."},
    ]
