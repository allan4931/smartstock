import unittest
from organisations.rules import GRANTABLE, ROLE_PERMS, can_manage, clean_extra_perms, has_permission, role_grants

class T(unittest.TestCase):
    def test_wildcards_and_exact_grants(self):
        self.assertTrue(has_permission("owner", [], "anything.at_all"))
        self.assertTrue(has_permission("manager", [], "stock.create"))      # stock.* from the role
        self.assertFalse(has_permission("cashier", [], "sales.refund"))
        self.assertTrue(has_permission("cashier", ["sales.refund"], "sales.refund"))
        self.assertFalse(has_permission("cashier", ["sales.refund"], "sales.discount"))
        self.assertFalse(has_permission("nobody", None, "sales.view"))
    def test_extra_permission_cannot_reach_team_or_settings_powers(self):
        for restricted in ("members.edit", "members.approve", "members.invite", "settings.edit", "audit.view", "*", "sales.*"):
            with self.assertRaises(ValueError, msg=restricted): clean_extra_perms([restricted])
        self.assertFalse(any(p.startswith(("members.", "settings.", "audit.")) for p in GRANTABLE))
    def test_clean_extra_perms_dedupes_sorts_and_rejects_bad_input(self):
        self.assertEqual(clean_extra_perms(["sales.refund", "sales.discount", "sales.refund"]), ["sales.discount", "sales.refund"])
        self.assertEqual(clean_extra_perms([]), [])
        for bad in ("sales.refund", None, [1], [["sales.refund"]], ["nope.view"]):
            with self.assertRaises(ValueError, msg=str(bad)): clean_extra_perms(bad)
    def test_role_grants_match_the_role_table(self):
        self.assertEqual(role_grants("owner"), sorted(GRANTABLE))
        self.assertIn("sales.create", role_grants("cashier")); self.assertNotIn("reports.export", role_grants("manager"))
        self.assertIn("reports.export", role_grants("accountant"))
        self.assertEqual(set(role_grants("cashier")) - GRANTABLE, set())
    def test_every_role_resolves_and_admin_rules_still_hold(self):
        for r in ROLE_PERMS: self.assertIsInstance(role_grants(r), list)
        self.assertFalse(can_manage("admin", "admin")); self.assertTrue(can_manage("owner", "admin"))

    def test_effective_perms_combines_role_and_extras(self):
        from organisations.rules import effective_perms
        self.assertEqual(effective_perms("cashier", []), ["customers.view", "products.view", "sales.create", "sales.view"])
        self.assertIn("sales.refund", effective_perms("cashier", ["sales.refund"]))
        self.assertEqual(effective_perms("owner", []), sorted(GRANTABLE))
        self.assertIn("stock.view", effective_perms("stock_controller", []))

if __name__ == "__main__": unittest.main()
