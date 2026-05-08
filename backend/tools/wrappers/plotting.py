from __future__ import annotations

import csv
import gzip
import html
import math
from pathlib import Path
from typing import Any


NU_PURPLE = "#4e2a84"
NU_TEAL = "#007fa3"
NU_GOLD = "#b08a00"
INK = "#1d1d1f"
MUTED = "#666a73"
LINE = "#e7e2ef"


def open_text(path: Path):
    if path.name.lower().endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("rt", encoding="utf-8", errors="replace")


def read_table(path: Path, max_rows: int | None = None) -> list[dict[str, str]]:
    with open_text(path) as handle:
        first = handle.readline()
        while first and not first.strip():
            first = handle.readline()
        if not first:
            return []
        delimiter = "," if "," in first and "\t" not in first else None
        lines = [first, *handle.readlines()]
    if delimiter:
        reader = csv.DictReader(lines, delimiter=delimiter)
        rows = [dict(row) for row in reader]
    else:
        header = first.strip().split()
        rows = []
        for line in lines[1:]:
            if not line.strip():
                continue
            values = line.strip().split()
            if len(values) < len(header):
                continue
            rows.append(dict(zip(header, values)))
            if max_rows and len(rows) >= max_rows:
                break
    return rows[:max_rows] if max_rows else rows


