"""Family meal scenes: a modern dining room, an old village house, and people sitting at the meal.

Shot kind `mamcom`:
  style   nay (default) | xua
  chars   [{id, x, phone, ...}]   phone: true = holding a phone, or {"down": cue} = puts it on the table at that cue
  bowls   x positions of the rice bowls (default: one per person plus the empty seat)
  empty   x of the empty seat (chair and a waiting bowl)
  ghost   {"who": cast id, "at": cue}   pale figure of the absent person on the empty chair
  apart   {"at": cue, "to": [x, ...]}   chars slide away from each other with their chairs and bowls
  call    {"who": cast id, "at": cue}   phone leaning on the empty seat's bowl with that person on screen;
          `answer: cue` = it rings until that cue, `ready: true` = it already stands there.   phone {"down": cue, "gone": true} = the phone leaves the hand

Shot kind `ruabat`: `who` washes a pile of `stack` bowls (style nay | xua); from cue `at` the pile moves to the clean side.
"""
from __future__ import annotations
import math
import random
import skia
from engine import sets as S, shots as SH
from engine.kit import (H, INK, K, LW, W, C, back, circ, ease, fp, ink, lerp, line, linear, oval, poly,
                        rect, shade, shape, sp)

BACK = {"nay": 812, "xua": 830}                    # y of the far edge of the table
SEAT_Y, SEAT_S = 1046, 1.15


# ---------------------------------------------------------------- rooms
def set_phongan(c, o):
    """Modern dining room."""
    time = o.get("time", "night"); wall = "#7FA38F"
    c.drawRect(skia.Rect(-900, -600, W + 900, 840), fp(wall))
    for x in range(-900, W + 900, 96): c.drawRect(skia.Rect(x, -600, x + 40, 840), fp(shade(wall, .95)))
    c.drawRect(skia.Rect(-900, 640, W + 900, 840), fp("#E9E0CC")); line(c, -900, 640, W + 900, 640, LW)
    for x in range(-900, W + 900, 130): line(c, x, 646, x, 840, 3, "#CDBFA2")
    c.drawRect(skia.Rect(-900, 840, W + 900, H + 600), fp("#A9744A")); line(c, -900, 840, W + 900, 840, LW)
    for k in range(-12, 40): line(c, k * 150, 840, k * 150 - 300, H + 300, 3, "#8E5E3A")
    S.window(c, 700, 90, 1220, 470, time, frame="#F1EBDD", seed=11, curtains="#C98B4E")
    circ(c, 1390, 210, 66, "#F4EFE2", LW); line(c, 1390, 210, 1390, 166, LW * .7); line(c, 1390, 210, 1374, 238, LW); circ(c, 1390, 210, 5, INK, 1); S.frame_pic(c, 450, 150, 150, 190)
    rect(c, 1640, 150, 1900, 900, "#DCE3E6", LW, r=18); line(c, 1640, 430, 1900, 430, LW); line(c, 1672, 250, 1672, 390, 12); line(c, 1672, 470, 1672, 640, 12)
    rect(c, 1770, 200, 1840, 262, "#F2D46B", LW * .5); rect(c, 1730, 300, 1800, 356, "#E98B73", LW * .5)
    rect(c, 40, 470, 380, 900, "#8B5E3C", LW); line(c, 210, 480, 210, 890, LW * .7); circ(c, 190, 680, 8, "#D9B25A", 3); circ(c, 230, 680, 8, "#D9B25A", 3)
    S.plant(c, 130, 470, .55)
    line(c, 960, -600, 960, 60, 7); p = skia.Path(); p.moveTo(830, 128); p.quadTo(850, 44, 960, 40); p.quadTo(1070, 44, 1090, 128); p.close(); shape(c, p, "#C2563A", LW)
    oval(c, 905, 112, 1015, 152, "#FFF1C4", LW * .6)
    amb = {"night": "#8C8FBE", "dusk": S.AMBIENT["dusk"], "day": S.AMBIENT["day"]}[time]
    return dict(floor=1010, ambient=amb, lights=[("pool", 960, 620, 1050, .95)], bulbs=[(960, 132, 330, "#FFD98A", 70)] if time != "day" else [])


