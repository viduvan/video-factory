"""Concept pictures for the family film: relationship ropes, the "cell of society", a bridge, a student room.

soiday  chars + ropes [{from, to, at, color, label, dy, fray}]; `fray: cue` = the rope wears thin and sags,
        `mend: cue` = a worn rope becomes strong again; a char with `move: {at, to}` walks to x = to; a char with `at` pops in at that cue
tebao   three strands weave a round cell around the chars; `mode: body` = many cells forming a person;
        `warp: cue` = the cell starts changing shape
cau     home on the left, society on the right; `bridge: cue` lays the bridge, `who` (or several `chars`, first one leads) crosses it at `go`
colai   a crowded old house shrinks at `shrink` into a small modern one; chars with `go: true` leave, `to` = new x
nguoi   big number `text` beside `count` people (3.5 = three and a half); `chars` = who stands there
cay     a tree cut open: roots grow at `roots`, the crown at `crown`; `chars` stand beside it
the     numbered cards `cards: [{title, icon, at, n, sub}]` (n = other number, sub = line under the card); a card without an icon shows only its number
Set `phongtro`: a rented student room with bunk beds.
"""
from __future__ import annotations
import math
import skia
from engine import sets as S, shots as SH
from engine.kit import H, INK, K, LW, W, back, circ, ease, ease_out, fit_size, fp, ink, label, lerp, line, oval, poly, rect, shade, shape, text_w
from engine.props import ICONS, draw_prop

STRANDS = ("#D8434E", "#F2B134", "#3FA66B")        # hôn nhân, huyết thống, nuôi dưỡng


def set_phongtro(c, o):
    time = o.get("time", "day"); wall = "#A9C3CF"
    c.drawRect(skia.Rect(-900, -600, W + 900, 860), fp(wall)); c.drawRect(skia.Rect(-900, 860, W + 900, H + 600), fp("#B9AE9C")); line(c, -900, 860, W + 900, 860, LW)
    for x in range(-900, W + 900, 180): line(c, x, 866, x - 160, H + 300, 3, "#9C917F")
    S.window(c, 760, 130, 1160, 480, time, frame="#F1EBDD", seed=5)
    for x0, quilt in ((40, "#D9775B"), (1370, "#5B86C9")):                       # bunk beds
        x1 = x0 + 510
        for y, q in ((330, quilt), (690, shade(quilt, 1.2))):
            rect(c, x0, y, x1, y + 44, "#E9E2D2", LW); rect(c, x0 + 130, y - 30, x1, y + 14, q, LW, r=14); rect(c, x0 + 16, y - 34, x0 + 120, y + 4, "#FFFFFF", LW * .8, r=14)
            rect(c, x0, y + 44, x1, y + 66, "#6E7B86", LW)
        for x in (x0, x1 - 22): rect(c, x, 230, x + 22, 920, "#6E7B86", LW)
    line(c, 590, 96, 1330, 96, 4)                                                # washing line
    for x, v in ((640, "#F2C14E"), (1190, "#5FA777")): poly(c, [(x, 98), (x + 90, 98), (x + 116, 140), (x + 88, 150), (x + 88, 226), (x + 2, 226), (x + 2, 150), (x - 26, 140)], v, LW * .8)
    return dict(floor=1010, ambient=S.AMBIENT["day"] if time == "day" else "#8C8FBE", lights=[("pool", 960, 600, 1100, .9)], bulbs=[])


def _tag(c, txt, x, y, u, colour):
    if u <= 0: return
    k = back(min(u / .3, 1), 1.5); size = fit_size(txt, 62, 460); w = text_w(txt, size) + 50
    c.save(); c.translate(x, y); c.scale(k, k); rect(c, -w / 2, -size * .8, w / 2, size * .56, "#FFFDF4", LW, r=16)
    rect(c, -w / 2, size * .36, w / 2, size * .56, colour, LW * .6, r=6); label(c, txt, 0, size * .18, size, INK, align="center", skew=0); c.restore()


def _strand(c, path, colour, w=20):
    c.drawPath(path, ink(w + 10)); c.drawPath(path, ink(w, colour)); c.drawPath(path, ink(w * .25, shade(colour, 1.35)))


