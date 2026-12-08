from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

class AuthThrottle(AnonRateThrottle):
    """Limits sign-in, registration and password-reset attempts per client IP (rate set in settings)."""
    scope = "auth"

class AssistantThrottle(UserRateThrottle):
    """Each signed-in user may ask a limited number of assistant questions per minute (it costs money per call)."""
    scope = "assistant"

class ResendThrottle(UserRateThrottle):
    """Limits how often a signed-in user can ask for another verification email."""
    scope = "resend"
