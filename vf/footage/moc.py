"""Mốc thời gian: từng câu bắt đầu lúc nào, từng cảnh từ khung nào tới khung nào. Hàm thuần, không đụng ffmpeg."""
from __future__ import annotations
import difflib, re
from ..voice.reading import _words


def word_times(text: str, heard: list, toc: float, pron: dict | None = None) -> list[tuple[int, float]]:
    """[(vị trí ký tự, giây)] cho từng từ của kịch bản, khớp theo ký tự với các từ Whisper nghe được."""
    a, ia, b, ib = "", [], "", []
    for m in re.finditer(r"\S+", text):
        w = "".join(_words(m[0], pron)); ia += [m.start()] * len(w); a += w
    for s, e, w in heard:
        w = "".join(_words(w, pron)); ib += [s + (e - s) * i / max(1, len(w)) for i in range(len(w))]; b += w
    hit: dict[int, float] = {}
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            hit.setdefault(ia[i + k], ib[j + k])
    out, last = [], 0.0
    for p in sorted(hit):
        if hit[p] >= last:
            out.append((p, round(hit[p] / toc, 3))); last = hit[p]
    return out


def at(o: dict, p: int) -> float:
    """Giây (trong phim) lúc giọng đọc tới ký tự p của câu; giữa hai từ đã khớp thì nội suy."""
    w = o["w"]; q = [(0, 0)] + [x for x in w if x[0] > 0] + [(len(o["t"]), o["d"])]
    if w and w[0][0] == 0:
        q[0] = w[0]
    for a, b in zip(q, q[1:]):
        if a[0] <= p <= b[0]:
            return o["v"] + a[1] + (b[1] - a[1]) * (p - a[0]) / max(1, b[0] - a[0])
    return o["v"] + o["d"]


def find(text: str, tu: str, lan: int = 1) -> int:
    """Vị trí lần xuất hiện thứ lan của cụm từ; -1 nếu không còn. Ưu tiên đúng chữ hoa thường."""
    for t, x in ((text, tu), (text.lower(), tu.lower())):
        p = -1
        for _ in range(lan):
            p = t.find(x, p + 1)
            if p < 0:
                break
        if p >= 0:
            return p
    return -1


def anchor(text: str, p: int) -> dict:
    """Cụm từ ngắn nhất (từ đầu một từ) chỉ đúng vị trí p; từ lặp lại tới hết câu thì kèm số lần."""
    ends = [m.end() for m in re.finditer(r"\S+", text) if m.end() > p]
    for e in ends:
        tu = text[p:e].rstrip(".,;:?!…”\"")
        if tu and find(text, tu) == p:
            return {"tu": tu}
    tu = text[p:ends[0]].rstrip(".,;:?!…”\"") or text[p:ends[0]]
    lan = 1
    while find(text, tu, lan) != p:
        lan += 1
    return {"tu": tu, "lan": lan}


def lines(rows: list[dict], takes: dict[str, dict], d: dict, pron: dict | None = None) -> tuple[list[dict], float]:
    """O: mỗi câu {id, ch, s: bắt đầu, v: giọng vào, d: dài giọng, e: hết, t, w}; T: độ dài phim."""
    n, k = d["nhip"], d["nhip"]["nhanh"]; toc = n["toc"] * k
    t, ch, out, new = 0.0, None, [], False
    for x in rows:
        if x["ch"] != ch:
            if ch is not None:
                t += (n["nghi_mo_dau"] if ch == 0 else n["nghi_chuong"]) / k
            ch, new = x["ch"], True
        if x.get("goc"):
            dai = d["goc"][x["id"]]["dai"]
            out.append({"id": x["id"], "ch": ch, "s": t, "v": t, "d": dai, "e": t + dai, "goc": True}); t += dai + n["nghi_goc"]
            continue
        j = takes[x["id"]]; dai = j["dai"] / toc; v = t + n["dau_chuong" if new else "dau_cau"] / k; new = False
        hoi = (x["t"].rstrip("\"”") if n["hoi_trong_ngoac"] else x["t"])[-1:] in ("?", "!")
        e = v + dai + n["cuoi_hoi" if hoi else "cuoi_cau"] / k + d["nghi_them"].get(x["id"], 0)
        out.append({"id": x["id"], "ch": ch, "s": t, "v": v, "d": dai, "e": e, "t": x["t"], "w": word_times(x["t"], j.get("tu", []), toc, pron)}); t = e
    if out:
        out[-1]["e"] = t = max(t, out[-1]["e"]) + n["cuoi_phim"]
    if d["ket"]:
        out.append({"id": "KET", "ch": ch or 0, "s": t, "v": t, "d": d["ket"], "e": t + d["ket"]}); t += d["ket"]
    return out, round(t * n["fps"]) / n["fps"]