class SoiDay(SH.Wide):
    kind = "soiday"; vig = .5

    def __init__(self, *a):
        a[0]["spec"].setdefault("set", "void"); super().__init__(*a); self.night = False; self.dark_ok = False
        self.born = {x.d["id"]: self.cue(x.d["at"]) if x.d.get("at") is not None else self.t0 - 9 for x in self.actors}
        self.moves = [(x, x.x, x.d["move"]["to"], self.cue(x.d["move"].get("at"))) for x in self.actors if x.d.get("move")]
        self.events += [("steps", m[3]) for m in self.moves]
        self.ropes = []
        for i, r in enumerate(self.spec.get("ropes", [])):
            for k in ("from", "to"):
                if r[k] not in self.born: raise SystemExit(f"cảnh {self.sh['k']}: sợi dây nối '{r[k]}' không có trong chars")
            self.ropes.append(dict(r, t=self.cue(r.get("at"), .2 + .2 * i), color=r.get("color", STRANDS[i % 3]), tf=self.cue(r["fray"]) if r.get("fray") is not None else None, tm=self.cue(r["mend"]) if r.get("mend") is not None else None)); self.events.append(("whoosh", self.ropes[-1]["t"]))

    def world(self, c, t):
        self.draw_bg(c)
        for x, x0, x1, tm in self.moves: f = ease(K(t, tm, 1.3)); x.x = lerp(x0, x1, f); x.walk = [x.x, x.x + .001] if 0 < f < 1 else None
        for r in self.ropes:
            u = ease_out(K(t, r["t"], .7))
            if u <= 0: continue
            a, b = self.actor(r["from"]), self.actor(r["to"]); y0, y1 = a.y - 205 * a.s + r.get("dy", 0), b.y - 205 * b.s + r.get("dy", 0); w = ease(K(t, r["tf"], 1.4)) if r["tf"] is not None else 1 - ease(K(t, r["tm"], 1.2)) if r["tm"] is not None else 0; sag = r.get("sag", 46) + 110 * w
            p = skia.Path()
            for i in range(31):
                f = u * i / 30; x = lerp(a.x, b.x, f); y = lerp(y0, y1, f) + sag * math.sin(math.pi * f) + 5 * math.sin(t * 2.4 + f * 7)
                (p.lineTo if i else p.moveTo)(x, y)
            _strand(c, p, r["color"], 20 - 13 * w)
            for i in range(9 if w > .15 else 0):               # loose fibres
                f = (i + .5) / 9
                if f > u: break
                x, y = lerp(a.x, b.x, f), lerp(y0, y1, f) + sag * math.sin(math.pi * f); d = (-1) ** i * 26 * w; line(c, x, y, x + 16, y + d, 5, r["color"])
        for a in sorted(self.actors, key=lambda a: a.y):
            k = K(t, self.born[a.d["id"]], .35)
            if k <= 0: continue
            c.save()
            if k < 1: s = back(k, 1.5); c.translate(a.x, a.y); c.scale(s, s); c.translate(-a.x, -a.y)
            a.draw(c, t); c.restore()
        for r in self.ropes:
            if r.get("label"): _tag(c, r["label"], (self.actor(r["from"]).x + self.actor(r["to"]).x) / 2, r.get("ly", 330), t - r["t"] - .25, r["color"])
        self.world_props(c, t)


BODY = ([(960, 185, 84)] + [(x, y, 62) for y in (345, 470, 595) for x in (892, 1028)]
        + [(960 + m * dx, y, 52) for m in (-1, 1) for dx, y in ((186, 330), (262, 420), (322, 520))]
        + [(960 + m * dx, y, 58) for m in (-1, 1) for dx, y in ((76, 720), (92, 838), (104, 956))])


