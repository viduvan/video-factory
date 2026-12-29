"""Cho `vf run` / `vf agents run`: dùng lại các lượt đã thu và chọn trong VF Studio."""
from __future__ import annotations
from pathlib import Path
from ..core.log import get
from ..core.tts.service import Rendered
from .store import Store

log = get("vf.voice")


def chosen(root: Path, lines) -> list[Rendered] | None:
    """Đủ lượt hợp lệ cho mọi câu thì trả về theo thứ tự; thiếu dù một câu thì None (không trộn hai nguồn giọng)."""
    if not (Path(root) / "giong/cau").is_dir():
        return None
    store = Store(root); mine = store.lines(); cfg = store.config(); out = []
    if len(mine) != len(lines):
        return None
    for l, x in zip(lines, mine):
        j = store.current(x["id"])
        if not j or j["t"] != x["t"] or l.meta.get("orig", l.text) != x["t"] or store.other_voice(x, j, cfg):
            log.info("VF Studio: câu %s chưa thu xong → dùng giọng trong project.yaml", x["id"])
            return None
        l.role = x["role"]; l.meta["diem"] = round(j.get("diem", 0), 3)
        out.append(Rendered(l, store.root / "giong/cau" / f"{x['id']}.wav", j["dai"]))
    return out