def set_nhaxua(c, o):
    """Inside an old northern village house: earth wall, wooden columns, bamboo lattice window."""
    time = o.get("time", "day"); wall = "#D3B27C"
    c.drawRect(skia.Rect(-900, -600, W + 900, 850), fp(wall)); r = random.Random(6)
    for _ in range(90):
        x, y = r.uniform(-500, W + 500), r.uniform(120, 820); line(c, x, y, x + r.uniform(14, 46), y + r.uniform(-6, 6), 3, shade(wall, .87))
    c.drawRect(skia.Rect(-900, 850, W + 900, H + 600), fp("#A87B4C")); line(c, -900, 850, W + 900, 850, LW)
    c.drawRect(skia.Rect(-900, -600, W + 900, 90), fp("#8F6B34"))
    for x in range(-900, W + 900, 34): line(c, x, -600, x - 26, 90, 3, "#6F5126")
    rect(c, -900, 78, W + 900, 122, "#6B4326")
    sky = {"day": "#BFE3EE", "dusk": "#F2B27A", "night": "#27336E"}[time]
    for x0, x1 in ((330, 690), (1230, 1590)):
        rect(c, x0, 220, x1, 560, sky, LW); c.save(); c.clipRect(skia.Rect(x0, 220, x1, 560))
        c.drawRect(skia.Rect(x0, 470, x1, 560), fp("#8DB65C")); oval(c, x0 + 40, 380, x0 + 210, 520, "#5C8C40", 4); c.restore()
        for x in range(x0 + 45, x1, 45): line(c, x, 220, x, 560, 11); line(c, x, 220, x, 560, 6, "#C9A24E")
        rect(c, x0 - 12, 208, x1 + 12, 228, "#6B4326", LW * .7); rect(c, x0 - 12, 552, x1 + 12, 574, "#6B4326", LW * .7)
    for x in (120, 960, 1800): rect(c, x - 32, 100, x + 32, 872, "#7A4C2A", LW); line(c, x - 10, 130, x - 10, 850, 3, "#5E3920")
    for x, w in ((210, 88), (1700, 78)):                 # grain jars
        p = skia.Path(); p.moveTo(x - w * .5, 660); p.cubicTo(x - w * 1.1, 720, x - w, 860, x - w * .55, 890); p.lineTo(x + w * .55, 890); p.cubicTo(x + w, 860, x + w * 1.1, 720, x + w * .5, 660); p.close(); shape(c, p, "#7C4A34", LW)
        oval(c, x - w * .55, 644, x + w * .55, 676, "#5C3425", LW * .7)
    amb = {"night": "#7E7FB4", "dusk": S.AMBIENT["dusk"], "day": S.AMBIENT["day"]}[time]
    return dict(floor=1010, ambient=amb, lights=[("pool", 960, 640, 1100, .9)], bulbs=[])


ROOMS = {"nay": set_phongan, "xua": set_nhaxua}


# ---------------------------------------------------------------- things on the table
def _chair(c, x, colour="#8A5532"):
    for m in (-1, 1): rect(c, x + m * 84 - 13, 590, x + m * 84 + 13, 1000, colour, LW * .8, r=8)
    for y in (600, 668, 736): rect(c, x - 84, y, x + 84, y + 28, shade(colour, 1.14), LW * .8, r=8)


