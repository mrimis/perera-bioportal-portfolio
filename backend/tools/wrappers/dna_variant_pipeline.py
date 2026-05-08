#!/usr/bin/env python3
from __future__ import annotations

import argparse
import gzip
import json
import shlex
import subprocess
from pathlib import Path

from sequencing_utils import (
    collect_fastqc_outputs,
    html_table,
    materialize_uncompressed,
    parse_fastqc_summary,
    report_page,
    run_logged,
    write_json,
)


def run_step(command: list[str], output_dir: Path, stem: str, stdout_override: Path | None = None) -> None:
    stdout_path = stdout_override or (output_dir / f"{stem}_stdout.txt")
    stderr_path = output_dir / f"{stem}_stderr.txt"
    run_logged(command, stdout_path, stderr_path)


def run_fastqc(fastqc_bin: str, input_path: Path, work_dir: Path, output_dir: Path, prefix: str) -> dict[str, Path]:
    command = [fastqc_bin, "--extract", "--quiet", "--outdir", str(work_dir), str(input_path)]
    run_step(command, output_dir, prefix)
    return collect_fastqc_outputs(input_path, work_dir, output_dir, prefix)


def ensure_reference_indexes(reference: Path, bwa_bin: str, samtools_bin: str, gatk_bin: str, output_dir: Path, java_mem_mb: int) -> None:
    bwa_suffixes = [".amb", ".ann", ".bwt", ".pac", ".sa"]
    if not all((reference.parent / f"{reference.name}{suffix}").exists() for suffix in bwa_suffixes):
        run_step([bwa_bin, "index", str(reference)], output_dir, "result.reference_bwa_index")
    fai_path = reference.parent / f"{reference.name}.fai"
    if not fai_path.exists():
        run_step([samtools_bin, "faidx", str(reference)], output_dir, "result.reference_faidx")
    dict_path = reference.with_suffix(".dict")
    if not dict_path.exists():
        run_step(
            [gatk_bin, "--java-options", f"-Xmx{java_mem_mb}m", "CreateSequenceDictionary", "-R", str(reference), "-O", str(dict_path)],
            output_dir,
            "result.reference_dict",
        )


