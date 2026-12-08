from decimal import Decimal as D, InvalidOperation
from django.db import transaction
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from common.tenancy import OrgScopedMixin
from accounting import ledger
from accounting.services import post_entry
from sales.calc import q
from suppliers.models import Supplier
from .models import Category, Product, StockMovement
from .services import StockError, adjust_to, record_movement

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        exclude = ["organisation"]
        read_only_fields = ["quantity", "avg_cost"]  # stock changes only through recorded movements

    def validate_category(self, value):
        # the default field would accept any organisation's category; only this organisation's may be used
        if value is not None and value.organisation_id != int(self.context["view"].kwargs["org_id"]):
            raise serializers.ValidationError("Unknown category.")
        return value

    def validate_sku(self, value):
        org_id = self.context["view"].kwargs["org_id"]
        clash = Product.objects.filter(organisation_id=org_id, sku=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("A product with this SKU already exists.")
        return value

class ProductViewSet(OrgScopedMixin, viewsets.ModelViewSet):
    resource = "products"
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]  # no DELETE: archive instead

    @action(detail=True, methods=["post"], url_path="movements")
    def movement(self, request, org_id=None, pk=None):
        """Every stock change also posts to the accounts, so inventory in the ledger matches stock on hand."""
        d = request.data
        kind = d.get("kind", "receipt")
        if not request.membership.can("stock.create"):
            return Response(status=403)
        try:
            if kind not in ("receipt", "adjustment", "damage", "expired", "lost", "usage", "sample"):
                raise StockError("Unknown movement type.")
            qty = counted = None
            if kind == "adjustment":
                counted = D(str(d["counted"]))
                if counted < 0:
                    raise ValueError
            else:
                qty = D(str(d["quantity"]))
                if qty <= 0:
                    raise ValueError
            with transaction.atomic():
                if kind == "receipt":
                    pay = d.get("payment")
                    if pay not in ledger.PAY_ACCOUNT_EXP:
                        raise StockError("Choose how the stock was paid for.")
                    supplier = None
                    if pay == "credit":
                        supplier = Supplier.objects.select_for_update().filter(organisation_id=org_id, pk=d.get("supplier") or 0).first()
                        if not supplier:
                            raise StockError("Choose a supplier for stock bought on credit.")
                    mv = record_movement(org_id, pk, "receipt", qty, request.user, unit_cost=D(str(d["unit_cost"])), reference=d.get("reference", ""))
                    amount = q(qty * mv.unit_cost)
                    post_entry(org_id, ledger.purchase_entry_method(amount, pay), "purchase", d.get("reference") or "PUR-%d" % mv.pk, request.user)
                    if supplier:
                        supplier.balance += amount
                        supplier.save(update_fields=["balance"])
                elif kind == "adjustment":
                    mv = adjust_to(org_id, pk, counted, request.user, d.get("reason", ""))
                    value = q(abs(mv.quantity) * mv.unit_cost)
                    if value > 0:
                        entry = ledger.adjustment_gain_entry(value) if mv.quantity > 0 else ledger.write_off_entry(value)
                        post_entry(org_id, entry, "stock_adjustment", "ADJ-%d" % mv.pk, request.user, memo=d.get("reason", "")[:200])
                else:
                    mv = record_movement(org_id, pk, kind, -qty, request.user, reason=d.get("reason", ""))
                    loss = q(qty * mv.unit_cost)
                    if loss > 0:
                        post_entry(org_id, ledger.write_off_entry(loss), "write_off", "WO-%d" % mv.pk, request.user, memo=d.get("reason", "")[:200])
        except Product.DoesNotExist:
            return Response({"detail": "Product not found."}, status=404)
        except (StockError, ledger.LedgerError) as e:
            return Response({"detail": str(e)}, status=400)
        except (KeyError, InvalidOperation, ValueError):
            return Response({"detail": "Enter a valid quantity and unit cost (above zero)."}, status=400)
        return Response({"new_balance": mv.new_balance}, status=201)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "archived"]

    def validate_name(self, value):
        value = value.strip()
        clash = Category.objects.filter(organisation_id=self.context["view"].kwargs["org_id"], name__iexact=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if not value or clash.exists():
            raise serializers.ValidationError("Enter a category name that is not already used.")
        return value

class CategoryViewSet(OrgScopedMixin, viewsets.ModelViewSet):
    resource = "categories"
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    http_method_names = ["get", "post", "patch", "head", "options"]  # archive, never delete


class StockMovementViewSet(OrgScopedMixin, viewsets.GenericViewSet):
    """Every stock movement, newest first: type, quantity, balance before and after, reference, who and when. ?product=<id> filters."""
    resource = "stock"
    queryset = StockMovement.objects.all()

    def list(self, request, org_id=None):
        qs = StockMovement.objects.filter(organisation_id=org_id).select_related("product", "user").order_by("-id")
        pid = request.query_params.get("product", "")
        if pid.isdigit():
            qs = qs.filter(product_id=int(pid))
        return Response([{"id": m.id, "created_at": m.created_at, "product": m.product.name, "product_id": m.product_id, "kind": m.kind,
                          "quantity": m.quantity, "previous_balance": m.previous_balance, "new_balance": m.new_balance,
                          "reference": m.reference, "reason": m.reason, "user": m.user.email.split("@")[0] if m.user else ""} for m in qs[:200]])