def scenes(O: list[dict], T: float, d: dict, cuts=lambda key: []) -> tuple[list[dict], list[dict]]:
    """S: cảnh theo khung [a, b); và danh sách lỗi {id, msg}. cuts(khoá nguồn): giây các chỗ chuyển cảnh trong phim nguồn."""
    fps, n, I, bad = d["nhip"]["fps"], d["nhip"], [], []
    def put(o, i, sec, c, giay):
        mau = "canh" in d.get("nguon", {}).get(c["nguon"], {})           # đồ hoạ mẫu: dựng riêng cho cảnh này, chạy từ đầu, đúng tốc độ
        giay, c = ([0], {**c, "toc": 1.0, "mo": False}) if mau else (giay, c)
        I.append({"id": o["id"], "i": i, "a": round(sec * fps), "nguon": c["nguon"], "giay": giay, "toc": c.get("toc", n["nhanh"]), "mo": bool(c.get("mo")), "san": c.get("san", ""), "cat": c.get("cat", ""), "do_hoa": c.get("do_hoa", ""),
                  **({"ghi": c["ghi"]} if "ghi" in c else {})})
    for o in O:
        if o.get("goc"):
            g = d["goc"][o["id"]]; hinh = g.get("hinh") or [{"nguon": g["nguon"], "giay": [g["tu"]]}]
            for i, c in enumerate(hinh):
                put(o, i, o["s"] + i * g["dai"] / len(hinh), {"toc": 1.0, **c}, c["giay"])
            continue
        for i, c in enumerate(d["canh"].get(o["id"], [])):
            if not c.get("tu"):
                sec = o["s"]
            else:
                p = find(o.get("t", ""), c["tu"], c.get("lan", 1))
                if p < 0:
                    bad.append({"id": o["id"], "i": i, "msg": f"Không còn cụm từ “{c['tu']}” để đổi hình, hãy gắn lại cảnh này"}); continue
                sec = at(o, p) - n["dan"]
            put(o, i, sec, c, c.get("giay") or [0])
    if not I:
        return [], bad + [{"id": O[0]["id"] if O else "", "msg": "Phim chưa có hình nào"}]
    I.sort(key=lambda s: s["a"])
    if I[0]["a"] > 0:
        I[0]["a"] = 0
    out = []
    for i, s in enumerate(I):
        s["b"] = I[i + 1]["a"] if i + 1 < len(I) else round(T * fps)
        if s["b"] <= s["a"]:
            bad.append({"id": s["id"], "msg": "Hai chỗ đổi hình quá sát nhau, một cảnh bị bỏ"}); continue
        X = s.pop("giay"); m = len(X)
        if m == 1:
            out.append({**s, "ss": X[0]}); continue
        C = cuts(s["nguon"])                                       # nhiều đoạn nguồn trong một cảnh: mỗi đoạn dừng trước chỗ phim nguồn chuyển cảnh
        room = [int((min([z for z in C if z > x + .05], default=1e9) - x - .06) / s["toc"] * fps) for x in X]
        a = s["a"]
        for k, x in enumerate(X):
            left = s["b"] - a
            f = left if k == m - 1 else min(room[k], max(left // (m - k), left - sum(room[k + 1:])))
            if f > 0:
                out.append({**s, "a": a, "b": a + f, "ss": x}); a += f
        if sum(room) < s["b"] - s["a"] - 4:
            bad.append({"id": s["id"], "msg": f"Các đoạn hình chỉ đủ {sum(room) / fps:.1f} giây, cần {(s['b'] - s['a']) / fps:.1f} giây"})
    return out, bad


def when(o: dict, tu: str, lan: int = 1) -> float | None:
    p = find(o.get("t", ""), tu, lan)
    return None if p < 0 else at(o, p)


def build(film, cuts=lambda key: []) -> dict:
    """{"O", "S", "T", "bad"} của một phim; báo lỗi nếu còn câu chưa thu."""
    rows, st = film.store.lines(), film.store
    lack = [x["tt"] for x in st.view()["lines"] if x["tt"] in ("chua", "cu", "giong")]
    if lack:
        raise ValueError(f"Còn {len(lack)} câu chưa thu hoặc cần thu lại")
    goc = [x["id"] for x in rows if x.get("goc") and x["id"] not in film.d["goc"]]
    if goc:
        raise ValueError(f"Câu {goc[0]}: chưa chọn đoạn tiếng gốc")
    if not rows:
        raise ValueError("Phim chưa có lời đọc")
    O, T = lines(rows, {x["id"]: st.current(x["id"]) for x in rows if not x.get("goc")}, film.d, st.config()["pron"])
    S, bad = scenes(O, T, film.d, cuts)
    return {"O": O, "S": S, "T": T, "bad": bad}
