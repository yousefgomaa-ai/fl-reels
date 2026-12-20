#!/usr/bin/env python3
"""THE TOWER DOESN'T TAKE CASH (ea30) - MONEY vs HARD WORK on one night construction tower (reference idea, our own design).
One continuous side-view scene, two parallel lanes stacked (MONEY above, HARD WORK below), one camera.  Every body movement is CMU mocap (ea_mocap).
Beats (same order as the reference): 1 piston gate + cash stairs, 2 long stairs / escalator, 3 boulder, 4 crates + VIP lift, 5 VIP doors,
6 storm: the cash tower collapses, 7 HARD WORK climbs the wall into the dawn.   34 s, 60 fps, 1080x1920, silent.

  python3 ea30.py stills [t ...]  |  python3 ea30.py render
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

import ea
from ea import (W, H, FPS, HERE, CREAM, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp, hn, radial, text, text_w)
from ea3 import post, old_lines
import ea_mocap as MC

DUR = 34.0
NF = int(DUR * FPS)
OUT_NAME = "tower2_60fps.mp4"
QA = "qa30"
PARTS = "parts30"

MINT = (120, 240, 196)
GOLD = (244, 196, 62)
CASH = (92, 200, 120)
RED = (255, 84, 74)
INK = (10, 13, 24)
LANE = 400.0
WALL_X = 3040.0
TOP_Y = -1380.0

# --------------------------------------------------------------------------------------------------------------- terrain
HW_ST = [(540.0, 1260.0, 36.0, 0.55), (2000.0, 2420.0, 36.0, 0.5)]      # stair ranges of the lower lane: (x0, x1, tread width, slope)
BAR_X0, BAR_N, BAR_W, BAR_S = 2600.0, 12, 40.0, 0.8                       # the tall cash tower (x0, bars, bar width, slope)
T_COLLAPSE = 23.6


def gH(x):
    """HARD WORK lane, smooth line"""
    if x < 540.0:
        return 0.0
    if x < 1260.0:
        return -(x - 540.0) * 0.55
    if x < 2000.0:
        return -396.0
    if x < 2420.0:
        return -396.0 - (x - 2000.0) * 0.5
    return -606.0


def gHf(x):
    """HARD WORK lane at the feet: the treads (stepped)"""
    for x0, x1, tw, sl in HW_ST:
        if x0 <= x < x1:
            n = math.floor((x - x0) / tw)
            return gH(x0) - (n + 1) * tw * sl
    if x >= WALL_X:
        return TOP_Y
    return gH(x)


def bonus(x):
    return 110.0 * clamp((x - 230.0) / 120.0)


def gM(x, t=0.0):
    """MONEY lane, smooth line"""
    if x < 2000.0:
        return gH(x) - LANE - bonus(x)
    if x < 2120.0:
        return -906.0
    y = -1116.0
    if t < T_COLLAPSE + 1.2 and x >= BAR_X0:
        y -= BAR_S * min(x - BAR_X0, BAR_N * BAR_W)
    return y


def gMf(x, t=0.0):
    if 230.0 <= x < 350.0:
        return gH(x) - LANE - 110.0 * (math.floor((x - 230.0) / 20.0) + 1) / 6.0
    if x >= BAR_X0 and x < BAR_X0 + BAR_N * BAR_W and t < T_COLLAPSE + 1.2 and x >= 2120.0:
        return -1116.0 - BAR_S * BAR_W * (math.floor((x - BAR_X0) / BAR_W) + 1)
    return gM(x, t)


# --------------------------------------------------------------------------------------------------------------- timelines
def pw(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t < t1:
            return lerp(v0, v1, (t - t0) / (t1 - t0))
    return keys[-1][1]


HX = [(0, 0), (1.7, 340), (3.1, 340), (4.0, 520), (6.8, 1260), (7.3, 1370), (10.9, 1370), (11.0, 1372), (12.4, 1720), (13.5, 2000), (14.1, 2140), (15.3, 2140),
      (16.0, 2260), (16.8, 2215), (17.8, 2420), (20.1, 3000), (20.3, 3012), (29.5, 3012), (30.3, 3100), (34.1, 3100)]
MXK = [(0, 0), (1.0, 200), (2.0, 200), (3.3, 400), (4.0, 540), (7.0, 1260), (7.4, 1320), (10.4, 1320), (12.6, 1800), (13.8, 2060), (14.2, 2090), (16.4, 2090),
       (18.0, 2400), (19.0, 2600), (22.4, 2960), (24.6, 2960), (25.4, 2890), (34.1, 2890)]
T_CLIMB0, T_CLIMB1 = 20.3, 29.5
T_FALL, T_LAND = 24.6, 25.35


def hw_xy(t):
    x = pw(HX, t)
    if T_CLIMB0 <= t < T_CLIMB1:
        return x, lerp(-606.0, TOP_Y, prog(t, T_CLIMB0, T_CLIMB1))
    if t >= T_CLIMB1:
        return x, TOP_Y
    return x, gH(x)


def mo_xy(t):
    x = pw(MXK, t)
    if 14.2 <= t < 16.4:
        return x, lerp(-906.0, -1116.0, ease_in_out_sine(prog(t, 14.4, 16.2)))
    if T_FALL <= t < T_LAND:
        k = ease_in_cubic(prog(t, T_FALL, T_LAND))
        return x, lerp(-1116.0 - BAR_S * BAR_N * BAR_W, -1116.0, k)
    if t >= T_LAND:
        return x, -1116.0
    if t < 7.0 or t > 2.0:
        pass
    return x, gM(x, t) if t < 4.0 or t > 7.0 else gM(x, t)


# --------------------------------------------------------------------------------------------------------------- poses
RUN = ("09_01", (0.04, 0.78))
WALK = ("07_01", (0.88, 1.96))
IDLE = ("79_73", (1.0, 3.0))


def blendp(a, b, k):
    if k <= 0.0:
        return a
    if k >= 1.0:
        return b
    q = dict(a)
    for key, v in b.items():
        av = a.get(key)
        if isinstance(v, tuple) and isinstance(av, tuple) and len(v) == len(av) == 2:
            q[key] = (lerp(av[0], v[0], k), lerp(av[1], v[1], k))
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(av, (int, float)) and not isinstance(av, bool):
            q[key] = lerp(av, v, k)
        else:
            q[key] = v if k > 0.5 else av
    return q


def fit(p, gp, gf, x):
    """put the feet on the real step/tread under them (the capture was made on flat ground)"""
    base = gp(x)
    for key, pl in (("fL", "plL"), ("fR", "plR")):
        fx, fy = p[key]
        gy = gf(fx)
        fy = fy + (gy - base)
        if fy > gy:
            fy = gy
        p[key] = (fx, fy)
        p[pl] = fy > gy - 6.0
    return p


def loco(clip, x, gp, gf, stride_k=1.0):
    name, (a, b) = clip
    st = MC.stride_px(name, a, b) * stride_k
    ph = (x / st) % 1.0
    p = MC.mocap_pose(name, ph * (b - a), x, gp(x), loop=(a, b), lock=True)
    return fit(p, gp, gf, x)


def stand(clip, x, y, t, rate=1.0):
    name, (a, b) = clip
    return MC.mocap_pose(name, t, x, y, loop=(a, b), lock=True, rate=rate)


def chop_time(t, hits, imp=2.25, L=1.5):
    """clip time for the axe-swing capture so that the low point of the swing lands exactly on every hit time"""
    prev = hits[0] - 1.4
    for h in hits:
        if t < h:
            return imp - L + (t - prev) / (h - prev) * L
        prev = h
    return imp + 0.4 + (t - hits[-1]) * 0.6


HW_HITS = [8.1, 8.85, 9.6, 10.35]
HW_SHATTER = 10.35
MO_HITS = [8.6, 9.25, 9.9, 10.1]
WK_HITS = [8.35, 9.05, 9.75, 10.1]


def hw_pose(t):
    x, y = hw_xy(t)
    gp, gf = gH, gHf
    walk = lambda xx: loco(WALK, xx, gp, gf, 1.0)
    run = lambda xx: loco(RUN, xx, gp, gf, 1.0)
    held = None
    if t < 1.7:
        p = walk(x)
    elif t < 3.1:
        p = stand(IDLE, x, y, t)
        p = blendp(walk(x), p, prog(t, 1.7, 1.95))
    elif t < 4.0:
        p = walk(x)
    elif t < 7.3:
        p = run(x)
    elif t < 11.0:
        p = MC.mocap_pose("79_01", chop_time(t, HW_HITS), x, y, lock=True)
        p = blendp(run(x), p, prog(t, 7.3, 7.6))
        held = "hammer"
    elif t < 13.5:
        p = run(x)
        p = blendp(MC.mocap_pose("79_01", chop_time(11.0, HW_HITS), x, y, lock=True), p, prog(t, 11.0, 11.3))
    elif t < 14.1:
        p = run(x)
    elif t < 15.3:
        k = min(0.8, (t - 14.1) * 1.3)
        if t > 14.95:
            k = 0.8 * (1.0 - prog(t, 14.95, 15.3))
        p = MC.mocap_pose("77_09", 5.45 + k, x, y, lock=True)
        p = blendp(run(x), p, prog(t, 14.1, 14.35))
    elif t < 16.0:
        p = run(x)
    elif t < 16.8:
        p = MC.mocap_pose("90_18", 0.7 + (t - 16.0) * 0.9, x, gHf(x) if False else gH(x), lock=True)
        p = blendp(run(pw(HX, 16.0)), p, prog(t, 16.0, 16.12))
    elif t < T_CLIMB0:
        p = run(x)
        p = blendp(MC.mocap_pose("90_18", 0.7 + 0.72, x, gH(x), lock=True), p, prog(t, 16.8, 17.1))
    elif t < T_CLIMB1:
        cy = y
        u = t - T_CLIMB0
        p = MC.mocap_pose("14_33", u, x, cy, loop=(2.1, 5.2), lock=True, rate=1.35)
        p = blendp(run(pw(HX, T_CLIMB0)), p, prog(t, T_CLIMB0, T_CLIMB0 + 0.25))
        p["lean"] = p["lean"] * 0.4
    elif t < 30.3:
        p = MC.mocap_pose("79_69", 0.9, x, TOP_Y, lock=True)
        p = blendp(MC.mocap_pose("14_33", 9.0, 3012, TOP_Y, loop=(2.1, 5.2), lock=True, rate=1.35), p, prog(t, T_CLIMB1, 30.2))
    else:
        p = MC.mocap_pose("79_69", 0.9 + (t - 30.3) * 0.9, x, TOP_Y, lock=True)
    return p, held


def mo_pose(t):
    x, y = mo_xy(t)
    gp = lambda xx: gM(xx, t)
    gf = lambda xx: gMf(xx, t)
    walk = lambda xx: loco(WALK, xx, gp, gf, 1.05)
    held = "case"
    if t < 1.0:
        p = walk(x)
    elif t < 2.0:
        p = stand(IDLE, x, y, t)
        p = blendp(walk(x), p, prog(t, 1.0, 1.25))
    elif t < 4.0:
        p = walk(x)
        p = blendp(stand(IDLE, x, y, t), p, prog(t, 2.0, 2.25))
    elif t < 7.0:                                                                      # the escalator carries him, hands in pockets
        p = stand(IDLE, x, y, t)
        p = blendp(walk(x), p, prog(t, 4.0, 4.25))
        p["fL"] = (p["fL"][0], y)
        p["fR"] = (p["fR"][0], y)
    elif t < 7.4:
        p = walk(x)
        p = blendp(stand(IDLE, x, y, t), p, prog(t, 7.0, 7.2))
    elif t < 10.4:
        p = stand(IDLE, x, y, t * 0.7)
        p = blendp(walk(x), p, prog(t, 7.4, 7.7))
    elif t < 13.8:
        p = walk(x)
        p = blendp(stand(IDLE, x, y, t), p, prog(t, 10.4, 10.7))
    elif t < 14.2:
        p = walk(x)
    elif t < 16.4:
        p = stand(IDLE, x, y, t)
        p = blendp(walk(x), p, prog(t, 14.2, 14.4))
    elif t < 22.4:
        p = walk(x)
        p = blendp(stand(IDLE, x, y, t), p, prog(t, 16.4, 16.6))
    elif t < T_FALL:
        p = stand(IDLE, x, y, t)
        p = blendp(walk(x), p, prog(t, 22.4, 22.7))
    elif t < 27.2:
        u = t - T_FALL
        p = MC.mocap_pose("90_18", 0.7 + u * 0.95, x, y, lock=True)
        p = blendp(stand(IDLE, x, -1116.0 - BAR_S * BAR_N * BAR_W, t), p, prog(t, T_FALL, T_FALL + 0.12))
        held = "case" if t < T_FALL + 0.5 else None
    elif t < 29.2:
        p = MC.mocap_pose("140_01", 1.5 + 1.5 * prog(t, 27.2, 29.2), x, y, lock=True)
        p = blendp(MC.mocap_pose("90_18", 0.7 + 2.5 * 0.95, x, y, lock=True), p, prog(t, 27.2, 27.6))
        held = None
    else:
        p = MC.mocap_pose("140_01", 3.0, x, y, lock=True)
        held = None
    return p, held


def worker_pose(t, i):
    x0 = 1255.0 + 62.0 * i
    xw = min(x0 + 62.0, x0 + (t - 7.0) * 140.0 + 62.0 * i) if False else None
    walk_in = prog(t, 7.0, 8.0)
    x = lerp(1180.0 - 40.0 * i, 1262.0 + 55.0 * i, walk_in)
    y = gM(x, t)
    if t < 8.0:
        p = loco(WALK, x, lambda xx: gM(xx, t), lambda xx: gM(xx, t), 1.0)
        return p
    hits = [h + 0.15 * i for h in MO_HITS[:3]] + [MO_HITS[3] - 0.05 + 0.1 * i]
    p = MC.mocap_pose("79_01", chop_time(t, hits), x, y, lock=True)
    if t > 10.5:
        p = loco(WALK, x + (t - 10.5) * 50.0, lambda xx: gM(xx, t), lambda xx: gM(xx, t), 1.0) if t < 12.0 else p
    return p


# --------------------------------------------------------------------------------------------------------------- characters
def head_xy(p):
    lean, pel = p["lean"], p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    return N, up, (math.cos(lean), math.sin(lean)), (N[0] + up[0] * 21, N[1] + up[1] * 21)


def hammer(ctx, p, big=True):
    a, b = np.array(p["hF"], float), np.array(p["hN"], float)
    d = b - a
    n = np.linalg.norm(d)
    d = d / n if n > 4 else np.array([1.0, -1.0]) / math.sqrt(2)
    e0, e1 = a - d * 22, b + d * 46
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.34, 0.24, 0.16)
    ctx.set_line_width(6)
    ctx.move_to(*e0)
    ctx.line_to(*e1)
    ctx.stroke()
    nrm = np.array([-d[1], d[0]])
    hc = e1
    poly = [hc + nrm * 15 - d * 12, hc + nrm * 15 + d * 20, hc - nrm * 15 + d * 20, hc - nrm * 15 - d * 12]
    ctx.set_source_rgb(0.62, 0.64, 0.70)
    ctx.move_to(*poly[0])
    for q in poly[1:]:
        ctx.line_to(*q)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgb(0.07, 0.08, 0.12)
    ctx.set_line_width(2.4)
    ctx.stroke()


def briefcase(ctx, p):
    x, y = p["hN"]
    ctx.save()
    ctx.translate(x + 4, y + 14)
    ea.rrect(ctx, -19, -14, 38, 28, 4)
    ctx.set_source_rgb(0.42, 0.26, 0.12)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.07, 0.05, 0.04)
    ctx.set_line_width(2.4)
    ctx.stroke()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.rectangle(-4, -14, 8, 6)
    ctx.fill()
    text(ctx, "$", 0, 5, 20, GOLD, 1.0, "c", False, "cond")
    ctx.set_source_rgb(0.07, 0.05, 0.04)
    ctx.set_line_width(2.4)
    ctx.move_to(-6, -14)
    ctx.curve_to(-6, -22, 6, -22, 6, -14)
    ctx.stroke()
    ctx.restore()


def helmet(ctx, p, col_=(250, 206, 40)):
    N, up, fw, head = head_xy(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ctx.set_source_rgb(*[c / 255 for c in col_])
    ctx.move_to(*P(-16, 6))
    ctx.curve_to(*P(-15, 26), *P(15, 26), *P(16, 6))
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgb(0.1, 0.08, 0.04)
    ctx.set_line_width(2.2)
    ctx.stroke()
    ctx.set_source_rgb(*[c / 255 for c in col_])
    ctx.set_line_width(5)
    ctx.move_to(*P(-19, 6))
    ctx.line_to(*P(22, 6))
    ctx.stroke()


def draw_hw(ctx, p, held, ex, t):
    ea.draw_char(ctx, dict(p, skin=(238, 242, 248)), "A", t)
    ea20_face(ctx, p, ex, t, "A")
    if held == "hammer":
        hammer(ctx, p)


def draw_mo(ctx, p, held, ex, t):
    ea.draw_char(ctx, dict(p, skin=(232, 196, 104)), "E", t)
    ea20_face(ctx, p, ex, t, "E")
    if held == "case":
        briefcase(ctx, p)


def draw_worker(ctx, p, t, i):
    ea.draw_char(ctx, dict(p, skin=(210, 120, 64)), "E", t)
    helmet(ctx, p)
    if t >= 8.0 and t < 10.9:
        hammer(ctx, p)


def ea20_face(ctx, p, ex, t, who):
    from ea20 import face
    face(ctx, p, ex, t, who)


def hw_expr(t):
    if 1.4 < t < 3.1 or 16.0 < t < 16.9:
        return "shocked"
    if 7.3 < t < 11.0 or 4.0 < t < 7.3 or 20.3 < t < 29.5:
        return "determined"
    if t > 30.3:
        return "happy"
    return "determined"


def mo_expr(t):
    if T_FALL - 0.9 < t < T_FALL + 0.1:
        return "shocked"
    if t >= T_FALL + 0.1:
        return "cry" if t > 27.2 else "shocked"
    return "smug"


# --------------------------------------------------------------------------------------------------------------- world
def mixc(a, b, k):
    return tuple(lerp(a[i], b[i], k) for i in range(3))


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def sky_bg(ctx, cx, cy, z, t):
    storm = smoothstep(prog(t, 19.0, 21.5))
    dawn = smoothstep(prog(t, 29.5, 31.5))
    top = mixc((8, 10, 20), (30, 34, 54), storm)
    bot = mixc((16, 20, 34), (46, 52, 76), storm)
    top = mixc(top, (46, 40, 60), dawn)
    bot = mixc(bot, (170, 120, 110), dawn * 0.8)
    wx0, wx1 = cx - W / 2 / z - 50, cx + W / 2 / z + 50
    wy0, wy1 = cy - H / 2 / z - 50, cy + H / 2 / z + 50
    g = cairo.LinearGradient(0, wy0, 0, wy1)
    g.add_color_stop_rgb(0, *[c / 255 for c in top])
    g.add_color_stop_rgb(1, *[c / 255 for c in bot])
    ctx.set_source(g)
    ctx.rectangle(wx0, wy0, wx1 - wx0, wy1 - wy0)
    ctx.fill()
    # far steel columns (parallax 0.55) and a faint window grid
    par = 0.55
    ox = cx * (1 - par)
    oy = cy * (1 - par)
    ctx.save()
    ctx.translate(ox, oy)
    for i in range(-3, 40):
        px = i * 230.0 + 40.0 * hn(i)
        if px < wx0 - ox - 120 or px > wx1 - ox + 120:
            continue
        wcol = mixc((14, 17, 30), (34, 38, 56), storm * 0.7)
        ctx.set_source_rgb(*[c / 255 for c in wcol])
        ctx.rectangle(px, -3600, 70 + 40 * hn(i + 9), 5200)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.03)
        ctx.rectangle(px, -3600, 5, 5200)
        ctx.fill()
    for i in range(0, 200):
        yy = -3400 + i * 34.0
        if yy < wy0 - oy - 40 or yy > wy1 - oy + 40:
            continue
        ctx.set_source_rgba(0.5, 0.6, 0.8, 0.028)
        ctx.rectangle(wx0 - ox, yy, wx1 - wx0, 2)
        ctx.fill()
    # lit windows of the far tower
    for i in range(0, 260):
        px = (i * 197 % 5200) - 300 + 0.0
        py = -3200 + ((i * 61) % 100) * 40.0
        if wx0 - ox < px < wx1 - ox and wy0 - oy < py < wy1 - oy and hn(i) > 0.55:
            ctx.set_source_rgba(1.0, 0.82, 0.45, 0.16 + 0.1 * hn(i + 5))
            ctx.rectangle(px, py, 12, 18)
            ctx.fill()
    ctx.restore()
    # fog band and a crane silhouette (parallax 0.8)
    par = 0.8
    ctx.save()
    ctx.translate(cx * (1 - par), cy * (1 - par))
    ctx.set_source_rgba(0.03, 0.04, 0.08, 0.9)
    ctx.set_line_width(7)
    for i in range(0, 5):
        bx = 500 + i * 900
        ctx.move_to(bx, 3000)
        ctx.line_to(bx, -2600)
        ctx.stroke()
        for j in range(0, 60):
            yy = 3000 - j * 100
            ctx.set_line_width(3)
            ctx.move_to(bx, yy)
            ctx.line_to(bx + 46 * (1 if j % 2 else -1), yy - 100)
            ctx.stroke()
    ctx.restore()


def slab_poly(ctx, f, x0, x1, depth, step=6.0):
    pts = []
    x = x0
    while x < x1:
        pts.append((x, f(x)))
        x += step
    pts.append((x1, f(x1)))
    ctx.move_to(pts[0][0], pts[0][1] + depth)
    for q in pts:
        ctx.line_to(*q)
    ctx.line_to(x1, pts[-1][1] + depth)
    ctx.close_path()
    return pts


def lane(ctx, f, x0, x1, edge, depth=900.0, bricks=True, tone=1.0):
    ctx.save()
    pts = slab_poly(ctx, f, x0, x1, depth)
    ctx.clip_preserve()
    ymin = min(p[1] for p in pts)
    g = cairo.LinearGradient(0, ymin, 0, ymin + 520)
    g.add_color_stop_rgb(0, 0.15 * tone, 0.17 * tone, 0.24 * tone)
    g.add_color_stop_rgb(1, 0.05 * tone, 0.06 * tone, 0.10 * tone)
    ctx.set_source(g)
    ctx.fill()
    if bricks:
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.set_line_width(2)
        for r_ in range(0, 14):
            for xx in range(int(x0) // 90 * 90, int(x1) + 90, 90):
                yy = ymin - 400 + r_ * 56
                ctx.move_to(xx + (45 if r_ % 2 else 0), yy)
                ctx.line_to(xx + (45 if r_ % 2 else 0), yy + 56)
            ctx.move_to(x0, ymin - 400 + r_ * 56)
            ctx.line_to(x1, ymin - 400 + r_ * 56)
        ctx.stroke()
    ctx.restore()
    ctx.set_line_width(5)
    ctx.set_source_rgba(*rgb(edge, 0.9))
    pts = [(x, f(x)) for x in np.arange(x0, x1 + 1, 4.0)]
    ctx.move_to(*pts[0])
    for q in pts[1:]:
        ctx.line_to(*q)
    ctx.stroke()


def stair_dots(ctx, x0, x1, tw, sl, y0, col_, t, up=1):
    n = int((x1 - x0) / tw)
    for i in range(n):
        x = x0 + i * tw + 3
        y = y0 - (i + 1) * tw * sl
        ctx.set_source_rgba(*rgb(col_, 0.95))
        ctx.arc(x, y + 5, 3.6, 0, 2 * math.pi)
        ctx.fill()
        radial(ctx, (x, y + 5), 26, col_, 0.22)


def rail(ctx, x0, y0, x1, y1, col_, h=86.0, a=0.5):
    ctx.set_source_rgba(0.55, 0.65, 0.85, 0.10)
    ctx.move_to(x0, y0 - h)
    ctx.line_to(x1, y1 - h)
    ctx.line_to(x1, y1)
    ctx.line_to(x0, y0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*rgb(col_, a))
    ctx.set_line_width(4)
    ctx.move_to(x0, y0 - h)
    ctx.line_to(x1, y1 - h)
    ctx.stroke()


def piston(ctx, t):
    x = 430.0
    k = 0.0
    if 1.3 <= t < 1.55:
        k = ease_in_cubic(prog(t, 1.3, 1.55))
    elif 1.55 <= t < 2.9:
        k = 1.0
    elif 2.9 <= t < 3.4:
        k = 1.0 - ease_in_out_sine(prog(t, 2.9, 3.4))
    yb = lerp(-330.0, 0.0, k)
    ctx.set_source_rgb(0.05, 0.06, 0.1)
    ctx.rectangle(x - 6, -2600, 12, 2600 + yb)
    ctx.fill()
    ctx.save()
    ea.rrect(ctx, x - 36, yb - 230, 72, 230, 6)
    g = cairo.LinearGradient(x - 36, 0, x + 36, 0)
    g.add_color_stop_rgb(0, 0.30, 0.33, 0.42)
    g.add_color_stop_rgb(1, 0.12, 0.13, 0.19)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.03, 0.03, 0.06)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.restore()
    warn = 1.0 if (1.5 <= t < 3.0) else 0.25
    for j in range(4):
        ctx.set_source_rgba(1.0, 0.25, 0.2, warn * (0.8 + 0.2 * math.sin(t * 14 + j)))
        ctx.rectangle(x - 3, yb - 215 + j * 52, 6, 36)
        ctx.fill()
        radial(ctx, (x, yb - 197 + j * 52), 44, RED, 0.18 * warn)
    if 1.55 <= t < 1.95:
        u = (t - 1.55) / 0.4
        for i in range(14):
            ang = math.pi * (0.05 + 0.9 * hn(i))
            r_ = 70 * u * (0.5 + hn(i + 4))
            ctx.set_source_rgba(0.7, 0.7, 0.8, 0.5 * (1 - u))
            ctx.arc(x + math.cos(ang) * r_ * (1 if hn(i + 8) > 0.5 else -1), -6 - math.sin(ang) * r_ * 0.6, 6 + 10 * u, 0, 2 * math.pi)
            ctx.fill()



def cash_col(ctx, w, top, bot, al=1.0, rowh=34.0):
    """a column of banknote bundles: every block is a stack of bills with a paper band and a '$' seal"""
    ctx.save()
    ctx.rectangle(-w / 2, top - 2, w, bot - top + 4)
    ctx.clip()
    n = int(math.ceil((bot - top) / rowh)) + 1
    for r_ in range(n):
        y = top + r_ * rowh
        sh = 0.0 if r_ % 2 == 0 else 0.07
        # stack edge (layered sheets): dark body with thin light lines
        ctx.rectangle(-w / 2, y, w, rowh)
        ctx.set_source_rgba(0.13 - sh, 0.43 - sh, 0.24 - sh, al)
        ctx.fill()
        # the top bill of the bundle
        ea.rrect(ctx, -w / 2 + 2, y + 3, w - 4, rowh - 7, 3)
        g = cairo.LinearGradient(0, y, 0, y + rowh)
        g.add_color_stop_rgba(0, 0.58 - sh, 0.86 - sh, 0.58 - sh, al)
        g.add_color_stop_rgba(1, 0.38 - sh, 0.68 - sh, 0.42 - sh, al)
        ctx.set_source(g)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.03, 0.18, 0.08, al)
        ctx.set_line_width(1.8)
        ctx.stroke()
        # engraved inner frame + oval portrait + corner dots
        ctx.set_source_rgba(0.05, 0.3, 0.14, 0.8 * al)
        ctx.set_line_width(1.2)
        ctx.rectangle(-w / 2 + 6, y + 7, w - 12, rowh - 15)
        ctx.stroke()
        ctx.save()
        ctx.translate(0, y + rowh / 2 - 0.5)
        ctx.scale(1.0, 0.8)
        ctx.arc(0, 0, 7.5, 0, 2 * math.pi)
        ctx.set_source_rgba(0.88, 1.0, 0.86, 0.5 * al)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.05, 0.3, 0.14, 0.9 * al)
        ctx.stroke()
        ctx.restore()
        # the paper strap holding the bundle
        ctx.rectangle(-5.0, y + 1, 10.0, rowh - 2)
        ctx.set_source_rgba(0.96, 0.90, 0.68, 0.96 * al)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.40, 0.30, 0.10, 0.9 * al)
        ctx.set_line_width(1.2)
        ctx.stroke()
        if al > 0.5:
            text(ctx, "$", 0, y + rowh / 2 + 5, 14, (110, 80, 20), al, "c", False, "cond")
    ctx.restore()


def bars(ctx, x0, n, w, slope, y0, grow, lit=True, fall=None, t=0.0):
    """cash staircase: green bars with a coin on top. grow: 0..1 how many bars exist. fall(i)->(dy, rot, alpha)"""
    for i in range(n):
        k = clamp(grow * n - i)
        if k <= 0:
            continue
        h = slope * w * (i + 1)
        x = x0 + i * w
        dy = 0.0
        rot = 0.0
        al = 1.0
        if fall:
            dy, rot, al = fall(i)
        if al <= 0.02:
            continue
        ctx.save()
        ctx.translate(x + w / 2, y0 - h / 2 + dy)
        ctx.rotate(rot)
        hh = h * (0.4 + 0.6 * ease_out_cubic(k))
        ctx.translate(0, (h - hh) / 2)
        cash_col(ctx, w, -hh / 2, (hh / 2 + 1200) if not fall else (hh / 2 + 60), al)
        ctx.set_source_rgba(0.9, 1.0, 0.8, 0.55 * al)
        ctx.rectangle(-w / 2, -hh / 2 - 1, w, 2.5)
        ctx.fill()
        ctx.restore()


def boulder_cracks(ctx, cx_, cy_, r, n, seed):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for j in range(n):
        ang = math.pi * (0.62 + 0.28 * (j % 4) / 3.0 + 0.1 * hn(seed + j))
        sx, sy = cx_ - r * 0.92 * math.cos(ang - math.pi * 0.5 + 0.2), cy_ - r * 0.1 + r * (hn(seed + j * 3) - 0.5) * 0.9
        ctx.set_source_rgba(0.02, 0.02, 0.05, 0.95)
        ctx.set_line_width(3.4 - 0.35 * (j % 3))
        x, y = sx, sy
        ctx.move_to(x, y)
        a = 0.0 + 0.9 * (hn(seed + j * 7) - 0.5)
        for s in range(7):
            x += math.cos(a) * r * 0.16
            y += math.sin(a) * r * 0.16 + (hn(seed + j * 11 + s) - 0.5) * 12
            a += (hn(seed + j * 17 + s) - 0.5) * 1.1
            ctx.line_to(x, y)
        ctx.stroke()


def boulder(ctx, t, cx_, gy, hits, shatter, seed, col_edge):
    r = 98.0
    if t >= shatter:
        u = t - shatter
        for i in range(16):
            ang = -math.pi * (0.08 + 0.84 * hn(seed + i))
            sp = 220 + 330 * hn(seed + i + 9)
            px = cx_ + math.cos(ang) * sp * u * (1 if i % 5 else 0.6) + (hn(seed + i + 3) - 0.5) * 60
            py = gy - r + math.sin(ang) * sp * u + 640 * u * u
            if py > gy + 200 or u > 1.6:
                continue
            s_ = 12 + 26 * hn(seed + i + 5)
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(u * 7 * (hn(seed + i) - 0.5) * 2)
            ctx.move_to(-s_, -s_ * 0.5)
            ctx.line_to(s_ * 0.2, -s_)
            ctx.line_to(s_, s_ * 0.3)
            ctx.line_to(-s_ * 0.3, s_ * 0.8)
            ctx.close_path()
            ctx.set_source_rgb(0.32, 0.34, 0.44)
            ctx.fill_preserve()
            ctx.set_source_rgb(0.04, 0.04, 0.08)
            ctx.set_line_width(2.4)
            ctx.stroke()
            ctx.restore()
        a = max(0.0, 1.0 - u / 1.2)
        for i in range(10):
            ctx.set_source_rgba(0.55, 0.55, 0.65, 0.35 * a)
            ctx.arc(cx_ + (hn(seed + i + 40) - 0.5) * 260 * (0.4 + u), gy - 30 - 120 * u * hn(seed + i), 28 + 80 * u, 0, 2 * math.pi)
            ctx.fill()
        return
    nh = sum(1 for h in hits if t >= h)
    shake = 0.0
    for h in hits:
        if 0 <= t - h < 0.18:
            shake = 5.0 * (1 - (t - h) / 0.18) * (1 if int(t * 90) % 2 else -1)
    ctx.save()
    ctx.translate(shake, 0)
    g = cairo.RadialGradient(cx_ - 34, gy - r - 36, 8, cx_, gy - r, r * 1.05)
    g.add_color_stop_rgb(0, 0.46, 0.49, 0.62)
    g.add_color_stop_rgb(0.7, 0.20, 0.22, 0.32)
    g.add_color_stop_rgb(1, 0.07, 0.08, 0.14)
    ctx.arc(cx_, gy - r, r, 0, 2 * math.pi)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.02, 0.02, 0.05)
    ctx.set_line_width(3)
    ctx.stroke()
    for i in range(9):                                                         # craters
        ctx.set_source_rgba(0.04, 0.05, 0.1, 0.35)
        ctx.arc(cx_ + (hn(seed + i) - 0.5) * 120, gy - r + (hn(seed + i + 20) - 0.5) * 120, 8 + 10 * hn(seed + i + 7), 0, 2 * math.pi)
        ctx.fill()
    if nh:
        boulder_cracks(ctx, cx_, gy - r, r, nh * 2 + 1, seed)
    ctx.restore()
    for h in hits:
        if 0 <= t - h < 0.35:
            u = (t - h) / 0.35
            px, py = cx_ - r + 6, gy - 78
            radial(ctx, (px, py), 90 * (1 - u) + 20, (255, 236, 190), 0.8 * (1 - u))
            for i in range(10):
                ang = math.pi * (0.7 + 0.9 * hn(seed + i + int(h * 10)))
                sp = 120 + 240 * hn(seed + i + 3)
                ctx.set_source_rgba(1.0, 0.82, 0.4, 1 - u)
                ctx.arc(px + math.cos(ang) * sp * u, py + math.sin(ang) * sp * u + 260 * u * u, 2.4, 0, 2 * math.pi)
                ctx.fill()


def crate(ctx, x, y, rot, s=70.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.rectangle(-s / 2, -s / 2, s, s)
    ctx.set_source_rgb(0.2, 0.22, 0.3)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.03, 0.03, 0.07)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.set_source_rgb(1.0, 0.28, 0.22)
    ctx.set_line_width(5)
    ctx.rectangle(-s / 2 + 4, -s / 2 + 4, s - 8, s - 8)
    ctx.stroke()
    ctx.move_to(-s / 2 + 4, -s / 2 + 4)
    ctx.line_to(s / 2 - 4, s / 2 - 4)
    ctx.stroke()
    ctx.restore()


CR1 = (2140.0, 13.2, 14.9)       # swinging crate over the duck spot: (x, in, out)
CR2_X, CR2_T = 2275.0, 16.0      # the second crate drops onto the stairs


def crates(ctx, t):
    # crate 1 swings across the stair on a chain
    ax, ay = 2090.0, gH(2140.0) - 520.0
    if 13.0 <= t < 15.4:
        ph = (t - 13.0)
        ang = 0.95 * math.cos(ph * 2.6) * math.exp(-0.0 * ph) - 0.1
        L = 330.0
        cx_, cy_ = ax + 160 + math.sin(ang) * L - 80, ay + math.cos(ang) * L - 80
        ctx.set_source_rgba(0.5, 0.55, 0.65, 0.9)
        ctx.set_line_width(3)
        ctx.move_to(ax + 80, ay)
        ctx.line_to(cx_, cy_ - 36)
        ctx.stroke()
        crate(ctx, cx_, cy_, ang * 0.6)
    # crate 2: falls
    if CR2_T - 0.7 <= t < CR2_T + 2.0:
        gy = gHf(CR2_X) - 35
        if t < CR2_T:
            u = (t - (CR2_T - 0.7)) / 0.7
            cy_ = lerp(gy - 900, gy, u * u)
            ctx.set_source_rgba(1, 0.3, 0.25, 0.5 * u)
            ctx.rectangle(CR2_X - 40, gy - 900, 80, 900 + 20)
            ctx.fill()
            crate(ctx, CR2_X, cy_, 0.0)
        else:
            u = t - CR2_T
            crate(ctx, CR2_X + 40 * (1 - math.exp(-u * 4)), gy + 4 * math.exp(-u * 8), 0.5 * (1 - math.exp(-u * 4)))
            if u < 0.5:
                radial(ctx, (CR2_X, gy + 30), 110, (255, 210, 160), 0.7 * (1 - u / 0.5))
                for i in range(12):
                    ang = math.pi * (0.1 + 0.8 * hn(i + 70))
                    ctx.set_source_rgba(1.0, 0.8, 0.4, 1 - u / 0.5)
                    ctx.arc(CR2_X + math.cos(ang) * 200 * u * (1 if i % 2 else -1), gy + 30 - math.sin(ang) * 220 * u + 400 * u * u, 2.6, 0, 2 * math.pi)
                    ctx.fill()


def vip_door(ctx, x, y, col_, label, open_k=0.0, glow=0.0):
    w, h = 72.0, 150.0
    ctx.save()
    ctx.translate(x, y)
    radial(ctx, (0, -h / 2), 150, col_, 0.20 + 0.2 * glow)
    ea.rrect(ctx, -w / 2, -h, w, h, 5)
    ctx.set_source_rgb(0.05, 0.06, 0.1)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(col_, 0.95))
    ctx.set_line_width(5)
    ctx.stroke()
    if open_k > 0:
        ctx.set_source_rgba(*rgb(col_, 0.35 * open_k))
        ctx.rectangle(-w / 2 + 6, -h + 6, (w - 12) * (1 - 0.6 * open_k), h - 6)
        ctx.fill()
    else:
        ctx.set_source_rgba(*rgb(col_, 0.25))
        ctx.rectangle(-w / 2 + 6, -h + 6, w - 12, h - 6)
        ctx.fill()
    text(ctx, label, 0, -h + 46, 34, col_, 1.0, "c", False, "cond", 3.0)
    ctx.restore()


def lift_cab(ctx, t):
    """glass VIP lift in MONEY's lane"""
    x = 2090.0
    ytop = -906.0
    yb = lerp(-906.0, -1116.0, ease_in_out_sine(prog(t, 14.4, 16.2)))
    ctx.set_source_rgba(0.5, 0.6, 0.8, 0.28)
    ctx.set_line_width(5)
    ctx.move_to(x - 44, -1116 - 380)
    ctx.line_to(x - 44, -906)
    ctx.move_to(x + 44, -1116 - 380)
    ctx.line_to(x + 44, -906)
    ctx.stroke()
    return yb