class TeBao(SH.Shot):
    kind = "tebao"; vig = .5

    def __init__(self, *a):
        super().__init__(*a); self.setname = "void"; self.night = False; self.dark_ok = False; sp_ = self.spec
        self.mode = sp_.get("mode", "cell")
        if self.mode not in ("cell", "body"): raise SystemExit(f"cảnh {self.sh['k']}: mode '{self.mode}' phải là cell hoặc body")
        self.at = self.cue(sp_.get("at"), .03); self.warp = self.cue(sp_["warp"]) if sp_.get("warp") is not None else None
        chars = sp_.get("chars", []); n = len(chars)
        for i, d in enumerate(chars): self.actors.append(SH.Actor(self, d, 960 + (i - (n - 1) / 2) * (140 if n < 5 else 500 / n), 770, .56, 0))
        self.events.append(("whoosh", self.at))
        if self.warp: self.events.append(("sting", self.warp))

    def build_bg(self, c): self.info = S.SETS["void"](c, {"color": self.spec.get("color", "#DDEBE4"), "floor": False})
    def light_on(self): return False
    def default_zoom(self): return 1.06
    def label_x(self): return 960

    def world(self, c, t):
        self.draw_bg(c); (self._body if self.mode == "body" else self._cell)(c, t); self.world_props(c, t)

    def _cell(self, c, t):
        cx, cy, R = 960, 590, 330; drawn = self.spec.get("ready", False); w = ease(K(t, self.warp, 1.6)) if self.warp else 0
        u = 1 if drawn else ease(K(t, self.at, 1.7)); fill = K(t, self.at + 1.2, .5) if not drawn else 1

        def radius(a, k): return R + (15 + 6 * w) * math.sin(7 * a + k * 2.094 + t * .5) + w * (32 * math.sin(2 * a + t * 1.7) + 18 * math.sin(3 * a - t * 2.1))
        if fill > 0:
            p = skia.Path()
            for i in range(121): a = i * math.tau / 120; (p.lineTo if i else p.moveTo)(cx + radius(a, 0) * math.cos(a), cy + radius(a, 0) * math.sin(a))
            p.close(); c.drawPath(p, fp("#FFF3D6", 235 * fill))
        n = max(2, int(150 * u))
        for k, v in enumerate(STRANDS):
            p = skia.Path()
            for i in range(n + 1):
                a = -math.pi / 2 + k * 2.094 * (1 - u) + i * math.tau * u / n; r = radius(a, k); (p.lineTo if i else p.moveTo)(cx + r * math.cos(a), cy + r * math.sin(a))
            _strand(c, p, v, 15)
        for x in self.actors:
            if fill <= 0: break
            s = back(fill, 1.4); c.save(); c.translate(x.x, x.y); c.scale(s, s); c.translate(-x.x, -x.y); x.draw(c, t); c.restore()

    def _body(self, c, t):
        for i, (x, y, r) in enumerate(BODY):
            k = back(K(t, self.at + i * .055, .35), 1.6)
            if k <= 0: continue
            pulse = 1 + .035 * math.sin(t * 5 - y / 130); r = r * k * pulse
            for j, v in enumerate(STRANDS): c.drawCircle(x, y, r + 5 - j * 6, ink(12 if not j else 7, INK if not j else v))
            circ(c, x, y, r - 8, "#FFF3D6", 7, STRANDS[2]); draw_prop(c, "house", x, y + 3, r / 290, t)


