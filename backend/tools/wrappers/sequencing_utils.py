#!/usr/bin/env python3
from __future__ import annotations

import csv
import gzip
import html
import json
import math
import os
import shutil
import subprocess
import zipfile
from pathlib import Path


def open_text(path: Path):
    if path.name.lower().endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("rt", encoding="utf-8", errors="replace")


def read_table(path: Path) -> list[dict[str, str]]:
    with open_text(path) as handle:
        sample = handle.read(8192)
        handle.seek(0)
        delimiter = "\t" if "\t" in sample else ","
        reader = csv.DictReader(handle, delimiter=delimiter)
        return [dict(row) for row in reader]


def write_table(path: Path, rows: list[dict[str, object]], fieldnames: list[str], delimiter: str = "\t") -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def run_logged(command: list[str], stdout_path: Path, stderr_path: Path, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    effective_env = dict(os.environ)
    effective_env.setdefault("LC_ALL", "en_US.UTF-8")
    effective_env.setdefault("LANG", "en_US.UTF-8")
    if env:
        effective_env.update(env)
    with stdout_path.open("wb") as stdout_handle, stderr_path.open("wb") as stderr_handle:
        result = subprocess.run(command, cwd=cwd, env=effective_env, stdout=stdout_handle, stderr=stderr_handle, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}")


def safe_extract_zip(archive_path: Path, destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            member_path = Path(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise RuntimeError(f"Unsafe archive entry: {member.filename}")
            target = destination / member_path
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as sink:
                shutil.copyfileobj(source, sink)
            extracted.append(target)
    return extracted


def fasta_lengths(path: Path) -> dict[str, int]:
    lengths: dict[str, int] = {}
    current = None
    with open_text(path) as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(">"):
                current = line[1:].split()[0]
                lengths[current] = 0
            elif current:
                lengths[current] += len(line)
    return lengths


def materialize_uncompressed(path: Path, destination: Path) -> Path:
    if not path.name.lower().endswith(".gz"):
        return path
    destination.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "rb") as source, destination.open("wb") as sink:
        shutil.copyfileobj(source, sink)
    return destination


def fastqc_stem(path: Path) -> str:
    lower = path.name.lower()
    for suffix in (".fastq.gz", ".fq.gz", ".fastq", ".fq", ".bam", ".sam"):
        if lower.endswith(suffix):
            return path.name[: -len(suffix)]
    return path.stem


def collect_fastqc_outputs(input_path: Path, fastqc_out_dir: Path, output_dir: Path, prefix: str) -> dict[str, Path]:
    stem = fastqc_stem(input_path)
    html_src = fastqc_out_dir / f"{stem}_fastqc.html"
    zip_src = fastqc_out_dir / f"{stem}_fastqc.zip"
    summary_src = fastqc_out_dir / f"{stem}_fastqc" / "summary.txt"
    data_src = fastqc_out_dir / f"{stem}_fastqc" / "fastqc_data.txt"
    html_dest = output_dir / f"{prefix}_report.html"
    zip_dest = output_dir / f"{prefix}.zip"
    summary_dest = output_dir / f"{prefix}_summary.txt"
    data_dest = output_dir / f"{prefix}_data.txt"
    shutil.move(str(html_src), html_dest)
    shutil.move(str(zip_src), zip_dest)
    if summary_src.exists():
        shutil.copy2(summary_src, summary_dest)
    if data_src.exists():
        shutil.copy2(data_src, data_dest)
    return {"html": html_dest, "zip": zip_dest, "summary": summary_dest, "data": data_dest}


def parse_fastqc_summary(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    rows: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                rows.append({"status": parts[0], "module": parts[1]})
    return rows


def html_table(headers: list[str], rows: list[list[object]]) -> str:
    if not rows:
        return "<p>No rows available.</p>"
    thead = "".join(f"<th>{html.escape(str(header))}</th>" for header in headers)
    body = []
    for row in rows:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>")
    return f"<table><thead><tr>{thead}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def report_page(title: str, sections: list[tuple[str, str]]) -> str:
    body = "".join(f"<section><h2>{html.escape(name)}</h2>{content}</section>" for name, content in sections)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: Inter, Arial, sans-serif; margin: 24px; color: #1f2330; }}
    h1, h2 {{ margin: 0 0 12px; }}
    section {{ margin: 0 0 28px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #d9dce7; padding: 8px 10px; text-align: left; }}
    th {{ background: #f5f6fb; }}
    code {{ background: #f4f1fb; padding: 2px 5px; border-radius: 4px; }}
    ul {{ padding-left: 18px; }}
    .metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }}
    .metric-card {{ border: 1px solid #d9dce7; border-radius: 8px; padding: 12px; background: #fbfbfe; }}
  </style>
</head>
<body>
  <h1>{html.escape(title)}</h1>
  {body}
</body>
</html>
"""


def volcano_svg(rows: list[dict[str, float]], title: str) -> str:
    width, height = 900, 420
    margin_left, margin_bottom, margin_top, margin_right = 70, 50, 40, 30
    plot_width = width - margin_left - margin_right
    plot_height = height - margin_top - margin_bottom
    if not rows:
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
<text x="40" y="50" font-size="24" fill="#111827">{html.escape(title)}</text>
<text x="40" y="90" font-size="16" fill="#6b7280">No differential-expression rows available.</text>
</svg>"""
    max_x = max(abs(float(row.get("log2FoldChange", 0.0))) for row in rows) or 1.0
    max_y = max(float(row.get("minus_log10_padj", 0.0)) for row in rows) or 1.0
    circles = []
    for row in rows:
        x_val = float(row.get("log2FoldChange", 0.0))
        y_val = float(row.get("minus_log10_padj", 0.0))
        x = margin_left + ((x_val + max_x) / (2 * max_x)) * plot_width
        y = margin_top + plot_height - (y_val / max_y) * plot_height
        color = "#4e2a84" if y_val >= -math.log10(0.05) and abs(x_val) >= 1 else "#0087b5"
        circles.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}" fill-opacity="0.75" />')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />
<text x="{margin_left}" y="28" font-size="22" fill="#111827">{html.escape(title)}</text>
<line x1="{margin_left}" y1="{margin_top + plot_height}" x2="{margin_left + plot_width}" y2="{margin_top + plot_height}" stroke="#111827" />
<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_height}" stroke="#111827" />
<text x="{margin_left + plot_width / 2:.1f}" y="{height - 10}" text-anchor="middle" font-size="14" fill="#374151">log2 fold change</text>
<text x="18" y="{margin_top + plot_height / 2:.1f}" transform="rotate(-90 18 {margin_top + plot_height / 2:.1f})" text-anchor="middle" font-size="14" fill="#374151">-log10 adjusted p-value</text>
{''.join(circles)}
</svg>"""
