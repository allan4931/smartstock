from django.db import IntegrityError
from django.db.models import Prefetch
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from common.tenancy import OrgScopedMixin
from organisations.models import Organisation
from sales.calc import q
from .models import Sale, SaleItem
from .services import SaleError, complete_sale, refund_sale

class SaleViewSet(OrgScopedMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    resource = "sales"
    queryset = Sale.objects.all()

    def list(self, request, org_id=None):
        items = SaleItem.objects.select_related("product__category")
        sales = self.get_queryset().select_related("customer").prefetch_related(
            Prefetch("items", queryset=items)
        ).order_by("-id")[:100]
        rows = []
        for sale in sales:
            sale_items = list(sale.items.all())
            categories = sorted({
                item.product.category.name
                for item in sale_items
                if item.product.category_id
            })
            rows.append({
                "id": sale.id,
                "number": sale.number,
                "total": sale.total,
                "payment_method": sale.payment_method,
                "status": sale.status,
                "created_at": sale.created_at,
                "customer": sale.customer.name if sale.customer else "",
                "categories": categories,
                "items_count": len(sale_items),
                "item_names": [item.product.name for item in sale_items],
            })
        return Response(rows)

    def create(self, request, org_id=None):
        discount = request.data.get("discount_pct") or 0
        if float(discount) > 0 and not request.membership.can("sales.discount"):
            return Response({"detail": "You do not have permission to give discounts."}, status=403)
        pays = request.data.get("payments") or [{"method": request.data.get("payment_method")}]
        if not isinstance(pays, list) or not all(isinstance(p, dict) for p in pays):
            return Response({"detail": "Invalid payments."}, status=400)
        if any(p.get("method") == "credit" for p in pays) and not request.membership.can("sales.credit"):
            return Response({"detail": "You do not have permission to sell on credit."}, status=403)
        org = Organisation.objects.get(pk=org_id)  # org_id already verified against the user's membership
        try:
            sale, created = complete_sale(org, request.user, request.data.get("items", []), pays,
                                          discount, request.data.get("client_id"), request.data.get("customer"))
        except (SaleError, ValueError) as e:
            return Response({"detail": str(e)}, status=400)
        except IntegrityError:  # two identical submissions raced; the unique client_id kept only one
            sale = Sale.objects.filter(organisation=org, client_id=request.data.get("client_id")).first()
            if not sale:
                raise
            created = False
        return Response({"id": sale.id, "number": sale.number, "subtotal": sale.subtotal, "discount": sale.discount, "tax": sale.tax,
                         "total": sale.total, "duplicate": not created}, status=201 if created else 200)

    @action(detail=True, methods=["post"])
    def refund(self, request, org_id=None, pk=None):
        if not request.membership.can("sales.refund"):
            return Response({"detail": "You do not have permission to refund sales."}, status=403)
        try:
            sale = refund_sale(Organisation.objects.get(pk=org_id), request.user, pk)
        except SaleError as e:
            return Response({"detail": str(e)}, status=400)
        return Response({"number": sale.number, "status": sale.status})

    def retrieve(self, request, org_id=None, pk=None):
        sale = self.get_queryset().select_related("customer", "created_by").prefetch_related("items__product", "payments").filter(pk=pk).first()
        if not sale:
            return Response({"detail": "Sale not found."}, status=404)
        org = Organisation.objects.get(pk=org_id)
        return Response({
            "id": sale.id, "number": sale.number, "created_at": sale.created_at, "status": sale.status,
            "payment_method": sale.payment_method, "subtotal": sale.subtotal, "discount": sale.discount, "tax": sale.tax, "total": sale.total,
            "payments": [{"method": p.method, "amount": p.amount} for p in sale.payments.all()],
            "customer": sale.customer.name if sale.customer else "",
            "served_by": (sale.created_by.email.split("@")[0] if sale.created_by else ""),
            "business": {"name": org.name, "address": org.address, "phone": org.phone, "currency": org.currency},
            "items": [{"name": i.product.name, "quantity": i.quantity, "unit_price": i.unit_price, "line_total": q(i.quantity * i.unit_price)} for i in sale.items.all()],
        })
