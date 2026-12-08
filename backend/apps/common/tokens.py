"""Signed, expiring link tokens (HMAC-SHA256, standard library only). Pure Python, unit-tested.
A token is bound to a purpose, so a password-reset or invite token can never be used as a verification token."""
import base64
import hashlib
import hmac
import json
import time

def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

def _sign(secret, purpose, body):
    return _b64(hmac.new(secret.encode(), (purpose + "." + body).encode(), hashlib.sha256).digest())

def make_token(secret, purpose, data, now=None):
    payload = json.dumps({"p": purpose, "d": data, "t": int(time.time() if now is None else now)}, separators=(",", ":"), sort_keys=True)
    body = _b64(payload.encode())
    return body + "." + _sign(secret, purpose, body)

def read_token(secret, purpose, token, max_age, now=None):
    """Returns the data, or None for any problem (bad format, wrong purpose, tampered, expired, from the future)."""
    try:
        body, sig = str(token).split(".")
        if not hmac.compare_digest(sig, _sign(secret, purpose, body)):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        age = (time.time() if now is None else now) - payload["t"]
        if payload["p"] != purpose or age < 0 or age > max_age:
            return None
        return payload["d"]
    except Exception:
        return None
