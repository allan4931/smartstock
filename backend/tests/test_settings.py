import unittest
from decimal import Decimal as D
from organisations.settings_rules import clean_settings

class T(unittest.TestCase):
    def test_valid_full_update(self):
        out, err = clean_settings({"name": "  Shop  ", "currency": "usd", "timezone": "Europe/London", "tax_rate": "7.555", "email": "a@b.co"})
        self.assertEqual(err, {})
        self.assertEqual((out["name"], out["currency"], out["timezone"], out["tax_rate"]), ("Shop", "USD", "Europe/London", D("7.56")))
    def test_partial_update_only_touches_given_keys(self):
        out, err = clean_settings({"phone": "123"})
        self.assertEqual((out, err), ({"phone": "123"}, {}))
    def test_each_bad_value_reports_its_own_error(self):
        _, err = clean_settings({"name": " ", "currency": "US", "timezone": "Mars/Base", "tax_rate": "101", "email": "nope"})
        self.assertEqual(set(err), {"name", "currency", "timezone", "tax_rate", "email"})
    def test_tax_rate_rejects_negative_nan_and_text(self):
        for bad in ("-1", "NaN", "abc", "Infinity"):
            self.assertIn("tax_rate", clean_settings({"tax_rate": bad})[1], bad)
    def test_too_long_address(self):
        self.assertIn("address", clean_settings({"address": "x" * 501})[1])
if __name__ == "__main__": unittest.main()
