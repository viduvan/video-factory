"""Chữ trên hình (ASS) và phụ đề rời (SRT). Mỗi dòng chữ là (lớp, từ, đến, kiểu, nội dung) theo giây của cả phim."""
from __future__ import annotations
import re
from pathlib import Path
from .moc import at, when

W, H = 1920, 1080
FONTS = Path("/usr/share/fonts/truetype")
NARROW, COND = FONTS / "liberation/LiberationSansNarrow-Bold.ttf", FONTS / "dejavu/DejaVuSansCondensed-Bold.ttf"
HEAD = """[Script Info]
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Nguon,Lora,32,&H10E4F5FB,0,&H50102020,&H80000000,0,-1,0,0,100,100,0,0,1,2.5,0,1,40,40,20,1
Style: Goc,Lora,66,&H00F0FAFF,0,&H30101418,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,200,200,72,1
Style: Ngay,Liberation Sans Narrow,96,&H00FFFFFF,0,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,7,0,0,0,1
Style: NgayChu,DejaVu Sans Condensed,38,&H00FFFFFF,0,&H00000000,&H00000000,-1,0,0,0,86,100,1,0,1,0,0,7,0,0,0,1
Style: Lon,DejaVu Sans Condensed,200,&H00F4FAFF,0,&H00101010,&H00000000,-1,0,0,0,84,100,0,0,1,3,0,5,0,0,0,1
Style: Chuong,Lora,60,&H00E4F5FB,0,&H001F27A3,&H001F27A3,-1,0,0,0,100,100,1,0,3,14,0,7,60,60,46,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def safe(s: str) -> str:
    """Chữ của người dùng không được thành lệnh ASS."""
    return str(s).replace("\\", "/").replace("{", "(").replace("}", ")").replace("\r", "").replace("\n", "\\N")


def _wide(font: Path, size: float, s: str, gap: float, k: float = 1) -> float:
    try:
        from PIL import ImageFont
        return ImageFont.truetype(str(font), 1000).getlength(s) * size / 1000 * k + gap * len(s)
    except (ImportError, OSError):
        return len(s) * size * .55 * k + gap * len(s)


def events(m: dict, d: dict) -> tuple[list[tuple], list[dict]]:
    """(dòng chữ, lỗi mất cụm từ)."""
    O, S, fps = m["O"], m["S"], d["nhip"]["fps"]; by = {o["id"]: o for o in O}; E: list[tuple] = []; bad: list[dict] = []
    def moment(x, what, key="tu"):
        o = by.get(x["cau"]); t = when(o, x[key], x.get("lan", 1) if key == "tu" else 1) if o else None
        if t is None:
            bad.append({"id": x["cau"], "msg": f"{what}: không còn cụm từ “{x[key]}”"})
        return o, t
    for s in S:
        ghi = s.get("ghi", d["nguon"].get(s["nguon"], {}).get("ghi", ""))
        if ghi and E and E[-1][4] == safe(ghi) and abs(E[-1][2] - s["a"] / fps) < 1e-6:
            E[-1] = (*E[-1][:2], s["b"] / fps, *E[-1][3:])                 # dòng nguồn liền nhau thì nối, không nháy
        elif ghi:
            E.append((0, s["a"] / fps, s["b"] / fps, "Nguon", safe(ghi)))
    cards, ch = [], None
    for o in O:
        if o["ch"] != ch:
            ch = o["ch"]; c = d["chuong"].get(ch)
            if c and c.get("hien", True):
                a = o["s"] + .6; E.append((2, a, a + 4.6, "Chuong", "{\\fad(350,350)" + ("\\an3\\pos(1850,985)" if c.get("phai") else "") + "}" + f"{ch}  ·  {safe(c['ten'])}"))
                if not c.get("phai"):
                    cards.append((a, o["s"] + 5.2))
        for a, b, t in d["goc"].get(o["id"], {}).get("phu_de", []) if o.get("goc") else []:
            E.append((1, o["s"] + a, o["s"] + b, "Goc", safe(t)))
    # chữ lớn: mỗi chữ giữ tới chữ kế tiếp hoặc hết câu
    big = []
    for x in d["chu_lon"]:
        o, t = moment(x, "Chữ lớn")
        if t is not None:
            big.append((t - .06, o["e"], safe(x["to"]), safe(x.get("nho", ""))))
    for i, (a, b, to, nho) in enumerate(big):
        if i + 1 < len(big):
            b = min(b, big[i + 1][0])
        E.append((2, a, b, "Lon", "{\\an7\\pos(0,0)\\bord0\\1c&H000000&\\1a&H48&\\fscx100\\fscy100\\p1}m 0 690 l 1920 690 1920 1080 0 1080{\\p0}"))
        co = 210 if len(to) < 5 else 180 if len(to) < 12 else 150
        E.append((5, a, b, "Lon", f"{{\\an5\\pos(960,{820 if nho else 870})\\fs{co}\\fscx96\\fscy120\\t(0,160,\\fscx80\\fscy100)\\t(160,6000,\\fscx84\\fscy105)\\fad(60,0)}}{to}"))
        if nho:
            E.append((5, a + .15, b, "Lon", f"{{\\an5\\pos(960,970)\\fs58\\fsp4\\1c&H5A5AFF&\\fad(120,0)}}{nho}"))
    for x in d["chu"]:
        o, t = moment(x, "Chữ trên cảnh")
        if t is None:
            continue
        b = o["e"]
        if x.get("het"):
            _, z = moment(x, "Chữ trên cảnh", "het"); b = z - .1 if z is not None else b
        E.append((5, t - .06, b, "Goc", f"{{\\an5\\pos({x.get('x', 960)},{x.get('y', 920)})\\fs{x.get('co', 110)}\\bord6\\fad(160,0)}}{safe(x['chu'])}"))
    for x in d["moc"]:
        o, t = moment(x, "Mốc ngày")
        if t is not None:
            a, het = max(o["v"], t - .1), x.get("het"); b = o["e"]
            if isinstance(het, str):
                _, z = moment(x, "Mốc ngày", "het"); b = z - .1 if z is not None else b
            elif het:
                b = a + het
            E += _date(x, a, b, cards, S, d, fps)
    return [e for e in E if e[2] > e[1]], bad


def _date(x: dict, a: float, b: float, cards, S, d, fps) -> list[tuple]:
    """Hộp ngày góc trái trên: hộp tối, vạch đỏ, ngày trắng; địa điểm và chú thích hiện sau một chút. Tránh thẻ chương và logo đài."""
    left, y = 48, 44
    if any(p < b and q > a for p, q in cards):
        y = 162
    for s in S:
        z = d["nguon"].get(s["nguon"], {}).get("y_moc")
        if z is None:
            continue
        if z > 44 and s["a"] / fps < b - .1 and s["b"] / fps > a + .1:
            y = max(y, z)
    here = next((d["nguon"].get(s["nguon"], {}).get("y_moc") for s in S if s["a"] / fps <= a < s["b"] / fps), None)
    if here is not None and here < 44:
        y = here
    ngay, dia, chu = safe(x["ngay"]), safe(x.get("dia", "")), safe(x.get("chu", "")).upper()
    w = max(_wide(NARROW, 86, ngay, 2), _wide(COND, 33, dia, 1, .86), _wide(COND, 22, chu, 3, .86)) + 62
    h = 104 + (48 if dia else 0) + (36 if chu else 0)
    L = lambda lop, t0, st, tag, s: (lop, t0, b, st, f"{{\\fad(260,260){tag}}}{s}")
    box = lambda X, G: f"{{\\p1}}m 0 0 l {X:.0f} 0 {X:.0f} {G} 0 {G}{{\\p0}}"
    out = [L(3, a, "Ngay", f"\\pos({left},{y})\\1c&H17130F&\\1a&H38&", box(w, h)), L(4, a, "Ngay", f"\\pos({left},{y})\\1c&H2F2FE0&\\fscy0\\t(0,350,\\fscy100)", box(9, h)),
           L(4, a, "Ngay", f"\\pos({left + 32},{y + 6})", ngay)]
    if dia:
        out.append(L(4, a + .45, "NgayChu", f"\\pos({left + 34},{y + 99})\\1c&H5A5AFF&", dia))
    if chu:
        out.append(L(4, a + .7, "NgayChu", f"\\pos({left + 34},{y + (146 if dia else 99)})\\fs26\\fsp3\\1c&HD8D8D8&", chu))
    return out


def _ts(x: float) -> str:
    x = max(0, x)
    return f"{int(x // 3600)}:{int(x // 60) % 60:02d}:{x % 60:05.2f}"


def cut_window(rows: list[tuple], a: float, b: float, i: int = 0) -> list[tuple]:
    """Giữ phần nằm trong [a, b) và dời về 0; i là vị trí của cột bắt đầu."""
    return [(*r[:i], max(r[i], a) - a, min(r[i + 1], b) - a, *r[i + 2:]) for r in rows if r[i] < b - .05 and r[i + 1] > a + .05]


def write_ass(E: list[tuple], out: Path) -> Path:
    out.write_text(HEAD + "\n".join(f"Dialogue: {l},{_ts(a)},{_ts(b)},{st},,0,0,0,,{t}" for l, a, b, st, t in E) + "\n", encoding="utf-8")
    return out


def subtitles(O: list[dict], d: dict) -> list[tuple[float, float, str]]:
    """Phụ đề ngắt ở dấu câu, không chồng nhau."""
    out = []
    for o in O:
        if o.get("goc"):
            out += [(o["s"] + a, o["s"] + b, t) for a, b, t in d["goc"][o["id"]].get("phu_de", [])]
        elif o.get("t"):
            t = o["t"]; cut = [0]
            for m in re.finditer(r"\s+", t):
                n, z = m.end() - cut[-1], t[m.start() - 1]
                if (z in ".?!:" and n > 18) or (n > 58 and z == ",") or n > 74:
                    cut.append(m.end())
            cut.append(len(t))
            if len(cut) > 2 and cut[-1] - cut[-2] < 12:
                cut.pop(-2)
            out += [(at(o, a), min(o["e"], at(o, b) - .02 if b < len(t) else o["v"] + o["d"] + .3), t[a:b].strip()) for a, b in zip(cut, cut[1:])]
    out.sort()
    return [(a, min(b, out[i + 1][0] - .01) if i + 1 < len(out) else b, t) for i, (a, b, t) in enumerate(out)]


def write_srt(rows, out: Path) -> Path:
    f = lambda x: f"{int(x // 3600):02d}:{int(x // 60) % 60:02d}:{int(x % 60):02d},{int(x * 1000) % 1000:03d}"
    out.write_text("\n".join(f"{i}\n{f(a)} --> {f(b)}\n{t}\n" for i, (a, b, t) in enumerate((r for r in rows if r[1] > r[0]), 1)), encoding="utf-8")
    return out