def lift_cab_front(ctx, t, yb):
    x = 2090.0
    ctx.save()
    ctx.translate(x, yb)
    ctx.rectangle(-48, -178, 96, 180)
    ctx.set_source_rgba(0.55, 0.78, 0.95, 0.12)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(GOLD, 0.95))
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.12)
    ctx.move_to(-32, -170)
    ctx.line_to(-10, -170)
    ctx.line_to(-34, -80)
    ctx.close_path()
    ctx.fill()
    text(ctx, "VIP", 0, -190, 26, GOLD, 1.0, "c", False, "cond", 3.0)
    ctx.restore()


def escalator(ctx, t, up):
    x0, x1 = 540.0, 1260.0
    y0 = gM(540.0)
    y1 = gM(1260.0)
    # moving treads: gold ticks sliding along the slope
    L = x1 - x0
    for i in range(0, int(L / 36)):
        u = ((i * 36 + (t * 130.0) % 36.0) / L)
        if u > 1:
            continue
        xx, yy = lerp(x0, x1, u), lerp(y0, y1, u)
        ctx.set_source_rgba(*rgb(GOLD, 0.9))
        ctx.rectangle(xx - 14, yy - 1, 28, 4)
        ctx.fill()
    for i in range(0, int(L / 60)):
        xx = x0 + i * 60.0
        yy = gM(xx)
        ctx.set_source_rgba(*rgb(GOLD, 0.95))
        ctx.arc(xx, yy + 14, 3.6, 0, 2 * math.pi)
        ctx.fill()
        radial(ctx, (xx, yy + 14), 28, GOLD, 0.24)
    rail(ctx, x0, y0, x1, y1, GOLD, 92.0, 0.7)