class Cau(SH.Shot):
    kind = "cau"; vig = .5
    X0, X1, Y = 660, 1260, 760

    def __init__(self, *a):
        super().__init__(*a); self.time = self.spec.get("time", "day"); self.night = False; self.dark_ok = False
        self.lay = self.cue(self.spec.get("bridge"), .35); self.go = self.cue(self.spec.get("go"), .5); self.events += [("whoosh", self.lay), ("steps", self.go)]
        walkers = self.spec.get("chars") or [{"id": self.spec["who"]}]
        self.actors = [SH.Actor(self, {"emotion": "smile", "face": .7, **d, "s": .62 * d.get("s", 1)}, 500 - i * 125, self.Y, .62, .7) for i, d in enumerate(walkers)]

    def light_on(self): return False
    def default_zoom(self): return 1.05

    def build_bg(self, c):
        c.drawRect(skia.Rect(-900, -600, W + 900, H + 600), fp("#BFE3EE")); circ(c, 960, 210, 74, "#FFE27A", LW)
        for x, y in ((420, 170), (1500, 130)):
            for dx, r in ((-60, 36), (0, 52), (62, 38)): c.drawCircle(x + dx, y, r, fp("#FFFFFF"))
        c.drawRect(skia.Rect(-900, 960, W + 900, H + 600), fp("#6FB1D6"))
        for k in range(-6, 26): line(c, k * 90, 1000 + (k % 3) * 22, k * 90 + 46, 1000 + (k % 3) * 22, 4, "#DDF1FA")
        for i, (x, h) in enumerate(((1330, 330), (1450, 470), (1590, 390), (1720, 520))):       # society
            rect(c, x, self.Y - h, x + 118, self.Y, ("#E8D6B0", "#C9D8E8", "#E9B9A0", "#CFE0C4")[i], LW)
            for yy in range(self.Y - h + 30, self.Y - 60, 62):
                for xx in (x + 18, x + 68): rect(c, xx, yy, xx + 32, yy + 34, "#7FA8C4", LW * .5)
        poly(c, [(-900, self.Y), (self.X0, self.Y), (self.X0 - 40, H + 600), (-900, H + 600)], "#8DB65C", LW); poly(c, [(self.X1, self.Y), (W + 900, self.Y), (W + 900, H + 600), (self.X1 + 40, H + 600)], "#B9B2A4", LW)
        c.drawCircle(280, 560, 330, fp("#FFD98A", 90, blur=40)); self.info = {}

    def world(self, c, t):
        self.draw_bg(c); draw_prop(c, "house", 270, 590, 1.13, t); u = ease_out(K(t, self.lay, .8)); y = self.Y
        if u > 0:
            x1 = lerp(self.X0, self.X1, u); arch = skia.Path(); arch.moveTo(self.X0, y + 150); arch.quadTo((self.X0 + self.X1) / 2, y - 30, self.X1, y + 150)
            c.save(); c.clipRect(skia.Rect(self.X0 - 60, 0, x1, H + 200)); c.drawPath(arch, ink(34)); c.drawPath(arch, ink(22, "#B5793F"))
            rect(c, self.X0 - 20, y - 4, self.X1 + 20, y + 34, "#C98A52", LW)
            for x in range(self.X0 + 20, self.X1, 80): line(c, x, y - 78, x, y, 14); line(c, x, y - 78, x, y, 7, "#B5793F")
            for k, v in enumerate(STRANDS): line(c, self.X0 - 10, y - 78 + k * 15, self.X1 + 10, y - 78 + k * 15, 13); line(c, self.X0 - 10, y - 78 + k * 15, self.X1 + 10, y - 78 + k * 15, 8, v)
            c.restore()
        f = K(t, self.go, max(.8, self.t1 - self.go - .3)); end = self.spec.get("to", 1300)
        for i, a in enumerate(self.actors):
            a.x = lerp(500, end, f) - i * 125
            a.walk = [a.x, a.x + .001] if 0 < f < 1 else None      # the engine only animates the legs while `walk` is set
            a.draw(c, t)


