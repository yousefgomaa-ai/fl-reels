#!/usr/bin/env python3
"""DOER vs PERFECTIONIST: WHO REACHES THE MOON? - an ice plain at night under the northern lights, two launch pads.

DOER (white, red scarf) launches whatever he has: LAUNCH 1 blows up in his face (he is knocked flat), 2 veers off and
crashes, 3 loops and falls, 4 climbs into the clouds and drops back, 5 goes straight up - the camera follows it to
the moon. PERFECTIONIST (grey, glasses) polishes one shiny rocket the whole time: NOT READY, NOT READY... snow
builds up on it. At the end he finally presses the button - it's frozen. Nothing.
PERFECT NEVER LEFT THE GROUND. / DONE REACHED THE MOON.

Real capture: chopping 79_01 (as hammering), mopping 14_13 (as polishing), knocked back 90_18, get up 140_01,
pointing 18_11, scared 79_73, out of gas 79_71, joy 79_69.

    python3 stick/rocket.py --stills [t ...]     -> stick/rocket/stills.png
    python3 stick/rocket.py stick/rocket.mp4 [--silent]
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
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S, GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, PCam  # noqa
from football import P3, floor_it, b3, clip_poly, glow_at, eye_cam, scarf  # noqa

FPS, SR = 30, 44100
SPEED = 1.12
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

HAMMER, HM_A, HM_B, HM_HIT = "079/79_01", 2.25, 3.25, 3.0
POLISH, PO_A, PO_B = "014/14_13", 1.0, 3.75
KOF, GETUP, POINT, SCARED, TIRED, JOY, IDLE = "090/90_18", "140/140_01", "018/18_11", "079/79_73", "079/79_71", "079/79_69", "079/79_73"

D_PAD = np.array([-230.0, 0.0, 0.0])        # DOER's pad (nearer the camera, on the left)
P_PAD = np.array([300.0, 0.0, 380.0])       # PERFECTIONIST's pad (behind, on the right)
D_POS = (-230.0 - 130.0, -40.0)             # where DOER stands to work (left of his rocket, facing it)
P_POS = (300.0 - 150.0, 330.0)

# ---------------------------------------------------------------- the story (story seconds)
# five launches: (ignite, kind); between them he builds the next one
LAUNCHES = [(0.35, "boom"), (4.6, "veer"), (8.2, "loop"), (11.8, "drop"), (16.4, "moon")]
BUILD = [(2.5, 4.3), (6.4, 7.9), (10.0, 11.5), (13.6, 16.1)]   # hammering
KNOCK, UP0, UP1 = 0.62, 1.35, 2.45                             # LAUNCH 1 knocks him flat
MOON_T = 19.3                                                  # LAUNCH 5 reaches the moon
P_PRESS, P_FAIL = 19.9, 20.5                                   # the perfectionist finally presses: frozen
S_LINE1, S_LINE2 = 21.4, 22.1
S_END = 24.2


def launch_n(s):
    return sum(1 for t, _ in LAUNCHES if s >= t)


def rocket_size(i):
    """each rocket a bit bigger than the last"""
    return 170 + 34 * i, 24 + 4 * i


# ---------------------------------------------------------------- the rockets
def flight(i, s):
    """(base position, axis direction, alive, burning) of DOER's rocket i at story time s"""
    t0, kind = LAUNCHES[i]
    u = s - t0
    base = D_PAD + np.array([0.0, 14.0, 0.0])
    up = np.array([0.0, 1.0, 0.0])
    if u < 0:
        return base, up, True, False
    if kind == "boom":         # lifts a little and explodes
        if u < 0.27:
            return base + np.array([0, 160 * u, 0]), up, True, True
        return base, up, False, False
    if kind == "veer":         # off to the right, nose down into the snow
        if u > 1.15:
            return None, None, False, False
        a = 0.2 + 1.9 * u * u
        p = base + np.array([520 * u * u, 420 * u - 180 * u * u, 260 * u * u])
        return p, np.array([math.sin(a), math.cos(a), 0.25]), True, True
    if kind == "loop":         # a full loop, then into the ground
        if u > 1.6:
            return None, None, False, False
        a = 2 * math.pi * clamp(u / 1.3) * 1.1
        r = 220
        p = base + np.array([r * math.sin(a), 120 * u + r * (1 - math.cos(a)), 0.0])
        if u > 1.3:
            p = p + np.array([90 * (u - 1.3), -1200 * (u - 1.3) ** 2, 0])
        return p, np.array([math.cos(a), math.sin(a) + 0.15, 0.0]), True, True
    if kind == "drop":         # high into the clouds, the engine dies, it falls far away
        if u > 3.0:
            return None, None, False, False
        if u < 1.6:
            p = base + np.array([40 * u, 1100 * u * u, 0])
            return p, np.array([0.04, 1.0, 0.0]), True, True
        v = u - 1.6
        top = base + np.array([64, 1100 * 1.6 * 1.6, 0])
        p = top + np.array([300 * v, 900 * v - 1500 * v * v, 400 * v])
        return p, np.array([0.5 + v, 1.0 - v, 0.2]), True, False
    # "moon": straight up and away
    p = base + np.array([0, 900 * u * u + 200 * u, 0])
    return p, np.array([0.0, 1.0, 0.0]), True, True


