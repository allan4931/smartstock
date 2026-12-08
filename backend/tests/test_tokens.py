import unittest
from common.tokens import make_token, read_token
from organisations.rules import invite_error

S, WEEK = "secret-key", 7 * 86400

class Tokens(unittest.TestCase):
    def test_round_trip(self):
        t = make_token(S, "verify", {"u": 5, "e": "a@b.co"}, now=1000)
        self.assertEqual(read_token(S, "verify", t, WEEK, now=1500), {"u": 5, "e": "a@b.co"})
    def test_expired_and_future_tokens_are_rejected(self):
        t = make_token(S, "verify", 1, now=1000)
        self.assertIsNone(read_token(S, "verify", t, 100, now=1101))
        self.assertIsNone(read_token(S, "verify", t, 100, now=999))
    def test_purpose_and_secret_must_match(self):
        t = make_token(S, "invite", 1, now=1000)
        self.assertIsNone(read_token(S, "verify", t, WEEK, now=1001))
        self.assertIsNone(read_token("other-secret", "invite", t, WEEK, now=1001))
    def test_tampering_is_detected(self):
        t = make_token(S, "verify", {"u": 5}, now=1000)
        body, sig = t.split(".")
        forged = make_token(S, "verify", {"u": 6}, now=1000).split(".")[0] + "." + sig  # valid body for another user, old signature
        for bad in (forged, body + "." + sig[:-2] + "xx", body, "", "a.b.c", None, 123):
            self.assertIsNone(read_token(S, "verify", bad, WEEK, now=1001), bad)
    def test_token_is_url_safe(self):
        t = make_token(S, "invite", {"i": 123456}, now=1000)
        self.assertRegex(t, r"^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$")

class Invites(unittest.TestCase):
    def test_owner_can_invite_admin_admin_cannot(self):
        self.assertIsNone(invite_error("owner", "x@y.co", "admin"))
        self.assertIsNotNone(invite_error("admin", "x@y.co", "admin"))
        self.assertIsNone(invite_error("admin", "x@y.co", "cashier"))
    def test_nobody_can_invite_an_owner_or_unknown_role(self):
        for role in ("owner", "superuser"): self.assertIsNotNone(invite_error("owner", "x@y.co", role))
    def test_bad_email_and_non_admin_actor(self):
        self.assertIsNotNone(invite_error("owner", "not-an-email", "cashier"))
        self.assertIsNotNone(invite_error("manager", "x@y.co", "cashier"))
if __name__ == "__main__": unittest.main()
