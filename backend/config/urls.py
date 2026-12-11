from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter
from inventory.views import CategoryViewSet, ProductViewSet, StockMovementViewSet
from organisations import google, invitations, settings_view, team, views as ov
from organisations.profile_settings import account_profile_view
from sales.views import SaleViewSet
from accounting.views import ReportViewSet
from assistant import views as assistant_views
from accounting.journals import JournalViewSet
from common.exports import ExportViewSet
from customers.views import CustomerViewSet
from suppliers.views import SupplierViewSet
from expenses.views import ExpenseViewSet, TransactionViewSet

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("categories", CategoryViewSet, basename="category")
router.register("stock-movements", StockMovementViewSet, basename="stock-movement")
router.register("sales", SaleViewSet, basename="sale")
router.register("reports", ReportViewSet, basename="report")
router.register("journals", JournalViewSet, basename="journal")
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("export", ExportViewSet, basename="export")
router.register("customers", CustomerViewSet, basename="customer")
router.register("expenses", ExpenseViewSet, basename="expense")
router.register("transactions", TransactionViewSet, basename="transaction")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/register/", ov.register),
    path("api/login/", ov.login_view),
    path("api/config/", google.app_config),
    path("api/auth/google/", google.google_login),
    path("api/verify-email/", invitations.verify_email),
    path("api/verify-email/resend/", invitations.resend_verification),
    path("api/invitations/accept/", invitations.accept_invitation),
    path("api/password-reset/", ov.password_reset),
    path("api/password-reset/confirm/", ov.password_reset_confirm),
    path("api/logout/", ov.logout_view),
    path("api/me/", ov.me),
    path("api/profile/", account_profile_view),
    path("api/orgs/<int:org_id>/join/", ov.request_join),
    path("api/orgs/<int:org_id>/join-requests/", team.pending_requests),
    path("api/orgs/<int:org_id>/assistant/", assistant_views.ask),
    path("api/orgs/<int:org_id>/settings/", settings_view.org_settings),
    path("api/orgs/<int:org_id>/invitations/", invitations.invitations),
    path("api/orgs/<int:org_id>/invitations/<int:pk>/revoke/", invitations.revoke_invitation),
    path("api/orgs/<int:org_id>/permissions/", team.permission_catalog),
    path("api/orgs/<int:org_id>/audit/", team.audit_log),
    path("api/orgs/<int:org_id>/members/", team.members),
    path("api/orgs/<int:org_id>/members/<int:pk>/", team.update_member),
    path("api/orgs/<int:org_id>/join-requests/<int:pk>/<str:decision>/", ov.decide_join),
    path("api/orgs/<int:org_id>/", include(router.urls)),
]

from django.conf import settings as _settings
if _settings.DEBUG:  # local development only
    from django.http import FileResponse
    from django.views.static import serve as serve_static

    def dev_landing(request):
        return FileResponse(open(_settings.BASE_DIR.parent / "frontend" / "legacy" / "landing-v2.html", "rb"), content_type="text/html")

    def dev_app(request):
        return FileResponse(open(_settings.BASE_DIR.parent / "frontend" / "legacy" / "app.html", "rb"), content_type="text/html")

    urlpatterns += [
        path("", dev_landing),
        path("app/", dev_app),
        path(
            "landing-assets/<path:path>",
            serve_static,
            {"document_root": _settings.BASE_DIR.parent / "frontend" / "legacy" / "landing-assets"},
        ),
        re_path(
            r"^(?:dashboard|sell|products|stock|team|plans|help|"
            r"money(?:/(?:sales|expenses|customers|suppliers|transactions|reports|journals))?|"
            r"settings(?:/(?:profile|appearance|notifications))?)/?$",
            dev_app,
        ),
    ]
