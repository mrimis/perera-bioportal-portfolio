from __future__ import annotations

import re
import zipfile
from pathlib import Path

from common.files import safe_filename


def bundle_file_name(job) -> str:
    stem = safe_filename(job.name or f"{job.tool_key}-{job.function_key}", fallback=f"job_{job.id}")
    return f"{stem}_all_results.zip"


def bundle_root_name(job) -> str:
    stem = safe_filename(job.name or f"{job.tool_key}-{job.function_key}", fallback=f"job_{job.id}")
    return f"{stem}_{job.id}"


def _step_title(function: dict, index: int, fallback: str) -> str:
    steps = function.get("workflow_steps") or []
    if 0 <= index < len(steps):
        return steps[index]["title"]
    return fallback


def _fastqc_artifact_description(prefix: str, file_name: str) -> str:
    if file_name.endswith("_report.html"):
        return f"Interactive FastQC HTML report for {prefix}."
    if file_name.endswith(".zip"):
        return f"Native FastQC ZIP bundle for {prefix}, including all module assets."
    if file_name.endswith("_summary.txt"):
        return f"PASS/WARN/FAIL summary table for FastQC modules on {prefix}."
    if file_name.endswith("_data.txt"):
        return f"Detailed FastQC module metrics for {prefix}."
    if file_name.endswith("_stdout.txt"):
        return f"Standard output log emitted while FastQC analyzed {prefix}."
    if file_name.endswith("_stderr.txt"):
        return f"Standard error log emitted while FastQC analyzed {prefix}."
    return f"FastQC artifact generated for {prefix}."


