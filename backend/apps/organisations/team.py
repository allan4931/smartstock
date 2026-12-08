from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import AuditLog, JoinRequest, Membership
from .rules import PERMISSION_GROUPS, ROLE_PERMS, can_assign, can_manage, clean_extra_perms, role_grants

def _auth(request, org_id, perm):
    m = Membership.objects.filter(user=request.user, organisation_id=org_id, status="active").first()
    if not m:
        return None, Response(status=404)
    if not m.can(perm):
        return None, Response({"detail": "You do not have permission."}, status=403)
    return m, None

@api_view(["GET"])
def members(request, org_id):
    m, err = _auth(request, org_id, "members.view")
    if err:
        return err
    rows = Membership.objects.filter(organisation_id=org_id).exclude(status="removed").select_related("user").order_by("id")
    return Response([{"id": x.id, "email": x.user.email, "role": x.role, "status": x.status, "extra_perms": x.extra_perms, "you": x.user_id == request.user.id} for x in rows])

@api_view(["PATCH"])
def update_member(request, org_id, pk):
    m, err = _auth(request, org_id, "members.edit")
    if err:
        return err
    t = Membership.objects.filter(organisation_id=org_id, pk=pk).exclude(status="removed").first()
    if not t:
        return Response({"detail": "Member not found."}, status=404)
    if t.user_id == request.user.id:
        return Response({"detail": "You cannot change your own access."}, status=400)
    role, status = request.data.get("role", t.role), request.data.get("status", t.status)
    if status not in ("active", "suspended", "removed"):
        return Response({"detail": "Invalid status."}, status=400)
    if role != t.role and not can_assign(m.role, t.role, role):
        return Response({"detail": "You cannot assign that role."}, status=403)
    if status != t.status and not can_manage(m.role, t.role):
        return Response({"detail": "You cannot change this member's status."}, status=403)
    perms = t.extra_perms
    if "extra_perms" in request.data:
        if not can_manage(m.role, t.role):
            return Response({"detail": "You cannot change this member's permissions."}, status=403)
        try:
            perms = clean_extra_perms(request.data["extra_perms"])
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)
    before = {"role": t.role, "status": t.status, "extra_perms": t.extra_perms}
    t.role, t.status, t.extra_perms = role, status, perms
    t.save(update_fields=["role", "status", "extra_perms"])
    AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="member.permissions" if perms != before["extra_perms"] else "member.updated",
                            detail={"member": t.pk, "before": before, "after": {"role": role, "status": status, "extra_perms": perms}})
    return Response({"id": t.pk, "role": t.role, "status": t.status, "extra_perms": t.extra_perms})

@api_view(["GET"])
def permission_catalog(request, org_id):
    m, err = _auth(request, org_id, "members.view")
    if err:
        return err
    return Response({"groups": [{"label": g, "perms": [{"key": k, "label": l} for k, l in ps]} for g, ps in PERMISSION_GROUPS],
                     "roles": {r: role_grants(r) for r in ROLE_PERMS}})

@api_view(["GET"])
def audit_log(request, org_id):
    m, err = _auth(request, org_id, "audit.view")
    if err:
        return err
    rows = AuditLog.objects.filter(organisation_id=org_id).select_related("actor").order_by("-id")[:100]
    return Response([{"id": r.id, "action": r.action, "actor": r.actor.email if r.actor else "", "detail": r.detail, "created_at": r.created_at} for r in rows])

@api_view(["GET"])
def pending_requests(request, org_id):
    m, err = _auth(request, org_id, "members.approve")
    if err:
        return err
    rows = JoinRequest.objects.filter(organisation_id=org_id, status="pending").select_related("user").order_by("id")
    return Response([{"id": r.id, "email": r.user.email, "created_at": r.created_at} for r in rows])
