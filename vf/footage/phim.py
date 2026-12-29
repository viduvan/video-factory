"""phim.json của một phim tư liệu: nguồn hình, cảnh theo câu, tiếng gốc, chữ, nhạc. Mọi vị trí lưu theo cụm từ trong câu."""
from __future__ import annotations
import re
from pathlib import Path
from ..voice import files as F
from ..voice.store import Store

NHIP = {"fps": 24, "toc": 0.98, "nhanh": 1.0,                       # toc: chỉnh giọng clone; nhanh: cả phim nhanh lên
        "dau_chuong": 0.5, "dau_cau": 0.35, "cuoi_cau": 0.42, "cuoi_hoi": 0.75,
        "nghi_chuong": 1.3, "nghi_mo_dau": 1.3, "cuoi_phim": 1.6, "nghi_goc": 0.25, "dan": 0.15,
        "hoi_trong_ngoac": True}                                    # câu kết bằng ?” hoặc !” cũng nghỉ dài
AM = {"giong": -16.5, "goc": -17.0, "nhac": -20.0, "chung": -6.0, "ha": -9.0, "ha_goc": -17.0}
RONG = {"nguon": {}, "canh": {}, "goc": {}, "chuong": {}, "nhac": {}, "moc": [], "chu_lon": [], "chu": [], "hieu_ung": [], "nghi_them": {}, "ket": 0, "logo": True, "kieu_do_hoa": "history-archive"}
CAT = re.compile(r"\d+(:\d+){3}")
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}


class Film:
    def __init__(self, store: Store):
        if store.kind != "tulieu":
            raise ValueError("Chỉ dùng cho phim tư liệu")
        self.store, self.root = store, store.root
        raw = F.read_json(self.root / "phim.json", {})
        self.d = {**RONG, **raw, "nhip": {**NHIP, **raw.get("nhip", {})}, "am": {**AM, **raw.get("am", {})}}
        self.d["nhip"]["toc"] = round(self.d["nhip"]["toc"] * store.speed(), 4)         # mốc, hình, chữ đều tính từ đây nên tự khớp
        self.d["chuong"] = {int(k): ({"ten": v} if isinstance(v, str) else v) for k, v in self.d["chuong"].items()}
        self.d["nhac"] = {int(k): v for k, v in self.d["nhac"].items()}

    def path(self, rel: str) -> Path:
        return self.root / rel                                       # rel tuyệt đối thì giữ nguyên

    def problems(self) -> list[str]:
        """Lỗi trong dữ liệu, không cần tính mốc."""
        out, ids = [], {x["id"] for x in self.store.lines()} | {"KET"}
        for k, n in self.d["nguon"].items():
            if n.get("cat") and not CAT.fullmatch(n["cat"]):
                out.append(f"Nguồn {k}: khung cắt phải có dạng rộng:cao:x:y")
            if not n.get("ghi") and not n.get("khong_ghi"):
                out.append(f"Nguồn {k}: chưa ghi nguồn")
        for i, C in self.d["canh"].items():
            if i not in ids:
                out.append(f"Câu {i} có hình nhưng không còn trong lời đọc")
            out += [f"Câu {i}: không có nguồn hình “{c['nguon']}”" for c in C if c["nguon"] not in self.d["nguon"]]
        for i in ids - {"KET"}:
            if any(x["id"] == i and x.get("goc") for x in self.store.lines()) and i not in self.d["goc"]:
                out.append(f"Câu {i}: chưa chọn đoạn tiếng gốc")
        return out
