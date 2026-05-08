#!/usr/bin/env python3
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import zipfile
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


class ValidationFailure(RuntimeError):
    pass


class CatalogValidator:
    def __init__(self, client, user, fixtures: Path, output_root: str):
        self.client = client
        self.user = user
        self.fixtures = fixtures
        self.output_root = output_root.rstrip("/")
        self.upload_cache: dict[tuple[str, str], str] = {}
        self.results: list[dict] = []
        self._dependencies: dict[str, dict] = {}

    def upload(self, path: Path, kind: str) -> str:
        cache_key = (str(path.resolve()), kind)
        if cache_key in self.upload_cache:
            return self.upload_cache[cache_key]
        with path.open("rb") as handle:
            response = self.client.post(
                "/api/uploads/direct/",
                {"expected_kind": kind, "file": handle},
                format="multipart",
            )
        if response.status_code >= 400:
            raise ValidationFailure(f"Upload failed for {path.name}: {response.status_code} {response.content.decode()}")
        payload = response.json()
        if payload["status"] != "available":
            raise ValidationFailure(f"Upload validation failed for {path.name}: {payload}")
        self.upload_cache[cache_key] = payload["id"]
        return payload["id"]

    def submit_and_wait(self, payload: dict, timeout: int = 300) -> dict:
        response = self.client.post("/api/jobs/", payload, format="json")
        if response.status_code >= 400:
            raise ValidationFailure(f"Job submission failed: {response.status_code} {response.content.decode()}")
        job = response.json()
        deadline = time.time() + timeout
        while job["status"] in {"pending", "queued", "running"} and time.time() < deadline:
            time.sleep(1)
            poll = self.client.get(f"/api/jobs/{job['id']}/")
            if poll.status_code >= 400:
                raise ValidationFailure(f"Polling failed for {job['id']}: {poll.status_code} {poll.content.decode()}")
            job = poll.json()
        if job["status"] != "succeeded":
            raise ValidationFailure(
                f"{payload['tool_key']}::{payload['function_key']} failed with status {job['status']}: "
                f"{job.get('error_message')}\nSTDERR:\n{job.get('stderr_tail')}"
            )
        if not job.get("outputs"):
            raise ValidationFailure(f"{payload['tool_key']}::{payload['function_key']} succeeded but produced no outputs.")
        return job

    def verify_downloads(self, job: dict) -> dict:
        first_output_name = None
        for output in job["outputs"]:
            response = self.client.get(f"/api/jobs/{job['id']}/outputs/{output['id']}/download/")
            if response.status_code < 400:
                first_output_name = output["file_name"]
                break
        if first_output_name is None:
            raise ValidationFailure(f"No downloadable output succeeded for {job['id']}.")

        bundle_response = self.client.get(f"/api/jobs/{job['id']}/download-all/")
        bundle_content = self.response_bytes(bundle_response)
        if bundle_response.status_code >= 400 or not bundle_content:
            raise ValidationFailure(f"Bundle download failed for {job['id']}: {bundle_response.status_code}")

        with zipfile.ZipFile(io.BytesIO(bundle_content)) as archive:
            members = archive.namelist()
            if "RESULTS_README.txt" not in {Path(name).name for name in members}:
                raise ValidationFailure(f"Bundle for {job['id']} did not include RESULTS_README.txt")

        return {
            "first_output": first_output_name,
            "bundle_size": len(bundle_content),
        }

    @staticmethod
    def response_bytes(response) -> bytes:
        if getattr(response, "streaming", False):
            return b"".join(response.streaming_content)
        return response.content

    def job_output_path(self, job_id: str, suffix: str) -> Path:
        from jobs.models import ToolJob

        job = ToolJob.objects.get(id=job_id)
        for output in job.outputs.all():
            if output.file_name.endswith(suffix):
                return Path(output.absolute_path)
        raise ValidationFailure(f"Could not find output ending with {suffix} for job {job_id}")

    def ensure_plink19_split_x(self) -> dict:
        if "plink19_split_x" in self._dependencies:
            return self._dependencies["plink19_split_x"]
        job = self.submit_and_wait(
            {
                "tool_key": "plink19",
                "function_key": "split-x",
                "input_group": "plink_bfile",
                "inputs": self.base_plink19_inputs(),
                "parameters": {},
                "output_folder": f"{self.output_root}/dependencies/plink19-split-x",
            }
        )
        uploads = {
            "bed": self.upload(self.job_output_path(job["id"], ".bed"), "plink_bed"),
            "bim": self.upload(self.job_output_path(job["id"], ".bim"), "plink_bim"),
            "fam": self.upload(self.job_output_path(job["id"], ".fam"), "plink_fam"),
        }
        self._dependencies["plink19_split_x"] = uploads
        return uploads

    def ensure_plink20_split_par(self) -> dict:
        if "plink20_split_par" in self._dependencies:
            return self._dependencies["plink20_split_par"]
        job = self.submit_and_wait(
            {
                "tool_key": "plink20",
                "function_key": "split-par",
                "input_group": "plink2_pfile",
                "inputs": self.base_plink20_inputs(),
                "parameters": {},
                "output_folder": f"{self.output_root}/dependencies/plink20-split-par",
            }
        )
        uploads = {
            "pgen": self.upload(self.job_output_path(job["id"], ".pgen"), "plink2_pgen"),
            "pvar": self.upload(self.job_output_path(job["id"], ".pvar"), "plink2_pvar"),
            "psam": self.upload(self.job_output_path(job["id"], ".psam"), "plink2_psam"),
        }
        self._dependencies["plink20_split_par"] = uploads
        return uploads

    def ensure_gcta_grm(self) -> dict:
        if "gcta_grm" in self._dependencies:
            return self._dependencies["gcta_grm"]
        job = self.submit_and_wait(
            {
                "tool_key": "gcta",
                "function_key": "make-grm",
                "input_group": "plink_bfile",
                "inputs": self.base_plink19_inputs(),
                "parameters": {"thread_num": 1, "autosome": True},
                "output_folder": f"{self.output_root}/dependencies/gcta-make-grm",
            }
        )
        uploads = {
            "grm_bin": self.upload(self.job_output_path(job["id"], ".grm.bin"), "gcta_grm_bin"),
            "grm_nbin": self.upload(self.job_output_path(job["id"], ".grm.N.bin"), "gcta_grm_nbin"),
            "grm_id": self.upload(self.job_output_path(job["id"], ".grm.id"), "gcta_grm_id"),
        }
        self._dependencies["gcta_grm"] = uploads
        return uploads

    def ensure_flare_model(self) -> str:
        if "flare_model" in self._dependencies:
            return self._dependencies["flare_model"]["model"]
        job = self.submit_and_wait(
            {
                "tool_key": "flare",
                "function_key": "model-estimation",
                "input_group": "flare_local_ancestry",
                "inputs": self.flare_inputs(),
                "parameters": {"java_memory_gb": 2, "nthreads": 1},
                "output_folder": f"{self.output_root}/dependencies/flare-model-estimation",
            }
        )
        model_upload = self.upload(self.job_output_path(job["id"], ".model"), "flare_model")
        self._dependencies["flare_model"] = {"model": model_upload}
        return model_upload

    def base_plink19_inputs(self) -> dict[str, str]:
        return {
            "bed": self.upload(self.fixtures / "plink19_test.bed", "plink_bed"),
            "bim": self.upload(self.fixtures / "plink19_test.bim", "plink_bim"),
            "fam": self.upload(self.fixtures / "plink19_test.fam", "plink_fam"),
        }

    def base_plink20_inputs(self) -> dict[str, str]:
        return {
            "pgen": self.upload(self.fixtures / "plink2_test.pgen", "plink2_pgen"),
            "pvar": self.upload(self.fixtures / "plink2_test.pvar", "plink2_pvar"),
            "psam": self.upload(self.fixtures / "plink2_test.psam", "plink2_psam"),
        }

    def base_plink_vcf_inputs(self) -> dict[str, str]:
        return {"vcf": self.upload(self.fixtures / "study_plink.vcf", "vcf")}

    def reid_plink20_inputs(self) -> dict[str, str]:
        return {
            "pgen": self.upload(self.fixtures / "plink2_reid.pgen", "plink2_pgen"),
            "pvar": self.upload(self.fixtures / "plink2_reid.pvar", "plink2_pvar"),
            "psam": self.upload(self.fixtures / "plink2_test.psam", "plink2_psam"),
        }

    def flare_inputs(self) -> dict[str, str]:
        return {
            "ref": self.upload(self.fixtures / "flare.ref.vcf", "vcf_or_bref3"),
            "ref-panel": self.upload(self.fixtures / "flare.ref.panel.txt", "ref_panel"),
            "gt": self.upload(self.fixtures / "flare.gt.vcf", "vcf_or_bref3"),
            "map": self.upload(self.fixtures / "genetic.map", "plink_map"),
        }

    def plink20_read_freq_input(self) -> str:
        return self.upload(self.fixtures / "plink2_read_freq.afreq", "text_table")

    def payload_for(self, tool_key: str, function_key: str) -> dict:
        if tool_key == "fastqc":
            return {
                "tool_key": tool_key,
                "function_key": function_key,
                "input_group": "fastq_single",
                "inputs": {"read1": self.upload(self.fixtures / "dna_reads.fastq.gz", "fastq")},
                "parameters": {"threads": 1},
                "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
            }

        if tool_key == "plink19":
            if function_key == "annotate":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "report",
                    "inputs": {
                        "report": self.upload(self.fixtures / "plink_assoc_template.tsv", "text_table"),
                        "attrib": self.upload(self.fixtures / "attrib_ranges.tsv", "text_table"),
                    },
                    "parameters": {},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "dosage":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "dosage",
                    "inputs": {
                        "dosage": self.upload(self.fixtures / "plink_dosage.dosage", "dosage_table"),
                        "fam": self.upload(self.fixtures / "plink19_test.fam", "plink_fam"),
                        "map": self.upload(self.fixtures / "plink_source.map", "plink_map"),
                    },
                    "parameters": {},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "merge":
                inputs = self.base_plink19_inputs()
                inputs["merge_list"] = self.upload(self.fixtures / "merge_list.txt", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "merge-x":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": self.ensure_plink19_split_x(), "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "zero-cluster":
                inputs = self.base_plink19_inputs()
                inputs["within"] = self.upload(self.fixtures / "within_clusters.tsv", "text_table")
                inputs["zero_cluster_map"] = self.upload(self.fixtures / "zero_cluster_map.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "update-map":
                inputs = self.base_plink19_inputs()
                inputs["update_map"] = self.upload(self.fixtures / "update_map.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "update-ids":
                inputs = self.base_plink19_inputs()
                inputs["update_ids"] = self.upload(self.fixtures / "update_ids.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "flip":
                inputs = self.base_plink19_inputs()
                inputs["flip_list"] = self.upload(self.fixtures / "flip_list.txt", "variant_list")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key in {"fst", "mh"}:
                inputs = self.base_plink19_inputs()
                inputs["within"] = self.upload(self.fixtures / "within_clusters.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "gxe":
                inputs = self.base_plink19_inputs()
                inputs["pheno"] = self.upload(self.fixtures / "plink_pheno.tsv", "text_table")
                inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "linear":
                inputs = self.base_plink19_inputs()
                inputs["pheno"] = self.upload(self.fixtures / "plink_pheno.tsv", "text_table")
                inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "logistic":
                inputs = self.base_plink19_inputs()
                inputs["pheno"] = self.upload(self.fixtures / "plink_case_pheno.tsv", "text_table")
                inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "write-covar":
                inputs = self.base_plink19_inputs()
                inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "perm":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": self.base_plink19_inputs(), "parameters": {"permutations": 25}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "set-tests":
                inputs = self.base_plink19_inputs()
                inputs["set_file"] = self.upload(self.fixtures / "set_file.set", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "clump":
                inputs = self.base_plink19_inputs()
                inputs["clump_file"] = self.upload(self.fixtures / "plink_assoc_template.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "gene-report":
                inputs = self.base_plink19_inputs()
                inputs["gene_report"] = self.upload(self.fixtures / "plink_assoc_template.tsv", "text_table")
                inputs["gene_list"] = self.upload(self.fixtures / "gene_regions.txt", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "meta-analysis":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "meta_files",
                    "inputs": {"meta_list": self.upload(self.fixtures / "meta_list.txt", "text_table")},
                    "parameters": {},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "twolocus":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "plink_bfile",
                    "inputs": self.base_plink19_inputs(),
                    "parameters": {"variant_a": "rs001", "variant_b": "rs002"},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "score":
                inputs = self.base_plink19_inputs()
                inputs["score_file"] = self.upload(self.fixtures / "plink_score.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "lasso":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": self.base_plink19_inputs(), "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "qfam":
                inputs = self.base_plink19_inputs()
                inputs["pheno"] = self.upload(self.fixtures / "plink_pheno.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {"advanced_flags": "--pheno-name TRAIT"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": self.base_plink19_inputs(), "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}

        if tool_key == "plink20":
            if function_key == "recover-var-ids":
                inputs = self.reid_plink20_inputs()
                inputs["recover_map"] = self.upload(self.fixtures / "recover_map.bim", "variant_id_map")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "normalize":
                inputs = self.base_plink20_inputs()
                inputs["fasta"] = self.upload(self.fixtures / "plink_reference.fa", "fasta")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "merge-par":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.ensure_plink20_split_par(), "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "fst":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.base_plink20_inputs(), "parameters": {"population_pheno": "GROUP"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "pgen-diff":
                inputs = {
                    "pgen": self.upload(self.fixtures / "plink2_test.pgen", "plink2_pgen"),
                    "pvar": self.upload(self.fixtures / "plink2_test.pvar", "plink2_pvar"),
                    "psam": self.upload(self.fixtures / "plink2_test.psam", "plink2_psam"),
                    "other_pgen": self.upload(self.fixtures / "pdiff_partner.pgen", "plink2_pgen"),
                    "other_pvar": self.upload(self.fixtures / "pdiff_partner.pvar", "plink2_pvar"),
                    "other_psam": self.upload(self.fixtures / "pdiff_partner.psam", "plink2_psam"),
                }
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "pgen_diff", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "ld":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "plink2_pfile",
                    "inputs": self.base_plink20_inputs(),
                    "parameters": {"variant_a": "rs001", "variant_b": "rs002", "advanced_flags": "--bad-ld"},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key in {"score", "score-list", "variant-score"}:
                inputs = self.base_plink20_inputs()
                if function_key == "score":
                    inputs["score_file"] = self.upload(self.fixtures / "plink2_score.tsv", "text_table")
                    inputs["read_freq"] = self.plink20_read_freq_input()
                    parameters = {}
                elif function_key == "score-list":
                    inputs["score_list"] = self.upload(self.fixtures / "score_list.txt", "text_table")
                    inputs["read_freq"] = self.plink20_read_freq_input()
                    parameters = {}
                else:
                    inputs["variant_score_file"] = self.upload(self.fixtures / "plink2_variant_score.tsv", "text_table")
                    parameters = {"advanced_flags": "--vscore-col-nums 3"}
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": parameters, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "glm":
                inputs = self.base_plink20_inputs()
                inputs["pheno"] = self.upload(self.fixtures / "plink_pheno.tsv", "text_table")
                inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": {"advanced_flags": "--covar-variance-standardize", "chromosome": "1"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key in {"gwas-ssf", "adjust-file"}:
                parameters = {"advanced_flags": "test=ADD"} if function_key == "adjust-file" else {}
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "assoc_report", "inputs": {"assoc_report": self.upload(self.fixtures / "plink2_glm_template.tsv", "text_table")}, "parameters": parameters, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "clump":
                inputs = self.base_plink20_inputs()
                inputs["clump_file"] = self.upload(self.fixtures / "plink2_glm_template.tsv", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key in {"het", "check-sex", "make-grm-bin", "pca"}:
                inputs = self.base_plink20_inputs()
                inputs["read_freq"] = self.plink20_read_freq_input()
                parameters = {}
                if function_key == "pca":
                    parameters["components"] = 4
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": parameters, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "sample-diff":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.base_plink20_inputs(), "parameters": {"sample_a": "FAM001_ADM001", "sample_b": "FAM001_ADM003", "advanced_flags": "id-delim=_"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "indep":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.base_plink20_inputs(), "parameters": {"advanced_flags": "--bad-ld"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "pheno-svd":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.base_plink20_inputs(), "parameters": {"advanced_flags": "--pheno-name QT,AGE"}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "pmerge":
                inputs = self.base_plink20_inputs()
                inputs["pmerge_list"] = self.upload(self.fixtures / "pmerge_list.txt", "text_table")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": inputs, "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink2_pfile", "inputs": self.base_plink20_inputs(), "parameters": {}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}

        if tool_key == "gcta":
            if function_key == "make-grm":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": self.base_plink19_inputs(), "parameters": {"thread_num": 1, "autosome": True}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "pca":
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "gcta_grm", "inputs": self.ensure_gcta_grm(), "parameters": {"thread_num": 1, "components": 4}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "reml":
                inputs = self.ensure_gcta_grm()
                inputs = {**inputs, "pheno": self.upload(self.fixtures / "gcta_pheno.tsv", "phenotype_table")}
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "gcta_grm", "inputs": inputs, "parameters": {"thread_num": 1}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "cojo-slct":
                inputs = self.base_plink19_inputs()
                inputs["cojo_file"] = self.upload(self.fixtures / "gcta_cojo.tsv", "gwas_summary")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {"thread_num": 1, "autosome": True, "cojo_p": 0.05, "cojo_wind": 1000}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            if function_key == "ld":
                inputs = self.base_plink19_inputs()
                inputs["ld_snps"] = self.upload(self.fixtures / "ld_snps.txt", "variant_list")
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "plink_bfile", "inputs": inputs, "parameters": {"thread_num": 1, "ld_wind": 1000, "ld_sig": 0.5}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}

        if tool_key == "beagle":
            if function_key == "phase":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "beagle_gt",
                    "inputs": {
                        "gt": self.upload(self.fixtures / "study.vcf", "vcf"),
                        "map": self.upload(self.fixtures / "genetic.map", "plink_map"),
                        "excludesamples": self.upload(self.fixtures / "sample_exclude_ids.txt", "sample_list"),
                        "excludemarkers": self.upload(self.fixtures / "exclude_markers.txt", "variant_list"),
                    },
                    "parameters": {"java_memory_gb": 2, "nthreads": 1},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "impute":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "beagle_gt",
                    "inputs": {
                        "gt": self.upload(self.fixtures / "study.vcf", "vcf"),
                        "ref": self.upload(self.fixtures / "flare.ref.vcf", "beagle_ref"),
                        "map": self.upload(self.fixtures / "genetic.map", "plink_map"),
                    },
                    "parameters": {"java_memory_gb": 2, "nthreads": 1},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }
            if function_key == "chrom-interval":
                return {
                    "tool_key": tool_key,
                    "function_key": function_key,
                    "input_group": "beagle_gt",
                    "inputs": {
                        "gt": self.upload(self.fixtures / "study.vcf", "vcf"),
                        "ref": self.upload(self.fixtures / "flare.ref.vcf", "beagle_ref"),
                        "map": self.upload(self.fixtures / "genetic.map", "plink_map"),
                    },
                    "parameters": {"java_memory_gb": 2, "nthreads": 1, "chrom": "1:1-12000"},
                    "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
                }

        if tool_key == "flare":
            if function_key == "model-reuse":
                inputs = self.flare_inputs()
                inputs["model"] = self.ensure_flare_model()
                return {"tool_key": tool_key, "function_key": function_key, "input_group": "flare_local_ancestry", "inputs": inputs, "parameters": {"java_memory_gb": 2, "nthreads": 1}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}
            return {"tool_key": tool_key, "function_key": function_key, "input_group": "flare_local_ancestry", "inputs": self.flare_inputs(), "parameters": {"java_memory_gb": 2, "nthreads": 1}, "output_folder": f"{self.output_root}/{tool_key}/{function_key}"}

        if tool_key == "association" and function_key == "gwas-plink2":
            inputs = self.base_plink20_inputs()
            inputs["pheno"] = self.upload(self.fixtures / "plink_pheno.tsv", "phenotype_table")
            inputs["covar"] = self.upload(self.fixtures / "plink_covar.tsv", "covariate_table")
            return {
                "tool_key": tool_key,
                "function_key": function_key,
                "input_group": "plink2_pfile",
                "inputs": inputs,
                "parameters": {"pheno_name": "TRAIT", "trait_type": "quantitative", "covar_names": "AGE,PC1", "threads": 1, "memory_mb": 2048, "chromosome": "1"},
                "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
            }
        if tool_key == "association" and function_key == "twas-spredixcan":
            return {
                "tool_key": tool_key,
                "function_key": function_key,
                "input_group": "twas_summary",
                "inputs": {
                    "gwas": self.upload(self.fixtures / "twas_gwas_summary.tsv", "gwas_summary"),
                    "model_db": self.upload(self.fixtures / "twas_model.db", "metaxcan_model_db"),
                    "covariance": self.upload(self.fixtures / "twas_covariance.txt", "metaxcan_covariance"),
                    "gene_annotation": self.upload(self.fixtures / "twas_gene_annotation.tsv", "gene_annotation"),
                },
                "parameters": {},
                "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
            }

        if tool_key == "variant":
            return {
                "tool_key": tool_key,
                "function_key": function_key,
                "input_group": "dna_fastq_single",
                "inputs": {"read1": self.upload(self.fixtures / "dna_reads.fastq.gz", "fastq"), "reference": self.upload(self.fixtures / "dna_reference.fa", "fasta")},
                "parameters": {"sample_name": "dna_validation", "threads": 1, "java_memory_mb": 2048},
                "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
            }

        if tool_key == "rnaseq":
            return {
                "tool_key": tool_key,
                "function_key": function_key,
                "input_group": "rnaseq_archive",
                "inputs": {
                    "reads_archive": self.upload(self.fixtures / "rnaseq_reads.zip", "fastq_archive"),
                    "sample_sheet": self.upload(self.fixtures / "rnaseq_sample_sheet.tsv", "sample_sheet"),
                    "transcriptome": self.upload(self.fixtures / "rnaseq_transcriptome.fa", "fasta"),
                    "tx2gene": self.upload(self.fixtures / "rnaseq_tx2gene.tsv", "tx2gene"),
                },
                "parameters": {"threads": 1, "run_differential_expression": True, "reference_condition": "control", "contrast_condition": "treatment"},
                "output_folder": f"{self.output_root}/{tool_key}/{function_key}",
            }

        raise ValidationFailure(f"No validation payload configured for {tool_key}::{function_key}")

    def run_function(self, tool_key: str, function_key: str) -> None:
        started = time.time()
        record = {
            "tool_key": tool_key,
            "function_key": function_key,
            "input_group": None,
            "status": "pending",
        }
        try:
            payload = self.payload_for(tool_key, function_key)
            record["input_group"] = payload["input_group"]
            job = self.submit_and_wait(payload, timeout=360)
            downloads = self.verify_downloads(job)
            record.update(
                {
                    "status": "passed",
                    "job_id": job["id"],
                    "output_dir": job["output_dir"],
                    "outputs": [output["file_name"] for output in job["outputs"]],
                    "first_output_download": downloads["first_output"],
                    "bundle_size": downloads["bundle_size"],
                    "seconds": round(time.time() - started, 2),
                }
            )
            print(f"PASS {tool_key}::{function_key} -> {len(job['outputs'])} outputs")
        except Exception as exc:  # noqa: BLE001
            record.update({"status": "failed", "error": str(exc), "seconds": round(time.time() - started, 2)})
            print(f"FAIL {tool_key}::{function_key} -> {exc}")
        self.results.append(record)

    def run(self) -> list[dict]:
        from tools.registry import registry

        for tool in registry.list_tools():
            for function in registry.list_functions(tool["key"]):
                self.run_function(tool["key"], function["key"])
        return self.results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default="/data/validation/fixtures")
    parser.add_argument("--email", default="full-validation@example.test")
    parser.add_argument("--password", default="Validation12345!")
    parser.add_argument("--json-report", default="/data/validation/full_catalog_report.json")
    parser.add_argument("--output-root", default="validation/full-catalog")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[1]
    setup_django(project_root)

    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient

    fixtures = Path(args.fixtures).resolve()
    required = [
        "plink19_test.bed",
        "plink2_test.pgen",
        "plink_dosage.dosage",
        "merge_list.txt",
        "pmerge_list.txt",
        "score_list.txt",
        "meta_list.txt",
        "plink2_reid.pgen",
        "pdiff_partner.pgen",
    ]
    missing = [name for name in required if not (fixtures / name).exists()]
    if missing:
        raise SystemExit(f"Missing validation fixtures: {', '.join(missing)}")

    User = get_user_model()
    user, _created = User.objects.get_or_create(email=args.email)
    user.is_active = True
    user.is_email_verified = True
    user.set_password(args.password)
    user.save()

    client = APIClient()
    client.force_authenticate(user=user)

    validator = CatalogValidator(client, user, fixtures, args.output_root)
    results = validator.run()

    report = {
        "summary": {
            "total": len(results),
            "passed": sum(1 for result in results if result["status"] == "passed"),
            "failed": sum(1 for result in results if result["status"] == "failed"),
        },
        "results": results,
    }

    report_path = Path(args.json_report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Full catalog validation report written to {report_path}")

    if report["summary"]["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
