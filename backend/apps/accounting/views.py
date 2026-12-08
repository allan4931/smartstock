from django.utils.dateparse import parse_datetime
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from django.db.models import Sum
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from common.tenancy import OrgScopedMixin
from . import ledger, reporting, series
from .models import JournalEntry, JournalLine

class ReportViewSet(OrgScopedMixin, viewsets.GenericViewSet):
    """Profit and loss computed from posted journal lines, filtered by ?from= and ?to= (ISO datetimes)."""
    resource = "reports"
    queryset = JournalEntry.objects.all()

    def list(self, request, org_id=None):
        qs = JournalLine.objects.filter(entry__organisation_id=org_id)
        start, end = parse_datetime(request.query_params.get("from", "")), parse_datetime(request.query_params.get("to", ""))
        if start:
            qs = qs.filter(entry__created_at__gte=start)
        if end:
            qs = qs.filter(entry__created_at__lte=end)
        by = {}
        for l in qs.values("entry_id", "account", "debit", "credit"):
            by.setdefault(l["entry_id"], []).append((l["account"], l["debit"], l["credit"]))
        out = {k: str(v) for k, v in ledger.profit_and_loss(list(by.values())).items()}
        upto = JournalLine.objects.filter(entry__organisation_id=org_id, **({"entry__created_at__lte": end} if end else {}))
        allby = {}
        for l in upto.values("entry_id", "account", "debit", "credit"):
            allby.setdefault(l["entry_id"], []).append((l["account"], l["debit"], l["credit"]))
        out["balance_sheet"] = {k: str(v) for k, v in ledger.balance_sheet(list(allby.values())).items()}  # as at the end date
        return Response(out)

    def _window(self, request):
        n = int(request.query_params.get("months", "12") or 12)
        n = n if n in (3, 6, 12) else 12
        end = timezone.now().date()
        y, m = series.month_list(end, n)[0]
        return n, end, end.replace(year=y, month=m, day=1)

    @action(detail=False, methods=["get"])
    def monthly(self, request, org_id=None):
        """Revenue per month for the last 3, 6 or 12 months (UTC calendar months), from posted journal lines."""
        n, end, start = self._window(request)
        qs = JournalLine.objects.filter(entry__organisation_id=org_id, account__startswith="4", entry__created_at__date__gte=start)
        rows = [(c.date(), a, d, cr) for c, a, d, cr in qs.values_list("entry__created_at", "account", "debit", "credit")]
        return Response([{"month": k, "revenue": str(v)} for k, v in series.monthly_revenue(rows, end, n)])

    @action(detail=False, methods=["get"])
    def inventory(self, request, org_id=None):
        """Total units on hand at the end of each month, rebuilt from stock movements (every stock change is a movement)."""
        from inventory.models import StockMovement
        n, end, start = self._window(request)
        mv = StockMovement.objects.filter(organisation_id=org_id)
        opening = mv.filter(created_at__date__lt=start).aggregate(t=Sum("quantity"))["t"] or 0
        rows = [(start - timedelta(days=1), opening)]
        rows += [(c.date(), q) for c, q in mv.filter(created_at__date__gte=start).values_list("created_at", "quantity")]
        return Response([{"month": k, "units": str(v)} for k, v in series.cumulative_units(rows, end, n)])

    @action(detail=False, methods=["get"])
    def trial_balance(self, request, org_id=None):
        rows, debit, credit = reporting.trial_balance(org_id)
        return Response({"rows": rows, "debit": debit, "credit": credit})

    @action(detail=False, methods=["get"])
    def statements(self, request, org_id=None):
        """Profit and loss, balance sheet (as at the end date) and cash flow for ?from=YYYY-MM-DD&to=YYYY-MM-DD (both days included, UTC)."""
        today = timezone.now().date()
        try:
            first = date.fromisoformat(request.query_params.get("from") or today.replace(day=1).isoformat())
            last = date.fromisoformat(request.query_params.get("to") or today.isoformat())
        except ValueError:
            return Response({"detail": "Dates must look like 2026-12-31."}, status=400)
        if last < first or (last - first).days > 3660:
            return Response({"detail": "Choose a valid date range of up to 10 years."}, status=400)
        start = datetime.combine(first, time.min, tzinfo=dt_timezone.utc)
        end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=dt_timezone.utc)
        return Response({"from": first.isoformat(), "to": last.isoformat(),
                         "profit_and_loss": reporting.profit_and_loss(org_id, start, end),
                         "balance_sheet": reporting.balance_sheet(org_id, end),
                         "cash_flow": reporting.cash_flow(org_id, start, end)})