def describe_output(job, function: dict, output) -> tuple[str, str]:
    file_name = output.file_name

    if job.function_key == "fastqc-report":
        return (
            _step_title(function, 0, "FastQC quality control"),
            _fastqc_artifact_description("the uploaded reads", file_name) if file_name != "result.fastqc_report.html" else "Browser summary page linking the FastQC outputs generated for the uploaded reads.",
        )

    if job.function_key == "gatk-variant-pipeline":
        raw_match = re.match(r"result\.(raw|trimmed)_read(\d+)_fastqc", file_name)
        if raw_match:
            phase, read_number = raw_match.groups()
            step_index = 0 if phase == "raw" else 2
            prefix = f"{phase} read {read_number}"
            return _step_title(function, step_index, "FastQC quality control"), _fastqc_artifact_description(prefix, file_name)
        if file_name in {"result.fastp_report.html", "result.fastp.json", "result.fastp_stdout.txt", "result.fastp_stderr.txt"} or file_name.startswith("result.trimmed.read"):
            descriptions = {
                "result.fastp_report.html": "Interactive fastp report summarizing trimming, filtering, quality, and adapter statistics.",
                "result.fastp.json": "Machine-readable fastp metrics and filtering summary.",
                "result.fastp_stdout.txt": "Standard output from fastp.",
                "result.fastp_stderr.txt": "Standard error from fastp.",
            }
            if file_name.startswith("result.trimmed.read"):
                return _step_title(function, 1, "Read trimming and filtering"), "Trimmed FASTQ file written by fastp and used as the alignment input."
            return _step_title(function, 1, "Read trimming and filtering"), descriptions[file_name]
        if file_name.startswith("result.reference_"):
            descriptions = {
                "result.reference_bwa_index_stdout.txt": "Standard output from BWA reference indexing.",
                "result.reference_bwa_index_stderr.txt": "Standard error from BWA reference indexing.",
                "result.reference_faidx_stdout.txt": "Standard output from samtools faidx reference indexing.",
                "result.reference_faidx_stderr.txt": "Standard error from samtools faidx reference indexing.",
                "result.reference_dict_stdout.txt": "Standard output from GATK CreateSequenceDictionary.",
                "result.reference_dict_stderr.txt": "Standard error from GATK CreateSequenceDictionary.",
            }
            return _step_title(function, 3, "Reference preparation and alignment"), descriptions.get(file_name, "Reference indexing artifact generated before alignment.")
        if file_name.startswith("result.aligned.") or file_name.startswith("result.bwa_mem_") or file_name.startswith("result.samtools_view_") or file_name.startswith("result.samtools_sort_") or file_name.startswith("result.samtools_index_"):
            descriptions = {
                "result.aligned.sam": "Raw SAM alignment produced by BWA-MEM before BAM conversion and sorting.",
                "result.aligned.bam": "Sorted BAM alignment used for QC and variant calling.",
                "result.aligned.bam.bai": "BAM index for rapid random access to the sorted alignment.",
                "result.bwa_mem_stdout.txt": "BWA-MEM standard output captured during alignment.",
                "result.bwa_mem_stderr.txt": "BWA-MEM log output captured during alignment.",
                "result.samtools_view_stdout.txt": "Standard output from samtools view while converting SAM to BAM.",
                "result.samtools_view_stderr.txt": "Standard error from samtools view while converting SAM to BAM.",
                "result.samtools_sort_stdout.txt": "Standard output from samtools sort.",
                "result.samtools_sort_stderr.txt": "Standard error from samtools sort.",
                "result.samtools_index_stdout.txt": "Standard output from samtools index.",
                "result.samtools_index_stderr.txt": "Standard error from samtools index.",
            }
            return _step_title(function, 3, "Reference preparation and alignment"), descriptions.get(file_name, "Alignment artifact generated during SAM/BAM creation.")
        if file_name in {"result.flagstat.txt", "result.stats.txt", "result.alignment_metrics.txt"} or file_name.startswith("result.samtools_flagstat_") or file_name.startswith("result.samtools_stats_") or file_name.startswith("result.gatk_alignment_metrics_"):
            descriptions = {
                "result.flagstat.txt": "samtools flagstat summary describing mapping totals and flag categories for the BAM file.",
                "result.stats.txt": "samtools stats report with extended alignment and sequence-level statistics.",
                "result.alignment_metrics.txt": "GATK CollectAlignmentSummaryMetrics output with BAM-level alignment QC metrics.",
                "result.samtools_flagstat_stderr.txt": "Standard error from samtools flagstat.",
                "result.samtools_stats_stderr.txt": "Standard error from samtools stats.",
                "result.gatk_alignment_metrics_stdout.txt": "Standard output from GATK CollectAlignmentSummaryMetrics.",
                "result.gatk_alignment_metrics_stderr.txt": "Standard error from GATK CollectAlignmentSummaryMetrics.",
            }
            return _step_title(function, 4, "Alignment quality control"), descriptions.get(file_name, "Alignment QC artifact generated after BAM creation.")
        if file_name.startswith("result.variants.vcf.gz") or file_name.startswith("result.gatk_haplotypecaller_"):
            descriptions = {
                "result.variants.vcf.gz": "Compressed VCF containing the called variants from GATK HaplotypeCaller.",
                "result.variants.vcf.gz.tbi": "Tabix index for the compressed VCF.",
                "result.gatk_haplotypecaller_stdout.txt": "Standard output from GATK HaplotypeCaller.",
                "result.gatk_haplotypecaller_stderr.txt": "Standard error/log output from GATK HaplotypeCaller.",
            }
            return _step_title(function, 5, "Variant calling and reporting"), descriptions.get(file_name, "Variant-calling artifact produced by GATK HaplotypeCaller.")
        if file_name in {"result.variant_report.html", "result.variant_summary.json"}:
            descriptions = {
                "result.variant_report.html": "Browser summary report combining read QC, trimming, alignment QC, and the top called variants.",
                "result.variant_summary.json": "Compact JSON summary of the variant-calling run and headline metrics.",
            }
            return _step_title(function, 5, "Variant calling and reporting"), descriptions[file_name]
        if file_name == "result.pipeline_commands.txt":
            return "Workflow bookkeeping", "Chronological list of pipeline commands executed for this DNA variant-calling run."
        if file_name == "stdout.txt":
            return "Workflow bookkeeping", "Top-level standard output captured from the wrapper that orchestrated the DNA pipeline."
        if file_name == "stderr.txt":
            return "Workflow bookkeeping", "Top-level standard error captured from the wrapper that orchestrated the DNA pipeline."

    if job.function_key == "salmon-expression-pipeline":
        raw_match = re.match(r"result\.([A-Za-z0-9_-]+)\.(raw|trimmed)_read(\d+)_fastqc", file_name)
        if raw_match:
            sample_id, phase, read_number = raw_match.groups()
            step_index = 1 if phase == "raw" else 3
            prefix = f"sample {sample_id} {phase} read {read_number}"
            return _step_title(function, step_index, "FastQC quality control"), _fastqc_artifact_description(prefix, file_name)
        fastp_match = re.match(r"result\.([A-Za-z0-9_-]+)\.fastp", file_name)
        if fastp_match:
            sample_id = fastp_match.group(1)
            descriptions = {
                ".fastp_report.html": f"Interactive fastp report for sample {sample_id}.",
                ".fastp.json": f"Machine-readable fastp metrics for sample {sample_id}.",
                ".fastp_stdout.txt": f"Standard output from fastp for sample {sample_id}.",
                ".fastp_stderr.txt": f"Standard error from fastp for sample {sample_id}.",
            }
            suffix = file_name[len(f"result.{sample_id}") :]
            return _step_title(function, 2, "Read trimming and filtering"), descriptions.get(suffix, f"fastp artifact generated for sample {sample_id}.")
        quant_match = re.match(r"result\.([A-Za-z0-9_-]+)\.(quant\.sf|salmon_stdout\.txt|salmon_stderr\.txt)$", file_name)
        if quant_match:
            sample_id, suffix = quant_match.groups()
            descriptions = {
                "quant.sf": f"Salmon quantification table for sample {sample_id}, including transcript abundance estimates.",
                "salmon_stdout.txt": f"Standard output from Salmon quantification for sample {sample_id}.",
                "salmon_stderr.txt": f"Standard error/log output from Salmon quantification for sample {sample_id}.",
            }
            return _step_title(function, 4, "Transcriptome indexing and quantification"), descriptions[suffix]
        if file_name in {"result.salmon_index_stdout.txt", "result.salmon_index_stderr.txt"}:
            descriptions = {
                "result.salmon_index_stdout.txt": "Standard output from building the Salmon transcriptome index.",
                "result.salmon_index_stderr.txt": "Standard error/log output from building the Salmon transcriptome index.",
            }
            return _step_title(function, 4, "Transcriptome indexing and quantification"), descriptions[file_name]
        if file_name in {"result.gene_counts.tsv", "result.gene_tpm.tsv", "result.gene_rpkm.tsv", "result.sample_summary.tsv"}:
            descriptions = {
                "result.gene_counts.tsv": "Gene-level count matrix aggregated across all samples.",
                "result.gene_tpm.tsv": "Gene-level TPM expression matrix aggregated across all samples.",
                "result.gene_rpkm.tsv": "Gene-level RPKM expression matrix aggregated across all samples.",
                "result.sample_summary.tsv": "Per-sample summary table listing condition labels and quantified gene counts.",
            }
            return _step_title(function, 5, "Gene-level matrix generation"), descriptions[file_name]
        if file_name in {"result.de_results.tsv", "result.de_volcano.svg"}:
            descriptions = {
                "result.de_results.tsv": "Differential-expression result table comparing the selected contrast and reference conditions.",
                "result.de_volcano.svg": "Volcano plot summarizing effect size and adjusted significance for differential-expression results.",
            }
            return _step_title(function, 6, "Differential-expression analysis"), descriptions[file_name]
        if file_name in {"result.rnaseq_report.html", "result.rnaseq_summary.json"}:
            descriptions = {
                "result.rnaseq_report.html": "Browser summary report linking the RNA-seq QC, quantification, expression matrices, and differential-expression outputs.",
                "result.rnaseq_summary.json": "Compact JSON summary of the RNA-seq workflow outputs and differential-expression status.",
            }
            return _step_title(function, 7, "Reporting and export"), descriptions[file_name]
        if file_name == "result.pipeline_commands.txt":
            return "Workflow bookkeeping", "Chronological list of commands executed for the RNA-seq workflow."
        if file_name == "stdout.txt":
            return "Workflow bookkeeping", "Top-level standard output captured from the RNA-seq wrapper."
        if file_name == "stderr.txt":
            return "Workflow bookkeeping", "Top-level standard error captured from the RNA-seq wrapper."

    if file_name.endswith(".html"):
        return "Generated report", "Browser-viewable report generated by the selected workflow."
    if file_name.endswith(".svg"):
        return "Generated visualization", "Vector plot generated by the selected workflow."
    if file_name.endswith(".json"):
        return "Generated metadata", "Machine-readable JSON metadata produced by the selected workflow."
    if file_name.endswith((".txt", ".tsv", ".csv")):
        return "Generated table/log", "Text output, table, or log produced by the selected workflow."
    return "Generated output", "Workflow output file generated by the selected analysis."


