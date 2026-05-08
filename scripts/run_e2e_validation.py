#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bioportal.settings")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "1")
allowed_hosts = {host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()}
allowed_hosts.add("testserver")
os.environ["DJANGO_ALLOWED_HOSTS"] = ",".join(sorted(allowed_hosts))


def setup_django(project_root: Path) -> None:
    backend = project_root / "backend"
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    import django

    django.setup()


def upload(client, path: Path, kind: str) -> str:
    with path.open("rb") as handle:
        response = client.post(
            "/api/uploads/direct/",
            {"expected_kind": kind, "file": handle},
            format="multipart",
        )
    if response.status_code >= 400:
        raise RuntimeError(f"Upload failed for {path.name}: {response.status_code} {response.content.decode()}")
    payload = response.json()
    if payload["status"] != "available":
        raise RuntimeError(f"Upload did not validate for {path.name}: {payload}")
    return payload["id"]


def submit_and_wait(client, payload: dict, timeout: int = 300) -> dict:
    response = client.post("/api/jobs/", payload, format="json")
    if response.status_code >= 400:
        raise RuntimeError(f"Job submission failed: {response.status_code} {response.content.decode()}")
    job = response.json()
    deadline = time.time() + timeout
    while job["status"] in {"pending", "queued", "running"} and time.time() < deadline:
        time.sleep(2)
        response = client.get(f"/api/jobs/{job['id']}/")
        if response.status_code >= 400:
            raise RuntimeError(f"Job poll failed: {response.status_code} {response.content.decode()}")
        job = response.json()
    if job["status"] != "succeeded":
        raise RuntimeError(
            f"{payload['tool_key']} {payload['function_key']} failed with status {job['status']}: "
            f"{job.get('error_message')}\nSTDERR:\n{job.get('stderr_tail')}"
        )
    if not job.get("outputs"):
        raise RuntimeError(f"{payload['tool_key']} {payload['function_key']} succeeded but produced no registered outputs.")
    return job


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default="validation_artifacts/fixtures")
    parser.add_argument("--email", default="validation@example.test")
    parser.add_argument("--password", default="Validation12345!")
    parser.add_argument("--json-report", default="validation_artifacts/e2e_report.json")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[1]
    setup_django(project_root)

    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient

    fixtures = Path(args.fixtures).resolve()
    User = get_user_model()
    user, _created = User.objects.get_or_create(email=args.email)
    user.is_active = True
    user.is_email_verified = True
    user.set_password(args.password)
    user.save()

    client = APIClient()
    client.force_authenticate(user=user)

    uploads = {
        "plink19_bed": upload(client, fixtures / "plink19_test.bed", "plink_bed"),
        "plink19_bim": upload(client, fixtures / "plink19_test.bim", "plink_bim"),
        "plink19_fam": upload(client, fixtures / "plink19_test.fam", "plink_fam"),
        "plink2_pgen": upload(client, fixtures / "plink2_test.pgen", "plink2_pgen"),
        "plink2_pvar": upload(client, fixtures / "plink2_test.pvar", "plink2_pvar"),
        "plink2_psam": upload(client, fixtures / "plink2_test.psam", "plink2_psam"),
        "beagle_gt": upload(client, fixtures / "study.vcf", "vcf"),
        "flare_ref": upload(client, fixtures / "flare.ref.vcf", "vcf_or_bref3"),
        "flare_gt": upload(client, fixtures / "flare.gt.vcf", "vcf_or_bref3"),
        "flare_panel": upload(client, fixtures / "flare.ref.panel.txt", "ref_panel"),
        "flare_map": upload(client, fixtures / "genetic.map", "plink_map"),
        "gwas_pheno": upload(client, fixtures / "gwas_pheno.tsv", "phenotype_table"),
        "gwas_covar": upload(client, fixtures / "gwas_covar.tsv", "covariate_table"),
        "twas_gwas": upload(client, fixtures / "twas_gwas_summary.tsv", "gwas_summary"),
        "twas_model_db": upload(client, fixtures / "twas_model.db", "metaxcan_model_db"),
        "twas_covariance": upload(client, fixtures / "twas_covariance.txt", "metaxcan_covariance"),
        "twas_annotation": upload(client, fixtures / "twas_gene_annotation.tsv", "gene_annotation"),
        "dna_reads": upload(client, fixtures / "dna_reads.fastq.gz", "fastq"),
        "dna_reference": upload(client, fixtures / "dna_reference.fa", "fasta"),
        "rnaseq_archive": upload(client, fixtures / "rnaseq_reads.zip", "fastq_archive"),
        "rnaseq_sample_sheet": upload(client, fixtures / "rnaseq_sample_sheet.tsv", "sample_sheet"),
        "rnaseq_transcriptome": upload(client, fixtures / "rnaseq_transcriptome.fa", "fasta"),
        "rnaseq_tx2gene": upload(client, fixtures / "rnaseq_tx2gene.tsv", "tx2gene"),
    }

    tests = [
        {
            "name": "FASTQC report",
            "payload": {
                "tool_key": "fastqc",
                "function_key": "fastqc-report",
                "input_group": "fastq_single",
                "inputs": {"read1": uploads["dna_reads"]},
                "parameters": {"threads": 1},
                "output_folder": "validation/fastqc-defaults",
            },
        },
        {
            "name": "PLINK 1.9 allele frequency",
            "payload": {
                "tool_key": "plink19",
                "function_key": "freq",
                "input_group": "plink_bfile",
                "inputs": {"bed": uploads["plink19_bed"], "bim": uploads["plink19_bim"], "fam": uploads["plink19_fam"]},
                "parameters": {},
                "output_folder": "validation/plink19-defaults",
            },
        },
        {
            "name": "PLINK 2.0 allele frequency",
            "payload": {
                "tool_key": "plink20",
                "function_key": "freq",
                "input_group": "plink2_pfile",
                "inputs": {"pgen": uploads["plink2_pgen"], "pvar": uploads["plink2_pvar"], "psam": uploads["plink2_psam"]},
                "parameters": {},
                "output_folder": "validation/plink2-defaults",
            },
        },
        {
            "name": "GCTA make GRM",
            "payload": {
                "tool_key": "gcta",
                "function_key": "make-grm",
                "input_group": "plink_bfile",
                "inputs": {"bed": uploads["plink19_bed"], "bim": uploads["plink19_bim"], "fam": uploads["plink19_fam"]},
                "parameters": {"thread_num": 1},
                "output_folder": "validation/gcta-defaults",
            },
        },
        {
            "name": "BEAGLE phasing",
            "payload": {
                "tool_key": "beagle",
                "function_key": "phase",
                "input_group": "beagle_gt",
                "inputs": {"gt": uploads["beagle_gt"]},
                "parameters": {},
                "output_folder": "validation/beagle-defaults",
            },
        },
        {
            "name": "FLARE local ancestry",
            "payload": {
                "tool_key": "flare",
                "function_key": "local-ancestry",
                "input_group": "flare_local_ancestry",
                "inputs": {
                    "ref": uploads["flare_ref"],
                    "ref-panel": uploads["flare_panel"],
                    "gt": uploads["flare_gt"],
                    "map": uploads["flare_map"],
                },
                "parameters": {},
                "output_folder": "validation/flare-defaults",
            },
        },
        {
            "name": "GWAS PLINK2 visualization",
            "payload": {
                "tool_key": "association",
                "function_key": "gwas-plink2",
                "input_group": "plink2_pfile",
                "inputs": {
                    "pgen": uploads["plink2_pgen"],
                    "pvar": uploads["plink2_pvar"],
                    "psam": uploads["plink2_psam"],
                    "pheno": uploads["gwas_pheno"],
                    "covar": uploads["gwas_covar"],
                },
                "parameters": {"pheno_name": "TRAIT", "trait_type": "quantitative", "covar_names": "AGE,PC1", "glm_modifiers": "hide-covar"},
                "output_folder": "validation/gwas-defaults",
            },
        },
        {
            "name": "TWAS S-PrediXcan visualization",
            "payload": {
                "tool_key": "association",
                "function_key": "twas-spredixcan",
                "input_group": "twas_summary",
                "inputs": {
                    "gwas": uploads["twas_gwas"],
                    "model_db": uploads["twas_model_db"],
                    "covariance": uploads["twas_covariance"],
                    "gene_annotation": uploads["twas_annotation"],
                },
                "parameters": {},
                "output_folder": "validation/twas-defaults",
            },
        },
        {
            "name": "DNA variant pipeline",
            "payload": {
                "tool_key": "variant",
                "function_key": "gatk-variant-pipeline",
                "input_group": "dna_fastq_single",
                "inputs": {"read1": uploads["dna_reads"], "reference": uploads["dna_reference"]},
                "parameters": {"sample_name": "dna_validation_sample"},
                "output_folder": "validation/dna-variant-defaults",
            },
        },
        {
            "name": "RNA-seq expression pipeline",
            "payload": {
                "tool_key": "rnaseq",
                "function_key": "salmon-expression-pipeline",
                "input_group": "rnaseq_archive",
                "inputs": {
                    "reads_archive": uploads["rnaseq_archive"],
                    "sample_sheet": uploads["rnaseq_sample_sheet"],
                    "transcriptome": uploads["rnaseq_transcriptome"],
                    "tx2gene": uploads["rnaseq_tx2gene"],
                },
                "parameters": {
                    "threads": 2,
                    "library_type": "A",
                    "kmer_size": 23,
                    "run_differential_expression": True,
                    "reference_condition": "control",
                    "contrast_condition": "treatment",
                    "min_gene_count": 1,
                },
                "output_folder": "validation/rnaseq-defaults",
            },
        },
    ]

    results = []
    for test in tests:
        job = submit_and_wait(client, test["payload"])
        results.append(
            {
                "name": test["name"],
                "job_id": job["id"],
                "status": job["status"],
                "status_message": job["status_message"],
                "output_dir": job["output_dir"],
                "outputs": [output["file_name"] for output in job["outputs"]],
            }
        )
        print(f"PASS {test['name']}: {', '.join(results[-1]['outputs'])}")

    report_path = Path(args.json_report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(f"E2E validation report written to {report_path}")


if __name__ == "__main__":
    main()
