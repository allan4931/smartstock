import unittest
from decimal import Decimal as D
from accounting import ledger
from sales.calc import compute_sale, resolve_payments

class T(unittest.TestCase):
    def test_totals_with_tax_and_discount(self):
        t = compute_sale([(2, "10.00", "6.00"), (1, "5.50", "3.00")], 10, 10)
        self.assertEqual((t["subtotal"], t["discount"], t["net"], t["tax"], t["total"], t["cogs"]),
                         (D("25.50"), D("2.55"), D("22.95"), D("2.30"), D("25.25"), D("15.00")))
    def test_rounding_half_up(self):
        self.assertEqual(compute_sale([(1, "0.05", "0")], 10)["tax"], D("0.01"))
    def test_bad_discount(self):
        with self.assertRaises(ValueError): compute_sale([(1, "1", "0")], 0, 101)
    def test_sale_posts_balanced_entry_and_profit(self):
        t = compute_sale([(3, "20.00", "12.00")], 5, 0)
        e = ledger.sale_entry(t["net"], t["tax"], t["cogs"], {"bank": t["total"]})
        pl = ledger.profit_and_loss([e])
        self.assertEqual((pl["revenue"], pl["gross_profit"], t["total"]), (D(60), D(24), D("63.00")))

class R(unittest.TestCase):
    def test_refund_cancels_profit_and_keeps_trial_balance(self):
        t = compute_sale([(2, "50.00", "30.00")], 10, 0)
        e = ledger.sale_entry(t["net"], t["tax"], t["cogs"], {"cash": t["total"]})
        pl = ledger.profit_and_loss([e, ledger.reverse(e)])
        self.assertEqual((pl["revenue"], pl["gross_profit"], pl["net_profit"]), (D(0), D(0), D(0)))


class SP(unittest.TestCase):
    def test_single_payment_takes_the_total(self):
        self.assertEqual(resolve_payments("52.20", [{"method": "cash"}]), [("cash", D("52.20"))])
    def test_split_with_remainder(self):
        self.assertEqual(resolve_payments("52.20", [{"method": "cash", "amount": "30"}, {"method": "card"}]), [("cash", D("30.00")), ("card", D("22.20"))])
    def test_explicit_amounts_must_match_exactly(self):
        self.assertEqual(sum(a for _, a in resolve_payments("10", [{"method": "cash", "amount": "4"}, {"method": "card", "amount": "6"}])), D(10))
        with self.assertRaises(ValueError): resolve_payments("10", [{"method": "cash", "amount": "4"}, {"method": "card", "amount": "5"}])
    def test_same_method_is_merged(self):
        self.assertEqual(resolve_payments("10", [{"method": "cash", "amount": "3"}, {"method": "cash"}]), [("cash", D("10.00"))])
    def test_rejects_bad_input(self):
        for bad in ([], [{"method": "bitcoin"}], [{"method": "cash", "amount": "-1"}, {"method": "card"}], [{"method": "cash", "amount": "abc"}, {"method": "card"}],
                    [{"method": "cash"}, {"method": "card"}], [{"method": "cash", "amount": "10"}, {"method": "card"}], [{"method": "cash", "amount": "0"}, {"method": "card"}]):
            with self.assertRaises(ValueError, msg=str(bad)): resolve_payments("10", bad)
    def test_split_sale_posts_balanced_entry_with_credit_part(self):
        t = compute_sale([(2, "50.00", "30.00")], 10, 0)
        pays = resolve_payments(t["total"], [{"method": "cash", "amount": "40"}, {"method": "credit"}])
        e = ledger.sale_entry(t["net"], t["tax"], t["cogs"], {{"cash": "cash", "card": "bank", "credit": "credit"}[m]: a for m, a in pays})
        tb = ledger.trial_balance([e])
        self.assertEqual((tb[ledger.CASH], tb[ledger.AR]), (D("40.00"), D("70.00")))

if __name__ == "__main__": unittest.main()
