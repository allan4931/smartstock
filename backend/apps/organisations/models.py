from django.conf import settings
from django.db import models

from .rules import ROLE_PERMS, has_permission

class Organisation(models.Model):
    name = models.CharField(max_length=200)
    business_type = models.CharField(max_length=80, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    country = models.CharField(max_length=80, blank=True)
    address = models.TextField(blank=True)
    currency = models.CharField(max_length=3, default="USD")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # percent; configurable per organisation
    timezone = models.CharField(max_length=64, default="UTC")
    created_at = models.DateTimeField(auto_now_add=True)

class Membership(models.Model):
    ROLES = [(r, r) for r in ROLE_PERMS]
    STATUS = [(s, s) for s in ("invited", "pending", "active", "suspended", "removed")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=ROLES)
    status = models.CharField(max_length=10, choices=STATUS, default="active")
    extra_perms = models.JSONField(default=list, blank=True)  # admin-granted permissions
    class Meta:
        unique_together = ("user", "organisation")

    def can(self, perm):
        return self.status == "active" and has_permission(self.role, self.extra_perms, perm)

class JoinRequest(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="join_requests")
    status = models.CharField(max_length=10, default="pending")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class AuditLog(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="audit")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

class UserProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    email_verified = models.BooleanField(default=False)
    full_name = models.CharField(max_length=150, blank=True)
    preferred_name = models.CharField(max_length=80, blank=True)
    work_type = models.CharField(max_length=32, blank=True)
    personalized_greetings = models.BooleanField(default=True)
    break_reminder_minutes = models.PositiveSmallIntegerField(
        choices=((0, "Off"), (30, "30 minutes"), (45, "45 minutes"), (60, "60 minutes"), (90, "90 minutes")),
        default=0,
    )
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    quiet_days = models.JSONField(default=list, blank=True)

class Invitation(models.Model):
    """An invitation to join an organisation. The emailed link carries a signed token; this row is what makes it single-use and revocable."""
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="invitations")
    email = models.EmailField()
    role = models.CharField(max_length=20)
    status = models.CharField(max_length=10, default="pending")  # pending, accepted, revoked
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