def load_fastp_metrics(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def flagstat_rows(path: Path) -> list[list[str]]:
    rows = []
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                rows.append([stripped])
    return rows[:8]


def alignment_metric_rows(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    headers: list[str] = []
    values: list[str] = []
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith("CATEGORY"):
                headers = stripped.split("\t")
                values = next(handle).strip().split("\t")
                break
    if not headers or not values:
        return []
    kept = ["CATEGORY", "TOTAL_READS", "PF_READS_ALIGNED", "PCT_PF_READS_ALIGNED", "PF_HQ_ALIGNED_READS"]
    indexes = [headers.index(name) for name in kept if name in headers]
    return [[headers[index], values[index]] for index in indexes]


def variant_rows(path: Path) -> list[list[str]]:
    opener = gzip.open if path.name.endswith(".gz") else open
    rows: list[list[str]] = []
    with opener(path, "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 8:
                rows.append(parts[:8])
    return rows


def build_report(
    output_dir: Path,
    raw_qc: list[tuple[str, dict[str, Path]]],
    trimmed_qc: list[tuple[str, dict[str, Path]]],
    fastp_json: Path,
    flagstat_path: Path,
    alignment_metrics: Path,
    vcf_path: Path,
) -> None:
    fastp_metrics = load_fastp_metrics(fastp_json)
    before = fastp_metrics.get("summary", {}).get("before_filtering", {})
    after = fastp_metrics.get("summary", {}).get("after_filtering", {})
    fastp_cards = """
    <div class="metric-grid">
      <div class="metric-card"><strong>Reads before filtering</strong><br />{before_reads}</div>
      <div class="metric-card"><strong>Reads after filtering</strong><br />{after_reads}</div>
      <div class="metric-card"><strong>Bases Q20 after filtering</strong><br />{q20:.3f}</div>
      <div class="metric-card"><strong>Bases Q30 after filtering</strong><br />{q30:.3f}</div>
    </div>
    <p><a href="result.fastp_report.html">fastp HTML report</a> | <a href="result.fastp.json">fastp JSON</a></p>
    """.format(
        before_reads=before.get("total_reads", "n/a"),
        after_reads=after.get("total_reads", "n/a"),
        q20=float(after.get("q20_rate", 0.0)),
        q30=float(after.get("q30_rate", 0.0)),
    )
    raw_sections = []
    for label, artifact in raw_qc:
        summary = parse_fastqc_summary(artifact["summary"])
        raw_sections.append(
            f"<h3>{label}</h3><p><a href=\"{artifact['html'].name}\">HTML</a> | <a href=\"{artifact['zip'].name}\">ZIP</a></p>"
            + html_table(["Status", "Module"], [[row["status"], row["module"]] for row in summary])
        )
    trimmed_sections = []
    for label, artifact in trimmed_qc:
        summary = parse_fastqc_summary(artifact["summary"])
        trimmed_sections.append(
            f"<h3>{label}</h3><p><a href=\"{artifact['html'].name}\">HTML</a> | <a href=\"{artifact['zip'].name}\">ZIP</a></p>"
            + html_table(["Status", "Module"], [[row["status"], row["module"]] for row in summary])
        )
    variants = variant_rows(vcf_path)
    sections = [
        ("Raw-read FastQC", "".join(raw_sections)),
        ("fastp trimming", fastp_cards),
        ("Trimmed-read FastQC", "".join(trimmed_sections)),
        ("Alignment QC", html_table(["samtools flagstat"], flagstat_rows(flagstat_path)) + html_table(["Metric", "Value"], alignment_metric_rows(alignment_metrics))),
        ("Variant calls", html_table(["CHROM", "POS", "ID", "REF", "ALT", "QUAL", "FILTER", "INFO"], variants[:20])),
    ]
    (output_dir / "result.variant_report.html").write_text(report_page("DNA Variant Calling Pipeline", sections), encoding="utf-8")
    write_json(
        output_dir / "result.variant_summary.json",
        {
            "variant_count": len(variants),
            "first_variant": variants[0] if variants else [],
            "reads_before_filtering": before.get("total_reads", 0),
            "reads_after_filtering": after.get("total_reads", 0),
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run FastQC, fastp, BWA, samtools, and GATK HaplotypeCaller.")
    parser.add_argument("--fastqc-bin", required=True)
    parser.add_argument("--fastp-bin", required=True)
    parser.add_argument("--bwa-bin", required=True)
    parser.add_argument("--samtools-bin", required=True)
    parser.add_argument("--gatk-bin", required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--read1", required=True)
    parser.add_argument("--read2", default="")
    parser.add_argument("--sample-name", default="sample")
    parser.add_argument("--threads", default="2")
    parser.add_argument("--java-memory-mb", default="4096")
    parser.add_argument("--qualified-quality-phred", default="20")
    parser.add_argument("--length-required", default="30")
    parser.add_argument("--min-base-quality-score", default="18")
    parser.add_argument("--call-conf", default="20.0")
    args = parser.parse_args()

    output_dir = Path(args.out_prefix).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = output_dir / "dna_pipeline_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    commands = []

    raw_qc = [("Read 1", run_fastqc(args.fastqc_bin, Path(args.read1), work_dir, output_dir, "result.raw_read1_fastqc"))]
    if args.read2:
        raw_qc.append(("Read 2", run_fastqc(args.fastqc_bin, Path(args.read2), work_dir, output_dir, "result.raw_read2_fastqc")))

    trimmed_r1 = output_dir / "result.trimmed.read1.fastq.gz"
    trimmed_r2 = output_dir / "result.trimmed.read2.fastq.gz"
    fastp_html = output_dir / "result.fastp_report.html"
    fastp_json = output_dir / "result.fastp.json"
    fastp_command = [
        args.fastp_bin,
        "-i",
        args.read1,
        "-o",
        str(trimmed_r1),
        "-h",
        str(fastp_html),
        "-j",
        str(fastp_json),
        "--thread",
        str(args.threads),
        "--qualified_quality_phred",
        str(args.qualified_quality_phred),
        "--length_required",
        str(args.length_required),
    ]
    if args.read2:
        fastp_command.extend(["-I", args.read2, "-O", str(trimmed_r2)])
    commands.append(shlex.join(fastp_command))
    run_step(fastp_command, output_dir, "result.fastp")

    trimmed_qc = [("Trimmed read 1", run_fastqc(args.fastqc_bin, trimmed_r1, work_dir, output_dir, "result.trimmed_read1_fastqc"))]
    if args.read2:
        trimmed_qc.append(("Trimmed read 2", run_fastqc(args.fastqc_bin, trimmed_r2, work_dir, output_dir, "result.trimmed_read2_fastqc")))

    reference = materialize_uncompressed(Path(args.reference), work_dir / "reference.fa")
    ensure_reference_indexes(reference, args.bwa_bin, args.samtools_bin, args.gatk_bin, output_dir, int(args.java_memory_mb))

    sam_path = output_dir / "result.aligned.sam"
    rg = f"@RG\\tID:{args.sample_name}\\tSM:{args.sample_name}\\tPL:ILLUMINA"
    bwa_command = [args.bwa_bin, "mem", "-t", str(args.threads), "-R", rg, str(reference), str(trimmed_r1)]
    if args.read2:
        bwa_command.append(str(trimmed_r2))
    commands.append(shlex.join(bwa_command))
    run_step(bwa_command, output_dir, "result.bwa_mem", stdout_override=sam_path)

    bam_unsorted = work_dir / "aligned.unsorted.bam"
    run_step([args.samtools_bin, "view", "-b", "-o", str(bam_unsorted), str(sam_path)], output_dir, "result.samtools_view")
    bam_sorted = output_dir / "result.aligned.bam"
    run_step([args.samtools_bin, "sort", "-@", str(args.threads), "-o", str(bam_sorted), str(bam_unsorted)], output_dir, "result.samtools_sort")
    run_step([args.samtools_bin, "index", str(bam_sorted)], output_dir, "result.samtools_index")

    flagstat_path = output_dir / "result.flagstat.txt"
    run_step([args.samtools_bin, "flagstat", str(bam_sorted)], output_dir, "result.samtools_flagstat", stdout_override=flagstat_path)
    stats_path = output_dir / "result.stats.txt"
    run_step([args.samtools_bin, "stats", str(bam_sorted)], output_dir, "result.samtools_stats", stdout_override=stats_path)

    alignment_metrics = output_dir / "result.alignment_metrics.txt"
    collect_metrics_command = [
        args.gatk_bin,
        "--java-options",
        f"-Xmx{args.java_memory_mb}m",
        "CollectAlignmentSummaryMetrics",
        "-R",
        str(reference),
        "-I",
        str(bam_sorted),
        "-O",
        str(alignment_metrics),
    ]
    commands.append(shlex.join(collect_metrics_command))
    run_step(collect_metrics_command, output_dir, "result.gatk_alignment_metrics")

    vcf_path = output_dir / "result.variants.vcf.gz"
    haplotype_caller_command = [
        args.gatk_bin,
        "--java-options",
        f"-Xmx{args.java_memory_mb}m",
        "HaplotypeCaller",
        "-R",
        str(reference),
        "-I",
        str(bam_sorted),
        "-O",
        str(vcf_path),
        "--native-pair-hmm-threads",
        str(args.threads),
        "--min-base-quality-score",
        str(args.min_base_quality_score),
        "--standard-min-confidence-threshold-for-calling",
        str(args.call_conf),
    ]
    commands.append(shlex.join(haplotype_caller_command))
    run_step(haplotype_caller_command, output_dir, "result.gatk_haplotypecaller")

    (output_dir / "result.pipeline_commands.txt").write_text("\n".join(commands) + "\n", encoding="utf-8")
    build_report(output_dir, raw_qc, trimmed_qc, fastp_json, flagstat_path, alignment_metrics, vcf_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
