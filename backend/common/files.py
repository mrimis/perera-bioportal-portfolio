from __future__ import annotations

import os
import re
from pathlib import Path


SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(filename: str, fallback: str = "upload.bin") -> str:
    name = Path(filename or fallback).name
    name = SAFE_NAME_RE.sub("_", name).strip("._")
    return name or fallback


def ensure_within_directory(path: Path, root: Path) -> None:
    resolved_path = path.resolve()
    resolved_root = root.resolve()
    if os.path.commonpath([resolved_path, resolved_root]) != str(resolved_root):
        raise ValueError(f"Path escapes storage root: {path}")


def tail_text(path: Path, max_bytes: int = 64 * 1024) -> str:
    if not path.exists():
        return ""
    size = path.stat().st_size
    with path.open("rb") as handle:
        if size > max_bytes:
            handle.seek(-max_bytes, os.SEEK_END)
        data = handle.read(max_bytes)
    return data.decode("utf-8", errors="replace")


def file_sha256(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()
