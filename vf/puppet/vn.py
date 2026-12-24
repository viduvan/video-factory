"""Vietnamese history pack for the 2d-long-form engine: costumes, hats, sets, a real map and the channel watermark.

The engine is patched in memory only; its files stay as downloaded."""
from __future__ import annotations
import hashlib, json, math, random
from pathlib import Path
import skia
from engine import fx, kit, render as R, sets as S, shots as SH
from engine.kit import (C, H, INK, KALAM, LW, MARKER, OS, W, circ, ease, fit_size, fp, ink, K, label, lerp, line,
                        linear, oval, poly, rect, shade, shape, sp, text_w)

OUTFITS = {  # colour, trousers, long robe?
    "ao_the": ("#23252F", "#EFEAE0", True), "ao_dai": ("#7A3B52", "#EFEAE0", True), "ao_nau": ("#7A5236", "#2F2A28", False),
    "quan_phap": ("#D9CDAE", "#D9CDAE", False),
    "ao_phong": ("#4FA05A", "#34466B", False), "so_mi": ("#2F5D8A", "#3A3A46", False)}      # present-day clothes
HATS = {"khan_xep": "#1D1F2B", "non_la": "#E8D7A2", "mu_coi": "#EFE6CE", "khan_mo_qua": "#1D1B22"}
BASE_OUTFITS, BASE_HATS = {"suit", "hoodie", "tshirt", "dress", "sweater"}, {"fedora", "cap", "none"}
_brand: list[str] = []
_brand_alpha = 0.45


def set_brand(lines, alpha=0.45):
    global _brand, _brand_alpha
    _brand, _brand_alpha = list(lines or []), float(alpha)


# ---------------------------------------------------------------- costumes
def make_look(d):
    d = dict(d or {})
    outfit, hat = d.get("outfit", "suit"), d.get("hat")
    if outfit not in BASE_OUTFITS | set(OUTFITS):
        raise SystemExit(f"trang phục lạ '{outfit}'. Có: {', '.join(sorted(BASE_OUTFITS | set(OUTFITS)))}")
    if isinstance(hat, str) and hat not in BASE_HATS | set(HATS):
        raise SystemExit(f"mũ/khăn lạ '{hat}'. Có: {', '.join(sorted(BASE_HATS | set(HATS)))}")
    if outfit in OUTFITS:
        d.setdefault("color", OUTFITS[outfit][0]); d.setdefault("trousers", OUTFITS[outfit][1])
    if hat in HATS:
        d.setdefault("hat_col", HATS[hat])
    return _make_look(d)


def draw_char(c, x, y, s, spec, **kw):
    outfit, hat = spec.get("outfit"), spec.get("hat")
    if outfit not in OUTFITS and hat not in HATS and not spec.get("gia"):
        return _draw_char(c, x, y, s, spec, **kw)
    lw = max(5.2, 4.0 / s); bob, sq = kw.get("bob", 0.0), kw.get("squash", 0.0)
    legs = kw.get("legs") or ((-24, 0, 0), (24, 0, 0)); face, light = kw.get("face", 0.0), kw.get("light", -1)
    if outfit in OUTFITS:
        _legs_and_skirt(c, x, y, s, spec, legs, bob, lw, light)
        hidden = kit.BODY_BOT - 8                      # zero-length legs inside the body: ours are already drawn
        kw = dict(kw, legs=((-24, 0, -hidden), (24, 0, -hidden)))
    _draw_char(c, x, y, s, spec, **kw)
    c.save(); c.translate(x, y); c.scale(s, s); c.translate(0, -bob); c.scale(1 + sq * .6, 1 - sq)
    if outfit in OUTFITS:
        _front(c, spec, lw); _sleeves(c, spec, kw.get("arms", ("down", "down")), lw)
    c.translate(0, kit.HEAD_CY); c.rotate(kw.get("tilt", 0.0))
    if spec.get("gia"):                                 # elderly: age lines
        from .mamcom import wrinkles
        wrinkles(c, face, lw)
    if hat in HATS:
        _hat(c, hat, spec["hat_col"], face, lw)
    c.restore()


def _legs_and_skirt(c, x, y, s, spec, legs, bob, lw, light):
    top, robe = kit.BODY_BOT - 14, OUTFITS[spec["outfit"]][2]
    c.save(); c.translate(x, y); c.scale(s, s)
    for hx0, fx, lift in legs:
        for w, v in ((40 + 2 * lw, INK), (40, spec["trousers"])):
            p = ink(w, v); p.setStrokeCap(skia.Paint.kButt_Cap); c.drawLine(hx0, top, hx0 + fx, -lift - 8, p)
        oval(c, hx0 + fx - 26, -lift - 16, hx0 + fx + 26, -lift + 2, "#2A2226", lw * .7)
    if robe:
        c.translate(0, -bob); sway = (legs[0][1] - legs[1][1]) * .12
        p = skia.Path(); p.moveTo(-80, -190); p.lineTo(80, -190); p.quadTo(92, -110, 100 + sway, -44)
        p.quadTo(sway, -28, -100 + sway, -44); p.quadTo(-92, -110, -80, -190); p.close(); shape(c, p, spec["suit"], lw)
        c.save(); c.clipPath(p, doAntiAlias=True); sh = 60 if light < 0 else -100
        c.drawRect(skia.Rect(sh, -200, sh + 44, 0), fp(spec["suit_d"])); c.restore(); c.drawPath(p, ink(lw))
        line(c, 66, -120, 76 + sway, -46, lw * .7)
    c.restore()


