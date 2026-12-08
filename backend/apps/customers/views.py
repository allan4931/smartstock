import uuid
from decimal import Decimal as D, InvalidOperation
from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from accounting import ledger
from accounting.services import post_entry
from common.tenancy import OrgScopedMixin
from .models import Customer, CustomerPayment

class CustomerViewSet(OrgScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    resource = "customers"
    queryset = Customer.objects.all()

    def list(self, request, org_id=None):
        return Response(list(self.get_queryset().order_by("name").values("id", "name", "phone", "email", "balance")))

    def create(self, request, org_id=None):
        name = (request.data.get("name") or "").strip()
        if not name:
            return Response({"detail": "Enter the customer's name."}, status=400)
        c = Customer.objects.create(organisation_id=org_id, name=name[:200], phone=(request.data.get("phone") or "")[:40])
        return Response({"id": c.id}, status=201)

    @action(detail=True, methods=["post"])
    def payment(self, request, org_id=None, pk=None):
        """Customer pays off part or all of what they owe: Dr cash/bank, Cr accounts receivable."""
        method = request.data.get("method")
        try:
            amount = D(str(request.data.get("amount")))
        except InvalidOperation:
            amount = D(0)
        if method not in ("cash", "bank") or amount <= 0:
            return Response({"detail": "Enter an amount and choose cash or bank."}, status=400)
        with transaction.atomic():
            c = Customer.objects.select_for_update().filter(organisation_id=org_id, pk=pk).first()
            if not c:
                return Response({"detail": "Customer not found."}, status=404)
            if amount > c.balance:
                return Response({"detail": "That is more than the customer owes."}, status=400)
            ref = "P-" + uuid.uuid4().hex[:8].upper()
            post_entry(org_id, ledger.customer_payment_entry(amount, method), "customer_payment", ref, request.user, memo="Payment from " + c.name)
            CustomerPayment.objects.create(organisation_id=org_id, customer=c, amount=amount, method=method, reference=ref, created_by=request.user)
            c.balance -= amount
            c.save(update_fields=["balance"])
        return Response({"balance": c.balance})
