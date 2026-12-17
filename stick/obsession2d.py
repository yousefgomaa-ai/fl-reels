#!/usr/bin/env python3
"""TALENT WON ONCE. OBSESSION WON BACK. - pure 2D side view (no 3D camera anywhere), 1080x1920, 33 s.

Three 11 s micro-stories, 0.5 s fade to black between them, no faces, no bottom captions, one dark bass track.
  1. TALENT vs DISCIPLINE   a night arena, neon lane lines, a packed stand. Talent pulls away, breaks the line, arms high;
                            Discipline drops to his knees, hands on his head.
  2. 365 DAYS               DAY 1 -> 365 fast-forward: a dawn hill run, a heavy lift under one lamp, a stone stair, a storm run.
                            Lightning hits, a red ring, the label turns OBSESSION.
  3. THE REMATCH            same line, same rival. The gun. OBSESSION (on fire) passes Talent, 9.22, arms high.

Everything moves with real CMU mocap retargeted to the 2D figure (tryagain2.clip().pts). Distance-driven strides, so feet never
slide. Light/bloom/sparks/fire come from fx.py.

    python3 stick/obsession2d.py --stills [t ...]   -> stick/obsession2d/stills.png
    python3 stick/obsession2d.py stick/obsession2d.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
import closer as C  # noqa
import tryagain2 as TA  # noqa
from mocap import SEG  # noqa
from compare import figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, write_wav  # noqa
from money import put, track  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "obsession2d"
FPS, SR = 30, 44100
BOLD = "InterDisplay-Bold.otf"
RUN, RUN_A, RUN_P = "009/09_01", 0.30, 0.742
JOY, SADC, IDLE, KNEEL, LIFT, UPSET = "079/79_69", "079/79_71", "079/79_73", "023/23_03", "079/79_93", "079/79_74"

WHITE, OFFW, GREY1, GREY2 = (240, 242, 248), (236, 234, 224), (126, 132, 152), (108, 114, 136)
TEAL, GOLDC, RED, FLAME = (40, 220, 200), (250, 200, 70), (255, 64, 40), (255, 150, 50)
SCH = 2.3                                     # hero scale: about 36 % of the frame height
STRIDE = 351.0 * SCH                          # world units the planted foot travels per run cycle (feet never slide)
MS = [0.0, 11.0, 22.0, 33.0]
VDUR = 33.0
NF = int(round(VDUR * FPS))


# ------------------------------------------------------------------ poses (all 2D mocap)
def run_p(dist, sx, fl, sc):
    ph = (dist / (351.0 * SCH)) % 1.0
    return TA.clip(RUN).pts(RUN_A + ph * RUN_P, x0=0, floor=fl, scale=sc, x_lock=sx)


def clip_p(name, t, sx, fl, sc, facing=1):
    return TA.clip(name).pts(t, x0=0, floor=fl, scale=sc, x_lock=sx, facing=facing)


def arm_dir(a_deg):
    return np.array([math.sin(math.radians(a_deg)), -math.cos(math.radians(a_deg))])


def arms_up(p, sc, age):
    """both arms thrown high in a V, a little pump"""
    n = np.array(p["neck"])
    pump = 6 * math.sin(age * 9.0)
    q = dict(p)
    for sd, ang in (("l", 22), ("r", -22)):
        e = n + arm_dir(ang) * SEG["el"] * sc
        h = e + arm_dir(ang * 1.25 + pump) * SEG["hl"] * sc
        q["e" + sd], q["h" + sd] = tuple(e), tuple(h)
    return q


def hands_on_head(p, sc):
    n, hd = np.array(p["neck"]), np.array(p["head"])
    q = dict(p)
    for sd, dx in (("l", 12), ("r", -14)):
        q["e" + sd] = tuple(n + np.array([dx * 2.2 * sc / SCH + (18 if sd == "l" else -22) * sc / SCH, -18 * sc]))
        q["h" + sd] = tuple(hd + np.array([dx * 0.4 * sc / SCH, 6 * sc]))
    return q


def bounce(p, dy):
    return {k: (v[0], v[1] + dy) for k, v in p.items()}


def blendp(a, b, k):
    return {j: (lerp(a[j][0], b[j][0], k), lerp(a[j][1], b[j][1], k)) for j in a}


def grounded(p, fl):
    low = max(p["fl"][1], p["fr"][1])
    return bounce(p, fl - low)


# ------------------------------------------------------------------ drawing
def tag_text(im, x, y, txt, col, size=40, a=1.0):
    def fn(d):
        f = font(BOLD, size)
        PW.spaced(d, x + 2, y + 3, txt, f, (0, 0, 0, 200), 4)
        PW.spaced(d, x, y, txt, f, col + (255,), 4)
    C.faded(im, a, fn)


class Layer:
    """the characters, drawn at 2x then folded onto the frame"""

    def __init__(self):
        self.st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.st)
        self.heads = []

    def person(self, p, sc, body, fl, label=None, scarf=None, band=False, shadow=True, t=0.0, lab_col=None):
        if shadow:
            fx_ = (p["fl"][0] + p["fr"][0]) / 2
            for kk, al in ((1.0, 60), (0.6, 70)):
                self.d.ellipse(((fx_ - 120 * sc * kk / SCH) * K, (fl - 10 * sc / SCH) * K, (fx_ + 120 * sc * kk / SCH) * K, (fl + 14 * sc / SCH) * K), fill=(0, 0, 0, al))
        figure(self.st, p, sc, body=body)
        hx, hy = p["head"]
        r = 31 * sc
        if band:
            self.d.line([((hx - r) * K, (hy - 4 * sc) * K), ((hx + r) * K, (hy - 4 * sc) * K)], fill=GOLDC + (255,), width=int(9 * sc * K / 1.6))
            for i in range(3):
                self.d.line([((hx - r) * K, (hy - 4 * sc) * K), ((hx - r - (28 + 18 * i) * sc / 1.6) * K, (hy + (8 + 12 * i) * sc / 1.6 + 4 * math.sin(t * 12 + i)) * K)], fill=GOLDC + (255,), width=int(6 * sc * K / 1.6))
        if scarf:
            n = p["neck"]
            pts = [(n[0] - (14 + 26 * i) * sc / 1.6, n[1] + (4 + 9 * math.sin(t * 14 - i * 0.9) * i / 4) * sc / 1.6) for i in range(7)]
            for i in range(len(pts) - 1):
                self.d.line([(pts[i][0] * K, pts[i][1] * K), (pts[i + 1][0] * K, pts[i + 1][1] * K)], fill=scarf + (255,), width=max(3, int((16 - 2 * i) * sc * K / 1.6)))
        if label:
            self.heads.append((label, (hx, hy - r - 60 * sc / 1.6), lab_col))

    def fold(self, a):
        fg = np.asarray(self.st.resize((W, H), Image.LANCZOS), np.float32)
        al = fg[..., 3:4] / 255.0
        return a * (1 - al) + fg[..., :3] * al


def vgrad(top, bot, y0, y1, p=1.0):
    a = np.zeros((H, W, 3), np.float32)
    a[:] = np.array(top, np.float32)
    ys = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None] ** p
    a[y0:y1] = np.array(top, np.float32) * (1 - ys) + np.array(bot, np.float32) * ys
    a[y1:] = np.array(bot, np.float32)
    return a


def hline(lay, y, x0, x1, col, w):
    ImageDraw.Draw(lay).line([(x0, y), (x1, y)], fill=col, width=w)


def blit(a, lay, gain=1.0):
    arr = np.asarray(lay, np.float32)
    al = arr[..., 3:4] / 255.0 * gain
    return a * (1 - al) + arr[..., :3] * al


# ------------------------------------------------------------------ the arena (2D, parallax layers)
_STANDS = {}
TRACK_Y = 930
LANES = [(1030, 0.70), (1190, 0.82), (1390, 0.94), (1640, 1.06)]     # (floor y, scale factor): farther = higher and smaller


def stands_strip(seed=3):
    if seed in _STANDS:
        return _STANDS[seed]
    rg = np.random.default_rng(seed)
    im = Image.new("RGBA", (W * 2, 620), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for r in range(11):                                          # back rows first: they are higher and smaller
        y = 40 + r * 52
        sc = 0.55 + r * 0.05
        n = int(W * 2 / (40 * sc))
        for i in range(n):
            x = i * 40 * sc + (r % 2) * 18 + rg.uniform(-6, 6)
            v = int((8 + rg.uniform(0, 16)) * (0.55 + r * 0.045))
            col = (v, v + 3, v + 12, 255)
            hr = 17 * sc
            d.polygon([(x - 28 * sc, y + 90 * sc), (x + 28 * sc, y + 90 * sc), (x + 22 * sc, y + 22 * sc), (x - 22 * sc, y + 22 * sc)], fill=col)
            d.ellipse((x - hr, y + 22 * sc - hr * 1.7, x + hr, y + 22 * sc + hr * 0.3), fill=tuple(c + 5 for c in col[:3]) + (255,))
            if rg.uniform() < 0.07:
                for sg in (-1, 1):
                    d.line([(x + sg * 20 * sc, y + 34 * sc), (x + sg * 30 * sc, y - 34 * sc)], fill=col, width=max(2, int(8 * sc)))
    _STANDS[seed] = im
    return im


def arena(t, camx, neon, cheer=0.4, flash=0.0, power=1.0):
    """returns (frame float, Add buffer). layers scroll at different speeds (parallax)"""
    a = vgrad((3, 4, 10), (10, 12, 22), 0, 420)
    add = fx.Add()
    for k in range(-1, 9):                                       # roof lights
        x = (k * 260 - camx * 0.12) % (W + 260) - 130
        add.glow(x, 118 + 6 * math.sin(k), 26, (255, 255, 255), 0.9 * power)
        add.glow(x, 118, 120, (120, 150, 255), 0.22 * power)
    st = stands_strip()
    off = int((camx * 0.30) % (W * 2 - W))
    strip = np.asarray(st.crop((off, 0, off + W, 620)), np.float32)
    top = 260
    al = strip[..., 3:4] / 255.0
    a[top:top + 620] = a[top:top + 620] * (1 - al) + strip[..., :3] * al
    a[top + 560:TRACK_Y] = np.array((6, 7, 12), np.float32)       # the wall
    wall = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hline(wall, TRACK_Y - 26, 0, W, neon + (255,), 5)
    a = blit(a, wall, 0.9)
    ground = vgrad((7, 9, 14), (22, 26, 36), TRACK_Y, H, 0.8)
    a[TRACK_Y:] = ground[TRACK_Y:]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    ys = [TRACK_Y + 8] + [fy + 22 for fy, _ in LANES]
    for i, y in enumerate(ys):                                    # neon lane lines: thicker nearer
        d.line([(0, y), (W, y)], fill=(230, 250, 255, 235), width=3 + i)
    for lane, (fy, f) in enumerate(LANES):                        # seams stream past at each lane's own speed
        sp = 220 * f
        x0 = -((camx * f) % sp)
        for k in range(int(W / sp) + 3):
            x = x0 + k * sp
            d.line([(x, ys[lane] + 2), (x + 14, ys[lane + 1])], fill=(0, 0, 0, 80), width=3)
    a = blit(a, lay)
    for y in ys:                                                  # neon glow along the lines
        for x in range(0, W, 60):
            add.glow(x, y, 22, neon, 0.30 * power)
    pops(add, t, power=0.4 + 1.0 * flash + 0.5 * cheer)
    return a, add


def pops(add, t, n=24, seed=5, power=1.0):
    rg = np.random.default_rng(seed)
    for j in range(n):
        ph = (t * 2.6 + rg.uniform()) % 1.0
        if ph < 0.07:
            add.glow(rg.uniform(40, W - 40), rg.uniform(300, 760), 46, (255, 255, 255), 1.4 * power * (1 - ph / 0.07))


def post(a, add, t, shake_xy=(0, 0), chroma=0.0, tint=(1.0, 1.0, 1.0), exp=1.05, flash=0.0, bloomk=0.5):
    a = add.apply(a, 1.0)
    a = fx.bloom(a, thr=205, r=22, k=bloomk)
    a = fx.chroma(a, chroma)
    a = fx.grade(a, exposure=exp, contrast=1.1, sat=1.1, tint=tint, vig=0.5, grain=4.0, seed=int(t * 30))
    a = fx.roll(a, *shake_xy)
    if flash > 0:
        a = np.clip(a + flash * 255, 0, 255)
    return a


def to_screen(wx, camx, f):
    return W / 2 + (wx - camx) * f


# ================================================================== micro-story 1: TALENT vs DISCIPLINE
def x1(r):
    xt = 1650 * r + 700 * smooth(prog(r, 3.0, 6.0))
    xd = 350 + 1600 * r - 150 * smooth(prog(r, 3.0, 6.0))
    return xt, xd, 1500 * r - 450, 1450 * r - 900


def tcross1():
    return next(q / 100 for q in range(100, 1100) if x1(q / 100)[0] >= FIN1)


FIN1 = 14000.0
TC1 = tcross1()
KT1 = TC1 + 0.9                                    # Discipline stops here and drops to his knees


def story1(u):
    r = u
    xt, xd, xa, xb = x1(r)
    age = max(0.0, r - TC1)
    pos = 1 if xd >= xt else 2
    xs_ = x1(KT1)[1]
    if r > TC1:
        xt = FIN1 + 160 * (1 - math.exp(-age * 2.4))
    if r > KT1:
        xd = xs_ + 140 * (1 - math.exp(-(r - KT1) * 3.0))
    if r <= TC1:
        cam = (xt + xd) / 2 + 80
    else:
        cam = lerp((x1(TC1)[0] + x1(TC1)[1]) / 2 + 80, (FIN1 + 160) * 0.35 + (xs_ + 140) * 0.65 + 40, smooth(prog(age, 0.0, 1.2)))
    a, add = arena(r, cam, (70, 225, 255), cheer=0.4 + 0.6 * smooth(prog(r, 6.0, 9.0)), flash=smooth(prog(r, TC1 - 1, TC1 + 1)))
    lay = Layer()
    fx_ = to_screen(FIN1, cam, 1.0)
    ftop, fbot = TRACK_Y + 8, LANES[-1][0] + 22
    ImageDraw.Draw(lay.st).polygon([((fx_ - 6) * K, ftop * K), ((fx_ + 10) * K, ftop * K), ((fx_ + 26) * K, fbot * K), ((fx_ + 4) * K, fbot * K)], fill=(255, 255, 255, 255))
    items = [(0, xb, GREY2, None), (1, xa, GREY1, None), (2, xt, OFFW, "TALENT"), (3, xd, WHITE, "DISCIPLINE")]
    for li, wx, body, lab in items:
        fy, f = LANES[li]
        sc = SCH * f
        sx = to_screen(wx, cam, f)
        if li == 2 and r > TC1:                                     # Talent: slows, arms high
            p = grounded(arms_up(clip_p(JOY, 1.4, sx, fy, sc), sc, age), fy)
            p = blendp(run_p(wx, sx, fy, sc), p, smooth(prog(age, 0.0, 0.4)))
            p = bounce(p, -7 * abs(math.sin(age * 7)) * f * smooth(prog(age, 0.4, 0.8)))
        elif li == 3 and r > KT1 + 0.5:                              # Discipline: drops, hands on his head
            ka = r - (KT1 + 0.5)
            p = grounded(hands_on_head(clip_p(KNEEL, 0.15 + 0.9 * smooth(prog(ka, 0.0, 1.0)), sx, fy, sc), sc), fy)
        else:
            p = run_p(wx, sx, fy, sc)
        lay.person(p, sc, body, fy, label=lab, scarf=TEAL if li == 3 else None, band=(li == 2), t=r, lab_col=(TEAL if li == 3 else GOLDC))
    a = lay.fold(a)
    if r > TC1:
        fb = (fx_, (ftop + fbot) / 2)
        fx.sparks(add, fb[0], fb[1], r, TC1, n=70, speed=800, seed=3)
    a = post(a, add, r, fx.shake(r, [(TC1, 22)]), chroma=1.0 + 3.0 * max(0.0, 1 - abs(r - TC1) * 2.5), flash=0.5 * max(0.0, 1 - age * 6) if r > TC1 else 0.0)
    if r > TC1 and age < 0.65:
        a = fx.shock(a, fx_, (ftop + fbot) / 2, age * 1400, width=80, amp=30 * max(0.0, 1 - age * 1.6))
    return a, lay.heads, dict(pos=pos, kind=1)


# ================================================================== micro-story 2: 365 DAYS
def day_of(u):
    return int(round(1 + 364 * smooth(prog(u, 0.0, 8.0)) ** 1.5))


def sky_dawn(camx, sun_x=0.72, sun_y=0.40, hue=0.0):
    a = vgrad((26, 30, 74), (255, 176, 104), 0, 1150, 1.6)
    add = fx.Add()
    sx, sy = W * sun_x, 1150 * sun_y
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    ImageDraw.Draw(im).ellipse((sx - 150, sy - 150, sx + 150, sy + 150), fill=(255, 224, 160))
    a = np.asarray(im, np.float32)
    add.glow(sx, sy, 520, (255, 140, 60), 0.5)
    add.glow(sx, sy, 230, (255, 220, 150), 0.6)
    for k, (col, am, par) in enumerate((((120, 82, 120), 150, 0.05), ((70, 52, 90), 210, 0.12), ((34, 30, 54), 260, 0.25))):
        pts = [(0, 1150)]
        for x in range(0, W + 40, 40):
            wx = x + camx * par
            pts.append((x, 1010 - k * 20 - am * (0.5 + 0.28 * math.sin(wx * 0.0046 + k * 2.1) + 0.16 * math.sin(wx * 0.012 + k * 3) + 0.08 * math.sin(wx * 0.03 + k))))
        pts.append((W, 1150))
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        ImageDraw.Draw(im).polygon(pts, fill=col)
        a = np.asarray(im, np.float32)
    return a, add


def hill_y(wx, base=1500.0, slope=0.22):
    return base - wx * slope


def shot_hill(u, lab="DISCIPLINE"):
    """DAY 1: up a dawn hill, real uphill lean from the run clip, dust kicks"""
    dist = 1500 * u
    cam = dist
    a, add = sky_dawn(cam)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    sl = 0.22
    d.polygon([(0, 1500 + (cam - W / 2) * sl * 0 + 0), (W, 1500 - W * sl * 0)] + [(W, H), (0, H)], fill=(30, 26, 40, 255))
    # the slope as a rotated ground: left lower, right higher, scrolling texture
    ph = (cam * 0.9) % 140
    pts = [(0, 1560), (W, 1560 - W * sl)]
    d.polygon(pts + [(W, H), (0, H)], fill=(44, 38, 56, 255))
    d.line(pts, fill=(180, 150, 150, 255), width=5)
    for k in range(-1, 9):
        x = k * 140 - ph
        d.line([(x, 1560 - x * sl + 20), (x - 40, H)], fill=(0, 0, 0, 70), width=3)
    a = blit(a, lay)
    sx = W * 0.5
    fl = 1560 - sx * sl + 10
    sc = SCH * 0.92
    p = run_p(dist, sx, fl, sc)
    p = {k: (v[0] + (fl - v[1]) * 0.0 + 0, v[1]) for k, v in p.items()}
    p = tilt(p, (sx, fl), -math.atan(sl) * 0.55)
    L = Layer()
    L.person(p, sc, WHITE, fl, label=lab, scarf=TEAL, t=u, lab_col=TEAL, shadow=False)
    a = L.fold(a)
    for i in range(5):
        fx.dust(add, sx - 80 - 70 * i, fl + 10, u * 3 + i * 0.18, 0.0 + i * 0.18, life=9, n=4, spread=60, a=0.10)
    return a, add, L


def tilt(p, c, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return {k: (c[0] + (v[0] - c[0]) * ca - (v[1] - c[1]) * sa, c[1] + (v[0] - c[0]) * sa + (v[1] - c[1]) * ca) for k, v in p.items()}


def shot_gym(u):
    """DAY 45: a dark gym, one lamp cone, a heavy lift (real mocap lifting loop), plates on the floor"""
    a = vgrad((2, 2, 4), (14, 14, 18), 0, H, 1.0)
    add = fx.Add()
    add.glow(W / 2, 330, 90, (255, 220, 150), 0.9)
    cone = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(cone).polygon([(W / 2 - 30, 340), (W / 2 + 30, 340), (W / 2 + 560, 1560), (W / 2 - 560, 1560)], fill=(255, 215, 150, 46))
    ImageDraw.Draw(cone).ellipse((W / 2 - 560, 1500, W / 2 + 560, 1640), fill=(255, 215, 150, 60))
    a = blit(a, cone)
    fl = 1560
    sc = SCH * 1.0
    t = 1.0 + (u * 1.5) % 3.4
    p = grounded(clip_p(LIFT, t, W / 2, fl, sc), fl)
    L = Layer()
    L.person(p, sc, WHITE, fl, label="DISCIPLINE", scarf=TEAL, t=u, lab_col=TEAL)
    hl, hr = np.array(p["hl"]), np.array(p["hr"])
    m = (hl + hr) / 2
    d = L.d
    d.line([((m[0] - 230) * K, m[1] * K), ((m[0] + 230) * K, m[1] * K)], fill=(150, 154, 166, 255), width=14)
    for sg in (-1, 1):
        for w_, hh, col in ((22, 150, (30, 30, 36)), (16, 110, (46, 46, 54))):
            x = m[0] + sg * (170 + (22 if hh == 110 else 0))
            d.rounded_rectangle(((x - w_) * K, (m[1] - hh / 2) * K, (x + w_) * K, (m[1] + hh / 2) * K), 8, fill=col + (255,), outline=(90, 94, 106, 255), width=3)
    a = L.fold(a)
    if int(u * 3) != int((u - 1 / 30) * 3):
        pass
    fx.dust(add, W / 2, fl + 6, u, math.floor(u * 1.5 / 1.0) / 1.5, life=0.5, n=8, spread=200, a=0.10)
    return a, add, L


def shot_stairs(u):
    """DAY 200: a stone stair in the dark, a pole light; he climbs, every stride lands on a step"""
    a = vgrad((4, 6, 14), (18, 22, 36), 0, H, 1.0)
    add = fx.Add()
    add.glow(860, 260, 70, (255, 255, 255), 0.9)
    add.glow(860, 260, 380, (120, 150, 255), 0.25)
    sw, sh = 300.0, 110.0
    xh = 1100.0 * u + 150.0                                      # hero world x: ~3.7 steps/s of the stair
    def H_(x):
        i = math.floor(x / sw)
        return sh * (i + smooth(clamp((x / sw - i - 0.78) / 0.22)))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    sx, sy0 = 540, 1330
    for i in range(int((xh - 700) // sw), int((xh + 900) // sw) + 2):
        x0 = sx + (i * sw - xh)
        y = sy0 - (sh * i - H_(xh))
        d.polygon([(x0, y), (x0 + sw, y), (x0 + sw, H), (x0, H)], fill=(34, 38, 56, 255))
        d.line([(x0, y), (x0 + sw, y)], fill=(150, 160, 190, 255), width=6)
        d.line([(x0, y), (x0, y + sh)], fill=(76, 82, 110, 255), width=5)
    a = blit(a, lay)
    fl = sy0
    sc = SCH * 0.92
    p = run_p(xh * 1.0, sx, fl, sc)
    L = Layer()
    L.person(p, sc, WHITE, fl, label="DISCIPLINE", scarf=TEAL, t=u, lab_col=TEAL, shadow=False)
    a = L.fold(a)
    return a, add, L


def shot_storm(u, ring=0.0, aura=0.0, label="DISCIPLINE", lcol=TEAL, flash=0.0, standing=False):
    """DAY 365: a storm over the flats; rain, wind, lightning"""
    a = vgrad((4, 6, 12), (44, 52, 70), 0, 1300, 1.3)
    add = fx.Add()
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(g).polygon([(0, 1360), (W, 1360), (W, H), (0, H)], fill=(22, 26, 38, 255))
    for k in range(-1, 8):                                       # far rocks
        x = (k * 300 - u * 160) % (W + 300) - 150
        ImageDraw.Draw(g).polygon([(x - 160, 1360), (x, 1180 - 40 * math.sin(k * 3)), (x + 160, 1360)], fill=(14, 16, 26, 255))
    a = blit(a, g)
    for k in range(-1, 12):
        x = (k * 130 - u * 1500) % (W + 260) - 130
        ImageDraw.Draw(g).line([(x, 1400), (x - 30, H)], fill=(0, 0, 0, 0))
    fl = 1560
    sc = SCH
    sx = W / 2
    if standing:
        p = grounded(clip_p(UPSET, 0.8 + 0.3 * u, sx, fl, sc), fl)
    else:
        p = run_p(1500 * u + 3000, sx, fl, sc)
    L = Layer()
    L.person(p, sc, WHITE, fl, label=label, scarf=TEAL, t=u, lab_col=lcol)
    a = L.fold(a)
    rg = np.random.default_rng(9)
    for j in range(150):                                          # rain
        ph = (u * 2.1 * rg.uniform(0.8, 1.2) + rg.uniform()) % 1.0
        x = (rg.uniform(-200, W + 200) - ph * 460) % (W + 200) - 60
        y = ph * (H + 200) - 100
        add.streak(x + 38, y - 120, x, y, (170, 190, 230), 2.4, 0.5)
    return a, add, L, p, sx, fl, sc


def story2(u):
    if u < 2.4:
        a, add, L = shot_hill(u)
        a = a
        sh, v = 0, u
    elif u < 4.4:
        a, add, L = shot_gym(u - 2.4)
        sh, v = 1, u - 2.4
    elif u < 6.4:
        a, add, L = shot_stairs(u - 4.4)
        sh, v = 2, u - 4.4
    elif u < 8.0:
        r_ = shot_storm(u - 6.4)
        a, add, L = r_[0], r_[1], r_[2]
        sh, v = 3, u - 6.4
    else:
        v = u - 8.0                                             # the strike: lightning, red ring, the label turns
        ig = 0.7
        r_ = shot_storm(u - 6.4, label="OBSESSION" if v > ig + 0.25 else "DISCIPLINE", lcol=RED if v > ig + 0.25 else TEAL, standing=v > 0.3)
        a, add, L, p, sx, fl, sc = r_
        sh = 4
        if v > ig:
            k = smooth(prog(v, ig, ig + 0.8))
            b = p["hip"]
            fx.fire_sprites(add, sx, fl, v + 3, n=70, width=150 * sc / SCH, height=620 * sc / SCH, rate=1.6, seed=4, power=0.55 * k)
            fx.fire_sprites(add, b[0], b[1] + 40, v + 3, n=24, width=70 * sc / SCH, height=320 * sc / SCH, rate=2.0, seed=8, power=0.35 * k)
            add.glow(b[0], b[1], 560, (255, 60, 20), 0.20 * k)
            fx.sparks(add, sx, fl, v, ig, n=90, speed=900, life=1.4, seed=6, col=(255, 150, 70))
        if 0.4 < v < ig + 0.2:                                  # the bolt
            bx = sx + 30
            pts = [(bx + 80 * math.sin(j * 1.7 + 0.4), j * 130) for j in range(0, 12)]
            for (x0, y0), (x1_, y1) in zip(pts, pts[1:]):
                add.streak(x0, y0, x1_, y1, (230, 235, 255), 7, 1.8)
    day = day_of(u)
    flash = 0.0
    if u >= 8.0 and 8.35 < u < 8.55:
        flash = 0.5
    if u >= 8.0 and 8.7 < u < 8.8:
        flash = 0.9
    ring = None
    ex = dict(day=day, kind=2, v=v if u >= 8 else 0.0)
    a = post(a, add, u, fx.shake(u, [(8.7, 38)]), chroma=1.0 + 8.0 * max(0.0, 1 - abs(u - 8.7) * 3), flash=flash, tint=(1.0, 1.0, 1.0), bloomk=0.55)
    if u >= 8.7 and u < 9.4:
        L2 = L
        a = fx.shock(a, W / 2, 1560, (u - 8.7) * 2000, width=120, amp=44 * (1 - (u - 8.7) / 0.7))
    if u >= 8.7:                                                # a red ring on the ground
        k = (u - 8.7)
        rr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(rr).ellipse((W / 2 - 120 - 520 * k, 1560 - 20 - 70 * k, W / 2 + 120 + 520 * k, 1560 + 20 + 70 * k), outline=(255, 70, 40, int(230 * max(0.0, 1 - k / 1.4))), width=10)
        a = blit(a, rr)
    return a, L.heads, ex


# ================================================================== micro-story 3: THE REMATCH
GO = 1.5
FIN3 = 11160.0


def x3(r):
    return 330 + 1650 * r, 1440 * r + 70 * r * r, 1500 * r - 500, 1450 * r - 1000        # Talent, Obsession, two others


def tcross3():
    return GO + next(q / 100 for q in range(100, 1100) if x3(q / 100)[1] >= FIN3)


TC3 = tcross3()


def story3(u):
    r = max(0.0, u - GO)
    xt, xh, xa, xb = x3(r)
    age = max(0.0, u - TC3)
    done = u >= TC3
    if done:
        xh = FIN3 + 160 * (1 - math.exp(-age * 2.4))
    cam = (min(max(xt, xh), FIN3 + 260) * 0.5 + min(xh, FIN3 + 260) * 0.5) + 80 if r > 0 else 330 + 80
    a, add = arena(u, cam, (255, 70, 40), cheer=1.0, flash=smooth(prog(u, TC3 - 1, TC3 + 1)), power=1.0)
    lay = Layer()
    fx_ = to_screen(FIN3, cam, 1.0)
    ftop, fbot = TRACK_Y + 8, LANES[-1][0] + 22
    ImageDraw.Draw(lay.st).polygon([((fx_ - 6) * K, ftop * K), ((fx_ + 10) * K, ftop * K), ((fx_ + 26) * K, fbot * K), ((fx_ + 4) * K, fbot * K)], fill=(255, 255, 255, 255))
    sline = to_screen(0.0, cam, 1.0)
    ImageDraw.Draw(lay.st).polygon([((sline - 4) * K, ftop * K), ((sline + 10) * K, ftop * K), ((sline + 26) * K, fbot * K), ((sline + 6) * K, fbot * K)], fill=(255, 255, 255, 220))
    items = [(0, xb, GREY2, None), (1, xa, GREY1, None), (2, xt, OFFW, "TALENT"), (3, xh, WHITE, "OBSESSION")]
    fires = []
    for li, wx, body, lab in items:
        fy, f = LANES[li]
        sc = SCH * f
        sx = to_screen(wx, cam, f)
        if r <= 0:                                                  # on the line: a low, forward-leaning stance
            p = grounded(clip_p(IDLE, 1.0 + 0.2 * u, sx, fy, sc), fy)
            p = tilt(p, (sx, fy), 0.24 * smooth(prog(u, 0.6, 1.4)))
        elif li == 3 and done:
            p = blendp(run_p(wx, sx, fy, sc), grounded(arms_up(clip_p(JOY, 1.4, sx, fy, sc), sc, age), fy), smooth(prog(age, 0.0, 0.4)))
            p = bounce(p, -7 * abs(math.sin(age * 7)) * f * smooth(prog(age, 0.4, 0.8)))
        elif li == 2 and wx > FIN3 - 40:
            p = grounded(clip_p(SADC, 0.6 + 0.3 * u, sx, fy, sc), fy)
        else:
            p = blendp(clip_p(IDLE, 1.0 + 0.2 * u, sx, fy, sc), run_p(wx, sx, fy, sc), smooth(prog(r, 0.0, 0.3)))
        lay.person(p, sc, body, fy, label=lab, scarf=TEAL if li == 3 else None, band=(li == 2), t=u, lab_col=(RED if li == 3 else GOLDC))
        if li == 3:
            fires = (p, sx, fy, sc)
    a = lay.fold(a)
    p, sx, fy, sc = fires
    b = p["hip"]
    pw = 0.55 + 0.45 * smooth(prog(r, 0.0, 0.5))
    for i in range(7):                                              # a fire trail behind him
        fx.fire_sprites(add, sx - 120 * i * sc / SCH, fy - 10, u + i * 0.1, n=22, width=70 * sc / SCH, height=(430 - 45 * i) * sc / SCH, rate=1.8, seed=20 + i, power=0.55 * pw * (1 - i * 0.12))
    fx.fire_sprites(add, b[0], fy, u, n=30, width=70 * sc / SCH, height=560 * sc / SCH, rate=2.0, seed=31, power=0.4 * pw)
    add.glow(b[0], b[1], 480, (255, 70, 30), 0.15 * pw)
    if done:
        fb = (fx_, (ftop + fbot) / 2)
        fx.sparks(add, fb[0], fb[1], u, TC3, n=90, speed=900, life=1.4, seed=11)
        fx.sparks(add, fb[0], fb[1], u, TC3, n=60, speed=500, life=1.4, seed=12, col=(255, 90, 40))
    a = post(a, add, u, fx.shake(u, [(GO, 16), (TC3, 36)]), chroma=2.0 + 7 * max(0.0, 1 - abs(u - TC3) * 4), tint=(1.06, 1.0, 0.94), bloomk=0.55,
             flash=(0.9 * max(0.0, 1 - age * 8) if done else 0.0) + (0.5 * max(0.0, 1 - (u - GO) * 9) if u >= GO else 0.0))
    if done and age < 0.6:
        a = fx.shock(a, fx_, (ftop + fbot) / 2, age * 2200, width=110, amp=40 * (1 - age / 0.6))
    timer = 9.22 * min(1.0, r / max(1e-6, TC3 - GO))
    return a, lay.heads, dict(timer=timer, go=u > GO, kind=3)


# ================================================================== frame
def scene(t):
    for i in (2, 1, 0):
        if t >= MS[i]:
            return i, t - MS[i]
    return 0, t


def frame_im(t):
    i, u = scene(t)
    a, heads, ex = (story1, story2, story3)[i](u)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    for lab, hp, col in heads:
        tag_text(im, hp[0], hp[1], lab, col or (255, 255, 255), 34)
    if i == 0:
        C.counter(im, 170, 130, "POSITION", f"{ex['pos']}/4", smooth(prog(u, 0.2, 0.5)), TEAL)
    if i == 1:
        C.counter(im, W - 170, 130, "DAY", str(ex["day"]), smooth(prog(u, 0.0, 0.3)), FLAME)
        if u > 9.0:
            tag_text(im, W / 2, 270, "NOT DISCIPLINE ANYMORE", (240, 240, 246), 46, smooth(prog(u, 9.0, 9.5)) * (1 - smooth(prog(u, 10.2, 10.6))))
    if i == 2:
        if ex["go"]:
            C.counter(im, W - 170, 130, "TIME", f"{ex['timer']:.2f}", smooth(prog(u, 1.5, 1.8)), RED)
        if u < 1.5:
            tag_text(im, W / 2, 330, str(max(1, min(3, 3 - int(u / 0.5)))), (255, 235, 200), 220, smooth(prog(u % 0.5, 0.0, 0.08)) * (1 - smooth(prog(u % 0.5, 0.34, 0.5))))
        if u > TC3 + 0.4:
            tag_text(im, W / 2, 270, "OBSESSION WON THE LAST RACE", (255, 110, 70), 46, smooth(prog(u, TC3 + 0.4, TC3 + 0.9)))
    k = 1.0                                                          # 0.5 s fade to black between micro-stories
    for te in MS[1:]:
        if te - 0.5 < t <= te:
            k = min(k, (te - t) / 0.5)
        if te <= t < te + 0.5 and te < VDUR:
            k = min(k, (t - te) / 0.5)
    if t < 0.4:
        k = min(k, 0.4 + t / 0.4 * 0.6)
    if k < 0.999:
        im = Image.blend(Image.new("RGBA", im.size, (0, 0, 0, 255)), im, max(0.0, k))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_im(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ================================================================== audio
def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def boom(at, f0=55, dur=1.2, g=1.0):
        tt = np.arange(int(dur * SR)) / SR
        w = np.sin(2 * math.pi * (f0 * (1 + 2.5 * np.exp(-tt * 9))) * tt) * np.exp(-tt * 3.2)
        mix_in(out, w * 1.6, at, g, 0.0)
        burst(at, 0.5, 80, 2500, 0.45 * g, int(at * 7) + 1)

    put(out, track("The Escalation.mp3", 0.0, VDUR - 0.5), 0.0, 0.7, fin=0.3, fout=1.2)
    for k in range(int(TC1 / 0.263)):                             # race footsteps: ~3.8 steps/s
        burst(0.1 + 0.263 * k, 0.07, 300, 2500, 0.10, 20 + k % 5)
    burst(TC1, 1.8, 500, 4000, 0.30, 31)
    boom(TC1, 70, 0.9, 0.7)
    for k in range(10):
        burst(TC1 + 1.0 + 0.2 * k, 0.15, 800, 3500, 0.07, 40 + k)
    b2 = MS[1]
    for s_, (a0, a1) in enumerate(((0, 2.4), (2.4, 4.4), (4.4, 6.4), (6.4, 8.0))):
        for k in range(int((a1 - a0) / 0.26)):
            burst(b2 + a0 + 0.1 + 0.26 * k, 0.09, 200, 1600, 0.15, 60 + k % 8)
    burst(b2 + 6.4, 4.6, 3000, 9000, 0.12, 71)
    tt = np.arange(int(1.0 * SR)) / SR
    rs_ = np.sin(2 * math.pi * (180 + 900 * tt ** 2) * tt) * tt ** 2 * 0.25
    mix_in(out, rs_, b2 + 7.7, 0.9, 0.0)
    boom(b2 + 8.7, 48, 1.8, 1.4)
    burst(b2 + 8.7, 2.0, 400, 6000, 0.3, 81)
    for k in range(40):
        burst(b2 + 8.9 + 0.05 * k, 0.04, 2500, 9000, 0.06, 90 + k % 9)
    b3 = MS[2]
    burst(b3 + GO, 0.25, 200, 6000, 1.0, 101)
    boom(b3 + GO, 60, 0.6, 0.8)
    for k in range(int((TC3 - GO - 0.1) / 0.263)):
        burst(b3 + GO + 0.2 + 0.263 * k, 0.07, 300, 2500, 0.12, 110 + k % 5)
    burst(b3 + GO, TC3 - GO, 800, 6000, 0.10, 120)
    boom(b3 + TC3, 40, 1.8, 1.6)
    burst(b3 + TC3, 2.0, 400, 7000, 0.4, 121)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(x * (VDUR - 0.1) / 27, 1) for x in range(28)]
        cols = 7
        cw, ch = 270, 480
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-b:v", "9000k",
                          "-maxrate", "12000k", "-bufsize", "16000k", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print('Credit: Music: "The Escalation" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
