import logging
from django.conf import settings
from django.utils import timezone
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from common.throttles import AssistantThrottle
from organisations.models import AuditLog, Organisation
from organisations.team import _auth
from .client import AssistantError, ask_claude
from .context import build_context
from .data import gather_sections

log = logging.getLogger(__name__)
MESSAGES = {"not_configured": "The assistant is not set up yet. Everything else in SmartStock works as normal."}
FALLBACK = "The assistant is unavailable right now. Everything else in SmartStock works as normal. Please try again later."

@api_view(["POST"])
@throttle_classes([AssistantThrottle])
def ask(request, org_id):
    """Read-only: gathers figures this member may see, asks the model, returns the answer and the figures used."""
    m, err = _auth(request, org_id, "assistant.use")
    if err:
        return err
    question = str(request.data.get("question") or "").strip()
    if not question or len(question) > 500:
        return Response({"detail": "Ask a question of up to 500 characters."}, status=400)
    org = Organisation.objects.get(pk=org_id)
    context = build_context(gather_sections(org_id, m, timezone.now().date()), org.currency, timezone.now().date())
    try:
        answer = ask_claude(question, context, settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL, settings.ASSISTANT_TIMEOUT)
    except AssistantError as e:
        log.warning("Assistant failed: %s", e)
        return Response({"detail": MESSAGES.get(str(e), FALLBACK)}, status=503)
    AuditLog.objects.create(organisation_id=org_id, actor=request.user, action="assistant.asked")
    return Response({"answer": answer, "data_used": context})
