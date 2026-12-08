import unittest
from decimal import Decimal as D
from accounting import ledger as L
from inventory.costing import weighted_average

class T(unittest.TestCase):
    def test_sale_profit_uses_cogs(self):
        e = [L.sale_entry("100.00", "10.00", "60.00", {"cash": "60", "credit": "50"})]
        pl = L.profit_and_loss(e)
        self.assertEqual((pl["revenue"], pl["cogs"], pl["gross_profit"]), (D(100), D(60), D(40)))
    def test_net_profit_after_expense(self):
        e = [L.sale_entry("100", "0", "60", {"cash": "100"}), [(L.EXPENSE, D(15), D(0)), (L.CASH, D(0), D(15))]]
        self.assertEqual(L.profit_and_loss(e)["net_profit"], D(25))
    def test_unbalanced_rejected(self):
        with self.assertRaises(L.LedgerError): L.validate([("1000", D(10), D(0)), ("4000", D(0), D(9))])
    def test_payments_must_match_total(self):
        with self.assertRaises(L.LedgerError): L.sale_entry("100", "10", "0", {"cash": "100"})
    def test_reversal_nets_to_zero(self):
        e = L.sale_entry("100", "0", "60", {"cash": "100"})
        self.assertTrue(all(v == 0 for v in L.trial_balance([e, L.reverse(e)]).values()))
    def test_purchase_on_credit_creates_payable(self):
        tb = L.trial_balance([L.purchase_entry("200", "50")])
        self.assertEqual((tb[L.INVENTORY], tb[L.AP]), (D(200), D(-150)))
    def test_weighted_average(self):
        self.assertEqual(weighted_average(10, 5, 10, 7), D(6))
        self.assertEqual(weighted_average(0, 0, 4, 3), D(3))


class E(unittest.TestCase):
    def test_expense_reduces_profit_and_balance_sheet_balances(self):
        es = [L.purchase_entry("200", "200"), L.sale_entry("100", "0", "60", {"cash": "100"}), L.expense_entry("15", "cash"), L.expense_entry("10", "credit")]
        self.assertEqual(L.profit_and_loss(es)["net_profit"], D(15))
        bs = L.balance_sheet(es)
        self.assertEqual((bs["assets"], bs["liabilities"], bs["equity"]), (D(25), D(10), D(15)))
        self.assertEqual(bs["assets"], bs["liabilities"] + bs["equity"])
    def test_expense_rejects_non_positive(self):
        with self.assertRaises(L.LedgerError): L.expense_entry("0", "cash")


class C(unittest.TestCase):
    def test_credit_sale_then_part_payment(self):
        es = [L.sale_entry("100", "0", "60", {"credit": "100"}), L.customer_payment_entry("40", "cash")]
        tb = L.trial_balance(es)
        self.assertEqual((tb[L.AR], tb[L.CASH]), (D(60), D(40)))
        self.assertEqual(L.profit_and_loss(es)["revenue"], D(100))  # revenue is recognised at the sale, not at payment


class P(unittest.TestCase):
    def test_credit_purchase_payment_and_write_off(self):
        es = [L.purchase_entry_method("200", "credit"), L.supplier_payment_entry("80", "cash"), L.write_off_entry("10")]
        tb = L.trial_balance(es)
        self.assertEqual((tb[L.AP], tb[L.INVENTORY], tb[L.CASH]), (D(-120), D(190), D(-80)))
        self.assertEqual(L.profit_and_loss(es)["net_profit"], D(-10))
        bs = L.balance_sheet(es)
        self.assertEqual(bs["assets"], bs["liabilities"] + bs["equity"])


class A(unittest.TestCase):
    def test_count_gain_and_loss_keep_books_balanced(self):
        es = [L.purchase_entry_method("100", "cash"), L.sale_entry("80", "0", "40", {"cash": "80"}), L.adjustment_gain_entry("5"), L.write_off_entry("2")]
        tb = L.trial_balance(es)
        self.assertEqual(tb[L.INVENTORY], D(100) - D(40) + D(5) - D(2))
        pl = L.profit_and_loss(es)
        self.assertEqual((pl["cogs"], pl["expenses"], pl["net_profit"]), (D(35), D(2), D(43)))


