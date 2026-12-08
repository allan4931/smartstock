import unittest
from datetime import date
from decimal import Decimal as D
from accounting.series import cumulative_units, month_list, monthly_revenue

class T(unittest.TestCase):
    def test_month_list_crosses_year(self):
        self.assertEqual(month_list(date(2026, 2, 10), 4), [(2025, 11), (2025, 12), (2026, 1), (2026, 2)])
    def test_revenue_per_month_and_refund_reduces_it(self):
        rows = [(date(2026, 5, 3), "4000", D(0), D(100)), (date(2026, 5, 9), "4000", D(30), D(0)),  # refund
                (date(2026, 6, 1), "4000", D(0), D(50)), (date(2026, 6, 1), "1000", D(50), D(0)),  # non-revenue line ignored
                (date(2025, 1, 1), "4000", D(0), D(999))]  # outside window
        self.assertEqual(monthly_revenue(rows, date(2026, 6, 15), 3), [("2026-04", D(0)), ("2026-05", D(70)), ("2026-06", D(50))])
    def test_units_include_opening_balance_and_carry_forward(self):
        rows = [(date(2026, 1, 5), D(10)), (date(2026, 4, 2), D(5)), (date(2026, 5, 2), D(-3)), (date(2026, 7, 1), D(100))]
        self.assertEqual(cumulative_units(rows, date(2026, 5, 20), 3), [("2026-03", D(10)), ("2026-04", D(15)), ("2026-05", D(12))])
if __name__ == "__main__": unittest.main()
