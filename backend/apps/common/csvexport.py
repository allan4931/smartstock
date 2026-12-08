"""CSV building with protection against spreadsheet formula injection. Pure Python, unit-tested."""
import csv
import io
from datetime import date, datetime
from decimal import Decimal

_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")

def safe_cell(value):
    """Numbers and dates are written as-is (so negative amounts stay numeric); text that a spreadsheet could
    execute as a formula (starts with = + - @) is prefixed with an apostrophe."""
    if value is None:
        return ""
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    text = str(value)
    return "'" + text if text.startswith(_DANGEROUS) else text

def to_csv(headers, rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return "\ufeff" + buf.getvalue()  # BOM so Excel reads UTF-8 correctly
