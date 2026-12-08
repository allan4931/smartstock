import logging
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.db import transaction
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from common.throttles import AuthThrottle
from .google_rules import check_claims, link_policy
from .models import AuditLog, Membership, Organisation, UserProfile

User = get_user_model()
log = logging.getLogger(__name__)

def verify_credential(credential):
    """Verifies the Google ID token (signature against Google's public keys, expiry, audience) using Google's library."""
    from google.auth.transport import requests as g_requests
    from google.oauth2 import id_token
    return id_token.verify_oauth2_token(credential, g_requests.Request(), settings.GOOGLE_CLIENT_ID)

@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def app_config(request):
    """Public settings the web app needs before sign-in. The Google client id is public by design; nothing secret is returned."""
    return Response({"google_client_id": settings.GOOGLE_CLIENT_ID or "", "csrf_cookie_name": settings.CSRF_COOKIE_NAME})

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def google_login(request):
    """Sign in with Google. Existing accounts with the same email are linked (never duplicated). A brand-new person must also
    give a business name, which creates their organisation with them as owner, exactly like email registration."""
    if not settings.GOOGLE_CLIENT_ID:
        return Response({"detail": "Google sign-in is not set up on this server."}, status=503)
    try:
        email, name = check_claims(verify_credential(str(request.data.get("credential") or "")), settings.GOOGLE_CLIENT_ID)
    except Exception:
        log.warning("Google sign-in refused", exc_info=True)
        return Response({"detail": "Google sign-in failed. Please try again."}, status=400)
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None:
        business = str(request.data.get("business_name") or "").strip()
        if not business:
            return Response({"needs_business": True, "email": email, "name": name})  # nothing has been created yet
        if len(business) > 200:
            return Response({"detail": "Business name is too long."}, status=400)
        with transaction.atomic():
            user = User.objects.create_user(username=email, email=email)  # no password: Google is the only way in until they set one via reset
            org = Organisation.objects.create(name=business, email=email)
            Membership.objects.create(user=user, organisation=org, role="owner", status="active")
            UserProfile.objects.update_or_create(user=user, defaults={"email_verified": True})
            AuditLog.objects.create(organisation=org, actor=user, action="organisation.created")
    else:
        verified = UserProfile.objects.filter(user=user, email_verified=True).exists()
        if link_policy(verified) == "link_and_reset":
            user.set_unusable_password()
            user.save(update_fields=["password"])
        UserProfile.objects.update_or_create(user=user, defaults={"email_verified": True})
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return Response({"ok": True})