def _front(c, spec, lw):
    top, bot, o = kit.BODY_TOP, kit.BODY_BOT, spec["outfit"]
    body = skia.Path(); body.addRRect(skia.RRect.MakeRectXY(skia.Rect(-84, top, 84, bot), 66, 72))
    if OUTFITS[o][2]:                                   # hide the round bottom of the body: a robe is one piece
        c.drawRect(skia.Rect(-76, bot - 40, 60, bot + 4), fp(spec["suit"]))
    c.save(); c.clipPath(body, doAntiAlias=True)
    if o in ("ao_the", "ao_dai"):
        flap = skia.Path(); flap.moveTo(0, top + 40); flap.quadTo(26, top + 62, 64, top + 84); flap.lineTo(68, bot); c.drawPath(flap, ink(lw * .7, "#07080C" if o == "ao_the" else INK))
        for bx, by in ((20, top + 56), (50, top + 76), (66, top + 124), (67, top + 172)): c.drawCircle(bx, by, 5.5, fp("#D9B25A"))
    elif o == "ao_nau":
        line(c, 0, top + 40, 0, bot, lw * .7)
        for by in (top + 70, top + 110, top + 150): line(c, -9, by, 9, by, lw * .6)
        rect(c, -62, bot - 62, -20, bot - 26, spec["suit"], lw * .55)
    elif o == "so_mi":
        line(c, 0, top + 40, 0, bot, lw * .6)
        for by in (top + 76, top + 116, top + 156): c.drawCircle(0, by, 5, fp("#F4EFE2"))
        rect(c, 24, top + 78, 60, top + 116, spec["suit"], lw * .5)
    elif o == "ao_phong":
        nk = skia.Path(); nk.addArc(skia.Rect(-36, top - 26, 36, top + 38), 20, 140); c.drawPath(nk, ink(lw * .7))
    else:
        line(c, 0, top + 40, 0, bot, lw * .6); c.drawRect(skia.Rect(-90, bot - 54, 90, bot - 34), fp("#5A3B22"))
        line(c, -90, bot - 54, 90, bot - 54, lw * .5); line(c, -90, bot - 34, 90, bot - 34, lw * .5); rect(c, -14, bot - 58, 14, bot - 30, "#D9B25A", lw * .5)
        for by in (top + 60, top + 92, top + 124): c.drawCircle(12, by, 5.5, fp("#D9B25A"))
        for m in (-1, 1): rect(c, m * 42 - 17, top + 82, m * 42 + 17, top + 114, spec["suit"], lw * .5)
    c.restore()
    if o == "so_mi":
        for m in (-1, 1): poly(c, [(0, top + 46), (m * 42, top + 14), (m * 38, top + 58)], shade(spec["suit"], 1.25), lw * .6)
    elif o != "ao_phong" and not spec.get("beard"):
        rect(c, -30, top + 24, 30, top + 44, shade(spec["suit"], 1.18) if o != "ao_nau" else spec["suit_d"], lw * .7, r=8)


def _sleeves(c, spec, arms, lw):
    for m, a in ((1, arms[0]), (-1, arms[1])):
        e, h, show = kit._arm(a); sx, sy = kit.SHOULDER[0] * m, kit.SHOULDER[1]; ex, hx_ = e[0] * m, h[0] * m
        qx, qy = 1.35 * ex - .175 * (sx + hx_), 1.35 * e[1] - .175 * (sy + h[1]); k = .9 if show else 1.0
        ax, ay = lerp(sx, qx, k), lerp(sy, qy, k); bx, by = lerp(qx, hx_, k), lerp(qy, h[1], k)
        p = skia.Path(); p.moveTo(sx, sy); p.quadTo(ax, ay, lerp(ax, bx, k), lerp(ay, by, k))
        if show: circ(c, hx_, h[1], 14, spec["skin"], lw * .8)
        c.drawPath(p, ink(30 + 1.7 * lw)); c.drawPath(p, ink(30, spec["suit"]))