def rocket_i_now(s):
    """which of DOER's rockets is on the pad / in the air"""
    i = 0
    for k, (t, _) in enumerate(LAUNCHES):
        if k > 0 and s >= BUILD[k - 1][0] - 0.3:
            i = k
    return i


def draw_rocket(st, d, cam, base, axis, i, s, label="", shiny=False, frost=0.0, burn=False, big=None):
    hgt, rad = big or rocket_size(i)
    axis = np.asarray(axis, float)
    axis = axis / (np.linalg.norm(axis) + 1e-9)
    top = base + axis * hgt
    if cam.depth(base) < 40 or cam.depth(top) < 40:
        return
    a, b = np.array(cam.pt(base)), np.array(cam.pt(top))
    v = b - a
    L = np.linalg.norm(v) + 1e-6
    n = np.array([-v[1], v[0]]) / L
    sc = cam.scale_at((base + top) / 2)
    r = rad * sc

    def at(k, w):
        c = a + v * k
        return [tuple(c + n * r * w), tuple(c - n * r * w)]
    body = [at(0.0, 1.0)[0], at(0.74, 1.0)[0], at(0.74, 1.0)[1], at(0.0, 1.0)[1]]
    nose = [at(0.74, 1.0)[0], tuple(a + v * 1.0), at(0.74, 1.0)[1]]
    fin_l = [at(0.0, 1.0)[0], at(0.25, 1.0)[0], tuple(a + v * -0.05 + n * r * 2.0)]
    fin_r = [at(0.0, 1.0)[1], at(0.25, 1.0)[1], tuple(a + v * -0.05 - n * r * 2.0)]
    ink = (20, 22, 30, 255)
    for q in (fin_l, fin_r):
        poly(d, q, (190, 40, 46, 255), ink, 2)
    poly(d, body, (236, 240, 246, 255) if not shiny else (250, 252, 255, 255), ink, 2)
    poly(d, [at(0.0, 1.0)[0], at(0.0, 1.0)[1], at(0.06, 1.0)[1], at(0.06, 1.0)[0]], (150, 156, 170, 255))
    shade = [at(0.0, 1.0)[1], at(0.74, 1.0)[1], at(0.74, 0.45)[1], at(0.0, 0.45)[1]]
    poly(d, shade, (196, 202, 216, 255))
    poly(d, [at(0.55, 1.0)[0], at(0.59, 1.0)[0], at(0.59, 1.0)[1], at(0.55, 1.0)[1]], (200, 44, 50, 255))
    poly(d, nose, (210, 46, 52, 255), ink, 2)
    cx, cy = a + v * 0.45
    ell(d, cx, cy, r * 0.42, r * 0.42, (40, 60, 90, 255), ink, 1.5)
    ell(d, cx - r * 0.1, cy - r * 0.1, r * 0.14, r * 0.14, (170, 210, 255, 255))
    if shiny:      # the perfectionist's: a long bright highlight
        line(d, [tuple(a + v * 0.08 + n * r * 0.55), tuple(a + v * 0.7 + n * r * 0.55)], (255, 255, 255, 255), max(1.5, r * 0.18))
        k = 0.6 + 0.4 * math.sin(s * 3)
        hx, hy = a + v * (0.3 + 0.3 * ((s * 0.4) % 1)) + n * r * 0.55
        glow_at(st, [(hx, hy)], max(6.0, r * 0.7), (255, 255, 255), int(180 * k), blur=0.5)
    if label:
        PW.spaced(d, (cx + 0) * K, (a + v * 0.25)[1] * K - 20, label, font(BOLD, max(12, int(r * 0.9 * K))), (30, 32, 40, 255), 1)
    if frost > 0:     # snow piling up on it, ice on the fins
        poly(d, [at(0.74, 1.02)[0], tuple(a + v * (0.74 + 0.26 * frost)), at(0.74, 1.02)[1]], (248, 252, 255, int(255 * min(1.0, frost * 1.4))))
        for q in (fin_l, fin_r):
            ell(d, q[2][0], q[2][1] - 4, r * 0.9 * frost, r * 0.4 * frost, (240, 248, 255, 230))
        ell(d, *a, r * 1.6, r * 0.5 * (0.5 + frost), (244, 250, 255, 255))
    if burn:          # the engine
        fl = 1 + 0.25 * math.sin(s * 60)
        tail = a - v / L * (60 * sc) * fl
        glow_at(st, [tuple(a), tuple(tail)], max(10.0, r * 2.2), (255, 170, 60), 210, blur=0.6)
        poly(d, [at(0.0, 0.8)[0], tuple(tail), at(0.0, 0.8)[1]], (255, 200, 90, 255))
        poly(d, [at(0.0, 0.45)[0], tuple(a - v / L * (34 * sc) * fl), at(0.0, 0.45)[1]], (255, 250, 220, 255))