def _bowl(c, x, y, s=1.0, rice=True, colour="#F7F4EA", rim="#3F6FA8", sticks=True):
    c.save(); c.translate(x, y); c.scale(s, s); c.drawOval(skia.Rect(-62, 26, 62, 50), fp((0, 0, 0), 60, blur=6))
    if rice:
        p = skia.Path(); p.moveTo(-46, -14); p.cubicTo(-34, -52, 34, -52, 46, -14); p.close(); shape(c, p, "#FFFFFF", LW * .7)
        for dx, dy in ((-18, -26), (4, -34), (22, -24)): line(c, dx, dy, dx + 8, dy + 3, 3, "#D8D4C6")
    p = skia.Path(); p.moveTo(-58, -16); p.cubicTo(-52, 26, -30, 40, 0, 40); p.cubicTo(30, 40, 52, 26, 58, -16); p.close(); shape(c, p, colour, LW * .8)
    c.save(); c.clipPath(p, doAntiAlias=True); c.drawRect(skia.Rect(-70, -6, 70, 4), fp(rim)); c.restore(); c.drawPath(p, ink(LW * .8))
    if not rice: oval(c, -58, -26, 58, -4, shade(colour, .84), LW * .7)
    if sticks:
        for k in (0, 11): line(c, 76 + k, 36, 104 + k, -34, 9); line(c, 76 + k, 36, 104 + k, -34, 4.5, "#B5793F")
    c.restore()


def _plate(c, x, y, food):
    oval(c, x - 92, y - 26, x + 92, y + 28, "#F7F4EA", LW * .8); oval(c, x - 66, y - 18, x + 66, y + 16, "#E3DECF", LW * .4)
    if food == "rau":
        for k in range(9): oval(c, x - 62 + k * 13, y - 30 + (k % 3) * 9, x - 32 + k * 13, y - 10 + (k % 3) * 9, ["#4E8C3A", "#6BAA48", "#3E7A35"][k % 3], 4)
    elif food == "ca":
        p = skia.Path(); p.moveTo(x - 62, y - 6); p.cubicTo(x - 30, y - 36, x + 24, y - 32, x + 40, y - 8); p.lineTo(x + 68, y - 28); p.lineTo(x + 66, y + 12); p.lineTo(x + 40, y - 2); p.cubicTo(x + 20, y + 18, x - 34, y + 16, x - 62, y - 6); p.close()
        shape(c, p, "#C98545", LW * .7); c.drawCircle(x - 42, y - 9, 4, fp(INK))
        for k in range(3): line(c, x - 18 + k * 18, y - 20, x - 22 + k * 18, y + 6, 3.5)
    else:                                                # trứng rán
        oval(c, x - 58, y - 26, x + 58, y + 10, "#FFFDF4", 4); circ(c, x - 18, y - 10, 13, "#F2B632", 4); circ(c, x + 22, y - 12, 13, "#F2B632", 4)


def _soup(c, x, y):
    p = skia.Path(); p.moveTo(x - 92, y - 18); p.cubicTo(x - 80, y + 40, x + 80, y + 40, x + 92, y - 18); p.close(); shape(c, p, "#D9E3EA", LW * .8)
    oval(c, x - 92, y - 38, x + 92, y + 2, "#D7A24A", LW * .8)
    for dx in (-44, -8, 34): oval(c, x + dx - 15, y - 26, x + dx + 15, y - 12, "#5C9A44", 3)


def _table(c, style):
    y = BACK[style]
    if style == "nay":
        for x in (170, 1690): rect(c, x, y + 120, x + 60, H + 200, "#7A4A2A", LW)
        poly(c, [(70, y), (1850, y), (1930, y + 150), (-10, y + 150)], "#C98A52", LW)
        for k in range(1, 5): line(c, 70 - k * 16, y + k * 30, 1850 + k * 16, y + k * 30, 3, "#B27742")
        rect(c, -10, y + 150, 1930, y + 190, "#9C6238", LW)
        foods = ((470, "rau"), (1130, "ca"), (1450, "trung")); soup = 800
    else:                                                # wooden plank bed with a round tray
        rect(c, -60, y, 1980, y + 176, "#94603A", LW)
        for k in range(1, 5): line(c, -60, y + k * 36, 1980, y + k * 36, 3, "#7A4C2C")
        rect(c, -60, y + 176, 1980, y + 214, "#6B4326", LW)
        oval(c, 330, y + 4, 1590, y + 168, "#B9803F", LW); oval(c, 372, y + 16, 1548, y + 152, "#CF9A55", LW * .5)
        foods = ((640, "rau"), (1280, "ca")); soup = 960
    for x, f in foods: _plate(c, x, y + 100, f)
    _soup(c, soup, y + 104)


