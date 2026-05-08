#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from plotting import association_records, column_name, manhattan_svg, qq_svg, read_table, report_html, top_hits, write_table


def build_metaxcan_command(args: argparse.Namespace, output_file: Path) -> list[str]:
    command = [
        args.python_bin,
        str(Path(args.metaxcan_software_dir) / "SPrediXcan.py"),
        "--model_db_path",
        args.model_db,
        "--covariance",
        args.covariance,
        "--gwas_file",
        args.gwas,
        "--snp_column",
        args.snp_column,
        "--effect_allele_column",
        args.effect_allele_column,
        "--non_effect_allele_column",
        args.non_effect_allele_column,
        "--output_file",
        str(output_file),
        "--overwrite",
        "--throw",
        "--verbosity",
        args.verbosity,
    ]
    optional_columns = {
        "--beta_column": args.beta_column,
        "--se_column": args.se_column,
        "--pvalue_column": args.pvalue_column,
        "--zscore_column": args.zscore_column,
        "--gwas_N": args.gwas_n,
        "--gwas_h2": args.gwas_h2,
    }
    for flag, value in optional_columns.items():
        if value not in {None, ""}:
            command.extend([flag, str(value)])
    if args.single_snp_model:
        command.append("--single_snp_model")
    return command


def annotation_lookup(path: str, gene_col: str, chr_col: str, pos_col: str) -> dict[str, dict[str, str]]:
    if not path:
        return {}
    rows = read_table(Path(path))
    if not rows:
        return {}
    first = rows[0]
    gene_name = column_name(first, [gene_col, "gene", "GENE", "ID"])
    chr_name = column_name(first, [chr_col, "CHR", "CHROM", "#CHROM"])
    pos_name = column_name(first, [pos_col, "P0", "POS", "BP"])
    if not (gene_name and chr_name and pos_name):
        return {}
    return {row[gene_name]: {"CHR": row[chr_name], "POS": row[pos_name]} for row in rows if row.get(gene_name)}


def create_twas_plot_input(twas_csv: Path, annotation: dict[str, dict[str, str]], out_path: Path) -> list[dict[str, str]]:
    rows = read_table(twas_csv)
    output_rows: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        gene = row.get("gene", "")
        location = annotation.get(gene, {})
        output_rows.append(
            {
                "gene": gene,
                "gene_name": row.get("gene_name", gene),
                "CHR": location.get("CHR", "1"),
                "POS": location.get("POS", str(index)),
                "pvalue": row.get("pvalue", ""),
                "zscore": row.get("zscore", ""),
                "effect_size": row.get("effect_size", ""),
            }
        )
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["gene", "gene_name", "CHR", "POS", "pvalue", "zscore", "effect_size"], delimiter="\t")
        writer.writeheader()
        writer.writerows(output_rows)
    return output_rows


def create_plots(plot_input: Path, out_prefix: Path, title: str) -> None:
    rows = read_table(plot_input)
    records = association_records(rows, p_col="pvalue", chr_col="CHR", pos_col="POS", id_col="gene", label_col="gene_name")
    top = top_hits(records)
    write_table(
        out_prefix.with_name(f"{out_prefix.name}.twas_top_hits.csv"),
        top,
        ["id", "label", "chromosome", "position", "pvalue", "minus_log10_p"],
    )
    manhattan = manhattan_svg(records, f"{title} gene association plot")
    qq = qq_svg(records, f"{title} QQ plot")
    out_prefix.with_name(f"{out_prefix.name}.twas_manhattan.svg").write_text(manhattan, encoding="utf-8")
    out_prefix.with_name(f"{out_prefix.name}.twas_qq.svg").write_text(qq, encoding="utf-8")
    out_prefix.with_name(f"{out_prefix.name}.twas_report.html").write_text(report_html(title, manhattan, qq, top), encoding="utf-8")
    summary = {
        "gene_count_plotted": len(records),
        "top_hit": top[0] if top else None,
    }
    out_prefix.with_name(f"{out_prefix.name}.twas_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run MetaXcan S-PrediXcan and create TWAS plots.")
    parser.add_argument("--python-bin", required=True)
    parser.add_argument("--metaxcan-software-dir", required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--gwas", required=True)
    parser.add_argument("--model-db", required=True)
    parser.add_argument("--covariance", required=True)
    parser.add_argument("--gene-annotation", default="")
    parser.add_argument("--gene-column", default="gene")
    parser.add_argument("--annotation-chr-column", default="CHR")
    parser.add_argument("--annotation-pos-column", default="P0")
    parser.add_argument("--snp-column", default="SNP")
    parser.add_argument("--effect-allele-column", default="A1")
    parser.add_argument("--non-effect-allele-column", default="A2")
    parser.add_argument("--beta-column", default="BETA")
    parser.add_argument("--se-column", default="")
    parser.add_argument("--pvalue-column", default="P")
    parser.add_argument("--zscore-column", default="ZSCORE")
    parser.add_argument("--gwas-n", default="")
    parser.add_argument("--gwas-h2", default="")
    parser.add_argument("--single-snp-model", action="store_true")
    parser.add_argument("--verbosity", default="10")
    args = parser.parse_args()

    out_prefix = Path(args.out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    result_csv = out_prefix.with_name(f"{out_prefix.name}.spredixcan.csv")
    command = build_metaxcan_command(args, result_csv)
    out_prefix.with_name(f"{out_prefix.name}.metaxcan_command.txt").write_text(shlex.join(command) + "\n", encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(Path(args.metaxcan_software_dir))}
    stdout_path = out_prefix.with_name(f"{out_prefix.name}.metaxcan_stdout.txt")
    stderr_path = out_prefix.with_name(f"{out_prefix.name}.metaxcan_stderr.txt")
    with stdout_path.open("wb") as stdout_handle, stderr_path.open("wb") as stderr_handle:
        process = subprocess.run(command, stdout=stdout_handle, stderr=stderr_handle, env=env, check=False)
    if process.returncode != 0:
        return process.returncode
    annotations = annotation_lookup(args.gene_annotation, args.gene_column, args.annotation_chr_column, args.annotation_pos_column)
    plot_input = out_prefix.with_name(f"{out_prefix.name}.twas_plot_input.tsv")
    create_twas_plot_input(result_csv, annotations, plot_input)
    create_plots(plot_input, out_prefix, "S-PrediXcan TWAS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
