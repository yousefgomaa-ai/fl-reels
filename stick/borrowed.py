#!/usr/bin/env python3
"""BORROWED LEGS vs OWN TWO HANDS - portrait 1080x1920, ~22 s. Built from the owner's reference idea (new design, new title).

Split screen: TOP = MONEY, BOTTOM = HARD WORK. The same four-stage course, side by side:
  1 RIVER   money runs across a bridge made of people lying in the water (throws cash). Hard work swims.
  2 SLOPE   money is carried on a litter by four people. Hard work keeps falling and getting up.
  3 STORM   money sits under an umbrella, still carried. A log rolls into hard work and he lies in the rain.
  4 CLIFF   money climbs a tower of people, hard work climbs the bare wall. The tower collapses. Hard work reaches the top at sunrise.
  END       MONEY BORROWED LEGS. / WORK GREW ITS OWN.

Motion (all CMU): run 09_01, walk 07_01, swim 125_06, trip 104_13, dive 90_16, get up 140_01, knocked back 90_18, sit 13_04,
ladder 14_33, joy 79_69, sad 79_71.

    python3 stick/borrowed.py --stills [t ...]   -> stick/borrowed/stills.png
    python3 stick/borrowed.py stick/borrowed.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import twodads as T  # noqa
import needwin as N  # noqa
import closer as C  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
import plank as PK  # noqa
from janitor import seg3, poly3  # noqa
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, write_wav  # noqa
from money_chars import GOLD  # noqa
from money import put, track  # noqa
from orbit3d import shift3, blend3, to_floor  # noqa
from biz import sky, box  # noqa
from porchlight import P3s, run_s, walk_s, loop_s, cam_at, gblob, say_overlay, tint  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "borrowed"
FPS, SR, SPEED = 30, 44100, 1.15
BOLD = N.BOLD
HW, HH = W, H // 2
T.LBL = ["MONEY", "HARD WORK"]

SWIM, GETUP, KOF = "125/125_06", "140/140_01", "090/90_18"
IDLE, SITC, JOY, SADC = "079/79_73", "013/13_04", "079/79_69", "079/79_71"

# ------------------------------------------------------------------ the course (world units)
S1D, S2D, S3D, S4D = 5.2, 5.6, 5.4, 8.6
T1, T2, T3, T4 = 0.0, S1D, S1D + S2D, S1D + S2D + S3D
VDUR = T4 + S4D
NF = int(round(VDUR / SPEED * FPS))
T_END_TXT = VDUR - 3.4
X_BANK, X_TOP, X_WALL = 1450.0, 2010.0, 2400.0
Y_PL = 140.0                      # the plateau
WZ = 95.0                         # the cliff face
WALL_H = 280.0
Y_TOP = Y_PL + WALL_H
CLIMB_Z = -8.0
TC = T4 + 5.4                     # the tower collapses
KM, KW = 0.85, 0.85               # figure scales

WHITE = T.WHITE
MONEY = dict(body=WHITE, shirt=None, pants=None, acc=())
WORK = dict(body=WHITE, shirt=None, pants=None, acc=())
CROWD = [dict(body=(104 + 6 * i, 110 + 4 * i, 128 + 2 * i), shirt=None, pants=None, acc=()) for i in range(6)]


def gy(x):
    if x < X_BANK:
        return 0.0
    return Y_PL * clamp((x - X_BANK) / (X_TOP - X_BANK))


def hat_fn(d, cam, q, hd, hp, R, ps):
    """a top hat on the head (drawn at 2x)"""
    d.ellipse(((hp[0] - R * 1.35) * K, (hp[1] - R * 1.05) * K, (hp[0] + R * 1.35) * K, (hp[1] - R * 0.7) * K), fill=(20, 20, 28, 255))
    d.rounded_rectangle(((hp[0] - R * 0.85) * K, (hp[1] - R * 2.15) * K, (hp[0] + R * 0.85) * K, (hp[1] - R * 0.85) * K), int(R * 0.12 * K), fill=(24, 24, 34, 255), outline=(8, 8, 12, 255), width=int(2 * K))
    d.rectangle(((hp[0] - R * 0.85) * K, (hp[1] - R * 1.35) * K, (hp[0] + R * 0.85) * K, (hp[1] - R * 1.05) * K), fill=(196, 160, 70, 255))


def fig(st, cam, p, hd, spec, expr, k, floor_y=None):
    """the channel's usual figure: white (or grey for the crowd), shaded, with eyes"""
    if floor_y is not None:
        q0 = T.BZ.full(p, hd)
        d = ImageDraw.Draw(st)
        fx = (q0["fl"][0] + q0["fr"][0]) / 2
        fz = (q0["fl"][2] + q0["fr"][2]) / 2
        for kk, al in ((1.0, 50), (0.7, 60), (0.42, 70)):
            pts = [cam.pt((fx + math.cos(t_) * 52 * k * kk, floor_y + 0.8, fz + math.sin(t_) * 24 * k * kk)) for t_ in np.linspace(0, 2 * math.pi, 22)]
            poly(d, pts, (4, 5, 10, al))
    sp, q = T.BZ.figure3(st, cam, p, hd, spec["body"], None, expr, None, False, True)
    return {"head": cam.pt(q["head"])}, q


# ------------------------------------------------------------------ motion helpers
def lying(x, y, z, k, wob=0.0):
    p = N.to_floor(P3s(N.DIVE, 3.95, x, z, math.pi, k), 1.0)
    return shift3(p, 0.0, y + wob, 0.0)


def fall_pose(v, x, z, k, y=0.0):
    """trip (real clip) then face-plant forward (the dive clip faces -x, so it is turned round to fall toward +x)"""
    q = P3s(N.TRIP, lerp(0.62, 1.18, clamp(v / 0.55)), x, z, 0.0, k)
    if v >= 0.42:
        dv = P3s(N.DIVE, lerp(3.3, 3.95, clamp((v - 0.5) / 0.45)), x, z, math.pi, k)
        q = N.blend3(q, dv, smooth(clamp((v - 0.42) / 0.16)))
    if v > 0.3:
        q = N.to_floor(q, smooth(clamp((v - 0.3) / 0.3)))
    return shift3(q, 0.0, y, 0.0)


KC = 0.5                           # scale of everybody on the cliff