def wall(ctx, t):
    x0 = WALL_X
    top = TOP_Y
    ctx.save()
    ctx.rectangle(x0, top - 20, 900, 3200)
    g = cairo.LinearGradient(x0, 0, x0 + 300, 0)
    g.add_color_stop_rgb(0, 0.17, 0.19, 0.27)
    g.add_color_stop_rgb(1, 0.08, 0.09, 0.15)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.clip()
    ctx.set_source_rgba(0, 0, 0, 0.4)
    ctx.set_line_width(2)
    for yy in range(int(top) // 56 * 56, 400, 56):
        ctx.move_to(x0, yy)
        ctx.line_to(x0 + 900, yy)
    ctx.stroke()
    ctx.restore()
    for yy in range(int(top) + 60, -560, 74):                                    # studs / rivets (the hand-holds)
        ctx.set_source_rgba(0.75, 0.85, 1.0, 0.55)
        ctx.arc(x0 + 20, yy, 5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.6)
        ctx.arc(x0 + 21, yy + 1.5, 5, 0, math.pi)
        ctx.stroke()
    ctx.set_source_rgba(*rgb(MINT, 0.9))
    ctx.set_line_width(5)
    ctx.move_to(x0, top)
    ctx.line_to(x0 + 900, top)
    ctx.stroke()
    ctx.set_source_rgba(*rgb(MINT, 0.5))
    ctx.set_line_width(3)
    ctx.move_to(x0, top)
    ctx.line_to(x0, -520)
    ctx.stroke()


def bill(ctx, x, y, rot, a=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.rectangle(-17, -8, 34, 16)
    ctx.set_source_rgba(0.38, 0.8, 0.46, a)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.05, 0.2, 0.1, a)
    ctx.set_line_width(1.6)
    ctx.stroke()
    ctx.arc(0, 0, 4, 0, 2 * math.pi)
    ctx.stroke()
    ctx.restore()


def money_fx(ctx, t):
    # workers' cash and MONEY's throws around the boulder fight
    if 7.6 <= t < 10.6:
        for i in range(14):
            per = 0.55
            u = ((t - 7.6 + i * 0.15) % per) / per
            ang = -math.pi * (0.2 + 0.5 * hn(i))
            bx = 1330 + 20 * hn(i + 3)
            by = gM(1330) - 100
            bill(ctx, bx + math.cos(ang) * 260 * u, by + math.sin(ang) * 220 * u + 320 * u * u, u * 9 + i, 1 - u * 0.6)
    # the cash burst when the tower collapses
    if T_COLLAPSE <= t < 29.0:
        u0 = t - T_COLLAPSE
        for i in range(46):
            if u0 < 0.15 * (i % 8):
                continue
            ang = math.pi * (0.1 + 0.8 * hn(i + 100))
            sp = 120 + 380 * hn(i + 130)
            u = (u0 - 0.15 * (i % 8))
            bx = BAR_X0 + 40 + 400 * hn(i + 150)
            by = -1116 - 300 - 200 * hn(i + 160)
            xx = bx + math.cos(ang) * sp * u * 0.7 * (1 if i % 2 else -1)
            yy = by + (-math.sin(ang) * sp * u * 0.5) + 260 * u * u * 0.5 + 40 * u
            yy = min(yy, -1116 + 14)
            if yy > -1116 + 12 and u > 1.2:
                pass
            bill(ctx, xx, yy, u * 5 + i, clamp(1.0 - (u0 - 3.0) / 2.5))


def tower_state(t):
    """falling bars of MONEY's tower: top bar first"""
    def f(i):
        t0 = T_COLLAPSE + (BAR_N - 1 - i) * 0.07
        if t < T_COLLAPSE - 0.8:
            return 0.0, 0.0, 1.0
        if t < t0:
            return 0.0 + 2.0 * math.sin(t * 60) * clamp((t - (T_COLLAPSE - 0.8)) / 0.8), 0.0, 1.0
        u = t - t0
        return 360 * u * u + 20 * u, 0.7 * u * (1 if i % 2 else -1), max(0.0, 1.0 - u / 0.9)
    return f


def lightning(t):
    a = 0.0
    for tt in (21.3, 23.4, 26.3):
        d = t - tt
        if 0 <= d < 0.35:
            a = max(a, (1 - d / 0.35) * (0.85 if int(d * 40) % 2 == 0 else 0.4))
    return a


def rain(ctx, t, a):
    if a <= 0.01:
        return
    ctx.set_line_width(2.2)
    for i in range(260):
        x = (hn(i) * W + t * -240) % (W + 200) - 100
        y = ((hn(i + 50) * H) + t * 1700 * (0.7 + 0.5 * hn(i + 9))) % (H + 200) - 100
        ctx.set_source_rgba(0.75, 0.85, 1.0, 0.30 * a * (0.5 + hn(i + 3)))
        ctx.move_to(x, y)
        ctx.line_to(x - 12, y + 52)
        ctx.stroke()


def sunrise_rays(ctx, t, cx, cy):
    a = smoothstep(prog(t, 29.8, 31.8))
    if a <= 0:
        return
    for i in range(6):
        x = cx - 520 + i * 200 + 40 * math.sin(i * 2.1)
        g = cairo.LinearGradient(x, cy - 1300, x + 150, cy + 300)
        g.add_color_stop_rgba(0, 1.0, 0.86, 0.62, 0.0)
        g.add_color_stop_rgba(0.5, 1.0, 0.86, 0.62, 0.20 * a)
        g.add_color_stop_rgba(1, 1.0, 0.86, 0.62, 0.0)
        ctx.set_source(g)
        ctx.move_to(x, cy - 1300)
        ctx.line_to(x + 70, cy - 1300)
        ctx.line_to(x + 250, cy + 300)
        ctx.line_to(x + 120, cy + 300)
        ctx.close_path()
        ctx.fill()


# --------------------------------------------------------------------------------------------------------------- camera
def cam_raw(t):
    hx, hy = hw_xy(t)
    mx, my = mo_xy(t)
    cx = (hx + mx) / 2.0 + (150.0 if t < 19.0 else 20.0)
    cy = (hy * 0.6 + my * 0.4) - 190.0
    z = 1.62
    if t > 29.0:
        k = smoothstep(prog(t, 29.5, 33.5))
        cy = lerp(cy, hy - 260.0, 0.6 + 0.4 * k)
        z = lerp(1.62, 1.3, k)
        cx = lerp(cx, (hx + mx) / 2.0 + 60.0, k)
    return cx, cy, z


def cam_of(t):
    xs = [cam_raw(max(0.0, t - 0.08 * i)) for i in range(7)]
    return tuple(sum(v[j] for v in xs) / len(xs) for j in range(3))


def shake(t):
    s = 0.0
    for tt, a in ((1.55, 14.0), (10.35, 16.0), (16.0, 12.0), (T_LAND, 18.0), (T_COLLAPSE + 0.4, 9.0)):
        d = t - tt
        if 0 <= d < 0.45:
            s = max(s, a * (1 - d / 0.45))
    return s * math.sin(t * 90.0), s * math.cos(t * 77.0) * 0.8


# --------------------------------------------------------------------------------------------------------------- frame
def label(ctx, p, name, col_, a=1.0):
    N, up, fw, head = head_xy(p)
    x, y = head[0], head[1] - 52
    w = text_w(ctx, name, 24, "cond", 3.0) + 22
    ctx.save()
    ea.rrect(ctx, x - w / 2, y - 21, w, 30, 15)
    ctx.set_source_rgba(0.03, 0.04, 0.08, 0.72 * a)
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(col_, 0.95 * a))
    ctx.set_line_width(2)
    ctx.stroke()
    text(ctx, name, x, y + 1, 24, col_, a, "c", False, "cond", 3.0)
    ctx.restore()