def build_bundle_manifest(job, function: dict, outputs) -> str:
    lines = [
        "Perera Lab BioPortal Results Bundle",
        "==================================",
        "",
        f"Job name: {job.name or f'{job.tool_key} {job.function_key}'}",
        f"Tool: {function.get('tool_label', job.tool_key)}",
        f"Function: {function.get('label', job.function_key)}",
        f"Stored output folder: {job.output_dir or 'not available'}",
        "",
        "Workflow overview:",
        function.get("description", ""),
        "",
    ]
    workflow_steps = function.get("workflow_steps") or []
    if workflow_steps:
        lines.append("Pipeline steps:")
        for step in workflow_steps:
            lines.append(f"- {step['title']}: {step['description']}")
        lines.append("")
    lines.append("Files in this bundle:")
    for output in outputs:
        step_title, description = describe_output(job, function, output)
        lines.extend(
            [
                f"- {output.file_name}",
                f"  Step: {step_title}",
                f"  Contains: {description}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def build_job_bundle(job, function: dict, outputs) -> Path:
    output_dir = job.result_root()
    output_dir.mkdir(parents=True, exist_ok=True)
    zip_path = output_dir / bundle_file_name(job)
    manifest_name = "RESULTS_README.txt"
    root_name = bundle_root_name(job)
    if zip_path.exists():
        zip_path.unlink()
    manifest = build_bundle_manifest(job, function, outputs)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        archive.writestr(f"{root_name}/{manifest_name}", manifest)
        for output in outputs:
            path = output.absolute_path
            if path.exists():
                archive.write(path, arcname=f"{root_name}/{output.file_name}")
    return zip_path
