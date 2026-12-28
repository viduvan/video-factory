"""Đồ hoạ: cảnh mẫu của vf motion (nguồn có "canh") và lớp chữ trong suốt riêng của phim (do_hoa/mau.js, mau.css).

mau.js khai báo CANH = {tên: (l, k) => html}: l là giây từ đầu cảnh, k("cụm từ") là giây cụm từ đó được đọc.
"""
from __future__ import annotations
import json, re, shutil, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ..core.kho import Kho, key
from ..motion import STYLES_DIR
from ..motion.pipeline import FONTS_DIR, build_data, build_html, render_frames
from ..motion.schema import MotionScript
from .moc import find

STYLE = "history-archive"
# Mẫu dùng được trong phim: các ô chữ, và danh sách với tên từng cột
MAU = {"title": (("kicker", "title", "subtitle"), {}), "quote": (("quote", "by"), {}), "dateline": (("kicker", "year", "date", "place", "headline"), {"items": ("label", "icon", "kw")}),
       "timeline": (("kicker", "heading"), {"steps": ("title", "desc", "kw")}), "cards": (("kicker", "heading"), {"items": ("label", "icon", "kw")}),
       "compare": (("kicker", "heading"), {}), "document": (("kicker", "title", "source"), {"lines": ("text", "kw")}),
       "map": (("kicker", "heading", "note"), {"pins": ("name", "label", "lat", "lon", "kw")})}
NEED = {"title": "title", "quote": "quote", "dateline": "year", "timeline": "steps", "cards": "items", "document": "lines", "map": "pins"}
SEA = [{"text": "QĐ. Hoàng Sa", "lat": 16.5, "lon": 112.0}, {"text": "QĐ. Trường Sa", "lat": 9.5, "lon": 113.5}]


def _txt(v, n=200) -> str:
    s = str(v or "").strip()[:n].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"&lt;br\s*/?&gt;", "<br>", s)


def clean(c: dict) -> dict:
    """Kiểm một cảnh mẫu do người dùng nhập; chữ không thành mã HTML."""
    kind, d = c.get("type"), c.get("data") or {}
    if kind not in MAU:
        raise ValueError("Không có mẫu đồ hoạ này")
    texts, lists = MAU[kind]; out = {k: _txt(d.get(k)) for k in texts if d.get(k)}
    for name, cols in lists.items():
        rows = []
        for r in (d.get(name) or [])[:6]:
            r = {k: r.get(k) for k in cols if r.get(k) not in (None, "")}
            if not r:
                continue
            for k in r:
                if k in ("lat", "lon"):
                    try:
                        r[k] = float(str(r[k]).replace(",", "."))
                    except ValueError:
                        raise ValueError("Vĩ độ, kinh độ phải là số") from None
                else:
                    r[k] = str(r[k]).strip()[:120] if k == "kw" else _txt(r[k])
            rows.append(r)
        if rows:
            out[name] = rows
    if kind == "compare":
        for s in ("left", "right"):
            x = d.get(s) or {}; out[s] = {"title": _txt(x.get("title")), "points": [_txt(p) for p in (x.get("points") or [])[:4] if str(p).strip()], **({"kw": str(x["kw"]).strip()[:120]} if x.get("kw") else {})}
            if not out[s]["title"]:
                raise ValueError("Cảnh so sánh cần tên của hai bên")
    elif not out.get(NEED[kind]):
        raise ValueError("Cảnh đồ hoạ còn thiếu nội dung chính")
    if kind == "map":
        P = out["pins"]
        if any(not ({"name", "lat", "lon"} <= p.keys() and -60 <= p["lat"] <= 80 and -180 <= p["lon"] <= 180) for p in P):
            raise ValueError("Mỗi địa điểm cần tên, vĩ độ, kinh độ")
        a, b = [p["lon"] for p in P], [p["lat"] for p in P]; mx, my = max(4, (max(a) - min(a)) * .3), max(3, (max(b) - min(b)) * .3)
        w, s, e, n = max(-180, min(a) - mx), max(-90, min(b) - my), min(180, max(a) + mx), min(90, max(b) + my)
        if e > 101 and w < 110 and n > 8 and s < 24:                                   # có lãnh thổ Việt Nam: luôn thấy hai quần đảo
            w, s, e, n = min(w, 100), min(s, 6), max(e, 118), max(n, 24); out["labels"] = SEA
        out["bounds"] = [round(x, 2) for x in (w, s, e, n)]; out.setdefault("note", "Sơ đồ minh hoạ")
    return {"type": kind, "data": out}


