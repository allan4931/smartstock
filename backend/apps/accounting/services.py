from django.db import transaction
from . import ledger
from .models import JournalEntry, JournalLine

@transaction.atomic
def post_entry(org_id, lines, kind, reference, user, memo="", reverses=None):
    """Validates that the entry balances, then stores it. Posted entries are corrected by reversal only."""
    ledger.validate(lines)
    e = JournalEntry.objects.create(organisation_id=org_id, kind=kind, reference=reference, memo=memo, reverses=reverses, created_by=user)
    JournalLine.objects.bulk_create([JournalLine(entry=e, account=a, debit=d, credit=c) for a, d, c in lines])
    return e
