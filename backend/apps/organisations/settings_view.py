from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import AuditLog, Organisation
from .settings_rules import clean_settings
from .team import _auth

FIELDS = ("name", "business_type", "email", "phone", "country", "address", "currency", "timezone", "tax_rate")

def _data(org):
    return {f: str(getattr(org, f)) for f in FIELDS}

@api_view(["GET", "PATCH"])
def org_settings(request, org_id):
    m, err = _auth(request, org_id, "settings.view" if request.method == "GET" else "settings.edit")
    if err:
        return err
    org = Organisation.objects.get(pk=org_id)  # membership already verified
    if request.method == "PATCH":
        cleaned, errors = clean_settings(request.data)
        if errors:
            return Response({"detail": " ".join(errors.values()), "fields": errors}, status=400)
        for key, value in cleaned.items():
            setattr(org, key, value)
        org.save(update_fields=list(cleaned))
        AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="settings.updated", detail={"fields": sorted(cleaned)})
    return Response(_data(org))