class CoLai(SH.Shot):
    kind = "colai"; vig = .5; FLOOR = 930

    def __init__(self, *a):
        super().__init__(*a); self.setname = "void"; self.night = False; self.dark_ok = False; self.at = self.cue(self.spec.get("shrink"), .4)
        chars = self.spec.get("chars", []); n = len(chars)
        for i, d in enumerate(chars): self.actors.append(SH.Actor(self, {**d, "s": .74 * d.get("s", 1)}, d.get("x", 960 + (i - (n - 1) / 2) * 165), self.FLOOR, .74, 0))
        self.home = [a.x for a in self.actors]; self.events.append(("whoosh", self.at))

    def light_on(self): return False
    def default_zoom(self): return 1.04
    def label_x(self): return 960

    def build_bg(self, c):
        c.drawRect(skia.Rect(-900, -600, W + 900, H + 600), fp("#BFE3EE")); circ(c, 1690, 200, 70, "#FFE27A", LW)
        for x, y in ((250, 210), (1400, 130)):
            for dx, r in ((-60, 36), (0, 52), (62, 38)): c.drawCircle(x + dx, y, r, fp("#FFFFFF"))
        c.drawRect(skia.Rect(-900, self.FLOOR - 20, W + 900, H + 600), fp("#8DB65C")); line(c, -900, self.FLOOR - 20, W + 900, self.FLOOR - 20, LW); self.info = {}

    def _house(self, c, u):
        old = u < .5; hw = lerp(760, 400, u); top = lerp(500, 540, u); f = self.FLOOR; peak = top - lerp(215, 150, u); eave = 70
        rect(c, 960 - hw, top, 960 + hw, f + 14, "#E3C58F" if old else "#F4EBDA", LW)
        if old:
            for m in (-1, 1): rect(c, 960 + m * (hw - 24) - 20, top, 960 + m * (hw - 24) + 20, f + 14, "#7A4C2A", LW)
        else:
            rect(c, 960 - hw + 40, top + 50, 960 - hw + 190, top + 170, "#BFE3EE", LW); line(c, 960 - hw + 115, top + 50, 960 - hw + 115, top + 170, LW * .7)
        roof = [(960 - hw - eave, top + 26), (960 - hw * .62, peak), (960 + hw * .62, peak), (960 + hw + eave, top + 26)]
        poly(c, roof, "#C9A24E" if old else "#C2563A", LW); q = skia.Path(); q.addPoly([skia.Point(*v) for v in roof], True); c.save(); c.clipPath(q, doAntiAlias=True)
        if old:
            for x in range(int(960 - hw - eave), int(960 + hw + eave), 30): line(c, x, peak, x - 22, top + 26, 3, "#94762F")
        else:
            for y in range(int(peak) + 34, int(top) + 26, 34): line(c, 960 - hw - eave, y, 960 + hw + eave, y, 4, "#8F3A28")
        c.restore(); c.drawPath(q, ink(LW)); rect(c, 960 - hw, f, 960 + hw, f + 24, "#A87B4C" if old else "#D9D2C4", LW)

    def world(self, c, t):
        self.draw_bg(c); u = ease(K(t, self.at, 1.1)); self._house(c, u)
        for a, x0 in zip(self.actors, self.home):
            k = 1.0
            if a.d.get("go"): k = 1 - ease(K(t, self.at, .6))
            else: a.x = lerp(x0, a.d.get("to", x0), u)
            if k <= 0: continue
            c.save(); c.translate(a.x, a.y); c.scale(k, k); c.translate(-a.x, -a.y); a.draw(c, t); c.restore()
        self.world_props(c, t)


class Nguoi(SH.Shot):
    kind = "nguoi"; vig = .5

    def __init__(self, *a):
        super().__init__(*a); self.setname = "void"; self.night = False; self.dark_ok = False; self.count = float(self.spec.get("count", 1)); chars = self.spec.get("chars", [])
        need = math.ceil(self.count)
        if len(chars) != need: raise SystemExit(f"cảnh {self.sh['k']}: count {self.count} cần đúng {need} nhân vật trong chars, đang có {len(chars)}")
        self.at = self.cue(self.spec.get("at"), .3); self.num = self.cue(self.spec.get("num_at", self.spec.get("at")), .5); gap = min(270, 1040 / need)
        self.actors = [SH.Actor(self, {**d, "s": .95 * d.get("s", 1)}, 860 + i * gap, 900, .95, 0) for i, d in enumerate(chars)]
        self.events += [("pop", self.at + .22 * i) for i in range(need)] + [("ding", self.num)]

    def build_bg(self, c): self.info = S.SETS["void"](c, {"color": self.spec.get("color", "#DDEBE4"), "floor": False})
    def light_on(self): return False
    def label_x(self): return 960

    def world(self, c, t):
        self.draw_bg(c)
        for i, a in enumerate(self.actors):
            k = back(K(t, self.at + .22 * i, .35), 1.5); part = min(1, self.count - i)
            if k <= 0: continue
            c.save(); c.translate(a.x, a.y); c.scale(k, k); c.translate(-a.x, -a.y)
            if part < 1:                                   # the missing part stays as a pale ghost
                edge = a.x - 130 + 260 * part
                c.save(); c.clipRect(skia.Rect(edge, -200, a.x + 400, H + 200)); c.saveLayerAlpha(None, 60); a.draw(c, t); c.restore(); c.restore()
                c.save(); c.clipRect(skia.Rect(a.x - 400, -200, edge, H + 200)); a.draw(c, t); c.restore()
                for y in range(int(a.y - 480 * a.s), int(a.y), 34): line(c, edge, y, edge, y + 18, 6, "#D8434E")
            else: a.draw(c, t)
            c.restore()
        k = back(K(t, self.num, .4), 1.5)
        if k > 0:
            c.save(); c.translate(400, 560); c.scale(k, k); label(c, self.spec["text"], 0, 60, 330, "#D8434E", align="center", skew=0, stroke=18)
            if self.spec.get("unit"): label(c, self.spec["unit"], 0, 190, 84, INK, align="center", skew=0)
            c.restore()
        if self.spec.get("source"): label(c, self.spec["source"], 960, 1000, 38, INK, align="center", skew=0, alpha=K(t, self.num, .3))
        self.world_props(c, t)


