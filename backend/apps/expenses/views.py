import uuid
from decimal import Decimal as D, InvalidOperation
from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.response import Response
from accounting import ledger
from accounting.models import JournalEntry
from accounting.services import post_entry
from common.tenancy import OrgScopedMixin
from .models import Expense

class ExpenseViewSet(OrgScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    resource = "expenses"
    queryset = Expense.objects.all()

    def list(self, request, org_id=None):
        return Response(list(self.get_queryset().order_by("-id")[:200].values("id", "category", "description", "amount", "method", "created_at")))

    def create(self, request, org_id=None):
        d = request.data
        method = d.get("method")
        if method not in ledger.PAY_ACCOUNT_EXP or not (d.get("description") or "").strip():
            return Response({"detail": "Enter a description and choose how it was paid."}, status=400)
        try:
            amount = D(str(d.get("amount")))
            ref = "E-" + uuid.uuid4().hex[:8].upper()
            with transaction.atomic():
                post_entry(org_id, ledger.expense_entry(amount, method), "expense", ref, request.user, memo=d["description"][:200])
                e = Expense.objects.create(organisation_id=org_id, category=(d.get("category") or "General")[:80], description=d["description"][:200],
                                           amount=amount, method=method, reference=ref, created_by=request.user)
        except (InvalidOperation, ledger.LedgerError):
            return Response({"detail": "Enter an amount greater than zero."}, status=400)
        return Response({"id": e.id, "reference": ref}, status=201)

class TransactionViewSet(OrgScopedMixin, viewsets.GenericViewSet):
    """Every posted journal entry (sales, refunds, expenses, ...) in one read-only list."""
    resource = "transactions"
    queryset = JournalEntry.objects.all()

    def list(self, request, org_id=None):
        out = []
        for e in self.get_queryset().order_by("-id")[:200].prefetch_related("lines"):
            out.append({"id": e.id, "kind": e.kind, "reference": e.reference, "memo": e.memo, "created_at": e.created_at,
                        "amount": str(sum(l.debit for l in e.lines.all()))})
        return Response(out)
