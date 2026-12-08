import uuid
from decimal import Decimal as D, InvalidOperation
from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounting import ledger
from accounting.services import post_entry
from common.tenancy import OrgScopedMixin
from .models import Supplier, SupplierPayment

class SupplierViewSet(OrgScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    resource = "suppliers"
    queryset = Supplier.objects.all()

    def list(self, request, org_id=None):
        return Response(list(self.get_queryset().order_by("name").values("id", "name", "phone", "email", "balance")))

    def create(self, request, org_id=None):
        name = (request.data.get("name") or "").strip()
        if not name:
            return Response({"detail": "Enter the supplier's name."}, status=400)
        s = Supplier.objects.create(organisation_id=org_id, name=name[:200], phone=(request.data.get("phone") or "")[:40])
        return Response({"id": s.id}, status=201)

    @action(detail=True, methods=["post"])
    def payment(self, request, org_id=None, pk=None):
        """We pay a supplier: Dr accounts payable, Cr cash/bank. Cannot exceed what we owe."""
        method = request.data.get("method")
        try:
            amount = D(str(request.data.get("amount")))
        except InvalidOperation:
            amount = D(0)
        if method not in ("cash", "bank") or amount <= 0:
            return Response({"detail": "Enter an amount and choose cash or bank."}, status=400)
        with transaction.atomic():
            s = Supplier.objects.select_for_update().filter(organisation_id=org_id, pk=pk).first()
            if not s:
                return Response({"detail": "Supplier not found."}, status=404)
            if amount > s.balance:
                return Response({"detail": "That is more than you owe this supplier."}, status=400)
            ref = "SP-" + uuid.uuid4().hex[:8].upper()
            post_entry(org_id, ledger.supplier_payment_entry(amount, method), "supplier_payment", ref, request.user, memo="Payment to " + s.name)
            SupplierPayment.objects.create(organisation_id=org_id, supplier=s, amount=amount, method=method, reference=ref, created_by=request.user)
            s.balance -= amount
            s.save(update_fields=["balance"])
        return Response({"balance": s.balance})