def smoke_trail(d, cam, i, s):
    """the smoke behind a flying rocket: where it was a moment ago"""
    t0, kind = LAUNCHES[i]
    if s < t0:
        return
    for k in range(1, 26):
        tt = s - k * 0.06
        if tt < t0:
            break
        base, axis, alive, burning = flight(i, tt)
        if base is None or not burning:
            continue
        if cam.depth(base) < 40:
            continue
        x, y = cam.pt(base)
        r = min(34.0, (10 + 2.2 * k) * cam.scale_at(base))
        a = int(120 * (1 - k / 26))
        ell(d, x + 3 * k * math.sin(k * 1.7), y + 2 * k, r, r, (200, 206, 222, a))


def explosion(st, d, cam, at, s, t0, big=1.0, seed=1):
    u = s - t0
    if not (0 <= u < 1.4) or cam.depth(at) < 40:
        return
    x, y = cam.pt(at)
    sc = cam.scale_at(at) * big
    k = 1 - u / 1.4
    glow_at(st, [(x, y)], min(420.0, 240 * sc * (0.6 + u)), (255, 150, 60), int(240 * k), blur=0.6)
    if u < 0.5:
        ell(d, x, y, 120 * sc * (0.4 + u * 2), 110 * sc * (0.4 + u * 2), (255, 220, 140, int(255 * (1 - u / 0.5))))
    rng = np.random.default_rng(seed)
    for j in range(22):
        a = rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(200, 520) * sc
        px, py = x + math.cos(a) * sp * u, y - math.sin(a) * sp * u + 400 * sc * u * u
        rr = rng.uniform(4, 10) * sc
        poly(d, [(px - rr, py), (px, py - rr * 1.4), (px + rr, py + rr * 0.3)], ((220, 60, 50) if j % 3 else (236, 240, 246)) + (int(255 * k),))
    for j in range(14):         # smoke rising after
        ph = clamp(u * 0.7 + j * 0.03)
        rr = min(70.0, (14 + 26 * ph) * sc)
        ell(d, x + (j - 7) * 14 * sc + 10 * math.sin(j * 2.3), y - 180 * sc * ph - j * 4 * sc, rr, rr * 0.85, (96, 100, 116, int(55 * k)))


CRASHES = []      # (story time, world point, size) - computed from the flights


def _crashes():
    if not CRASHES:
        for i, (t0, kind) in enumerate(LAUNCHES):
            if kind == "boom":
                CRASHES.append((t0 + 0.27, D_PAD + np.array([0, 70, 0]), 1.2, i))
            elif kind in ("veer", "loop", "drop"):
                last = None
                for k in range(400):
                    tt = t0 + k * 0.01
                    b, ax, alive, burn = flight(i, tt)
                    if b is None:
                        break
                    if b[1] <= 5 and k > 20:
                        last = (tt, np.array([b[0], 20.0, b[2]]))
                        break
                    last = (tt, np.array([b[0], max(20.0, b[1]), b[2]]))
                CRASHES.append((last[0], last[1], 1.0 if kind != "drop" else 0.8, i))
    return CRASHES


