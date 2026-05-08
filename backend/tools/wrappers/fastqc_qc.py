#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shlex
from pathlib import Path

from sequencing_utils import collect_fastqc_outputs, html_table, parse_fastqc_summary, report_page, run_logged


def run_fastqc(fastqc_bin: str, input_path: Path, work_dir: Path, output_dir: Path, prefix: str, threads: str) -> dict[str, Path]:
    stdout_path = output_dir / f"{prefix}_stdout.txt"
    stderr_path = output_dir / f"{prefix}_stderr.txt"
    command = [fastqc_bin, "--extract", "--quiet", "--threads", str(threads), "--outdir", str(work_dir), str(input_path)]
    run_logged(command, stdout_path, stderr_path)
    return collect_fastqc_outputs(input_path, work_dir, output_dir, prefix)


def build_summary_report(output_dir: Path, artifacts: list[tuple[str, dict[str, Path]]]) -> None:
    sections = []
    for label, artifact in artifacts:
        rows = parse_fastqc_summary(artifact["summary"])
        table = html_table(["Status", "Module"], [[row["status"], row["module"]] for row in rows])
        links = (
            f'<p><a href="{artifact["html"].name}">FastQC HTML</a> | '
            f'<a href="{artifact["zip"].name}">FastQC ZIP</a></p>'
        )
        sections.append((label, links + table))
    report = report_page("FastQC Quality Control", sections)
    (output_dir / "result.fastqc_report.html").write_text(report, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run FastQC and reshape outputs for the bioportal UI.")
    parser.add_argument("--fastqc-bin", required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--read1", required=True)
    parser.add_argument("--read2", default="")
    parser.add_argument("--threads", default="1")
    args = parser.parse_args()

    output_dir = Path(args.out_prefix).parent
    work_dir = output_dir / "fastqc_work"
    work_dir.mkdir(parents=True, exist_ok=True)
    command_txt = output_dir / "result.fastqc_command.txt"
    inputs = [args.read1] + ([args.read2] if args.read2 else [])
    command_txt.write_text(shlex.join([args.fastqc_bin, "--extract", "--quiet", "--threads", str(args.threads), "--outdir", str(work_dir), *inputs]) + "\n", encoding="utf-8")

    artifacts = [("Read 1", run_fastqc(args.fastqc_bin, Path(args.read1), work_dir, output_dir, "result.read1_fastqc", args.threads))]
    if args.read2:
        artifacts.append(("Read 2", run_fastqc(args.fastqc_bin, Path(args.read2), work_dir, output_dir, "result.read2_fastqc", args.threads)))
    build_summary_report(output_dir, artifacts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
