#!/usr/bin/env python3
"""THEY CUT THE ROPE - four friends roped together on a night mountain in a snowstorm.
The snow bridge breaks under the last one, the rope catches him... and the friend holding it says SORRY. and cuts it.
He falls to the bottom of the crevasse; they laugh at the edge (HAHAHA). Flashback: BROTHERS. DAY 1. (the photo cracks).
He gets up - the cracks of the fall glow GOLD (kintsugi), a gold aura - leaps wall to wall out of the crevasse, runs and
leaps up the mountain through the storm, leaps over their heads where they gave up, and lands on the summit at sunrise.
The camera pulls out: his gold trail from the bottom of the crevasse to the top.
THEY LEFT HIM AT THE BOTTOM. / HE MET THEM AT THE TOP.

Motion (all CMU): walk 07_01, hang 01_12, knocked back 90_18, get up 140_01, running leap 49_04 (air stretched), run 09_01,
laugh 79_70 / 14_18 / 13_14, scared 79_73, joy 79_69.

    python3 stick/cutrope.py --stills [t ...]   -> stick/cutrope/stills.png
    python3 stick/cutrope.py stick/cut-rope.mp4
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
import hq  # noqa
import brand  # noqa
import race as R  # noqa
from compare import ell, line, rrect, poly, figure, place, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, outfit, S, GOLD  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip  # noqa

FPS, SR = 30, 44100
SPEED = 1.08
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"

WALK, WALK_A, WALK_P, WALK_STRIDE = "007/07_01", 0.3, 1.2, 216.0
RUN, RUN_A, RUN_P, RUN_STRIDE = "009/09_01", 0.30, 0.742, 430.0
HANG, FALLC, GETUP = "001/01_12", "090/90_18", "140/140_01"
SCARED, JOY = "079/79_73", "079/79_69"
LAUGHS = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)]
LOW = 107.0          # hip height of a standing figure (world units)

# ---------------------------------------------------------------- the mountain (world units, y down)
BOT = 1400.0         # crevasse bottom
CRV0, CRV1 = 0.0, 300.0
# the ridge, left to right: gentle ramps (they walk) and steep rock steps (only he can leap them)
RIDGE = [(CRV1, 0), (780, 0), (880, -40), (905, -180), (930, -330), (1100, -350), (1300, -400), (1560, -500),
         (1590, -640), (1640, -800), (1800, -830), (1960, -880), (2160, -930), (2172, -1100), (2195, -1300),
         (2380, -1340), (2600, -1440), (2625, -1620), (2680, -1820), (2860, -1860), (2885, -2020), (2930, -2160),
         (3050, -2210), (3150, -2300), (3260, -2230), (3420, -2120), (3700, -1800), (4100, -1300), (4700, -600), (5400, 0)]
_RX = np.array([p[0] for p in RIDGE])
_RY = np.array([p[1] for p in RIDGE])
PEAK = (3150.0, -2300.0)
LEDGES = [(225, 300, 950), (0, 78, 500)]      # rock shelves on the crevasse walls (x0, x1, y)


def ground(x):
    if x < CRV0:
        return 0.0
    if x < CRV1:
        return BOT
    return float(np.interp(x, _RX, _RY))


# ---------------------------------------------------------------- the story (story seconds)
S_COLL, S_CATCH = 0.45, 0.85
S_SORRY0, S_SORRY1 = 1.25, 2.35
S_GLINT, S_SNAP = 2.45, 2.7
S_LAND = 3.55
S_LAUGH0, S_LAUGH1 = 3.95, 5.3
S_FB = 5.3
S_UP0, S_UP1 = 5.4, 7.0
S_POWER = 7.05       # the gold flares up
S_STORM0, S_SLOPE0 = 11.0, 12.4
GETUP_F = 1
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05   # running leap: drive .. takeoff .. air (split) .. landed
TC, TL = 0.2, 0.22   # crouch and landing durations (s)

# the climb: runs and leaps. ("run", t0, t1, x0, x1) | ("leap", t0, (x0, y0), (x1, y1), apex height, air time)
PLAN = [("walk", S_UP1, 7.5, 215, 215),
        ("leap", 7.5, (215, BOT), (262, 950), 140, 0.55),
        ("leap", None, (262, 950), (40, 500), 140, 0.55),
        ("leap", None, (40, 500), (430, 0), 170, 0.62),
        ("run", None, 11.0, 430, 760),
        ("run", S_SLOPE0, 12.75, 680, 860),
        ("leap", 12.75, (860, None), (1080, None), 150, 0.5),
        ("run", None, 14.3, 1080, 1520),
        ("leap", 14.3, (1520, None), (1720, None), 160, 0.5),
        ("run", None, 15.55, 1720, 1890),
        ("leap", 15.55, (1890, None), (2330, None), 300, 0.95),     # over their heads
        ("run", None, 17.25, 2330, 2560),
        ("leap", 17.25, (2560, None), (2800, None), 200, 0.58),
        ("leap", None, (2800, None), (3010, None), 170, 0.55),
        ("leap", None, (3010, None), (PEAK[0] - 8, None), 150, 0.6)]


def _build_plan():
    segs, t = [], None
    for sg in PLAN:
        if sg[0] in ("run", "walk"):
            k, t0, t1, x0, x1 = sg
            t0 = t if t0 is None else t0
            segs.append((k, t0, t1, x0, x1))
            t = t1
        else:
            _, t0, (x0, y0), (x1, y1), h, ta = sg
            t0 = t if t0 is None else t0
            y0 = ground(x0) if y0 is None else y0
            y1 = ground(x1) if y1 is None else y1
            segs.append(("leap", t0, t0 + TC + ta + TL, (x0, y0), (x1, y1), h, ta))
            t = t0 + TC + ta + TL
    return segs


SEGS = _build_plan()
LANDS = [(sg[1] + TC + sg[6], sg[4]) for sg in SEGS if sg[0] == "leap"]     # (time, (x, y))
TAKEOFFS = [(sg[1] + TC, sg[3]) for sg in SEGS if sg[0] == "leap"]
S_OVER = [sg for sg in SEGS if sg[0] == "leap" and sg[5] == 300][0]
S_OVER0, S_OVER1 = S_OVER[1] + TC, S_OVER[1] + TC + S_OVER[6]
S_TOPLAND = LANDS[-1][0]
S_PEAK = S_TOPLAND + TL
S_SUN = S_TOPLAND - 0.05
S_PULL = S_PEAK + 1.0
S_LINE1, S_LINE2 = S_PULL + 1.0, S_PULL + 1.9
S_END = S_PULL + 4.2

COLS = [(232, 132, 40), (60, 150, 225), (150, 90, 210)]   # the cutter (nearest) is orange
FX0 = [430.0, 610.0, 790.0]
FSTUCK = [1990.0, 2060.0, 2130.0]


def storm(s):
    return smooth(prog(s, S_STORM0, S_STORM0 + 1.0)) * (1 - smooth(prog(s, S_SUN - 0.3, S_SUN + 1.0)))


def sun(s):
    return smooth(prog(s, S_SUN, S_SUN + 1.2))


def arc(sg, u):
    _, t0, t1, (x0, y0), (x1, y1), h, ta = sg
    hh = h + abs(y1 - y0) / 2
    return lerp(x0, x1, u), lerp(y0, y1, u) - 4 * hh * u * (1 - u)


# ---------------------------------------------------------------- hero state: (mode, x, y, extra)
def hero_state(s):
    """y = floor for walk/run/lie/getup/joy/leap; y = hip for hang/fall"""
    if s < S_COLL:
        return "walk", 120 + 110 * s, 0.0, 110 * s
    if s < S_CATCH:
        u = (s - S_COLL) / (S_CATCH - S_COLL)
        return "drop", lerp(120 + 110 * S_COLL, 255, u), lerp(-LOW, 330, u * u), u
    if s < S_SNAP:
        sw = 14 * math.sin((s - S_CATCH) * 3.2) * math.exp(-(s - S_CATCH) * 0.6)
        return "hang", 255 + sw, 330 + 10 * math.exp(-(s - S_CATCH) * 6) * math.sin((s - S_CATCH) * 30), s
    if s < S_LAND:
        u = s - S_SNAP
        g = 2 * (BOT - LOW * 0.4 - 330) / (S_LAND - S_SNAP) ** 2
        return "fall", lerp(255, 175, u / (S_LAND - S_SNAP)), 330 + 0.5 * g * u * u, u / (S_LAND - S_SNAP)
    if s < S_UP0:
        return "lie", 170, BOT, 0.0
    if s < S_UP1:
        return "getup", lerp(170, 215, smooth(prog(s, S_UP0, S_UP1))), BOT, (s - S_UP0) / (S_UP1 - S_UP0)
    for sg in SEGS:
        if sg[0] in ("run", "walk") and sg[1] <= s < sg[2]:
            x = lerp(sg[3], sg[4], (s - sg[1]) / (sg[2] - sg[1]))
            return sg[0], x, ground(x) if x >= CRV1 or sg[3] >= CRV1 else BOT, x
        if sg[0] == "leap" and sg[1] <= s < sg[2]:
            return "leap", 0, 0, (sg, s - sg[1])
    if s < S_SLOPE0:
        return "gone", -9999, 0, 0
    return "joy", PEAK[0] - 8, ground(PEAK[0] - 8), s - S_PEAK


def hero_feet(s):
    m, x, y, e = hero_state(s)
    if m == "leap":
        sg, u = e
        ta = sg[6]
        if u < TC:
            return sg[3]
        if u < TC + ta:
            return arc(sg, (u - TC) / ta)
        return sg[4]
    if m in ("hang", "fall", "drop"):
        return x, y + LOW * 0.6
    return x, y


def hero_center(s):
    m = hero_state(s)[0]
    if m == "gone":
        return None
    fx, fy = hero_feet(s)
    return fx, fy - (0 if m in ("hang", "fall", "drop") else LOW)


# the gold trail: where his feet were since the bottom of the crevasse
_TS = np.arange(S_LAND, S_END + 0.02, 0.02)
_TRAIL = [hero_feet(s) if hero_state(s)[0] != "gone" else None for s in _TS]


def friend_state(i, s):
    """(mode, x, floor, facing, depth) - depth 0 = same plane as the hero, 1 = behind"""
    if s < S_COLL:
        return "walk", FX0[i] + 110 * s, 0.0, 1, 0.0
    if s < S_LAUGH0 - 0.3:
        x = FX0[i] + 110 * S_COLL - (30 if i == 0 else 10) * smooth(prog(s, S_COLL + 0.3, S_CATCH + 0.1))
        f = -1 if (i == 0 and s > 1.05) or (i > 0 and s > 1.7) else 1
        return "stand", x, 0.0, f, 0.0
    if s < S_FB + 0.05:
        return "laugh", [335, 480, 625][i], 0.0, -1, 0.0
    if s < S_STORM0:
        return "gone", -9999, 0.0, 1, 0.0
    if s < S_SLOPE0:
        x = [1800, 1870, 1940][i] + 40 * (s - S_STORM0)
        return "slowwalk", x, ground(x), 1, 0.0
    x = FSTUCK[i]
    f = 1 if s > (S_OVER0 + S_OVER1) / 2 else -1
    return "scared", x, ground(x), f, 1.0


# ---------------------------------------------------------------- poses
def norm_hip(p, hx, hy):
    dx, dy = hx - p["hip"][0], hy - p["hip"][1]
    return {j: (x + dx, y + dy) for j, (x, y) in p.items()}


def blendp(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return {j: (lerp(a[j][0], b[j][0], k), lerp(a[j][1], b[j][1], k)) for j in a}


def walk_pose(dist, x, floor, sc, f=1, stride=WALK_STRIDE):
    return clip(WALK).pts(WALK_A + ((dist / stride) % 1.0) * WALK_P, floor=floor, scale=sc, x_lock=x, facing=f)


def run_pose(dist, x, floor, sc, f=1):
    return clip(RUN).pts(RUN_A + ((dist / RUN_STRIDE) % 1.0) * RUN_P, floor=floor, scale=sc, x_lock=x, facing=f)


def stand_pose(x, floor, sc, f=1):
    return place(dict(PW.STAND), (x, floor - 113 * sc), f, sc)


def leap_pose(sg, u, c, sc):
    """real jump (16_05): crouch -> a long airborne arc (the capture's air phase stretched) -> landing"""
    _, t0, t1, (x0, y0), (x1, y1), h, ta = sg
    f = 1 if x1 >= x0 else -1
    J = clip(JUMP)
    if u < TC:
        sx, sy = to_screen(x0, y0, c)
        return J.pts(lerp(J_C0, J_C1, u / TC), floor=sy, scale=sc, x_lock=sx, facing=f)
    if u < TC + ta:
        k = (u - TC) / ta
        wx, wy = arc(sg, k)
        sx, sy = to_screen(wx, wy, c)
        return J.pts(lerp(J_C1, J_A1, k), floor=sy, scale=sc, x_lock=sx, facing=f)
    sx, sy = to_screen(x1, y1, c)
    return J.pts(lerp(J_A1, J_L1, (u - TC - ta) / TL), floor=sy, scale=sc, x_lock=sx, facing=f)


def hero_pose(s, c):
    m, x, y, e = hero_state(s)
    z = c[2]
    sc = S * z
    if m == "leap":
        p = leap_pose(e[0], e[1], c, sc)
        prv = [sg for sg in SEGS if abs(sg[2] - e[0][1]) < 1e-6]
        if prv and prv[0][0] == "run" and e[1] < 0.1:              # blend out of the run
            sx, sy = to_screen(*e[0][3], c)
            p = blendp(run_pose(e[0][3][0] * z, sx, sy, sc), p, smooth(e[1] / 0.1))
        nxt = [sg for sg in SEGS if sg[1] >= e[0][2] - 1e-6][:1]     # blend into the next run
        if nxt and nxt[0][0] == "run" and e[1] > e[0][2] - e[0][1] - 0.1:
            k = smooth((e[1] - (e[0][2] - e[0][1] - 0.1)) / 0.1)
            sx, sy = to_screen(*e[0][4], c)
            p = blendp(p, run_pose(e[0][4][0] * z, sx, sy, sc), k)
        return p
    sx, sy = to_screen(x, y, c)
    if m == "walk":
        return walk_pose(e * z, sx, sy, sc)
    if m == "run":
        p = run_pose(e * z, sx, sy, sc)
        prev = [sg for sg in SEGS if sg[0] == "leap" and abs(sg[2] - s) < 0.12 and sg[2] <= s]
        return p
    if m == "drop":
        a = norm_hip(walk_pose(110 * S_COLL * z, sx, sy, sc), sx, sy)
        b = norm_hip(clip(HANG).pts(4.4, floor=0, scale=sc, x_lock=sx), sx, sy)
        return blendp(a, b, smooth(clamp(e * 1.6)))
    if m == "hang":
        return norm_hip(clip(HANG).pts(4.2 + 0.25 * math.sin(s * 2.1), floor=0, scale=sc, x_lock=sx), sx, sy)
    if m == "fall":
        return norm_hip(clip(FALLC).pts(lerp(0.85, 1.4, e), floor=0, scale=sc, x_lock=sx), sx, sy)
    if m == "lie":
        return clip(GETUP).pts(1.7, floor=sy, scale=sc, x_lock=sx, facing=GETUP_F)
    if m == "getup":
        return clip(GETUP).pts(lerp(1.7, 4.6, e), floor=sy, scale=sc, x_lock=sx, facing=GETUP_F)
    if m == "joy":
        return clip(JOY).pts(0.9 + (e % 1.6), floor=sy, scale=sc, x_lock=sx)
    return stand_pose(sx, sy, sc)


def friend_pose(i, s, c):
    m, x, y, f, dep = friend_state(i, s)
    z = c[2]
    sc = S * z * (1 - 0.12 * dep)
    sx, sy = to_screen(x, y - 34 * dep, c)
    if m == "walk":
        return walk_pose((x - FX0[i]) * z, sx, sy, sc, f), sc, f
    if m == "slowwalk":
        return walk_pose((x - 1800) * z * 1.6, sx, sy, sc, f), sc, f
    if m == "stand":
        return stand_pose(sx, sy, sc, f), sc, f
    if m == "laugh":
        nm, a, b = LAUGHS[i]
        ct = a + ((s - S_LAUGH0) + i * 0.37) % (b - a)
        return clip(nm).pts(ct, floor=sy, scale=sc, x_lock=sx, facing=f), sc, f
    if m == "scared":
        ct = 1.0 + ((s - S_SLOPE0) * 0.9 + i * 1.3) % 5.0
        return clip(SCARED).pts(ct, floor=sy, scale=sc, x_lock=sx, facing=f), sc, f
    return stand_pose(sx, sy, sc, f), sc, f


# ---------------------------------------------------------------- camera
def to_screen(x, y, c):
    cx, cy, z = c
    return 540 + (x - cx) * z, 1000 + (y - cy) * z


def _ease_cam(s, keys):
    ks = sorted(keys)
    if s <= ks[0][0]:
        return ks[0][1]
    for (a, va), (b, vb) in zip(ks, ks[1:]):
        if s < b:
            k = smooth((s - a) / (b - a))
            return tuple(lerp(p, q, k) for p, q in zip(va, vb))
    return ks[-1][1]


def _follow(s, t_from, lead=150.0, dy=-60.0):
    pts = [hero_center(max(t_from, s - k * 0.045)) for k in range(9)]
    pts = [p for p in pts if p]
    x = sum(p[0] for p in pts) / len(pts)
    y = sum(p[1] for p in pts) / len(pts)
    return x + lead, y + dy


def cam(s):
    m, x, y, e = hero_state(s)
    if s < S_SNAP:
        return _ease_cam(s, [(0.0, (420, -60, 1.12)), (S_COLL, (400, -20, 1.12)), (S_CATCH + 0.2, (360, 110, 1.15)),
                             (S_SORRY0, (420, 0, 1.45)), (S_SORRY1 - 0.1, (430, -20, 1.55)), (S_GLINT, (300, 90, 1.5)),
                             (S_SNAP, (285, 140, 1.4))])
    if s < S_LAND:
        return (lerp(285, 220, e), y + LOW * 0.2 - 80, lerp(1.4, 1.2, e))
    if s < S_FB:
        k = smooth(prog(s, S_LAUGH0 - 0.35, S_LAUGH0 + 0.15))
        a = (200, BOT - 110, 1.6)
        b = (360, 520, 0.68)
        return tuple(lerp(p, q, k) for p, q in zip(a, b))
    if s < 7.5:
        return _ease_cam(s, [(S_FB, (200, BOT - 120, 1.7)), (S_UP1, (225, BOT - 140, 1.55)), (7.5, (170, BOT - 220, 1.1))])
    if s < S_STORM0:
        fx, fy = _follow(s, 7.5, lead=0, dy=-40)
        k = smooth(prog(s, 9.9, 10.6))
        return (lerp(150, fx + 150, k), fy, lerp(0.95, 1.1, k))
    if s < S_SLOPE0:
        return (1880 + 40 * (s - S_STORM0), ground(1880) - 150, 1.3)
    if s < S_TOPLAND + 0.3:
        fx, fy = _follow(s, S_SLOPE0)
        z = 1.05 - 0.2 * smooth(prog(s, S_OVER0 - 0.4, S_OVER0)) * (1 - smooth(prog(s, S_OVER1, S_OVER1 + 0.5)))
        return (fx, fy, z)
    if s < S_PULL:
        fx, fy = _follow(s, S_SLOPE0)
        k = smooth(prog(s, S_TOPLAND, S_PULL))
        return (lerp(fx, PEAK[0] - 20, k), lerp(fy, PEAK[1] - 170, k), lerp(1.05, 1.5, k))
    k = smooth(prog(s, S_PULL, S_PULL + 1.6))
    k2 = k ** 0.7
    a = (PEAK[0] - 20, PEAK[1] - 170, 1.5)
    b = (1650, -560, 0.255)
    z = math.exp(lerp(math.log(a[2]), math.log(b[2]), k))
    return (lerp(a[0], b[0], k2), lerp(a[1], b[1], k2), z)


CUTS = [S_SNAP, S_FB, S_STORM0, S_SLOPE0]


# ---------------------------------------------------------------- world drawing
_B = {}


def facets():
    if "f" not in _B:
        rng = np.random.default_rng(7)
        G = 240
        xs = np.arange(-1400, 5800, G)
        ys = np.arange(-2700, 3400, G)
        pts = {}
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                pts[i, j] = (x + rng.uniform(-85, 85), y + rng.uniform(-85, 85))
        tris = []
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                a, b, c_, d = pts[i, j], pts[i + 1, j], pts[i + 1, j + 1], pts[i, j + 1]
                for tri in ((a, b, c_), (a, c_, d)):
                    cy_ = sum(p[1] for p in tri) / 3
                    # snow cap: whiter the higher, ragged edge
                    snow = clamp((-cy_ - 1250 + rng.uniform(-260, 260)) / 500)
                    if rng.uniform() < 0.12 and cy_ < 200:
                        snow = max(snow, rng.uniform(0.5, 0.9))
                    tris.append((tri, rng.uniform(-1, 1), snow))
        _B["f"] = tris
    return _B["f"]


def _jag():
    out = [RIDGE[0]]
    rng = np.random.default_rng(12)
    for (ax, ay), (bx, by) in zip(RIDGE, RIDGE[1:]):
        if abs(by - ay) > 1.2 * abs(bx - ax):      # steep rock step: a ragged edge
            for u in (0.25, 0.5, 0.75):
                out.append((lerp(ax, bx, u) + rng.uniform(-18, 18), lerp(ay, by, u)))
        out.append((bx, by))
    return out


RIGHT_MASS = _jag() + [(5400, 4000), (CRV1, 4000)]
LEFT_MASS = [(-3000, 60), (-1400, 0), (CRV0, 0), (CRV0, 4000), (-3000, 4000)]
SNOW_LINES = [[(-3000, 60), (-1400, 0), (CRV0, 0)], [(CRV0, BOT), (CRV1, BOT)]]
_cur = [RIDGE[0]]
for (ax, ay), (bx, by) in zip(RIDGE, RIDGE[1:]):
    if abs(by - ay) <= 1.0 * abs(bx - ax):
        _cur.append((bx, by))
    else:
        if len(_cur) > 1:
            SNOW_LINES.append(_cur)
        _cur = [(bx, by)]
if len(_cur) > 1:
    SNOW_LINES.append(_cur)
for x0_, x1_, y_ in LEDGES:
    SNOW_LINES.append([(x0_, y_), (x1_, y_)])


def sky(st, s, c):
    hh = H * K // 8
    a = np.zeros((hh, W * K // 8, 3), np.float32)
    k = np.linspace(0, 1, hh)[:, None, None]
    night = np.array([8, 11, 22], np.float32) * (1 - k) + np.array([24, 32, 52], np.float32) * k
    dawn = np.array([40, 52, 98], np.float32) * (1 - k) + np.array([255, 160, 80], np.float32) * k ** 1.4
    sk = sun(s)
    a[:] = night * (1 - sk) + dawn * sk
    a *= 1 - 0.35 * storm(s)
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    cx, cy, z = c
    if sk < 1:   # moon, slow parallax
        mx, my = 800 - cx * 0.02, 300 - cy * 0.03
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((mx - 140) * K, (my - 140) * K, (mx + 140) * K, (my + 140) * K), (200, 215, 255, int(70 * (1 - sk) * (1 - storm(s)))))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
        ell(d, mx, my, 46, 46, (236, 240, 252, int(255 * (1 - sk) * (1 - 0.8 * storm(s)))))
    if sk > 0:   # the sun rises behind the peak
        px, py = to_screen(PEAK[0] + 140, PEAK[1] + 150 - 260 * sk, c)
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for r, al in ((620, 60), (380, 110), (200, 170)):
            rr = r * (0.6 + 0.4 * sk)
            gd.ellipse(((px - rr) * K, (py - rr) * K, (px + rr) * K, (py + rr) * K), (255, 200, 110, int(al * sk)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * K)))
        ell(ImageDraw.Draw(st), px, py, 90 * max(0.4, z), 90 * max(0.4, z), (255, 236, 180, int(255 * sk)))
    # far ranges (parallax)
    for layer, (par, base, amp, col, seed) in enumerate(((0.08, 980, 260, (30, 38, 62), 3), (0.18, 1120, 200, (40, 50, 78), 5))):
        rng = np.random.default_rng(seed)
        hs = rng.uniform(0.2, 1.0, 40)
        pts = []
        off = cx * par
        for i in range(-2, 38):
            x = i * 120 - (off % 120)
            hh_ = hs[(i + int(off // 120)) % 40]
            y = base - amp * hh_ - (cy * par * 0.5)
            pts.append((x, y))
        pts += [(W + 300, H), (-300, H)]
        col = tuple(int(lerp(v, w_, sk * 0.5)) for v, w_ in zip(col, (120, 90, 90)))
        poly(d, pts, col + (255,))


def world(st, s, c):
    d = ImageDraw.Draw(st)
    cx, cy, z = c
    sk = sun(s)
    # crevasse back wall (dark ice)
    x0, y0 = to_screen(CRV0, 0, c)
    x1, y1 = to_screen(CRV1, BOT, c)
    if x1 > 0 and x0 < W:
        n = 12
        for i in range(n):
            ya, yb = lerp(y0, y1, i / n), lerp(y0, y1, (i + 1) / n)
            v = 1 - i / n
            poly(d, [(x0, ya), (x1, ya), (x1, yb), (x0, yb)], (int(30 + 40 * v), int(50 + 60 * v), int(80 + 70 * v), 255))
        for i in range(9):   # icicle streaks
            xx = lerp(x0, x1, (i + 0.5) / 9)
            line(d, [(xx, y0 + 30 * z), (xx + 10 * z, y0 + (200 + 140 * (i % 3)) * z)], (120, 170, 220, 60), 5 * z)
    # mountain masses + low-poly facets
    mask = Image.new("L", st.size, 0)
    md = ImageDraw.Draw(mask)
    for mass in (RIGHT_MASS, LEFT_MASS):
        md.polygon([tuple(v * K for v in to_screen(x, y, c)) for x, y in mass], 255)
    tex = Image.new("RGBA", st.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(tex)
    base = np.array([58, 66, 86], float) * (1 + 0.5 * sk) * (1 - 0.25 * storm(s))
    snowc = np.array([178, 190, 214], float) * (1 + 0.08 * sk) * (1 - 0.3 * storm(s))
    for tri, sh, sn in facets():
        ps = [to_screen(x, y, c) for x, y in tri]
        if max(p[0] for p in ps) < -50 or min(p[0] for p in ps) > W + 50 or max(p[1] for p in ps) < -50 or min(p[1] for p in ps) > H + 50:
            continue
        col = np.clip((base * (1 - sn) + snowc * sn) * (1 + (0.22 - 0.1 * sn) * sh), 0, 255).astype(int)
        if sk > 0:
            col = np.clip(col + np.array([40, 18, 0]) * sk * (0.5 + 0.5 * sh), 0, 255).astype(int)
        td.polygon([(p[0] * K, p[1] * K) for p in ps], tuple(col) + (255,))
    st.paste(tex, (0, 0), Image.composite(tex, Image.new("RGBA", st.size, (0, 0, 0, 0)), mask).split()[3])
    # crevasse ice edges
    for xx in (CRV0, CRV1):
        a = to_screen(xx, 0, c)
        b = to_screen(xx, BOT, c)
        line(d, [a, b], (150, 200, 240, 200), 7 * z)
    # rock shelves on the crevasse walls
    for x0_, x1_, y_ in LEDGES:
        wall = x1_ if x1_ >= CRV1 - 1 else x0_
        tip = x0_ if wall == x1_ else x1_
        poly(d, [to_screen(x0_, y_, c), to_screen(x1_, y_, c), to_screen(wall, y_ + 110, c)], (70, 78, 98, 255))
        line(d, [to_screen(tip, y_ + 4, c), to_screen(wall, y_ + 110, c)], (40, 46, 60, 255), 4 * z)
    # snow on every gentle surface
    for pl in SNOW_LINES:
        sp = [to_screen(x, y, c) for x, y in pl]
        line(d, [(x, y + 9 * z) for x, y in sp], (190, 205, 230, 255), 26 * z)
        line(d, sp, (240, 246, 255, 255), 12 * z)
    # the snow bridge (breaks at S_COLL)
    if s < S_COLL + 1.2:
        n = 6
        for i in range(n):
            xa, xb = lerp(CRV0, CRV1, i / n), lerp(CRV0, CRV1, (i + 1) / n)
            u = max(0.0, s - S_COLL - 0.04 * abs(i - 2.5))
            dy = 0.5 * 2600 * u * u
            rot = (i - 2.5) * 0.4 * u
            if dy > BOT:
                continue
            cxp, cyp = (xa + xb) / 2, 14 + dy
            pts = []
            for px_, py_ in ((xa, -4), (xb, -4), (xb, 30), (xa, 30)):
                rx, ry = px_ - cxp, py_ + dy - cyp
                pts.append(to_screen(cxp + rx * math.cos(rot) - ry * math.sin(rot), cyp + rx * math.sin(rot) + ry * math.cos(rot), c))
            poly(d, pts, (226, 236, 250, 255))


def rope(d, pts, z, col=(230, 196, 90, 255), sag=18):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        mx, my = (ax + bx) / 2, (ay + by) / 2 + sag * z
        seg = [(lerp(lerp(ax, mx, u), lerp(mx, bx, u), u), lerp(lerp(ay, my, u), lerp(my, by, u), u)) for u in np.linspace(0, 1, 12)]
        line(d, seg, col, 4 * z)


def gold_trail(st, s, c, full=False):
    n = int(np.searchsorted(_TS, s))
    if n < 2:
        return
    pts = [to_screen(q[0], q[1] - 6, c) for q in _TRAIL[:n:2] if q is not None]
    if len(pts) < 2:
        return
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    w = max(4, 9 * c[2])
    gd.line([(x * K, y * K) for x, y in pts], (255, 190, 60, 200), int(w * 3 * K), joint="curve")
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10 * K)))
    ImageDraw.Draw(st).line([(x * K, y * K) for x, y in pts], (255, 226, 140, 255), int(w * K), joint="curve")


def kintsugi(st, p, sc, k, t):
    if k <= 0:
        return
    rng = np.random.default_rng(11)
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    segs = []
    for a, b in (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr")):
        (ax, ay), (bx, by) = p[a], p[b]
        L = math.hypot(bx - ax, by - ay) + 1e-6
        nx, ny = -(by - ay) / L, (bx - ax) / L
        m = 5
        pts = []
        for i in range(m + 1):
            u = 0.15 + 0.7 * i / m
            j = rng.uniform(-1, 1) * 6 * sc
            pts.append((ax + (bx - ax) * u + nx * j, ay + (by - ay) * u + ny * j))
        segs.append(pts)
    hx, hy = p["head"]
    segs.append([(hx - 12 * sc, hy - 20 * sc), (hx - 2 * sc, hy - 6 * sc), (hx - 8 * sc, hy + 8 * sc)])
    pulse = 0.8 + 0.2 * math.sin(t * 9)
    for pts in segs:
        gd.line([(x * K, y * K) for x, y in pts], (255, 160, 30, int(150 * k * pulse)), int(3.5 * sc * K), joint="curve")
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    sd = ImageDraw.Draw(st)
    for pts in segs:
        sd.line([(x * K, y * K) for x, y in pts], (235, 150, 20, int(255 * k)), max(2, int(3.0 * sc * K)), joint="curve")
        sd.line([(x * K, y * K) for x, y in pts], (255, 236, 150, int(255 * k)), max(1, int(1.2 * sc * K)), joint="curve")


BONES2 = (("head", "neck"), ("neck", "hip"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("hip", "kl"),
          ("kl", "fl"), ("hip", "kr"), ("kr", "fr"))


def gold_aura(st, p, z, t, amt):
    """a pulsing gold glow around the body + rising sparks (drawn on a crop: cheap)"""
    if amt <= 0.01:
        return
    pad = 150 * z
    xs = [q[0] for q in p.values()]
    ys = [q[1] for q in p.values()]
    x0, y0 = int(max(0, (min(xs) - pad) * K)), int(max(0, (min(ys) - pad * 1.6) * K))
    x1, y1 = int(min(st.size[0], (max(xs) + pad) * K)), int(min(st.size[1], (max(ys) + pad) * K))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return
    pulse = 0.75 + 0.25 * math.sin(t * 7)
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    md = ImageDraw.Draw(m)
    wd = int((34 + 12 * pulse) * z * K)
    for a, b in BONES2:
        md.line([(p[a][0] * K - x0, p[a][1] * K - y0), (p[b][0] * K - x0, p[b][1] * K - y0)], fill=255, width=wd)
    hx, hy = p["head"]
    r = (40 + 8 * pulse) * z * K
    md.ellipse((hx * K - x0 - r, hy * K - y0 - r, hx * K - x0 + r, hy * K - y0 + r), fill=255)
    crop = Image.new("RGBA", m.size, (0, 0, 0, 0))
    for blur, alpha, col in ((30, 170, (255, 160, 40)), (10, 200, (255, 210, 90))):
        mm = m.filter(ImageFilter.GaussianBlur(blur * K * z))
        c_ = Image.new("RGBA", m.size, col + (0,))
        c_.putalpha(mm.point(lambda v, al=alpha: int(v * al / 255 * min(1.0, amt) * (0.75 + 0.25 * pulse))))
        crop.alpha_composite(c_)
    st.alpha_composite(crop, (x0, y0))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(5)
    fy = max(p["fl"][1], p["fr"][1])
    for k in range(26):
        ph = (t * 0.8 + rng.uniform()) % 1.0
        ex = p["hip"][0] + rng.uniform(-90, 90) * z + 12 * z * math.sin(t * 3 + k)
        ey = fy - ph * 380 * z
        rr = rng.uniform(2, 4.5) * z
        cc = (255, 240, 200) if k % 3 == 0 else (255, 190, 60)
        d.rectangle(((ex - rr) * K, (ey - rr) * K, (ex + rr) * K, (ey + rr) * K), fill=cc + (int(230 * (1 - ph) * min(1.0, amt)),))


def shock(d, c, x, y, u, big=1.0):
    """a gold ring on the ground + a snow/dust burst where he lands"""
    z = c[2]
    sx, sy = to_screen(x, y, c)
    r = (60 + 260 * u) * big * z
    a = int(255 * (1 - u) ** 1.5)
    d.ellipse(((sx - r) * K, (sy - r * 0.22) * K, (sx + r) * K, (sy + r * 0.22) * K), outline=(255, 200, 90, a), width=max(2, int(7 * z * K * (1 - u))))
    rng = np.random.default_rng(int(abs(x)))
    for j in range(22):
        an = rng.uniform(math.pi, 2 * math.pi)
        rr = rng.uniform(30, 170) * u * big * z
        ell(d, sx + math.cos(an) * rr * 1.5, sy + math.sin(an) * rr * 0.6 + 50 * u * u * z, rng.uniform(4, 11) * z * (1 - 0.5 * u),
            rng.uniform(4, 11) * z * (1 - 0.5 * u), (240, 244, 255, int(220 * (1 - u))))


def scarf_band(d, p, sc, f=1):
    nx, ny = p["neck"]
    ell(d, nx, ny + 2, 21 * sc, 11 * sc, (214, 44, 44, 255))
    poly(d, [(nx, ny), (nx - f * 44 * sc, ny + 26 * sc), (nx - f * 30 * sc, ny + 40 * sc)], (214, 44, 44, 255))


def beanie(d, p, col, sc):
    hx, hy = p["head"]
    nx, ny = p["neck"]
    a = math.atan2(hy - ny, hx - nx)
    r = 31 * sc
    cx_, cy_ = hx + math.cos(a) * r * 0.25, hy + math.sin(a) * r * 0.25
    pts = [(cx_ + math.cos(a + u) * r * 1.05, cy_ + math.sin(a + u) * r * 1.05) for u in np.linspace(-1.5, 1.5, 12)]
    poly(d, pts, col + (255,))
    ell(d, hx + math.cos(a) * r * 1.25, hy + math.sin(a) * r * 1.25, 9 * sc, 9 * sc, (240, 240, 245, 255))


def hero_expr(s):
    if S_COLL <= s < S_CATCH:
        return "shocked"
    if S_CATCH <= s < S_SORRY1:
        return "nervous"
    if S_SORRY1 <= s < S_LAND:
        return "shocked"
    if S_LAND <= s < S_UP0 + 0.7:
        return "cry"
    if s >= S_PEAK:
        return "happy"
    return "determined"


def friend_expr(i, s):
    if s < S_COLL:
        return "happy"
    if s < S_SORRY0:
        return "shocked"
    if s < S_LAUGH0 - 0.3:
        return "smug" if i == 0 else "laugh" if s > S_SNAP else "smug"
    if s < S_STORM0:
        return "laugh"
    if s < S_SLOPE0:
        return "tired"
    if s < S_OVER0 - 0.4:
        return "nervous"
    return "shocked"


# ---------------------------------------------------------------- snow / wind
def snowfall(st, s, c, amt):
    if amt <= 0:
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(5)
    n = int(70 + 260 * storm(s))
    wind = 120 + 1100 * storm(s)
    for i in range(n):
        x0, y0, sp, sz = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.6, 1.4), rng.uniform(1.5, 4.5)
        x = (x0 + wind * sp * s - c[0] * 0.3 * sz / 3) % (W + 40) - 20
        y = (y0 + 260 * sp * s - c[1] * 0.3 * sz / 3) % (H + 40) - 20
        if storm(s) > 0.3:
            line(d, [(x, y), (x - 22 * sp * storm(s), y - 5)], (230, 236, 250, int(180 * amt)), sz * 0.8)
        else:
            ell(d, x, y, sz, sz, (240, 244, 255, int(200 * amt)))


# ---------------------------------------------------------------- flashback: the photo
def flashback(u, dur):
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    k = u / dur
    poly(d, [(0, 0), (W, 0), (W, H), (0, H)], (18, 16, 14, 255))
    # the photo
    px0, py0, px1, py1 = 120, 520, 960, 1500
    crack = smooth(prog(u, dur * 0.62, dur * 0.82))
    sep = 40 * smooth(prog(u, dur * 0.8, dur * 0.97))
    ph = Image.new("RGBA", st.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(ph)
    rrect(pd, (px0, py0, px1, py1), 8, (236, 228, 210, 255))
    poly(pd, [(px0 + 30, py0 + 30), (px1 - 30, py0 + 30), (px1 - 30, py1 - 170), (px0 + 30, py1 - 170)], (120, 150, 190, 255))
    poly(pd, [(px0 + 30, py1 - 420), (px0 + 260, py0 + 260), (px0 + 470, py1 - 470), (px0 + 640, py0 + 330), (px1 - 30, py1 - 400),
              (px1 - 30, py1 - 170), (px0 + 30, py1 - 170)], (225, 232, 245, 255))
    F = py1 - 210
    sc = S * 1.2
    xs = [300, 470, 640, 810]
    for j, x in enumerate(xs):
        p = place(dict(PW.STAND, el=(-40, -100), hl=(-80, -110), er=(40, -100), hr=(80, -110)), (x, F - 113 * sc), 1, sc)
        figure(ph, p, sc, light=(0.4, -0.9))
        dd = ImageDraw.Draw(ph)
        if j == 0:
            scarf_band(dd, p, sc)
        else:
            outfit(dd, p, COLS[j - 1], 1, legs=False)
            beanie(dd, p, COLS[j - 1], sc)
        face(dd, p, "laugh", 1, u)
    PW.spaced(pd, W / 2 * K, (py1 - 140) * K, "DAY 1", font("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", 70 * K), (60, 50, 40, 255), 6)
    # crack between him and them
    cxk = (xs[0] + xs[1]) / 2
    rng = np.random.default_rng(3)
    cpts = [(cxk + rng.uniform(-22, 22), lerp(py0, py1, i / 14)) for i in range(15)]
    if crack > 0:
        L = Image.new("L", st.size, 0)
        ImageDraw.Draw(L).polygon([(px0 * K, py0 * K)] + [(x * K, y * K) for x, y in cpts] + [(px0 * K, py1 * K)], 255)
        left = Image.composite(ph, Image.new("RGBA", st.size, (0, 0, 0, 0)), L)
        right = Image.composite(Image.new("RGBA", st.size, (0, 0, 0, 0)), ph, L)
        st.alpha_composite(left, (int(-sep * K), int(sep * 0.4 * K)))
        st.alpha_composite(right.rotate(-sep * 0.04, center=(cxk * K, py1 * K)), (int(sep * 0.6 * K), 0))
        n = int(15 * crack)
        if sep < 1:
            ImageDraw.Draw(st).line([(x * K, y * K) for x, y in cpts[:max(2, n)]], (20, 16, 12, 255), int(6 * K))
    else:
        st.alpha_composite(ph)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    g = a.mean(-1, keepdims=True)
    sp = g * np.array([1.12, 0.96, 0.78], np.float32)[None, None, :] + np.array([18, 10, 0], np.float32)
    a = a * 0.3 + sp * 0.7
    rng = np.random.default_rng(int(u * 60))
    a += rng.normal(0, 6, (H // 4, W // 4, 1)).repeat(4, 0).repeat(4, 1)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    al = smooth(clamp(u / 0.2))
    text(im, W / 2, 300, "BROTHERS.", 100, a=al)
    return im


# ---------------------------------------------------------------- time (slow motion + the flashback insert)
FB_DUR = 1.7


def rate(s):
    r = 1.0
    if S_SNAP - 0.25 <= s < S_SNAP + 0.5:
        r = lerp(1.0, 0.4, smooth(prog(s, S_SNAP - 0.25, S_SNAP))) if s < S_SNAP + 0.15 else lerp(0.4, 1.0, smooth(prog(s, S_SNAP + 0.15, S_SNAP + 0.5)))
    mid = (S_OVER0 + S_OVER1) / 2
    if S_OVER0 <= s < S_OVER1:            # slow motion over their heads
        r = min(r, lerp(1.0, 0.45, 1 - abs(s - mid) / (mid - S_OVER0)))
    if S_TOPLAND - 0.3 <= s < S_TOPLAND + 0.6:
        r = min(r, 0.6)
    return r * SPEED


_V, _S = [0.0], [0.0]
FBV = None
while _S[-1] < S_END:
    if FBV is None and _S[-1] >= S_FB:
        FBV = (_V[-1], _V[-1] + FB_DUR)
        _V.append(_V[-1] + FB_DUR)
        _S.append(_S[-1] + 1e-6)
        continue
    _S.append(_S[-1] + rate(_S[-1]) / 240)
    _V.append(_V[-1] + 1 / 240)
DUR = _V[-1]
NF = int(round(DUR * FPS))


def story(t):
    return float(np.interp(t, _V, _S))


def video_of(s):
    return float(np.interp(s, _S, _V))


# ---------------------------------------------------------------- counter
def gap_m(s):
    if s < S_SNAP:
        return None
    ks = [(S_SNAP, 0), (S_LAND, 300), (7.5, 300), (11.0, 225), (S_SLOPE0, 200), (S_OVER0, 45), ((S_OVER0 + S_OVER1) / 2, 0),
          (S_OVER1 + 0.3, -30), (S_PEAK, -150)]
    ks = np.array(ks, float)
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


def counter(im, s):
    g = gap_m(s)
    if g is None or s > S_PULL + 0.8:
        return
    a = smooth(prog(s, S_SNAP, S_SNAP + 0.2)) * (1 - smooth(prog(s, S_PULL, S_PULL + 0.8)))
    dd = ImageDraw.Draw(im)
    if g > 0.5:
        lab, val = "BEHIND", f"{int(round(g))} m"
        col = (240, 80, 70) if s < S_UP0 else (246, 246, 250)
    elif g > -0.5:
        lab, val, col = "BEHIND", "0 m", (246, 246, 250)
    else:
        lab, val = "AHEAD", f"+{int(round(-g))} m"
        col = GOLD
    PW.spaced(dd, W / 2, 84, lab, font("Inter-SemiBold.otf", 28), (210, 214, 230, int(255 * a)), 8)
    pop = 1 + 0.25 * max(0.0, 1 - abs(s - (S_OVER0 + S_OVER1) / 2) / 0.3)
    PW.spaced(dd, W / 2, 122, val, font(BOLD, int(112 * pop)), col + (int(255 * a),), 4)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.4 + 0.7 * np.exp(-(((_xx - 540) / 720) ** 2 + ((_yy - 1000) / 1100) ** 2)))[..., None]


def frame_story(t):
    if FBV and FBV[0] <= t < FBV[1]:
        u = t - FBV[0]
        im = flashback(u, FB_DUR)
        for e in (0.0, FB_DUR):
            if abs(u - e) < 0.1:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(150 * (1 - abs(u - e) / 0.1)))))
        return im
    s = story(t)
    c = cam(s)
    # shake on the hits
    sh = 0.0
    for at, amp in [(S_CATCH, 14), (S_SNAP, 8), (S_LAND, 26), (S_POWER, 14)] + [(tl, 10 if tl != S_TOPLAND else 22) for tl, _ in LANDS]:
        if at <= s < at + 0.4:
            sh = amp * (1 - (s - at) / 0.4)
    c = (c[0] + sh * math.sin(s * 90) / c[2], c[1] + sh * math.cos(s * 77) / c[2], c[2])
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    sky(st, s, c)
    world(st, s, c)
    d = ImageDraw.Draw(st)
    if s >= S_LAND:
        gold_trail(st, s, c)
    # friends (behind the hero)
    fps_ = []
    for i in (2, 1, 0):
        p, sc, f = friend_pose(i, s, c)
        if friend_state(i, s)[0] == "gone" or min(x for x, _ in p.values()) > W + 100 or max(x for x, _ in p.values()) < -100:
            fps_.append(None)
            continue
        figure(st, p, sc, light=(0.4, -0.9))
        dd = ImageDraw.Draw(st)
        outfit(dd, p, COLS[i], f, legs=False)
        beanie(dd, p, COLS[i], sc)
        face(dd, p, friend_expr(i, s), f, s)
        fps_.append((i, p, sc, f))
    hp = hero_pose(s, c)
    hsc = S * c[2]
    # the rope (until the cut)
    if s < S_SNAP:
        f0 = [q for q in fps_ if q and q[0] == 0]
        hands = ((hp["hl"][0] + hp["hr"][0]) / 2, (hp["hl"][1] + hp["hr"][1]) / 2) if s >= S_CATCH - 0.1 else hp["hip"]
        chain = [hands]
        if s >= S_COLL:
            chain.append(to_screen(CRV1, 2, c))
        for i in (0, 1, 2):
            m, x, y, f, dep = friend_state(i, s)
            chain.append(to_screen(x, y - LOW * 0.95, c))
        rope(d, chain, c[2], sag=4 if s >= S_CATCH else 18)
    elif s < S_SNAP + 0.9:   # the two loose ends
        u = s - S_SNAP
        e = to_screen(CRV1, 2, c)
        hands = ((hp["hl"][0] + hp["hr"][0]) / 2, (hp["hl"][1] + hp["hr"][1]) / 2)
        line(d, [hands, (hands[0] + 20 * c[2], hands[1] - 140 * c[2] * (1 - u))], (230, 196, 90, 255), 4 * c[2])
        rope(d, [e, (e[0] + 30 * c[2], e[1] + 120 * c[2] * (1 - u)), to_screen(friend_state(0, s)[1], -LOW * 0.95, c)], c[2])
    m = hero_state(s)[0]
    for tl, (lx, ly) in LANDS:
        if tl <= s < tl + 0.55:
            shock(d, c, lx, ly, (s - tl) / 0.55, 1.4 if tl == S_TOPLAND else 1.0)
    for tt_, (lx, ly) in TAKEOFFS:
        if tt_ - 0.05 <= s < tt_ + 0.35:
            shock(d, c, lx, ly, clamp((s - tt_ + 0.05) / 0.4), 0.6)
    if S_POWER <= s < S_POWER + 0.6:      # the gold flares up
        shock(d, c, hero_state(s)[1], BOT, (s - S_POWER) / 0.6, 1.6)
    if m != "gone":
        gold_aura(st, hp, c[2], s, smooth(prog(s, S_POWER - 0.1, S_POWER + 0.3)) * (1.0 + 0.6 * max(0.0, 1 - abs(s - S_POWER - 0.1) / 0.4)))
    figure(st, hp, hsc, light=(0.4, -0.9))
    dd = ImageDraw.Draw(st)
    f = 1
    face(dd, hp, hero_expr(s), f, s)
    scarf_band(dd, hp, hsc, f)
    kintsugi(st, hp, hsc, smooth(prog(s, S_UP0 + 0.5, S_UP1)), s)
    # the knife glint
    if S_GLINT <= s < S_SNAP + 0.1:
        gx, gy = to_screen(CRV1 + 40, -30, c)
        k = 1 - abs(s - (S_GLINT + 0.15)) / 0.25
        if k > 0:
            g = Image.new("RGBA", st.size, (0, 0, 0, 0))
            gd = ImageDraw.Draw(g)
            r = 70 * k
            gd.line([((gx - r) * K, gy * K), ((gx + r) * K, gy * K)], (255, 255, 255, 255), int(6 * K))
            gd.line([(gx * K, (gy - r) * K), (gx * K, (gy + r) * K)], (255, 255, 255, 255), int(6 * K))
            st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
            st.alpha_composite(g)
    if S_SNAP <= s < S_SNAP + 0.5:   # snap fibres
        e = to_screen(CRV1, 2, c)
        u = (s - S_SNAP) / 0.5
        rng = np.random.default_rng(4)
        for j in range(14):
            a_ = rng.uniform(0, 2 * math.pi)
            r = (30 + 120 * u) * rng.uniform(0.5, 1.2) * c[2]
            ell(d, e[0] + math.cos(a_) * r, e[1] + math.sin(a_) * r, 3 * c[2], 3 * c[2], (255, 220, 150, int(255 * (1 - u))))
    if S_LAND <= s < S_LAND + 0.8:   # snow burst
        u = (s - S_LAND) / 0.8
        bx, by = to_screen(170, BOT, c)
        rng = np.random.default_rng(8)
        for j in range(40):
            a_ = rng.uniform(math.pi, 2 * math.pi)
            r = rng.uniform(40, 260) * u * c[2]
            ell(d, bx + math.cos(a_) * r * 1.4, by + math.sin(a_) * r * 0.7 + 60 * u * u * c[2], rng.uniform(5, 16) * c[2] * (1 - u * 0.5),
                rng.uniform(5, 16) * c[2] * (1 - u * 0.5), (240, 244, 255, int(230 * (1 - u))))
    snowfall(st, s, c, 0.8 if s < S_SUN + 1.0 else 0.8 * (1 - smooth(prog(s, S_SUN + 0.5, S_SUN + 1.5))))
    # bubbles
    if S_SORRY0 <= s < S_SORRY1:
        f0 = [q for q in fps_ if q and q[0] == 0]
        if f0:
            hx_, hy_ = f0[0][1]["head"]
            R.bubble(st, s, S_SORRY0, S_SORRY1, "SORRY.", hx_ - 40, hy_ - 50 * c[2], size=54)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.35 + 0.35 * sun(s), thr=170)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    # HAHAHA at the edge
    if S_LAUGH0 <= s < S_FB:
        for q in fps_:
            if not q:
                continue
            i, p, sc, f = q
            hx, hy = p["head"]
            al = smooth(prog(s, S_LAUGH0 + 0.12 * i, S_LAUGH0 + 0.12 * i + 0.15))
            PW.spaced(dd, hx + 30 * (i - 1), hy - 80 - 70 * (2 - i) + 10 * math.sin(s * 14 + i * 1.7), "HAHAHA", font(BOLD, 44), (255, 255, 255, int(255 * al)), 2)
    counter(im, s)
    # words (labels, not explanations)
    def say(t0, t1, s_, y=380, size=78, col=(246, 240, 226)):
        if t0 <= s < t1:
            a_ = smooth(prog(s, t0, t0 + 0.2)) * (1 - smooth(prog(s, t1 - 0.2, t1)))
            text(im, W / 2, y, s_, size, col=col, a=a_)
    say(S_UP0 + 0.05, S_UP0 + 0.9, "BROKEN.", y=420, size=96)
    say(S_UP0 + 0.95, 7.9, "...INTO GOLD.", y=420, size=96, col=GOLD)
    say(S_STORM0 + 0.15, S_SLOPE0, "THE STORM HIT.", y=420)
    say(S_SLOPE0 + 0.4, 14.2, "HE DIDN'T STOP.", y=420, col=GOLD)
    say(14.5, S_OVER0 + 0.1, "THEY DID.", y=420)
    for j, (ln, col, t0) in enumerate((("THEY LEFT HIM", (246, 240, 226), S_LINE1), ("AT THE BOTTOM.", (246, 240, 226), S_LINE1),
                                       ("HE MET THEM", GOLD, S_LINE2), ("AT THE TOP.", GOLD, S_LINE2))):
        a_ = smooth(prog(s, t0, t0 + 0.35))
        if a_ > 0:
            text(im, W / 2, 200 + j * 90 + (36 if j >= 2 else 0), ln, 80, col=col, a=a_)
    # flash on the hits
    for at, amt in ((S_CATCH, 60), (S_SNAP, 90), (S_LAND, 80), (S_POWER, 110), (S_TOPLAND, 130)):
        if at <= s < at + 0.2:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(amt * (1 - (s - at) / 0.2)))))
    # cuts: a quick white blink
    for cs in CUTS[2:]:
        v = video_of(cs)
        if abs(t - v) < 0.05:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 70)))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    acc = None
    for k in range(2):
        f = frame((i + k / 4) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Rynos Theme.mp3"
HIT = 53.0          # the track's big hit lands on the sunrise


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    t_sun = video_of(S_SUN + 0.3)
    put(out, track(MUSIC, max(0.0, HIT - t_sun), DUR), 0.0, 1.5, fin=0.05, fout=1.2)
    tt = np.arange(n) / SR
    wind = noise(DUR, 3, lo=150, hi=1800)[:n]
    wind = np.pad(wind, (0, n - len(wind)))
    lvl = 0.05 + 0.25 * np.array([storm(story(x)) for x in tt[::SR // 20]])
    lvl = np.interp(tt, tt[::SR // 20], lvl)
    out += (wind * lvl)[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    burst(video_of(S_COLL), 0.5, 80, 2000, 0.8, 21)                    # the snow bridge breaks
    burst(video_of(S_CATCH), 0.25, 60, 900, 0.9, 22)                   # the rope catches
    mix_in(out, tone(55, 0.5, (1, 2), a=0.002, d=0.4), video_of(S_CATCH), 0.5, 0.0)
    mix_in(out, tone(3200, 0.25, (1, 2), a=0.001, d=0.2) * 0.4, video_of(S_GLINT + 0.1), 0.35, 0.0)   # glint
    burst(video_of(S_SNAP), 0.18, 1500, 8000, 1.0, 23)                 # SNAP
    fall = noise(0.9, 24, lo=300, hi=3000)[:int(0.9 * SR)] * np.linspace(0.2, 1.0, int(0.9 * SR))
    mix_in(out, fall, video_of(S_SNAP + 0.05), 0.35, 0.0)               # wind of the fall
    burst(video_of(S_LAND), 0.6, 40, 1200, 1.0, 25)                    # THUD into the snow
    mix_in(out, tone(45, 0.9, (1, 2), a=0.002, d=0.8), video_of(S_LAND), 0.8, 0.0)
    for e in FBV:
        burst(e - 0.12, 0.3, 400, 6000, 0.25, 26)
    burst(video_of(S_FB) + FB_DUR * 0.62, 0.35, 900, 7000, 0.5, 27)   # the photo cracks
    mix_in(out, tone(880, 1.2, (1, 2, 3), a=0.01, d=1.1) * 0.3, video_of(S_UP0 + 0.95), 0.35, 0.0)   # gold chime
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "cutrope"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.2, 0.6, 1.8, 2.6, 3.1, 4.4, None, 6.6, 7.15, 7.9, 8.8, 9.75, 10.6, 11.6, 13.1, 14.6, 15.2, S_OVER0 + 0.3,
              (S_OVER0 + S_OVER1) / 2, 17.6, 18.5, S_TOPLAND + 0.05, S_PULL + 0.6, S_END - 0.3]
        ts = [float(a) for a in sys.argv[2:]] or [(FBV[0] + 1.2 if x is None else video_of(x)) for x in ss]
        cols = 8
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (216 * cols, 384 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((216, 384), Image.LANCZOS), ((j % cols) * 216, (j // cols) * 384))
        p = os.path.join(HERE, "cutrope", "stills.png")
        sheet.save(p)
        print(p, "duration", round(DUR, 1))
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out],
                         stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
