"""Validation for business settings. Pure Python (plus stdlib zoneinfo), unit-tested."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from zoneinfo import ZoneInfo

LIMITS = {"name": 200, "business_type": 80, "email": 254, "phone": 40, "country": 80, "address": 500}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def clean_settings(data):
    """Returns (cleaned, errors). Only keys present in `data` are validated, so partial updates work."""
    out, errors = {}, {}
    for key, limit in LIMITS.items():
        if key not in data:
            continue
        value = str(data[key] or "").strip()
        if key == "name" and not value:
            errors[key] = "Business name is required."
        elif len(value) > limit:
            errors[key] = "Too long (maximum %d characters)." % limit
        elif key == "email" and value and not EMAIL.match(value):
            errors[key] = "Enter a valid email address."
        else:
            out[key] = value
    if "currency" in data:
        c = str(data["currency"] or "").strip().upper()
        if re.fullmatch(r"[A-Z]{3}", c):
            out["currency"] = c
        else:
            errors["currency"] = "Use a 3-letter currency code such as USD."
    if "timezone" in data:
        tz = str(data["timezone"] or "").strip()
        try:
            ZoneInfo(tz)
            out["timezone"] = tz
        except Exception:  # unknown name, bad characters, empty string
            errors["timezone"] = "Unknown time zone, for example Europe/London."
    if "tax_rate" in data:
        try:
            rate = Decimal(str(data["tax_rate"]))
            if not rate.is_finite() or rate < 0 or rate > 100:
                raise InvalidOperation
            out["tax_rate"] = rate.quantize(Decimal("0.01"), ROUND_HALF_UP)
        except (InvalidOperation, ValueError):
            errors["tax_rate"] = "Tax rate must be between 0 and 100."
    return out, errors