class Cay(SH.Shot):
    kind = "cay"; vig = .5; G = 640

    def __init__(self, *a):
        super().__init__(*a); self.setname = "void"; self.night = False; self.dark_ok = False
        self.ro = self.cue(self.spec.get("roots"), .05); self.cr = self.cue(self.spec.get("crown"), .4); self.events += [("whoosh", self.ro), ("whoosh", self.cr)]
        for d in self.spec.get("chars", []): self.actors.append(SH.Actor(self, {**d, "s": .6 * d.get("s", 1)}, d["x"], self.G + 6, .6, .3 if d["x"] < 960 else -.3))

    def light_on(self): return False
    def default_zoom(self): return 1.04
    def label_x(self): return 960

    def build_bg(self, c):
        c.drawRect(skia.Rect(-900, -600, W + 900, H + 600), fp("#CDE9F0")); circ(c, 1640, 180, 70, "#FFE27A", LW)
        c.drawRect(skia.Rect(-900, self.G, W + 900, H + 600), fp("#8A5F3D")); rect(c, -900, self.G - 18, W + 900, self.G + 22, "#8DB65C", LW); self.info = {}
        for i in range(60): c.drawCircle((i * 377) % 1900, self.G + 60 + (i * 191) % 380, 5 + i % 4 * 2, fp("#74492B"))

    def world(self, c, t):
        self.draw_bg(c); g = self.G; u = ease_out(K(t, self.ro, 1.3)); v = K(t, self.cr, 1.1)
        for i, (dx, dy) in enumerate(((-560, 130), (-400, 250), (-190, 300), (30, 320), (230, 290), (430, 240), (570, 120))):
            p = skia.Path(); p.moveTo(960 + dx * .06, g - 10)
            for k in range(1, 21): f = u * k / 20; p.lineTo(960 + dx * (.06 + .94 * f ** 1.2), g - 10 + dy * f + 14 * math.sin(f * 9 + i))
            if u > 0: _strand(c, p, STRANDS[i % 3], 22)
        poly(c, [(890, g + 6), (925, 380), (995, 380), (1030, g + 6)], "#8A5532", LW)
        if v > 0:
            for i, (dx, dy, r) in enumerate(((-190, 20, 120), (190, 20, 120), (-95, -80, 130), (100, -85, 130), (0, 0, 150))):
                k = back(min(1, max(0, v * 1.8 - i * .16)), 1.4); circ(c, 960 + dx + 5 * math.sin(t * 1.3 + i), 320 + dy, r * k, ("#5C9A44", "#6BAA48")[i % 2], LW)
        else: line(c, 960, 390, 900, 320, 16, "#8A5532"); line(c, 960, 390, 1030, 310, 16, "#8A5532")
        for a in self.actors: a.draw(c, t)
        self.world_props(c, t)


