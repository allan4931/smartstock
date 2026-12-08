"""Pure double-entry logic (no Django), so it is unit-testable. A line is (account_code, debit, credit)."""
from decimal import Decimal as D
from collections import defaultdict

CASH, BANK, AR, INVENTORY, AP, TAX_PAYABLE = "1000", "1100", "1200", "1300", "2000", "2100"
REVENUE, COGS, EXPENSE = "4000", "5000", "6000"
PAY_ACCOUNT = {"cash": CASH, "bank": BANK, "credit": AR}

class LedgerError(ValueError):
    pass

def validate(lines):
    if len(lines) < 2:
        raise LedgerError("An entry needs at least two lines.")
    for _, d, c in lines:
        if d < 0 or c < 0 or (d and c) or (not d and not c):
            raise LedgerError("Each line must have exactly one positive side.")
    if sum(l[1] for l in lines) != sum(l[2] for l in lines):
        raise LedgerError("Entry does not balance.")
    return lines

def sale_entry(net, tax, cogs, payments):
    """Revenue and tax at sale price; cost of goods sold moves out of inventory at weighted average cost."""
    net, tax, cogs = D(net), D(tax), D(cogs)
    if sum(map(D, payments.values())) != net + tax:
        raise LedgerError("Payments must equal the sale total.")
    lines = [(PAY_ACCOUNT[m], D(a), D(0)) for m, a in payments.items() if D(a)]
    lines.append((REVENUE, D(0), net))
    if tax:
        lines.append((TAX_PAYABLE, D(0), tax))
    if cogs:
        lines += [(COGS, cogs, D(0)), (INVENTORY, D(0), cogs)]
    return validate(lines)

def purchase_entry(amount, paid_now):
    amount, paid_now = D(amount), D(paid_now)
    lines = [(INVENTORY, amount, D(0))]
    if paid_now:
        lines.append((CASH, D(0), paid_now))
    if amount - paid_now:
        lines.append((AP, D(0), amount - paid_now))
    return validate(lines)

def reverse(lines):
    """Corrections are new entries that mirror the original; posted entries are never edited."""
    return validate([(a, c, d) for a, d, c in lines])

def trial_balance(entries):
    tb = defaultdict(D)
    for lines in entries:
        for a, d, c in lines:
            tb[a] += d - c
    if sum(tb.values()) != 0:
        raise LedgerError("Trial balance is out of balance.")
    return dict(tb)

def profit_and_loss(entries):
    tb = trial_balance(entries)
    rev = -sum(v for a, v in tb.items() if a.startswith("4"))
    cogs = sum(v for a, v in tb.items() if a.startswith("5"))
    exp = sum(v for a, v in tb.items() if a.startswith("6"))
    return {"revenue": rev, "cogs": cogs, "gross_profit": rev - cogs, "expenses": exp, "net_profit": rev - cogs - exp}


def expense_entry(amount, method):
    """method: cash, bank, or credit (unpaid, so it becomes an amount owed to a supplier)."""
    amount = D(amount)
    if amount <= 0:
        raise LedgerError("Amount must be positive.")
    return validate([(EXPENSE, amount, D(0)), (PAY_ACCOUNT_EXP[method], D(0), amount)])

PAY_ACCOUNT_EXP = {"cash": CASH, "bank": BANK, "credit": AP}

def balance_sheet(entries):
    """Assets = liabilities + equity, where equity here is capital (3xxx) plus accumulated profit."""
    tb = trial_balance(entries)
    assets = sum(v for a, v in tb.items() if a.startswith("1"))
    liabilities = -sum(v for a, v in tb.items() if a.startswith("2"))
    capital = -sum(v for a, v in tb.items() if a.startswith("3"))
    profit = profit_and_loss(entries)["net_profit"]
    equity = capital + profit
    if assets != liabilities + equity:
        raise LedgerError("Balance sheet does not balance.")
    return {"assets": assets, "liabilities": liabilities, "equity": equity}


def customer_payment_entry(amount, method):
    amount = D(amount)
    if amount <= 0 or method not in ("cash", "bank"):
        raise LedgerError("Invalid customer payment.")
    return validate([(PAY_ACCOUNT[method], amount, D(0)), (AR, D(0), amount)])


