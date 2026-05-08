from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLogManager(models.Manager):
    def record(self, *, action: str, user=None, request=None, metadata: dict | None = None):
        expires_at = timezone.now() + timedelta(days=settings.USER_LOG_RETENTION_DAYS)
        return self.create(
            user=user if getattr(user, "is_authenticated", False) else None,
            action=action,
            ip_address=(request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR", ""))[:255]
            if request
            else "",
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:512] if request else "",
            path=request.path[:512] if request else "",
            method=request.method if request else "",
            metadata=metadata or {},
            expires_at=expires_at,
        )


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=120, db_index=True)
    method = models.CharField(max_length=12, blank=True)
    path = models.CharField(max_length=512, blank=True)
    ip_address = models.CharField(max_length=255, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)

    objects = AuditLogManager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M:%S} {self.action}"