def draw_world(ctx, t, cx, cy, z):
    sky_bg(ctx, cx, cy, z, t)
    wx0, wx1 = cx - W / 2 / z - 80, cx + W / 2 / z + 80
    # MONEY lane (upper): the cash stairs, escalator, platforms
    xa, xb = max(wx0, -500.0), min(wx1, 2090.0 - 60)
    if xb > xa:
        lane(ctx, lambda x: gMf(x, t), xa, xb, GOLD, 760.0)
    xa, xb = max(wx0, 2120.0), min(wx1, 3600.0)
    if xb > xa:
        lane(ctx, lambda x: gMf(x, t) if x < BAR_X0 else -1116.0, xa, xb, GOLD, 760.0)
    # HARD WORK lane (lower)
    xa, xb = max(wx0, -500.0), min(wx1, WALL_X)
    if xb > xa:
        lane(ctx, gHf, xa, xb, MINT, 1200.0)
    wall(ctx, t)
    # tread lights
    for x0, x1, tw, sl in HW_ST:
        stair_dots(ctx, x0, x1, tw, sl, gH(x0), RED, t)
    escalator(ctx, t, True)
    rail(ctx, 540.0, gH(540.0), 1260.0, gH(1260.0), MINT, 70.0, 0.35)
    # beat 1 props
    piston(ctx, t)
    # cash bars at the start
    grow = smoothstep(prog(t, 1.15, 2.0))
    if grow > 0:
        n = 6
        for i in range(n):
            k = clamp(grow * n - i)
            if k <= 0:
                continue
            h = 110.0 * (i + 1) / n
            x = 230.0 + i * 20.0
            yb = gH(x) - LANE
            hh = h * ease_out_cubic(k)
            ctx.save()
            ctx.translate(x + 10, 0)
            cash_col(ctx, 20.0, yb - h * ease_out_cubic(k), yb + 120, 1.0, 20.0)
            ctx.restore()
    boulder(ctx, t, 1510.0, gH(1510.0), HW_HITS, HW_SHATTER, 3, MINT)
    boulder(ctx, t, 1510.0, gM(1510.0, t), MO_HITS, MO_HITS[3], 11, GOLD)
    crates(ctx, t)
    # doors
    vip_door(ctx, 2560.0, gH(2560.0), RED, "VIP", 0.0)
    vip_door(ctx, 2350.0, gM(2350.0, t), GOLD, "VIP", smoothstep(prog(t, 16.8, 17.6)), 1.0)
    vip_door(ctx, 2760.0, -1116.0, GOLD, "VIP", smoothstep(prog(t, 18.0, 18.8)), 1.0)
    yb = lift_cab(ctx, t)
    # the tower of cash
    if t < T_COLLAPSE + 1.4:
        fall = tower_state(t)
        bars(ctx, BAR_X0, BAR_N, BAR_W, BAR_S, -1116.0, 1.0, fall=fall, t=t)
    return yb


