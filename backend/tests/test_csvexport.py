import csv, io, unittest
from datetime import datetime
from decimal import Decimal as D
from common.csvexport import safe_cell, to_csv

class T(unittest.TestCase):
    def test_formula_text_is_neutralised(self):
        for bad in ("=1+1", "+cmd", "-2+3", "@SUM(A1)", "\tx"):
            self.assertTrue(safe_cell(bad).startswith("'"), bad)
    def test_numbers_stay_numeric_even_when_negative(self):
        self.assertEqual(safe_cell(D("-15.00")), "-15.00")
        self.assertEqual(safe_cell(7), "7")
    def test_none_dates_and_plain_text(self):
        self.assertEqual(safe_cell(None), "")
        self.assertEqual(safe_cell(datetime(2026, 12, 5, 10, 0)), "2026-12-05T10:00:00")
        self.assertEqual(safe_cell("Rent"), "Rent")
    def test_round_trip_with_commas_quotes_newlines_and_unicode(self):
        data = to_csv(["Name", "Amount"], [['Café "Bon", Ltd\nAnnex', D("1.50")], ["=evil()", D("-2.00")]])
        self.assertTrue(data.startswith("\ufeff"))
        rows = list(csv.reader(io.StringIO(data.lstrip("\ufeff"))))
        self.assertEqual(rows[0], ["Name", "Amount"])
        self.assertEqual(rows[1], ['Café "Bon", Ltd\nAnnex', "1.50"])
        self.assertEqual(rows[2], ["'=evil()", "-2.00"])
if __name__ == "__main__": unittest.main()
