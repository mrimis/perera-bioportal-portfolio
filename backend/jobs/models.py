from __future__ import annotations

import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from common.files import ensure_within_directory, safe_filename


def upload_path_for(user_id: int, upload_id: uuid.UUID, filename: str) -> Path:
    return Path("uploads") / str(user_id) / str(upload_id) / filename


def normalize_output_folder(folder: str | None) -> str:
    raw = (folder or "").strip().replace("\\", "/")
    if not raw:
        return "default"
    parts = [safe_filename(part, fallback="") for part in raw.split("/")]
    normalized = "/".join(part for part in parts if part)[:255].strip("/")
    return normalized or "default"


class UploadedFile(models.Model):
    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        UPLOADING = "uploading", "Uploading"
        AVAILABLE = "available", "Available"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="uploads")
    original_name = models.CharField(max_length=255)
    expected_kind = models.CharField(max_length=80)
    size_bytes = models.BigIntegerField()
    chunk_size = models.PositiveIntegerField(default=16 * 1024 * 1024)
    total_chunks = models.PositiveIntegerField(default=1)
    received_chunks = models.JSONField(default=list, blank=True)
    sha256_expected = models.CharField(max_length=64, blank=True)
    sha256_actual = models.CharField(max_length=64, blank=True)
    storage_path = models.CharField(max_length=1024)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED)
    validation_errors = models.JSONField(default=list, blank=True)
    validation_warnings = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def absolute_path(self) -> Path:
        return Path(settings.MEDIA_ROOT) / self.storage_path

    @property
    def partial_path(self) -> Path:
        return Path(f"{self.absolute_path}.part")

    def mark_failed(self, message: str) -> None:
        self.status = self.Status.FAILED
        self.validation_errors = [message]
        self.save(update_fields=["status", "validation_errors", "updated_at"])


class ToolJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tool_jobs")
    name = models.CharField(max_length=255, blank=True)
    tool_key = models.CharField(max_length=80, db_index=True)
    function_key = models.CharField(max_length=120, db_index=True)
    input_group = models.CharField(max_length=120)
    parameters = models.JSONField(default=dict, blank=True)
    output_folder = models.CharField(max_length=255, blank=True, default="default")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    celery_task_id = models.CharField(max_length=255, blank=True)
    command_preview = models.TextField(blank=True)
    return_code = models.IntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    stdout_tail = models.TextField(blank=True)
    stderr_tail = models.TextField(blank=True)
    work_dir = models.CharField(max_length=1024, blank=True)
    output_dir = models.CharField(max_length=1024, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    queued_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def mark_queued(self, task_id: str) -> None:
        self.status = self.Status.QUEUED
        self.celery_task_id = task_id
        self.queued_at = timezone.now()
        self.save(update_fields=["status", "celery_task_id", "queued_at", "updated_at"])

    def artifact_root(self) -> Path:
        return Path(settings.MEDIA_ROOT) / "jobs" / str(self.owner_id) / str(self.id)

    def result_root(self) -> Path:
        root = Path(settings.MEDIA_ROOT) / "results" / str(self.owner_id) / normalize_output_folder(self.output_folder) / str(self.id)
        ensure_within_directory(root, Path(settings.MEDIA_ROOT) / "results")
        return root


class JobInput(models.Model):
    job = models.ForeignKey(ToolJob, on_delete=models.CASCADE, related_name="inputs")
    upload = models.ForeignKey(UploadedFile, on_delete=models.PROTECT, related_name="job_inputs")
    input_key = models.CharField(max_length=120)

    class Meta:
        unique_together = [("job", "input_key")]


class JobOutput(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(ToolJob, on_delete=models.CASCADE, related_name="outputs")
    label = models.CharField(max_length=255)
    file_name = models.CharField(max_length=255)
    storage_path = models.CharField(max_length=1024)
    size_bytes = models.BigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["file_name"]

    @property
    def absolute_path(self) -> Path:
        return Path(settings.MEDIA_ROOT) / self.storage_path
