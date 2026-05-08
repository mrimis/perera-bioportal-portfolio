#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from plotting import association_records, manhattan_svg, qq_svg, read_table, report_html, top_hits, write_table


def optional_flag(argv: list[str], flag: str, value: str | int | float | None) -> None:
    if value not in {None, ""}:
        argv.extend([flag, str(value)])


def input_args(args: argparse.Namespace) -> list[str]:
    if args.input_mode == "pfile":
        return ["--pfile", args.input_prefix]
    if args.input_mode == "bfile":
        return ["--bfile", args.input_prefix]
    if args.input_mode == "vcf":
        return ["--vcf", args.vcf]
    raise ValueError(f"Unsupported GWAS input mode: {args.input_mode}")


def build_plink2_command(args: argparse.Namespace) -> list[str]:
    command = [args.plink2_bin, *input_args(args)]
    optional_flag(command, "--pheno", args.pheno)
    optional_flag(command, "--pheno-name", args.pheno_name)
    optional_flag(command, "--covar", args.covar)
    if args.covar and args.covar_variance_standardize:
        command.append("--covar-variance-standardize")
    optional_flag(command, "--covar-name", args.covar_names)
    optional_flag(command, "--maf", args.maf)
    optional_flag(command, "--geno", args.geno)
    optional_flag(command, "--mind", args.mind)
    optional_flag(command, "--threads", args.threads)
    optional_flag(command, "--memory", args.memory_mb)
    modifiers = [item for item in shlex.split(args.glm_modifiers or "hide-covar") if item]
    command.extend(["--glm", *modifiers])
    command.extend(["--out", args.out_prefix])
    return command


def find_gwas_output(out_prefix: Path) -> Path:
    candidates = sorted(out_prefix.parent.glob(f"{out_prefix.name}*.glm.*"))
    candidates = [path for path in candidates if path.is_file()]
    if not candidates:
        raise FileNotFoundError("PLINK2 completed but no .glm association result file was found.")
    linear = [path for path in candidates if path.name.endswith(".glm.linear")]
    logistic = [path for path in candidates if ".glm.logistic" in path.name or ".glm.hybrid" in path.name]
    return (linear or logistic or candidates)[0]


def create_plots(gwas_path: Path, out_prefix: Path, title: str) -> None:
    rows = read_table(gwas_path)
    records = association_records(rows, p_col="P", chr_col="#CHROM", pos_col="POS", id_col="ID", label_col="ID")
    top = top_hits(records)
    write_table(
        out_prefix.with_name(f"{out_prefix.name}.gwas_top_hits.csv"),
        top,
        ["id", "label", "chromosome", "position", "pvalue", "minus_log10_p"],
    )
    manhattan = manhattan_svg(records, f"{title} Manhattan plot")
    qq = qq_svg(records, f"{title} QQ plot")
    out_prefix.with_name(f"{out_prefix.name}.gwas_manhattan.svg").write_text(manhattan, encoding="utf-8")
    out_prefix.with_name(f"{out_prefix.name}.gwas_qq.svg").write_text(qq, encoding="utf-8")
    out_prefix.with_name(f"{out_prefix.name}.gwas_report.html").write_text(report_html(title, manhattan, qq, top), encoding="utf-8")
    summary = {
        "input_result": str(gwas_path.name),
        "variant_count_plotted": len(records),
        "top_hit": top[0] if top else None,
    }
    out_prefix.with_name(f"{out_prefix.name}.gwas_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run PLINK2 GWAS and create browser-viewable plots.")
    parser.add_argument("--plink2-bin", required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--input-mode", choices=["pfile", "bfile", "vcf"], required=True)
    parser.add_argument("--input-prefix", default="")
    parser.add_argument("--vcf", default="")
    parser.add_argument("--pheno", required=True)
    parser.add_argument("--pheno-name", default="")
    parser.add_argument("--covar", default="")
    parser.add_argument("--covar-names", default="")
    parser.add_argument("--covar-variance-standardize", action="store_true")
    parser.add_argument("--trait-type", choices=["quantitative", "binary"], default="quantitative")
    parser.add_argument("--maf", default="")
    parser.add_argument("--geno", default="")
    parser.add_argument("--mind", default="")
    parser.add_argument("--threads", default="2")
    parser.add_argument("--memory-mb", default="4096")
    parser.add_argument("--glm-modifiers", default="hide-covar")
    args = parser.parse_args()

    out_prefix = Path(args.out_prefix)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    command = build_plink2_command(args)
    out_prefix.with_name(f"{out_prefix.name}.plink2_command.txt").write_text(shlex.join(command) + "\n", encoding="utf-8")
    stdout_path = out_prefix.with_name(f"{out_prefix.name}.plink2_stdout.txt")
    stderr_path = out_prefix.with_name(f"{out_prefix.name}.plink2_stderr.txt")
    with stdout_path.open("wb") as stdout_handle, stderr_path.open("wb") as stderr_handle:
        process = subprocess.run(command, stdout=stdout_handle, stderr=stderr_handle, check=False)
    if process.returncode != 0:
        return process.returncode
    gwas_result = find_gwas_output(out_prefix)
    create_plots(gwas_result, out_prefix, "PLINK2 GWAS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
