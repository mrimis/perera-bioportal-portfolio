from __future__ import annotations

from django.conf import settings
from rest_framework import serializers

from tools.registry import registry

from .models import JobInput, JobOutput, ToolJob, UploadedFile, normalize_output_folder


class UploadInitSerializer(serializers.Serializer):
    filename = serializers.CharField(max_length=255)
    expected_kind = serializers.CharField(max_length=80)
    size_bytes = serializers.IntegerField(min_value=1)
    chunk_size = serializers.IntegerField(min_value=1024 * 1024, required=False, default=16 * 1024 * 1024)
    sha256 = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate_size_bytes(self, value: int) -> int:
        if value > settings.MAX_UPLOAD_SIZE_BYTES:
            raise serializers.ValidationError(f"Uploads are limited to {settings.MAX_UPLOAD_SIZE_GB} GB.")
        return value


class UploadChunkSerializer(serializers.Serializer):
    chunk_index = serializers.IntegerField(min_value=0)
    chunk = serializers.FileField()


class DirectUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    expected_kind = serializers.CharField(max_length=80)
    sha256 = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate_file(self, value):
        if value.size > settings.MAX_UPLOAD_SIZE_BYTES:
            raise serializers.ValidationError(f"Uploads are limited to {settings.MAX_UPLOAD_SIZE_GB} GB.")
        return value


class UploadedFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UploadedFile
        fields = [
            "id",
            "original_name",
            "expected_kind",
            "size_bytes",
            "chunk_size",
            "total_chunks",
            "received_chunks",
            "sha256_expected",
            "sha256_actual",
            "status",
            "validation_errors",
            "validation_warnings",
            "created_at",
            "updated_at",
            "completed_at",
        ]
        read_only_fields = fields


class JobOutputSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = JobOutput
        fields = ["id", "label", "file_name", "size_bytes", "sha256", "created_at", "download_url"]

    def get_download_url(self, obj: JobOutput) -> str:
        request = self.context.get("request")
        path = f"/api/jobs/{obj.job_id}/outputs/{obj.id}/download/"
        return request.build_absolute_uri(path) if request else path


class JobInputSerializer(serializers.ModelSerializer):
    upload = UploadedFileSerializer(read_only=True)

    class Meta:
        model = JobInput
        fields = ["input_key", "upload"]


class ToolJobSerializer(serializers.ModelSerializer):
    inputs = JobInputSerializer(many=True, read_only=True)
    outputs = JobOutputSerializer(many=True, read_only=True)
    status_message = serializers.SerializerMethodField()

    class Meta:
        model = ToolJob
        fields = [
            "id",
            "name",
            "tool_key",
            "function_key",
            "input_group",
            "parameters",
            "output_folder",
            "status",
            "status_message",
            "command_preview",
            "return_code",
            "error_message",
            "stdout_tail",
            "stderr_tail",
            "output_dir",
            "inputs",
            "outputs",
            "created_at",
            "queued_at",
            "started_at",
            "finished_at",
            "expires_at",
        ]
        read_only_fields = fields

    def get_status_message(self, obj: ToolJob) -> str:
        try:
            function = registry.get_function(obj.tool_key, obj.function_key)
            tool_label = function["tool_label"]
            function_label = function["label"]
        except KeyError:
            tool_label = obj.tool_key
            function_label = obj.function_key
        if obj.status in {ToolJob.Status.PENDING, ToolJob.Status.QUEUED, ToolJob.Status.RUNNING}:
            return f"{tool_label} {function_label} is still running"
        if obj.status == ToolJob.Status.SUCCEEDED:
            return f"{tool_label} {function_label} run is completed"
        if obj.status == ToolJob.Status.FAILED:
            return f"{tool_label} {function_label} run failed"
        return f"{tool_label} {function_label} status: {obj.status}"


class JobSubmitSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    tool_key = serializers.CharField(max_length=80)
    function_key = serializers.CharField(max_length=120)
    input_group = serializers.CharField(max_length=120)
    inputs = serializers.DictField(child=serializers.UUIDField())
    parameters = serializers.DictField(required=False, default=dict)
    output_folder = serializers.CharField(max_length=255, required=False, allow_blank=True, default="default")

    def validate(self, attrs):
        request = self.context["request"]
        try:
            function = registry.get_function(attrs["tool_key"], attrs["function_key"])
        except KeyError:
            raise serializers.ValidationError("Unknown tool/function selection.") from None
        input_group = None
        for candidate in function.get("input_groups", []):
            if candidate["key"] == attrs["input_group"]:
                input_group = candidate
                break
        if not input_group:
            raise serializers.ValidationError("Invalid input group for the selected function.")

        required_keys = {spec["key"] for spec in input_group.get("files", []) if spec.get("required")}
        required_keys.update(spec["key"] for spec in function.get("extra_inputs", []) if spec.get("required"))
        missing = required_keys.difference(attrs["inputs"].keys())
        if missing:
            raise serializers.ValidationError({"inputs": f"Missing required upload(s): {', '.join(sorted(missing))}"})

        upload_ids = list(attrs["inputs"].values())
        uploads = UploadedFile.objects.filter(id__in=upload_ids, owner=request.user)
        upload_by_id = {upload.id: upload for upload in uploads}
        if len(upload_by_id) != len(set(upload_ids)):
            raise serializers.ValidationError({"inputs": "One or more uploads do not exist or do not belong to you."})
        unavailable = [str(upload.id) for upload in upload_by_id.values() if upload.status != UploadedFile.Status.AVAILABLE]
        if unavailable:
            raise serializers.ValidationError({"inputs": f"Uploads are not available: {', '.join(unavailable)}"})
        attrs["output_folder"] = normalize_output_folder(attrs.get("output_folder"))
        attrs["function"] = function
        attrs["uploads_by_key"] = {key: upload_by_id[value] for key, value in attrs["inputs"].items()}
        return attrs
