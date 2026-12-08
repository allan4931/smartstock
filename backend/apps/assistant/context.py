"""Builds the data block the assistant may use. Pure Python. Every value comes from the database; nothing is invented here."""
import re
from decimal import Decimal as D

_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")

def clean_text(value, limit=120):
    """User-entered names end up in the prompt, so strip control characters/newlines and cap the length."""
    return _CONTROL.sub(" ", str(value if value is not None else "")).strip()[:limit]

def money(value):
    return "{:,.2f}".format(D(value))

def pct_change(current, previous):
    current, previous = D(current), D(previous)
    if previous == 0:
        return "n/a (nothing in the earlier period)"
    return "{:+.1f}%".format((current - previous) / abs(previous) * 100)

def build_context(sections, currency, as_of):
    """sections: [(title, [lines])]. Empty sections are dropped. Returns the text placed inside <business_data>."""
    out = ["As of %s. All money is in %s." % (as_of, clean_text(currency, 3))]
    for title, lines in sections:
        lines = [clean_text(l, 300) for l in lines if l]
        if lines:
            out.append("\n## %s\n%s" % (clean_text(title, 80), "\n".join("- " + l for l in lines)))
    return "\n".join(out)

def required_permissions():
    """Which permission unlocks which section, so the assistant never sees more than the person could open themselves."""
    return {"finance": "reports.view", "expenses": "expenses.view", "sales": "sales.view",
            "inventory": "products.view", "debts": "customers.view", "payables": "suppliers.view"}
