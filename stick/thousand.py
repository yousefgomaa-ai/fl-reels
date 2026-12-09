#!/usr/bin/env python3
"""DISCIPLINE vs DISTRACTION: 1000 STEPS - a stone staircase into the night sky, a gold door at the top.
DISTRACTION (purple, glowing hands) stands at the top and conjures temptations; DISCIPLINE (red scarf) climbs and
breaks every one with a real move: a phone (punch), a couch sliding down (hurdle), NEXT EPISODE (high kick),
pizza (roundhouse), FEAR + DOUBT grab his legs (he falls, HAHAHA, 5:00 AM flashback, gets up), the alarm (push).
At the top DISTRACTION blocks the door: a boxing combo knocks him off into the dark. IT NEVER STOPS. / NEITHER DID HE.

Motion (all CMU): stairs 83_27 (two real steps per cycle), punch 111_19, hurdle 127_25, high kick 113_13,
roundhouse 86_08, trip 104_13 + 90_16, get up 140_01, push 81_06, boxing 13_17, knocked back 90_18, point 18_11,
laugh 79_70.

    python3 stick/thousand.py --design   -> stick/thousand/design.png (the look: key moments)
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import hq  # noqa
import brand  # noqa
import race as R  # noqa
from compare import ell, line, rrect, poly, figure, place, K, W, H  # noqa
from perfect_wave import clamp, font, lerp, prog, smooth  # noqa
from money_chars import face, S, GOLD  # noqa
from money import text  # noqa
from tryagain2 import clip  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"

RISE, RUN = 17.0, 42.0          # one step (world units) = the capture's own stairs
STAIR, ST_A, ST_T = "083/83_27", 4.55, 1.3     # two steps per cycle
PURPLE = (120, 70, 200)
DBODY = (70, 50, 110)


def stair_y(x):
    """top surface of the step under x (stairs climb to the right)"""
    n = math.floor(x / RUN)
    return -n * RISE


def slope_y(x):
    return -x * RISE / RUN


# ---------------------------------------------------------------- camera
def to_screen(x, y, c):
    cx, cy, z = c
    return 540 + (x - cx) * z, 1000 + (y - cy) * z


# ---------------------------------------------------------------- poses
def norm_feet(p, sx, floor):
    low = max(p["fl"][1], p["fr"][1])
    dx = sx - p["hip"][0]
    return {j: (x + dx, y + floor - low) for j, (x, y) in p.items()}


def climb_pose(x, c, sc):
    """two real steps per cycle; the cycle starts on an even step"""
    cyc = 2 * RUN
    x0 = math.floor(x / cyc) * cyc
    ph = (x - x0) / cyc
    sx, sy = to_screen(x, slope_y(x0), c)
    return clip(STAIR).pts(ST_A + ph * ST_T, floor=to_screen(0, stair_y(x0 + 1), c)[1], scale=sc, x_lock=sx)


def move_pose(name, t, x, c, sc, f=1):
    sx, sy = to_screen(x, stair_y(x), c)
    return clip(name).pts(t, floor=sy, scale=sc, x_lock=sx, facing=f)


# ---------------------------------------------------------------- the world
def sky(st, c, t):
    hh = H * K // 8
    a = np.zeros((hh, W * K // 8, 3), np.float32)
    k = np.linspace(0, 1, hh)[:, None, None]
    a[:] = np.array([10, 8, 26], np.float32) * (1 - k) + np.array([40, 30, 70], np.float32) * k
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(2)
    for _ in range(160):     # stars
        x, y, r = rng.uniform(0, W), rng.uniform(0, H * 0.7), rng.uniform(0.8, 2.2)
        ell(d, x, y, r, r, (230, 230, 255, int(rng.uniform(80, 220))))
    mx, my = 820, 330
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((mx - 160) * K, (my - 160) * K, (mx + 160) * K, (my + 160) * K), (190, 200, 255, 60))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
    ell(d, mx, my, 50, 50, (236, 238, 250, 255))
    # the city far below (parallax), then a sea of clouds
    cx, cy, z = c
    base = 1500 - cy * 0.06
    for i in range(-2, 40):
        x = i * 34 - (cx * 0.05) % 34
        hgt = 40 + 120 * abs(math.sin(i * 1.7 + 0.3)) + 60 * abs(math.sin(i * 0.37))
        poly(d, [(x, base), (x + 30, base), (x + 30, base - hgt), (x, base - hgt)], (24, 20, 44, 255))
        for wy in range(int(base - hgt + 10), int(base), 16):
            if (i * 7 + wy) % 5 == 0:
                rrect(d, (x + 8, wy, x + 14, wy + 6), 1, (255, 200, 120, 200))
    poly(d, [(0, base), (W, base), (W, H), (0, H)], (18, 15, 34, 255))
    cl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cl)
    for i in range(14):
        x = (i * 140 - cx * 0.12 + t * 12) % (W + 400) - 200
        y = base - 60 + 40 * math.sin(i * 1.3)
        cd.ellipse(((x - 160) * K, (y - 40) * K, (x + 160) * K, (y + 40) * K), (90, 80, 140, 110))
    st.alpha_composite(cl.filter(ImageFilter.GaussianBlur(14 * K)))


def stairs(st, c, x_top=None):
    """a floating stone staircase: zigzag steps on top, a thick lit side face below"""
    d = ImageDraw.Draw(st)
    cx, cy, z = c
    xa = cx - (560 / z) - 2 * RUN
    xb = cx + (560 / z) + 2 * RUN
    if x_top is not None:
        xb = min(xb, x_top)
    n0, n1 = int(math.floor(xa / RUN)), int(math.ceil(xb / RUN))
    depth = 150
    zig = []
    for n in range(n0, n1):
        zig += [to_screen(n * RUN, -n * RISE, c), to_screen((n + 1) * RUN, -n * RISE, c)]
        if n + 1 < n1:
            zig.append(to_screen((n + 1) * RUN, -(n + 1) * RISE, c))
    bot = [to_screen(n1 * RUN, -n1 * RISE + depth, c), to_screen(n0 * RUN, -n0 * RISE + depth, c)]
    poly(d, zig + bot, (92, 86, 120, 255))
    # under-glow of the side face
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).line([(x * K, (y + 6 * z) * K) for x, y in bot[::-1]], (150, 110, 230, 110), int(14 * z * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 * K)))
    for n in range(n0, n1):
        y = -n * RISE
        a, b = to_screen(n * RUN, y, c), to_screen((n + 1) * RUN, y, c)
        top = to_screen((n + 1) * RUN, y - RISE, c)
        poly(d, [b, top, (top[0] + 0.01, b[1])], (120, 112, 150, 255))          # riser
        poly(d, [a, b, (b[0], b[1] + 9 * z), (a[0], a[1] + 9 * z)], (186, 180, 210, 255))   # tread nose
        line(d, [a, b], (240, 236, 252, 255), 2.6 * z)
        line(d, [b, top], (150, 142, 180, 255), 1.4 * z)


def gold_door(st, c, x, op=0.0):
    d = ImageDraw.Draw(st)
    y = stair_y(x)
    p0 = to_screen(x, y, c)
    z = c[2]
    wd, ht = 120 * z, 260 * z
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for r, al in ((3.2, 50), (2.0, 90), (1.3, 150)):
        gd.ellipse(((p0[0] - wd * r) * K, (p0[1] - ht * 0.5 - ht * r * 0.6) * K, (p0[0] + wd * r) * K, (p0[1] - ht * 0.5 + ht * r * 0.6) * K),
                   (255, 200, 90, al))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
    rrect(d, (p0[0] - wd / 2 - 10 * z, p0[1] - ht - 10 * z, p0[0] + wd / 2 + 10 * z, p0[1]), 8 * z, (160, 110, 40, 255))
    rrect(d, (p0[0] - wd / 2, p0[1] - ht, p0[0] + wd / 2, p0[1]), 6 * z, (255, 226, 150, 255))
    if op > 0:
        rrect(d, (p0[0] - wd / 2, p0[1] - ht, p0[0] - wd / 2 + wd * (1 - op), p0[1]), 6 * z, (120, 80, 30, 255))


# ---------------------------------------------------------------- characters
def scarf_band(d, p, sc, f=1):
    nx, ny = p["neck"]
    ell(d, nx, ny + 2, 21 * sc, 11 * sc, (214, 44, 44, 255))
    poly(d, [(nx, ny), (nx - f * 44 * sc, ny + 26 * sc), (nx - f * 30 * sc, ny + 40 * sc)], (214, 44, 44, 255))


def hero(st, p, sc, expr="determined", t=0.0, f=1):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    face(d, p, expr, f, t)
    scarf_band(d, p, sc, f)


def glow_at(st, pts, r, col, al=200):
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for x, y in pts:
        gd.ellipse(((x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K), col + (al,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(r * 0.6 * K)))


def distraction(st, p, sc, expr="smug", t=0.0, f=-1):
    glow_at(st, [p["hip"], p["neck"]], 90 * sc, PURPLE, 90)
    figure(st, p, sc, light=(0.4, -0.9), body=(150, 120, 200))
    d = ImageDraw.Draw(st)
    # a hood
    hx, hy = p["head"]
    nx, ny = p["neck"]
    a = math.atan2(hy - ny, hx - nx)
    r = 34 * sc
    pts = [(hx + math.cos(a + u) * r * 1.12, hy + math.sin(a + u) * r * 1.12) for u in np.linspace(-1.9, 1.9, 16)]
    poly(d, pts + [(nx - f * 10 * sc, ny + 6 * sc)], (60, 36, 100, 255))
    face(d, p, expr, f, t)
    glow_at(st, [p["hl"], p["hr"]], 26 * sc, (200, 120, 255), 230)


def shadow(st, p, sc, label, a=1.0):
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    figure(g, p, sc, light=(0.4, -0.9), body=(40, 30, 70))
    al = g.split()[3].point(lambda v: int(v * 0.8 * a))
    g.putalpha(al)
    glow_at(st, [p["hip"], p["neck"]], 80 * sc, (90, 40, 160), int(120 * a))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(1.5 * K)))
    d = ImageDraw.Draw(st)
    hx, hy = p["head"]
    ell(d, hx - 9 * sc, hy, 4 * sc, 5 * sc, (200, 90, 255, int(255 * a)))
    ell(d, hx + 9 * sc, hy, 4 * sc, 5 * sc, (200, 90, 255, int(255 * a)))


# ---------------------------------------------------------------- the temptations
def phone(st, x, y, z, rot=0.0, smash=0.0):
    w, h = 70 * z, 130 * z
    lay = Image.new("RGBA", (int(w * 2 * K), int(h * 2 * K)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ox, oy = w * K / 2, h * K / 2
    ld.rounded_rectangle((ox, oy, ox + w * K, oy + h * K), int(12 * z * K), (20, 20, 28, 255))
    ld.rounded_rectangle((ox + 5 * z * K, oy + 6 * z * K, ox + w * K - 5 * z * K, oy + h * K - 6 * z * K), int(8 * z * K), (90, 150, 255, 255))
    ld.rounded_rectangle((ox + 9 * z * K, oy + 26 * z * K, ox + w * K - 9 * z * K, oy + 50 * z * K), int(4 * z * K), (245, 245, 250, 255))
    ell(ld, (ox / K) + w - 10 * z, (oy / K) + 14 * z, 9 * z, 9 * z, (240, 60, 60, 255))
    if smash > 0:
        rng = np.random.default_rng(3)
        for _ in range(9):
            a0 = rng.uniform(0, 2 * math.pi)
            cxp, cyp = ox + w * K * 0.5, oy + h * K * 0.4
            ld.line([(cxp, cyp), (cxp + math.cos(a0) * w * K, cyp + math.sin(a0) * w * K)], (255, 255, 255, 255), int(2 * K))
    lay = lay.rotate(math.degrees(rot), resample=Image.BICUBIC)
    glow_at(st, [(x, y)], 110 * z, (110, 160, 255), 120)
    st.alpha_composite(lay, (int(x * K - lay.size[0] / 2), int(y * K - lay.size[1] / 2)))
    d = ImageDraw.Draw(st)
    if smash <= 0:
        PW.spaced(d, x * K, (y - 120 * z) * K, "1 NEW MESSAGE", font(BOLD, int(26 * z * K)), (255, 255, 255, 255), 3)


def couch(d, x, y, z, ang=0.0):
    def R_(px, py):
        return (x + (px * math.cos(ang) - py * math.sin(ang)) * z, y + (px * math.sin(ang) + py * math.cos(ang)) * z)
    poly(d, [R_(-110, 0), R_(110, 0), R_(110, -60), R_(-110, -60)], (150, 60, 70, 255))
    poly(d, [R_(-110, -60), R_(110, -60), R_(110, -120), R_(-110, -120)], (170, 72, 84, 255))
    poly(d, [R_(-130, 0), R_(-100, 0), R_(-100, -90), R_(-130, -90)], (130, 50, 60, 255))
    poly(d, [R_(100, 0), R_(130, 0), R_(130, -90), R_(100, -90)], (130, 50, 60, 255))
    poly(d, [R_(-90, -60), R_(-5, -60), R_(-5, -75), R_(-90, -75)], (200, 100, 110, 255))
    poly(d, [R_(5, -60), R_(90, -60), R_(90, -75), R_(5, -75)], (200, 100, 110, 255))


def tv(st, x, y, z, smash=0.0, rot=0.0):
    w, h = 220 * z, 140 * z
    lay = Image.new("RGBA", (int(w * 1.6 * K), int(h * 1.8 * K)), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ox, oy = w * 0.3 * K, h * 0.4 * K
    ld.rounded_rectangle((ox, oy, ox + w * K, oy + h * K), int(10 * z * K), (14, 14, 20, 255))
    ld.rounded_rectangle((ox + 8 * z * K, oy + 8 * z * K, ox + w * K - 8 * z * K, oy + h * K - 8 * z * K), int(6 * z * K), (30, 40, 90, 255))
    f = font(BOLD, int(22 * z * K))
    PW.spaced(ld, ox + w * K / 2, oy + h * K * 0.22, "NEXT EPISODE", f, (255, 255, 255, 255), 2)
    cxp, cyp = ox + w * K / 2, oy + h * K * 0.62
    ld.polygon([(cxp - 14 * z * K, cyp - 18 * z * K), (cxp - 14 * z * K, cyp + 18 * z * K), (cxp + 20 * z * K, cyp)], (240, 60, 60, 255))
    PW.spaced(ld, ox + w * K / 2, oy + h * K * 0.78, "IN 5 SECONDS", font(BOLD, int(14 * z * K)), (200, 200, 220, 255), 2)
    if smash > 0:
        for a0 in np.linspace(0, 2 * math.pi, 8, endpoint=False):
            ld.line([(cxp, cyp), (cxp + math.cos(a0) * w * K * 0.6, cyp + math.sin(a0) * h * K * 0.6)], (255, 255, 255, 255), int(3 * K))
    lay = lay.rotate(math.degrees(rot), resample=Image.BICUBIC)
    glow_at(st, [(x, y)], 160 * z, (80, 110, 255), 110)
    st.alpha_composite(lay, (int(x * K - lay.size[0] / 2), int(y * K - lay.size[1] / 2)))


def pizza(d, x, y, z):
    poly(d, [(x - 70 * z, y), (x + 70 * z, y), (x + 70 * z, y - 18 * z), (x - 70 * z, y - 18 * z)], (200, 150, 90, 255))
    poly(d, [(x - 60 * z, y - 18 * z), (x + 60 * z, y - 18 * z), (x, y - 110 * z)], (240, 190, 80, 255))
    for px, py in ((-20, -40), (15, -55), (0, -80), (25, -30)):
        ell(d, x + px * z, y + py * z, 9 * z, 9 * z, (200, 60, 50, 255))
    rrect(d, (x + 80 * z, y - 90 * z, x + 120 * z, y), 6 * z, (210, 40, 40, 255))
    rrect(d, (x + 84 * z, y - 60 * z, x + 116 * z, y - 36 * z), 3 * z, (245, 245, 245, 255))


def alarm(d, x, y, z):
    ell(d, x, y, 60 * z, 60 * z, (230, 60, 60, 255))
    ell(d, x, y, 48 * z, 48 * z, (250, 248, 240, 255))
    line(d, [(x, y), (x, y - 34 * z)], (20, 20, 24, 255), 5 * z)
    line(d, [(x, y), (x + 24 * z, y + 6 * z)], (20, 20, 24, 255), 5 * z)
    ell(d, x - 40 * z, y - 56 * z, 18 * z, 18 * z, (230, 60, 60, 255))
    ell(d, x + 40 * z, y - 56 * z, 18 * z, 18 * z, (230, 60, 60, 255))
    PW.spaced(d, x * K, (y - 120 * z) * K, "5 MORE MINUTES", font(BOLD, int(26 * z * K)), (255, 255, 255, 255), 3)


def magic_beam(st, a, b, z, k=1.0):
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    pts = [(lerp(a[0], b[0], u) + 12 * z * math.sin(u * 20), lerp(a[1], b[1], u) - 60 * z * math.sin(u * math.pi)) for u in np.linspace(0, k, 24)]
    gd.line([(x * K, y * K) for x, y in pts], (200, 120, 255, 220), int(10 * z * K), joint="curve")
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(8 * K)))
    ImageDraw.Draw(st).line([(x * K, y * K) for x, y in pts], (240, 220, 255, 255), int(3 * z * K), joint="curve")


def label(d, p, s, col, z):
    hx, hy = p["head"]
    PW.spaced(d, hx * K, (hy - 64 * z) * K, s, font("Inter-SemiBold.otf", int(22 * z * K)), col + (255,), 4)


def counter(im, n, col=(246, 246, 250)):
    dd = ImageDraw.Draw(im)
    PW.spaced(dd, W / 2, 84, "STEP", font("Inter-SemiBold.otf", 28), (210, 214, 230, 255), 8)
    PW.spaced(dd, W / 2, 122, f"{n}/1000", font(BOLD, 104), col + (255,), 4)


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.45 + 0.65 * np.exp(-(((_xx - 540) / 700) ** 2 + ((_yy - 1000) / 1050) ** 2)))[..., None]


def finish(st, n=None, ncol=(246, 246, 250), words=()):
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    im = Image.fromarray(hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=165)).convert("RGBA")
    if n is not None:
        counter(im, n, ncol)
    for y, s, col, size in words:
        text(im, W / 2, y, s, size, col=col)
    return brand.tag(im)


# ---------------------------------------------------------------- design board: the key moments
def shot(kind):
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    hx = 1200.0
    c = (hx + 170, stair_y(hx) - 210, 1.25)
    z = c[2]
    sc = S * z
    sky(st, c, 1.0)
    stairs(st, c)
    d = ImageDraw.Draw(st)
    dx = hx + 330       # DISTRACTION, higher up the stairs
    if kind in ("phone", "couch", "tv", "fear"):
        cz = c
        pd_ = move_pose("018/18_11", 9.55 if kind != "fear" else 2.2, dx, cz, sc * 0.92, f=-1)
        if kind == "fear":
            pd_ = move_pose("079/79_70", 2.4, dx, cz, sc * 0.92, f=-1)
        distraction(st, pd_, sc * 0.92, "laugh" if kind == "fear" else "smug", 1.0)
        label(ImageDraw.Draw(st), pd_, "DISTRACTION", (200, 160, 255), z)
    if kind == "phone":
        p = move_pose("111/111_19", 1.25, hx, c, sc)
        hero(st, p, sc)
        fx, fy = p["hr"] if p["hr"][0] > p["hl"][0] else p["hl"]
        phone(st, fx + 40 * z, fy - 10 * z, z, rot=0.4, smash=1.0)
        rng = np.random.default_rng(1)
        for _ in range(26):
            a0, r = rng.uniform(-1.2, 1.2), rng.uniform(40, 180) * z
            sx_, sy_ = fx + 40 * z + math.cos(a0) * r, fy + math.sin(a0) * r
            poly(ImageDraw.Draw(st), [(sx_, sy_), (sx_ + 8 * z, sy_ + 3 * z), (sx_ + 3 * z, sy_ + 10 * z)], (190, 220, 255, 255))
        label(ImageDraw.Draw(st), p, "DISCIPLINE", (246, 200, 90), z)
        return finish(st, 1, words=())
    if kind == "couch":
        p = move_pose("127/127_25", 0.85, hx + 20, c, sc)
        dd = ImageDraw.Draw(st)
        cx_ = hx + 40
        sx, sy = to_screen(cx_, stair_y(cx_) + 4, c)
        couch(dd, sx, sy, z, ang=-math.atan(RISE / RUN))
        p = {j: (x, y - 120 * z) for j, (x, y) in p.items()}
        hero(st, p, sc)
        label(ImageDraw.Draw(st), p, "DISCIPLINE", (246, 200, 90), z)
        return finish(st, 214)
    if kind == "tv":
        p = move_pose("113/113_13", 8.05, hx, c, sc)
        hero(st, p, sc)
        fx, fy = p["fr"] if p["fr"][1] < p["fl"][1] else p["fl"]
        tv(st, fx + 90 * z, fy - 20 * z, z, smash=1.0, rot=0.3)
        label(ImageDraw.Draw(st), p, "DISCIPLINE", (246, 200, 90), z)
        return finish(st, 431)
    if kind == "fear":
        p = move_pose("104/104_13", 1.0, hx, c, sc)
        hero(st, p, sc, "shocked")
        for j, (nm, off) in enumerate((("FEAR", -90), ("DOUBT", 70))):
            q = move_pose("079/79_73", 2.0 + j, hx + off, c, sc * 0.95, f=1 if off < 0 else -1)
            shadow(st, q, sc * 0.95, nm)
            label(ImageDraw.Draw(st), q, nm, (190, 140, 255), z)
        dd = ImageDraw.Draw(st)
        PW.spaced(dd, (to_screen(dx, 0, c)[0] - 40) * K, (to_screen(0, stair_y(dx), c)[1] - 330 * z) * K, "HAHAHA", font(BOLD, int(48 * K)),
                  (255, 255, 255, 255), 3)
        return finish(st, 612, ncol=(240, 80, 70))
    if kind == "boss":
        hx2 = 2600.0
        c = (hx2 + 120, stair_y(hx2) - 220, 1.35)
        z = c[2]
        sc = S * z
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
        sky(st, c, 2.0)
        stairs(st, c, x_top=hx2 + 420)
        gold_door(st, c, hx2 + 380)
        pd_ = move_pose("090/90_18", 0.9, hx2 + 140, c, sc, f=-1)
        distraction(st, pd_, sc, "shocked", 1.0)
        p = move_pose("013/13_17", 17.4, hx2, c, sc)
        hero(st, p, sc, "determined")
        hand = p["hr"] if p["hr"][0] > p["hl"][0] else p["hl"]
        glow_at(st, [hand], 70 * z, (255, 230, 160), 230)
        label(ImageDraw.Draw(st), p, "DISCIPLINE", (246, 200, 90), z)
        return finish(st, 999)
    # the end: through the gold door
    hx2 = 2900.0
    c = (hx2 + 60, stair_y(hx2) - 260, 1.1)
    z = c[2]
    sc = S * z
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    sky(st, c, 3.0)
    stairs(st, c, x_top=hx2 + 100)
    gold_door(st, c, hx2 + 80)
    p = climb_pose(hx2 + 40, c, sc)
    hero(st, p, sc, "happy")
    return finish(st, 1000, ncol=GOLD, words=((330, "IT NEVER STOPS.", (246, 240, 226), 84), (430, "NEITHER DID HE.", GOLD, 84)))


def main():
    os.makedirs(os.path.join(HERE, "thousand"), exist_ok=True)
    if "--design" in sys.argv:
        kinds = ["phone", "couch", "tv", "fear", "boss", "end"]
        sheet = Image.new("RGB", (360 * 3, 640 * 2))
        for j, k in enumerate(kinds):
            im = shot(k).convert("RGB").resize((360, 640), Image.LANCZOS)
            sheet.paste(im, ((j % 3) * 360, (j // 3) * 640))
        p = os.path.join(HERE, "thousand", "design.png")
        sheet.save(p)
        print(p)


if __name__ == "__main__":
    main()
