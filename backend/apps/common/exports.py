from django.db.models import Sum
from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounting.models import JournalEntry
from customers.models import Customer
from expenses.models import Expense
from inventory.models import Product
from organisations.models import AuditLog
from sales.models import Sale
from suppliers.models import Supplier
from datetime import date
from django.utils import timezone
from accounting import reporting
from organisations.models import Organisation
from .csvexport import to_csv
from .pdf import build_pdf
from .tenancy import OrgScopedMixin

MAX_ROWS = 50000
MAX_PDF_ROWS = 2000
PDF_TITLES = {"products": "Inventory report", "sales": "Sales report", "expenses": "Expenses report", "customers": "Customer balances", "suppliers": "Supplier balances", "transactions": "Activity report"}

def pdf_table(kind, rows):
    """Fewer, wider columns than the CSV so the page stays readable."""
    if kind == "products":
        return ["Product (SKU)", "On hand", "Price", "Average cost"], [["%s (%s)" % (r[1], r[0]), r[5].normalize(), r[3], r[4]] for r in rows]
    if kind == "sales":
        return ["Receipt", "Date", "Payment", "Total"], [[r[0] + ("" if r[3] == "completed" else " (%s)" % r[3]), r[1].date(), r[2], r[7]] for r in rows]
    if kind == "expenses":
        return ["Description", "Date", "Paid by", "Amount"], [["%s (%s)" % (r[2], r[1]), r[0].date(), r[3], r[4]] for r in rows]
    if kind in ("customers", "suppliers"):
        return ["Name", "Phone", "Balance"], [[r[0], r[1], r[3]] for r in rows]
    return ["Reference and details", "Date", "Type", "Amount"], [[("%s %s" % (r[2], r[3])).strip(), r[0].date(), r[1], r[4]] for r in rows]


def datasets(org_id):
    org = {"organisation_id": org_id}
    return {
        "products": (["SKU", "Name", "Unit", "Selling price", "Average cost", "On hand", "Minimum level"],
                     Product.objects.filter(**org).order_by("sku").values_list("sku", "name", "unit", "selling_price", "avg_cost", "quantity", "min_level")),
        "sales": (["Receipt", "Date", "Payment", "Status", "Subtotal", "Discount", "Tax", "Total"],
                  Sale.objects.filter(**org).order_by("-id").values_list("number", "created_at", "payment_method", "status", "subtotal", "discount", "tax", "total")),
        "expenses": (["Date", "Category", "Description", "Paid by", "Amount"],
                     Expense.objects.filter(**org).order_by("-id").values_list("created_at", "category", "description", "method", "amount")),
        "customers": (["Name", "Phone", "Email", "Owes"], Customer.objects.filter(**org).order_by("name").values_list("name", "phone", "email", "balance")),
        "suppliers": (["Name", "Phone", "Email", "You owe"], Supplier.objects.filter(**org).order_by("name").values_list("name", "phone", "email", "balance")),
        "transactions": (["Date", "Type", "Reference", "Details", "Amount"],
                         JournalEntry.objects.filter(**org).annotate(total=Sum("lines__debit")).order_by("-id").values_list("created_at", "kind", "reference", "memo", "total")),
    }

class ExportViewSet(OrgScopedMixin, viewsets.GenericViewSet):
    """GET /export/<kind>/ downloads a CSV. Needs the reports.export permission and is written to the audit log."""
    resource = "reports"

    @action(detail=False, methods=["get"], url_path=r"(?P<kind>[a-z_]+)")
    def download(self, request, org_id=None, kind=None):
        sets = datasets(org_id)
        if kind not in sets:
            return Response({"detail": "Unknown export."}, status=404)
        headers, rows = sets[kind]
        AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="export." + kind)
        resp = HttpResponse(to_csv(headers, rows[:MAX_ROWS]), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="smartstock-%s.csv"' % kind
        return resp

    @action(detail=False, methods=["get"], url_path=r"pdf/(?P<kind>[a-z_]+)")
    def pdf(self, request, org_id=None, kind=None):
        """GET /export/pdf/<kind>/ : a PDF report. kind is statements (needs ?from=&to=) or one of the CSV kinds. Needs reports.export; audited."""
        org = Organisation.objects.get(pk=org_id)
        today = timezone.now().date()
        if kind == "statements":
            try:
                first = date.fromisoformat(request.query_params.get("from") or today.replace(day=1).isoformat())
                last = date.fromisoformat(request.query_params.get("to") or today.isoformat())
            except ValueError:
                return Response({"detail": "Dates must look like 2026-12-31."}, status=400)
            if last < first or (last - first).days > 3660:
                return Response({"detail": "Choose a valid date range of up to 10 years."}, status=400)
            title, sub, sections = "Financial statements", "%s to %s" % (first, last), reporting.statement_sections(org_id, first, last)
        else:
            sets = datasets(org_id)
            if kind not in sets:
                return Response({"detail": "Unknown export."}, status=404)
            rows = list(sets[kind][1][:MAX_PDF_ROWS + 1])
            more = len(rows) > MAX_PDF_ROWS
            headers, body = pdf_table(kind, rows[:MAX_PDF_ROWS])
            title, sub = PDF_TITLES[kind], "As at %s" % today
            sections = [{"headers": headers, "rows": body, "note": "Showing the first %d rows. Use the CSV export for everything." % MAX_PDF_ROWS if more else ""}]
        AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="export.pdf." + kind)
        data = build_pdf("%s: %s" % (org.name, title), "%s · currency %s · generated %s" % (sub, org.currency, today), sections)
        resp = HttpResponse(data, content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="smartstock-%s.pdf"' % kind
        return resp
