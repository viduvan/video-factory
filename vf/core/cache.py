"""Content-addressed cache: same inputs -> same file, never regenerated."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any


def key(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class Cache:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, bucket: str, k: str, ext: str) -> Path:
        d = self.root / bucket
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{k}.{ext.lstrip('.')}"

    def has(self, bucket: str, k: str, ext: str) -> bool:
        p = self.path(bucket, k, ext)
        return p.exists() and p.stat().st_size > 0
