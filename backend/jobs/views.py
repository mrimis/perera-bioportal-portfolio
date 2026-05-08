from __future__ import annotations

import math
from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.models import AuditLog
from common.files import file_sha256, safe_filename
from tools.registry import registry
from tools.validators import FileValidationError, validate_uploaded_file

from .bundles import build_job_bundle, bundle_file_name
from .models import JobInput, JobOutput, ToolJob, UploadedFile, upload_path_for
from .serializers import (
    DirectUploadSerializer,
    JobSubmitSerializer,
    ToolJobSerializer,
    UploadChunkSerializer,
    UploadInitSerializer,
    UploadedFileSerializer,
)
from .tasks import run_tool_job


class UploadInitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = UploadInitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload_id = None
        filename = safe_filename(serializer.validated_data["filename"])
        chunk_size = serializer.validated_data["chunk_size"]
        total_chunks = math.ceil(serializer.validated_data["size_bytes"] / chunk_size)
        upload = UploadedFile(
            owner=request.user,
            original_name=filename,
            expected_kind=serializer.validated_data["expected_kind"],
            size_bytes=serializer.validated_data["size_bytes"],
            chunk_size=chunk_size,
            total_chunks=total_chunks,
            sha256_expected=serializer.validated_data.get("sha256", ""),
        )
        upload_id = upload.id
        upload.storage_path = str(upload_path_for(request.user.id, upload_id, filename))
        upload.save()
        upload.partial_path.parent.mkdir(parents=True, exist_ok=True)
        upload.partial_path.touch(exist_ok=True)
        AuditLog.objects.record(user=request.user, action="upload.initiated", request=request, metadata={"upload_id": str(upload.id), "kind": upload.expected_kind})
        return Response(UploadedFileSerializer(upload).data, status=status.HTTP_201_CREATED)


class UploadChunkView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, upload_id):
        upload = generics.get_object_or_404(UploadedFile, id=upload_id, owner=request.user)
        serializer = UploadChunkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if upload.status not in {UploadedFile.Status.INITIATED, UploadedFile.Status.UPLOADING}:
            return Response({"detail": "Upload is not accepting chunks."}, status=status.HTTP_409_CONFLICT)
        index = serializer.validated_data["chunk_index"]
        if index >= upload.total_chunks:
            return Response({"detail": "Chunk index exceeds total chunk count."}, status=status.HTTP_400_BAD_REQUEST)

        chunk = serializer.validated_data["chunk"]
        upload.partial_path.parent.mkdir(parents=True, exist_ok=True)
        with upload.partial_path.open("r+b") as handle:
            handle.seek(index * upload.chunk_size)
            for piece in chunk.chunks():
                handle.write(piece)
        received = set(upload.received_chunks)
        received.add(index)
        upload.received_chunks = sorted(received)
        upload.status = UploadedFile.Status.UPLOADING
        upload.save(update_fields=["received_chunks", "status", "updated_at"])
        return Response(UploadedFileSerializer(upload).data)


class UploadCompleteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, upload_id):
        upload = generics.get_object_or_404(UploadedFile, id=upload_id, owner=request.user)
        expected = set(range(upload.total_chunks))
        received = set(upload.received_chunks)
        if expected != received:
            missing = sorted(expected.difference(received))
            upload.mark_failed(f"Input file upload failed; missing chunks: {missing[:20]}")
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_400_BAD_REQUEST)
        if not upload.partial_path.exists():
            upload.mark_failed("Input file upload failed; temporary file was not found.")
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_400_BAD_REQUEST)
        if upload.partial_path.stat().st_size != upload.size_bytes:
            upload.mark_failed("Input file upload failed; final file size does not match the expected size.")
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_400_BAD_REQUEST)

        upload.absolute_path.parent.mkdir(parents=True, exist_ok=True)
        if upload.absolute_path.exists():
            upload.absolute_path.unlink()
        upload.partial_path.replace(upload.absolute_path)
        try:
            upload.sha256_actual = file_sha256(upload.absolute_path)
            if upload.sha256_expected and upload.sha256_expected.lower() != upload.sha256_actual.lower():
                raise FileValidationError("SHA256 checksum does not match.")
            upload.validation_warnings = validate_uploaded_file(upload.absolute_path, upload.expected_kind)
            upload.validation_errors = []
            upload.status = UploadedFile.Status.AVAILABLE
            upload.completed_at = timezone.now()
            upload.save(update_fields=["sha256_actual", "validation_warnings", "validation_errors", "status", "completed_at", "updated_at"])
            AuditLog.objects.record(user=request.user, action="upload.completed", request=request, metadata={"upload_id": str(upload.id)})
            return Response(UploadedFileSerializer(upload).data)
        except Exception as exc:
            upload.mark_failed(f"Input file upload failed: {exc}")
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_400_BAD_REQUEST)


