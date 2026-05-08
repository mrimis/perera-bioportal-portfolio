from __future__ import annotations

from .models import AuditLog


class AuditRequestMiddleware:
    """Record authenticated write actions without storing request bodies or file contents."""

    MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
    SKIP_PREFIXES = ("/admin/jsi18n/", "/api/auth/token/verify/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            request.method in self.MUTATING_METHODS
            and request.path.startswith("/api/")
            and not request.path.startswith(self.SKIP_PREFIXES)
            and getattr(request, "user", None)
            and request.user.is_authenticated
        ):
            AuditLog.objects.record(
                user=request.user,
                action="api.request",
                request=request,
                metadata={"status_code": response.status_code},
            )
        return response
