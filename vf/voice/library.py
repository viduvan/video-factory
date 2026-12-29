"""Kho giọng: giọng VieNeu có sẵn + giọng nhân bản có ghi chủ giọng và sự đồng ý (projects/_giong/)."""
from __future__ import annotations
import importlib.util, json, re, shutil, time, unicodedata, uuid
from functools import lru_cache
from pathlib import Path
from ..core.ffmpeg import duration, run
from .files import read_json, write_json

MIN_S, MAX_S = 3.0, 8.0


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFD", name.replace("đ", "d").replace("Đ", "D"))
    return re.sub(r"[^a-z0-9]+", "_", s.encode("ascii", "ignore").decode().lower()).strip("_")[:40]


@lru_cache(1)
def presets() -> list[dict]:
    """Đọc thẳng danh sách trong gói vieneu, không phải nạp model."""
    spec = importlib.util.find_spec("vieneu")
    p = Path(spec.origin).parent / "assets" / "voices_v3_turbo.json" if spec and spec.origin else None
    if p is None or not p.exists():
        return []
    rows = [{"ref": f"co_san:{n}", "name": n, "kind": "co_san", "gender": v.get("gender", ""),
             "description": v.get("description", ""), "rank": v.get("featured") or 999}
            for n, v in json.loads(p.read_text(encoding="utf-8")).get("presets", {}).items()]
    return sorted(rows, key=lambda r: r["rank"])


class Library:
    def __init__(self, projects: Path):
        self.root = Path(projects) / "_giong"

    def clones(self) -> list[dict]:
        return [read_json(f) for f in sorted(self.root.glob("*/giong.json"))]

    def list(self) -> list[dict]:
        return self.clones() + presets()

    def add(self, src: Path, start: float, end: float, name: str, owner: str, consent: bool) -> dict:
        name, owner = name.strip(), owner.strip()
        if not name or not owner:
            raise ValueError("Cần đặt tên giọng và ghi giọng của ai")
        if not consent:
            raise ValueError("Cần xác nhận chủ giọng đã đồng ý cho nhân bản")
        if start < 0 or end > duration(src) + 0.05:
            raise ValueError("Đoạn chọn nằm ngoài file")
        if not MIN_S - 0.01 <= end - start <= MAX_S + 0.01:
            raise ValueError(f"Mẫu giọng phải dài 3–8 giây (đang chọn {end - start:.1f} giây)")
        gid = f"{slugify(name) or 'giong'}_{uuid.uuid4().hex[:6]}"
        d = self.root / gid; d.mkdir(parents=True)
        run(["-ss", start, "-t", end - start, "-i", src, "-vn", "-ac", 1, "-ar", 48000, "-c:a", "pcm_s16le", d / "mau.wav"])
        info = {"ref": f"clone:{gid}", "name": name, "kind": "clone", "owner": owner, "consent": True,
                "created": time.strftime("%Y-%m-%d %H:%M"), "source": Path(src).name, "start": round(start, 2), "end": round(end, 2),
                "wav": f"_giong/{gid}/mau.wav"}
        write_json(d / "giong.json", info)
        return info

    def used_in(self) -> dict[str, list[str]]:
        """{ref: [phim đang chọn giọng đó]}."""
        out: dict[str, list[str]] = {}
        for f in sorted(self.root.parent.glob("[!._]*/giong/cau_hinh.json")):
            c = read_json(f, {})
            for ref in {c.get("voice"), *c.get("roles", {}).values()} - {None, ""}:
                out.setdefault(ref, []).append(f.parent.parent.name)
        return out

    def remove(self, ref: str) -> None:
        """Xoá hẳn giọng nhân bản: mẫu giọng, và file đã tải lên nếu không giọng nào khác lấy từ đó."""
        v = next((x for x in self.clones() if x["ref"] == ref), None)
        if v is None:
            raise ValueError("Chỉ xoá được giọng nhân bản đang có trong kho")
        shutil.rmtree(self.root / ref.partition(":")[2])
        if not any(x["source"] == v["source"] for x in self.clones()):
            (self.root / "_nguon" / Path(v["source"]).name).unlink(missing_ok=True)

    def resolve(self, ref: str) -> dict:
        """Tham số cho engine: {"voice": tên} hoặc {"ref_audio": đường dẫn}."""
        kind, _, key = ref.partition(":")
        if kind == "co_san" and key:
            return {"voice": key}
        if kind == "clone":
            for v in self.clones():
                if v["ref"] == ref:
                    return {"ref_audio": str(self.root / key / "mau.wav")}
        raise ValueError(f"Không có giọng '{ref}' trong kho giọng")
