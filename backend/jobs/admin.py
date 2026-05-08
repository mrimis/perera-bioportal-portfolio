from django.contrib import admin

from .models import JobInput, JobOutput, ToolJob, UploadedFile


class JobInputInline(admin.TabularInline):
    model = JobInput
    extra = 0
    readonly_fields = ["input_key", "upload"]


class JobOutputInline(admin.TabularInline):
    model = JobOutput
    extra = 0
    readonly_fields = ["label", "file_name", "size_bytes", "sha256", "created_at"]


@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "original_name", "expected_kind", "size_bytes", "status", "created_at"]
    list_filter = ["status", "expected_kind", "created_at"]
    search_fields = ["id", "owner__email", "original_name"]
    readonly_fields = ["id", "created_at", "updated_at", "completed_at", "storage_path", "sha256_actual"]


@admin.register(ToolJob)
class ToolJobAdmin(admin.ModelAdmin):
    list_display = ["id", "owner", "tool_key", "function_key", "status", "created_at", "finished_at"]
    list_filter = ["status", "tool_key", "function_key", "created_at"]
    search_fields = ["id", "owner__email", "name", "tool_key", "function_key"]
    readonly_fields = ["id", "celery_task_id", "command_preview", "stdout_tail", "stderr_tail", "created_at", "updated_at"]
    inlines = [JobInputInline, JobOutputInline]