class The(SH.Shot):
    kind = "the"; vig = .5

    def __init__(self, *a):
        super().__init__(*a); self.setname = "void"; self.night = False; self.dark_ok = False; cs = self.spec.get("cards", []); n = max(1, len(cs))
        self.cards = [dict(d, t=self.cue(d.get("at"), .1 + .15 * i), x=960 + (i - (n - 1) / 2) * min(430, 1640 / n)) for i, d in enumerate(cs)]
        for d in self.cards:
            if d.get("icon") and d["icon"] not in ICONS: raise SystemExit(f"cảnh {self.sh['k']}: icon lạ '{d['icon']}'. Có: {', '.join(sorted(ICONS))}")
            self.events.append(("pop", d["t"]))

    def build_bg(self, c): self.info = S.SETS["void"](c, {"color": self.spec.get("color", "#F3E6C8"), "floor": False})
    def light_on(self): return False
    def label_x(self): return 960

    def world(self, c, t):
        self.draw_bg(c)
        for i, d in enumerate(self.cards):
            k = back(K(t, d["t"], .35), 1.5)
            if k <= 0: continue
            v = d.get("color", ("#D8434E", "#F2B134", "#3FA66B", "#4F86C6")[i % 4]); c.save(); c.translate(d["x"], 620); c.rotate((-3, 2, -2, 3)[i % 4]); c.scale(k, k)
            rect(c, -180, -240, 180, 240, "#FFFDF4", LW, r=26); rect(c, -180, 130, 180, 240, v, LW, r=22)
            if d.get("icon"): draw_prop(c, d["icon"], 0, -40, .72, t); label(c, str(d.get("n", i + 1)), -140, -168, 74, v, skew=0, stroke=8)
            else: label(c, str(d.get("n", i + 1)), 0, 50, 260, v, align="center", skew=0, stroke=14)
            if d.get("title"): label(c, d["title"], 0, 205, fit_size(d["title"], 56, 320), "#FFFFFF", align="center", skew=0, stroke=8)
            if d.get("sub"): label(c, d["sub"], 0, 312, fit_size(d["sub"], 50, 400), INK, align="center", skew=0)
            c.restore()
        self.world_props(c, t)


# ---------------------------------------------------------------- extra icons (centred, ~300 px)
def ic_noi(c, t, o):
    """Hanging rattan cradle with a sleeping baby."""
    a = 5 * math.sin(t * 1.8); line(c, -150, -190, 150, -190, 16); line(c, -150, -190, 150, -190, 9, "#8A5532")
    c.save(); c.translate(0, -190); c.rotate(a); line(c, 0, 0, -150, 210, 5); line(c, 0, 0, 150, 210, 5)
    circ(c, -66, 190, 48, "#EBC79C", LW * .8)
    for m in (-1, 1): line(c, -66 + m * 18 - 7, 192, -66 + m * 18 + 7, 192, 5)
    p = skia.Path(); p.moveTo(-10, 214); p.cubicTo(0, 140, 110, 140, 128, 214); p.close(); shape(c, p, "#F2A65A", LW * .8)
    p = skia.Path(); p.moveTo(-160, 204); p.cubicTo(-140, 330, 140, 330, 160, 204); p.close(); shape(c, p, "#C9A24E", LW)
    c.save(); c.clipPath(p, doAntiAlias=True)
    for k in range(-9, 10): line(c, k * 24 - 60, 200, k * 24 + 60, 330, 3, "#94762F"); line(c, k * 24 + 60, 200, k * 24 - 60, 330, 3, "#94762F")
    c.restore(); c.drawPath(p, ink(LW)); c.restore()


def ic_gao(c, t, o):
    """Sheaf of rice next to a sack of rice."""
    for k in range(-4, 5):
        p = skia.Path(); p.moveTo(-90, 150); p.quadTo(-90 + k * 12, 0, -90 + k * 30, -130 + abs(k) * 12); c.drawPath(p, ink(7, "#B98A2E"))
        for j in range(4): oval(c, -90 + k * (30 - j * 3) - 8, -140 + abs(k) * 12 + j * 26, -90 + k * (30 - j * 3) + 8, -112 + abs(k) * 12 + j * 26, "#F2C14E", 3)
    rect(c, -122, 30, -58, 54, "#C8242C", LW * .7, r=6)
    p = skia.Path(); p.moveTo(20, -10); p.cubicTo(-20, 60, -10, 160, 30, 160); p.lineTo(170, 160); p.cubicTo(210, 160, 210, 60, 176, -10); p.close(); shape(c, p, "#E3CFA0", LW)
    oval(c, 14, -40, 182, 14, "#FFFFFF", LW); label(c, "GẠO", 98, 108, 54, "#6A4428", align="center", skew=0)