def keywords(c: dict) -> list[str]:
    d = c["data"]; rows = [r for v in d.values() if isinstance(v, list) for r in v if isinstance(r, dict)] + [d[s] for s in ("left", "right") if s in d]
    return [r["kw"] for r in rows if r.get("kw")]


def spoken(m: dict, a: float, b: float) -> tuple[str, list[list]]:
    """Lời đọc trong khoảng [a, b) và giờ từng từ, tính từ a."""
    t, w = "", []
    for o in m["O"]:
        if o.get("t") and o["v"] < b - .15 and o["v"] + o["d"] > a + .15:
            W = o["w"] if o["w"] and o["w"][0][0] == 0 else [(0, 0), *o["w"]]                 # từ đầu câu không khớp được thì tính từ lúc giọng vào
            w += [[len(t) + p, round(o["v"] + z - a, 3)] for p, z in W]; t += o["t"] + " "
    return t, w


def _when(t: str, w: list, tu: str, end: float) -> float | None:
    p = find(t, tu)
    if p < 0:
        return None
    q = [[0, 0]] + w + [[len(t) + 1, end]]
    for x, y in zip(q, q[1:]):
        if x[0] <= p <= y[0]:
            return x[1] + (y[1] - x[1]) * (p - x[0]) / max(1, y[0] - x[0])
    return None


# ---------- cảnh mẫu ----------
def _words(src: dict) -> str:
    """Chữ có trong cảnh mẫu, để tìm lại trong kho."""
    out: list[str] = []
    def walk(v):
        if isinstance(v, dict):
            for a, b in v.items():
                if a not in ("kw", "icon", "bounds"):
                    walk(b)
        elif isinstance(v, list):
            for b in v:
                walk(b)
        elif isinstance(v, str):
            out.append(v)
    walk(src["canh"].get("data")); return " · ".join([src.get("ten") or "", *out]).strip(" ·")


def _page(film, src: dict, t: str, w: list, n: int, fps: int, out: Path) -> Path:
    c, L = src["canh"], n / fps; v = max(0.0, min((z for _, z in w if z >= 0), default=.3))
    T = {"s": 0, "e": (n - .5) / fps, "v": round(v, 3), "vd": round(max(.5, min(L, (w[-1][1] + .4) if w else L) - v), 3)}
    at = lambda kw: (None if (x := _when(t, w, kw, L)) is None else round(max(.1, x), 3))
    style = src.get("kieu") or film.d.get("kieu_do_hoa") or STYLE
    if not (STYLES_DIR / f"{Path(style).name}.css").exists():
        style = STYLE
    s = MotionScript(title="", scenes=[{"type": c["type"], "narration": t, "data": c["data"]}])
    out.parent.mkdir(parents=True, exist_ok=True)
    return build_html(build_data(s, [T], [], film.root, at), Path(style).name, out)


def clip(film, m: dict, s: dict, cache: Kho) -> Path:
    """Dựng cảnh mẫu dài đúng b - a khung."""
    fps, n = film.d["nhip"]["fps"], s["b"] - s["a"]; t, w = spoken(m, s["a"] / fps, s["b"] / fps); src = film.d["nguon"][s["nguon"]]
    k = key("dohoa1", src["canh"], src.get("kieu"), film.d.get("kieu_do_hoa"), t, w, n, fps)
    if not cache.has("do_hoa", k, "mp4"):
        with cache.make("do_hoa", k, "mp4", _words(src), mau=src["canh"]["type"], cau=s["id"]) as tmp, tempfile.TemporaryDirectory() as d:
            shutil.copyfile(render_frames(_page(film, src, t, w, n, fps, Path(d) / "trang.html"), Path(d), fps, chunk=10 ** 6)[0], tmp)
    return cache.path("do_hoa", k, "mp4")