def _phone_back(c, x, y):
    rect(c, x - 27, y - 50, x + 27, y + 46, "#23252F", LW * .8, r=11); circ(c, x - 12, y - 34, 6, "#5B6072", 2.5)


def _phone_flat(c, x, y):
    c.save(); c.translate(x, y); c.skew(-.35, 0); rect(c, -46, -13, 46, 13, "#23252F", LW * .7, r=9); c.restore()


# ---------------------------------------------------------------- the shot
class MamCom(SH.Shot):
    kind = "mamcom"

    def __init__(self, *a):
        super().__init__(*a); sp_ = self.spec; self.style = sp_.get("style", "nay")
        if self.style not in ROOMS: raise SystemExit(f"cảnh {self.sh['k']}: style '{self.style}' phải là nay hoặc xua")
        self.empty = sp_.get("empty"); chars = sp_.get("chars", []); n = len(chars); self.phones = {}
        for i, d in enumerate(chars):
            d = dict(d); x = d.get("x", 960 + (i - (n - 1) / 2) * 320); ph = d.get("phone")
            if ph: d.setdefault("pose", "hold"); self.phones[d["id"]] = self.cue(ph["down"]) if isinstance(ph, dict) else None
            if isinstance(ph, dict): d["beats"] = list(d.get("beats", [])) + [{"at": ph["down"], "pose": "idle"}]
            s = d.get("s", 1.0) * SEAT_S; y = SEAT_Y - (SEAT_S - s) * 300; d["s"] = s
            self.actors.append(SH.Actor(self, d, x, d.get("y", y), s, .5 if x < 960 else -.5))
        self.bowls = sp_.get("bowls", [a.x for a in self.actors]); self.dark_ok = False
        ap = sp_.get("apart"); self.apart = dict(ap, t=self.cue(ap.get("at"), .4), x0=[a.x for a in self.actors]) if ap else None
        if ap and len(ap["to"]) != n: raise SystemExit(f"cảnh {self.sh['k']}: apart.to cần {n} giá trị x, đang có {len(ap['to'])}")
        if ap: self.events.append(("whoosh", self.apart["t"]))
        gh = sp_.get("ghost"); self.ghost = None
        if gh:
            if gh["who"] not in self.cast: raise SystemExit(f"cảnh {self.sh['k']}: không có nhân vật '{gh['who']}' trong cast")
            x = self.empty if self.empty is not None else 960
            self.ghost = (SH.Actor(self, dict(id=gh["who"], s=SEAT_S, face=0, emotion=gh.get("emotion", "smile")), x, SEAT_Y, SEAT_S, 0), self.cue(gh.get("at"), .4))
        call = sp_.get("call"); self.call = dict(call, t=self.cue(call.get("at"), .1)) if call else None
        if call and call.get("ready"): self.call["t"] = self.t0 - 9      # phone already standing there
        if call: self.call["ta"] = self.cue(call["answer"]) if call.get("answer") is not None else self.call["t"]
        if call and call["who"] not in self.cast: raise SystemExit(f"cảnh {self.sh['k']}: không có nhân vật '{call['who']}' trong cast")
        if self.call:
            self.caller = SH.Actor(self, dict(id=call["who"], x=0, s=1.12, face=0, emotion=call.get("emotion", "happy"), talk=call.get("talk")), 0, 0, 1.12, 0)
            self.events.append(("ding", self.call["t"]))

    def build_bg(self, c):
        o = dict(self.spec); o.setdefault("time", self.time); self.info = ROOMS[self.style](c, o)
        if self.style == "nay":
            for x in ([] if self.apart else [a.x for a in self.actors]) + ([self.empty] if self.empty is not None and not self.ghost else []): _chair(c, x)

    def extra_glow(self):
        return [(a.x, a.y - 330, 210, "#9CCBFF", 46) for a in self.actors if self.phones.get(a.d["id"], 0) is None] if self.night and not self.apart else []      # glow is baked in, so none for moving chars

    def world(self, c, t):
        self.draw_bg(c); y = BACK[self.style]
        if self.apart:
            u = ease(K(t, self.apart["t"], self.apart.get("dur", 1.8)))
            for a, x0, x1 in zip(self.actors, self.apart["x0"], self.apart["to"]): a.x = lerp(x0, x1, u); _chair(c, a.x)
        if self.ghost:                                      # the chair fades so its slats do not cross the face
            k = K(t, self.ghost[1], .7); c.saveLayerAlpha(None, int(255 - 205 * k)); _chair(c, self.ghost[0].x); c.restore()
            c.saveLayerAlpha(None, int(170 * k)); self.ghost[0].draw(c, t); c.restore()
        for a in self.actors: a.draw(c, t)
        _table(c, self.style)
        for x in [a.x for a in self.actors] if self.apart else self.bowls: _bowl(c, x, y + (42 if self.style == "nay" else 32), .92 if self.style == "nay" else .78)
        if self.empty is not None: _bowl(c, self.empty, y + 42, 1.0, rice=self.spec.get("empty_rice", False), rim="#C8242C")
        for a in self.actors:
            i = a.d["id"]
            if i in self.phones:
                off = self.phones[i]
                if off is None or t < off: _phone_back(c, a.x, a.y - 288)
                elif not a.d["phone"].get("gone"): _phone_flat(c, a.x - 104, y + 66)
        if self.call and t >= self.call["t"]: self._call(c, t)
        self.world_props(c, t)

    def _call(self, c, t):
        x = self.empty if self.empty is not None else 960; u = back(K(t, self.call["t"], .4), 1.4); bottom = BACK[self.style] + 34
        w, h = 236, 400; c.save(); c.translate(x, bottom); c.scale(u, u); c.rotate(-3)
        rect(c, -w / 2, -h, w / 2, 0, "#23252F", LW, r=28); scr = skia.RRect.MakeRectXY(skia.Rect(-w / 2 + 14, -h + 16, w / 2 - 14, -16), 18, 18)
        c.save(); c.clipRRect(scr, True); c.drawRect(skia.Rect(-w, -h, w, 0), sp(linear(0, -h, 0, 0, [C((255, 226, 176)), C((236, 160, 120))])))
        rect(c, -w / 2, -h + 60, -w / 2 + 74, -h + 170, "#BFE3EE", 4); self.caller.y = 268
        if t >= self.call["ta"]: self.caller.draw(c, t)
        else:                                                # ringing: a pulsing green call button
            c.drawRect(skia.Rect(-w, -h, w, 0), fp("#2B3350")); k = 1 + .14 * math.sin(t * 11)
            for i in range(2): u = (t * 1.3 + i * .5) % 1; c.drawCircle(0, -h / 2, 40 + 70 * u, ink(6, "#7FE0A0"))
            circ(c, 0, -h / 2, 40 * k, "#3FA66B", LW * .8); line(c, -16, -h / 2 + 10, 16, -h / 2 - 10, 15, "#FFFFFF")
        c.restore()
        c.drawRRect(scr, ink(LW * .7)); c.restore()
        _bowl(c, x, BACK[self.style] + 52, 1.0, rice=self.spec.get("empty_rice", False), rim="#C8242C")