def ic_bat(c, t, o):
    """Clean bowl with foam and a sparkle."""
    p = skia.Path(); p.moveTo(-150, -40); p.cubicTo(-136, 90, -70, 130, 0, 130); p.cubicTo(70, 130, 136, 90, 150, -40); p.close(); shape(c, p, "#F7F4EA", LW)
    c.save(); c.clipPath(p, doAntiAlias=True); c.drawRect(skia.Rect(-170, -8, 170, 18), fp("#C8242C")); c.restore(); c.drawPath(p, ink(LW)); oval(c, -150, -66, 150, -14, "#E3DECF", LW * .8)
    for x, y, r in ((-120, 84, 34), (-84, 120, 26), (96, 104, 32), (132, 70, 22)): circ(c, x, y, r, "#FFFFFF", 4, "#9DB7C4")
    k = 1 + .2 * math.sin(t * 5); c.save(); c.translate(120, -120); c.scale(k, k); poly(c, [(0, -44), (10, -10), (44, 0), (10, 10), (0, 44), (-10, 10), (-44, 0), (-10, -10)], "#FFE27A", LW * .6); c.restore()


def ic_can(c, t, o):
    """Balance scale in equilibrium with a man and a woman sign."""
    a = 3 * math.sin(t * 1.6); line(c, 0, -150, 0, 140, 22); line(c, 0, -150, 0, 140, 12, "#C9A24E"); rect(c, -90, 132, 90, 160, "#C9A24E", LW, r=8)
    c.save(); c.translate(0, -140); c.rotate(a); line(c, -150, 0, 150, 0, 20); line(c, -150, 0, 150, 0, 11, "#C9A24E"); c.restore()
    for m, v in ((-1, "#4F86C6"), (1, "#D9738A")):
        x = m * 150; y = -140 + m * 150 * math.sin(math.radians(a)); line(c, x, y, x - 60, y + 150, 5); line(c, x, y, x + 60, y + 150, 5)
        circ(c, x, y + 92, 26, "#EBC79C", LW * .7); p = skia.Path(); p.moveTo(x - 36, y + 152); p.quadTo(x, y + 90, x + 36, y + 152); p.close(); shape(c, p, v, LW * .7)
        p = skia.Path(); p.moveTo(x - 76, y + 150); p.quadTo(x, y + 210, x + 76, y + 150); p.close(); shape(c, p, "#F2C14E", LW)
    circ(c, 0, -146, 16, "#F2C14E", LW * .7)


def ic_nhan(c, t, o):
    """Two linked wedding rings."""
    for x in (-62, 62): c.drawCircle(x, 0, 96, ink(34)); c.drawCircle(x, 0, 96, ink(20, "#F2C14E"))
    c.save(); c.clipRect(skia.Rect(-60, -100, 60, 0)); c.drawCircle(-62, 0, 96, ink(34)); c.drawCircle(-62, 0, 96, ink(20, "#F2C14E")); c.restore()
    poly(c, [(62, -84), (30, -126), (44, -150), (80, -150), (94, -126)], "#BFE3EE", LW * .8)


def ic_luat(c, t, o):
    """Closed law book, title given by `lines`."""
    rect(c, -150, -190, 162, 190, "#F4EFE2", LW, r=8); rect(c, -162, -200, 146, 182, "#B8272F", LW, r=10); line(c, -128, -198, -128, 180, 5, "#8C1A22")
    rect(c, -106, -170, 124, 152, "#B8272F", 4, r=6); ls = o.get("lines", ["LUẬT"]); z = min(fit_size(s, 54, 200) for s in ls)
    for i, s in enumerate(ls): label(c, s, 9, -10 + (i - (len(ls) - 1) / 2) * 62, z, "#FFE27A", align="center", skew=0)


ICONS.update(bat=ic_bat, noi=ic_noi, gao=ic_gao, can=ic_can, nhan=ic_nhan, luat=ic_luat)
SETS = {"phongtro": set_phongtro}
KINDS = dict(soiday=SoiDay, tebao=TeBao, cau=Cau, colai=CoLai, nguoi=Nguoi, cay=Cay, the=The)