def still(film, src: dict, cache: Kho) -> Path:
    """Một ảnh lúc mọi ý đã hiện, để xem thử khi chưa gắn vào câu nào."""
    k = key("dohoa_anh1", src["canh"], src.get("kieu"), film.d.get("kieu_do_hoa")); out = cache.path("khung", k, "jpg")
    if not cache.has("khung", k, "jpg"):
        with cache.make("khung", k, "jpg", _words(src)) as tmp, tempfile.TemporaryDirectory() as d:
            shutil.copyfile(render_frames(_page(film, src, "", [], 240, 24, Path(d) / "trang.html"), Path(d), 24, times=[8.8])[0], tmp)
    return out


# ---------- lớp trong suốt ----------
def names(film, cache: Kho) -> list[str]:
    """Tên các lớp khai báo trong mau.js (đọc bằng trình duyệt một lần rồi nhớ)."""
    f = film.root / "do_hoa/mau.js"
    if not f.exists():
        return []
    k = key("ten1", str(f), f.stat().st_mtime_ns); have = cache.text("diemcat", k)
    if have is None:
        from playwright.sync_api import Error, sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            try:
                p = b.new_page(); p.add_script_tag(path=str(f)); got = p.evaluate("Object.keys(CANH)")
            except Error:
                got = []
            finally:
                b.close()
        have = cache.put_text("diemcat", k, json.dumps(sorted(got)), f"tên lớp trong {f.name}")
    return json.loads(have)


def groups(S: list[dict]) -> list[dict]:
    """Các cảnh liền nhau cùng một lớp thì lớp chạy liên tục."""
    G: list[dict] = []
    for s in S:
        g = s.get("do_hoa")
        if not g:
            continue
        if G and G[-1]["g"] == g and G[-1]["b"] == s["a"]:
            G[-1]["b"] = s["b"]
        else:
            G.append({"g": g, "a": s["a"], "b": s["b"], "id": s["id"]})
    return G


PAGE = """<!doctype html><meta charset=utf-8><base href="%s"><style>*{margin:0;box-sizing:border-box}body,#K{width:1920px;height:1080px;overflow:hidden;background:transparent}#K{position:relative}
%s</style><div id=K></div><script src=mau.js></script><script>
const LOI=new Set(),W=%s;const luc=p=>{const i=W.t.toLowerCase().indexOf(p.toLowerCase());if(i<0){LOI.add(p);return .1}
const w=[[0,0],...W.w,[W.t.length+1,W.L]];let j=0;while(j<w.length-2&&w[j+1][0]<=i)j++;const A=w[j],B=w[j+1];return A[1]+(B[1]-A[1])*(i-A[0])/Math.max(1,B[0]-A[0])};
const HET=()=>{if(!CANH[W.g])throw Error('không có lớp “'+W.g+'” trong mau.js');const r=[];let x=null;for(let f=0;f<W.n;f++){const h=CANH[W.g](f/W.fps,luc);if(h!==x){r.push([f,h]);x=h}}return {r,loi:[...LOI]}};
</script>"""


