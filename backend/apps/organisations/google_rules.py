"""Decisions for Google sign-in. Pure Python, unit-tested. The signature, expiry and audience are verified by Google's
own library on the server (see google.py); these checks are a second, defensive layer plus the account-linking policy."""
import time

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")

def check_claims(claims, client_id, now=None):
    """Returns (email, display_name) or raises ValueError. Refuses tokens for other apps, other issuers, unverified or missing emails, expired tokens."""
    if not isinstance(claims, dict) or not client_id:
        raise ValueError("bad token")
    if claims.get("aud") != client_id:
        raise ValueError("token was issued for a different app")
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise ValueError("wrong issuer")
    if claims.get("email_verified") not in (True, "true"):
        raise ValueError("email not verified by Google")
    email = str(claims.get("email") or "").strip().lower()
    if "@" not in email or len(email) > 254:
        raise ValueError("no usable email")
    exp = claims.get("exp")
    if exp is not None and float(exp) < (time.time() if now is None else now):
        raise ValueError("expired")
    return email, str(claims.get("name") or "").strip()[:150]

def link_policy(existing_email_verified):
    """An existing account with this email may be signed in through Google because Google verified the address.
    If that account's own email was never verified, someone else may have created it with this address and set a password
    they know, so the password is cleared when linking ("pre-hijacking" protection)."""
    return "link" if existing_email_verified else "link_and_reset"