def limb_ik(p, k, arms, legs, lat=None, arm_pole=None, abs_arms=False):
    """re-aim the four limbs of a mocap pose: arms/legs are dicts side -> (dx, dy, dz) offsets of hand/foot from where the clip put them"""
    S_ = T.S * k
    q = dict(p)
    lat = np.array([0.0, 0.0, 1.0]) if lat is None else np.asarray(lat, float)
    for sg, nm in ((-1, "l"), (1, "r")):
        sh = p["neck"] + lat * sg * PK.HALF_SH * k + np.array([0, -4 * k, 0])
        A1, A2 = float(np.linalg.norm(p["e" + nm] - sh)), float(np.linalg.norm(p["h" + nm] - p["e" + nm]))
        if nm in arms:
            tgt = np.array(arms[nm], float) if abs_arms else p["h" + nm] + np.array(arms[nm]) * k
            pole = np.array([-0.3, 0.2, 0.7 * sg]) if arm_pole is None else np.asarray(arm_pole(sg), float)
            el, hd_ = N.ik3(sh, tgt, A1, A2, pole)
            q["e" + nm], q["h" + nm] = el, hd_
        hp = p["hip"] + lat * sg * 5 * k
        L1, L2 = float(np.linalg.norm(p["k" + nm] - hp)), float(np.linalg.norm(p["f" + nm] - p["k" + nm]))
        if nm in legs:
            tgt = p["f" + nm] + np.array(legs[nm]) * k
            kn, ft = N.ik3(hp, tgt, L1, L2, np.array([1.0, 0.2, 0.0]))
            q["k" + nm], q["f" + nm] = kn, ft
    return q


def crawl_pose(t, x, z, k):
    """hands and knees (the four-point stance inside the real get-up clip) with the limbs moving in turn"""
    base = N.to_floor(P3s(GETUP, 2.95, x, z, math.pi, k), 1.0)
    ph = t * 1.5
    c = lambda o: math.sin(2 * math.pi * (ph + o))          # noqa
    up = lambda o: max(0.0, math.cos(2 * math.pi * (ph + o))) * 14      # noqa
    arms = {"l": (20 * c(0.0), up(0.0), 0), "r": (20 * c(0.5), up(0.5), 0)}
    legs = {"l": (-18 * c(0.5), up(0.5) * 0.7, 0), "r": (-18 * c(0.0), up(0.0) * 0.7, 0)}
    q = limb_ik(base, k, arms, legs)
    return shift3(q, 0.0, 3 * abs(math.sin(2 * math.pi * ph)), 0.0)


def swim_pose(t, x, k):
    """a front crawl: the prone pose of the dive clip with the arms taking turns over the water and the feet kicking"""
    base = N.to_floor(P3s(N.DIVE, 3.95, x, 0.0, math.pi, k), 1.0)
    base["head"] = base["head"] + np.array([6 * k, 12 * k, 0])
    ph = t * 1.1
    arms, legs = {}, {}
    for nm, off in (("l", 0.0), ("r", 0.5)):
        a = 2 * math.pi * (ph + off)
        arms[nm] = (45 * math.cos(a) + 25, 38 * math.sin(a), 0)
        legs[nm] = (0, 9 * math.sin(2 * math.pi * 3.2 * t + (0 if nm == "l" else math.pi)), 0)
    return limb_ik(base, k, arms, legs)


def tread_pose(t, x, k):
    """struggling upright in deep water: arms thrash overhead"""
    base = P3s(IDLE, 1.0 + 0.2 * t, x, 0.0, math.pi, k)
    arms = {"l": (10, 80 + 40 * math.sin(t * 9), 0), "r": (10, 80 + 40 * math.sin(t * 9 + 2.4), 0)}
    return limb_ik(base, k, arms, {})


def splash(st, cam, x, z, u, n=10, scale=1.0, rate=1.0):
    d = ImageDraw.Draw(st)
    for j in range(n):
        ph_ = (u * 1.3 * rate + j / n) % 1.0
        rg = np.random.default_rng(j + int(u * 1.3 * rate + j / n) * 17)
        vx, vy = rg.uniform(-60, 80) * scale, rg.uniform(70, 140) * scale
        pos = (x + vx * ph_, 2 + vy * ph_ - 0.5 * 260 * scale * ph_ * ph_ * 2, z + rg.uniform(-20, 20))
        if pos[1] > 0:
            c = cam.pt(pos)
            zz = cam.scale_at(pos)
            ell(d, c[0], c[1], 3.0 * zz * scale, 3.0 * zz * scale, (220, 236, 255, int(220 * (1 - ph_))))


def rock_ball(st, cam, x, g, u, r=26.0):
    d = ImageDraw.Draw(st)
    c = cam.pt((x, g + r, 0))
    zz = cam.scale_at((x, g + r, 0))
    ell(d, c[0], c[1], r * zz, r * zz, (118, 124, 146, 255), (36, 40, 58, 255), 2.4)
    a = -x * 0.04
    line(d, [c, (c[0] + math.cos(a) * r * zz * 0.8, c[1] + math.sin(a) * r * zz * 0.8)], (70, 76, 96, 255), 2.4)
    ell(d, c[0] - r * zz * 0.3, c[1] - r * zz * 0.3, r * zz * 0.22, r * zz * 0.16, (170, 176, 196, 200))


def climb_pose(tt, x, hip_y, z=CLIMB_Z, f=KC):
    """the real ladder-climb clip, scaled about the hip and pinned so the hip is at (x, hip_y, z)"""
    p = C._raw_climb(tt, 0.0)
    h0 = p["hip"].copy()
    p = {j: h0 + (v - h0) * f for j, v in p.items()}
    return shift3(p, x - h0[0], hip_y - h0[1], z - h0[2])


def raise_arms(p, k, tgt):
    S_ = T.S * k
    A1, A2 = N.SEG["el"] * S_, N.SEG["hl"] * S_
    q = dict(p)
    lat = np.array([0.0, 0.0, 1.0])
    for sg, nm in ((-1, "l"), (1, "r")):
        sh = p["neck"] + lat * sg * PK.HALF_SH * k + np.array([0, -4 * k, 0])
        el, hnd = N.ik3(sh, np.asarray(tgt, float) + lat * sg * 6 * k, A1, A2, np.array([0.0, -0.4, 0.5 * sg]))
        q["e" + nm], q["h" + nm] = el, hnd
    return q


