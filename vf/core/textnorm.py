"""Rule-based Vietnamese text normalisation for TTS (numbers, abbreviations, custom pronunciations)."""
from __future__ import annotations
import re

DIG = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
ABBR = {"TP.": "thành phố", "Tp.": "thành phố", "v.v.": "vân vân", "vv.": "vân vân", "PGS.": "phó giáo sư",
        "GS.": "giáo sư", "TS.": "tiến sĩ", "ThS.": "thạc sĩ", "BS.": "bác sĩ", "Q.": "quận", "P.": "phường",
        "%": " phần trăm", "&": " và "}


def _lt1000(n: int, full: bool) -> str:
    h, r = divmod(n, 100); t, u = divmod(r, 10)
    w = []
    if h or full:
        w += [DIG[h], "trăm"]
    if t == 0:
        if u and (h or full):
            w.append("lẻ")
        if u:
            w.append(DIG[u])
    else:
        w.append("mười" if t == 1 else DIG[t] + " mươi")
        if u == 1 and t > 1:
            w.append("mốt")
        elif u == 5:
            w.append("lăm")
        elif u == 4 and t > 1:
            w.append("tư")
        elif u:
            w.append(DIG[u])
    return " ".join(w)


def num2words(n: int) -> str:
    if n == 0:
        return "không"
    units = ["", "nghìn", "triệu", "tỷ"]
    parts, i = [], 0
    groups = []
    while n:
        n, g = divmod(n, 1000); groups.append(g)
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        full = i < len(groups) - 1
        parts.append((_lt1000(g, full) + " " + units[i % 4]).strip())
    return " ".join(parts)


def normalize_vi(text: str, pron: dict[str, str] | None = None) -> str:
    for k, v in (pron or {}).items():
        text = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", v, text)
    for k, v in ABBR.items():
        text = text.replace(k, v)
    text = re.sub(r"(?:([Nn])gày\s+)?(\d{1,2})/(\d{1,2})/(\d{4})",
                  lambda m: f"{(m[1] or 'n')}gày {num2words(int(m[2]))} tháng {num2words(int(m[3]))} năm {num2words(int(m[4]))}", text)
    text = re.sub(r"(?:([Tt])háng\s+)?(\d{1,2})/(\d{4})",
                  lambda m: f"{(m[1] or 't')}háng {num2words(int(m[2]))} năm {num2words(int(m[3]))}", text)
    text = re.sub(r"\d{1,3}(?:\.\d{3})+", lambda m: m[0].replace(".", ""), text)
    text = re.sub(r"\d+", lambda m: num2words(int(m[0])) if len(m[0]) <= 12 else m[0], text)
    return re.sub(r"\s+", " ", text).strip()
