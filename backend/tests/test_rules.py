import unittest
from organisations.rules import can_assign, can_manage

class T(unittest.TestCase):
    def test_owner_can_make_admin_but_not_another_owner(self):
        self.assertTrue(can_assign("owner", "cashier", "admin"))
        self.assertFalse(can_assign("owner", "cashier", "owner"))
    def test_admin_cannot_touch_admins_or_owner(self):
        self.assertFalse(can_assign("admin", "cashier", "admin"))
        self.assertFalse(can_assign("admin", "admin", "cashier"))
        self.assertFalse(can_assign("admin", "owner", "cashier"))
        self.assertTrue(can_assign("admin", "cashier", "manager"))
    def test_non_admins_cannot_assign(self):
        self.assertFalse(can_assign("manager", "cashier", "cashier"))
    def test_unknown_role_rejected(self):
        self.assertFalse(can_assign("owner", "cashier", "superuser"))
    def test_manage_rules(self):
        self.assertTrue(can_manage("owner", "admin"))
        self.assertFalse(can_manage("admin", "admin"))
        self.assertFalse(can_manage("admin", "owner"))
        self.assertFalse(can_manage("cashier", "cashier"))

if __name__ == "__main__": unittest.main()