# ------------------------------------------------------------------ who is where
def work_x(u):
    """(x, mode, local time) of HARD WORK on the course"""
    if u < T2:
        return 100.0 + 260.0 * u, "swim", u
    if u < T3:
        t = u - T2
        seg = [(0, 2.0, 1450, 1580, "crawl"), (2.0, 2.5, 1580, 1530, "slide"), (2.5, 2.8, 1530, 1530, "lie"), (2.8, 4.0, 1530, 1550, "getup"),
               (4.0, 5.6, 1550, 2010, "run")]
    elif u < T4:
        t = u - T3
        seg = [(0, 1.3, 2010, 2300, "run"), (1.3, 2.15, 2300, 2270, "hit"), (2.15, 2.7, 2270, 2270, "lie"), (2.7, 3.9, 2270, 2290, "getup"),
               (3.9, 5.4, 2290, 2370, "walk")]
    else:
        t = u - T4
        if t < 1.0:
            return lerp(2370, X_WALL, smooth(t / 1.0)), "walk2", t
        return X_WALL, "climb", t - 1.0
    for a, b, x0, x1, m in seg:
        if t < b or (a, b) == seg[-1][:2]:
            return lerp(x0, x1, clamp((t - a) / max(1e-6, b - a))), m, t - a
    return seg[-1][3], seg[-1][4], 0.0


def money_xy(u):
    if u < T2:
        return 100.0 + 250.0 * u
    x = 1450.0 + 100.0 * (u - T2)
    return min(x, X_WALL - 30.0) if u < T4 - 0.6 else lerp(X_WALL - 30.0, X_WALL, smooth(prog(u, T4 - 0.6, T4)))


def climb_t(u):
    return u - T4 - 0.7


def money_y(u):
    """hip height of money in the cliff stage (and in his fall)"""
    t = climb_t(u)
    if u < TC:
        return Y_PL + 30.0 + 205.0 * smooth(clamp(t / (TC - T4 - 0.7)))
    tf = u - TC
    return max(Y_PL + 30.0, Y_PL + 235.0 - 0.5 * 1500.0 * tf * tf)


def work_hip(t):
    return Y_PL + 30.0 + 40.0 * min(t, 5.5)


def focus(ph, u):
    if ph == 0:
        if u < T2:
            return 100.0 + 250.0 * u, 105.0
        if u < T4:
            x = money_xy(u)
            return x, gy(x) + (150.0 if u < T4 - 0.6 else 105.0)
        if u < TC:
            return X_WALL, money_y(u) + 30.0 if u > T4 + 1 else lerp(Y_PL + 100.0, money_y(u) + 30.0, smooth(prog(u, T4, T4 + 1.0)))
        return X_WALL, lerp(money_y(TC) + 30.0, Y_PL - 45.0, smooth(prog(u, TC, TC + 1.2)))
    x, m, t = work_x(u)
    if m == "climb":
        return x, work_hip(t) + 30.0
    if m == "swim":
        return x, 40.0
    return x, gy(x) + 105.0


SHAKES = [(T2 + 2.0, 16.0), (T3 + 1.3, 18.0), (TC, 22.0), (TC + 0.9, 12.0)]


def make_cam(ph, u, w, h):
    fx, fy = focus(ph, u)
    k4 = smooth(prog(u, T4 - 0.6, T4 + 1.0))
    if ph == 1 and u > T4 + 6.2:
        k4 = 1.0
    yaw = lerp(-0.30, -0.5, k4)
    dist = lerp(1200.0, 780.0, k4)
    pitch = lerp(0.08, 0.05, k4)
    if ph == 1:                                    # a high camera over the water so the swimming reads
        pitch = lerp(0.34, pitch, smooth(prog(u, T2 - 0.2, T2 + 0.8)))
        dist = lerp(1050.0, dist, smooth(prog(u, T2 - 0.2, T2 + 0.8)))
    sx = sy = 0.0
    for te, amp in SHAKES:
        a = amp * math.exp(-(u - te) * 7.0) if u >= te else 0.0
        sx += a * math.sin(u * 61.0)
        sy += a * math.cos(u * 53.0)
    return cam_at((fx + lerp(210.0, 20.0, k4) + sx, fy + sy, 30.0), yaw, pitch, dist, w, h, 0.64)


# ------------------------------------------------------------------ the world
def tree_dead(d, cam, x, z, hgt, rg, col):
    seg3(d, cam, np.array([x, -20, z]), np.array([x + rg.uniform(-14, 14), hgt, z]), col, 10)
    for _ in range(7):
        y0 = rg.uniform(0.35, 0.95) * hgt
        dx = rg.uniform(-1, 1) * hgt * 0.35
        a = np.array([x, y0, z])
        b = a + np.array([dx, rg.uniform(0.1, 0.35) * hgt, 0])
        seg3(d, cam, a, b, col, 5)
        seg3(d, cam, b, b + np.array([dx * 0.4, rg.uniform(0.05, 0.2) * hgt, 0]), col, 3)