def _layer(film, m: dict, g: dict, cache: Kho) -> dict:
    """{"dir", "khung": [ảnh của từng khung], "loi": [cụm từ không còn]}"""
    fps, n = film.d["nhip"]["fps"], g["b"] - g["a"]; t, w = spoken(m, g["a"] / fps, g["b"] / fps); src = film.root / "do_hoa"
    if not (src / "mau.js").exists():
        raise ValueError(f"Thiếu file do_hoa/mau.js để vẽ lớp “{g['g']}”")
    sign = [(str(p.relative_to(src)), p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(src.rglob("*")) if p.is_file()]
    k = key("lop1", sign, g["g"], t, w, n, fps); d = cache.path("lop", k, "")
    if not cache.has("lop", k, ""):
        with cache.make("lop", k, "", f"{g['g']}: {t}") as tmp:
            _draw_layer(src, g, t, w, n, fps, tmp)
    return {"dir": d, **json.loads((d / "lop.json").read_text(encoding="utf-8"))}


def _draw_layer(src: Path, g: dict, t: str, w: list, n: int, fps: int, d: Path) -> None:
    from playwright.sync_api import Error, sync_playwright
    css = src / "mau.css"
    css = css.read_text(encoding="utf-8").replace("PHONG_CHU/", FONTS_DIR.resolve().as_uri() + "/") if css.exists() else ""
    data = json.dumps({"g": g["g"], "t": t, "w": w, "L": n / fps, "n": n, "fps": fps}, ensure_ascii=False).replace("</", "<\\/")
    (d / "trang.html").write_text(PAGE % (src.resolve().as_uri() + "/", css, data), encoding="utf-8")
    khung: list[str] = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            p = b.new_page(viewport={"width": 1920, "height": 1080}); p.goto((d / "trang.html").as_uri())
            got = p.evaluate("HET()"); R = got["r"]
            p.evaluate("h=>{K.innerHTML=h}", R[-1][1])                                   # để trình duyệt biết cần nạp phông nào
            p.evaluate("Promise.all([...document.fonts].map(f=>f.load().catch(()=>0))).then(()=>1)")
            for i, (f, h) in enumerate(R):
                p.evaluate("h=>{K.innerHTML=h;return Promise.all([...document.images].map(i=>i.decode())).then(()=>1)}", h)
                p.screenshot(path=str(d / f"{f:05d}.png"), omit_background=True)
                khung += [f"{f:05d}.png"] * ((R[i + 1][0] if i + 1 < len(R) else n) - f)
        except Error as e:
            raise ValueError(f"Lớp đồ hoạ “{g['g']}”: {str(e).splitlines()[0][:160]}") from None
        finally:
            b.close()
    (d / "lop.json").write_text(json.dumps({"khung": khung, "loi": got["loi"]}, ensure_ascii=False), encoding="utf-8")


def prepare(film, m: dict, S: list[dict], cache: Kho, say=lambda *a: None) -> list[dict]:
    """Vẽ trước mọi đồ hoạ mà các cảnh S cần; ghi "file" hoặc "khung" vào từng cảnh. S là các phần của m["S"]. Trả về lỗi mất cụm từ."""
    G = groups(m["S"]); full = {}
    for s in S:
        if film.d["nguon"][s["nguon"]].get("canh"):
            full[(s["id"], s["i"])] = next(x for x in m["S"] if (x["id"], x["i"]) == (s["id"], s["i"]))
    use = sorted({i for s in S if s.get("do_hoa") for i, g in enumerate(G) if g["a"] <= s["a"] < g["b"]})
    jobs = [("lop", i, lambda i=i: _layer(film, m, G[i], cache)) for i in use] + [("canh", k, lambda x=x: clip(film, m, x, cache)) for k, x in full.items()]
    done, bad = {}, []
    with ThreadPoolExecutor(6) as ex:                                                    # mỗi luồng một trình duyệt riêng
        for j, (what, k, r) in enumerate([(a, b, ex.submit(f)) for a, b, f in jobs], 1):
            done[(what, k)] = r.result(); say(j, len(jobs))
    for s in S:
        if ("canh", (s["id"], s["i"])) in done:
            s["file"] = done[("canh", (s["id"], s["i"]))]
        for i in use:
            if s.get("do_hoa") and G[i]["a"] <= s["a"] < G[i]["b"]:
                L = done[("lop", i)]; s["khung"] = [str(L["dir"] / x) for x in L["khung"][s["a"] - G[i]["a"]:s["b"] - G[i]["a"]]]
    for i in use:
        bad += [{"id": G[i]["id"], "msg": f"Lớp đồ hoạ “{G[i]['g']}”: không còn cụm từ “{x}”"} for x in done[("lop", i)]["loi"]]
    return bad


def check(film, m: dict) -> list[dict]:
    """Cảnh mẫu có từ khoá không còn trong lời."""
    fps, out = film.d["nhip"]["fps"], []
    for s in m["S"]:
        c = film.d["nguon"].get(s["nguon"], {}).get("canh")
        if c:
            t, _ = spoken(m, s["a"] / fps, s["b"] / fps)
            out += [{"id": s["id"], "msg": f"Đồ hoạ “{s['nguon']}”: lời của cảnh này không có “{k}”"} for k in keywords(c) if find(t, k) < 0]
    return out
