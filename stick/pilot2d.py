#!/usr/bin/env python3
"""TOLD HE'D NEVER FLY, HE BECAME CAPTAIN (hand-drawn 2D) - portrait 1080x1920, ~24 s.

The same idea and beats as the owner's reference, redrawn as a rich 2D illustration: every set is painted in layers
(gradients, glows, props, light), every figure is the channel's shaded white figure driven by real CMU mocap.

1 SCHOOL     "HE WANTED TO FLY." Paper plane. "YOU? A PILOT? NEVER." / "HA HA HA". Stamped on. He crawls to it.
2 STUDY      night, flight manuals, a plane's lights in the window.
3 HANGAR     "PAYING FOR FLIGHT LESSONS." He washes a plane. A man in a car: "STILL WASHING PLANES?"
4 SIMULATOR  CRASH. Again.
5 HOURS      FLIGHT HOURS 1 -> 1,500, a small plane taking off at sunset.
6 CAPTAIN    the hat, confetti.
7 YEARS LATER the terminal, his son by the hand, the son holds a paper plane.
8 STORM      lightning, the cockpit, the landing in the rain.
9 GATE 12    "DAD, CAN I BE A PILOT?"
END HE NEVER ARGUED. / HE JUST TOOK OFF.

    python3 stick/pilot2d.py --stills [t ...]   -> stick/pilot2d/stills.png
    python3 stick/pilot2d.py stick/pilot2d.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import tryagain2 as T2  # noqa
import race as R  # noqa
import rooftop as RT  # noqa
import brand  # noqa
from mocap import SEG  # noqa
from compare import ell, line, rrect, poly, figure, K, W, H, BODY  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, write_wav  # noqa
from money_chars import face, GOLD  # noqa
from money import put, track  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "pilot2d"
FPS, SR, SPEED = 30, 44100, 1.15
BOLD = R.BOLD
INK = (20, 20, 28)

DUR = [4.2, 2.4, 3.0, 3.2, 3.2, 2.6, 2.6, 3.4, 3.2]
STARTS = [sum(DUR[:i]) for i in range(len(DUR))]
VDUR = sum(DUR)
NF = int(round(VDUR / SPEED * FPS))
T_END_TXT = VDUR - 3.0

IDLE, SITC, TYPEC, SADC, JOY, MOP, KNEEL, WALKC, RUNC, GETUP, DIVEC, LAUGH = (
    "079/79_73", "013/13_04", "079/79_85", "079/79_71", "079/79_69", "014/14_13", "023/23_03", "007/07_01", "009/09_01",
    "140/140_01", "090/90_16", "079/79_70")


# ================================================================== drawing toolkit
def A(c, a=255):
    return tuple(c) + (a,)


def tint(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def mix(a, b, t):
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


def grad(st, y0, y1, c0, c1, x0=0, x1=W):
    n = max(2, int((y1 - y0) * K))
    t = np.linspace(0, 1, n, dtype=np.float32)[:, None, None]
    a = np.array(c0, np.float32)[None, None, :] * (1 - t) + np.array(c1, np.float32)[None, None, :] * t
    a = np.broadcast_to(a, (n, max(2, int((x1 - x0) * K)), 3))
    st.paste(Image.fromarray(a.astype(np.uint8)), (int(x0 * K), int(y0 * K)))


def glow(st, x, y, r, col, a, flat=1.0):
    """a soft radial light"""
    w, h = max(8, int(r * 2 * K / 4)), max(8, int(r * 2 * K * flat / 4))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g = np.exp(-(((xx - w / 2) / (w / 4.2)) ** 2 + ((yy - h / 2) / (h / 4.2)) ** 2) / 2)
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = col
    arr[..., 3] = np.clip(g * 255 * a, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, "RGBA").resize((int(r * 2 * K), int(r * 2 * K * flat)), Image.BILINEAR)
    st.alpha_composite(im, (int((x - r) * K), int((y - r * flat) * K)))


def tpoly(st, pts, col, a):
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).polygon([(x * K, y * K) for x, y in pts], fill=A(col, int(a)))
    st.alpha_composite(lay)


def tline(st, p0, p1, col, a, w):
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(lay).line([(p0[0] * K, p0[1] * K), (p1[0] * K, p1[1] * K)], fill=A(col, int(a)), width=int(w * K))
    st.alpha_composite(lay)


def cloud(d, x, y, s, col, a=255):
    for dx, dy, rx, ry in ((0, 0, 70, 26), (-52, 8, 48, 20), (54, 10, 52, 20), (-14, -16, 44, 24), (24, -12, 40, 20)):
        ell(d, x + dx * s, y + dy * s, rx * s, ry * s, A(col, a))


def tr(pts, x, y, s, f=1, tilt=0.0):
    c, sn = math.cos(tilt), math.sin(tilt)
    out = []
    for lx, ly in pts:
        lx, ly = lx * f, ly
        rx, ry = lx * c - ly * sn, lx * sn + ly * c
        out.append((x + rx * s, y + ry * s))
    return out


def lp(d, pts, x, y, s, f, tilt, fill, outline=INK, w=2.0):
    poly(d, tr(pts, x, y, s, f, tilt), A(fill), A(outline) if outline else None, w)


def le(d, cx, cy, rx, ry, x, y, s, f, tilt, fill, outline=INK, w=2.0):
    X, Y = tr([(cx, cy)], x, y, s, f, tilt)[0]
    ell(d, X, Y, rx * s, ry * s, A(fill), A(outline) if outline else None, w)


def cessna(st, x, y, s=1.0, f=1, tilt=0.0, prop=0.0, col=(240, 242, 248), stripe=(206, 56, 56), wheels=True):
    """a high-wing single-engine plane in profile; (x, y) is the middle of the fuselage"""
    d = ImageDraw.Draw(st)
    if wheels:
        for gx, gy, r_ in ((100, 36, 17), (-18, 36, 19)):
            X0, Y0 = tr([(gx, gy)], x, y, s, f, tilt)[0]
            X1, Y1 = tr([(gx + (6 if gx < 0 else 0), gy + 36)], x, y, s, f, tilt)[0]
            line(d, [(X0, Y0), (X1, Y1)], A((90, 94, 110)), 7 * s)
            ell(d, X1, Y1 + 8 * s, r_ * s, r_ * s, A((28, 28, 36)), A((140, 144, 160)), 3 * s)
            ell(d, X1, Y1 + 8 * s, 6 * s, 6 * s, A((170, 174, 190)))
    body = [(158, 2), (150, -10), (132, -26), (92, -38), (38, -44), (-40, -42), (-110, -30), (-176, -14), (-204, -8), (-206, 8),
            (-176, 8), (-100, 24), (-30, 36), (60, 36), (122, 28), (152, 14)]
    lp(d, body, x, y, s, f, tilt, col)
    lp(d, [(-200, -6), (-215, -82), (-246, -86), (-228, -12)], x, y, s, f, tilt, stripe)                      # tail fin
    lp(d, [(-176, -4), (-240, -20), (-244, -8), (-182, 8)], x, y, s, f, tilt, tint(col, 0.88))                  # stabilizer
    lp(d, [(-205, -6), (-176, 8), (-100, 24), (-60, 4), (-130, -14)], x, y, s, f, tilt, tint(col, 0.9), tint(col, 0.5), 1.0)
    lp(d, [(-200, 0), (150, 0), (146, 10), (-196, 10)], x, y, s, f, tilt, stripe, stripe, 1.0)                  # the stripe
    lp(d, [(28, -38), (96, -34), (70, -10), (14, -10)], x, y, s, f, tilt, (92, 142, 196), INK, 2.0)              # glass
    lp(d, [(28, -38), (96, -34), (88, -28), (28, -31)], x, y, s, f, tilt, (170, 210, 240), None, 0.0)
    for sx in (-6, 18):                                                                                         # wing struts
        lp(d, [(sx, -52), (sx + 5, -52), (sx + 18, 28), (sx + 12, 28)], x, y, s, f, tilt, (150, 154, 170), INK, 1.4)
    lp(d, [(-100, -66), (74, -70), (94, -62), (-96, -56)], x, y, s, f, tilt, tint(col, 0.97))                    # the wing
    lp(d, [(-100, -62), (94, -62), (94, -57), (-100, -57)], x, y, s, f, tilt, stripe, stripe, 1.0)
    lp(d, [(120, -24), (160, -12), (162, 14), (124, 18)], x, y, s, f, tilt, tint(col, 0.8))                       # cowling
    X, Y = tr([(166, 0)], x, y, s, f, tilt)[0]
    ell(d, X, Y, 10 * s, 14 * s, A((210, 70, 60)), A(INK), 2)
    a = prop * 38.0
    ry = 76 * abs(math.cos(a)) * s + 6 * s
    ell(d, X + 6 * s * f, Y, 5 * s, ry, A((200, 206, 222), 120))
    line(d, [(X + 6 * s * f, Y - ry), (X + 6 * s * f, Y + ry)], A((40, 44, 60), 200), 5 * s)
    X, Y = tr([(-30, -16)], x, y, s, f, tilt)[0]
    d.text((X * K - 18 * s * K, Y * K - 8 * s * K), "N27", font=font(BOLD, int(18 * s * K)), fill=A((60, 70, 100)))


def airliner(st, x, y, s=1.0, f=1, tilt=0.0, lights=0.0):
    d = ImageDraw.Draw(st)
    body = [(330, 8), (312, -18), (260, -44), (140, -54), (-200, -54), (-330, -40), (-380, -20), (-390, 14), (-330, 26), (-200, 46), (140, 46), (270, 34)]
    for gx in (170, -90, -110):
        X0, Y0 = tr([(gx, 40)], x, y, s, f, tilt)[0]
        X1, Y1 = tr([(gx, 80)], x, y, s, f, tilt)[0]
        line(d, [(X0, Y0), (X1, Y1)], A((90, 94, 110)), 6 * s)
        ell(d, X1, Y1 + 8 * s, 15 * s, 15 * s, A((28, 28, 36)), A((140, 144, 160)), 3 * s)
    lp(d, [(-300, -40), (-380, -150), (-410, -150), (-370, -34)], x, y, s, f, tilt, (34, 64, 140))                # tail fin
    lp(d, [(-330, 12), (-440, -8), (-440, 6), (-350, 26)], x, y, s, f, tilt, (210, 214, 226))
    lp(d, body, x, y, s, f, tilt, (236, 240, 248))
    lp(d, [(-390, 14), (-330, 26), (-200, 46), (140, 46), (270, 34), (270, 18), (-330, 8)], x, y, s, f, tilt, (60, 100, 170), None, 0)
    lp(d, [(40, 2), (-130, 2), (-230, 96), (-150, 98)], x, y, s, f, tilt, (186, 192, 212))                         # wing
    le(d, 10, 46, 46, 18, x, y, s, f, tilt, (206, 210, 224))                                                        # engine
    le(d, 56, 46, 8, 16, x, y, s, f, tilt, (60, 66, 90))
    for i in range(18):
        le(d, -250 + i * 28, -18, 5.5, 7, x, y, s, f, tilt, (60, 84, 130), None, 0)
    lp(d, [(300, -30), (250, -40), (240, -24), (298, -14)], x, y, s, f, tilt, (60, 84, 130), INK, 1.5)             # cockpit glass
    X, Y = tr([(-380, -118)], x, y, s, f, tilt)[0]                                                                  # the tail logo: a paper plane
    poly(d, [(X - 14 * s * f, Y), (X + 22 * s * f, Y - 10 * s), (X + 6 * s * f, Y + 14 * s)], A((255, 255, 255)), A(INK), 1.5)
    nav = (math.sin(lights * 7) > 0)
    X, Y = tr([(-200, -216 * 0.2 - 0)], x, y, s, f, tilt)[0]
    for (lx, ly), col in (((-420, -150), (255, 70, 70)), ((-150, 98), (255, 70, 70)), ((-150, 98), (80, 255, 130))):
        if nav:
            Xn, Yn = tr([(lx, ly)], x, y, s, f, tilt)[0]
            glow(st, Xn, Yn, 38 * s, col, 0.8)


def person(st, p, s, f, expr="neutral", cap=None, body=BODY, t=0.0, shirt=None, pants=None):
    figure(st, p, s, body=body)
    d = ImageDraw.Draw(st)
    if shirt:
        nx, ny = p["neck"]
        hx, hy = p["hip"]
        w_ = 30 * s
        poly(d, [(nx - w_ / 2, ny), (nx + w_ / 2, ny), (hx + w_ / 2, hy + 6), (hx - w_ / 2, hy + 6)], A(shirt))
        for sd in "lr":
            line(d, [p["neck"], p["e" + sd]], A(shirt), 21 * s)
    if pants:
        for sd in "lr":
            line(d, [p["hip"], p["k" + sd], p["f" + sd]], A(pants), 21 * s)
    face(d, p, expr, f, t)
    hx, hy = p["head"]
    R_ = 31 * s
    if cap == "red":
        pts = [(hx + math.cos(a) * R_ * 1.06, hy - 2 * s - math.sin(a) * R_ * 1.0) for a in np.linspace(0, math.pi, 18)]
        poly(d, pts, A((208, 46, 52)), A((80, 14, 18)), 2.0)
        poly(d, [(hx + f * R_ * 0.5, hy - R_ * 0.18), (hx + f * R_ * 1.7, hy - R_ * 0.02), (hx + f * R_ * 1.7, hy + R_ * 0.16), (hx + f * R_ * 0.5, hy + R_ * 0.12)], A((160, 30, 38)), A((80, 14, 18)), 1.6)
    elif cap == "captain":
        poly(d, [(hx - R_ * 1.12, hy - R_ * 0.7), (hx + R_ * 1.12, hy - R_ * 0.7), (hx + R_ * 0.98, hy - R_ * 1.5), (hx - R_ * 0.98, hy - R_ * 1.5)], A((244, 246, 250)), A(INK), 2.0)
        poly(d, [(hx - R_ * 1.12, hy - R_ * 0.7), (hx + R_ * 1.12, hy - R_ * 0.7), (hx + R_ * 1.12, hy - R_ * 0.44), (hx - R_ * 1.12, hy - R_ * 0.44)], A((26, 30, 48)), A(INK), 1.6)
        ell(d, hx, hy - R_ * 0.57, R_ * 0.2, R_ * 0.15, A((240, 196, 80)))
        poly(d, [(hx - R_ * 0.9 * 0 + f * R_ * 0.5, hy - R_ * 0.46), (hx + f * R_ * 1.5, hy - R_ * 0.42), (hx + f * R_ * 1.5, hy - R_ * 0.34), (hx + f * R_ * 0.5, hy - R_ * 0.36)], A((20, 22, 34)))


def sline(d, p0, p1, col, w):
    line(d, [p0, p1], A(col), w)


def ik2d(sh, tgt, l1, l2, bend=1.0):
    v = np.array(tgt, float) - np.array(sh, float)
    dist = float(np.linalg.norm(v))
    dist = clamp(dist, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    ang = math.atan2(v[1], v[0])
    a = math.acos(clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1))
    e = (sh[0] + l1 * math.cos(ang + bend * a), sh[1] + l1 * math.sin(ang + bend * a))
    h = (sh[0] + v[0] / max(1e-6, np.linalg.norm(v)) * dist, sh[1] + v[1] / max(1e-6, np.linalg.norm(v)) * dist)
    return e, h


def set_arm(p, side, tgt, s, bend=1.0):
    e, h = ik2d(p["neck"], tgt, SEG["el"] * s, SEG["hl"] * s, bend)
    p = dict(p)
    p["e" + side], p["h" + side] = e, h
    return p


def set_leg(p, side, tgt, s, bend=-1.0):
    kn, ft = ik2d(p["hip"], tgt, SEG["kl"] * s, SEG["fl"] * s, bend)
    p = dict(p)
    p["k" + side], p["f" + side] = kn, ft
    return p


def pose(name, t, x, s, f=1, fl=1420.0, loop=None):
    c = T2.clip(name)
    if loop:
        a, b = loop
        t = a + (t % (b - a))
    return c.pts(t, x0=0.0, floor=fl, scale=s, facing=f, x_lock=x)


def walkp(t, x_of_t, s, f=1, fl=1420.0, clipn=WALKC, a=0.3, b=1.6):
    """locomotion with the foot phase following the distance travelled (no skating)"""
    c = T2.clip(clipn)
    p0, p1 = c.pts(a, 0, fl, s, f), c.pts(b, 0, fl, s, f)
    nat = abs(p1["hip"][0] - p0["hip"][0]) / (b - a)
    x = x_of_t(t)
    xs0 = x_of_t(0.0)
    ph = abs(x - xs0) / max(nat, 1.0)
    return c.pts(a + ph % (b - a), 0, fl, s, f, x_lock=x)


def bubble(st, u, t0, t1, txt, x, y, size=34):
    R.bubble(st, u, t0, t1, txt, x, y, size)


def scribble_lines(d, x0, y0, n, col, gap=14, w=2.0, wd=120):
    for i in range(n):
        line(d, [(x0, y0 + i * gap), (x0 + wd - (i % 3) * 20, y0 + i * gap)], A(col), w)


def window(st, d, x, y0, y1, w_, lit=(252, 206, 128), curtain=True, sill=True, seed=0):
    ell(d, 0, 0, 0, 0, None)
    rrect(d, (x - w_ / 2 - 9, y0 - 9, x + w_ / 2 + 9, y1 + 9), 4, A((232, 224, 210)), A((120, 110, 100)), 2)
    grad(st, y0, y1, lit, tint(lit, 0.85), x - w_ / 2, x + w_ / 2)
    glow(st, x, (y0 + y1) / 2, w_ * 0.9, lit, 0.35)
    line(d, [(x, y0), (x, y1)], A((232, 224, 210)), 5)
    line(d, [(x - w_ / 2, (y0 + y1) / 2), (x + w_ / 2, (y0 + y1) / 2)], A((232, 224, 210)), 5)
    if curtain:
        for sd in (-1, 1):
            poly(d, [(x + sd * w_ / 2, y0), (x + sd * (w_ / 2 - w_ * 0.26), y0), (x + sd * (w_ / 2 - w_ * 0.34), y1), (x + sd * w_ / 2, y1)], A((186, 84, 78)))
    if sill:
        rrect(d, (x - w_ / 2 - 16, y1 + 6, x + w_ / 2 + 16, y1 + 18), 3, A((176, 166, 154)), A((110, 100, 90)), 2)


def brick(d, x0, y0, x1, y1, col, bw=56, bh=22):
    for j, y in enumerate(np.arange(y0, y1, bh)):
        line(d, [(x0, y), (x1, y)], A(tint(col, 0.78)), 1.4)
        off = (j % 2) * bw / 2
        for x in np.arange(x0 + off, x1, bw):
            line(d, [(x, y), (x, y + bh)], A(tint(col, 0.82)), 1.2)


def tree(st, d, x, base, h, seed, col=(48, 108, 64)):
    rg = np.random.default_rng(seed)
    poly(d, [(x - 16, base), (x + 16, base), (x + 10, base - h * 0.55), (x - 10, base - h * 0.55)], A((70, 48, 36)), A(INK), 2)
    for _ in range(11):
        cx, cy = x + rg.uniform(-90, 90), base - h * 0.7 + rg.uniform(-60, 70)
        r_ = rg.uniform(52, 84)
        ell(d, cx, cy, r_, r_ * 0.86, A(tint(col, rg.uniform(0.72, 1.14))))
    glow(st, x - 30, base - h * 0.9, 90, (190, 230, 150), 0.16)


def lamp(st, d, x, base, h, col=(255, 226, 160), flip=1):
    line(d, [(x, base), (x, base - h)], A((46, 50, 66)), 9)
    line(d, [(x, base - h), (x + 52 * flip, base - h + 6)], A((46, 50, 66)), 7)
    ell(d, x + 52 * flip, base - h + 10, 16, 8, A(col))
    glow(st, x + 52 * flip, base - h + 10, 260, col, 0.55)


def vignette_overlay(im):
    return RT.post(im)


# ================================================================== scenes
FL = 1420.0


def s1(st, u):
    d = ImageDraw.Draw(st)
    sc = 1.5
    grad(st, 0, 520, (74, 64, 110), (238, 152, 104))
    for (cx, cy, k_), a in (((200, 180, 1.0), 120), ((700, 120, 1.3), 100), ((930, 260, 0.8), 130), ((420, 300, 0.9), 90)):
        cloud(d, cx + 10 * u, cy, k_, (255, 214, 190), a)
    glow(st, 760, 520, 420, (255, 190, 120), 0.35)
    # the building
    wall = (170, 90, 68)
    poly(d, [(0, 420), (W, 420), (W, 1240), (0, 1240)], A(wall))
    brick(d, 0, 440, W, 1240, wall)
    poly(d, [(0, 396), (W, 396), (W, 440), (0, 440)], A((222, 212, 198)), A((120, 110, 100)), 2)
    for x in (120, 330, 750, 960):
        window(st, d, x, 480, 650, 140, curtain=(x != 330), seed=x)
        window(st, d, x, 760, 950, 140, curtain=(x != 750), seed=x + 7)
    # the door, steps, the clock and the sign
    rrect(d, (430, 880, 650, 1240), 8, A((232, 224, 210)), A((120, 110, 100)), 3)
    grad(st, 896, 1240, (60, 150, 140), (30, 90, 90), 444, 636)
    line(d, [(540, 896), (540, 1240)], A((232, 224, 210)), 8)
    line(d, [(444, 1060), (636, 1060)], A((232, 224, 210)), 6)
    glow(st, 540, 1080, 220, (120, 230, 210), 0.25)
    poly(d, [(400, 1240), (680, 1240), (700, 1270), (380, 1270)], A((190, 184, 192)), A((110, 104, 112)), 2)
    poly(d, [(420, 1214), (660, 1214), (680, 1240), (400, 1240)], A((204, 198, 206)), A((110, 104, 112)), 2)
    ell(d, 540, 560, 64, 64, A((236, 232, 220)), A((110, 100, 90)), 5)
    ell(d, 540, 560, 56, 56, A((250, 248, 240)))
    for i in range(12):
        a = i / 12 * 2 * math.pi
        line(d, [(540 + math.cos(a) * 46, 560 + math.sin(a) * 46), (540 + math.cos(a) * 52, 560 + math.sin(a) * 52)], A(INK), 2)
    am = u * 0.7
    line(d, [(540, 560), (540 + math.cos(am) * 38, 560 + math.sin(am) * 38)], A(INK), 4)
    line(d, [(540, 560), (540 + math.cos(am * 12) * 26, 560 + math.sin(am * 12) * 26)], A(INK), 3)
    rrect(d, (380, 660, 700, 740), 10, A((244, 240, 228)), A((110, 100, 90)), 3)
    d.text((540 * K - 150 * K, 676 * K), "SKYVIEW SCHOOL", font=font(BOLD, int(40 * K)), fill=A((36, 52, 96)))
    # a poster of a plane
    rrect(d, (40, 520, 90, 600), 3, A((244, 230, 180)), A((110, 80, 50)), 2)
    poly(d, [(50, 570), (84, 552), (60, 560)], A((255, 255, 255)), A(INK), 1.5)
    # the yard
    grad(st, 1240, 1300, (160, 156, 164), (130, 128, 140))
    for x in range(0, W, 140):
        line(d, [(x, 1240), (x, 1300)], A((120, 118, 130)), 2)
    grad(st, 1300, H, (78, 80, 96), (34, 36, 50))
    for k_ in range(5):                                                                    # hopscotch
        for i_ in range(2 if k_ in (1, 3) else 1):
            x0 = 640 + i_ * 70 - (35 if k_ in (1, 3) else 0)
            y0 = 1540 + k_ * 56
            poly(d, [(x0, y0), (x0 + 66, y0), (x0 + 74, y0 + 46), (x0 - 8, y0 + 46)], A((236, 206, 110), 200), A((255, 236, 160), 230), 2)
    for r_ in (150, 124):                                                                  # the free-throw arc
        d.arc(((140 - r_) * K, (1700 - r_ * 0.35) * K, (140 + r_) * K, (1700 + r_ * 0.35) * K), 190, 350, fill=A((240, 240, 240), 170), width=int(4 * K))
    # basketball hoop, tree, lamp post, bench, backpack, leaves
    line(d, [(46, 1240), (46, 760)], A((130, 134, 150)), 12)
    rrect(d, (46, 770, 130, 850), 4, A((240, 240, 244)), A((90, 94, 110)), 3)
    rrect(d, (70, 800, 112, 830), 2, A((220, 70, 60), 0), A((220, 70, 60)), 3)
    d.arc((66 * K, 836 * K, 122 * K, 862 * K), 0, 180, fill=A((236, 120, 50)), width=int(5 * K))
    tree(st, d, 1010, 1240, 330, 4)
    lamp(st, d, 960, 1240, 520, flip=-1)
    lamp(st, d, 300, 1240, 520)
    rrect(d, (800, 1170, 980, 1186), 3, A((120, 84, 58)), A(INK), 2)
    rrect(d, (800, 1124, 980, 1138), 3, A((120, 84, 58)), A(INK), 2)
    for bx in (815, 965):
        line(d, [(bx, 1186), (bx, 1240)], A((46, 50, 66)), 7)
    rrect(d, (90, 1456, 170, 1520), 16, A((40, 76, 150)), A(INK), 3)
    rrect(d, (104, 1478, 156, 1500), 6, A((236, 196, 70)), A(INK), 2)
    for j in range(9):
        ell(d, 60 + (j * 117) % 960, 1330 + (j * 63) % 300, 9, 5, A([(200, 140, 70), (180, 90, 60)][j % 2]))
    glow(st, 540, 600, 800, (255, 170, 110), 0.16)
    ex = {}
    s = 1.5
    # the paper plane: thrown at 0.35 s, lands at x = 600, stamped on at 1.9 s
    fly = prog(u, 0.35, 1.3)
    px = lerp(330.0, 600.0, fly)
    py = 1300 - 190 * math.sin(math.pi * min(fly, 1.0)) + 60 * fly * fly
    if u < 1.85:
        ang = -0.25 + 0.55 * fly
        poly(d, tr([(34, 0), (-26, 14), (-14, 0), (-26, -8)], px, py, 1.7, 1, ang), A((250, 250, 254)), A((120, 126, 150)), 2)
        poly(d, tr([(34, 0), (-14, 0), (-26, -8)], px, py, 1.7, 1, ang), A((206, 212, 230)))
    else:
        cr = smooth(prog(u, 1.85, 2.05))
        poly(d, tr([(34, 0), (-26, 14), (-14, 0), (-26, -8)], 600, 1408, 1.7 * (1 - 0.35 * cr), 1, 0.05), A((250, 250, 254)), A((120, 126, 150)), 2)
        d.line([(570 * K, 1404 * K), (630 * K, 1410 * K)], fill=A((170, 176, 196)), width=int(3 * K))
    # the two boys who laugh
    for i, (bx, ph_) in enumerate(((800, 0.0), (940, 0.6))):
        la = smooth(prog(u, 1.0 + 0.3 * i, 1.4 + 0.3 * i))
        p = pose(IDLE, u + ph_, bx, s, -1, FL, loop=(0.3, 2.3))
        sh = math.sin(u * 22 + i * 2) * 4 * la
        p = {j: (v[0], v[1] + (sh if j in ("head", "neck") else 0)) for j, v in p.items()}
        pt = (bx - 120, p["neck"][1] + 20)
        if i == 0:
            stamp = smooth(prog(u, 1.7, 1.95)) * (1 - smooth(prog(u, 2.1, 2.4)))
            p = set_arm(p, "r", (pt[0] * 1 - 60 * la, pt[1] - 20 * la), s, 1.0)
            tgt = (lerp(p["fl"][0], 604, stamp), lerp(p["fl"][1], 1390, stamp) - 40 * stamp * (1 - stamp) * 2)
            p = set_leg(p, "l", tgt, s, -1.0)
        else:
            p = set_arm(p, "r", (bx - 110, p["neck"][1] + 10), s, 1.0)
        person(st, p, s, -1, "laugh" if la > 0.3 else "smug", body=(212, 216, 228), t=u)
        ex["b%d" % i] = p["head"]
    # the boy with the red cap: he throws, watches his plane get crushed, his shoulders drop, his knees give way, and he crawls to it
    hx0 = 250.0
    if u < 2.9:
        p = pose(IDLE, u, hx0, s, 1, FL, loop=(0.3, 2.3))
        thr = clamp((u - 0.2) / 0.28)
        if u < 0.75:
            ang = lerp(-2.6, 0.7, smooth(thr)) if thr > 0 else 1.6
            e = (p["neck"][0] + 42 * s * math.cos(ang), p["neck"][1] + 42 * s * math.sin(ang))
            hnd = (e[0] + 40 * s * math.cos(ang - 0.3 * (1 - thr)), e[1] + 40 * s * math.sin(ang - 0.3 * (1 - thr)))
            p = dict(p)
            p["er"], p["hr"] = e, hnd
        sad = smooth(prog(u, 1.8, 2.3))
        if sad > 0.01:
            p = T2.blend(p, pose(SADC, 1.2, hx0, s, 1, FL), sad)
        col = smooth(prog(u, 2.3, 2.8))
        if col > 0.01:
            p = T2.blend(p, pose(KNEEL, 2.4, hx0 + 20, s, 1, FL), col)
    else:
        t = u - 2.9
        hx = lerp(hx0 + 20, 470.0, smooth(clamp(t / 1.3)))
        four = pose(GETUP, 2.9, hx, s, -1, FL)
        if t < 0.3:
            p = T2.blend(pose(KNEEL, 2.4, hx0 + 20, s, 1, FL), four, smooth(t / 0.3))
        else:
            p = crawl(t, hx, s, 1)
    if u >= 2.3:
        p = grounded(p)
    person(st, p, s, 1, "happy" if u < 1.2 else "sad", cap="red", t=u)
    ex["h"] = p["head"]
    return ex


def grounded(p, fl=FL):
    """put the lowest of hands, knees and feet exactly on the floor"""
    low = max(p[k][1] for k in ("fl", "fr", "hl", "hr", "kl", "kr"))
    return {j: (v[0], v[1] + (fl - low)) for j, v in p.items()}


def crawl(t, x, s, f, fl=FL):
    """hands and knees: the four-point stance inside the real get-up clip, the limbs taking turns"""
    p = pose(GETUP, 2.95, x, s, f, fl)
    return pose(GETUP, 2.9 + 0.25 * (0.5 + 0.5 * math.sin(2 * math.pi * 1.2 * t)), x, s, -f, fl)      # (this clip faces the other way)
    ph = t * 1.5

    def cyc(o):
        return math.sin(2 * math.pi * (ph + o)), max(0.0, math.cos(2 * math.pi * (ph + o))) * 16 * s
    q = dict(p)
    for sd, o in (("l", 0.0), ("r", 0.5)):
        cx, cl = cyc(o)
        hnd = (p["h" + sd][0] + f * 22 * s * cx, p["h" + sd][1] - cl)
        q = set_arm(q, sd, hnd, s, 1.0)
        cx2, cl2 = cyc(o + 0.5)
        ft = (p["f" + sd][0] - f * 20 * s * cx2, p["f" + sd][1] - cl2 * 0.7)
        q = set_leg(q, sd, ft, s, -1.0 * f)
    return q


def s2(st, u):
    d = ImageDraw.Draw(st)
    grad(st, 0, H, (22, 20, 36), (64, 42, 40))
    poly(d, [(0, 1240), (W, 1240), (W, H), (0, H)], A((92, 62, 44)))
    for x in range(-200, W + 200, 150):
        line(d, [(x, 1240), (x - 180, H)], A((74, 50, 36)), 2)
    # the window: night, then dawn, then night again; a plane's lights crossing
    ph_ = (u / DUR[1]) * 3.0
    cols = [(18, 24, 62), (90, 100, 170), (244, 172, 120), (18, 24, 62)]
    i0 = min(int(ph_), 2)
    c_ = mix(cols[i0], cols[i0 + 1], smooth(ph_ - i0))
    rrect(d, (640, 380, 1010, 800), 6, A((226, 218, 204)), A((90, 80, 70)), 3)
    grad(st, 396, 784, c_, tint(c_, 1.5), 656, 994)
    rg = np.random.default_rng(3)
    for _ in range(18):
        ell(d, rg.uniform(670, 980), rg.uniform(410, 700), 2.4, 2.4, A((255, 255, 255), 220))
    ell(d, 880, 470, 26, 26, A((250, 246, 220)))
    ell(d, 892, 466, 22, 22, A(c_))
    lx = 660 + (u * 130) % 330
    glow(st, lx, 560, 28, (255, 80, 80), 0.9)
    glow(st, lx + 22, 562, 24, (90, 255, 140), 0.9)
    line(d, [(825, 396), (825, 784)], A((226, 218, 204)), 6)
    line(d, [(656, 590), (994, 590)], A((226, 218, 204)), 6)
    for sd in (-1, 1):
        poly(d, [(825 + sd * 170, 380), (825 + sd * 120, 380), (825 + sd * 130, 800), (825 + sd * 170, 800)], A((150, 40, 60)))
    # a flight chart, a poster of planes, a shelf with a model plane, a clock
    rrect(d, (80, 400, 560, 700), 6, A((238, 230, 210)), A((90, 70, 50)), 4)
    d.text((120 * K, 418 * K), "FLIGHT PLAN", font=font(BOLD, int(34 * K)), fill=A((70, 56, 44)))
    for (ax, ay, bx, by) in ((120, 640, 250, 560), (250, 560, 380, 590), (380, 590, 520, 480)):
        d.line([(ax * K, ay * K), (bx * K, by * K)], fill=A((206, 56, 56)), width=int(5 * K))
        ell(d, bx, by, 8, 8, A((40, 60, 110)))
    ell(d, 120, 640, 8, 8, A((40, 60, 110)))
    rrect(d, (80, 770, 560, 786), 3, A((110, 80, 54)), A(INK), 2)
    cessna(st, 240, 748, 0.28, 1, 0.1, wheels=False)
    for k_, cl in enumerate(((70, 100, 160), (160, 70, 70), (70, 130, 90), (210, 170, 70))):
        rrect(d, (380 + k_ * 38, 700, 412 + k_ * 38, 770), 3, A(cl), A(INK), 2)
    ell(d, 560, 330, 56, 56, A((236, 232, 220)), A((110, 100, 90)), 5)
    ell(d, 560, 330, 48, 48, A((250, 248, 240)))
    am = u * 4
    line(d, [(560, 330), (560 + math.cos(am) * 34, 330 + math.sin(am) * 34)], A(INK), 4)
    line(d, [(560, 330), (560 + math.cos(am * 12) * 24, 330 + math.sin(am * 12) * 24)], A(INK), 3)
    # the desk, the lamp, the books, the stack of papers
    rrect(d, (180, 1180, 860, 1214), 6, A((126, 84, 56)), A(INK), 3)
    rrect(d, (200, 1214, 840, 1250), 4, A((96, 62, 42)), A(INK), 3)
    for lx_ in (210, 810):
        rrect(d, (lx_ - 18, 1250, lx_ + 18, 1400), 4, A((96, 62, 42)), A(INK), 3)
    line(d, [(740, 1180), (760, 1010), (690, 960)], A((60, 64, 80)), 8)
    poly(d, [(650, 950), (730, 950), (710, 990), (670, 990)], A((70, 74, 90)), A(INK), 2)
    glow(st, 700, 1000, 380, (255, 200, 120), 0.6)
    glow(st, 470, 1110, 520, (255, 190, 110), 0.22)
    for k_, cl in enumerate(((70, 100, 160), (160, 70, 70), (70, 130, 90))):
        rrect(d, (620 - k_ * 6, 1180 - 30 - k_ * 30, 760 - k_ * 6, 1180 - k_ * 30), 3, A(cl), A(INK), 2)
    rrect(d, (240, 1150, 520, 1180), 3, A((240, 236, 222)), A((130, 120, 110)), 2)
    for k_ in range(3):
        line(d, [(260, 1160 + k_ * 7), (500 - k_ * 40, 1160 + k_ * 7)], A((150, 150, 170)), 1.6)
    # a chair and the boy writing
    rrect(d, (150, 1000, 190, 1330), 8, A((110, 70, 50)), A(INK), 3)
    rrect(d, (150, 1300, 360, 1330), 6, A((110, 70, 50)), A(INK), 3)
    s = 1.5
    base = pose(SITC, u, 300, s, 1, 1420.0, loop=(4.6, 7.0))
    up = pose(TYPEC, u, 300, s, 1, 1420.0, loop=(1.0, 3.6))
    dy = up["hip"][1] - base["hip"][1]
    p = dict(base)
    for kk in ("neck", "head", "el", "hl", "er", "hr"):
        p[kk] = (up[kk][0], up[kk][1] - dy)
    p = {j: (v[0], v[1] - 40) for j, v in p.items()}
    person(st, p, s, 1, "determined", cap="red", t=u)
    rrect(d, (180, 1180, 860, 1214), 6, A((126, 84, 56)), A(INK), 3)
    rrect(d, (200, 1214, 840, 1250), 4, A((96, 62, 42)), A(INK), 3)
    return {"h": p["head"]}


def s3(st, u):
    d = ImageDraw.Draw(st)
    grad(st, 0, 760, (46, 36, 76), (200, 108, 96))
    poly(d, [(0, 520), (W, 520), (W, 1230), (0, 1230)], A((92, 84, 120)))
    for x in range(0, W, 36):                                                                   # the ribbed metal wall
        line(d, [(x, 520), (x, 1230)], A((78, 72, 104)), 3)
    for y in (700, 900, 1100):
        line(d, [(0, y), (W, y)], A((66, 60, 90)), 8)
    poly(d, [(0, 440), (W, 440), (W, 520), (0, 520)], A((70, 64, 96)), A(INK), 3)
    for lx in (160, 540, 920):                                                                  # hanging lamps
        line(d, [(lx, 440), (lx, 520)], A((60, 60, 76)), 4)
        poly(d, [(lx - 50, 520), (lx + 50, 520), (lx + 28, 560), (lx - 28, 560)], A((70, 72, 90)), A(INK), 2)
        tpoly(st, [(lx - 28, 560), (lx + 28, 560), (lx + 200, 1230), (lx - 200, 1230)], (255, 226, 170), 30)
        glow(st, lx, 570, 280, (255, 226, 170), 0.5)
    rrect(d, (60, 600, 420, 1230), 6, A((236, 150, 94)), A((150, 130, 150)), 8)               # the big door open to the sunset
    grad(st, 612, 1230, (126, 84, 126), (246, 160, 96), 70, 410)
    ell(d, 240, 1000, 90, 90, A((255, 232, 170), 200))
    glow(st, 240, 1000, 420, (255, 190, 110), 0.5)
    for k_ in range(7):
        ell(d, 90 + k_ * 50, 1226, 5, 3, A((255, 240, 170)))
    d.text((520 * K, 620 * K), "HANGAR 2", font=font(BOLD, int(70 * K)), fill=A((244, 226, 200)))
    # the pegboard with tools, the red toolbox, the tires, the drums, a ladder
    rrect(d, (700, 760, 1020, 1000), 6, A((126, 98, 72)), A(INK), 3)
    for k_ in range(7):
        rrect(d, (720 + k_ * 40, 790 + (k_ % 3) * 30, 738 + k_ * 40, 940), 3, A([(206, 206, 216), (224, 76, 64), (96, 146, 204)][k_ % 3]), A(INK), 2)
    rrect(d, (720, 1090, 920, 1230), 8, A((196, 50, 50)), A(INK), 3)
    rrect(d, (720, 1090, 920, 1112), 6, A((150, 36, 36)), A(INK), 2)
    for k_ in range(3):
        line(d, [(742, 1136 + k_ * 32), (898, 1136 + k_ * 32)], A((140, 30, 30)), 4)
    for k_ in range(3):
        ell(d, 980, 1190 - k_ * 36, 64, 22, A((26, 26, 34)), A((74, 74, 90)), 3)
    for dx in (600, 660):
        rrect(d, (dx - 26, 1130, dx + 26, 1230), 6, A((60, 112, 172)), A(INK), 3)
        line(d, [(dx - 26, 1180), (dx + 26, 1180)], A((40, 80, 130)), 4)
    # the floor: concrete, yellow lines, oil stains
    grad(st, 1230, H, (96, 98, 114), (34, 36, 50))
    poly(d, [(0, 1330), (W, 1330), (W, 1350), (0, 1350)], A((240, 200, 70)))
    ell(d, 380, 1560, 160, 26, A((20, 20, 30), 150))
    for k_ in range(6):
        line(d, [(k_ * 220, 1230), (k_ * 220 - 90, H)], A((74, 76, 92)), 2)
    # the plane, big, with its shadow, and the hose and bucket
    ell(d, 520, 1500, 340, 34, A((10, 10, 20), 140))
    cessna(st, 520, 1210, 1.5, 1, 0.0, prop=u)
    rrect(d, (200, 1400, 290, 1500), 8, A((60, 130, 200)), A(INK), 3)
    ell(d, 245, 1400, 45, 12, A((160, 210, 250)), A(INK), 2)
    pts = [(80 + a * 200, 1500 + 20 * math.sin(a * 7)) for a in np.linspace(0, 1, 16)]
    for a, b in zip(pts, pts[1:]):
        line(d, [a, b], A((60, 150, 96)), 10)
    # the boy scrubs with the real mopping clip; suds fly
    s = 1.5
    ex = {}
    p = pose(IDLE, u, 400, s, 1, 1500.0, loop=(0.3, 2.3))
    p = {j: (v[0] + (30 if j in ('head', 'neck', 'el', 'hl', 'er', 'hr') else 0), v[1]) for j, v in p.items()}
    tgt = (560 + 70 * math.sin(u * 7), 1250 + 18 * math.sin(u * 14))
    p = set_arm(p, "r", tgt, s, 1.0)
    p = set_arm(p, "l", (tgt[0] - 30, tgt[1] + 24), s, 1.0)
    person(st, p, s, 1, "tired", cap="red", t=u)
    ell(d, tgt[0] + 8, tgt[1] - 4, 26, 18, A((250, 226, 90)), A(INK), 3)
    ex["h"] = p["head"]
    for j in range(18):
        a = (u * 1.4 + j * 0.11) % 1.0
        sx_ = 420 + (j * 47) % 380
        sy_ = 1150 + 40 * math.sin(j + u * 3) - 50 * a
        ell(d, sx_, sy_, 12 + 9 * a, 12 + 9 * a, A((255, 255, 255), int(210 * (1 - a))), A((190, 214, 240), int(150 * (1 - a))), 1.6)
    # a man stopping his car: a black car with its lights on, a man at the window
    poly(d, [(780, 1180), (1120, 1180), (1120, 1270), (780, 1270)], A((16, 16, 24)), A((60, 60, 80)), 3)
    poly(d, [(830, 1180), (930, 1100), (1060, 1100), (1100, 1180)], A((24, 26, 40)), A((60, 60, 80)), 3)
    poly(d, [(850, 1176), (936, 1110), (1050, 1110), (1080, 1176)], A((60, 84, 120)))
    for wx in (860, 1050):
        ell(d, wx, 1272, 36, 36, A((8, 8, 12)), A((130, 134, 150)), 4)
        ell(d, wx, 1272, 15, 15, A((160, 164, 180)))
    ell(d, 784, 1226, 14, 10, A((255, 246, 210)))
    glow(st, 784, 1226, 220, (255, 240, 200), 0.7)
    tpoly(st, [(784, 1216), (560, 1190), (560, 1290), (784, 1236)], (255, 240, 200), 50)
    pm = pose(IDLE, u, 950, 1.1, -1, 1240.0, loop=(0.3, 2.3))
    pm = set_arm(pm, "r", (pm["neck"][0] - 70, pm["neck"][1] + 20), 1.1, 1.0)
    person(st, pm, 1.1, -1, "laugh" if u > 1.0 else "smug", body=(214, 218, 230), t=u)
    ex["m"] = pm["head"]
    poly(d, [(780, 1180), (1120, 1180), (1120, 1220), (780, 1220)], A((16, 16, 24)))
    return ex


def screen_horizon(st, d, x0, y0, x1, y1, tilt, level_col=(110, 170, 230)):
    grad(st, y0, y1, level_col, tint(level_col, 1.2), x0, x1)
    cy = (y0 + y1) / 2
    c = math.cos(tilt)
    s_ = math.sin(tilt)
    # the ground, as a big rotated polygon clipped to the screen rectangle
    L = (x1 - x0) * 2
    cx = (x0 + x1) / 2
    ptsg = [(cx - L * c - 0 * s_, cy - L * s_), (cx + L * c, cy + L * s_), (cx + L * c - L * 2 * (-s_), cy + L * s_ + L * 2 * c), (cx - L * c + L * 2 * s_ * (-1) * -1, cy - L * s_ + L * 2 * c)]
    layer = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    poly(ld, [(cx - L * c, cy - L * s_), (cx + L * c, cy + L * s_), (cx + L * c - 3 * L * s_, cy + L * s_ + 3 * L * c), (cx - L * c - 3 * L * s_, cy - L * s_ + 3 * L * c)], A((54, 126, 66)))
    for k_ in range(1, 8):
        yy = k_ * (y1 - y0) / 14
        line(ld, [(cx - L * c - yy * s_ * 0, cy - L * s_ + yy), (cx + L * c, cy + L * s_ + yy)], A((90, 170, 100), 160), 2)
    mask = Image.new("L", st.size, 0)
    ImageDraw.Draw(mask).rectangle((x0 * K, y0 * K, x1 * K, y1 * K), fill=255)
    layer.putalpha(Image.fromarray(np.minimum(np.asarray(layer.split()[3]), np.asarray(mask))))
    st.alpha_composite(layer)


def s4(st, u):
    d = ImageDraw.Draw(st)
    bad = u < 1.2
    grad(st, 0, H, (6, 8, 20), (20, 26, 48))
    poly(d, [(0, 1260), (W, 1260), (W, H), (0, H)], A((24, 28, 44)))
    for k_ in range(18):                                                                         # hazard stripes
        x0 = -200 + k_ * 90
        poly(d, [(x0, 1500), (x0 + 50, 1500), (x0 + 24, 1560), (x0 - 26, 1560)], A((236, 196, 60)) if k_ % 2 == 0 else A((26, 28, 40)))
    for k_ in range(7):
        line(d, [(k_ * 180, 1260), (k_ * 180 - 140, H)], A((38, 44, 66)), 2)
    # equipment racks with blinking LEDs, ceiling lights
    for rx in (40, 150):
        rrect(d, (rx, 500, rx + 96, 1250), 6, A((30, 34, 54)), A((70, 76, 104)), 3)
        for j in range(16):
            cl = [(60, 230, 120), (60, 140, 255), (255, 90, 80)][(j + int(u * 5) + rx) % 3]
            ell(d, rx + 22 + (j % 2) * 40, 530 + j * 42, 5, 5, A(cl))
            glow(st, rx + 22 + (j % 2) * 40, 530 + j * 42, 24, cl, 0.5)
    for lx in (300, 640, 960):
        rrect(d, (lx - 70, 140, lx + 70, 160), 6, A((220, 230, 255)), None, 0)
        glow(st, lx, 150, 360, (170, 200, 255), 0.35)
    # the big wrap screen: the horizon, the HUD
    rrect(d, (330, 380, 1040, 900), 10, A((18, 22, 40)), A((80, 90, 130)), 6)
    screen_horizon(st, d, 350, 400, 1020, 880, (0.7 * smooth(prog(u, 0.2, 1.15))) if bad else 0.0, (110, 170, 230) if not bad else (80, 110, 160))
    for k_ in range(-3, 4):
        d.line([(685 - 40, 640 + k_ * 34 * K / K) if False else (645 * K, (640 + k_ * 34) * K), (725 * K, (640 + k_ * 34) * K)], fill=A((230, 255, 235), 150), width=int(2 * K))
    d.arc((665 * K, 620 * K, 705 * K, 660 * K), 0, 360, fill=A((120, 255, 150), 230), width=int(3 * K))
    if bad:
        glow(st, 685, 640, 90, (255, 60, 60), 0.5 * smooth(prog(u, 0.9, 1.15)))
    # the dash with screens and the yoke
    poly(d, [(300, 1010), (1060, 1010), (1100, 1150), (260, 1150)], A((36, 42, 66)), A((90, 100, 140)), 4)
    for k_, cl in enumerate(((40, 130, 220), (50, 200, 130), (230, 170, 60), (40, 130, 220))):
        rrect(d, (330 + k_ * 170, 1030, 470 + k_ * 170, 1110), 8, A(cl), A(INK), 3)
        glow(st, 400 + k_ * 170, 1070, 110, cl, 0.4)
    # the seat and the boy
    rrect(d, (560, 1040, 610, 1360), 10, A((110, 70, 50)), A(INK), 3)
    rrect(d, (560, 1330, 760, 1362), 8, A((110, 70, 50)), A(INK), 3)
    s = 1.5
    ex = {}
    p = pose(SITC, u, 640, s, 1, 1400.0, loop=(4.6, 7.0))
    yoke = (780, 1040)
    p = set_arm(p, "r", yoke, s, -1.0)
    p = set_arm(p, "l", (yoke[0] - 14, yoke[1] + 12), s, -1.0)
    line(d, [(760, 1180), (790, 1030)], A((30, 30, 40)), 9)
    ell(d, 790, 1030, 28, 10, A((30, 30, 40)))
    person(st, p, s, 1, "nervous" if bad else "determined", cap="red", t=u)
    ex["h"] = p["head"]
    # the instructor behind him
    pi_ = pose(IDLE, u, 380, 1.4, 1, 1420.0, loop=(0.3, 2.3))
    pi_ = set_arm(pi_, "r", (pi_["neck"][0] + 60, pi_["neck"][1] + 30), 1.4, 1.0)
    rrect(d, (pi_["hr"][0] - 14, pi_["hr"][1] - 20, pi_["hr"][0] + 14, pi_["hr"][1] + 20), 3, A((214, 204, 176)), A(INK), 2)
    person(st, pi_, 1.4, 1, "shocked" if 1.2 < u < 1.9 else "neutral", body=(212, 216, 228), t=u)
    if bad and u > 1.0 or 1.15 <= u < 2.1:
        pass
    if 1.15 <= u < 2.1:
        layer = Image.new("RGBA", st.size, (230, 20, 20, int(110 * (1.0 - smooth(prog(u, 1.55, 2.1))))))
        st.alpha_composite(layer)
        for x in range(0, W, 120):
            tline(st, (x, 0), (x, H), (255, 60, 60), 40, 4)
    return ex


def s5(st, u):
    d = ImageDraw.Draw(st)
    grad(st, 0, 1180, (92, 56, 112), (255, 176, 92))
    for rr, al in ((420, 0.26), (260, 0.4), (150, 0.7)):
        glow(st, 640, 640, rr, (255, 226, 150), al)
    ell(d, 640, 640, 70, 70, A((255, 244, 200)))
    for (cx, cy, k_, a) in ((220, 300, 1.4, 70), (820, 220, 1.0, 60), (500, 460, 1.0, 50)):
        cloud(d, cx + 14 * u, cy, k_, (255, 200, 170), a)
    for k_, cl in enumerate(((122, 70, 112), (92, 52, 98), (66, 40, 78))):                         # hills
        pts = [(0, 1260)]
        for x in range(0, W + 60, 60):
            pts.append((x, 1010 + k_ * 70 + 50 * math.sin(x * 0.006 + k_ * 2) + 30 * math.sin(x * 0.017)))
        pts.append((W, 1260))
        poly(d, pts, A(cl))
    for b in range(5):                                                                              # birds
        bx = (200 + b * 150 + u * 40) % W
        by = 380 + 30 * math.sin(b + u * 2)
        d.line([(bx - 12) * K if False else (bx - 12) * K, by * K, bx * K, (by - 8 + 4 * math.sin(u * 9 + b)) * K, (bx + 12) * K, by * K], fill=A((40, 24, 50)), width=int(3 * K))
    grad(st, 1180, 1330, (44, 64, 52), (30, 46, 40))
    poly(d, [(0, 1330), (W, 1330), (W, 1480), (0, 1480)], A((58, 60, 74)))
    grad(st, 1480, H, (30, 34, 44), (14, 16, 24))
    for x in range(-40, W + 140, 140):                                                              # runway dashes and lights
        poly(d, [(x, 1396), (x + 80, 1396), (x + 70, 1410), (x - 10, 1410)], A((236, 230, 206)))
    for x in range(0, W + 90, 90):
        ell(d, x, 1338, 5, 4, A((255, 224, 130)))
        glow(st, x, 1338, 40, (255, 210, 110), 0.7)
        ell(d, x, 1474, 5, 4, A((255, 224, 130)))
        glow(st, x, 1474, 40, (255, 210, 110), 0.7)
    line(d, [(930, 1180), (930, 880)], A((70, 66, 86)), 14)                                       # the tower
    poly(d, [(890, 880), (970, 880), (990, 830), (870, 830)], A((100, 98, 124)), A(INK), 2)
    glow(st, 930, 850, 60, (255, 90, 80), 0.7)
    # the plane: a taxi, a roll, the lift-off
    fly = prog(u, 1.0, 3.0)
    x = lerp(-120.0, 380.0, smooth(prog(u, 0.0, 1.0))) + 1100.0 * fly ** 2
    y = 1296.0 - 560.0 * fly ** 2.2
    tilt = -0.46 * smooth(prog(u, 1.2, 2.2))
    cessna(st, x, y, 1.45, 1, tilt, prop=u * 2, wheels=(y > 1200))
    if y > 1200:
        for j in range(8):
            ell(d, x - 220 - j * 26, 1420 - 6 * j, 22, 8, A((220, 210, 200), int(90 * (1 - j / 8))))
    return {}


def hours_at(u):
    ks = [(0.0, 1), (1.0, 120), (1.9, 555), (2.6, 1272), (3.2, 1500)]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if u <= t1:
            return int(lerp(v0, v1, smooth(clamp((u - t0) / (t1 - t0)))))
    return 1500


def s6(st, u):
    d = ImageDraw.Draw(st)
    grad(st, 0, H, (22, 18, 36), (44, 30, 46))
    for sd in (0, 1):                                                                               # velvet curtains
        for j in range(8):
            x0 = (0 if sd == 0 else 780) + j * 36
            poly(d, [(x0, 0), (x0 + 36, 0), (x0 + 36, 1240), (x0, 1240)], A(tint((150, 28, 48), 0.66 + 0.4 * (j % 2))))
    poly(d, [(0, 0), (W, 0), (W, 90), (0, 90)], A((110, 20, 36)))
    rrect(d, (260, 330, 820, 470), 10, A((18, 24, 56)), A((210, 170, 70)), 6)
    d.text((540 * K - 240 * K, 372 * K), "SKYVIEW AVIATION ACADEMY", font=font(BOLD, int(34 * K)), fill=A((240, 214, 150)))
    airliner(st, 540, 560, 0.5, 1, 0.0)
    for sx in (260, 540, 820):                                                                      # spotlights
        tpoly(st, [(sx - 20, 80), (sx + 20, 80), (sx + 180, 1240), (sx - 180, 1240)], (255, 236, 190), 26)
        glow(st, sx, 1180, 260, (255, 236, 190), 0.35, 0.4)
    grad(st, 1240, H, (86, 60, 52), (40, 28, 30))
    poly(d, [(0, 1240), (W, 1240), (W, 1290), (0, 1290)], A((120, 86, 66)), A(INK), 3)
    for x in range(40, W, 150):
        line(d, [(x, 1290), (x, 1340)], A((210, 170, 70)), 6)
    line(d, [(40, 1330), (W - 40, 1330)], A((150, 30, 46)), 6)
    s = 1.5
    ex = {}
    app = smooth(prog(u, 0.9, 1.3))
    for i, xx in enumerate((120, 250, 830, 960)):
        p = pose(IDLE, u + i * 0.2, xx, s, 1 if xx < 540 else -1, 1240.0, loop=(0.3, 2.3))
        pj = pose(JOY, u + i * 0.18, xx, s, 1 if xx < 540 else -1, 1240.0, loop=(0.9, 2.3))
        p = T2.blend(p, pj, app)
        person(st, p, s, 1 if xx < 540 else -1, "happy", body=(206, 210, 224), t=u)
    # the captain, and the man who gives him the hat
    pc = pose(IDLE, u, 560, 1.55, 1, 1240.0, loop=(0.3, 2.3))
    person(st, pc, 1.55, 1, "happy", cap="red" if u < 1.1 else "captain", shirt=(240, 242, 248), pants=(30, 34, 56), t=u)
    ex["h"] = pc["head"]
    po = lerp(300.0, 430.0, smooth(prog(u, 0.0, 0.9)))
    pp = walkp(u, lambda t: lerp(300.0, 430.0, smooth(prog(t, 0.0, 0.9))), 1.5, 1, 1240.0) if u < 0.9 else pose(IDLE, u, 430, 1.5, 1, 1240.0, loop=(0.3, 2.3))
    if u >= 0.7:
        k_ = smooth(prog(u, 0.7, 1.0))
        pp = set_arm(pp, "r", (pc["head"][0] - 20, lerp(pp["neck"][1] + 40, pc["head"][1] - 70, k_)), 1.5, 1.0)
    person(st, pp, 1.5, 1, "happy", body=(214, 218, 230), shirt=(40, 44, 70), pants=(30, 34, 56), t=u)
    for j in range(80):                                                                             # confetti
        a = (u - 1.1) * 1.3 - j * 0.012
        if a > 0:
            rg = np.random.default_rng(j)
            x = rg.uniform(60, 1020) + 30 * math.sin(j + u * 4)
            y = 120 + 1100 * (a % 1.3) / 1.3 + 20 * math.sin(j)
            cl = [(240, 196, 80), (220, 70, 80), (90, 170, 230), (120, 210, 140)][j % 4]
            poly(d, tr([(-8, -4), (8, -4), (8, 4), (-8, 4)], x, y, 1.0, 1, j + u * 5), A(cl))
    return ex


def terminal(st, d, u, warm=False):
    grad(st, 0, 560, (8, 10, 26), (24, 32, 62))
    poly(d, [(0, 0), (W, 0), (W, 1240), (0, 1240)], A((22, 28, 56)))
    for k_ in range(4):                                                                             # tall windows onto the apron
        x0 = 20 + k_ * 262
        rrect(d, (x0, 230, x0 + 244, 1100), 4, A((100, 110, 150)), None, 0)
        for j, (a, b, c0, c1) in enumerate(((236, 480, (22, 30, 70), (54, 62, 120)), (480, 760, (54, 62, 120), (150, 94, 126)), (760, 1000, (150, 94, 126), (240, 140, 96)), (1000, 1100, (40, 44, 64), (24, 26, 40)))):
            grad(st, a, b, c0, c1, x0 + 6, x0 + 238)
        line(d, [(x0, 230), (x0, 1100)], A((90, 100, 140)), 8)
    for x in range(0, W, 80):
        ell(d, x + 20, 1020, 5, 3, A((255, 226, 150)))
        glow(st, x + 20, 1020, 36, (255, 210, 120), 0.6)
    airliner(st, 480, 900, 0.78, 1, 0.0, lights=u)
    rrect(d, (700, 760, 1100, 860), 8, A((62, 68, 98)), A(INK), 3)                                   # jet bridge
    poly(d, [(700, 760), (640, 740), (640, 880), (700, 860)], A((86, 92, 124)), A(INK), 2)
    poly(d, [(0, 1100), (W, 1100), (W, 1240), (0, 1240)], A((34, 40, 70)))
    for lx in range(100, W, 240):                                                                    # ceiling lights
        rrect(d, (lx - 60, 120, lx + 60, 134), 4, A((226, 234, 255)), None, 0)
        glow(st, lx, 130, 240, (210, 226, 255), 0.45)
    rrect(d, (200, 160, 560, 260), 8, A((10, 14, 30)), A((70, 76, 110)), 4)                           # the board
    for j, ln in enumerate(("21:40 NEW YORK  BOARDING", "21:55 CHICAGO  ON TIME", "22:05 DENVER  DELAYED")):
        d.text((220 * K, (172 + j * 26) * K), ln, font=font(BOLD, int(20 * K)), fill=A((255, 200, 90)))
    rrect(d, (820, 160, 1040, 300), 8, A((255, 206, 130)), A((60, 66, 90)), 5)
    d.text((840 * K, 190 * K), "GATE 12", font=font(BOLD, int(52 * K)), fill=A((50, 40, 30)))
    grad(st, 1240, H, (52, 58, 90), (22, 26, 44))
    for k_ in range(8):
        line(d, [(k_ * 160, 1240), (k_ * 160 - 120, H)], A((70, 78, 116)), 2)
    glow(st, 540, 1300, 600, (150, 170, 255), 0.18, 0.3)
    for sx in (100, 330):                                                                            # seats
        for j in range(3):
            rrect(d, (sx + j * 70, 1160, sx + j * 70 + 60, 1190), 6, A((36, 44, 90)), A(INK), 2)
            rrect(d, (sx + j * 70, 1100, sx + j * 70 + 60, 1164), 8, A((36, 44, 90)), A(INK), 2)
        line(d, [(sx + 30, 1190), (sx + 30, 1240)], A((80, 86, 110)), 6)
    tree(st, d, 40, 1240, 160, 9, (40, 96, 60))


def s7(st, u):
    d = ImageDraw.Draw(st)
    terminal(st, d, u)
    f = lambda t: lerp(100.0, 640.0, smooth(prog(t, 0.0, 2.6)))   # noqa
    s, sk = 1.5, 0.82
    pc = walkp(u, lambda t: f(t) + 130, sk, 1, 1440.0)
    ph = walkp(u, f, s, 1, 1440.0)
    ph = set_arm(ph, "r", (pc["neck"][0] - 6, pc["neck"][1] + 36 * sk), s, 1.0)
    pc = set_arm(pc, "l", (ph["hr"][0], ph["hr"][1]), sk, -1.0)
    person(st, pc, sk, 1, "happy", cap="red", t=u)
    poly(d, tr([(34, 0), (-26, 14), (-14, 0), (-26, -8)], pc["hr"][0] + 10, pc["hr"][1] - 6, 1.2, 1, 0.5), A((250, 250, 254)), A((120, 126, 150)), 1.5)
    person(st, ph, s, 1, "happy", cap="captain", shirt=(240, 242, 248), pants=(30, 34, 56), t=u)
    return {"h": ph["head"]}


def gauge(st, d, x, y, r, kind, u, flash=0.0):
    ell(d, x, y, r + 7, r + 7, A((14, 16, 26)), A((96, 104, 140)), 3)
    ell(d, x, y, r, r, A((20, 24, 38)))
    if kind == "att":                                    # the attitude indicator: the horizon tilting in the storm
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        tl = 0.5 * math.sin(u * 5)
        c, sn = math.cos(tl), math.sin(tl)
        ld.polygon([((x - r * 1.4 * c) * K, (y - r * 1.4 * sn) * K), ((x + r * 1.4 * c) * K, (y + r * 1.4 * sn) * K), ((x + r * 1.4 * c - 2 * r * sn) * K, (y + r * 1.4 * sn + 2 * r * c) * K), ((x - r * 1.4 * c - 2 * r * sn) * K, (y - r * 1.4 * sn + 2 * r * c) * K)], fill=A((150, 100, 56)))
        m = Image.new("L", st.size, 0)
        ImageDraw.Draw(m).ellipse(((x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K), fill=255)
        base = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(base).ellipse(((x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K), fill=A((70, 130, 210)))
        base.alpha_composite(lay)
        base.putalpha(m)
        st.alpha_composite(base)
        line(d, [(x - r * 0.6, y), (x + r * 0.6, y)], A((255, 230, 120)), 3)
    else:
        for i in range(12):
            a = i / 12 * 2 * math.pi
            line(d, [(x + math.cos(a) * r * 0.82, y + math.sin(a) * r * 0.82), (x + math.cos(a) * r * 0.95, y + math.sin(a) * r * 0.95)], A((220, 224, 240)), 2)
        a = (u * (1.5 if kind == "spd" else 0.6) + x) % (2 * math.pi)
        line(d, [(x, y), (x + math.cos(a) * r * 0.7, y + math.sin(a) * r * 0.7)], A((255, 120, 90)), 3)
    glow(st, x, y, r * 2.4, (120, 170, 255), 0.18)


def cockpit(st, u, flash):
    d = ImageDraw.Draw(st)
    ex = {}
    grad(st, 0, H, (8, 10, 20), (16, 20, 36))
    # the overhead panel with its switches
    poly(d, [(160, 220), (1080, 200), (1080, 330), (200, 350)], A((26, 30, 50)), A((70, 78, 112)), 3)
    for r_ in range(2):
        for c_ in range(14):
            cl = [(60, 220, 120), (255, 190, 60), (90, 150, 255), (255, 90, 80)][(c_ + r_ + int(u * 3)) % 4]
            ell(d, 240 + c_ * 58, 250 + r_ * 44, 7, 7, A(cl))
            glow(st, 240 + c_ * 58, 250 + r_ * 44, 28, cl, 0.4)
    # the windshield: a slanted pane onto the storm, a thick frame, a centre post, wipers, rain
    wp = [(500, 420), (1080, 340), (1080, 1120), (500, 1120)]
    layer = Image.new("RGBA", st.size, (0, 0, 0, 0))
    grad(layer, 340, 1120, (22, 28, 54) if not flash else (150, 170, 235), (44, 52, 90) if not flash else (210, 224, 255), 500, 1080)
    m = Image.new("L", st.size, 0)
    ImageDraw.Draw(m).polygon([(x * K, y * K) for x, y in wp], fill=255)
    layer.putalpha(m)
    st.alpha_composite(layer)
    rg = np.random.default_rng(int(u * 9) % 7)
    for j in range(7):
        ell(d, 560 + (j * 91) % 480, 520 + (j * 133) % 520, 150, 46, A((14, 18, 36), 90))
    if flash:
        pts = [(900.0, 340.0)]
        for j in range(1, 8):
            pts.append((pts[-1][0] + rg.uniform(-60, 40), pts[-1][1] + 100))
        for p0, p1 in zip(pts, pts[1:]):
            line(d, [p0, p1], A((250, 250, 255)), 7)
        glow(st, pts[3][0], pts[3][1], 420, (200, 214, 255), 0.5)
    poly(d, [(480, 430), (520, 424), (520, 1140), (480, 1140)], A((20, 22, 36)), A((70, 78, 112)), 3)
    poly(d, [(500, 420), (1080, 340), (1080, 380), (500, 462)], A((20, 22, 36)), A((70, 78, 112)), 3)
    line(d, [(790, 380), (790, 1130)], A((22, 24, 40)), 22)
    for px_ in (640, 930):
        sw = 1.05 + 0.45 * math.sin(u * 11 + px_)
        line(d, [(px_, 1124), (px_ + 150 * math.cos(sw), 1124 - 150 * math.sin(sw))], A((16, 16, 24)), 7)
    r3 = np.random.default_rng(int(u * 40) % 100000)
    for _ in range(90):
        xr, yr = r3.uniform(510, 1070), r3.uniform(430, 1110)
        line(d, [(xr, yr), (xr - 8, yr + 34)], A((176, 196, 236), 150), 2)
    # the glare shield and the instrument panel: round gauges, two screens, the throttle pedestal
    poly(d, [(430, 1120), (1080, 1120), (1080, 1190), (400, 1200)], A((16, 18, 30)), A((70, 78, 112)), 3)
    poly(d, [(400, 1200), (1080, 1190), (1080, 1560), (340, 1560)], A((30, 34, 56)), A((90, 100, 140)), 4)
    for (gx, gy, kd) in ((520, 1290, "att"), (650, 1290, "spd"), (780, 1290, "alt"), (520, 1430, "hdg"), (650, 1430, "alt"), (780, 1430, "spd")):
        gauge(st, d, gx, gy, 46, kd, u, flash)
    for sx_ in (880, 980):
        rrect(d, (sx_ - 40, 1240, sx_ + 40, 1330), 8, A((10, 14, 24)), A((96, 104, 140)), 3)
        for k_ in range(4):
            line(d, [(sx_ - 28, 1256 + k_ * 18), (sx_ + 28 - k_ * 8, 1256 + k_ * 18)], A((90, 240, 150), 220), 3)
        glow(st, sx_, 1285, 70, (80, 230, 140), 0.4)
    for k_ in range(3):
        line(d, [(900 + k_ * 36, 1440), (900 + k_ * 36, 1380 - k_ * 8)], A((190, 194, 210)), 8)
        ell(d, 900 + k_ * 36, 1378 - k_ * 8, 11, 11, A((220, 70, 60) if k_ == 1 else (210, 214, 228)), A(INK), 2)
    # the floor of the cockpit, the seat and the captain
    poly(d, [(0, 1560), (W, 1560), (W, H), (0, H)], A((20, 22, 38)))
    line(d, [(0, 1560), (W, 1560)], A((70, 78, 112)), 4)
    s = 1.85
    p = pose(SITC, u, 270, s, 1, 1560.0, loop=(4.6, 7.0))
    yoke = (480, 1290)
    p = set_arm(p, "r", yoke, s, -1.0)
    p = set_arm(p, "l", (yoke[0] - 8, yoke[1] + 16), s, -1.0)
    hip = p["hip"]
    rrect(d, (hip[0] - 150, hip[1] - 330, hip[0] - 88, hip[1] + 20), 26, A((46, 52, 80)), A(INK), 3)          # the seat back with its headrest
    rrect(d, (hip[0] - 132, hip[1] - 400, hip[0] - 62, hip[1] - 330), 22, A((56, 62, 94)), A(INK), 3)
    rrect(d, (hip[0] - 150, hip[1] - 4, hip[0] + 90, hip[1] + 42), 16, A((52, 58, 88)), A(INK), 3)           # the cushion
    line(d, [(hip[0] - 20, hip[1] + 42), (hip[0] - 20, 1560)], A((70, 76, 104)), 14)
    rrect(d, (hip[0] - 90, 1540, hip[0] + 50, 1566), 6, A((70, 76, 104)), A(INK), 3)
    line(d, [(yoke[0], yoke[1] - 56), (yoke[0], yoke[1] + 56)], A((24, 26, 38)), 14)                          # the yoke wheel
    line(d, [(yoke[0] + 4, yoke[1]), (yoke[0] + 74, yoke[1] + 150)], A((24, 26, 38)), 16)
    person(st, p, s, 1, "determined", cap="captain", shirt=(240, 242, 248), pants=(30, 34, 56), t=u)
    poly(d, [(hip[0] - 60, hip[1] - 250), (hip[0] + 20, hip[1] - 60), (hip[0] + 10, hip[1] - 52), (hip[0] - 66, hip[1] - 244)], A((24, 28, 44), 0), None, 0)
    ex["h"] = p["head"]
    if flash:
        st.alpha_composite(Image.new("RGBA", st.size, (210, 224, 255, 40)))
        glow(st, p["head"][0], p["head"][1], 200, (200, 214, 255), 0.5)
    return ex


def s8(st, u):
    d = ImageDraw.Draw(st)
    flash = 0.0
    for tf, dd in ((0.6, 0.18), (1.5, 0.14), (1.8, 0.1), (2.5, 0.12)):
        if tf <= u < tf + dd:
            flash = 1.0
    ex = {}
    if u < 1.1:                                                                                      # outside: the plane in the storm
        grad(st, 0, H, (16, 20, 34), (54, 62, 90))
        rg = np.random.default_rng(5)
        for j in range(26):
            ell(d, rg.uniform(0, W), rg.uniform(0, H), rg.uniform(180, 340), rg.uniform(60, 130), A((30, 36, 54), 130))
        if flash:
            pts = [(W * 0.74, 0.0)]
            for j in range(1, 9):
                pts.append((pts[-1][0] + rg.uniform(-70, 50), pts[-1][1] + H * 0.09))
            for a, b in zip(pts, pts[1:]):
                line(d, [a, b], A((250, 250, 255)), 7)
            glow(st, pts[3][0], pts[3][1], 500, (200, 214, 255), 0.5)
        airliner(st, 480 + 90 * u, 960 + 14 * math.sin(u * 6), 1.0, 1, 0.06 * math.sin(u * 5), lights=u)
    elif u < 2.2:                                                                                    # the cockpit
        ex = cockpit(st, u, flash)
    else:                                                                                            # the landing in the rain
        grad(st, 0, 1180, (10, 14, 26), (34, 40, 62))
        grad(st, 1180, H, (24, 28, 44), (10, 12, 20))
        for k_ in range(14):
            x = (k_ * 120) % W
            ell(d, x + 60, 1230, 6, 4, A((255, 230, 150)))
            glow(st, x + 60, 1230, 50, (255, 226, 140), 0.7)
        poly(d, [(0, 1280), (W, 1280), (W, 1500), (0, 1500)], A((52, 56, 78)))
        for x in range(-40, W + 140, 140):
            poly(d, [(x, 1380), (x + 80, 1380), (x + 70, 1394), (x - 10, 1394)], A((236, 230, 206)))
        t = (u - 2.2) / 1.2
        x = lerp(-260.0, 560.0, smooth(t))
        y = lerp(1000.0, 1290.0, smooth(clamp(t * 1.15)))
        airliner(st, x, y, 0.95, 1, 0.12 * (1 - t), lights=u)
        glow(st, x + 330, y + 40, 280, (255, 244, 210), 0.5)
        if t > 0.8:
            for j in range(18):
                ell(d, x - 200 + j * 30, 1384, 34, 12, A((200, 210, 230), int(150 * (1 - (t - 0.8) / 0.2))))
    r3 = np.random.default_rng(int(u * 40) % 100000)
    for _ in range(160):
        xr, yr = r3.uniform(0, W), r3.uniform(0, H)
        line(d, [(xr, yr), (xr - 12, yr + 46)], A((176, 196, 236), 110), 1.6)
    if flash and u < 1.1:
        st.alpha_composite(Image.new("RGBA", st.size, (200, 214, 255, 50)))
    return ex


def s9(st, u):
    d = ImageDraw.Draw(st)
    terminal(st, d, u)
    glow(st, 930, 1000, 420, (255, 214, 140), 0.45)
    tpoly(st, [(800, 1240), (1080, 1240), (1080, 560), (800, 600)], (255, 214, 140), 40)
    ex = {}
    s, sk = 1.5, 0.82
    kneel = smooth(prog(u, 0.9, 1.4))
    pd = pose(IDLE, u, 420, s, 1, 1440.0, loop=(0.3, 2.3))
    pk = pose(KNEEL, 2.4, 420, s, 1, 1440.0)
    pd = T2.blend(pd, pk, kneel)
    pc = pose(IDLE, u, 640, sk, -1, 1440.0, loop=(0.3, 2.3))
    pc = set_arm(pc, "r", (pc["neck"][0] - 40, pc["neck"][1] - 20), sk, 1.0)
    person(st, pd, s, 1, "happy", cap="captain", shirt=(240, 242, 248), pants=(30, 34, 56), t=u)
    person(st, pc, sk, -1, "happy", cap="red", t=u)
    poly(d, tr([(34, 0), (-26, 14), (-14, 0), (-26, -8)], pc["hr"][0], pc["hr"][1] - 8, 1.3, -1, 0.4), A((250, 250, 254)), A((120, 126, 150)), 1.5)
    ex["h"] = pd["head"]
    ex["c"] = pc["head"]
    return ex


SCENES = [s1, s2, s3, s4, s5, s6, s7, s8, s9]


def scene_at(t):
    for i in range(len(SCENES) - 1, -1, -1):
        if t >= STARTS[i]:
            return i, t - STARTS[i]
    return 0, t


ZOOM = {1: (1.25, 540, 420), 2: (1.18, 540, 400), 3: (1.15, 540, 420), 5: (1.2, 540, 420), 6: (1.25, 540, 500), 8: (1.25, 540, 500)}


def zoomed(st, z, ax, ay):
    box = (ax * K - ax * K / z, ay * K - ay * K / z, ax * K - ax * K / z + W * K / z, ay * K - ay * K / z + H * K / z)
    return st.crop(tuple(int(v) for v in box)).resize(st.size, Image.BICUBIC)


def frame_im(t):
    i, u = scene_at(t)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    ex = SCENES[i](st, u)
    # speech and the HUD texts live on the 2x layer too
    if i == 0:
        if ex.get("b0"):
            bubble(st, u, 1.0, 2.8, "YOU? A PILOT?", ex["b0"][0] - 70, ex["b0"][1] - 90, 38)
        if ex.get("b1"):
            bubble(st, u, 1.5, 3.2, "HA HA HA", ex["b1"][0] + 60, ex["b1"][1] - 90, 38)
        a = smooth(prog(u, 1.7, 1.9)) * (1 - smooth(prog(u, 2.8, 3.0)))
        if a > 0.02 and ex.get("b0"):
            f_ = font(BOLD, int(60 * K))
            d = ImageDraw.Draw(st)
            tw = f_.getlength("NEVER.")
            d.text((ex["b0"][0] * K - 70 * K - tw / 2, (ex["b0"][1] - 230) * K), "NEVER.", font=f_, fill=A((236, 56, 60), int(255 * a)))
    if i == 2 and ex.get("m"):
        bubble(st, u, 1.0, 2.9, "STILL WASHING PLANES?", min(ex["m"][0] - 30, 700), ex["m"][1] - 90, 38)
    if i == 8 and ex.get("c"):
        bubble(st, u, 0.6, 3.1, "DAD, CAN I BE A PILOT?", min(ex["c"][0] - 30, 700), ex["c"][1] - 110, 38)
    if i in ZOOM:
        st = zoomed(st, *ZOOM[i])
    im = st.resize((W, H), Image.LANCZOS)
    im = vignette_overlay(im)
    d = ImageDraw.Draw(im)
    if i == 0 and t < 2.8:
        a = smooth(prog(t, 0.0, 0.4)) * (1 - smooth(prog(t, 2.5, 2.8)))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        PW.spaced(ld, W / 2 - 70, 170, "HE WANTED TO", font(BOLD, 62), (246, 246, 250, 255), 5)
        PW.spaced(ld, W / 2 + 300, 170, "FLY.", font(BOLD, 62), GOLD + (255,), 5)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        im.alpha_composite(lay)
    cap_ = None
    if i == 2:
        cap_ = ("PAYING FOR FLIGHT LESSONS.", 190, 40, smooth(prog(u, 0.1, 0.4)))
    if i == 4:
        cap_ = None
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle((W / 2 - 200, 110, W / 2 + 200, 250), 22, fill=(10, 10, 16, 220))
        PW.spaced(ld, W / 2, 122, "FLIGHT HOURS", font(BOLD, 30), (230, 230, 236, 255), 6)
        PW.spaced(ld, W / 2, 160, f"{hours_at(u):,}", font(BOLD, 80), GOLD + (255,), 3)
        im.alpha_composite(lay)
    if i == 3 and 1.15 <= u < 2.1:
        a = smooth(prog(u, 1.15, 1.25)) * (1 - smooth(prog(u, 1.7, 2.1)))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(lay), W / 2, 760, "CRASH", font(BOLD, 170), (236, 56, 60, 255), 6)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        im.alpha_composite(lay)
    if i == 5:
        a = smooth(prog(u, 1.2, 1.5))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(lay), W / 2, 1560, "CAPTAIN", font(BOLD, 120), GOLD + (255,), 6)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        im.alpha_composite(lay)
    if i == 6:
        a = smooth(prog(u, 0.1, 0.4)) * (1 - smooth(prog(u, 2.2, 2.6)))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(lay), W / 2, 600, "YEARS LATER...", font(BOLD, 64), (246, 246, 250, 255), 5)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        im.alpha_composite(lay)
    if cap_:
        txt, y, sz, a = cap_
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(lay), W / 2, y, txt, font(BOLD, sz), (246, 246, 250, 255), 4)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        im.alpha_composite(lay)
    if t > T_END_TXT:
        a = smooth(prog(t, T_END_TXT, T_END_TXT + 0.5))
        im.alpha_composite(Image.new("RGBA", im.size, (6, 6, 12, int(110 * a))))
        a2 = smooth(prog(t, T_END_TXT + 0.9, T_END_TXT + 1.4))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        PW.spaced(ld, W / 2, 1560, "HE NEVER ARGUED.", font(BOLD, 62), (214, 222, 240, 255), 5)
        lay2 = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(lay2), W / 2, 1650, "HE JUST TOOK OFF.", font(BOLD, 68), GOLD + (255,), 5)
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        lay2.putalpha(lay2.split()[3].point(lambda v: int(v * a2)))
        im.alpha_composite(lay)
        im.alpha_composite(lay2)
    if t > VDUR - 0.5:
        im.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, int(255 * smooth(prog(t, VDUR - 0.5, VDUR))))))
    if t < 0.1:
        im.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, int(255 * (1 - t / 0.1)))))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_im(t)).convert("RGB"))


def render(i):
    return frame(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)
    put(out, track("Crossing the Chasm.mp3", 0.0, VDUR - 3.0), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Reunited.mp3", 10.0, 6.0), STARTS[8] - 0.4, 0.9, fin=1.0, fout=1.6)
    for k in range(10):
        burst(1.2 + 0.18 * k, 0.12, 400, 2600, 0.12, 20 + k)
    burst(STARTS[0] + 1.9, 0.2, 80, 600, 0.5, 31)
    for k in range(40):
        burst(STARTS[1] + 0.1 + 0.05 * k, 0.04, 2500, 8000, 0.05, 40 + k % 9)
    for k in range(14):
        burst(STARTS[2] + 0.2 + 0.2 * k, 0.12, 1500, 6000, 0.12, 60 + k)
    burst(STARTS[3] + 1.15, 0.8, 60, 900, 0.9, 71)
    burst(STARTS[3] + 1.15, 0.5, 2000, 8000, 0.4, 72)
    burst(STARTS[4], 3.0, 80, 500, 0.25, 73)
    for k in range(30):
        burst(STARTS[5] + 1.1 + 0.05 * k, 0.1, 1500, 9000, 0.08, 80 + k % 5)
    for k in range(16):
        burst(STARTS[5] + 0.9 + 0.12 * k, 0.15, 600, 3500, 0.12, 100 + k)
    for tf in (0.6, 1.5, 2.5):
        burst(STARTS[7] + tf, 0.7, 40, 500, 0.8, 120 + int(tf * 10))
    for k in range(80):
        burst(STARTS[7] + 0.04 * k, 0.1, 3000, 9000, 0.05, 140 + k % 7)
    burst(STARTS[7] + 3.1, 0.3, 80, 700, 0.5, 160)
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
                          "-af", f"atempo={SPEED},loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print('Credit: Music: "Crossing the Chasm", "Reunited" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