def render_frame(t):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, z = cam_of(t)
    sx, sy = shake(t)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    yb = draw_world(ctx, t, cx, cy, z)
    # characters
    mo, mheld = mo_pose(t)
    hw, hheld = hw_pose(t)
    ctx.save()
    draw_mo(ctx, mo, mheld, mo_expr(t), t)
    ctx.restore()
    if 7.0 <= t < 12.5:
        for i in range(2):
            wp = worker_pose(t, i)
            draw_worker(ctx, wp, t, i)
    draw_hw(ctx, hw, hheld, hw_expr(t), t)
    lift_cab_front(ctx, t, yb)
    # case on the floor after the fall
    if t >= T_FALL + 0.5:
        ctx.save()
        mx, my = mo_xy(t)
        ctx.translate(mx - 70, -1116 - 14)
        briefcase(ctx, dict(hN=(0, -14)))
        ctx.restore()
    money_fx(ctx, t)
    # labels
    label(ctx, hw, "HARD WORK", MINT)
    label(ctx, mo, "MONEY", GOLD)
    sunrise_rays(ctx, t, cx, cy)
    ctx.restore()
    rain(ctx, t, smoothstep(prog(t, 19.0, 21.0)) * (1.0 - smoothstep(prog(t, 30.0, 32.0))))
    la = lightning(t)
    if la > 0:
        ctx.set_source_rgba(0.82, 0.9, 1.0, 0.45 * la)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.28, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    hud(c2, t)
    # hook
    a = smoothstep((t - 0.15) / 0.3) * (1.0 - smoothstep((t - 2.6) / 0.4))
    if a > 0.01:
        text(c2, "SAME TOWER.", W / 2, 190, 80, CREAM, a, "c", True, "cond", 4.0)
        text(c2, "TWO WAYS UP.", W / 2, 276, 80, GOLD, a, "c", True, "cond", 4.0)
    if t > 31.6:
        k1 = ease_out_cubic(prog(t, 31.6, 32.2))
        k2 = ease_out_cubic(prog(t, 32.2, 32.8))
        old_lines(c2, "CASH CLIMBS FAST.", "SWEAT CLIMBS HIGHER.", k1, k2)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4) * min(1.0, t / 0.2 + 0.2)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