class RuaBat(SH.Shot):
    kind = "ruabat"; TOP = 800

    def __init__(self, *a):
        super().__init__(*a); sp_ = self.spec; self.style = sp_.get("style", "nay"); self.dark_ok = False
        if self.style not in ROOMS: raise SystemExit(f"cảnh {self.sh['k']}: style '{self.style}' phải là nay hoặc xua")
        self.stack = int(sp_.get("stack", 5)); self.at = self.cue(sp_["at"]) if sp_.get("at") is not None else None
        for d in sp_.get("chars", []): self.actors.append(SH.Actor(self, d, d["x"], SEAT_Y, d.get("s", SEAT_S), .4 if d["x"] < 960 else -.4))
        self.actors.append(SH.Actor(self, dict(id=sp_["who"], pose="hold", s=SEAT_S * 1.06, face=sp_.get("face", 0), emotion=sp_.get("emotion", "calm"), beats=sp_.get("beats", [])), 960, SEAT_Y, SEAT_S * 1.06, 0))

    def build_bg(self, c): o = dict(self.spec); o.setdefault("time", self.time); self.info = ROOMS[self.style](c, o)

    def world(self, c, t):
        self.draw_bg(c); y = self.TOP; nay = self.style == "nay"
        for a in self.actors: a.draw(c, t)
        rect(c, -60, y, 1980, y + 40, "#E4E0D6" if nay else "#94603A", LW); rect(c, -60, y + 40, 1980, H + 300, "#6F9C94" if nay else "#7A4C2C", LW)
        for x in range(60, 1980, 380): rect(c, x, y + 74, x + 330, H + 200, "#7FB0A7" if nay else "#8A5835", LW * .7, r=10)
        done = 0 if self.at is None else min(self.stack, int(max(0, t - self.at) / self.spec.get("pace", .45)))
        for x, n in ((470, self.stack - done), (1450, done)):
            for i in range(n): _bowl(c, x + 7 * math.sin(i * 2.3 + x), y - 34 - i * 30, 1.05, rice=False, sticks=False, rim="#3F6FA8" if i % 3 else "#C8242C")
        p = skia.Path(); p.moveTo(730, y - 46); p.cubicTo(750, y + 70, 1170, y + 70, 1190, y - 46); p.close(); shape(c, p, "#C9D3D8" if nay else "#8E4F34", LW)
        oval(c, 730, y - 74, 1190, y - 18, "#9CD0E6", LW)
        for i in range(16):                                   # foam
            u = (t * .55 + i * .37) % 1; x = 790 + (i * 73) % 350; r = 15 + (i * 7) % 15; circ(c, x + 6 * math.sin(t * 2 + i), y - 46 - 16 * math.sin(math.pi * u) - (i % 3) * 9, r, "#FFFFFF", 3, "#9DB7C4")
        for i in range(5):
            u = (t * .35 + i * .21) % 1; c.drawCircle(800 + i * 82 + 14 * math.sin(t * 1.6 + i), y - 90 - 260 * u, 9 + i % 3 * 4, ink(4, "#DFF3FA"))
        a = self.actors[-1]; dx = 34 * math.sin(t * 7); _bowl(c, a.x + dx, a.y - 300, .95, rice=False, sticks=False)
        self.world_props(c, t)


def wrinkles(c, face, lw):
    """Light age lines, drawn in head space."""
    fx = face * 40
    for m in (-1, 1):
        ex = m * 30 + fx
        for k in (-1, 1): line(c, ex + m * 20, -6 + k * 3, ex + m * 31, -9 + k * 9, lw * .4)
        p = skia.Path(); p.moveTo(face * 34 + m * 28, 24); p.quadTo(face * 34 + m * 37, 38, face * 34 + m * 30, 54); c.drawPath(p, ink(lw * .45))


SETS = {"phongan": set_phongan, "nhaxua": set_nhaxua}
