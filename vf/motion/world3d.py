"""3D scenes (three.js) for motion.json: catalogue of worlds + shot timing. The JS side is stage3d.js and worlds/<name>.js.

Add a world: write worlds/<name>.js (same exports as song-bai-coc.js) and list it and its shots here."""
from __future__ import annotations
import hashlib
from pathlib import Path

HERE = Path(__file__).parent
WORLDS_DIR = HERE / "worlds"
THREE_DIR = HERE / "vendor" / "three"
WORLDS = {
    "song-bai-coc": {
        "desc": "Cửa sông ven biển lúc hoàng hôn, núi đá vôi, thuyền buồm, bãi cọc (Bạch Đằng 938 và các trận dùng bãi cọc)",
        "shots": {"doan-thuyen": "Đoàn thuyền buồm từ biển tiến vào, triều đang cao, chưa thấy cọc",
                  "trieu-rut": "Nước hạ dần, bãi cọc nhọn lộ ra",
                  "va-coc": "Thuyền quay ra, vướng cọc, nghiêng, nước và gỗ bắn lên (cần ≥ 4 s)"},
    },
}
HITS = (1.15, 1.95, 2.7)         # seconds into "va-coc" when boats 1–3 strike the stakes
CUT_LEAD = 0.35                  # cut this long before the keyword is spoken
MIN_SHOT = 1.2


def check(data: dict) -> None:
    w = WORLDS.get(data.get("world"))
    if w is None:
        raise ValueError(f"scene3d: world {data.get('world')!r} không có. Chọn: {', '.join(WORLDS)}")
    shots = data.get("shots") or []
    if not shots:
        raise ValueError("scene3d: cần ít nhất 1 mục trong shots")
    for s in shots:
        if s.get("shot") not in w["shots"]:
            raise ValueError(f"scene3d: shot {s.get('shot')!r} không có trong {data['world']}. Chọn: {', '.join(w['shots'])}")


def time_shots(shots: list[dict], T: dict, kw_time, warn) -> list[tuple[float, str]]:
    """Fill t0/t1 (absolute) and hits (relative to t0) in place; return the sound events."""
    n = len(shots)
    t0 = [T["s"]]
    for i, s in enumerate(shots[1:], 1):
        want = kw_time(s.get("kw"), i, n) - CUT_LEAD if s.get("kw") else T["s"] + (T["e"] - T["s"]) * i / n
        got = max(want, t0[-1] + MIN_SHOT)
        if got > want + 0.01:
            warn("shot %r starts %.1f s late: keyword too close to (or before) the previous shot", s["shot"], got - want)
        t0.append(round(got, 3))
    if t0[-1] > T["e"] - MIN_SHOT:
        raise ValueError(f"scene3d: {n} cú máy không đủ chỗ trong {T['e'] - T['s']:.1f} s – bớt shot hoặc kiểm tra thứ tự kw")
    ev = []
    for s, a, b in zip(shots, t0, t0[1:] + [T["e"]]):
        s["t0"], s["t1"], dur = a, b, b - a
        if s["shot"] == "doan-thuyen":
            ev += [(a + 0.4 + k * 1.15, "drum") for k in range(int(max(0, dur - 0.8) / 1.15) + 1)]
        elif s["shot"] == "trieu-rut":
            ev.append((a + 0.2, "tide"))
        elif s["shot"] == "va-coc":
            f = min(1.0, dur / 4.0)
            s["hits"] = [round(h * f, 3) for h in HITS]
            ev += [(a + h, "crash") for h in s["hits"]] + [(a + k * 0.575, "drum") for k in range(int(s["hits"][-1] / 0.575) + 1)]
    return ev


def revision() -> str:
    """Hash of the 3D code; stored in motion.html so cached video chunks are re-rendered when a world changes."""
    h = hashlib.sha256()
    for f in [HERE / "stage3d.js", *sorted(WORLDS_DIR.glob("*.js"))]:
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def importmap() -> dict:
    base = THREE_DIR.resolve().as_uri()
    return {"imports": {"three": f"{base}/three.module.min.js", "three/addons/": f"{base}/jsm/"}}


def page_data(names: list[str]) -> dict:
    return {"stage": (HERE / "stage3d.js").resolve().as_uri(), "names": names, "rev": revision()}