# ---------------------------------------------------------------- people
def doer_pose(s):
    if s < KNOCK:
        p = P3(IDLE, 1.2 + s * 0.6, D_POS, 0.0)
    elif s < UP0:                                   # blown flat on his back
        p = P3(KOF, lerp(0.7, 1.45, clamp((s - KNOCK) / 0.7)), (D_POS[0] - 40, D_POS[1]), 0.0)
    elif s < UP1:
        p = P3(GETUP, lerp(1.7, 4.6, (s - UP0) / (UP1 - UP0)), (D_POS[0] - 160, D_POS[1]), 0.0)
    else:
        p = None
        for a, b in BUILD:
            if a - 0.3 <= s < b:      # hammering the next rocket
                ph = ((s - a) * 1.25) % 1.0
                p = P3(HAMMER, lerp(HM_A, HM_B, ph), D_POS, 0.0)
        if p is None:
            mt = MOON_T - 2.8
            if s >= MOON_T - 0.3:
                p = P3(JOY, 0.9 + ((s - MOON_T) * 0.9) % 1.6, D_POS, -math.pi / 2)
            elif s >= mt:
                p = P3(IDLE, 1.0 + (s - mt) * 0.5, D_POS, -0.4)
            else:
                p = P3(IDLE, 1.0 + (s % 3.0), D_POS, -0.6)       # stands back, watches it go
    if KNOCK <= s < UP1 + 0.3:
        p = floor_it(p, 6.0)
    return p


def perf_pose(s):
    hd = math.pi * 0.05
    for t0, kind in LAUNCHES[1:2]:
        if t0 + 0.6 <= s < t0 + 1.6:              # LAUNCH 2 nearly hits him: he ducks
            return P3(SCARED, 1.0 + (s - t0) * 1.5, P_POS, math.pi * 0.85)
    if P_PRESS - 0.6 <= s < P_FAIL + 0.3:          # finally: the button
        return P3(POINT, lerp(8.6, 9.6, clamp((s - P_PRESS + 0.6) / 0.9)), (P_POS[0] - 40, P_POS[1] - 120), 0.0)
    if s >= P_FAIL + 0.3:
        return P3(TIRED, 1.0 + (s - P_FAIL) * 0.8, (P_POS[0] - 40, P_POS[1] - 120), math.pi * 0.6)
    ph = ((s * 0.55) % 1.0)
    return P3(POLISH, lerp(PO_A, PO_B, ph), P_POS, hd)


def stamp_at(s):
    """NOT READY - every time DOER launches"""
    for t0, _ in LAUNCHES:
        if t0 + 0.2 <= s < t0 + 1.4:
            return (s - t0 - 0.2) / 1.2
    return None


def label(dd, sp, sc, txt, col):
    hx, hy = sp["head"]
    sz = int(clamp(22 + 12 * sc, 22, 36))
    PW.spaced(dd, hx, hy - 34 * sc - sz - 12, txt, font(SEMI, sz), col + (240,), 3)


def draw_person(st, cam, p, s, who):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    body = (255, 255, 255) if who == "D" else (160, 166, 182)
    figure(st, sp, sc, light=(0.5, -0.85), body=body)
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    if who == "D":
        expr = "shocked" if KNOCK <= s < UP0 else ("happy" if s >= MOON_T - 0.3 else "determined")
        face(d, sp, expr, f, s)
        scarf(d, sp, sc, f, s)
    else:
        expr = "smug" if s < LAUNCHES[-1][0] else ("shocked" if s < P_FAIL else "sad")
        if LAUNCHES[1][0] + 0.6 <= s < LAUNCHES[1][0] + 1.6:
            expr = "shocked"
        face(d, sp, expr, f, s, glasses=True)
    return sp, sc