def write_table(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def column_name(row: dict[str, Any], candidates: list[str]) -> str | None:
    if not row:
        return None
    normalized = {key.lower().lstrip("#"): key for key in row.keys()}
    for candidate in candidates:
        key = normalized.get(candidate.lower().lstrip("#"))
        if key:
            return key
    return None


def as_float(value: Any) -> float | None:
    if value in {None, "", "NA", "NaN", "nan", "."}:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def as_position(value: Any, fallback: int) -> int:
    number = as_float(value)
    if number is None:
        return fallback
    return max(1, int(number))


def chromosome_sort_value(value: Any) -> tuple[int, str]:
    raw = str(value or "NA").strip().replace("chr", "").replace("CHR", "")
    special = {"X": 23, "Y": 24, "XY": 25, "MT": 26, "M": 26}
    upper = raw.upper()
    if upper in special:
        return special[upper], upper
    try:
        return int(float(raw)), raw
    except ValueError:
        return 999, raw


def association_records(
    rows: list[dict[str, str]],
    *,
    p_col: str | None = None,
    chr_col: str | None = None,
    pos_col: str | None = None,
    id_col: str | None = None,
    label_col: str | None = None,
) -> list[dict[str, Any]]:
    if not rows:
        return []
    first = rows[0]
    p_name = p_col or column_name(first, ["P", "PVAL", "PVALUE", "pvalue", "TWAS.P"])
    chr_name = chr_col or column_name(first, ["#CHROM", "CHROM", "CHR", "chromosome"])
    pos_name = pos_col or column_name(first, ["POS", "BP", "P0", "position"])
    id_name = id_col or column_name(first, ["ID", "SNP", "SNPID", "rsid", "gene"])
    label_name = label_col or column_name(first, ["gene_name", "GENENAME", "ID", "SNP", "gene"])
    if not p_name:
        raise ValueError("Could not find a p-value column for plotting.")

    records: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        p_value = as_float(row.get(p_name))
        if p_value is None or p_value <= 0:
            continue
        chrom = row.get(chr_name, "1") if chr_name else "1"
        position = as_position(row.get(pos_name), index) if pos_name else index
        records.append(
            {
                "chromosome": str(chrom),
                "position": position,
                "id": row.get(id_name, f"record_{index}") if id_name else f"record_{index}",
                "label": row.get(label_name, "") if label_name else "",
                "pvalue": min(max(p_value, 1e-300), 1.0),
                "minus_log10_p": -math.log10(min(max(p_value, 1e-300), 1.0)),
            }
        )
    return records


def top_hits(records: list[dict[str, Any]], limit: int = 50) -> list[dict[str, Any]]:
    ranked = sorted(records, key=lambda item: item["pvalue"])
    return ranked[:limit]


def downsample_records(records: list[dict[str, Any]], max_points: int = 75000) -> list[dict[str, Any]]:
    if len(records) <= max_points:
        return records
    top = top_hits(records, limit=min(5000, max_points // 5))
    top_ids = {(item["chromosome"], item["position"], item["id"]) for item in top}
    remaining = [item for item in records if (item["chromosome"], item["position"], item["id"]) not in top_ids]
    step = max(1, len(remaining) // max(1, max_points - len(top)))
    sampled = remaining[::step][: max_points - len(top)]
    return top + sampled


def manhattan_svg(records: list[dict[str, Any]], title: str, *, width: int = 1200, height: int = 560) -> str:
    records = downsample_records(records)
    if not records:
        return empty_svg(title, "No valid association p-values were available for plotting.", width, height)
    margin = {"left": 70, "right": 35, "top": 62, "bottom": 74}
    plot_w = width - margin["left"] - margin["right"]
    plot_h = height - margin["top"] - margin["bottom"]
    grouped: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        grouped.setdefault(record["chromosome"], []).append(record)
    chroms = sorted(grouped.keys(), key=chromosome_sort_value)
    offsets: dict[str, int] = {}
    cursor = 0
    for chrom in chroms:
        grouped[chrom].sort(key=lambda item: item["position"])
        offsets[chrom] = cursor
        cursor += max(item["position"] for item in grouped[chrom]) + 1
    total_x = max(cursor, 1)
    max_y = max(record["minus_log10_p"] for record in records)
    max_y = max(8.0, math.ceil(max_y + 1))

    def x_coord(record: dict[str, Any]) -> float:
        return margin["left"] + ((offsets[record["chromosome"]] + record["position"]) / total_x) * plot_w

    def y_coord(value: float) -> float:
        return margin["top"] + plot_h - (value / max_y) * plot_h

    parts = svg_header(width, height, title)
    parts.append(axis_lines(margin, width, height, plot_w, plot_h))
    for threshold, label, color in [(5e-8, "5e-8", NU_GOLD), (1e-5, "1e-5", MUTED)]:
        y = y_coord(-math.log10(threshold))
        if margin["top"] <= y <= margin["top"] + plot_h:
            parts.append(f'<line x1="{margin["left"]}" y1="{y:.2f}" x2="{width - margin["right"]}" y2="{y:.2f}" stroke="{color}" stroke-dasharray="5 5" stroke-width="1.4"/>')
            parts.append(f'<text x="{width - margin["right"] - 44}" y="{y - 6:.2f}" fill="{color}" font-size="12">{label}</text>')
    for chrom_index, chrom in enumerate(chroms):
        color = NU_PURPLE if chrom_index % 2 == 0 else NU_TEAL
        for record in grouped[chrom]:
            parts.append(
                f'<circle cx="{x_coord(record):.2f}" cy="{y_coord(record["minus_log10_p"]):.2f}" r="2.7" fill="{color}" opacity="0.82">'
                f'<title>{html.escape(str(record["id"]))} chr{html.escape(record["chromosome"])}:{record["position"]} p={record["pvalue"]:.3g}</title></circle>'
            )
    for chrom in chroms:
        chrom_records = grouped[chrom]
        mid = (x_coord(chrom_records[0]) + x_coord(chrom_records[-1])) / 2
        parts.append(f'<text x="{mid:.2f}" y="{height - 38}" text-anchor="middle" fill="{MUTED}" font-size="12">{html.escape(chrom)}</text>')
    parts.append(f'<text x="{width / 2}" y="{height - 12}" text-anchor="middle" fill="{INK}" font-size="14">Chromosome</text>')
    parts.append(f'<text transform="translate(20 {height / 2}) rotate(-90)" text-anchor="middle" fill="{INK}" font-size="14">-log10(p)</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def qq_svg(records: list[dict[str, Any]], title: str, *, width: int = 620, height: int = 560) -> str:
    pvalues = sorted(record["pvalue"] for record in records if 0 < record["pvalue"] <= 1)
    if not pvalues:
        return empty_svg(title, "No valid p-values were available for QQ plotting.", width, height)
    n = len(pvalues)
    observed = [-math.log10(p) for p in pvalues]
    expected = [-math.log10((index - 0.5) / n) for index in range(1, n + 1)]
    max_axis = max(1.0, math.ceil(max(max(observed), max(expected)) + 0.5))
    margin = {"left": 68, "right": 34, "top": 62, "bottom": 70}
    plot_w = width - margin["left"] - margin["right"]
    plot_h = height - margin["top"] - margin["bottom"]

    def x_coord(value: float) -> float:
        return margin["left"] + (value / max_axis) * plot_w

    def y_coord(value: float) -> float:
        return margin["top"] + plot_h - (value / max_axis) * plot_h

    parts = svg_header(width, height, title)
    parts.append(axis_lines(margin, width, height, plot_w, plot_h))
    parts.append(f'<line x1="{margin["left"]}" y1="{margin["top"] + plot_h}" x2="{margin["left"] + plot_w}" y2="{margin["top"]}" stroke="{MUTED}" stroke-dasharray="4 5" stroke-width="1.2"/>')
    step = max(1, n // 5000)
    for x_value, y_value in zip(expected[::step], observed[::step]):
        parts.append(f'<circle cx="{x_coord(x_value):.2f}" cy="{y_coord(y_value):.2f}" r="2.8" fill="{NU_PURPLE}" opacity="0.75"/>')
    parts.append(f'<text x="{width / 2}" y="{height - 16}" text-anchor="middle" fill="{INK}" font-size="14">Expected -log10(p)</text>')
    parts.append(f'<text transform="translate(20 {height / 2}) rotate(-90)" text-anchor="middle" fill="{INK}" font-size="14">Observed -log10(p)</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def svg_header(width: int, height: int, title: str) -> list[str]:
    escaped = html.escape(title)
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escaped}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="36" fill="{INK}" font-size="22" font-weight="800">{escaped}</text>',
    ]


def axis_lines(margin: dict[str, int], width: int, height: int, plot_w: int, plot_h: int) -> str:
    left = margin["left"]
    top = margin["top"]
    bottom = top + plot_h
    right = left + plot_w
    return (
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="{LINE}" stroke-width="2"/>'
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="{LINE}" stroke-width="2"/>'
    )


def empty_svg(title: str, message: str, width: int, height: int) -> str:
    parts = svg_header(width, height, title)
    parts.append(f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" fill="{MUTED}" font-size="16">{html.escape(message)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def report_html(title: str, manhattan: str, qq: str | None, top: list[dict[str, Any]]) -> str:
    rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(str(item.get('id', '')))}</td>"
        f"<td>{html.escape(str(item.get('label', '')))}</td>"
        f"<td>{html.escape(str(item.get('chromosome', '')))}</td>"
        f"<td>{html.escape(str(item.get('position', '')))}</td>"
        f"<td>{item.get('pvalue', ''):.4g}</td>"
        "</tr>"
        for item in top
    )
    qq_block = f"<section>{qq}</section>" if qq else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    body {{ margin: 0; padding: 28px; font-family: Aptos, Segoe UI, Arial, sans-serif; color: {INK}; background: #f7f5fb; }}
    main {{ max-width: 1240px; margin: 0 auto; display: grid; gap: 22px; }}
    section {{ background: #fff; border: 1px solid {LINE}; border-radius: 8px; padding: 18px; overflow: auto; }}
    h1 {{ margin: 0; font-size: 28px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; }}
    th, td {{ padding: 9px 10px; border-bottom: 1px solid {LINE}; text-align: left; }}
    th {{ color: {NU_PURPLE}; font-size: 12px; text-transform: uppercase; }}
  </style>
</head>
<body>
<main>
  <h1>{html.escape(title)}</h1>
  <section>{manhattan}</section>
  {qq_block}
  <section>
    <h2>Top associations</h2>
    <table>
      <thead><tr><th>ID</th><th>Label</th><th>Chromosome</th><th>Position</th><th>P-value</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>
</main>
</body>
</html>
"""
