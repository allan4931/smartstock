from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
import logging

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from common.throttles import AuthThrottle
from .invitations import send_verification
from .profile_settings import account_profile_data
from .models import AuditLog, JoinRequest, Membership, Organisation, UserProfile
from .rules import ROLE_PERMS, can_assign, effective_perms

User = get_user_model()

class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    business_name = serializers.CharField(max_length=200)
    business_type = serializers.CharField(required=False, allow_blank=True)
    country = serializers.CharField(required=False, allow_blank=True)
    currency = serializers.CharField(max_length=3, default="USD")
    timezone = serializers.CharField(default="UTC")
    def validate_email(self, v):
        if User.objects.filter(email__iexact=v).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return v.lower()
    def validate_password(self, v):
        validate_password(v)
        return v

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def register(request):
    s = RegisterSerializer(data=request.data); s.is_valid(raise_exception=True)
    d = s.validated_data
    with transaction.atomic():  # user, organisation and owner membership are created together or not at all
        user = User.objects.create_user(username=d["email"], email=d["email"], password=d["password"])
        org = Organisation.objects.create(name=d["business_name"], business_type=d.get("business_type", ""),
            country=d.get("country", ""), currency=d["currency"].upper(), timezone=d["timezone"], email=d["email"])
        Membership.objects.create(user=user, organisation=org, role="owner", status="active")
        AuditLog.objects.create(organisation=org, actor=user, action="organisation.created")
    send_verification(user)
    return Response({"organisation_id": org.id, "next": "setup-wizard"}, status=status.HTTP_201_CREATED)

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def request_join(request, org_id):
    if Membership.objects.filter(user=request.user, organisation_id=org_id).exists():
        return Response({"detail": "Already a member or pending."}, status=400)
    JoinRequest.objects.get_or_create(user=request.user, organisation_id=org_id, status="pending")
    return Response({"status": "pending"}, status=201)  # access is NOT granted until approved

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def decide_join(request, org_id, pk, decision):
    m = Membership.objects.filter(user=request.user, organisation_id=org_id, status="active").first()
    if not m or not m.can("members.approve"):
        return Response(status=404 if not m else 403)
    if decision not in ("approve", "reject"):
        return Response({"detail": "Decision must be approve or reject."}, status=400)
    role = request.data.get("role", "cashier")
    if decision == "approve" and (role not in ROLE_PERMS or not can_assign(m.role, "cashier", role)):
        return Response({"detail": "You cannot grant that role."}, status=403)
    with transaction.atomic():
        jr = JoinRequest.objects.select_for_update().filter(pk=pk, organisation_id=org_id, status="pending").first()
        if not jr:
            return Response({"detail": "Request not found or already decided."}, status=404)
        jr.status = "approved" if decision == "approve" else "rejected"
        jr.decided_by, jr.decided_at = request.user, timezone.now()
        jr.save()
        if decision == "approve":
            Membership.objects.update_or_create(user=jr.user, organisation_id=org_id, defaults={"role": role, "status": "active"})
        AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="join_request.%s" % jr.status, detail={"request": jr.pk})
    return Response({"status": jr.status})

from django.contrib.auth import authenticate, login, logout

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def login_view(request):
    user = authenticate(request, username=(request.data.get("email") or "").lower(), password=request.data.get("password"))
    if not user:
        return Response({"detail": "Invalid email or password."}, status=400)
    login(request, user)
    return Response({"ok": True})

@api_view(["POST"])
def logout_view(request):
    logout(request)
    return Response({"ok": True})

from django.views.decorators.csrf import ensure_csrf_cookie

@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def me(request):
    if not request.user.is_authenticated:
        return Response({"detail": "Not signed in."}, status=401)
    ms = Membership.objects.filter(user=request.user, status="active").select_related("organisation")
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return Response({"email": request.user.email, "email_verified": profile.email_verified,
        "profile": account_profile_data(profile),
        "organisations": [{"id": m.organisation_id, "name": m.organisation.name, "role": m.role, "tax_rate": str(m.organisation.tax_rate), "currency": m.organisation.currency, "perms": effective_perms(m.role, m.extra_perms)} for m in ms]})


log = logging.getLogger(__name__)

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def password_reset(request):
    """Always answers the same way so the endpoint cannot be used to find out which emails have accounts."""
    email = (request.data.get("email") or "").strip().lower()
    user = User.objects.filter(email__iexact=email, is_active=True).first() if email else None
    if user:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        link = "%s/?reset=%s.%s" % (settings.FRONTEND_URL.rstrip("/"), uid, default_token_generator.make_token(user))
        try:
            send_mail("Reset your SmartStock password",
                      "Use this link to choose a new password. It expires in one hour and works once:\n\n%s\n\nIf you did not ask for this, ignore this email." % link,
                      settings.DEFAULT_FROM_EMAIL, [user.email])
        except Exception:
            log.exception("Could not send password reset email")
    return Response({"detail": "If that email has an account, a reset link has been sent."})

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def password_reset_confirm(request):
    user = None
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(request.data.get("uid") or "")), is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        pass
    if not user or not default_token_generator.check_token(user, request.data.get("token") or ""):
        return Response({"detail": "This reset link is invalid or has expired."}, status=400)
    password = request.data.get("password") or ""
    try:
        validate_password(password, user)
    except DjangoValidationError as e:
        return Response({"detail": " ".join(e.messages)}, status=400)
    user.set_password(password)  # also invalidates the token and signs out other sessions
    user.save(update_fields=["password"])
    return Response({"detail": "Password updated. You can sign in now."})
