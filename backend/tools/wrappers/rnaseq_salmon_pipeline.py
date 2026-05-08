#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import shlex
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from sequencing_utils import (
    collect_fastqc_outputs,
    fasta_lengths,
    html_table,
    materialize_uncompressed,
    read_table,
    report_page,
    run_logged,
    safe_extract_zip,
    volcano_svg,
    write_json,
    write_table,
)


def normalized_columns(row: dict[str, str]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key, value in row.items():
        if key is None:
            continue
        clean_key = key.replace("\ufeff", "").strip().lower().lstrip("#")
        normalized[clean_key] = (value or "").strip()
    return normalized


def find_archive_member(extracted: list[Path], requested: str) -> Path:
    request = requested.strip()
    if not request:
        raise RuntimeError("Sample sheet referenced an empty FASTQ path.")
    matches = [path for path in extracted if path.name == Path(request).name or str(path).endswith(request)]
    if not matches:
        raise RuntimeError(f"Could not locate FASTQ file '{requested}' inside the uploaded archive.")
    if len(matches) > 1:
        exact = [path for path in matches if str(path).endswith(request)]
        if len(exact) == 1:
            return exact[0]
        raise RuntimeError(f"FASTQ file reference '{requested}' matched multiple files in the archive.")
    return matches[0]


def run_step(command: list[str], output_dir: Path, stem: str, stdout_override: Path | None = None) -> None:
    stdout_path = stdout_override or (output_dir / f"{stem}_stdout.txt")
    stderr_path = output_dir / f"{stem}_stderr.txt"
    run_logged(command, stdout_path, stderr_path)


def run_fastqc(fastqc_bin: str, input_path: Path, work_dir: Path, output_dir: Path, prefix: str) -> dict[str, Path]:
    command = [fastqc_bin, "--extract", "--quiet", "--outdir", str(work_dir), str(input_path)]
    run_step(command, output_dir, prefix)
    return collect_fastqc_outputs(input_path, work_dir, output_dir, prefix)


def benjamini_hochberg(pvalues: np.ndarray) -> np.ndarray:
    if len(pvalues) == 0:
        return pvalues
    order = np.argsort(pvalues)
    ranked = np.empty_like(pvalues, dtype=float)
    n = float(len(pvalues))
    cumulative = 1.0
    for index in range(len(order) - 1, -1, -1):
        rank = index + 1.0
        value = min(cumulative, pvalues[order[index]] * n / rank)
        cumulative = value
        ranked[order[index]] = value
    return ranked


def differential_expression(counts: pd.DataFrame, tpms: pd.DataFrame, metadata: pd.DataFrame, reference: str, contrast: str) -> tuple[pd.DataFrame, str]:
    try:
        from pydeseq2.dds import DeseqDataSet
        from pydeseq2.ds import DeseqStats

        dds = DeseqDataSet(counts=counts.round().astype(int), metadata=metadata, design_factors="condition", quiet=True)
        dds.deseq2()
        stats_result = DeseqStats(dds, contrast=["condition", contrast, reference], quiet=True)
        stats_result.summary()
        results = stats_result.results_df.reset_index().rename(columns={"index": "gene_id"})
        results["minus_log10_padj"] = -np.log10(results["padj"].clip(lower=1e-300))
        results["de_method"] = "PyDESeq2"
        return results, "PyDESeq2"
    except Exception:
        reference_samples = metadata.index[metadata["condition"] == reference]
        contrast_samples = metadata.index[metadata["condition"] == contrast]
        rows = []
        for gene_id in counts.columns:
            ref_values = np.log2(tpms.loc[reference_samples, gene_id].astype(float) + 1.0)
            contrast_values = np.log2(tpms.loc[contrast_samples, gene_id].astype(float) + 1.0)
            statistic, pvalue = stats.ttest_ind(contrast_values, ref_values, equal_var=False)
            mean_ref = float(tpms.loc[reference_samples, gene_id].astype(float).mean())
            mean_contrast = float(tpms.loc[contrast_samples, gene_id].astype(float).mean())
            rows.append(
                {
                    "gene_id": gene_id,
                    "baseMean": float(counts[gene_id].mean()),
                    "log2FoldChange": math.log2((mean_contrast + 1.0) / (mean_ref + 1.0)),
                    "stat": float(statistic) if statistic == statistic else 0.0,
                    "pvalue": float(pvalue) if pvalue == pvalue else 1.0,
                }
            )
        results = pd.DataFrame(rows)
        results["padj"] = benjamini_hochberg(results["pvalue"].fillna(1.0).to_numpy())
        results["minus_log10_padj"] = -np.log10(results["padj"].clip(lower=1e-300))
        results["de_method"] = "Welch t-test on log2(TPM+1)"
        return results, "Welch t-test on log2(TPM+1)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run FastQC, fastp, Salmon, and optional differential expression.")
    parser.add_argument("--fastqc-bin", required=True)
    parser.add_argument("--fastp-bin", required=True)
    parser.add_argument("--salmon-bin", required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--reads-archive", required=True)
    parser.add_argument("--sample-sheet", required=True)
    parser.add_argument("--transcriptome", required=True)
    parser.add_argument("--tx2gene", required=True)
    parser.add_argument("--threads", default="2")
    parser.add_argument("--library-type", default="A")
    parser.add_argument("--kmer-size", default="23")
    parser.add_argument("--qualified-quality-phred", default="20")
    parser.add_argument("--length-required", default="20")
    parser.add_argument("--run-differential-expression", action="store_true")
    parser.add_argument("--reference-condition", default="")
    parser.add_argument("--contrast-condition", default="")
    parser.add_argument("--min-gene-count", default="1")
    args = parser.parse_args()

    output_dir = Path(args.out_prefix).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = output_dir / "rnaseq_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    extracted = safe_extract_zip(Path(args.reads_archive), work_dir / "reads")
    sample_rows = [normalized_columns(row) for row in read_table(Path(args.sample_sheet))]
    if not sample_rows:
        raise RuntimeError("Sample sheet did not contain any RNA-seq samples.")
    required_sample_columns = {"sample_id"}
    allowed_read_columns = {"read1", "fastq_1"}
    for index, sample in enumerate(sample_rows, start=1):
        missing = sorted(column for column in required_sample_columns if not sample.get(column))
        if missing:
            raise RuntimeError(f"Sample sheet row {index} is missing required column(s): {', '.join(missing)}")
        if not any(sample.get(column) for column in allowed_read_columns):
            raise RuntimeError(f"Sample sheet row {index} must provide read1 or fastq_1.")
        if args.run_differential_expression and not sample.get("condition"):
            raise RuntimeError(
                f"Sample sheet row {index} must provide a condition value when differential expression is enabled."
            )
    tx2gene_rows = [normalized_columns(row) for row in read_table(Path(args.tx2gene))]
    transcriptome = materialize_uncompressed(Path(args.transcriptome), work_dir / "transcriptome.fa")
    tx_lengths = fasta_lengths(transcriptome)
    tx2gene = {row["transcript_id"]: row["gene_id"] for row in tx2gene_rows}
    gene_lengths: dict[str, list[int]] = {}
    for transcript_id, gene_id in tx2gene.items():
        gene_lengths.setdefault(gene_id, []).append(tx_lengths.get(transcript_id, 0))
    mean_gene_length = {gene_id: max(1, int(np.mean(lengths))) for gene_id, lengths in gene_lengths.items()}

    index_dir = work_dir / "salmon_index"
    index_command = [args.salmon_bin, "index", "-t", str(transcriptome), "-i", str(index_dir), "-k", str(args.kmer_size)]
    run_step(index_command, output_dir, "result.salmon_index")
    commands = [shlex.join(index_command)]

    gene_counts: dict[str, dict[str, float]] = {}
    gene_tpms: dict[str, dict[str, float]] = {}
    gene_rpkm: dict[str, dict[str, float]] = {}
    sample_summary_rows = []
    sample_conditions: dict[str, str] = {}

    for sample in sample_rows:
        sample_id = sample["sample_id"]
        condition = sample.get("condition", "").strip()
        sample_conditions[sample_id] = condition
        read1 = find_archive_member(extracted, sample.get("read1") or sample.get("fastq_1", ""))
        read2_name = sample.get("read2") or sample.get("fastq_2", "")
        read2 = find_archive_member(extracted, read2_name) if read2_name else None

        run_fastqc(args.fastqc_bin, read1, work_dir, output_dir, f"result.{sample_id}.raw_read1_fastqc")
        if read2:
            run_fastqc(args.fastqc_bin, read2, work_dir, output_dir, f"result.{sample_id}.raw_read2_fastqc")

        trimmed_r1 = work_dir / f"{sample_id}.trimmed.read1.fastq.gz"
        trimmed_r2 = work_dir / f"{sample_id}.trimmed.read2.fastq.gz"
        fastp_html = output_dir / f"result.{sample_id}.fastp_report.html"
        fastp_json = output_dir / f"result.{sample_id}.fastp.json"
        fastp_command = [
            args.fastp_bin,
            "-i",
            str(read1),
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
        if read2:
            fastp_command.extend(["-I", str(read2), "-O", str(trimmed_r2)])
        commands.append(shlex.join(fastp_command))
        run_step(fastp_command, output_dir, f"result.{sample_id}.fastp")

        run_fastqc(args.fastqc_bin, trimmed_r1, work_dir, output_dir, f"result.{sample_id}.trimmed_read1_fastqc")
        if read2:
            run_fastqc(args.fastqc_bin, trimmed_r2, work_dir, output_dir, f"result.{sample_id}.trimmed_read2_fastqc")

        quant_dir = work_dir / f"{sample_id}.salmon"
        quant_command = [
            args.salmon_bin,
            "quant",
            "-i",
            str(index_dir),
            "-l",
            str(args.library_type),
            "-o",
            str(quant_dir),
            "-p",
            str(args.threads),
            "--validateMappings",
        ]
        if read2:
            quant_command.extend(["-1", str(trimmed_r1), "-2", str(trimmed_r2)])
        else:
            quant_command.extend(["-r", str(trimmed_r1)])
        commands.append(shlex.join(quant_command))
        run_step(quant_command, output_dir, f"result.{sample_id}.salmon")

        quant_sf = quant_dir / "quant.sf"
        copied_quant = output_dir / f"result.{sample_id}.quant.sf"
        copied_quant.write_text(quant_sf.read_text(encoding="utf-8"), encoding="utf-8")
        quant_rows = pd.read_csv(quant_sf, sep="\t")
        quant_rows["gene_id"] = quant_rows["Name"].map(tx2gene)
        quant_rows = quant_rows.dropna(subset=["gene_id"]).copy()
        gene_table = quant_rows.groupby("gene_id", as_index=False).agg({"TPM": "sum", "NumReads": "sum"})
        total_counts = float(gene_table["NumReads"].sum()) or 1.0
        per_sample_counts = {}
        per_sample_tpm = {}
        per_sample_rpkm = {}
        for row in gene_table.itertuples(index=False):
            gene_id = row.gene_id
            count = float(row.NumReads)
            tpm = float(row.TPM)
            gene_len = mean_gene_length.get(gene_id, 1)
            rpkm = (count * 1_000_000_000.0) / (gene_len * total_counts) if gene_len else 0.0
            per_sample_counts[gene_id] = count
            per_sample_tpm[gene_id] = tpm
            per_sample_rpkm[gene_id] = rpkm
        gene_counts[sample_id] = per_sample_counts
        gene_tpms[sample_id] = per_sample_tpm
        gene_rpkm[sample_id] = per_sample_rpkm
        sample_summary_rows.append({"sample_id": sample_id, "condition": condition or "Not provided", "quantified_genes": len(per_sample_counts)})

    sample_ids = [row["sample_id"] for row in sample_rows]
    genes = sorted({gene for per_sample in gene_counts.values() for gene in per_sample})

    counts_df = pd.DataFrame([{gene: gene_counts[sample_id].get(gene, 0.0) for gene in genes} for sample_id in sample_ids], index=sample_ids)
    tpm_df = pd.DataFrame([{gene: gene_tpms[sample_id].get(gene, 0.0) for gene in genes} for sample_id in sample_ids], index=sample_ids)
    rpkm_df = pd.DataFrame([{gene: gene_rpkm[sample_id].get(gene, 0.0) for gene in genes} for sample_id in sample_ids], index=sample_ids)

    counts_df.index.name = "sample_id"
    tpm_df.index.name = "sample_id"
    rpkm_df.index.name = "sample_id"
    counts_df.reset_index().to_csv(output_dir / "result.gene_counts.tsv", sep="\t", index=False)
    tpm_df.reset_index().to_csv(output_dir / "result.gene_tpm.tsv", sep="\t", index=False)
    rpkm_df.reset_index().to_csv(output_dir / "result.gene_rpkm.tsv", sep="\t", index=False)
    write_table(output_dir / "result.sample_summary.tsv", sample_summary_rows, ["sample_id", "condition", "quantified_genes"])

    de_summary = {"method": "not run", "rows": 0}
    volcano_path = None
    de_results_path = None
    if args.run_differential_expression:
        metadata = pd.DataFrame({"condition": [sample_conditions[sample_id] for sample_id in sample_ids]}, index=sample_ids)
        unique_conditions = [condition for condition in dict.fromkeys(metadata["condition"].tolist()) if condition]
        if len(unique_conditions) < 2:
            raise RuntimeError("Differential expression requires at least two distinct condition labels in the sample sheet.")
        reference = args.reference_condition or ("control" if "control" in unique_conditions else unique_conditions[0])
        contrast = args.contrast_condition or next(condition for condition in unique_conditions if condition != reference)
        filtered_counts = counts_df.loc[:, counts_df.sum(axis=0) >= float(args.min_gene_count)]
        filtered_tpms = tpm_df.loc[:, filtered_counts.columns]
        results, method = differential_expression(filtered_counts, filtered_tpms, metadata, reference, contrast)
        de_results_path = output_dir / "result.de_results.tsv"
        results.to_csv(de_results_path, sep="\t", index=False)
        volcano_rows = results[["gene_id", "log2FoldChange", "minus_log10_padj"]].fillna(0).to_dict("records")
        volcano_path = output_dir / "result.de_volcano.svg"
        volcano_path.write_text(volcano_svg(volcano_rows, f"Differential expression: {contrast} vs {reference}"), encoding="utf-8")
        de_summary = {"method": method, "rows": int(len(results)), "reference_condition": reference, "contrast_condition": contrast}

    expression_preview = [[sample_id] + [f"{tpm_df.loc[sample_id, gene]:.3f}" for gene in genes[:5]] for sample_id in sample_ids]
    sections = [
        ("Samples", html_table(["Sample", "Condition", "Quantified genes"], [[row["sample_id"], row["condition"], row["quantified_genes"]] for row in sample_summary_rows])),
        ("Expression matrices", "<p><a href=\"result.gene_counts.tsv\">Counts</a> | <a href=\"result.gene_tpm.tsv\">TPM</a> | <a href=\"result.gene_rpkm.tsv\">RPKM</a></p>" + html_table(["Sample"] + genes[:5], expression_preview)),
    ]
    if volcano_path and de_results_path:
        sections.append(
            (
                "Differential expression",
                f"<p>Method: {de_summary['method']}</p><p><a href=\"{de_results_path.name}\">DE result table</a> | <a href=\"{volcano_path.name}\">Volcano plot</a></p><img src=\"{volcano_path.name}\" alt=\"Volcano plot\" style=\"max-width:100%; border:1px solid #d9dce7; border-radius:8px;\" />",
            )
        )
    (output_dir / "result.rnaseq_report.html").write_text(report_page("RNA-seq Quantification Pipeline", sections), encoding="utf-8")
    write_json(output_dir / "result.rnaseq_summary.json", {"samples": sample_summary_rows, "differential_expression": de_summary})
    (output_dir / "result.pipeline_commands.txt").write_text("\n".join(commands) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
