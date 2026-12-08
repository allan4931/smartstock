from decimal import Decimal

def weighted_average(prev_qty, prev_cost, qty, unit_cost):
    """New average unit cost after receiving `qty` at `unit_cost`."""
    prev_qty, prev_cost, qty, unit_cost = map(Decimal, (prev_qty, prev_cost, qty, unit_cost))
    total = prev_qty + qty
    return unit_cost if total <= 0 else (prev_qty * prev_cost + qty * unit_cost) / total
