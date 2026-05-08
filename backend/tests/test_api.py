import io
import zipfile

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from jobs.models import JobOutput, ToolJob


@pytest.mark.django_db
def test_tool_list_requires_auth_then_returns_tools():
    client = APIClient()
    assert client.get("/api/tools/").status_code == 401
    user = get_user_model().objects.create_user(
        email="member@example.org",
        password="a-long-test-password",
        is_active=True,
        is_email_verified=True,
    )
    client.force_authenticate(user=user)
    response = client.get("/api/tools/")
    assert response.status_code == 200
    keys = {tool["key"] for tool in response.json()["tools"]}
    assert {"plink19", "plink20", "beagle", "flare"}.issubset(keys)


@pytest.mark.django_db
def test_job_bundle_download_returns_zip_with_manifest(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    user = get_user_model().objects.create_user(
        email="bundle@example.org",
        password="a-long-test-password",
        is_active=True,
        is_email_verified=True,
    )
    job = ToolJob.objects.create(
        owner=user,
        name="RNA pipeline",
        tool_key="rnaseq",
        function_key="salmon-expression-pipeline",
        input_group="rnaseq_archive",
        output_folder="rnaseq-tests",
        status=ToolJob.Status.SUCCEEDED,
    )
    result_path = job.result_root() / "result.de_results.tsv"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text("gene\tlog2FoldChange\tpadj\nGENE1\t1.2\t0.01\n", encoding="utf-8")
    JobOutput.objects.create(
        job=job,
        label="DE results",
        file_name="result.de_results.tsv",
        storage_path=str(result_path.relative_to(settings.MEDIA_ROOT)),
        size_bytes=result_path.stat().st_size,
    )

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(f"/api/jobs/{job.id}/download-all/")

    assert response.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content)))
    names = set(archive.namelist())
    assert any(name.endswith("/RESULTS_README.txt") for name in names)
    assert any(name.endswith("/result.de_results.tsv") for name in names)
    manifest_name = next(name for name in names if name.endswith("/RESULTS_README.txt"))
    manifest = archive.read(manifest_name).decode("utf-8")
    assert "Differential-expression analysis" in manifest
    assert "result.de_results.tsv" in manifest
