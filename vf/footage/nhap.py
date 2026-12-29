"""Nạp phim làm bằng cong_cu/kich_hinh.py sang phim.json, ở một thư mục mới. Chỉ đọc thư mục cũ."""
from __future__ import annotations
import re, shutil
from pathlib import Path
from ..voice import files as F
from .hinh import info

MO_NET = {"bh0", "bh1", "bh2", "bh3", "bh4", "bh5", "bh6", "bh7", "t1", "t2", "t3", "t4", "mo", "mo2", "chui", "doi0", "lonnoi", "lontang", "lamphat", "trichb", ""}


def _const(path: Path) -> dict:
    """Chạy file hằng số mà không import (import sẽ ghi __pycache__ vào thư mục phim cũ)."""
    ns = {"__name__": "nhap", "__file__": str(path)}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), ns)
    return ns


def _pron(src: Path) -> dict:
    p = src / "cong_cu/thu_loi.py"
    m = re.search(r"^DOC=(\{.*?\})", p.read_text(encoding="utf-8"), re.M | re.S) if p.exists() else None
    import ast
    return ast.literal_eval(m[1]) if m else {}


def nhap(src: Path, dst: Path) -> list[str]:
    """Trả về danh sách điều cần biết (nguồn thiếu, cảnh đồ hoạ chưa chuyển được)."""
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if dst.exists() or dst.is_relative_to(src):
        raise ValueError("Thư mục mới phải chưa tồn tại và nằm ngoài phim cũ")
    k = _const(src / "cong_cu/kich_hinh.py"); note: list[str] = []
    hai = "CHULON" in k                                              # HCM202: nguồn là đường dẫn; VNR202: nguồn là mã YouTube
    old = {tuple([s["id"], s["n"], s["ss"]]): s for s in (F.read_json(src / "tam/moc.json", {}) or {}).get("S", []) if "n" in s}
    dst.mkdir(parents=True)
    def rel(p: Path) -> str:
        p = p.resolve()
        return str(Path("..") / p.relative_to(dst.parent)) if p.is_relative_to(dst.parent) else str(p)
    d: dict = {"nhip": {"dan": .15, "nghi_mo_dau": 0, "cuoi_phim": 1.6, "hoi_trong_ngoac": False} if hai else {"dan": .12, "nhanh": 1.1, "cuoi_phim": 2}, "nguon": {}, "canh": {}, "goc": {}, "ket": 13}
    if not hai:
        cat = _const(src / "cong_cu/doan.py")["cat"]
    lost: list[str] = []
    for key, (f, crop, ghi) in k["N"].items():
        p = src / (f if hai else f"youtube/{f}.mp4")
        if not p.exists():                                           # file đã được chuyển vào trong thư mục phim
            same = [x for x in src.rglob(p.name) if x.is_file() and not x.is_relative_to(src / "tam")]
            if len(same) == 1:
                p = same[0]; note.append(f"Nguồn {key} lấy từ {p.relative_to(src)} (cùng tên với file cũ), hãy xem có đúng không")
        d["nguon"][key] = {"file": rel(p), "cat": crop or "", "ghi": ghi, **({} if hai else {"diem_cat": cat(key)})}
        if not p.exists():
            lost.append(f"{key} ({p.name})")
        if key in k.get("NE_LOGO", {}):
            d["nguon"][key]["y_moc"] = k["NE_LOGO"][key]
    if lost:
        note.append(f"{len(lost)} file phim nguồn không còn ở chỗ cũ: {', '.join(lost)}. Cảnh nào có clip đã cắt sẵn vẫn xuất được; muốn đổi cảnh thì bấm vào nguồn đó và chọn lại file")
    def ready(i, n, ss, scene):
        s = old.get((i, n, ss)); c = src / "tam/canh" / f"{s['a']:06d}_{n}.mp4" if s else None
        if c and c.exists():
            F.copy(c, dst / "hinh/san" / c.name); scene["san"] = f"hinh/san/{c.name}"
        return scene
    lop: set[str] = set()
    def nho(n):                                                      # cảnh nền mờ của ba phim này được cắt bớt mép có chữ của đài
        w, h, _ = info(src / f"youtube/{k['N'][n][0]}.mp4")
        return ":".join(str(int(x)) for x in (w * .78, h * .78, w * .03, h * .19))
    def scene(i, q):
        if not hai:
            tu, n, giay, *con = q; g, *ghi = con or [""]; mo = g not in MO_NET
            if g:
                lop.add(g)
            return {"tu": tu or "", "nguon": n, "giay": giay, "mo": mo, "toc": .5 if mo else 1.1, **({"cat": nho(n)} if mo and n in ("P2", "P6", "P9") else {}), **({"ghi": ghi[0]} if ghi else {}), **({"do_hoa": g} if g else {})}
        tu, kind, n, *ss = q; ss = ss[0] if ss else 0
        if kind == "V":
            c = {"tu": tu or "", "nguon": n, "giay": [ss]}
            return c if (src / k["N"][n][0]).exists() else ready(i, n, ss, c)
        key = f"ve_{n}"                                              # cảnh vẽ tay: dùng clip đã dựng
        c = ready(i, n, 0, {"tu": tu or "", "nguon": key, "giay": [0]})
        if "san" not in c:
            note.append(f"Câu {i}: chưa có clip cảnh vẽ {n}")
        d["nguon"].setdefault(key, {"file": c.get("san", ""), "ghi": "", "khong_ghi": True, **({"y_moc": 14} if n == "CNHAN" else {})})
        return c
    for i, Q in k["H"].items():
        d["canh"]["KET" if i == "NGUON" else i] = [scene(i, q) for q in Q]
    if lop:                                                          # lớp chữ trong suốt đi theo phim, vẽ lại theo giờ đọc mới
        g = src / "cong_cu"; (dst / "do_hoa").mkdir()
        F.write_text(dst / "do_hoa/mau.js", (g / "do_hoa.js").read_text(encoding="utf-8").replace("../tam/nen/", "nen/"))
        F.write_text(dst / "do_hoa/mau.css", (g / "do_hoa.css").read_text(encoding="utf-8").replace("../../../vf/motion/fonts/", "PHONG_CHU/"))
        for f in sorted((src / "tam/nen").glob("*.jpg")):
            F.copy(f, dst / "do_hoa/nen" / f.name)
    rows = F.read_json(src / "loi.json")
    if hai:
        rows.insert([x["id"] for x in rows].index("706"), {"id": "7G9", "goc": "tiếng gốc của phim"})
        import soundfile as sf
        O = {o["id"]: o for o in F.read_json(src / "tam/moc.json")["O"]}
        for i, (n, a, dai, sub, hinh) in k["G"].items():
            g = d["goc"][i] = {"nguon": n, "tu": a, "dai": dai, "phu_de": [list(x) for x in sub]}
            co = (src / k["N"][n][0]).exists()
            if hinh:
                g["hinh"] = [{"nguon": q[1], "giay": [q[2]]} for q in hinh]
            elif not co:
                g["hinh"] = [ready(i, n, a, {"nguon": n, "giay": [a]})]
            if not co:                                               # tiếng gốc chỉ còn trong bản trộn cũ (có lẫn nhạc rất nhỏ)
                with sf.SoundFile(str(src / "tam/tieng.wav")) as w:
                    w.seek(int(O[i]["s"] * w.samplerate)); x = w.read(int(dai * w.samplerate))
                (dst / "tieng_goc").mkdir(exist_ok=True); sf.write(str(dst / f"tieng_goc/{i}.wav"), x, 48000); g["tieng"] = f"tieng_goc/{i}.wav"
                note.append(f"Câu {i}: tiếng gốc lấy từ bản trộn cũ, có lẫn nhạc nền")
        d["chu_lon"] = [dict(zip(("cau", "tu", "to", "nho"), x)) for x in k["CHULON"]]
        d["chu"] = [dict(zip(("cau", "tu", "chu", "x", "y", "co", "het"), x)) for x in k["CHUCANH"]]
        d["nghi_them"] = k["THEM_NGHI"]
        _gong(dst / "tieng_dong/chieng.wav")
        d["hieu_ung"] = [{"cau": c[0], "tu": c[1], "file": "tieng_dong/chieng.wav", **({"lech": c[2]} if len(c) > 2 else {})} for c in k["CHIENG"]]
    d["moc"] = [{"cau": i, "tu": tu, "ngay": ng, "dia": dia, "chu": chu, **({} if het == 99 else {"het": het})} for i, tu, ng, dia, chu, het in k["MOC"]]
    d["chuong"] = {str(c): {"ten": t, **({"hien": False} if hai and c == 1 else {}), **({"phai": True} if not hai or c in (3, 4) else {})} for c, t in k["CH"].items()}
    d["nhac"] = {}
    for c, (f, off) in k["NHAC"].items():
        if not (dst / f"nhac/{f}.wav").exists():
            F.copy(src / f"nhac/{f}.wav", dst / f"nhac/{f}.wav")
        d["nhac"][str(c)] = {"file": f"nhac/{f}.wav", "tu": off}
    shutil.copytree(src / "giong/cau", dst / "giong/cau")
    F.write_json(dst / "loi.json", rows)
    F.write_json(dst / "giong/cau_hinh.json", {"voice": "", "roles": {}, "pron": _pron(src)})
    F.write_json(dst / "studio.json", {"ten": src.name.replace("_", " "), "loai": "tulieu", "nap_tu": src.name})
    F.write_text(dst / "project.yaml", f'name: {dst.name}\ntype: footage\nbrand:\n  watermark_text: ["ChimSe", "@kentv2194"]\n')
    F.write_json(dst / "phim.json", d)
    return note


def _gong(out: Path) -> None:
    """Tiếng chiêng tổng hợp của phim HCM202."""
    import numpy as np, soundfile as sf
    t = np.arange(5 * 48000) / 48000
    x = sum(a * np.sin(2 * np.pi * f * t + .3 * np.sin(8 * np.pi * t) * np.exp(-t)) * np.exp(-t * c) for f, a, c in
            [(98, 1, .7), (147, .6, .8), (196.5, .7, 1), (263, .45, 1.3), (331, .35, 1.7), (447, .25, 2.2), (612, .15, 3), (871, .1, 4)])
    x *= np.minimum(1, t / .008); out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), x / np.abs(x).max() * .2, 48000)
