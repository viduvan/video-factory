"""Watermark as an ffmpeg drawtext chain (no Pillow dependency)."""
from __future__ import annotations


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", r"\:").replace("'", r"\'").replace("%", r"\%")


def watermark_filter(lines: list[str], opacity: float, h: int, font: str | None = None) -> str:
    if not lines:
        return ""
    big, small = max(18, h // 28), max(12, h // 48)
    ff = f":fontfile='{font}'" if font else ""
    parts, y = [], f"h-{small + 14}"
    # last line at bottom, first line above it
    for i, txt in enumerate(reversed(lines)):
        size = small if (i == 0 and len(lines) > 1) else big
        y_expr = f"h-{14 + (small + 6) * i + size}" if i else f"h-{14 + size}"
        parts.append(f"drawtext=text='{_esc(txt)}'{ff}:fontsize={size}:fontcolor=white@{opacity}"
                     f":borderw=1:bordercolor=black@{opacity*0.6:.2f}:x=w-tw-18:y={y_expr}")
    return ",".join(parts)
