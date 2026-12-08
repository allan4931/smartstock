"""Pure sale arithmetic (no Django). Prices and costs come from the database, never from the browser."""
from decimal import Decimal as D, ROUND_HALF_UP

def q(x):
    return D(x).quantize(D("0.01"), ROUND_HALF_UP)

def compute_sale(lines, tax_rate, discount_pct=0):
    """lines: iterable of (qty, unit_price, unit_cost). Revenue is the net amount after discount, tax is separate."""
    discount_pct = D(discount_pct)
    if not D(0) <= discount_pct <= D(100):
        raise ValueError("Discount must be between 0 and 100.")
    lines = list(lines)
    subtotal = q(sum(D(n) * D(p) for n, p, _ in lines))
    discount = q(subtotal * discount_pct / 100)
    net = subtotal - discount
    tax = q(net * D(tax_rate) / 100)
    cogs = q(sum(D(n) * D(c) for n, _, c in lines))
    return {"subtotal": subtotal, "discount": discount, "net": net, "tax": tax, "total": net + tax, "cogs": cogs}

def resolve_payments(total, payments):
    """payments: list of {"method", "amount"?}. At most one entry may omit its amount and takes the remainder.
    Returns [(method, amount)] with the same method merged, summing exactly to total."""
    total = D(total)
    if not payments:
        raise ValueError("Choose how the customer is paying.")
    out, known, rest = [], D(0), None
    for i, p in enumerate(payments):
        method = p.get("method")
        if method not in ("cash", "card", "credit"):
            raise ValueError("Unknown payment method.")
        raw = p.get("amount")
        if raw in (None, ""):
            if rest is not None:
                raise ValueError("Only one payment can take the remainder.")
            rest = i
            out.append([method, None])
            continue
        try:
            amount = q(D(str(raw)))
        except Exception:
            raise ValueError("Payment amounts must be numbers.")
        if amount <= 0:
            raise ValueError("Payment amounts must be above zero.")
        known += amount
        out.append([method, amount])
    if rest is None:
        if known != total:
            raise ValueError("Payments must add up to the total.")
    else:
        remainder = total - known
        if remainder <= 0:
            raise ValueError("The other payments already cover the total.")
        out[rest][1] = remainder
    merged = {}
    for method, amount in out:
        merged[method] = merged.get(method, D(0)) + amount
    return list(merged.items())
