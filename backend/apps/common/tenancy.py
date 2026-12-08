from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission
from organisations.models import Membership

class OrgPermission(BasePermission):
    """The org comes from the URL and is checked against the user's active membership.
    Non-members get 404, so other organisations' existence is not revealed."""
    perm_map = {"list": "view", "retrieve": "view", "create": "create",
                "update": "edit", "partial_update": "edit", "destroy": "delete",
                "monthly": "view", "inventory": "view", "download": "export", "statements": "view", "trial_balance": "view", "accounts": "view", "pdf": "export"}

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        m = Membership.objects.filter(user=request.user, organisation_id=view.kwargs["org_id"], status="active").first()
        if not m:
            raise NotFound()
        request.membership = m
        action = self.perm_map.get(view.action, view.action)
        return m.can(f"{view.resource}.{action}")

class OrgScopedMixin:
    permission_classes = [OrgPermission]
    def get_queryset(self):
        return super().get_queryset().filter(organisation_id=self.kwargs["org_id"])
    def perform_create(self, serializer):
        serializer.save(organisation_id=self.kwargs["org_id"])
