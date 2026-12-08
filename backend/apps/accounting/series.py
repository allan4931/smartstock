"""Pure time-series helpers for dashboard charts (no Django)."""
from decimal import Decimal as D

def month_list(end, n):
    """The n calendar months ending with end's month, oldest first, as (year, month)."""
    y, m, out = end.year, end.month, []
    for _ in range(n):
        out.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out[::-1]

def monthly_revenue(rows, end, n):
    """rows: (date, account, debit, credit). Revenue = credits minus debits on 4xxx accounts, so refunds reduce it."""
    keys = month_list(end, n)
    tot = {k: D(0) for k in keys}
    for d, account, debit, credit in rows:
        k = (d.year, d.month)
        if k in tot and account.startswith("4"):
            tot[k] += D(credit) - D(debit)
    return [("%04d-%02d" % k, tot[k]) for k in keys]

def cumulative_units(rows, end, n):
    """rows: (date, signed_quantity) for every stock movement. Returns total units on hand at the end of each month."""
    keys = month_list(end, n)
    opening, inside = D(0), {k: D(0) for k in keys}
    for d, qty in rows:
        k = (d.year, d.month)
        if k < keys[0]:
            opening += D(qty)
        elif k in inside:
            inside[k] += D(qty)
    out, running = [], opening
    for k in keys:
        running += inside[k]
        out.append(("%04d-%02d" % k, running))
    return out