def _hat(c, hat, colour, face, lw):
    r, fs = kit.HEAD_R, face * 14
    if hat == "khan_xep":                               # pleated turban, folds crossing on the forehead
        p = skia.Path(); p.moveTo(-r - 9, -26); p.cubicTo(-r - 14, -r - 46, r + 14, -r - 46, r + 9, -26); p.quadTo(fs + 30, -62, fs, -70); p.quadTo(fs - 30, -62, -r - 9, -26); p.close()
        shape(c, p, colour, lw); c.save(); c.clipPath(p, doAntiAlias=True)
        for k in range(1, 5):
            for m in (-1, 1):
                q = skia.Path(); q.moveTo(m * (r + 12), -26 - k * 13); q.quadTo(fs + m * 34, -64 - k * 14, fs - m * 10, -66 - k * 15); c.drawPath(q, ink(lw * .55, shade(colour, 1.32)))
        c.restore(); c.drawPath(p, ink(lw))
    elif hat == "non_la":
        for m in (-1, 1): line(c, m * 86, -40, m * 52, 86, lw * .6, "#8A3A3A")
        p = skia.Path(); p.moveTo(-r - 84, -34); p.lineTo(-6, -r - 104); p.quadTo(0, -r - 110, 6, -r - 104); p.lineTo(r + 84, -34); p.quadTo(0, 0 - 8, -r - 84, -34); p.close()
        shape(c, p, colour, lw); c.save(); c.clipPath(p, doAntiAlias=True)
        for k in range(1, 7):
            yy = lerp(-r - 104, -34, k / 7); hw = (r + 84) * k / 7; q = skia.Path(); q.moveTo(-hw, yy); q.quadTo(0, yy + 24 * k / 7, hw, yy); c.drawPath(q, ink(lw * .45, shade(colour, .78)))
        c.restore(); c.drawPath(p, ink(lw))
    elif hat == "mu_coi":
        p = skia.Path(); p.moveTo(-r + 2, -52); p.cubicTo(-r - 2, -r - 74, r + 2, -r - 74, r - 2, -52); p.close(); shape(c, p, colour, lw)
        c.save(); c.clipPath(p, doAntiAlias=True); c.drawRect(skia.Rect(-r, -80, r, -56), fp(shade(colour, .8))); c.restore(); c.drawPath(p, ink(lw))
        oval(c, -r - 46, -72, r + 46, -34, colour, lw); circ(c, 0, -r - 50, 8, colour, lw * .7)
    else:                                               # khăn mỏ quạ
        p = skia.Path(); p.moveTo(-r - 8, 62); p.cubicTo(-r - 34, -r - 40, r + 34, -r - 40, r + 8, 62); p.quadTo(r - 6, 84, 60, 88)
        p.cubicTo(r + 14, 40, r + 6, -50, fs, -84); p.cubicTo(-r - 6, -50, -r - 14, 40, -60, 88); p.quadTo(-r + 6, 84, -r - 8, 62); p.close(); shape(c, p, colour, lw)


# ---------------------------------------------------------------- sets
def _info(time, floor=1010, lights=(), bulbs=()):
    amb = {"night": "#5A69B6", "dusk": S.AMBIENT["dusk"], "day": S.AMBIENT["day"]}[time]
    on = time != "day"
    return dict(floor=floor, ambient=amb, lights=[("pool", 960, 520, 1100, .55 if on else .8)] + (list(lights) if on else []), bulbs=list(bulbs) if on else [])


def _ground(c, y, colour, edge=None):
    c.drawRect(skia.Rect(-900, y, W + 900, H + 700), fp(colour)); line(c, -900, y, W + 900, y)
    r = random.Random(4)
    for _ in range(70):
        gx, gy = r.uniform(-500, W + 500), r.uniform(y + 24, H + 220); line(c, gx, gy, gx + r.uniform(24, 90), gy, 3, edge or shade(colour, .82))


def _sky(c, time, h=860):
    S.sky(c, time, h)
    if time == "night": S.stars(c); S.moon(c, 1560, 170)
    elif time == "day":
        S.cloud(c, 380, 170, 1.1, "#FFFFFF", 220); S.cloud(c, 1500, 130, .9, "#FFFFFF", 200)