# ---------------------------------------------------------------- the world
def draw_sky(st, cam, s):
    d = ImageDraw.Draw(st)
    hy = cam.pt(cam.C + np.array([cam.fw[0], 0, cam.fw[2]]) * 50000)[1]
    for y in range(0, H, 6):
        k = clamp((y - hy + 1400) / 1500)
        col = (int(lerp(4, 18, k)), int(lerp(8, 30, k)), int(lerp(20, 52, k)), 255)
        d.rectangle((0, y * K, W * K, (y + 6) * K), fill=col)
    rng = np.random.default_rng(2)
    for _ in range(320):
        x, y = rng.uniform(0, W), rng.uniform(-2000, H)
        yy = y + (hy - 1100) * 0.6
        if 0 <= yy < hy:
            r = rng.uniform(0.6, 2.0)
            ell(d, x, yy, r, r, (255, 255, 255, int(rng.uniform(90, 255))))
    # the northern lights: green curtains that sway
    lay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    base = (hy - 700) / 4
    for band in range(3):
        pts_top, pts_bot = [], []
        for xi in range(0, W // 4 + 10, 10):
            wv = math.sin(xi * 0.02 + s * 0.6 + band * 2.1) * 40 + math.sin(xi * 0.05 - s * 0.9 + band) * 18
            y0 = base - band * 70 + wv
            pts_top.append((xi, y0 - 120 - 30 * math.sin(xi * 0.03 + band)))
            pts_bot.append((xi, y0))
        col = [(60, 255, 170), (80, 220, 255), (150, 110, 255)][band]
        ld.polygon(pts_top + pts_bot[::-1], fill=col + (52 - band * 10,))
    lay = lay.filter(ImageFilter.GaussianBlur(6)).resize((W * K, H * K), Image.BILINEAR)
    st.alpha_composite(lay)
    # the moon
    mp = cam.C + np.array([-0.15, 0.55, 1.0]) * 60000
    if cam.depth(mp) > 100:
        x, y = cam.pt(mp)
        r = 120 if not moon_close(s) else lerp(120, 520, smooth(prog(s, LAUNCHES[-1][0] + 1.0, MOON_T)))
        glow_at(st, [(x, y)], r * 1.6, (200, 220, 255), 90, blur=0.6)
        ell(d, x, y, r, r, (236, 238, 230, 255))
        for cxo, cyo, cr in ((-0.3, -0.2, 0.18), (0.25, 0.1, 0.12), (0.05, 0.4, 0.15), (-0.1, 0.15, 0.08)):
            ell(d, x + cxo * r, y + cyo * r, cr * r, cr * r, (206, 208, 204, 255))
    return hy


def moon_close(s):
    return s >= LAUNCHES[-1][0] + 1.0 and s < MOON_T + 0.6


def draw_ground(st, cam, s):
    d = ImageDraw.Draw(st)
    # far ice mountains
    rng = np.random.default_rng(6)
    for layer, (z, hmax, col) in enumerate(((9000, 2600, (34, 46, 76)), (6000, 1600, (48, 62, 96)))):
        xs = np.arange(-14000, 14000, 900)
        pts = []
        for x in xs:
            hgt = rng.uniform(0.3, 1.0) * hmax
            pts.append((x, hgt, z))
        sp = [cam.pt(p) for p in pts if cam.depth(p) > 50]
        if len(sp) > 2:
            ground_y = max(y for _, y in sp) + 3000
            poly(d, [(sp[0][0], ground_y)] + sp + [(sp[-1][0], ground_y)], col + (255,))
            for (x, y), p in zip(sp, pts):    # snow caps
                poly(d, [(x - 60, y + 50), (x, y), (x + 60, y + 50)], (200, 214, 236, 255))
    # the snow plain (tiles: lighter near, darker far)
    for x0 in np.arange(-6000, 6000, 600.0):
        for z0 in np.arange(-3000, 8000, 600.0):
            q = [(x0, 0, z0), (x0 + 600, 0, z0), (x0 + 600, 0, z0 + 600), (x0, 0, z0 + 600)]
            sp = clip_poly(q, cam)
            if len(sp) < 3:
                continue
            dep = cam.depth((x0 + 300, 0, z0 + 300))
            k = clamp(dep / 7000)
            tone_ = 0.96 + 0.04 * math.sin(x0 * 0.01 + z0 * 0.02)
            col = tuple(int(lerp(a, b, k) * tone_) for a, b in zip((150, 170, 205), (52, 66, 102)))
            poly(d, sp, col + (255,))


def draw_pad(d, cam, at, w=150):
    q = [(at[0] - w, 0, at[2] - w), (at[0] + w, 0, at[2] - w), (at[0] + w, 14, at[2] - w), (at[0] - w, 14, at[2] - w)]
    top = [(at[0] - w, 14, at[2] - w), (at[0] + w, 14, at[2] - w), (at[0] + w, 14, at[2] + w), (at[0] - w, 14, at[2] + w)]
    for qq, col in ((top, (70, 76, 92)), (q, (40, 44, 56))):
        sp = clip_poly(qq, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    for k in range(6):       # hazard stripes on the front edge
        xa = at[0] - w + k * (2 * w / 6)
        sp = clip_poly([(xa, 2, at[2] - w - 1), (xa + w / 6, 2, at[2] - w - 1), (xa + w / 6 + 10, 12, at[2] - w - 1), (xa + 10, 12, at[2] - w - 1)], cam)
        if len(sp) >= 3:
            poly(d, sp, (240, 196, 40, 255))


def draw_tower(d, cam, at, s):
    """a scaffold tower beside the perfectionist's rocket, with a red light, and his control box"""
    x0, z0 = at[0] + 190, at[2]
    col = (90, 98, 120, 255)
    for dx in (0, 60):
        a, b = (x0 + dx, 0, z0), (x0 + dx, 520, z0)
        if cam.depth(a) > 40:
            line(d, [cam.pt(a), cam.pt(b)], col, max(1.5, 5 * cam.scale_at(b)))
    for y in range(0, 520, 65):
        for p0, p1 in (((x0, y, z0), (x0 + 60, y + 65, z0)), ((x0 + 60, y, z0), (x0, y + 65, z0))):
            if cam.depth(p0) > 40:
                line(d, [cam.pt(p0), cam.pt(p1)], col, max(1.0, 2.5 * cam.scale_at(p0)))
    top = (x0 + 30, 540, z0)
    if cam.depth(top) > 40 and int(s * 2) % 2 == 0:
        x, y = cam.pt(top)
        ell(d, x, y, 6, 6, (255, 60, 50, 255))
    box = [(at[0] - 230, 0, at[2] - 130), (at[0] - 170, 0, at[2] - 130), (at[0] - 170, 95, at[2] - 130), (at[0] - 230, 95, at[2] - 130)]
    sp = clip_poly(box, cam)
    if len(sp) >= 3:
        poly(d, sp, (60, 66, 82, 255))
        bx, by = cam.pt((at[0] - 200, 80, at[2] - 132))
        rr = 9 * cam.scale_at((at[0] - 200, 80, at[2]))
        ell(d, bx, by, rr, rr, (230, 40, 40, 255))


def snowfall(d, s, amt=1.0):
    rng = np.random.default_rng(9)
    for _ in range(int(140 * amt)):
        x0, y0, sp = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 120)
        x = (x0 + 30 * math.sin(s * 0.8 + y0)) % W
        y = (y0 + s * sp) % H
        r = rng.uniform(1, 3.2)
        ell(d, x, y, r, r, (255, 255, 255, int(rng.uniform(120, 230))))


# ---------------------------------------------------------------- cameras
def camera(s):
    lt = [t for t, _ in LAUNCHES]
    if lt[3] + 0.3 <= s < lt[3] + 2.8:       # LAUNCH 4: we tilt up after it, then it falls
        k = smooth(prog(s, lt[3] + 0.3, lt[3] + 1.6)) * (1 - smooth(prog(s, lt[3] + 1.8, lt[3] + 2.8)))
        return eye_cam((0, 220, -1500), (-100, lerp(320, 2600, k), 150), 1050, 0.55)
    if lt[4] + 0.2 <= s < MOON_T + 0.6:      # LAUNCH 5: up, up, to the moon
        u = s - lt[4]
        b, ax, alive, burn = flight(4, s)
        if s < lt[4] + 1.0:
            return eye_cam((0, 220, -1500), (-150, lerp(320, b[1] * 0.7, smooth(clamp(u / 1.0))), 150), 1050, 0.55)
        return eye_cam((b[0] - 60, b[1] - 650, -900), (b[0], b[1] + 400, 600), 1000, 0.62)
    if KNOCK - 0.2 <= s < UP1:               # LAUNCH 1: close, low on him blown back
        return eye_cam((-480, 140, -700), (-330, 110, 0), 1100, 0.6)
    if P_PRESS - 1.0 <= s < S_LINE1 - 0.4:   # the button: close on the perfectionist and his frozen rocket
        return eye_cam((P_PAD[0] + 120, 240, P_PAD[2] - 820), (P_PAD[0] - 40, 230, P_PAD[2]), 1150, 0.58)
    # the wide: both pads, the sky
    drift = 0.04 * math.sin(s * 0.3)
    return eye_cam((lerp(-140, -60, s / S_END), 230, -950), (-30 + 500 * drift, 250, 200), 1080, 0.62)


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    for t0, kind in LAUNCHES:
        if t0 - 0.05 <= s < t0 + 0.5:
            r = min(r, 0.6)
    for t, at, big, i in _crashes():
        if t - 0.05 <= s < t + 0.3:
            r = min(r, 0.45)
    if MOON_T - 0.4 <= s < MOON_T + 0.3:
        r = min(r, 0.4)
    return r * SPEED


_V, _S = [0.0], [0.0]
while _S[-1] < S_END:
    _S.append(_S[-1] + rate(_S[-1]) / 240)
    _V.append(_V[-1] + 1 / 240)
DUR = _V[-1]
NF = int(round(DUR * FPS))


def story(t):
    return float(np.interp(t, _V, _S))


def video_of(s):
    return float(np.interp(s, _S, _V))


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.4 + 0.7 * np.exp(-(((_xx - W / 2) / (W * 0.7)) ** 2 + ((_yy - H * 0.55) / (H * 0.6)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def frame_story(t):
    s = story(t)
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    draw_sky(st, cam, s)
    draw_ground(st, cam, s)
    d = ImageDraw.Draw(st)
    draw_pad(d, cam, P_PAD)
    draw_pad(d, cam, D_PAD, 120)
    draw_tower(d, cam, P_PAD, s)
    items = []
    frost = smooth(prog(s, 2.0, P_FAIL))
    items.append((cam.depth(P_PAD + np.array([0, 300, 0])), "procket", None))
    i_now = rocket_i_now(s)
    for i in range(len(LAUNCHES)):
        t0, kind = LAUNCHES[i]
        if i > i_now:
            continue
        b, ax, alive, burn = flight(i, s)
        if b is None or not alive:
            continue
        if i < i_now and s < t0:
            continue
        items.append((cam.depth(b), "rocket", (i, b, ax, burn)))
    items.append((cam.depth(doer_pose(s)["hip"]), "doer", None))
    items.append((cam.depth(perf_pose(s)["hip"]), "perf", None))
    items.sort(key=lambda q: -q[0])
    labs = []
    for dep, kind, data in items:
        if dep < 40:
            continue
        if kind == "procket":
            fail = P_FAIL <= s < P_FAIL + 1.0
            draw_rocket(st, d, cam, P_PAD + np.array([0, 14, 0]), (0, 1, 0), 0, s, shiny=True, frost=frost, big=(420, 52))
            if fail:      # a cough of smoke, nothing more
                u = s - P_FAIL
                x, y = cam.pt(P_PAD + np.array([0, 20, 0]))
                for j in range(5):
                    ell(d, x + (j - 2) * 30, y - 40 * u * j * 0.4, 30 + 40 * u, 24 + 30 * u, (180, 184, 196, int(180 * (1 - u))))
        elif kind == "rocket":
            i, b, ax, burn = data
            smoke_trail(d, cam, i, s)
            draw_rocket(st, d, cam, b, ax, i, s, label=str(i + 1), burn=burn)
        elif kind == "doer":
            p = doer_pose(s)
            if min(cam.depth(v) for v in p.values()) > 120:
                labs.append(draw_person(st, cam, p, s, "D") + ("DOER", (255, 255, 255)))
        else:
            p = perf_pose(s)
            if min(cam.depth(v) for v in p.values()) > 120:
                labs.append(draw_person(st, cam, p, s, "P") + ("PERFECTIONIST", (190, 200, 225)))
    for t, at, big, i in _crashes():
        explosion(st, d, cam, at, s, t, big, seed=i + 3)
    if MOON_T <= s < MOON_T + 1.2:          # it lands on the moon: a flash
        u = s - MOON_T
        glow_at(st, [(W / 2, H * 0.35)], 300 * (0.5 + u), (255, 255, 230), int(255 * (1 - u / 1.2)), blur=0.5)
    snowfall(d, s)
    im = st.resize((W, H), Image.LANCZOS)
    sh = 0.0
    for t, at, big, i in _crashes():
        if t <= s < t + 0.3:
            sh = max(sh, 18 * big * (1 - (s - t) / 0.3))
    if sh > 0:
        im = im.transform(im.size, Image.AFFINE, (1, 0, sh * math.sin(s * 97), 0, 1, sh * math.cos(s * 83)), resample=Image.BILINEAR)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.6 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    for sp, sc, txt, col in labs:
        label(dd, sp, sc, txt, col)
    hud(im, s)
    return im


def hud(im, s):
    dd = ImageDraw.Draw(im)
    n = launch_n(s)
    if n and s < S_LINE1 - 0.3:
        PW.spaced(dd, W / 2, 84, "LAUNCH", font(SEMI, 30), (210, 220, 240, 255), 8)
        PW.spaced(dd, W / 2, 120, str(n), font(BOLD, 110), ((120, 255, 180) if s >= MOON_T else (255, 255, 255)) + (255,), 4)
        PW.spaced(dd, W / 2, 248, "PERFECTIONIST: 0", font(SEMI, 30), (190, 200, 225, 255), 4)
    k = stamp_at(s)
    if k is not None and s < P_PRESS:        # NOT READY
        al = smooth(clamp(k / 0.12)) * (1 - smooth(prog(k, 0.75, 1.0)))
        z = 1 + 0.6 * (1 - smooth(clamp(k / 0.15)))
        lay = Image.new("RGBA", (700, 200), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        f = font(BOLD, int(76 * z))
        ld.rounded_rectangle((20, 30, 680, 170), 14, outline=(220, 40, 40, int(255 * al)), width=8)
        PW.spaced(ld, 350, 52, "NOT READY", f, (220, 40, 40, int(255 * al)), 4)
        lay = lay.rotate(8, resample=Image.BICUBIC)
        im.alpha_composite(lay, (int(W * 0.5 - 50), int(H * 0.30)))
    if MOON_T <= s < P_PRESS - 0.6:
        al = smooth(prog(s, MOON_T, MOON_T + 0.3)) * (1 - smooth(prog(s, P_PRESS - 0.9, P_PRESS - 0.6)))
        text(im, W / 2, 330, "THE MOON.", 84, col=(255, 236, 180), a=al)
    if P_FAIL <= s < S_LINE1 - 0.3:
        al = smooth(prog(s, P_FAIL, P_FAIL + 0.25))
        text(im, W / 2, 330, "FROZEN.", 90, col=(170, 220, 255), a=al)
    for j, (ln, col, t0) in enumerate((("PERFECT NEVER LEFT THE GROUND.", (236, 240, 250), S_LINE1),
                                       ("DONE REACHED THE MOON.", GOLD, S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            text(im, W / 2, 330 + j * 90, ln, 50, col=col, a=al)


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Eternal Hope.mp3"
HIT = 50.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, max(0.0, HIT - video_of(MOON_T)), DUR), 0.0, 1.0, fin=0.05, fout=1.2)
    tt = np.arange(n) / SR

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    for t0, kind in LAUNCHES:
        burst(video_of(t0), 1.2, 60, 3000, 0.6, 3)                    # ignition roar
    for t, at, big, i in _crashes():
        burst(video_of(t), 1.0, 30, 2000, 1.0, 4 + i)                 # BOOM
        mix_in(out, tone(42, 1.0, (1, 2), a=0.004, d=0.9), video_of(t), 0.8, 0.0)
    for a, b in BUILD:                                                # clang clang
        for k in range(int((b - a) * 1.25)):
            hit = a + (k + (HM_HIT - HM_A) / (HM_B - HM_A)) / 1.25
            mix_in(out, tone(1800, 0.12, (1, 2.7), a=0.001, d=0.1), video_of(hit), 0.25, 0.0)
    burst(video_of(P_FAIL), 0.5, 200, 2000, 0.35, 9)                  # pfft
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "rocket"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.2, 0.5, KNOCK + 0.3, UP0 + 0.6, 3.2, LAUNCHES[1][0] + 0.5, LAUNCHES[1][0] + 1.2, 7.0, LAUNCHES[2][0] + 0.7,
              LAUNCHES[2][0] + 1.5, 10.8, LAUNCHES[3][0] + 1.2, LAUNCHES[3][0] + 2.6, 15.0, LAUNCHES[4][0] + 0.5,
              LAUNCHES[4][0] + 1.8, MOON_T + 0.1, P_PRESS, P_FAIL + 0.4, S_END - 0.4]
        ts = [float(a) for a in sys.argv[2:]] or [video_of(x) for x in ss]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "rocket", "stills.png")
        sheet.save(p)
        print(p, "duration", round(DUR, 1))
        return
    out = sys.argv[1]
    silent = "--silent" in sys.argv
    wav = out + ".wav"
    if not silent:
        write_wav(wav, audio())
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ([] if silent else ["-i", wav])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
    cmd += ([] if silent else ["-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest"])
    cmd += ["-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    if not silent:
        os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
