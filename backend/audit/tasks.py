from __future__ import annotations

from django.utils import timezone

from bioportal.celery import app

from .models import AuditLog


@app.task
def cleanup_expired_audit_logs() -> int:
    deleted, _ = AuditLog.objects.filter(expires_at__lt=timezone.now()).delete()
    return deleted
