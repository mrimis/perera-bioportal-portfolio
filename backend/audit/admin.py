from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "action", "method", "path", "ip_address", "expires_at"]
    list_filter = ["action", "method", "created_at"]
    search_fields = ["user__email", "action", "path", "ip_address"]
    readonly_fields = [field.name for field in AuditLog._meta.fields]