def _roof(c, x0, x1, y, h, colour="#A34A32", curl=0.0):
    """Yin-yang tiled roof; curl > 0 lifts the corners (đình)."""
    p = skia.Path(); i = (x1 - x0) * .1
    p.moveTo(x0 - 26 - curl, y - curl * .9); p.quadTo(x0 + i * .6, y - h * .25, x0 + i, y - h); p.lineTo(x1 - i, y - h)
    p.quadTo(x1 - i * .6, y - h * .25, x1 + 26 + curl, y - curl * .9); p.quadTo(x1 - i * .5, y + 6, x1 - i * 1.4, y + 6); p.lineTo(x0 + i * 1.4, y + 6); p.quadTo(x0 + i * .5, y + 6, x0 - 26 - curl, y - curl * .9); p.close()
    shape(c, p, colour); c.save(); c.clipPath(p, doAntiAlias=True); rows = max(3, int(h // 26))
    for k in range(rows):
        yy = y - h + (k + 1) * h / rows; xx = x0 - 60 - curl + (k % 2) * 15
        while xx < x1 + 60 + curl:
            q = skia.Path(); q.addArc(skia.Rect(xx, yy - 22, xx + 30, yy + 2), 10, 160); c.drawPath(q, ink(3, shade(colour, .68))); xx += 30
    c.restore(); c.drawPath(p, ink(LW)); rect(c, x0 + i - 14, y - h - 16, x1 - i + 14, y - h + 6, shade(colour, .8), LW * .8, r=6)


def _shutter(c, x0, y0, x1, y1, colour="#3F6B58", lit=False):
    rect(c, x0, y0, x1, y1, "#F2D88C" if lit else "#2B2A33", LW * .8); w = (x1 - x0) * .3
    for a, b in ((x0 - w * .55, x0 + w * .45), (x1 - w * .45, x1 + w * .55)):
        rect(c, a, y0 - 6, b, y1 + 6, colour, LW * .8); yy = y0 + 12
        while yy < y1: line(c, a + 7, yy, b - 7, yy, 3, shade(colour, .7)); yy += 15


def _sign(c, cx, y, text, size=52, max_w=620, colour="#7A1E22"):
    size = fit_size(text, size, max_w); w = text_w(text, size) + 70
    rect(c, cx - w / 2, y, cx + w / 2, y + size * 1.62, colour, LW, r=6); rect(c, cx - w / 2 + 9, y + 9, cx + w / 2 - 9, y + size * 1.62 - 9, colour, 3, r=4, v="#D9B25A")
    label(c, text, cx, y + size * 1.17, size, "#F4D67A", align="center", skew=0)


def _shop(c, x, w, seed, time, base=900, sign=None):
    r = random.Random(seed); h = r.uniform(400, 500); wall = r.choice(["#E9D3A0", "#D9BE8A", "#E6DCC4", "#CFAF7E", "#D8C7A8"])
    rect(c, x, base - h, x + w, base, wall); lit = time != "day"
    _shutter(c, x + w * .3, base - h + 60, x + w * .7, base - h + 170, r.choice(["#3F6B58", "#5A6E7A", "#6E4A32"]), lit)
    rect(c, x + w * .12, base - 230, x + w * .88, base, "#F0C878" if lit else "#4A3428")
    n = 6
    for k in range(n):
        if k in (2, 3) and not lit: continue
        a = x + w * .12 + k * w * .76 / n; rect(c, a, base - 230, a + w * .76 / n, base, "#6B4630" if k not in (2, 3) else "#F0C878", LW * .6)
    _roof(c, x - 6, x + w + 6, base - h + 8, 110, r.choice(["#A34A32", "#8F4030", "#B0573A"])); _roof(c, x + 4, x + w - 4, base - 236, 46, "#8F4030")
    if sign: _sign(c, x + w / 2, base - 316, sign, 36, w * .84, r.choice(["#7A1E22", "#22402F", "#2A2F55"]))


def _lantern(c, x, y):
    line(c, x, y - 50, x, y, 4); rect(c, x - 15, y - 4, x + 15, y + 4, "#D9B25A", 3); oval(c, x - 28, y, x + 28, y + 60, "#C8342C", LW * .7); line(c, x, y + 60, x, y + 86, 4, "#D9B25A")


def set_truong(c, o):
    """School front on an old Hà Nội street. `sign` = name board."""
    time = o.get("time", "day"); _sky(c, time); lit = time != "day"
    for k in range(8): 
        x = -560 + k * 250
        if not 380 <= x + 125 <= 1540: _shop(c, x, 246, 30 + k, time)
    _shop(c, 1540, 246, 51, time); _shop(c, 1790, 246, 52, time); _shop(c, 2040, 246, 53, time)
    rect(c, 420, 330, 1500, 900, "#EBD6A4"); rect(c, 420, 590, 1500, 616, "#CDAE74", LW * .8)
    for k in range(4): _shutter(c, 520 + k * 262, 400, 610 + k * 262, 560, "#3F6B58", lit)
    _roof(c, 400, 1520, 340, 130)
    for x in (480, 1180):
        rect(c, x, 690, x + 260, 900, "#5A3A28"); n = 5
        for k in range(n): rect(c, x + k * 52, 690, x + k * 52 + 52, 900, "#7A5238", LW * .6)
    rect(c, 800, 700, 1120, 900, "#F2D08A" if lit else "#3A2A24"); rect(c, 768, 700, 822, 900, "#7A5238", LW * .8); rect(c, 1098, 700, 1152, 900, "#7A5238", LW * .8)
    _sign(c, 960, 618, o.get("sign", "NGHĨA THỤC"), 50, 640); _lantern(c, 640, 740); _lantern(c, 1280, 740)
    _ground(c, 900, "#B79B74"); rect(c, 760, 896, 1160, 922, "#CDBB98", LW * .8)
    return _info(time, lights=[("oval", 960, 860, 420, 240, .9)], bulbs=[(640, 770, 130, "#FFB060", 80), (1280, 770, 130, "#FFB060", 80)])


def set_lophoc(c, o):
    """Classroom. `board` = text (or list of lines) on the blackboard."""
    time = o.get("time", "day"); c.drawRect(skia.Rect(-900, -700, W + 900, 860), fp("#E3D2A8")); c.drawRect(skia.Rect(-900, 640, W + 900, 860), fp("#A8794E")); line(c, -900, 640, W + 900, 640)
    for x in range(-800, W + 900, 90): line(c, x, 646, x, 856, 3, "#8A5F3A")
    for x in (120, 1590):
        rect(c, x, 210, x + 210, 540, {"day": "#BFE3F2", "dusk": "#F0A070", "night": "#1B2658"}[time]); line(c, x + 105, 210, x + 105, 540, LW * .8); line(c, x, 370, x + 210, 370, LW * .8)
        for a in (x - 74, x + 210):
            rect(c, a, 200, a + 74, 550, "#3F6B58", LW * .8)
            for yy in range(218, 545, 17): line(c, a + 9, yy, a + 65, yy, 3, "#2C4C3E")
    rect(c, 480, 150, 1440, 610, "#6E4A30", r=6); rect(c, 506, 176, 1414, 584, "#27453B", LW * .8)
    rows = o.get("board") or []; rows = [rows] if isinstance(rows, str) else list(rows)
    size = min([110 if len(rows) < 3 else 82] + [fit_size(r, 110, 820) for r in rows])
    for k, r in enumerate(rows): label(c, r, 960, 380 + size * .35 + (k - (len(rows) - 1) / 2) * size * 1.25, size, "#F3F0E0", align="center", skew=0)
    rect(c, 700, 606, 1220, 624, "#8A5F3A", LW * .7); _ground(c, 860, "#9A6B44", "#7E5534")
    for x in (40, 1560):
        rect(c, x, 760, x + 330, 788, "#8A5A38"); rect(c, x + 20, 788, x + 46, 930, "#6E4528", LW * .8); rect(c, x + 284, 788, x + 310, 930, "#6E4528", LW * .8)
        poly(c, [(x + 70, 756), (x + 170, 756), (x + 160, 736), (x + 80, 736)], "#F7F1DE", LW * .6); rect(c, x + 220, 730, x + 250, 760, "#2A2F55", LW * .6)
    return _info(time, bulbs=[(960, 130, 420, "#FFD98A", 60)])


def set_phoco(c, o):
    """Old quarter street. `signs` = up to 8 shop names."""
    time = o.get("time", "day"); _sky(c, time); signs = o.get("signs") or []
    order = [3, 4, 5, 2, 6, 1, 7]
    for k in range(11):
        i = order.index(k) if k in order else 99
        _shop(c, -560 + k * 292, 288, 11 + k, time, sign=signs[i] if i < len(signs) else None)
    _ground(c, 900, "#A99478"); S.street_lamp(c, 180, 930, 420)
    return _info(time, lights=[("pool", 180, 440, 420, .9)], bulbs=[(180, 440, 260, "#FFD98A", 90)])


def _tree(c, x, base, s=1.0, leaf="#4F7F4A"):
    p = skia.Path(); p.moveTo(x - 46 * s, base); p.quadTo(x - 20 * s, base - 200 * s, x - 60 * s, base - 380 * s); p.lineTo(x + 60 * s, base - 380 * s); p.quadTo(x + 24 * s, base - 200 * s, x + 52 * s, base); p.close(); shape(c, p, "#6E4E38")
    q = None
    for dx, dy, r in ((-170, -430, 120), (-60, -520, 150), (90, -510, 140), (190, -420, 115), (10, -400, 140)):
        k = skia.Path(); k.addCircle(x + dx * s, base + dy * s, r * s); q = k if q is None else skia.Op(q, k, skia.PathOp.kUnion_PathOp)
    shape(c, q, leaf); r_ = random.Random(int(x))
    for _ in range(26):
        lx, ly = x + r_.uniform(-240, 240) * s, base + r_.uniform(-600, -360) * s
        if q.contains(lx, ly): a = skia.Path(); a.addArc(skia.Rect(lx, ly, lx + 40 * s, ly + 24 * s), 180, 160); c.drawPath(a, ink(4, shade(leaf, .74)))
    for dx in (-120, 110): line(c, x + dx * s, base - 340 * s, x + dx * .9 * s, base - 190 * s, 4, "#6E4E38")


def set_dinh(c, o):
    """Communal house yard, for speeches and meetings. `sign` = board over the door."""
    time = o.get("time", "day"); _sky(c, time)
    c.drawRect(skia.Rect(-900, 760, W + 900, 920), fp({"day": "#8FB069", "dusk": "#6E5A6E", "night": "#22305A"}[time])); lit = time != "day"
    rect(c, 420, 560, 1500, 880, "#F0C878" if lit else "#5A3626")
    for k in range(6):
        if k not in (2, 3): rect(c, 450 + k * 175, 590, 600 + k * 175, 880, "#7E4A30", LW * .8)
    for k in range(7): x = 440 + k * 173; rect(c, x - 17, 560, x + 17, 880, "#A8322A", LW * .8); rect(c, x - 26, 862, x + 26, 886, "#B9AE9A", LW * .7)
    _roof(c, 330, 1590, 570, 250, "#9C4530", curl=54); _roof(c, 700, 1220, 330, 90, "#9C4530", curl=26)
    if o.get("sign"): _sign(c, 960, 590, o["sign"], 44, 420)
    rect(c, 380, 880, 1540, 914, "#C9BC9F"); _ground(c, 912, "#B8925F"); _tree(c, 130, 930, 1.0); _tree(c, 1850, 930, .8, "#5E8C50")
    return _info(time, lights=[("oval", 960, 860, 520, 260, .9)], bulbs=[(960, 700, 320, "#FFC070", 60)])


def set_lang(c, o):
    """Northern village: paddies, bamboo, thatched house."""
    time = o.get("time", "day"); _sky(c, time, 640); g = {"day": ("#9CC3B0", "#A9C96A", "#86B255"), "dusk": ("#8A6A8E", "#A98A5A", "#8E7448"), "night": ("#1E2C62", "#2B4A58", "#23404C")}[time]
    p = skia.Path(); p.moveTo(-900, 640); 
    for x, y in ((-300, 480), (200, 600), (700, 460), (1200, 590), (1700, 470), (2800, 640)): p.lineTo(x, y)
    p.close(); c.drawPath(p, fp(g[0])); c.drawRect(skia.Rect(-900, 636, W + 900, 910), fp(g[1])); line(c, -900, 636, W + 900, 636, LW * .7)
    for k in range(5): line(c, -900, 660 + k * k * 11 + k * 14, W + 900, 660 + k * k * 11 + k * 14, 4, shade(g[1], .75))
    for x in range(-600, 2500, 240): line(c, 960 + (x - 960) * .5, 640, x, 900, 4, shade(g[1], .75))
    rect(c, 1240, 620, 1640, 890, "#C9A46E"); rect(c, 1390, 690, 1490, 890, "#F2D08A" if time != "day" else "#4A3428"); rect(c, 1280, 700, 1350, 770, "#4A3428", LW * .8); rect(c, 1530, 700, 1600, 770, "#4A3428", LW * .8)
    q = skia.Path(); q.moveTo(1180, 660); q.lineTo(1290, 470); q.lineTo(1590, 470); q.lineTo(1700, 660); q.close(); shape(c, q, "#C2A050"); c.save(); c.clipPath(q)
    for k in range(34): line(c, 1290 + k * 9 , 470, 1180 + k * 15.8, 660, 3, "#94762F")
    c.restore(); r = random.Random(9)
    for k in range(11):
        x = 40 + k * 34; top = 200 + r.uniform(0, 130); lean = r.uniform(-60, 60); b = skia.Path(); b.moveTo(x, 900); b.quadTo(x, 500, x + lean, top); c.drawPath(b, ink(16)); c.drawPath(b, ink(9, "#6E9A4A"))
        for j in range(7):
            lx, ly = lerp(x, x + lean, j / 7), lerp(560, top, j / 7); d = 1 if j % 2 else -1; poly(c, [(lx, ly), (lx + d * 48, ly + 12), (lx + d * 84, ly + 40), (lx + d * 36, ly + 28)], "#5C8C40", 3)
    _ground(c, 900, "#B48F5E")
    return _info(time, bulbs=[(1440, 780, 220, "#FFC070", 70)])


def set_congso(c, o):
    """Colonial office building: yellow walls, arches, green shutters."""
    time = o.get("time", "day"); _sky(c, time); lit = time != "day"
    rect(c, 160, 230, 1760, 880, "#EDC766"); rect(c, 120, 190, 1800, 240, "#F6E6B8"); rect(c, 160, 540, 1760, 572, "#F6E6B8", LW * .8)
    poly(c, [(700, 190), (960, 70), (1220, 190)], "#F6E6B8"); circ(c, 960, 142, 30, "#EDC766", LW * .8)
    for k in range(6):
        if k in (2, 3): continue
        x = 230 + k * 260; _shutter(c, x + 40, 310, x + 140, 490, "#3E7460", lit)
    _shutter(c, 800, 310, 890, 490, "#3E7460", lit); _shutter(c, 1030, 310, 1120, 490, "#3E7460", lit)
    for k in range(7):
        x = 200 + k * 226; a = skia.Path(); a.moveTo(x, 880); a.lineTo(x, 700); a.arcTo(skia.Rect(x, 620, x + 160, 780), 180, 180, False); a.lineTo(x + 160, 880); a.close(); shape(c, a, "#F2D08A" if lit else "#6A5238")
    if o.get("sign"): _sign(c, 960, 566, o["sign"], 44, 700, "#2A3550")
    _ground(c, 880, "#C9BC9F")
    return _info(time, lights=[("oval", 960, 780, 800, 220, .8)])


VN_SETS = dict(truong=set_truong, lophoc=set_lophoc, phoco=set_phoco, dinh=set_dinh, lang=set_lang, congso=set_congso)


# ---------------------------------------------------------------- shots
VN_BOX = (102.0, 8.0, 110.0, 23.5)
ISLANDS = (("QĐ. Hoàng Sa", 111.9, 16.4), ("QĐ. Trường Sa", 114.0, 9.6))
SEA, LAND = "#B9D3D0", "#EBDCB4"


def _inside(b, lon, lat): return b[0] <= lon <= b[2] and b[1] <= lat <= b[3]


class RealMap(SH.Shot):
    """Paper map from real coastlines: `bounds` [W,S,E,N], `places` [{name, lon, lat}], red yarn between them.
    A view that touches Việt Nam always gets both archipelagos, in an inset when they fall outside the view."""
    kind = "map"; vig = .4

    def __init__(self, *a):
        super().__init__(*a); self.setname = "map"; self.dark_ok = False; self.night = False
        sp_ = self.spec; self.places = [dict(p) for p in sp_.get("places", [])]
        if not self.places or any("lon" not in p or "lat" not in p for p in self.places):
            raise SystemExit(f"cảnh {self.sh['k']}: bản đồ cần places có name, lon, lat (toạ độ thật)")
        self.bounds = b = sp_.get("bounds") or self._auto(); lon0, lat0 = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        kx = math.cos(math.radians(lat0)); self.k = min(1700 / ((b[2] - b[0]) * kx), 960 / (b[3] - b[1])); self.o = (lon0, lat0, kx)
        for p in self.places: p["px"], p["py"] = self.xy(p["lon"], p["lat"])
        touches = b[0] < VN_BOX[2] and b[2] > VN_BOX[0] and b[1] < VN_BOX[3] and b[3] > VN_BOX[1]
        self.on_map = [i for i in ISLANDS if touches and _inside((b[0], b[1], b[2] - 1, b[3]), i[1], i[2])]
        self.inset = [i for i in ISLANDS if touches and i not in self.on_map]
        self.rt = self.cue(sp_.get("at"), .15); self.events.append(("whoosh", self.rt))

    def _auto(self):
        xs, ys = [p["lon"] for p in self.places], [p["lat"] for p in self.places]; mx, my = max(4, (max(xs) - min(xs)) * .3), max(3, (max(ys) - min(ys)) * .35)
        return [min(xs) - mx, min(ys) - my, max(xs) + mx, max(ys) + my]

    def xy(self, lon, lat): return W / 2 + (lon - self.o[0]) * self.o[2] * self.k, H / 2 - (lat - self.o[1]) * self.k
    def light_on(self): return False

    def _land(self, c, bounds, xy):
        from ..motion.pipeline import geo_rings
        for ring in geo_rings(bounds):
            p = skia.Path()
            for j, (lo, la) in enumerate(ring): (p.lineTo if j else p.moveTo)(*xy(lo, la))
            p.close(); c.drawPath(p, fp(LAND)); c.drawPath(p, ink(3.4, "#6B5A3C"))

    def build_bg(self, c):
        c.drawRect(skia.Rect(-900, -700, W + 900, H + 700), fp(SEA)); lon0, lat0, kx = self.o; ex, ey = (W / 2 + 430) / (self.k * kx), (H / 2 + 270) / self.k
        view = (max(-180, lon0 - ex), max(-88, lat0 - ey), min(180, lon0 + ex), min(88, lat0 + ey)); step = 5 if self.k > 25 else 10
        for d in range(-180, 181, step): x, _ = self.xy(d, 0); line(c, x, -700, x, H + 700, 2, "#A3C2BF")
        for d in range(-90, 91, step): _, y = self.xy(0, d); line(c, -900, y, W + 900, y, 2, "#A3C2BF")
        self._land(c, view, self.xy)
        for f in (-340, 300, 960, 1620, 2260):          # paper folds
            c.drawRect(skia.Rect(f, -700, f + 26, H + 700), sp(linear(f, 0, f + 26, 0, [C((60, 40, 10), 34), C((60, 40, 10), 0)]))); c.drawRect(skia.Rect(f - 14, -700, f, H + 700), fp("#FFFFFF", 38))
        for name, lon, lat in self.on_map:
            x, y = self.xy(lon, lat); self._isles(c, x, y); label(c, name, x, y + 44, 34, "#5A2A20", align="center", skew=0, stroke=6, stroke_col=(235, 240, 230))
        self.info = {}

    @staticmethod
    def _isles(c, x, y):
        for dx, dy in ((-16, -4), (-4, 7), (9, -7), (18, 5), (2, -14)): c.drawCircle(x + dx, y + dy, 4, fp("#6B5A3C"))

    def world(self, c, t):
        self.draw_bg(c); pl = self.places; dur = max(1.2, min(2.8, (self.t1 - self.rt) * .7)); u = ease(K(t, self.rt, dur)) * (len(pl) - 1)

        def arc(p, q, f): return lerp(p["px"], q["px"], f), lerp(p["py"], q["py"], f) - min(170, math.hypot(q["px"] - p["px"], q["py"] - p["py"]) * .2) * math.sin(math.pi * f)
        if self.spec.get("route", True):
            for j in range(len(pl) - 1):
                seg = min(max(u - j, 0), 1)
                if seg <= 0: continue
                for dy, v, w in ((7, (0, 0, 0, 60), 9), (0, "#C8242C", 8)):
                    p = skia.Path(); n = max(2, int(40 * seg))
                    for i in range(n + 1):
                        x, y = arc(pl[j], pl[j + 1], seg * i / n); (p.lineTo if i else p.moveTo)(x, y + dy)
                    c.drawPath(p, ink(w, v[:3] if isinstance(v, tuple) else v, 60 if dy else 255))
        for i, p in enumerate(pl):
            tp = self.cue(p["at"]) if p.get("at") else self.t0 + .1 if i == 0 or not self.spec.get("route", True) else self.rt + dur * i / max(1, len(pl) - 1) - .1
            k = kit.pop(K(t, tp, .35))
            if k <= 0: continue
            x, y = p["px"], p["py"]; oval(c, x - 16, y - 4, x + 16, y + 8, fp((0, 0, 0), 60), 0); line(c, x, y, x + 5, y - 34 * k, 6, "#555555"); circ(c, x + 6, y - 44 * k, 19 * k, "#C8242C", LW * .7)
            side = p.get("side") or ("left" if x > 1300 else "right"); size = fit_size(p["name"], 58, 520) * k; w = text_w(p["name"], size) + 40; lx = x + 44 if side == "right" else x - 44 - w
            rect(c, lx, y - 82, lx + w, y - 82 + size * 1.4 + 6, "#FFFDF4", LW * .7, r=5); label(c, p["name"], lx + 20, y - 82 + size * 1.08, size, INK, skew=0)

    def screen(self, c, t):
        if self.inset:
            x0, y0, w, h = 1500, 660, 330, 270; rect(c, x0, y0, x0 + w, y0 + h, SEA, LW * .8, r=6)
            for (name, _, _), y in zip(ISLANDS, (y0 + 62, y0 + 186)): self._isles(c, x0 + 60, y); label(c, name, x0 + 98, y + 12, 34, "#5A2A20", skew=0)
        label(c, self.spec.get("note", "Sơ đồ minh hoạ"), 60, 70, 32, "#4A3A22", skew=0); super().screen(c, t)

    def default_zoom(self): return 1.05


class PeriodCrowd(SH.Crowd):
    """Crowd in period clothes. `folk`: dan (default) | hocsinh."""
    def __init__(self, *a):
        super().__init__(*a); r = random.Random(len(self.people)); keep = self.cast.get(self.spec.get("highlight")); folk = self.spec.get("folk", "dan")
        if folk not in ("dan", "hocsinh"): raise SystemExit(f"cảnh {self.sh['k']}: folk '{folk}' phải là dan hoặc hocsinh")

        def look():
            skin = r.choice(["fair", "tan", "olive"])
            if folk == "hocsinh": return dict(skin=skin, outfit="ao_the", hair=r.choice(["short", "slick"]), color=r.choice(["#23252F", "#2E3550", "#E9E4D6"]))
            return dict(skin=skin, **r.choice([dict(outfit="ao_nau", hat="non_la"), dict(outfit="ao_nau", hat="khan_mo_qua"), dict(outfit="ao_the", hat="khan_xep"),
                                               dict(outfit="ao_dai", hat="khan_mo_qua", color="#6A3B4E"), dict(outfit="ao_nau", hair="short")]))
        self.people = [p if keep is not None and p[3] is keep else (*p[:3], make_look(look()), *p[4:]) for p in self.people]


# ---------------------------------------------------------------- registration
def _watermarked(shot, fr_, *a):
    _draw_frame(shot, fr_, *a)
    if _brand:
        c = fr_.surf.getCanvas(); c.save(); c.scale(OS, OS)
        for k, txt in enumerate(_brand[:2]):
            label(c, txt, W - 44, H - 70 + k * 36, 42 if k == 0 else 27, "#FFFFFF", align="right", skew=0, stroke=4, alpha=_brand_alpha)
        c.restore(); fr_.buf[..., 3] = 255


def _hash(tl, i, whips):
    """The engine keys a segment on its spec only; also follow the cast, word times, brand and this file."""
    s = tl.shots[i]; words = [tl.S[k] for k in s["sents"]]
    raw = json.dumps([_seg_hash(tl, i, whips), tl.story.get("cast"), words, s["t0"], _brand, _brand_alpha, _SELF], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.md5(raw.encode()).hexdigest()[:12]


_SELF = hashlib.md5(b"".join(Path(__file__).with_name(n).read_bytes() for n in ("vn.py", "mamcom.py", "sodo.py"))).hexdigest()
_make_look, _draw_char, _draw_frame, _seg_hash = kit.make_look, kit.draw_char, R.draw_frame, R.seg_hash


def register():
    for m in (kit, SH, R): m.make_look, m.draw_char = make_look, draw_char
    from . import mamcom, sodo
    S.SETS.update(VN_SETS); S.SETS.update(mamcom.SETS); S.SETS.update(sodo.SETS); SH.KINDS.update(sodo.KINDS, map=RealMap, crowd=PeriodCrowd, mamcom=mamcom.MamCom, ruabat=mamcom.RuaBat)
    fx.MARKER = KALAM                                   # the brush font is hard to read on Vietnamese stamps
    R.draw_frame, R.seg_hash = _watermarked, _hash