def bg(st, cam, w, h, ph, u):
    sun = smooth(prog(u, T4 + 6.2, T4 + 8.2)) if ph == 1 else 0.0
    top = lerp(6, 70, sun), lerp(8, 40, sun), lerp(22, 50, sun)
    bot = lerp(30, 230, sun), lerp(42, 150, sun), lerp(78, 70, sun)
    sky(st, tuple(int(v) for v in top), tuple(int(v) for v in bot), stars=(sun < 0.3))
    d = ImageDraw.Draw(st)
    cx = cam.C[0]
    # the moon (or sun) and its glow, fixed on the screen
    mx, my = 170.0, 170.0 + 120 * sun
    for rr, al in ((170, 20), (110, 30), (70, 50)):
        ell(d, mx, my, rr, rr, ((255, 220, 150) if sun > 0.2 else (190, 210, 255)) + (int(al * (1 + sun)),))
    ell(d, mx, my, 34, 34, (255, 232, 170, 255) if sun > 0.2 else (226, 232, 246, 255))
    # far hills and dead trees
    rg = np.random.default_rng(11)
    for zz, col in ((1500, (12, 16, 32)), (1000, (16, 22, 40))):
        pts = [cam.pt((cx - 3500, -60, zz))]
        for xx in np.arange(cx - 3500, cx + 3600, 260):
            pts.append(cam.pt((xx, 120 + 160 * math.sin(xx * 0.0023 + zz) + 90 * math.sin(xx * 0.0071), zz)))
        pts.append(cam.pt((cx + 3600, -60, zz)))
        poly(d, pts, tint(col, 1.0 + 0.9 * sun * (1 if ph == 1 else 0)) + (255,))
    for xx in np.arange(int((cx - 2200) // 340) * 340, cx + 2600, 340):
        r_ = np.random.default_rng(int(abs(xx)) % 9973)
        tree_dead(d, cam, xx + r_.uniform(-80, 80), 520 + r_.uniform(0, 300), 380 + r_.uniform(0, 160), r_, (14, 18, 30, 255))
    for xx in np.arange(int((cx - 2000) // 560) * 560, cx + 2400, 560):
        r_ = np.random.default_rng(int(abs(xx) + 7) % 9973)
        tree_dead(d, cam, xx + r_.uniform(-100, 100), 250 + r_.uniform(0, 120), 300 + r_.uniform(0, 140), r_, (22, 26, 40, 255))
    gblob(st, cam, (cx, 20, 900), 1400, (90, 120, 190) if sun < 0.2 else (255, 190, 110), 0.30, 0.25)
    # the river
    wx0, wx1 = cx - 3000, X_BANK
    if wx0 < wx1:
        poly3(d, cam, [(wx0, -140, -300), (wx1, -140, -300), (wx1, -140, 1000), (wx0, -140, 1000)], (14, 22, 40, 255))
        poly3(d, cam, [(wx0, 0, -260), (wx1, 0, -260), (wx1, 0, 900), (wx0, 0, 900)], (24, 40, 74, 255))
        gblob(st, cam, (min(cx, wx1 - 100), 0, 400), 900, (150, 190, 255), 0.18, 0.2)
        for j in range(70):
            gxx = cx - 900 + (j * 211) % 2000
            if gxx > wx1:
                continue
            gzz = -200 + (j * 97) % 600
            gl = 40 + (j * 13) % 40
            ph_ = math.sin(u * 1.6 + j)
            a0 = cam.pt((gxx + 20 * ph_, 0.5, gzz))
            a1 = cam.pt((gxx + gl + 20 * ph_, 0.5, gzz))
            line(d, [a0, a1], (200, 224, 255, int(60 + 50 * abs(ph_))), 2.2)
    # the slope and plateau: slabs with a dark front face
    rock = (46, 54, 78) if sun < 0.2 else tint((46, 54, 78), 1.0)
    x0 = X_BANK
    polys = [(X_BANK, 0, X_TOP, Y_PL), (X_TOP, Y_PL, X_WALL + 700, Y_PL)]
    for a, ya, b, yb in polys:
        poly3(d, cam, [(a, ya, -300), (b, yb, -300), (b, yb, 900), (a, ya, 900)], rock + (255,))
        poly3(d, cam, [(a, ya, -300), (b, yb, -300), (b, -160, -300), (a, -160, -300)], tint(rock, 0.55) + (255,))
    rg2 = np.random.default_rng(5)
    for _ in range(70):                           # cracks and pebbles on the slab
        xx = rg2.uniform(X_BANK, X_WALL + 600)
        zz = rg2.uniform(-260, 80)
        yy = gy(xx) + 0.6
        seg3(d, cam, np.array([xx, yy, zz]), np.array([xx + rg2.uniform(-60, 60), yy, zz + rg2.uniform(-18, 18)]), (26, 32, 52, 255), 3)
    for xx in np.arange(X_BANK + 40, X_TOP, 70):  # terraces on the slope face
        seg3(d, cam, np.array([xx, gy(xx) + 0.8, -296]), np.array([xx + 36, gy(xx + 36) + 0.8, -296]), (70, 80, 110, 255), 3)
    # the cliff
    bx0, bx1 = X_WALL - 520, X_WALL + 700
    wall = (50, 60, 90) if sun < 0.2 else (120, 100, 96)
    poly3(d, cam, [(bx0, Y_PL, WZ), (bx1, Y_PL, WZ), (bx1, Y_TOP, WZ), (bx0, Y_TOP, WZ)], wall + (255,))
    for xx in np.arange(bx0, bx1, 90):                              # facets
        for yy in np.arange(Y_PL, Y_TOP, 80):
            r_ = np.random.default_rng(int(xx * 7 + yy) % 99991)
            sh = r_.uniform(0.72, 1.3)
            poly3(d, cam, [(xx + r_.uniform(0, 14), yy + r_.uniform(0, 12), WZ - 0.5), (xx + 90, yy + r_.uniform(0, 20), WZ - 0.5),
                           (xx + 90 - r_.uniform(0, 20), yy + 80, WZ - 0.5), (xx, yy + 80 - r_.uniform(0, 14), WZ - 0.5)], tint(wall, sh) + (255,))
    poly3(d, cam, [(bx0, Y_TOP, WZ), (bx1, Y_TOP, WZ), (bx1, Y_TOP, 900), (bx0, Y_TOP, 900)], tint(wall, 1.25) + (255,))      # the summit
    if cam.C[0] < bx0:
        poly3(d, cam, [(bx0, Y_TOP, WZ), (bx0, Y_PL, WZ), (bx0, Y_PL, 900), (bx0, Y_TOP, 900)], tint(wall, 0.6) + (255,))
    if ph == 1:                                                                                                   # pegs driven into the rock
        for j in range(int((WALL_H - 30) / 20)):
            yy = Y_PL + 20 + j * 20
            seg3(d, cam, np.array([X_WALL - 12, yy, WZ - 1]), np.array([X_WALL - 12, yy, WZ - 14]), (170, 176, 196, 255), 4)
            seg3(d, cam, np.array([X_WALL + 14, yy + 10, WZ - 1]), np.array([X_WALL + 14, yy + 10, WZ - 14]), (170, 176, 196, 255), 4)
    # a mist band at the water and at the foot of the cliff
    gblob(st, cam, (X_BANK - 100, 10, 100), 500, (130, 160, 220), 0.16 * (1 - sun), 0.25)
    gblob(st, cam, (X_WALL, Y_PL + 20, 60), 520, (130, 150, 200), 0.14 * (1 - sun), 0.25)
    # rain
    amt = smooth(prog(u, T3, T3 + 0.8)) * (1 - sun)
    if amt > 0.02:
        r3 = np.random.default_rng(int(u * 40) % 100000)
        for _ in range(int(130 * amt)):
            x, y = r3.uniform(0, w), r3.uniform(0, h)
            line(d, [(x, y), (x - 10, y + 36)], (176, 196, 236, int(90 * amt)), 1.5)


def water_sheet(st, cam, x0, x1, ph=0):
    """a translucent front face of the river: hides what is under the surface"""
    d = ImageDraw.Draw(st)
    poly3(d, cam, [(x0, 0, -60), (x1, 0, -60), (x1, -140, -60), (x0, -45, -60)], (22, 40, 76, 130))
    a, b = cam.pt((x0, 0, -60)), cam.pt((x1, 0, -60))
    line(d, [a, b], (170, 200, 245, 110), 2.4)


def ripple(st, cam, x, z, u, r0=40.0, n=3, y=0.8):
    d = ImageDraw.Draw(st)
    for j in range(n):
        ph_ = (u * 0.9 + j / n) % 1.0
        r = r0 * (0.5 + ph_ * 1.6)
        pts = [cam.pt((x + math.cos(t) * r * 1.6, y, z + math.sin(t) * r * 0.55)) for t in np.linspace(0, 2 * math.pi, 24)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            line(d, [a, b], (190, 214, 255, int(120 * (1 - ph_))), 1.8)


def bill(st, cam, c3, rot, a=1.0):
    d = ImageDraw.Draw(st)
    P = T.quad(cam, c3, 34, 16, rot)
    poly(d, P, (96, 190, 110, int(255 * a)), (30, 90, 50, int(255 * a)), 1.2)


def cash(st, cam, x0, u, t_from, t_to, speed, ytop=100.0):
    """a stream of bills thrown from the hand while money is moving"""
    for j in range(40):
        tb = t_from + j * 0.09
        if tb > t_to:
            break
        age = u - tb
        if not (0 <= age < 1.4):
            continue
        xb = x0(tb) + 40
        rg = np.random.default_rng(j + 3)
        vx, vy, vz = rg.uniform(40, 160), rg.uniform(120, 260), rg.uniform(-60, 90)
        pos = np.array([xb + vx * age, ytop + vy * age - 0.5 * 700 * age * age, vz * age])
        if pos[1] > 2:
            bill(st, cam, pos, age * 7 + j)


# ------------------------------------------------------------------ the panel
def lit_bubble(ex, key):
    return ex.get(key)


def draw_panel(st, w, h, s, ph):
    u = s
    cam = make_cam(ph, u, w, h)
    bg(st, cam, w, h, ph, u)
    d = ImageDraw.Draw(st)
    ex = {}
    if ph == 0:
        draw_money(st, cam, u, ex)
    else:
        draw_work(st, cam, u, ex)
    return ex


# ---- MONEY
BR_X = [300.0 + 96.0 * i for i in range(12)]          # where the bridge people lie


def bridge_person(i, u):
    """(pose, state): person i runs ahead of money from the path, throws himself face down, and stays as a stepping stone"""
    xi = BR_X[i]
    td = (xi - 360.0) / 250.0
    k = 0.9
    if u < td - 0.8:
        return None, "wait"
    if u < td:
        tau = smooth((u - (td - 0.8)) / 0.8)
        x = lerp(xi - 460.0, xi - 60.0, tau)
        z = lerp(-130.0, 0.0, tau)
        return run_s(x * 1.0, x, z, 0.0, k), "run"
    if u < td + 0.9:
        v = (u - td) / 0.9
        x = lerp(xi - 60.0, xi, smooth(v))
        return fall_pose(clamp(v), x, 0.0, k, y=2.0), "dive"
    return lying(xi, 2.0, 0.0, k, wob=1.5 * math.sin(u * 3 + i)), "lie"


def draw_money(st, cam, u, ex):
    d = ImageDraw.Draw(st)
    xm = money_xy(u)
    if u < T2:
        runners = []
        for i in range(len(BR_X)):
            if abs(BR_X[i] - xm) > 900:
                continue
            p, state = bridge_person(i, u)
            if p is None:
                continue
            if state == "run":
                runners.append((i, p))
                continue
            fig(st, cam, p, 0.0, CROWD[i % 6], "shocked" if state == "dive" else "sad", 0.9)
            if state == "dive" and u - (BR_X[i] - 360.0) / 250.0 > 0.5:
                splash(st, cam, BR_X[i], 0.0, u, 6, 0.9, 1.5)
            if state == "lie":
                ripple(st, cam, BR_X[i], 0.0, u + i * 0.13, 36, 2)
        p = run_s(xm, xm, 0.0, 0.0, KM)
        p = shift3(p, 0.0, 22.0, 0.0)
        cash(st, cam, lambda t: 100.0 + 250.0 * t, u, 0.1, T2, 1.0, 150.0)
        sp, q = fig(st, cam, p, -0.45, MONEY, "smug", KM)
        draw_case(st, cam, q["hr"] + np.array([0.0, -4.0, -8.0]), KM, 9)
        for i, pr in runners:                                   # the ones still running ahead are nearer the camera
            fig(st, cam, pr, -0.3, CROWD[i % 6], "determined", 0.9, floor_y=0.0)
        ex["m"] = sp
        return
    if u < T4:
        litter(st, cam, u, ex)
        return
    cliff_money(st, cam, u, ex)


def litter(st, cam, u, ex):
    d = ImageDraw.Draw(st)
    xm = money_xy(u)
    carried = u < T4 - 0.6
    yb = gy(xm) + 172.0
    bk = 0.78
    bearers = [(-95, -46), (-95, 46), (95, -46), (95, 46)]
    order = sorted(bearers, key=lambda b: -b[1])
    umbrella = u > T3
    if carried:
        for bi, (dx, dz) in enumerate(order):
            bx = xm + dx
            p = walk_s(bx * 1.6, bx, dz, 0.0, bk)
            p = shift3(p, 0.0, gy(bx), 0.0)
            p = raise_arms(p, bk, (bx + 6, gy(xm) + 168.0, dz))
            if dz > 0:
                fig(st, cam, p, -0.3, CROWD[bi % 6], "tired", bk, floor_y=gy(bx))
        # the board and the chair
        box(d, cam, xm - 125, xm + 125, yb, yb + 10, -62, 62, (92, 66, 44))
        for dz in (-62, 62):
            seg3(d, cam, np.array([xm - 125, yb + 10, dz]), np.array([xm + 125, yb + 10, dz]), (150, 114, 70, 255), 4)
        box(d, cam, xm - 22, xm + 26, yb + 10, yb + 40, -22, 22, (120, 40, 52))
        box(d, cam, xm - 28, xm - 18, yb + 40, yb + 100, -22, 22, (120, 40, 52))
        ps = loop_s(SITC, 4.6, 7.4, u, xm, 0.0, 0.0, KM)
        low = min(ps["fl"][1], ps["fr"][1])
        ps = shift3(ps, 0.0, yb + 12 - low + 40 * KM * 0, 0.0)
        sp, q = fig(st, cam, ps, -0.5, MONEY, "smug", KM)
        ex["m"] = sp
        if umbrella:                                                                         # an umbrella on a pole fixed to the board
            top = np.array([xm - 8, yb + 270.0, 0.0])
            seg3(d, cam, np.array([xm - 8, yb + 10, 0.0]), top, (70, 56, 40, 255), 5)
            pts = [cam.pt(top + np.array([math.cos(t) * 150, math.sin(t) * 46, 0])) for t in np.linspace(0, math.pi, 22)]
            poly(d, pts, (44, 24, 34, 255), (10, 6, 10, 255), 2.2)
            for t in np.linspace(0.3, math.pi - 0.3, 5):
                line(d, [cam.pt(top), cam.pt(top + np.array([math.cos(t) * 150, math.sin(t) * 46, 0]))], (86, 46, 60, 200), 1.6)
        for bi, (dx, dz) in enumerate(order):
            bx = xm + dx
            if dz < 0:
                p = walk_s(bx * 1.6, bx, dz, 0.0, bk)
                p = shift3(p, 0.0, gy(bx), 0.0)
                p = raise_arms(p, bk, (bx + 6, gy(xm) + 168.0, dz))
                fig(st, cam, p, -0.3, CROWD[(bi + 2) % 6], "tired", bk, floor_y=gy(bx))
        # draw the near bearers last (they are in front)
        for bi, (dx, dz) in enumerate(order):
            if dz > 0:
                pass
        if u < T3 + 0.01:
            cash(st, cam, lambda t: 1450.0 + 100.0 * (t - T2), u, T2 + 0.1, T2 + 2.2, 1.0, yb + 60)
    else:
        # steps off and walks to the foot of the cliff; the bearers stand by
        k = smooth(prog(u, T4 - 0.6, T4))
        x = xm
        for bi, (dx, dz) in enumerate(order):
            bx = X_WALL - 60 + dx * 0.4
            fig(st, cam, loop_s(IDLE, 0.3, 2.5, u, bx, dz * 1.4, -math.pi / 2, bk), -0.5, CROWD[bi % 6], "tired", bk, floor_y=Y_PL)
        p = walk_s(x, x, 0.0, 0.0, KM)
        p = shift3(p, 0.0, Y_PL, 0.0)
        sp, q = fig(st, cam, p, -0.5, MONEY, "smug", KM, floor_y=Y_PL)
        ex["m"] = sp


def tower_hips():
    return [Y_PL + 24.0 + 32.0 * i for i in range(7)]


def draw_case(st, cam, hand, k, n_bills):
    """the briefcase of cash in his hand; it is open, and the bills inside run out"""
    d = ImageDraw.Draw(st)
    w, h_, dz = 30 * k * 2, 20 * k * 2, 10 * k * 2
    box(d, cam, hand[0] - w / 2, hand[0] + w / 2, hand[1] - h_, hand[1], hand[2] - dz, hand[2] + dz, (112, 70, 36))
    d2 = ImageDraw.Draw(st)
    for j in range(int(n_bills)):
        c = cam.pt((hand[0] - w / 2 + 4 + (j * 5) % (w - 8), hand[1] + 2 + (j % 3) * 1.5, hand[2]))
        poly(d2, T.quad(cam, (hand[0] - w / 2 + 4 + (j * 5) % (w - 8), hand[1] + 2 + (j % 3) * 1.5, hand[2]), 9 * k * 2, 5 * k * 2, 0.2 * j), (96, 190, 110, 255), (30, 90, 50, 255), 1.0)
    seg3(d2, cam, np.array([hand[0] - w / 2, hand[1], hand[2]]), np.array([hand[0] - w / 2 - 6 * k * 2, hand[1] + 12 * k * 2, hand[2]]), (150, 100, 52, 255), 5)


T_EMPTY = TC - 1.5                 # the briefcase runs dry


def cliff_money(st, cam, u, ex):
    t = u - T4
    hips = tower_hips()
    ym = money_y(u)
    full = 1.0 - smooth(prog(u, T4 + 0.8, T_EMPTY))
    # bills slip out of the case while he climbs
    for j in range(30):
        tb = T4 + 0.9 + 0.2 * j
        if tb > T_EMPTY:
            break
        age = u - tb
        if 0 <= age < 1.3 and u < TC + 1.5:
            r = np.random.default_rng(j + 5)
            pos = np.array([X_WALL + 14 + r.uniform(-12, 30) * age, money_y(tb) + 40 - 120 * age * age, CLIMB_Z - 30 + r.uniform(-20, 20) * age])
            if pos[1] > Y_PL + 2:
                bill(st, cam, pos, age * 6 + j)
    if u < TC:
        for i in range(7):
            pop = smooth(clamp((t - (0.1 + 0.14 * i)) / 0.25))
            if pop <= 0.02:
                continue
            x = X_WALL + (6 if i % 2 else -6)
            p = climb_pose(3.2 * t + 0.9 * i, x, hips[i], CLIMB_Z + 5 * (i % 2))
            sp, _ = fig(st, cam, p, math.pi / 2 - 0.6, CROWD[i % 6], "neutral" if u < T_EMPTY else "smug", KC)
            if i == 4:
                ex["c"] = sp
        p = climb_pose(3.2 * t, X_WALL, ym, CLIMB_Z - 22.0)
        sp, q = fig(st, cam, p, math.pi / 2 - 0.6, MONEY, "nervous" if u > T_EMPTY else "smug", KC)
        draw_case(st, cam, q["hr"] + np.array([0.0, -4.0, -8.0]), KC, 7 * full)
        ex["m"] = sp
        return
    tf = u - TC
    # they let go, step off the wall, and walk away without looking back
    for i in range(7):
        y0 = hips[i] - 57.0
        tl = math.sqrt(2 * max(1.0, y0 - Y_PL) / 1500.0) + 0.05 * (6 - i)
        x0, z0 = X_WALL + (6 if i % 2 else -6), CLIMB_Z + 5 * (i % 2)
        if tf < tl:
            y = max(Y_PL, y0 - 0.5 * 1500 * max(0.0, tf - 0.05 * (6 - i)) ** 2)
            p = climb_pose(3.2 * (TC - T4) + 0.9 * i, x0, y + 57.0, z0)
            sp, _ = fig(st, cam, p, math.pi / 2 - 0.6, CROWD[i % 6], "neutral", KC)
        else:
            dist = (90.0 + 18.0 * i) * (tf - tl)
            p = shift3(walk_s(dist, x0 - dist, z0 - 14 * (i % 3), math.pi, KC), 0.0, Y_PL, 0.0)
            sp, _ = fig(st, cam, p, math.pi + 0.15, CROWD[i % 6], "neutral", KC, floor_y=Y_PL)
        if i == 4:
            ex["c"] = sp
    tm = max(0.0, tf - 0.25)
    y = max(Y_PL, ym - 57.0) if tf < 0.25 else max(Y_PL, money_y(TC) - 57.0 - 0.5 * 1500 * tm * tm)
    if tf < 0.25:
        p = climb_pose(3.2 * (TC - T4), X_WALL, ym, CLIMB_Z - 22.0)
        sp, q = fig(st, cam, p, math.pi / 2 - 0.6, MONEY, "shocked", KC)
    else:
        p = fall_pose(clamp(tm / 1.0), X_WALL + 30 * min(tm, 1), CLIMB_Z - 34 * min(tm, 1), KC, y - Y_PL)
        sp, q = fig(st, cam, p, 0.0, MONEY, "shocked" if tm < 1.4 else "cry", KC, floor_y=Y_PL)
    draw_case(st, cam, q["hr"] + np.array([0.0, -4.0, -8.0]), KC, 0)
    ex["m"] = sp
    gblob(st, cam, (X_WALL, Y_PL + 20, -40), 260, (150, 150, 170), 0.35 * smooth(prog(tm, 0.4, 0.9)) * (1 - smooth(prog(tm, 1.4, 3.0))), 0.35)


# ---- HARD WORK
def draw_work(st, cam, u, ex):
    d = ImageDraw.Draw(st)
    x, m, t = work_x(u)
    k = KW
    if m == "swim":
        # deep water: he is thrashing at first, then settles into a front crawl and drives toward the bank
        ripple(st, cam, x, 0.0, u, 70, 4)
        sw = smooth(prog(u, 0.9, 1.6))
        pp = N.blendp_(tread_pose(u, x, k), swim_pose(u, x, k), sw)
        low = min(v[1] for v in pp.values())
        pp = shift3(pp, 0.0, lerp(-95.0, -22.0, sw) - low * 0 + (0 if sw > 0.5 else 0), 0.0)
        sp, q = fig(st, cam, pp, -0.5, WORK, "shocked" if u < 1.3 else "determined", k)
        water_sheet(st, cam, x - 800, min(x + 900, X_BANK))
        splash(st, cam, x + 70, 0.0, u, 10, 1.0, 1.6)
        splash(st, cam, x - 60, 0.0, u + 0.3, 6, 0.7, 2.0)
        ex["w"] = sp
        return
    if u < T4:
        g = gy(x)
        log_x = None
        if u >= T3:
            u3 = u - T3
            if u3 < 6.0:
                log_x = 2300.0 + 330.0 * (1.3 - u3)
        rock_x = None
        if T2 <= u < T3 and t < 3.0 and (u - T2) < 3.0:
            ut = u - T2
            rock_x = 1580.0 + 170.0 * (2.0 - ut)
        if m == "crawl":
            p = crawl_pose(t, x, 0.0, k)
            ex_ = "tired"
        elif m == "slide":
            p = lying(x, 0.0, 0.0, k)
            ex_ = "shocked"
        elif m == "run":
            p = run_s(x, x, 0.0, 0.0, k)
            ex_ = "determined"
        elif m == "walk":
            p = walk_s(x * 1.0, x, 0.0, 0.0, k)
            ex_ = "tired"
        elif m == "lie":
            p = lying(x, 0.0, 0.0, k)
            ex_ = "cry"
        elif m == "getup":
            w_ = clamp(t / 1.2)
            gp = N.to_floor(P3s(GETUP, lerp(1.7, 4.6, w_), x, 0.0, math.pi, k), 1.0)
            p = N.blendp_(lying(x, 0.0, 0.0, k), gp, smooth(clamp(t / 0.25)))
            ex_ = "determined"
        elif m == "hit":
            w_ = clamp(t / 0.85)
            p = P3s(KOF, lerp(0.7, 1.45, w_), x, 0.0, 0.0, k)
            ex_ = "shocked"
        else:
            p = walk_s(x, x, 0.0, 0.0, k)
            ex_ = "tired"
        p = shift3(p, 0.0, g, 0.0)
        if log_x is not None and log_x > -200:
            log(st, cam, log_x, g, u)
        if rock_x is not None:
            ry = max(gy(rock_x), 0.0)
            rock_ball(st, cam, rock_x, ry if rock_x > X_BANK else max(-30.0, ry - (X_BANK - rock_x) * 0.4), u)
        sp, q = fig(st, cam, p, -0.5, WORK, ex_, k, floor_y=g)
        if m == "slide" or (m == "run" and t < 0.3):
            splash(st, cam, x, 0.0, u, 5, 0.6, 2.0)
        ex["w"] = sp
        return
    if m == "walk2":
        p = walk_s(x, x, 0.0, 0.0, k)
        p = shift3(p, 0.0, Y_PL, 0.0)
        sp, q = fig(st, cam, p, -0.5, WORK, "determined", k, floor_y=Y_PL)
        ex["w"] = sp
        return
    if t < 5.5:
        p = climb_pose(3.2 * t, X_WALL, work_hip(t), CLIMB_Z)
        sp, q = fig(st, cam, p, math.pi / 2 - 0.6, WORK, "determined", KC)
        ex["w"] = sp
        return
    # over the edge and standing on the summit
    w_ = smooth(clamp((t - 5.5) / 0.5))
    stand = P3s(JOY, 0.9 + (t - 5.5) * 1.2, X_WALL + 20, WZ + 110.0, -math.pi / 2, KC)
    stand = shift3(stand, 0.0, Y_TOP, 0.0)
    pc = climb_pose(3.2 * 5.5, X_WALL, work_hip(5.5), CLIMB_Z)
    p = N.blendp_(pc, stand, w_)
    sp, q = fig(st, cam, p, -0.2 * w_ + (math.pi / 2 - 0.6) * (1 - w_), WORK, "happy" if w_ > 0.5 else "determined", KC)
    ex["w"] = sp


def log(st, cam, x, g, u):
    """a round log rolling toward the camera's left: we see its end disc"""
    d = ImageDraw.Draw(st)
    r = 40.0
    L = 150.0
    ang = -x * 0.025
    cb = cam.pt((x, g + r, L / 2))
    cf = cam.pt((x, g + r, -L / 2))
    z0 = cam.scale_at((x, g + r, -L / 2))
    ell(d, cb[0], cb[1], r * cam.scale_at((x, g + r, L / 2)), r * cam.scale_at((x, g + r, L / 2)), (60, 40, 26, 255))
    seg3(d, cam, np.array([x, g + 2 * r - 1, -L / 2]), np.array([x, g + 2 * r - 1, L / 2]), (72, 48, 30, 255), r * z0 * 0.6)
    ell(d, cf[0], cf[1], r * z0, r * z0, (112, 76, 46, 255), (40, 26, 16, 255), 2.4)
    for rr in (0.7, 0.4):
        ell(d, cf[0], cf[1], r * z0 * rr, r * z0 * rr, (0, 0, 0, 0), (74, 50, 30, 255), 1.6)
    line(d, [cf, (cf[0] + math.cos(ang) * r * z0 * 0.9, cf[1] + math.sin(ang) * r * z0 * 0.9)], (60, 40, 24, 255), 2.2)


# ------------------------------------------------------------------ stage overlays and bubbles
def say_ph(im, exs, s, ph, t0, t1, txt, key, dx, dy, size):
    sub = im.crop((0, ph * HH, W, ph * HH + HH))
    sp = exs[ph].get(key)
    if sp is None:
        return
    say_overlay(sub, s, t0, t1, txt, {"head": (sp["head"][0], sp["head"][1])}, dx, dy, size)
    im.paste(sub, (0, ph * HH))


def stage_of(u):
    return 1 + int(u >= T2) + int(u >= T3) + int(u >= T4)


def frame_im(t):
    im, exs = T.panel_pair(lambda st, w, h, s_, ph: draw_panel(st, w, h, s_, ph), t)
    C.faded(im, 1.0, lambda d: d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,)))
    for ph, key, nm in ((0, "m", "MONEY"), (1, "w", "HARD WORK")):
        sp = exs[ph].get(key)
        if sp is not None:
            def lab(d, sp=sp, nm=nm, ph=ph):
                f = font(BOLD, 30)
                tw = f.getlength(nm)
                x, y = sp["head"][0], sp["head"][1] - 78 + ph * HH
                d.text((x - tw / 2 + 2, y + 2), nm, font=f, fill=(0, 0, 0, 200))
                d.text((x - tw / 2, y), nm, font=f, fill=(246, 246, 250, 255))
            C.faded(im, smooth(prog(t, 0.0, 0.3)), lab)
    n = stage_of(t)
    for ph in (0, 1):
        C.counter(im, W - 170, 40 + ph * HH, "STAGE", f"{n}/4", smooth(prog(t, 0.0, 0.3)), (214, 222, 240) if ph == 0 else GOLD)
    say_ph(im, exs, t, 0, 1.0, 2.9, "I'LL PAY EXTRA!", "m", 0, -140, 40)
    say_ph(im, exs, t, 0, T2 + 1.0, T2 + 2.6, "FASTER!", "m", 0, -170, 44)
    say_ph(im, exs, t, 0, T_EMPTY + 0.3, T_EMPTY + 1.5, "NO CASH. NO LADDER.", "c", 0, -90, 40)
    say_ph(im, exs, t, 0, TC + 0.9, TC + 2.4, "WAIT! COME BACK!", "m", 0, -100, 40)
    if t > T_END_TXT:
        a = smooth(prog(t, T_END_TXT, T_END_TXT + 0.5))
        C.overlay(im, (6, 6, 12, int(100 * a)))
        a2 = smooth(prog(t, T_END_TXT + 0.9, T_END_TXT + 1.4))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, H / 2 - 150, "MONEY BORROWED LEGS.", font(BOLD, 62), (214, 222, 240, 255), 5))
        C.faded(im, a2, lambda d: PW.spaced(d, W / 2, H / 2 - 40, "WORK GREW ITS OWN.", font(BOLD, 72), GOLD + (255,), 5))
    if t > VDUR - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(t, VDUR - 0.5, VDUR)))))
    if t < 0.15:
        C.overlay(im, (0, 0, 0, int(255 * (1 - t / 0.15))))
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
    put(out, track("The Escalation.mp3", 0.0, VDUR - 4.0), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Eternal Hope.mp3", 20.0, 6.0), VDUR - 6.4, 0.9, fin=1.0, fout=1.6)
    for k in range(14):                                       # splashing: swimmer and the bridge steps
        burst(0.1 + 0.37 * k, 0.12, 300, 3000, 0.24, 20 + k)
    for k in range(12):                                       # the litter bearers
        burst(T2 + 0.2 + 0.46 * k, 0.07, 150, 1200, 0.2, 40 + k)
    for k in range(60):                                       # rain
        burst(T3 + 0.05 * k * 1.7, 0.1, 3000, 9000, 0.05, 90 + k % 7)
    burst(T3 + 2.8, 0.5, 60, 700, 0.9, 71)                    # the log hits
    burst(T2 + 1.3, 0.35, 60, 800, 0.6, 72)
    burst(T2 + 4.7, 0.35, 60, 800, 0.6, 73)
    burst(TC, 0.9, 40, 900, 1.0, 74)                          # the collapse
    for k in range(18):
        burst(TC + 0.05 * k, 0.15, 100, 2000, 0.3, 120 + k)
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
    print('Credit: Music: "The Escalation", "Eternal Hope" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