def purchase_entry_method(amount, method):
    """Stock bought: Dr inventory; Cr cash/bank, or accounts payable when bought on credit."""
    amount = D(amount)
    return validate([(INVENTORY, amount, D(0)), (PAY_ACCOUNT_EXP[method], D(0), amount)])

def write_off_entry(amount):
    """Damaged, expired or lost stock: the cost leaves inventory and becomes an expense."""
    return validate([(EXPENSE, D(amount), D(0)), (INVENTORY, D(0), D(amount))])

def supplier_payment_entry(amount, method):
    amount = D(amount)
    if amount <= 0 or method not in ("cash", "bank"):
        raise LedgerError("Invalid supplier payment.")
    return validate([(AP, amount, D(0)), (PAY_ACCOUNT[method], D(0), amount)])


def adjustment_gain_entry(amount):
    """Stock found in a count: the value enters inventory and reduces cost of goods sold."""
    return validate([(INVENTORY, D(amount), D(0)), (COGS, D(0), D(amount))])

CASH_ACCOUNTS = (CASH, BANK)

def cash_flow(entries, opening=0):
    """Cash flow statement (direct method). entries: [(kind, lines)] posted in the period; cash = the cash and bank accounts.
    There are no owner-capital or loan features yet, so every movement is reported as operating cash flow."""
    by = defaultdict(D)
    for kind, lines in entries:
        net = sum((D(d) - D(c) for a, d, c in lines if a in CASH_ACCOUNTS), D(0))
        if net:
            by[kind] += net
    change = sum(by.values(), D(0))
    return {"opening": D(opening), "by_kind": dict(by), "net_change": change, "closing": D(opening) + change}

OWNER_CAPITAL = "3000"
CHART = {CASH: "Cash", BANK: "Bank", AR: "Accounts receivable", INVENTORY: "Inventory", AP: "Accounts payable", TAX_PAYABLE: "Tax payable",
         OWNER_CAPITAL: "Owner's capital", REVENUE: "Sales revenue", COGS: "Cost of goods sold", EXPENSE: "Expenses"}
# Control accounts are driven by customer, stock and supplier records; hand-posting to them would make the books disagree with those records.
CONTROL_ACCOUNTS = {AR, INVENTORY, AP}

def _amount(raw):
    d = D(str(raw if raw not in (None, "") else 0))
    if not d.is_finite() or d < 0 or d != d.quantize(D("0.01")):
        raise LedgerError("Amounts must be positive numbers with at most 2 decimals.")
    return d

def validate_manual(lines):
    """Checks a hand-written journal entry and returns [(account, debit, credit)]."""
    if not isinstance(lines, list) or not 2 <= len(lines) <= 20:
        raise LedgerError("An entry needs between 2 and 20 lines.")
    out = []
    for l in lines:
        if not isinstance(l, dict):
            raise LedgerError("Invalid line.")
        account = str(l.get("account"))
        if account not in CHART:
            raise LedgerError("Unknown account.")
        if account in CONTROL_ACCOUNTS:
            raise LedgerError("%s is updated automatically by sales, purchases and payments and cannot be changed by hand." % CHART[account])
        try:
            out.append((account, _amount(l.get("debit")), _amount(l.get("credit"))))
        except (ArithmeticError, ValueError):
            raise LedgerError("Amounts must be positive numbers with at most 2 decimals.")
    return validate(out)  # exactly one positive side per line, and debits equal credits

def trial_balance_rows(entries):
    """Account balances as debit or credit columns, plus the two totals (equal for a balanced ledger)."""
    tb = trial_balance(entries)
    rows, total_debit, total_credit = [], D(0), D(0)
    for account in sorted(tb):
        v = tb[account]
        debit, credit = (v, D(0)) if v > 0 else (D(0), -v)
        rows.append({"account": account, "name": CHART.get(account, account), "debit": debit, "credit": credit})
        total_debit += debit
        total_credit += credit
    return rows, total_debit, total_credit
