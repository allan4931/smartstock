import uuid
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from common.tenancy import OrgScopedMixin
from organisations.models import AuditLog
from . import ledger
from .models import JournalEntry
from .services import post_entry

class JournalViewSet(OrgScopedMixin, viewsets.GenericViewSet):
    """General ledger view and manual journal entries (accountants, admins and owners)."""
    resource = "accounting"
    queryset = JournalEntry.objects.all()

    def list(self, request, org_id=None):
        qs = JournalEntry.objects.filter(organisation_id=org_id).order_by("-id").prefetch_related("lines")
        account = request.query_params.get("account")
        if account:
            qs = qs.filter(lines__account=account).distinct()
        return Response([{"id": e.id, "kind": e.kind, "reference": e.reference, "memo": e.memo, "created_at": e.created_at,
                          "lines": [{"account": l.account, "name": ledger.CHART.get(l.account, l.account), "debit": l.debit, "credit": l.credit} for l in e.lines.all()]}
                         for e in qs[:100]])

    def create(self, request, org_id=None):
        memo = str(request.data.get("memo") or "").strip()
        if not memo or len(memo) > 200:
            return Response({"detail": "Describe the entry in up to 200 characters."}, status=400)
        try:
            lines = ledger.validate_manual(request.data.get("lines"))
        except ledger.LedgerError as e:
            return Response({"detail": str(e)}, status=400)
        ref = "J-" + uuid.uuid4().hex[:8].upper()
        post_entry(org_id, lines, "manual", ref, request.user, memo=memo)
        AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="journal.posted", detail={"reference": ref})
        return Response({"reference": ref}, status=201)

    @action(detail=False, methods=["get"])
    def accounts(self, request, org_id=None):
        """Accounts that can be used in a manual entry."""
        return Response([{"account": a, "name": n} for a, n in ledger.CHART.items() if a not in ledger.CONTROL_ACCOUNTS])