class CF(unittest.TestCase):
    def test_cash_flow_groups_by_kind_and_ignores_non_cash(self):
        es = [("sale", L.sale_entry("100", "0", "60", {"cash": "100"})), ("sale", L.sale_entry("80", "0", "40", {"credit": "80"})),
              ("expense", L.expense_entry("15", "cash")), ("customer_payment", L.customer_payment_entry("40", "bank")),
              ("purchase", L.purchase_entry_method("30", "credit")), ("supplier_payment", L.supplier_payment_entry("30", "cash"))]
        cf = L.cash_flow(es, opening="50")
        self.assertEqual(cf["by_kind"], {"sale": D(100), "expense": D(-15), "customer_payment": D(40), "supplier_payment": D(-30)})
        self.assertEqual((cf["opening"], cf["net_change"], cf["closing"]), (D(50), D(95), D(145)))
    def test_refund_reverses_cash_and_empty_period_is_flat(self):
        e = L.sale_entry("100", "0", "60", {"cash": "100"})
        cf = L.cash_flow([("sale", e), ("refund", L.reverse(e))], opening=10)
        self.assertEqual((cf["net_change"], cf["closing"]), (D(0), D(10)))
        self.assertEqual(L.cash_flow([], 0)["net_change"], D(0))
    def test_cash_flow_agrees_with_the_trial_balance(self):
        es = [("sale", L.sale_entry("100", "10", "60", {"cash": "60", "bank": "50"})), ("expense", L.expense_entry("20", "bank"))]
        tb = L.trial_balance([e for _, e in es])
        self.assertEqual(L.cash_flow(es)["closing"], tb[L.CASH] + tb[L.BANK])


class Manual(unittest.TestCase):
    def test_owner_capital_contribution_balances_the_sheet(self):
        e = L.validate_manual([{"account": "1100", "debit": "500", "credit": ""}, {"account": "3000", "credit": "500.00"}])
        bs = L.balance_sheet([e, L.expense_entry("20", "bank")])
        self.assertEqual((bs["assets"], bs["equity"]), (D(480), D(480)))  # 500 capital less a 20 loss
    def test_rejects_unbalanced_one_sided_and_single_line(self):
        for bad in ([{"account": "1000", "debit": "10"}, {"account": "3000", "credit": "9"}],
                    [{"account": "1000", "debit": "10", "credit": "10"}, {"account": "3000", "credit": "10"}],
                    [{"account": "1000", "debit": "10"}], "nonsense", [{"account": "1000", "debit": "10"}, "x"]):
            with self.assertRaises(L.LedgerError, msg=str(bad)): L.validate_manual(bad)
    def test_control_and_unknown_accounts_are_refused(self):
        for acct in ("1200", "1300", "2000", "9999", "abc"):
            with self.assertRaises(L.LedgerError, msg=acct): L.validate_manual([{"account": acct, "debit": "5"}, {"account": "3000", "credit": "5"}])
    def test_amount_rules(self):
        for bad in ("-5", "1.234", "abc", "NaN", "Infinity"):
            with self.assertRaises(L.LedgerError, msg=bad): L.validate_manual([{"account": "1000", "debit": bad}, {"account": "3000", "credit": "5"}])
    def test_trial_balance_rows_are_balanced_and_named(self):
        es = [L.sale_entry("100", "10", "60", {"cash": "110"}), L.expense_entry("20", "cash")]
        rows, td, tc = L.trial_balance_rows(es)
        self.assertEqual(td, tc)
        self.assertEqual({r["account"]: (r["debit"], r["credit"]) for r in rows}["1000"], (D(90), D(0)))
        self.assertEqual([r["name"] for r in rows if r["account"] == "4000"], ["Sales revenue"])

if __name__ == "__main__":
    unittest.main()
