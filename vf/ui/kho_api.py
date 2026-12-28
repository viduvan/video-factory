"""API kho tư liệu: tìm, xem, đưa một tư liệu vào phim khác, trả lại đĩa của phần phụ. Dữ liệu ở vf/core/kho.py."""
from __future__ import annotations
import os, shutil
from pathlib import Path
from typing import Callable
from fastapi import APIRouter
from pydantic import BaseModel
from ..core import kho
from ..story import studio
from ..voice.store import Store

NHOM = {"phim": ["phim"], "giong": ["giong", "tts"], "nhac": ["music"], "anh": ["img"], "canh": ["canh", "do_hoa"]}
DUNG = {"music": "nhac", "img": "nguon", "canh": "nguon", "do_hoa": "nguon"}             # loại → thư mục trong phim tư liệu


class Use(BaseModel):
    slug: str


def router(projects: Path, store: Callable[[str], Store]) -> APIRouter:
    r = APIRouter(prefix="/api/kho"); K = lambda: kho.Kho(kho.folder(projects))          # noqa: E731

    @r.get("")
    def find(nhom: str = "phim", tim: str = "", du_an: str = "", bo: int = 0):
        if nhom not in NHOM:
            raise ValueError("Không có nhóm này")
        k = K(); n, L = k.find(NHOM[nhom], tim[:200], du_an, max(0, bo)); z = k.sizes(); tong = lambda T: {"n": sum(z[t]["n"] for t in T if t in z), "byte": sum(z[t]["byte"] for t in T if t in z)}
        return {"tong_so": n, "muc": [{**x, "dung_lai": x["loai"] in DUNG and not x["mat"]} for x in L], "nhom": {g: tong(T) for g, T in NHOM.items()}, "phu": tong([t for t in kho.PHU if t not in ("llm", "diemcat")]), "du_an": k.projects()}

    @r.post("/don")
    def clean():
        return {"byte": K().clean()}

    @r.post("/{i}/dung", status_code=201)
    def use(i: int, b: Use):
        """Chép tư liệu vào phim (nối cứng nếu được, không tốn thêm đĩa)."""
        x, s = K().get(i), store(b.slug); s._writable()
        if x["loai"] not in DUNG or x["mat"]:
            raise ValueError("Tư liệu này không dùng lại được")
        src = projects / x["tep"]; story = s.kind == "truyen"; d = ("nhac" if x["loai"] == "music" else "nen") if story else DUNG[x["loai"]]
        dst = s.root / d / f"kho_{i}{src.suffix}"; dst.parent.mkdir(exist_ok=True); rel = f"{d}/{dst.name}"
        if dst.exists():
            raise ValueError("Phim này đã có tư liệu này")
        try:
            os.link(src, dst)
        except OSError:
            shutil.copyfile(src, dst)
        if story:
            studio.save_settings(s, {d: {"files": studio.settings(s)[d]["files"] + [rel]}})
        elif d == "nguon":
            from ..footage import sua
            sua.add_source(s, x["mo_ta"][:60] or "Từ kho", file=rel, **({"ghi": "Ảnh minh hoạ tạo bằng AI"} if x["loai"] == "img" else {}))
        return {"file": rel}
    return r