class DirectUploadView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = DirectUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        file_obj = serializer.validated_data["file"]
        filename = safe_filename(file_obj.name)
        upload = UploadedFile.objects.create(
            owner=request.user,
            original_name=filename,
            expected_kind=serializer.validated_data["expected_kind"],
            size_bytes=file_obj.size,
            total_chunks=1,
            received_chunks=[0],
            sha256_expected=serializer.validated_data.get("sha256", ""),
            storage_path="",
            status=UploadedFile.Status.UPLOADING,
        )
        upload.storage_path = str(upload_path_for(request.user.id, upload.id, filename))
        upload.save(update_fields=["storage_path"])
        upload.absolute_path.parent.mkdir(parents=True, exist_ok=True)
        with upload.absolute_path.open("wb") as handle:
            for chunk in file_obj.chunks():
                handle.write(chunk)
        try:
            upload.sha256_actual = file_sha256(upload.absolute_path)
            if upload.sha256_expected and upload.sha256_expected.lower() != upload.sha256_actual.lower():
                raise FileValidationError("SHA256 checksum does not match.")
            upload.validation_warnings = validate_uploaded_file(upload.absolute_path, upload.expected_kind)
            upload.validation_errors = []
            upload.status = UploadedFile.Status.AVAILABLE
            upload.completed_at = timezone.now()
            upload.save(update_fields=["sha256_actual", "validation_warnings", "validation_errors", "status", "completed_at", "updated_at"])
            AuditLog.objects.record(user=request.user, action="upload.direct_completed", request=request, metadata={"upload_id": str(upload.id)})
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_201_CREATED)
        except Exception as exc:
            upload.mark_failed(f"Input file upload failed: {exc}")
            return Response(UploadedFileSerializer(upload).data, status=status.HTTP_400_BAD_REQUEST)


class UploadDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UploadedFileSerializer

    def get_queryset(self):
        return UploadedFile.objects.filter(owner=self.request.user)


class UploadListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UploadedFileSerializer

    def get_queryset(self):
        return UploadedFile.objects.filter(owner=self.request.user)


class JobListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return JobSubmitSerializer
        return ToolJobSerializer

    def get_queryset(self):
        return ToolJob.objects.filter(owner=self.request.user).prefetch_related("inputs__upload", "outputs")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            job = ToolJob.objects.create(
                owner=request.user,
                name=data.get("name", ""),
                tool_key=data["tool_key"],
                function_key=data["function_key"],
                input_group=data["input_group"],
                parameters=data.get("parameters", {}),
                output_folder=data.get("output_folder", "default"),
                status=ToolJob.Status.QUEUED,
                queued_at=timezone.now(),
            )
            for key, upload in data["uploads_by_key"].items():
                JobInput.objects.create(job=job, input_key=key, upload=upload)
        async_result = run_tool_job.delay(str(job.id))
        job.refresh_from_db()
        job.celery_task_id = async_result.id
        job.save(update_fields=["celery_task_id", "updated_at"])
        AuditLog.objects.record(user=request.user, action="job.queued", request=request, metadata={"job_id": str(job.id), "tool": job.tool_key, "function": job.function_key})
        response_serializer = ToolJobSerializer(job, context={"request": request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


class JobDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ToolJobSerializer

    def get_queryset(self):
        return ToolJob.objects.filter(owner=self.request.user).prefetch_related("inputs__upload", "outputs")


class JobOutputDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, job_id, output_id):
        output = generics.get_object_or_404(
            JobOutput.objects.select_related("job"),
            id=output_id,
            job_id=job_id,
            job__owner=request.user,
        )
        path = output.absolute_path
        if not path.exists():
            return Response({"detail": "Output file is no longer available."}, status=status.HTTP_404_NOT_FOUND)
        AuditLog.objects.record(user=request.user, action="job.output_downloaded", request=request, metadata={"job_id": str(job_id), "output_id": str(output_id)})
        return FileResponse(path.open("rb"), as_attachment=True, filename=output.file_name)


class JobBundleDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, job_id):
        job = generics.get_object_or_404(
            ToolJob.objects.prefetch_related("outputs"),
            id=job_id,
            owner=request.user,
        )
        outputs = list(job.outputs.all())
        if not outputs:
            return Response({"detail": "No output files are available for this job yet."}, status=status.HTTP_404_NOT_FOUND)
        try:
            function = registry.get_function(job.tool_key, job.function_key)
        except KeyError:
            function = {"tool_label": job.tool_key, "label": job.function_key, "description": ""}
        bundle_path = build_job_bundle(job, function, outputs)
        AuditLog.objects.record(user=request.user, action="job.bundle_downloaded", request=request, metadata={"job_id": str(job.id), "bundle": bundle_path.name})
        return FileResponse(bundle_path.open("rb"), as_attachment=True, filename=bundle_file_name(job))
