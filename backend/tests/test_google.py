import unittest
from organisations.google_rules import check_claims, link_policy

CID = "123.apps.googleusercontent.com"
def claims(**kw):
    c = {"aud": CID, "iss": "https://accounts.google.com", "email": "Ann@Example.com", "email_verified": True, "name": "Ann", "exp": 2000}
    c.update(kw); return c

class T(unittest.TestCase):
    def test_valid_token_returns_lowercase_email_and_name(self):
        self.assertEqual(check_claims(claims(), CID, now=1000), ("ann@example.com", "Ann"))
        self.assertEqual(check_claims(claims(iss="accounts.google.com", email_verified="true"), CID, now=1000)[0], "ann@example.com")
    def test_token_for_another_app_is_refused(self):
        with self.assertRaises(ValueError): check_claims(claims(aud="someone-elses-app"), CID, now=1000)
    def test_wrong_issuer_unverified_email_and_expiry_are_refused(self):
        for bad in (claims(iss="https://evil.example"), claims(email_verified=False), claims(email_verified="false"), claims(email_verified=None),
                    claims(email=""), claims(email="no-at-sign"), claims(exp=999)):
            with self.assertRaises(ValueError, msg=str(bad)): check_claims(bad, CID, now=1000)
    def test_bad_input_and_missing_client_id(self):
        for c, cid in ((None, CID), ("x", CID), ({}, CID), (claims(), "")):
            with self.assertRaises(ValueError): check_claims(c, cid, now=1000)
    def test_linking_policy_clears_the_password_only_when_the_account_was_never_verified(self):
        self.assertEqual(link_policy(True), "link")
        self.assertEqual(link_policy(False), "link_and_reset")
    def test_name_is_trimmed_and_capped(self):
        self.assertEqual(len(check_claims(claims(name="x" * 400), CID, now=1000)[1]), 150)
if __name__ == "__main__": unittest.main()
