"""Chữ viết → chữ để máy đọc, và chấm lời nghe được so với kịch bản (gom từ các script thu_loi.py)."""
from __future__ import annotations
import difflib, re, unicodedata

SO = "không một hai ba bốn năm sáu bảy tám chín".split()
BAC = ["", " nghìn", " triệu", " tỷ"]


def _tram(n: int, du: bool) -> str:
    """0..999; du=True: đứng sau hàng lớn hơn nên phải đọc cả "không trăm"."""
    t, r = divmod(n, 100)
    w = [SO[t], "trăm"] if t or du else []
    c, d = divmod(r, 10)
    if c == 0:
        if d:
            w += (["linh"] if w else []) + [SO[d]]
    elif c == 1:
        w += ["mười"] + ([{5: "lăm"}.get(d, SO[d])] if d else [])
    else:
        w += [SO[c], "mươi"] + ([{1: "mốt", 5: "lăm"}.get(d, SO[d])] if d else [])
    return " ".join(w)


def read_number(s: str) -> str:
    if len(s) > 12 or (len(s) > 1 and s[0] == "0"):           # số điện thoại, mã số: đọc từng chữ số
        return " ".join(SO[int(c)] for c in s)
    n = int(s)
    if n == 0:
        return SO[0]
    nhom = []
    while n:
        n, g = divmod(n, 1000); nhom.append(g)
    return " ".join(_tram(g, i < len(nhom) - 1) + BAC[i] for i, g in reversed(list(enumerate(nhom))) if g)


CUE = re.compile(r"\[(?:cười|thở dài|hắng giọng)\]\s*", re.I)      # sắc thái, không phải chữ để đọc


def to_spoken(text: str, pron: dict[str, str] | None = None) -> str:
    t = unicodedata.normalize("NFC", text)
    for a in sorted(pron or {}, key=len, reverse=True):       # cụm dài trước, để "Đại hội VI" thắng "VI"
        t = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", lambda _: pron[a], t)
    t = re.sub(r"(?:\b([Nn])gày\s+)?\b(\d{1,2})/(\d{1,2})/(\d{4})\b", lambda m: f"{m[1] or 'n'}gày {int(m[2])} tháng {int(m[3])} năm {m[4]}", t)
    t = re.sub(r"(?:\b([Tt])háng\s+)?\b(\d{1,2})/(\d{4})\b", lambda m: f"{m[1] or 't'}háng {int(m[2])} năm {m[3]}", t)
    t = re.sub(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?!\d)", lambda m: m[0].replace(".", ""), t)
    t = re.sub(r"(\d),(\d+)", r"\1 phẩy \2", t)
    t = re.sub(r"\s*%", " phần trăm", t)
    t = re.sub(r"\d+", lambda m: read_number(m[0]), t)
    return re.sub(r"\s+", " ", re.sub(r'[“”"]', "", t)).strip()


def _words(text: str, pron=None) -> list[str]:
    t = to_spoken(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", ".", CUE.sub("", text)), pron).lower()      # Whisper hay viết 37,000
    return re.sub(r"\blẻ\b", "linh", re.sub(r"[^\w]+", " ", t)).split()


def word_count(text: str, pron=None) -> int:
    return len(_words(text, pron))


def score(script: str, heard: str, pron: dict[str, str] | None = None) -> float:
    a, b = "".join(_words(script, pron)), "".join(_words(heard, pron))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a or b else 0.0