def hud(c2, t):
    """altitude gauge on the right edge: two dots climbing the same line (gold MONEY, mint HARD WORK)"""
    x, y0, y1 = 1018.0, 360.0, 1560.0
    a = smoothstep(prog(t, 0.4, 1.0))
    c2.set_source_rgba(1, 1, 1, 0.22 * a)
    c2.set_line_width(3)
    c2.move_to(x, y0)
    c2.line_to(x, y1)
    c2.stroke()
    for k in range(0, 7):
        yy = lerp(y1, y0, k / 6.0)
        c2.set_line_width(2)
        c2.move_to(x - 7, yy)
        c2.line_to(x + 7, yy)
        c2.stroke()
    text(c2, "TOP", x, y0 - 22, 28, CREAM, 0.75 * a, "c", False, "cond", 3.0)
    top_m = 1380.0 / 10.0
    for who, col_, (px, py) in (("M", GOLD, mo_xy(t)), ("H", MINT, hw_xy(t))):
        h = clamp(-py / 1500.0)
        yy = lerp(y1, y0, h)
        c2.set_source_rgba(*rgb(col_, a))
        c2.arc(x, yy, 14, 0, 2 * math.pi)
        c2.fill()
        radial(c2, (x, yy), 36, col_, 0.35 * a)
        m = int(-py / 10.0)
        text(c2, f"{max(m, 0)} m", x - 22, yy + 9, 30, col_, a, "r", False, "cond", 1.0)


# --------------------------------------------------------------------------------------------------------------- jobs
def part_path(i):
    return os.path.join(HERE, PARTS, f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, PARTS), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.6, 2.2, 3.6, 5.2, 6.6, 8.0, 9.4, 10.6, 12.0, 14.0, 15.2, 16.4, 18.0, 20.0, 22.0, 24.0, 25.2, 26.5, 28.0, 30.5, 32.5, 33.8]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, QA, f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, QA, "contact_sheet.png"), sheet)
        print(f"{QA}/contact_sheet.png")
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, PARTS, "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
