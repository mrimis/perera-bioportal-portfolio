from __future__ import annotations

import glob
import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from audit.models import AuditLog
from bioportal.celery import app
from common.files import file_sha256, tail_text
from tools.builders import CommandBuildError, build_command
from tools.registry import registry

from .models import JobOutput, ToolJob


def _relative_media_path(path: Path) -> str:
    return str(path.relative_to(Path(settings.MEDIA_ROOT)))


def _discover_outputs(job: ToolJob, output_dir: Path, patterns: list[str]) -> None:
    seen: set[Path] = set()
    for pattern in patterns:
        for match in glob.glob(str(output_dir / pattern)):
            path = Path(match)
            if path.is_file():
                seen.add(path)
    for path in output_dir.iterdir():
        if path.is_file() and path.name not in {"stdout.txt", "stderr.txt"}:
            seen.add(path)

    JobOutput.objects.filter(job=job).delete()
    for path in sorted(seen):
        JobOutput.objects.create(
            job=job,
            label=path.name,
            file_name=path.name,
            storage_path=_relative_media_path(path),
            size_bytes=path.stat().st_size,
            sha256=file_sha256(path) if path.stat().st_size <= 2 * 1024 * 1024 * 1024 else "",
        )


@app.task(bind=True)
def run_tool_job(self, job_id: str) -> str:
    close_old_connections()
    job = ToolJob.objects.select_related("owner").get(id=job_id)
    artifact_root = job.artifact_root()
    work_dir = artifact_root / "work"
    output_dir = job.result_root()
    stdout_path = output_dir / "stdout.txt"
    stderr_path = output_dir / "stderr.txt"
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    job.status = ToolJob.Status.RUNNING
    job.started_at = timezone.now()
    job.work_dir = _relative_media_path(work_dir)
    job.output_dir = _relative_media_path(output_dir)
    job.save(update_fields=["status", "started_at", "work_dir", "output_dir", "updated_at"])

    try:
        tool = registry.get_tool(job.tool_key)
        function = registry.get_function(job.tool_key, job.function_key)
        uploads = {job_input.input_key: job_input.upload for job_input in job.inputs.select_related("upload")}
        built = build_command(tool, function, job, uploads, work_dir, output_dir)
        job.command_preview = built.preview
        job.save(update_fields=["command_preview", "updated_at"])

        env = {
            "PATH": os.getenv("PATH", ""),
            "HOME": str(work_dir),
            "TMPDIR": str(work_dir / "tmp"),
            "LC_ALL": "en_US.UTF-8",
            "LANG": "en_US.UTF-8",
        }
        (work_dir / "tmp").mkdir(exist_ok=True)
        with stdout_path.open("wb") as stdout_handle, stderr_path.open("wb") as stderr_handle:
            process = subprocess.run(
                [str(part) for part in built.argv],
                cwd=work_dir,
                env=env,
                stdout=stdout_handle,
                stderr=stderr_handle,
                timeout=settings.TOOL_JOB_TIMEOUT_SECONDS,
                check=False,
            )

        close_old_connections()
        job.return_code = process.returncode
        job.stdout_tail = tail_text(stdout_path)
        job.stderr_tail = tail_text(stderr_path)
        _discover_outputs(job, output_dir, function.get("output_patterns", ["*"]))
        if process.returncode == 0:
            job.status = ToolJob.Status.SUCCEEDED
            job.error_message = ""
        else:
            job.status = ToolJob.Status.FAILED
            job.error_message = f"Tool exited with return code {process.returncode}."
        job.finished_at = timezone.now()
        job.expires_at = timezone.now() + timedelta(days=settings.JOB_LOG_RETENTION_DAYS)
        job.save(
            update_fields=[
                "return_code",
                "stdout_tail",
                "stderr_tail",
                "status",
                "error_message",
                "finished_at",
                "expires_at",
                "updated_at",
            ]
        )
        AuditLog.objects.record(user=job.owner, action=f"job.{job.status}", metadata={"job_id": str(job.id), "tool": job.tool_key, "function": job.function_key})
        return job.status
    except subprocess.TimeoutExpired:
        job.status = ToolJob.Status.FAILED
        job.error_message = f"Job exceeded timeout of {settings.TOOL_JOB_TIMEOUT_SECONDS} seconds."
    except (CommandBuildError, KeyError, OSError) as exc:
        job.status = ToolJob.Status.FAILED
        job.error_message = str(exc)
    except Exception as exc:
        job.status = ToolJob.Status.FAILED
        job.error_message = f"Unexpected job failure: {exc}"

    close_old_connections()
    job.stdout_tail = tail_text(stdout_path)
    job.stderr_tail = tail_text(stderr_path)
    job.finished_at = timezone.now()
    job.expires_at = timezone.now() + timedelta(days=settings.JOB_LOG_RETENTION_DAYS)
    job.save(update_fields=["status", "error_message", "stdout_tail", "stderr_tail", "finished_at", "expires_at", "updated_at"])
    AuditLog.objects.record(user=job.owner, action="job.failed", metadata={"job_id": str(job.id), "error": job.error_message})
    return job.status


@app.task
def cleanup_expired_job_artifacts() -> int:
    expired = ToolJob.objects.filter(expires_at__lt=timezone.now())
    count = 0
    with transaction.atomic():
        for job in expired.select_for_update():
            for path in {job.artifact_root(), job.result_root()}:
                if path.exists():
                    shutil.rmtree(path, ignore_errors=True)
            count += 1
            job.delete()
    return count
