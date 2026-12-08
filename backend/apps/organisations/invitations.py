import logging
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from common.throttles import AuthThrottle, ResendThrottle
from common.tokens import make_token, read_token
from .models import AuditLog, Invitation, Membership, Organisation, UserProfile
from .rules import invite_error
from .team import _auth

User = get_user_model()
log = logging.getLogger(__name__)
VERIFY_MAX_AGE = 3 * 86400
INVITE_MAX_AGE = 7 * 86400

def _link(param, token):
    return "%s/?%s=%s" % (settings.FRONTEND_URL.rstrip("/"), param, token)

def _mail(subject, body, to):
    try:  # a mail problem must never break registration or inviting; it is logged instead
        send_mail(" ".join(subject.split()), body, settings.DEFAULT_FROM_EMAIL, [to])
    except Exception:
        log.exception("Could not send email")

def send_verification(user):
    token = make_token(settings.SECRET_KEY, "verify", {"u": user.pk, "e": user.email.lower()})
    _mail("Verify your SmartStock email", "Confirm your email address:\n\n%s\n\nThe link works for 3 days." % _link("verify", token), user.email)

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def verify_email(request):
    data = read_token(settings.SECRET_KEY, "verify", request.data.get("token"), VERIFY_MAX_AGE)
    user = User.objects.filter(pk=data["u"], is_active=True).first() if isinstance(data, dict) and "u" in data else None
    if not user or user.email.lower() != str(data.get("e", "")).lower():  # also fails if the email was changed after the link was sent
        return Response({"detail": "This link is invalid or has expired."}, status=400)
    UserProfile.objects.update_or_create(user=user, defaults={"email_verified": True})
    return Response({"detail": "Email verified."})

@api_view(["POST"])
@throttle_classes([ResendThrottle])
def resend_verification(request):
    if UserProfile.objects.filter(user=request.user, email_verified=True).exists():
        return Response({"detail": "Your email is already verified."})
    send_verification(request.user)
    return Response({"detail": "Verification email sent."})

@api_view(["GET", "POST"])
def invitations(request, org_id):
    m, err = _auth(request, org_id, "members.invite")
    if err:
        return err
    if request.method == "GET":
        rows = Invitation.objects.filter(organisation_id=org_id, status="pending").order_by("-id")
        return Response([{"id": i.id, "email": i.email, "role": i.role, "created_at": i.created_at} for i in rows])
    email = str(request.data.get("email") or "").strip().lower()
    role = request.data.get("role") or "cashier"
    problem = invite_error(m.role, email, role)
    if problem:
        return Response({"detail": problem}, status=400)
    if Membership.objects.filter(organisation_id=org_id, user__email__iexact=email, status="active").exists():
        return Response({"detail": "That person is already a member."}, status=400)
    if Invitation.objects.filter(organisation_id=org_id, email=email, status="pending").exists():
        return Response({"detail": "That email has already been invited."}, status=400)
    org = Organisation.objects.get(pk=org_id)
    inv = Invitation.objects.create(organisation=org, email=email, role=role, invited_by=request.user)
    token = make_token(settings.SECRET_KEY, "invite", {"i": inv.pk})
    _mail("You are invited to join %s on SmartStock" % org.name,
          "You have been invited to join %s as %s.\n\nOpen this link, then sign in or create an account with this email address (%s):\n\n%s\n\nThe link works for 7 days and once only."
          % (" ".join(org.name.split()), role.replace("_", " "), email, _link("invite", token)), email)
    AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="invitation.sent", detail={"email": email, "role": role})
    return Response({"id": inv.pk}, status=201)

@api_view(["POST"])
def revoke_invitation(request, org_id, pk):
    m, err = _auth(request, org_id, "members.invite")
    if err:
        return err
    updated = Invitation.objects.filter(organisation_id=org_id, pk=pk, status="pending").update(status="revoked")
    if not updated:
        return Response({"detail": "Invitation not found."}, status=404)
    AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="invitation.revoked", detail={"invitation": pk})
    return Response({"status": "revoked"})

@api_view(["POST"])
def accept_invitation(request):
    data = read_token(settings.SECRET_KEY, "invite", request.data.get("token"), INVITE_MAX_AGE)
    with transaction.atomic():
        inv = Invitation.objects.select_for_update().select_related("organisation").filter(pk=data["i"], status="pending").first() if isinstance(data, dict) and "i" in data else None
        if not inv:
            return Response({"detail": "This invitation is invalid, expired, revoked or already used."}, status=400)
        if inv.email.lower() != request.user.email.lower():
            return Response({"detail": "This invitation was sent to a different email address."}, status=403)
        if Membership.objects.filter(user=request.user, organisation=inv.organisation, status="active").exists():
            return Response({"detail": "You already belong to this organisation."}, status=400)  # never overwrite an existing role, e.g. the owner's
        Membership.objects.update_or_create(user=request.user, organisation=inv.organisation, defaults={"role": inv.role, "status": "active"})
        inv.status, inv.accepted_by = "accepted", request.user
        inv.save(update_fields=["status", "accepted_by"])
        UserProfile.objects.update_or_create(user=request.user, defaults={"email_verified": True})  # the link reached this inbox
        AuditLog.objects.create(organisation=inv.organisation, actor=request.user, action="invitation.accepted", detail={"invitation": inv.pk})
    return Response({"organisation_id": inv.organisation_id, "organisation": inv.organisation.name})
