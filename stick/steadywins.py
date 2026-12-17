#!/usr/bin/env python3
"""SLOW & STEADY WINS (v2) - the dark minimalist anthology, second cut (owner, Dec 17): the stairs story goes FIRST and is
now a real MOUNTAIN, the river and the two runners are replaced.

  1. TODAY                      (single-character journey)  carve a step a day up a faceted mountain with a snow peak;
                                fast-forward DAY 1 -> 30; the camera pulls back to the whole mountain and a golden sunrise.
  2. SPRINT vs STOP vs STEADY   (shared 3-character canvas) three walkers on a desert road toward a glowing gate: SPRINT
                                bolts and collapses, STOP sits down ("NOT YET."), STEADY keeps the same pace and arrives.
  3. PUSH vs WAIT               (2-panel split-screen)      a heavy block and a glowing slot: PUSH shoves a little every
                                day, WAIT sits and waits for the right moment; the block clicks in, a beam of light.

The owner liked the fast-forward of the stairs story: every fast beat here is the same kind of time-lapse - real mocap
loops played k times faster (`warp`), a DAY counter, impact sparks.

Real capture: dig 79_04, walk 07_01, run 09_01, joy 79_69, idle 79_73, get-up 140_01 (the knees), push a heavy box 81_06.

    python3 stick/steadywins.py --stills [t ...]   -> stick/steadywins/stills.png
    python3 stick/steadywins.py stick/steadywins.mp4 [--silent]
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
import growth as G  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money import put, track  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
import slowsteady as SS  # noqa
from slowsteady import (hero, Ov, vgrad, stars, lerp3, Pt, ring, warp, P3, idle, run_pose, walk_pose, hands_to, crouch, label, pill,  # noqa
                        WHITE, OUTL, AMBER, CYAN, CRIM, glow_at, BOLD, SEMI, FADE, STARTS, DUR, NF, VIG, JOY, GETUP, IDLE)

FPS, SR = 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
MUSIC = "Hitman.mp3"
PUSHC = "081/81_06"
SNOW = (222, 230, 244)


# ================================================================= STORY 1: TODAY (the mountain)
STEP_RUN, STEP_RISE, N_DAYS = SS.STEP_RUN, SS.STEP_RISE, SS.N_DAYS
TOP = (SS.tread_x(N_DAYS), SS.tread_y(N_DAYS))          # the shoulder where the staircase ends
PEAKS = [(TOP[0], TOP[1]), (TOP[0] + 260, TOP[1] + 260), (TOP[0] + 430, TOP[1] + 170), (TOP[0] + 700, TOP[1] + 640), (TOP[0] + 960, TOP[1] + 480),
         (TOP[0] + 1250, TOP[1] + 180), (TOP[0] + 1700, TOP[1] - 150)]


def peak_y(x):
    xs = [p[0] for p in PEAKS]
    ys = [p[1] for p in PEAKS]
    return float(np.interp(x, xs, ys))


def slope_y(x):
    return STEP_RISE / STEP_RUN * x + 16 * math.sin(x / 230.0) + 9 * math.sin(x / 83.0 + 1.0)


def top_y(x):
    if x < 0:
        return 0.0
    if x <= TOP[0]:
        return slope_y(x)
    return peak_y(x)


_RM = np.random.default_rng(12)
FACETS = []
for gx in range(-1400, 5200, 260):
    for gy in range(-6200, 2300, 260):
        j = [(_RM.uniform(-70, 70), _RM.uniform(-70, 70)) for _ in range(4)]
        a, b, c, d = (gx + j[0][0], gy + j[0][1]), (gx + 260 + j[1][0], gy + j[1][1]), (gx + 260 + j[2][0], gy + 260 + j[2][1]), (gx + j[3][0], gy + 260 + j[3][1])
        FACETS.append(((a, b, c), _RM.uniform(-1, 1)))
        FACETS.append(((a, c, d), _RM.uniform(-1, 1)))


_RP = np.random.default_rng(31)
RANGE_PEAKS = [[(k * 310.0 + _RP.uniform(-60, 60), _RP.uniform(230, 400)) for k in range(-2, 12)],
               [(k * 230.0 + _RP.uniform(-50, 50), _RP.uniform(110, 210)) for k in range(-2, 16)]]


def mountain_far(st, cam, dawn, hy, px):
    """two far ranges of real peaks (small snow caps on the tall ones), a mist band over each"""
    d = ImageDraw.Draw(st)
    for layer, (col, vh) in enumerate((((50, 56, 86), 70), ((28, 32, 54), 40))):
        col = lerp3(col, (140, 96, 106), dawn * 0.55)
        off = px * 0.03 * (layer + 1)
        pts = [(-40, hy + 10)]
        peaks = []
        prev = None
        for x, h in RANGE_PEAKS[layer]:
            sx = x * 1.0 - off % 3300
            while sx < -300:
                sx += 3300
            peaks.append((sx, hy - h, h))
        peaks.sort()
        pts = [(-60, hy + 10)]
        for i_, (sx, sy, h) in enumerate(peaks):
            if i_ > 0:
                pts.append(((peaks[i_ - 1][0] + sx) / 2, hy - vh))
            pts.append((sx, sy))
        pts += [(W + 80, hy - vh), (W + 80, hy + 10)]
        poly(d, pts, col + (255,))
        if layer == 0:
            for sx, sy, h in peaks:
                if h > 300 and -40 < sx < W + 40:
                    sn = lerp3(SNOW, (255, 214, 170), dawn)
                    poly(d, [(sx - 46, sy + 80), (sx - 24, sy + 52), (sx - 8, sy + 84), (sx + 10, sy + 50), (sx + 46, sy + 80), (sx, sy)], sn + (255,))
        o = Ov(st)
        poly(o.d, [(-20, hy - 48), (W + 40, hy - 48), (W + 40, hy + 14), (-20, hy + 14)], lerp3((150, 160, 190), (255, 190, 130), dawn) + (46,))
        o.flush()


def s1_frame(u, st):
    cam, tau = SS.s3_camera_m(u)
    dawn = smooth(prog(u, 7.6, 10.6))
    d = ImageDraw.Draw(st)
    vgrad(st, lerp3((4, 5, 12), (26, 24, 70), dawn), lerp3((22, 26, 42), (255, 172, 64), dawn), 0, H, 1.6)
    stars(st, 1 - dawn)
    sy = lerp(H * 0.58, H * 0.30, dawn)
    glow_at(st, [(W * 0.74, sy)], 520, (255, 200, 110), int(170 * dawn), blur=1.0)
    ell(d, W * 0.74, sy, 120 * dawn + 4, 120 * dawn + 4, (255, 236, 180, int(255 * dawn)))
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    mountain_far(st, cam, dawn, hy, cam.C[0])
    G.soften(st, 1.3)
    d = ImageDraw.Draw(st)
    day, ph = SS.day_of(tau)
    n_carved = min(N_DAYS, day + (1 if (ph >= 0.55 and day < N_DAYS) else 0)) if day < N_DAYS else N_DAYS
    # the mountain mass: the carved zig-zag staircase up the flank, then the ridge and a snow peak
    pts = [(-3000.0, -6500.0), (-3000.0, 0.0), (0.0, 0.0)]
    for i in range(N_DAYS):
        if i < n_carved:
            pts += [(SS.tread_x(i), SS.tread_y(i)), (SS.tread_x(i) + STEP_RUN, SS.tread_y(i)), (SS.tread_x(i) + STEP_RUN, SS.tread_y(i + 1))]
        else:
            x0, x1 = SS.tread_x(i), SS.tread_x(i + 1)
            pts += [(x0, slope_y(x0)), ((x0 + x1) / 2, slope_y((x0 + x1) / 2)), (x1, slope_y(x1))]
    pts += [(p[0], p[1]) for p in PEAKS[1:]] + [(PEAKS[-1][0] + 300.0, -6500.0)]
    base = lerp3((52, 56, 76), (104, 80, 80), dawn * 0.6)
    poly(d, [cam.pt(np.array([x, y, 0.0])) for x, y in pts], base + (255,))
    # low-poly facets (lit from the upper right)
    for (a, b, c), shade in FACETS:
        cx, cy = (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3
        if cy > top_y(cx) - 70 or cy < -6400:
            continue
        pj = [cam.pt(np.array([p[0], p[1], 0.0])) for p in (a, b, c)]
        if max(p[0] for p in pj) < -50 or min(p[0] for p in pj) > W + 50 or max(p[1] for p in pj) < -50 or min(p[1] for p in pj) > H + 50:
            continue
        lit = 1.0 + 0.10 * shade + 0.16 * clamp((cx - 1500) / 3000.0) + 0.10 * clamp(cy / 2000.0)
        col = lerp3(tuple(int(min(255, v * lit)) for v in (52, 56, 76)), tuple(int(min(255, v * lit)) for v in (128, 96, 96)), dawn * 0.55)
        poly(d, pj, col + (255,))
    # snow on the peaks
    for tx, ty in ((PEAKS[3][0], PEAKS[3][1]), (PEAKS[4][0], PEAKS[4][1]), (PEAKS[1][0], PEAKS[1][1])):
        sn = [(tx - 150, ty - 120), (tx - 70, ty - 60), (tx - 30, ty - 130), (tx + 20, ty - 50), (tx + 70, ty - 110), (tx + 150, ty - 130), (tx, ty)]
        sn = [(x, y) for x, y in sn]
        poly(d, [cam.pt(np.array([x, y, 0.0])) for x, y in [(tx - 160, ty - 140)] + sn[1:6] + [(tx + 160, ty - 140), (tx, ty)]], lerp3(SNOW, (255, 214, 170), dawn) + (255,))
    # rim light on the carved treads and the ridge; cracks
    o = Ov(st)
    rim = lerp3((120, 150, 190), (255, 200, 110), dawn)
    for i in range(min(n_carved, N_DAYS)):
        line(o.d, [Pt(cam, SS.tread_x(i), SS.tread_y(i), 0), Pt(cam, SS.tread_x(i) + STEP_RUN, SS.tread_y(i), 0)], rim + (240,), max(2, 6 * cam.scale_at(np.array([SS.tread_x(i), SS.tread_y(i), 0]))))
    line(o.d, [Pt(cam, x, top_y(x), 0) for x in np.linspace(SS.tread_x(n_carved), PEAKS[-1][0], 90)], lerp3((100, 120, 150), rim, 0.55) + (230,), max(2, 5 * cam.scale_at(np.array([0, 0, 0]))))
    rng = np.random.default_rng(7)
    for _ in range(150):
        x, y = rng.uniform(-1800, 5000), rng.uniform(-1500, 2200)
        if y < top_y(x) - 80:
            ln = rng.uniform(60, 200)
            line(o.d, [Pt(cam, x, y, 0), Pt(cam, x + ln, y + rng.uniform(-50, 50), 0)], (14, 16, 24, 190), max(1.5, 4 * cam.scale_at(np.array([x, y, 0]))))
    o.flush()
    d = ImageDraw.Draw(st)
    p = SS.hero3_pose(tau)
    sp, sc = hero(st, cam, p)
    if SS.hit_w(tau) > 0.01 or (day < N_DAYS and ph < SS.CARVE):
        h, tip = SS.pick_geom(tau, p)
        a, b = cam.pt(np.array([h[0], h[1], 0.0])), cam.pt(np.array([tip[0], tip[1], 0.0]))
        line(d, [a, b], (20, 16, 14, 255), max(3, 17 * sc))
        line(d, [a, b], (150, 108, 70, 255), max(2, 10 * sc))
        v = np.array([b[0] - a[0], b[1] - a[1]])
        v = v / max(1e-3, np.linalg.norm(v))
        n = np.array([-v[1], v[0]])
        line(d, [(b[0] - n[0] * 36 * sc, b[1] - n[1] * 36 * sc), (b[0] + n[0] * 36 * sc, b[1] + n[1] * 36 * sc)], (20, 18, 20, 255), max(3, 15 * sc))
        line(d, [(b[0] - n[0] * 34 * sc, b[1] - n[1] * 34 * sc), (b[0] + n[0] * 34 * sc, b[1] + n[1] * 34 * sc)], (170, 176, 188, 255), max(2, 9 * sc))
    for t0 in SS.STRIKES:
        e = tau - t0
        if 0 <= e < 0.22:
            dd, _ = SS.day_of(t0)
            gx, gy = SS.tread_x(dd) + 24 + 78, SS.tread_y(dd) + 4
            c0 = Pt(cam, gx, gy, 0)
            glow_at(st, [c0], 70 * cam.scale_at(np.array([gx, gy, 0])), AMBER, int(230 * (1 - e / 0.22)), blur=0.6)
            o = Ov(st)
            r2 = np.random.default_rng(int(t0 * 100))
            for _ in range(16):
                a_ = r2.uniform(0.3, math.pi - 0.3)
                v_ = r2.uniform(150, 420)
                qx = gx + math.cos(a_) * v_ * e * r2.choice([-1, 1])
                qy = gy + math.sin(a_) * v_ * e - 900 * e * e
                c = Pt(cam, qx, qy, 0)
                rr = r2.uniform(1.5, 3.4) * cam.scale_at(np.array([qx, qy, 0]))
                ell(o.d, c[0], c[1], rr, rr, (255, 210, 120, int(255 * (1 - e / 0.22))))
            o.flush()
    return cam, {"TODAY": sp["head"]}, tau


def s1_camera(u):
    tau = warp(u, SS.K3)
    p = SS.hero3_pose(tau)
    tx, ty = p["hip"][0] + 90, p["hip"][1] + 70
    zoom = 2.1
    if u > 8.0:
        k = smooth(prog(u, 8.0, 11.0))
        zoom = math.exp(lerp(math.log(2.1), math.log(0.23), k))
        tx = lerp(tx, 2150.0, k)
        ty = lerp(ty, 900.0, k)
    return PCam((tx, ty, 0.0), 0.0, 0.05, 3600.0 / zoom, 3600.0, W, H, 0.55), tau


SS.s3_camera_m = s1_camera


# ================================================================= STORY 2: SPRINT vs STOP vs STEADY
Z_SP, Z_ST, Z_STOP = -70.0, 0.0, 70.0
V_STEADY, V_SP0, TAU_SP, T_COL = 120.0, 330.0, 3.0, 7.0
V_STOP, T_STOP = 90.0, 9.0
T0 = 2.5
GATE_X = 2640.0
BASE = {"SPRINT": 0.0, "STEADY": -130.0, "STOP": -260.0}
TWIN = 24.5          # story time of the arrival (u = 8.0)


def x_steady(t):
    return BASE["STEADY"] + V_STEADY * clamp(t - T0, 0.0, TWIN - T0)


def x_sprint(t):
    return BASE["SPRINT"] + V_SP0 * TAU_SP * (1 - math.exp(-(clamp(t, T0, T_COL) - T0) / TAU_SP))


def x_stop(t):
    k = clamp(t - T0, 0.0, T_STOP - 0.8 - T0)
    sl = smooth(clamp((t - (T_STOP - 0.8)) / 0.8))
    return BASE["STOP"] + V_STOP * k + 28 * sl


def sit_ground(x, z, breath, lean=0.4):
    p = P3(IDLE, 0.6, x, z, 0.0)
    p = G.shift(p, dy=24.0 - p["hip"][1] + 2.0)
    p = G.recline(p, lean)
    p = G.shift(p, dy=1.2 * math.sin(breath * 3.0))
    hip = p["hip"]
    q = dict(p)
    for f, k, dxs in (("fl", "kl", 0.0), ("fr", "kr", 22.0)):
        tgt = np.array([hip[0] + 95.0 + dxs, 3.0, p[f][2]])
        q[k], q[f] = G.ik2(hip, p[k], p[f], tgt)
    for hnd in ("hl", "hr"):
        e = "el" if hnd == "hl" else "er"
        q[e], q[hnd] = G.ik2(q["neck"], q[e], q[hnd], np.array([hip[0] - 50.0, 3.0, p[hnd][2]]))
    return q


STOOLC = "013/13_04"


def seated(t, x, z):
    """sitting upright on a seat (the sit-on-a-stool capture, its calm stretch); the seat top is ~14 below the hip"""
    return G.loop(STOOLC, 4.7, 2.3, t * 0.5, (x, z), 0.0, 0.3)


def exhausted(t, x, z):
    """out of breath: bent over, hands on the knees, the back heaving"""
    p = idle(t, x, z, 0.0)
    p = G.recline(p, -0.95)
    p = crouch(p, 16.0)
    bob = 3.0 * math.sin(t * 9.0)
    for j in ("neck", "head", "el", "er", "hl", "hr"):
        p[j] = p[j] + np.array([0.0, bob, 0.0])
    return hands_to(p, {"hl": p["kl"] + np.array([6.0, 8.0, 0.0]), "hr": p["kr"] + np.array([6.0, 8.0, 0.0])})


def steady_pose(t):
    z = Z_ST
    x = x_steady(t)
    if t < T0:
        return idle(t, BASE["STEADY"], z, 0.0)
    if t >= TWIN:
        j = G.grounded(P3(JOY, 0.9 + ((t - TWIN) * 1.0) % 1.6, x, z, 0.0), 0.0)
        return blend3(walk_pose(x, z, x + 60, 0.0), j, smooth(clamp((t - TWIN) / 0.4)))
    return blend3(idle(t, x, z, 0.0), walk_pose(x, z, x + 60, 0.0), smooth(clamp((t - T0) / 0.3)))


def sprint_pose(t):
    z = Z_SP
    x = x_sprint(t)
    if t < T0:
        return idle(t, BASE["SPRINT"], z, 0.0)
    r = blend3(idle(t, x, z, 0.0), run_pose(x, z, x + 60, 0.0), smooth(clamp((t - T0) / 0.3)))
    if t < T_COL - 0.8:
        return r
    k = smooth(clamp((t - (T_COL - 0.8)) / 0.9))
    return blend3(r, exhausted(t, x, z), k)


def stop_pose(t):
    z = Z_STOP
    x = x_stop(t)
    if t < T0:
        return idle(t, BASE["STOP"], z, 0.0)
    w = blend3(idle(t, x, z, 0.0), walk_pose(x, z, x + 60, 0.0), smooth(clamp((t - T0) / 0.3)))
    if t < T_STOP - 0.8:
        return w
    k = smooth(clamp((t - (T_STOP - 0.8)) / 0.9))
    s = seated(t, x, z)
    if t >= T_STOP + 0.8:
        w2 = smooth(clamp((t - T_STOP - 0.8) / 0.6))
        s2 = hands_to(s, {"hl": (s["head"][0] + 6, s["head"][1] + 14, z), "hr": (s["head"][0] - 10, s["head"][1] + 20, z)})
        s = blend3(s, s2, w2)
    return blend3(w, s, k)


STOP_X = BASE["STOP"] + V_STOP * (T_STOP - 0.8 - T0) + 28


S2_KEYS = [   # (u, who, x offset, zoom)
    (0.0, "ALL", 0.0, 1.35), (2.2, "ALL", 0.0, 1.35), (2.7, "SPRINT", 170.0, 2.3), (3.5, "SPRINT", 130.0, 2.3),
    (3.9, "STOP", 90.0, 2.3), (4.8, "STOP", 90.0, 2.3), (5.2, "STEADY", 170.0, 2.3), (7.6, "STEADY", 170.0, 2.3),
]


def _who_x(t, who):
    return {"SPRINT": x_sprint(t), "STOP": x_stop(t), "STEADY": x_steady(t), "ALL": (x_sprint(t) + x_stop(t)) / 2}[who]


def s2_camera(u):
    tau = warp(u, 4.0)
    keys = S2_KEYS
    if u >= 8.0:
        k = smooth(prog(u, 8.0, 10.6))
        tx = lerp(x_steady(tau) + 170.0, 1450.0, k)
        zoom = math.exp(lerp(math.log(2.3), math.log(0.34), k))
    else:
        i = max(j for j in range(len(keys)) if keys[j][0] <= u)
        a = keys[i]
        if i < len(keys) - 1:
            b = keys[i + 1]
            k = smooth(clamp((u - a[0]) / max(0.25, min(0.35, b[0] - a[0]))))
        else:
            b, k = a, 0.0
        xa = _who_x(tau, a[1]) + a[2]
        xb = _who_x(tau, b[1]) + b[2]
        tx = lerp(xa, xb, k)
        zoom = lerp(a[3], b[3], k)
    return PCam((tx, 100.0, 0.0), 0.0, 0.08, 4200.0 / zoom, 4200.0, W, H, 0.6), tau


def s2_world(st, cam, tau, u, dawn):
    d = ImageDraw.Draw(st)
    vgrad(st, lerp3((4, 6, 16), (30, 28, 70), dawn), lerp3((26, 24, 52), (255, 176, 80), dawn), 0, H * 0.6, 1.3)
    stars(st, 1 - dawn)
    gx = W * 0.78
    glow_at(st, [(gx, H * 0.36)], 420, (255, 190, 110), int(40 + 150 * dawn), blur=1.0)
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    px = cam.C[0]
    for layer, (col, amp, hh) in enumerate((((34, 32, 64), 130, 70), ((18, 18, 36), 80, 34))):
        col = lerp3(col, (110, 70, 90), dawn * 0.6)
        pts = [(-20, hy + 8)]
        for xx in range(-20, W + 41, 14):
            wx = xx + px * 0.04 * (layer + 1)
            pts.append((xx, hy - hh - amp * (0.5 + 0.5 * math.sin(wx / (280.0 - 70 * layer) + layer * 2)) * 0.7))
        pts.append((W + 40, hy + 8))
        poly(d, pts, col + (255,))
    G.soften(st, 1.4)
    d = ImageDraw.Draw(st)
    near = Pt(cam, 0, 0, -900.0)[1]
    poly(d, [(-10, near), (W + 10, near), (W + 10, H + 10), (-10, H + 10)], (26, 26, 40, 255))
    zs = [-900.0, -260.0, -120.0, 120.0, 260.0, 600.0, 1400.0, 4000.0, 30000.0]
    cols = [(26, 26, 40), (30, 30, 46), (58, 60, 78), (30, 30, 46), (24, 24, 38), (20, 20, 34), (18, 18, 30), (16, 16, 28)]
    for (a, b), col in zip(zip(zs[:-1], zs[1:]), cols):
        col = lerp3(col, tuple(min(255, int(v * 1.5 + 30)) for v in col), dawn * 0.5)
        poly(d, [Pt(cam, -30000, 0, a), Pt(cam, 30000, 0, a), Pt(cam, 30000, 0, b + 0.5), Pt(cam, -30000, 0, b + 0.5)], col + (255,))
    for rx_, rz_ in ((STOP_X, Z_STOP),):                                  # the rock STOP sits on
        pts = [(-90, 0), (-70, 30), (-25, 42), (35, 40), (80, 24), (98, 0)]
        poly(d, [Pt(cam, rx_ + a_, b_, rz_) for a_, b_ in pts], (56, 58, 76, 255))
        poly(d, [Pt(cam, rx_ + a_, b_ * 1.0 + 0.0, rz_) for a_, b_ in [(-70, 30), (-25, 42), (35, 40), (80, 24), (20, 30), (-30, 28)]], (84, 88, 110, 255))
    o = Ov(st)
    for xx in np.arange(math.floor((cam.C[0] - 2200) / 300) * 300, cam.C[0] + 2600, 300):     # mile posts and road dashes
        c0, c1 = Pt(cam, xx, 0, -180), Pt(cam, xx, 90, -180)
        line(o.d, [c0, c1], (200, 206, 224, 150), max(2, 7 * cam.scale_at(np.array([xx, 0, 0]))))
        line(o.d, [Pt(cam, xx + 40, 0.5, 0), Pt(cam, xx + 150, 0.5, 0)], (226, 228, 240, 110), max(2, 7 * cam.scale_at(np.array([xx, 0, 0]))))
    o.flush()
    # the gate frames the road: two tall pillars, a lintel, a glowing opening between them
    gxw = GATE_X
    d = ImageDraw.Draw(st)
    glow_at(st, [Pt(cam, gxw, 280, 0)], 520 * cam.scale_at(np.array([gxw, 0, 0])), (255, 190, 100), 110 + int(90 * dawn), blur=0.9)
    o = Ov(st)
    poly(o.d, [Pt(cam, gxw - 200, 0, 60), Pt(cam, gxw + 200, 0, 60), Pt(cam, gxw + 200, 560, 60), Pt(cam, gxw - 200, 560, 60)], (255, 190, 100, 96 + int(40 * dawn)))
    o.flush()
    d = ImageDraw.Draw(st)
    for xx in (gxw - 230, gxw + 170):
        poly(d, [Pt(cam, xx, 0, -60), Pt(cam, xx + 60, 0, -60), Pt(cam, xx + 60, 640, -60), Pt(cam, xx, 640, -60)], (22, 22, 36, 255))
        poly(d, [Pt(cam, xx + 60, 0, -60), Pt(cam, xx + 60, 0, 60), Pt(cam, xx + 60, 640, 60), Pt(cam, xx + 60, 640, -60)], (14, 14, 24, 255))
    poly(d, [Pt(cam, gxw - 230, 560, -60), Pt(cam, gxw + 230, 560, -60), Pt(cam, gxw + 230, 640, -60), Pt(cam, gxw - 230, 640, -60)], (22, 22, 36, 255))
    o = Ov(st)
    for xx in (gxw - 170, gxw + 170):
        line(o.d, [Pt(cam, xx, 0, -62), Pt(cam, xx, 560, -62)], (255, 214, 140, 200), max(2, 5 * cam.scale_at(np.array([gxw, 0, 0]))))
    line(o.d, [Pt(cam, gxw - 230, 560, -62), Pt(cam, gxw + 230, 560, -62)], (255, 214, 140, 200), max(2, 5 * cam.scale_at(np.array([gxw, 0, 0]))))
    o.flush()


def s2_frame(u, st):
    tau = warp(u, 4.0)
    dawn = smooth(prog(u, 7.8, 10.4))
    cam, tau = s2_camera(u)
    s2_world(st, cam, tau, u, dawn)
    chars = (("SPRINT", sprint_pose(tau), Z_SP), ("STEADY", steady_pose(tau), Z_ST), ("STOP", stop_pose(tau), Z_STOP))
    heads = {}
    for nm, p, z in sorted(chars, key=lambda c: -c[2]):
        if 2.7 < u < 8.0 and nm in ("SPRINT", "STEADY"):                   # ghosted trails on the fast ones
            pass
        sp, sc = hero(st, cam, p)
        heads[nm] = sp["head"]
        if nm == "SPRINT" and T0 <= tau < T_COL - 0.5:                       # dust behind the sprinter
            o = Ov(st)
            for k in range(8):
                c = Pt(cam, p["hip"][0] - 40 - 70 * k * 0.5, 14 + 20 * (k / 8), z)
                r = (8 + 12 * k / 8) * cam.scale_at(np.array([p["hip"][0], 0, z]))
                ell(o.d, c[0], c[1], r, r * 0.7, (190, 180, 200, int(120 * (1 - k / 8))))
            o.flush()
    return cam, heads, tau


# ================================================================= STORY 3: PUSH vs WAIT
Z3 = 0.0
BLOCK_W, BLOCK_H = 130.0, 140.0
V_PUSH = 60.0
SLOT_X = None
PUSH_END = 24.5
X_PUSH_END = V_PUSH * (PUSH_END - 0.5)
SLOT_X = X_PUSH_END + 95.0 + BLOCK_W


def x_push(t):
    return V_PUSH * clamp(t - 0.5, 0.0, PUSH_END - 0.5)


def push_pose(t):
    x = x_push(t)
    if t < 0.5:
        return idle(t, x, Z3, 0.0)
    dist = x
    p = G.grounded(G.loop(PUSHC, 4.9, 2.1, dist / 63.0 + 0.0, (x, Z3), 0.0, 0.3), 0.0)
    w = smooth(clamp((t - 0.5) / 0.6))
    p = blend3(idle(t, x, Z3, 0.0), p, w)
    if t >= PUSH_END:
        j = G.grounded(P3(JOY, 0.9 + ((t - PUSH_END) * 1.0) % 1.6, x, Z3, 0.0), 0.0)
        p = blend3(p, j, smooth(clamp((t - PUSH_END) / 0.4)))
    return p


def wait_pose(t):
    return seated(t, 0.0, Z3)


def _panel_cam3(x, cyf, zoom=2.0):
    return PCam((x, 105.0, 0.0), 0.0, 0.18, 3000.0 / zoom, 3000.0, W, H, cyf)


def box3(d, cam, x0, x1, y0, y1, z0, z1, top, front, side, rim=None):
    poly(d, [Pt(cam, x0, y1, z0), Pt(cam, x1, y1, z0), Pt(cam, x1, y1, z1), Pt(cam, x0, y1, z1)], top + (255,))
    poly(d, [Pt(cam, x0, y0, z0), Pt(cam, x1, y0, z0), Pt(cam, x1, y1, z0), Pt(cam, x0, y1, z0)], front + (255,))
    poly(d, [Pt(cam, x1, y0, z0), Pt(cam, x1, y0, z1), Pt(cam, x1, y1, z1), Pt(cam, x1, y1, z0)], side + (255,))


def s3_panel(st, cam, tau, u, x_ref, bx, accent, tint, slot):
    d = ImageDraw.Draw(st)
    vgrad(st, lerp3((6, 6, 10), tint, 0.22), lerp3((10, 10, 14), tint, 0.65), 0, H, 1.3)
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    o = Ov(st)
    for lx in (0.2, 0.62, 0.9):
        gx = W * lx
        poly(o.d, [(gx - 8, 0), (gx + 8, 0), (gx + 200, hy + 40), (gx - 200, hy + 40)], accent + (30,))
        glow_at(st, [(gx, 6)], 140, accent, 100, blur=1.0)
    o.flush()
    G.soften(st, 1.0)
    d = ImageDraw.Draw(st)
    poly(d, [(-10, hy + 6), (W + 10, hy + 6), (W + 10, hy - 40), (-10, hy - 24)], (8, 8, 12, 255))
    zs = [-700.0, -300.0, -120.0, 0.0, 140.0, 320.0, 700.0, 1600.0, 5000.0, 30000.0]
    for a, b in zip(zs[:-1], zs[1:]):
        k = clamp((math.log(max(a, -600) + 700) - 3.0) / 6.0)
        poly(d, [Pt(cam, -30000, 0, a), Pt(cam, 30000, 0, a), Pt(cam, 30000, 0, b + 0.5), Pt(cam, -30000, 0, b + 0.5)], lerp3((26, 28, 36), (44, 46, 60), k) + (255,))
    o = Ov(st)
    for xx in np.arange(math.floor((cam.C[0] - 900) / 150) * 150, cam.C[0] + 1500, 150):
        line(o.d, [Pt(cam, xx, 0.5, -300), Pt(cam, xx, 0.5, 300)], (230, 232, 240, 50), max(1.5, 3 * cam.scale_at(np.array([xx, 0, 0]))))
    if slot:                                                      # the glowing slot on the floor
        k = 1.0 if u < 8.0 else 1.0
        poly(o.d, [Pt(cam, SLOT_X - BLOCK_W - 8, 0.6, -90), Pt(cam, SLOT_X + 4, 0.6, -90), Pt(cam, SLOT_X + 4, 0.6, 90), Pt(cam, SLOT_X - BLOCK_W - 8, 0.6, 90)], accent + (110 + int(60 * math.sin(tau * 3)),))
        for xs_ in (SLOT_X - BLOCK_W - 8, SLOT_X + 4):
            line(o.d, [Pt(cam, xs_, 0.8, -90), Pt(cam, xs_, 0.8, 90)], accent + (255,), max(3, 7 * cam.scale_at(np.array([xs_, 0, 0]))))
    o.flush()
    d = ImageDraw.Draw(st)
    # the heavy block
    box3(d, cam, bx, bx + BLOCK_W, 0, BLOCK_H, -90, 90, (92, 98, 116), (58, 62, 78), (40, 44, 58))
    o = Ov(st)
    line(o.d, [Pt(cam, bx, BLOCK_H, -90), Pt(cam, bx + BLOCK_W, BLOCK_H, -90)], accent + (230,), max(2, 5 * cam.scale_at(np.array([bx, 0, 0]))))
    o.flush()


def s3_frame(u, st):
    tau = warp(u, 4.0)
    out = Image.new("RGBA", st.size, (0, 0, 0, 255))
    heads = {}
    done = tau >= PUSH_END
    for name, cyf, tint, accent in (("PUSH", 0.31, (64, 40, 10), AMBER), ("WAIT", 0.80, (12, 40, 60), CYAN)):
        pan = Image.new("RGBA", st.size, (0, 0, 0, 255))
        if name == "PUSH":
            x = x_push(tau)
            cam = _panel_cam3(x + 120.0, cyf)
            bx = x + 95.0
            s3_panel(pan, cam, tau, u, x, bx, accent, tint, True)
            p = push_pose(tau)
        else:
            cam = _panel_cam3(110.0, cyf)
            s3_panel(pan, cam, tau, u, 0.0, 120.0, accent, tint, False)
            p = wait_pose(tau)
            d_ = ImageDraw.Draw(pan)
            ty_ = p["hip"][1] - 15.0                                  # the stool
            hx_ = float(p["hip"][0]) - 4.0
            box3(d_, cam, hx_ - 62, hx_ + 40, ty_ - 16, ty_, -50, 50, (150, 156, 176), (104, 110, 130), (76, 80, 98))
            for lx_ in (-52, 30):
                line(d_, [Pt(cam, hx_ + lx_, 0, -40), Pt(cam, hx_ + lx_, ty_ - 14, -40)], (96, 102, 122, 255), max(4, 11 * cam.scale_at(np.array([0, 0, 0]))))
            cc = Pt(cam, 330.0, 250.0, 240.0)                        # a wall clock: the hands race (time is passing)
            rr = 62 * cam.scale_at(np.array([330, 250, 240]))
            ell(d_, cc[0], cc[1], rr + 6, rr + 6, accent + (255,))
            ell(d_, cc[0], cc[1], rr, rr, (16, 20, 30, 255))
            for tk in range(12):
                a_ = tk * math.pi / 6
                line(d_, [(cc[0] + math.sin(a_) * rr * 0.84, cc[1] - math.cos(a_) * rr * 0.84), (cc[0] + math.sin(a_) * rr * 0.95, cc[1] - math.cos(a_) * rr * 0.95)], (230, 236, 246, 255), max(2, rr * 0.05))
            ah = tau * 2.4
            line(d_, [(cc[0], cc[1]), (cc[0] + math.sin(ah) * rr * 0.82, cc[1] - math.cos(ah) * rr * 0.82)], (240, 244, 252, 255), max(3, rr * 0.07))
            line(d_, [(cc[0], cc[1]), (cc[0] + math.sin(ah / 12) * rr * 0.55, cc[1] - math.cos(ah / 12) * rr * 0.55)], accent + (255,), max(3, rr * 0.10))
            o = Ov(pan)
            rng = np.random.default_rng(5)
            for _ in range(26):                                  # dust drifting past: time passes
                xx = (rng.uniform(-600, 1400) + tau * 14) % 2000 - 500
                yy = rng.uniform(20, 380)
                c = Pt(cam, xx, yy + 14 * math.sin(tau * 0.7 + xx), rng.uniform(-200, 200))
                ell(o.d, c[0], c[1], 3, 3, (210, 220, 236, 110))
            o.flush()
        sp, sc = hero(pan, cam, p)
        heads[name] = sp["head"]
        if name == "PUSH" and u >= 8.0:                          # the block clicks in: a beam of light and a ring
            k = clamp((u - 8.0) / 0.5)
            o = Ov(pan)
            top = Pt(cam, SLOT_X - BLOCK_W / 2, 1600.0, 0)
            bot = Pt(cam, SLOT_X - BLOCK_W / 2, 0, 0)
            sc_ = cam.scale_at(np.array([SLOT_X, 0, 0]))
            poly(o.d, [(bot[0] - 50 * sc_, bot[1]), (bot[0] + 50 * sc_, bot[1]), (top[0] + 24 * sc_, top[1]), (top[0] - 24 * sc_, top[1])], accent + (int(80 * k * (1 - 0.25 * clamp((u - 9.5) / 1.5))),))
            o.flush()
            glow_at(pan, [bot], 150 * sc_, accent, int(120 * k * (1 - 0.5 * clamp((u - 9.0) / 2.0))), blur=0.8)
        y0, y1 = (0, H // 2) if name == "PUSH" else (H // 2, H)
        out.alpha_composite(pan.crop((0, y0 * K, W * K, y1 * K)), (0, y0 * K))
    d = ImageDraw.Draw(out)
    line(d, [(0, H / 2), (W, H / 2)], (230, 232, 240, 230), 5)
    return None, heads, tau, out


# ================================================================= the frame
def scene(t):
    i, u, dur = SS.which(t)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    if i == 0:
        _, heads, tau = s1_frame(u, st)
    elif i == 1:
        _, heads, tau = s2_frame(u, st)
    else:
        _, heads, tau, st = s3_frame(u, st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.40, thr=175)
    return Image.fromarray(a).convert("RGBA"), heads, i, u, dur


def overlay(im, heads, i, u, dur):
    d = ImageDraw.Draw(im)
    if i == 0:
        day, ph = SS.day_of(warp(u, SS.K3))
        if u < 8.4:
            hx, hy = heads["TODAY"]
            label(im, hx, hy - 100, "TODAY", (255, 255, 255), 34)
        shown = min(N_DAYS, day + 1) if day < N_DAYS else N_DAYS
        if u < 8.0:
            pill(im, W / 2, 160, f"DAY {shown}", (255, 255, 255), 42)
        if u > 9.2:
            label(im, W / 2, 190, "ONE STEP A DAY.", (255, 214, 120), 62)
    elif i == 1:
        tau = warp(u, 4.0)
        for nm in ("SPRINT", "STEADY", "STOP"):
            hx, hy = heads[nm]
            if 40 < hx < W - 40 and 120 < hy < H - 120 and u < 9.4:
                label(im, hx, hy - 100, nm, (255, 255, 255), 32)
        if u >= 2.5 and u < 8.0:
            day = 1 + int(10 * clamp((u - 2.5) / 5.5))
            pill(im, W / 2, 160, f"DAY {min(day, 10)}", (255, 255, 255), 42)
        if T_COL - 0.4 <= tau < T_COL + 3.0:
            hx, hy = heads["SPRINT"]
            if 90 < hx < W - 90:
                pill(im, hx, hy - 170, "TOO FAST.", CRIM, 38)
        if T_STOP + 0.3 <= tau < T_STOP + 3.6:
            hx, hy = heads["STOP"]
            if 90 < hx < W - 90:
                pill(im, hx, hy - 170, "NOT YET.", (255, 255, 255), 38)
    else:
        for nm, (x, y0) in (("PUSH", (60, 100)), ("WAIT", (60, 1012))):
            col = AMBER if nm == "PUSH" else CYAN
            d.text((x, y0), nm, font=font(BOLD, 40), fill=(255, 255, 255, 255))
            bx0, bx1, by = 60, 620, y0 + 66
            d.rounded_rectangle((bx0, by, bx1, by + 14), 7, fill=(40, 42, 50, 220))
            frac = clamp(x_push(warp(u, 4.0)) / X_PUSH_END) if nm == "PUSH" else 0.0
            if frac > 0.004:
                d.rounded_rectangle((bx0, by, bx0 + (bx1 - bx0) * frac, by + 14), 7, fill=col + (255,))
            d.ellipse((bx1 - 7, by - 2, bx1 + 11, by + 16), outline=(255, 255, 255, 255), width=3)
        if u >= 2.5:
            day = 1 + int(10 * clamp((u - 2.5) / 5.5)) if u < 8.0 else 10
            pill(im, W / 2, H / 2, f"DAY {min(day, 10)}", (255, 255, 255), 40)
        hx, hy = heads["WAIT"]
        if 3.0 <= u < 4.8 or 6.0 <= u < 7.6:
            pill(im, hx + 40, hy - 150, "NOT YET.", (255, 255, 255), 38)
    f = 0.0
    if u < FADE:
        f = 1 - u / FADE
    if u > dur - FADE:
        f = (u - (dur - FADE)) / FADE
    if f > 0:
        im.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, int(255 * clamp(f)))))
    return im


def frame(t):
    ia, _, _, _, _ = scene(max(0.0, t - 1 / 120))
    ib, heads, i, u, dur = scene(t + 1 / 120)
    a = np.asarray(ia.convert("RGB"), np.float32)
    b = np.asarray(ib.convert("RGB"), np.float32)
    im = Image.fromarray(((a + b) / 2).astype(np.uint8)).convert("RGBA")
    im = overlay(im, heads, i, u, dur)
    return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ================================================================= sound
def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 0.6, fin=0.3, fout=1.4)
    tt = np.arange(n) / SR

    def burst(at, dur, lo, hi, g, seed):
        m = int(dur * SR)
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:m] * env(m, 0.003, dur * 0.85), at, g, 0.0)

    def thud(at, f=58, g=0.6, d=0.35):
        mix_in(out, tone(f, d + 0.1, (1, 2), a=0.002, d=d), at, g, 0.0)

    def v_of(i, tau, k):
        return STARTS[i] + (2.5 + (tau - 2.5) / k if tau > 2.5 else tau)
    # story 1: the chisel, the sunrise
    for t0 in SS.STRIKES:
        at = v_of(0, t0, SS.K3)
        burst(at, 0.12, 2500, 8000, 0.32, int(t0 * 50))
        thud(at, 120, 0.12, 0.08)
    burst(STARTS[0] + 8.0, 3.2, 300, 6000, 0.30, 31)
    thud(STARTS[0] + 8.2, 40, 0.9, 1.4)
    # story 2: a quick patter, the collapse, the arrival
    for k in range(40):
        thud(STARTS[1] + 2.5 + k * 0.14, 84, 0.10, 0.08)
    thud(v_of(1, T_COL, 4.0), 46, 0.8, 0.5)
    burst(v_of(1, T_COL, 4.0), 0.5, 100, 1200, 0.5, 41)
    thud(v_of(1, T_STOP + 0.3, 4.0), 60, 0.4, 0.2)
    burst(STARTS[1] + 8.0, 1.0, 1500, 9000, 0.4, 42)
    thud(STARTS[1] + 8.0, 44, 0.9, 0.8)
    # story 3: the scrape of the block, the click, the beam
    for k in range(28):
        burst(STARTS[2] + 0.8 + k * 0.2, 0.18, 150, 1600, 0.16, 60 + k)
    thud(STARTS[2] + 8.0, 52, 0.95, 0.6)
    burst(STARTS[2] + 8.0, 1.2, 2000, 9000, 0.35, 61)
    for a in STARTS[1:]:
        burst(a - 0.5, 0.5, 100, 1800, 0.25, int(a))
    out *= np.clip((DUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "steadywins"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 3.0, 5.5, 7.5, 9.5, 11.0,
                                                  12.5, 14.5, 16.0, 17.5, 19.5, 21.5,
                                                  23.6, 25.5, 27.5, 29.5, 31.5, 33.2]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "steadywins", "stills.png")
        sheet.save(p)
        print(p, "duration", DUR)
        return
    out = sys.argv[1]
    silent = "--silent" in sys.argv
    wav = out + ".wav"
    if not silent:
        write_wav(wav, audio())
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ([] if silent else ["-i", wav])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
    cmd += ([] if silent else ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest"])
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
