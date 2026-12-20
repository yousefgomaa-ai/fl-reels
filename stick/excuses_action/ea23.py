#!/usr/bin/env python3
"""BURN SLOW - a split screen, one world. Left: 2026, a candle-person burned almost to nothing. Right: 2027, a candle-person at full energy.
2026 drags himself to the divider, stands up one last time and lights 2027's wick with his last flame, then melts into a heap. 2027 sprints through the year
(the months tick down the divider) and melts fast; at JUN he stops, cups his flame and lets it burn small and steady.
22 s, 60 fps, 1080x1920, silent.

  python3 ea23.py stills [t ...]  |  python3 ea23.py render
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
from ea import (W, H, FPS, HERE, CREAM, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post
from ea4 import flat_gait, blend_pose, pw_keys, sit_pose
from ea20 import face

DUR = 22.0
NF = int(DUR * FPS)
OUT_NAME = "burnslow_60fps.mp4"
QA = "qa23"
PARTS = "parts23"

Z0, CY0 = 5.0, -105.0
AXN = 62.0                                              # 2027 stands here (treadmill)
T_NOTICE, T_LIGHT, T_RUN, T_TIRED, T_STOP, T_CUP, T_CALM = 5.3, 6.5, 7.7, 15.0, 15.9, 17.4, 19.0
T_END_TXT = 19.2
GOLD = (255, 214, 110)
WAX_NEW = (252, 244, 214)
WAX_OLD = (176, 162, 138)
SL = 86.0


# ----------------------------------------------------------------------------------------------------------- time maps
VK = [(0.0, 210.0), (5.0, 210.0), (5.5, 0.0), (7.7, 0.0), (8.3, 330.0), (14.0, 430.0), (15.0, 220.0), (15.8, 0.0), (40.0, 0.0)]


def run_v(t):
    return pw_keys(VK, t)


def run_x(t):
    x = 0.0
    for (t0, v0), (t1, v1) in zip(VK[:-1], VK[1:]):
        if t <= t0:
            break
        tt = min(t, t1)
        v_end = v0 + (v1 - v0) * (tt - t0) / (t1 - t0)
        x += 0.5 * (v0 + v_end) * (tt - t0)
    return x


JUMPS = [9.1, 10.7, 12.3]
JD = 0.75


def melt_new(t):
    return (1.0 - 0.22 * smoothstep((t - 7.5) / 7.5)) if t < T_CUP else 0.78


def flip_new(t):
    f = 1.0
    if t < T_NOTICE:
        return 1.0
    if t < T_NOTICE + 0.6:
        return math.cos(math.pi * smoothstep((t - T_NOTICE) / 0.6))
    if t < 7.2:
        return -1.0
    if t < 7.7:
        return -math.cos(math.pi * smoothstep((t - 7.2) / 0.5))
    if t < 16.4:
        return 1.0
    if t < 16.9:
        return math.cos(math.pi * smoothstep((t - 16.4) / 0.5))
    if t < 18.8:
        return -1.0
    if t < 19.3:
        return -math.cos(math.pi * smoothstep((t - 18.8) / 0.5))
    return 1.0


def hip_hang(p, amt=0.0):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
    p["arms"] = "given"
    p["hN"], p["hF"] = (sh[0] + 6, sh[1] + 50 - amt), (sh[0] - 2, sh[1] + 52 - amt)
    return p


def shoulder(p):
    return (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)


def head_frame(p):
    lean, pel = p["lean"], p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    wick = (head[0] + up[0] * 12.0, head[1] + up[1] * 12.0)
    tip = (head[0] + up[0] * 13.0, head[1] + up[1] * 13.0)
    return N, up, head, wick, tip


def shift(p, dx):
    for k in ("pelvis", "fL", "fR", "hN", "hF"):
        if k in p:
            p[k] = (p[k][0] + dx, p[k][1])
    return p


# ----------------------------------------------------------------------------------------------------------- 2027 (new)
def new_pose(t):
    """returns pose (world coords, facing right, pelvis x = AXN), expression"""
    v = run_v(t)
    X = 20.0 + run_x(t)
    s = (X + 4000.0) / SL - 0.5
    lean_r = 0.10 + 0.0007 * v
    g = flat_gait(-4000.0, 0.0, s, SL, t, hip=68.0 + 3.0 * (1 - clamp(v / 400.0)), lift=18.0, lean=lean_r)
    g = shift(g, AXN - g["pelvis"][0])
    sw = g["swing"]
    g["arms"] = "swing"
    stand = stand_pose(AXN, 0.0, 0.04, "hang", math.sin(t * 5.0))
    k = clamp(v / 90.0)
    expr = "happy"
    if t < T_RUN:
        p = blend_pose(stand, g, k) if t < T_NOTICE else stand_pose(AXN, 0.0, 0.0, "hang", math.sin(t * 6.0))
        if T_NOTICE <= t < T_RUN:
            lean = 0.25 * smoothstep((t - T_NOTICE - 0.3) / 0.4) * (1.0 - smoothstep((t - 7.0) / 0.4))
            p = stand_pose(AXN, 0.0, lean, "hang", math.sin(t * 6.0))
            expr = "shocked" if t < T_LIGHT + 0.4 else "happy"
        return p, expr
    if t < T_TIRED + 0.3:
        p = blend_pose(stand, g, k)
        for tj in JUMPS:
            u = (t - tj) / JD
            if 0.0 <= u <= 1.0:
                H_ = 58.0 * math.sin(math.pi * u)
                p = dict(g)
                p["pelvis"] = (AXN, g["pelvis"][1] - H_)
                p["fL"] = (AXN - 14.0, -3.0 - 0.9 * H_)
                p["fR"] = (AXN + 16.0, -3.0 - 0.7 * H_)
                p["plL"] = p["plR"] = False
                p["arms"] = "jump"
        expr = "laugh" if 9.0 < t < 10.0 else "determined"
        return p, expr
    if t < T_STOP:
        k2 = smoothstep((t - T_TIRED) / 0.9)
        tired = stand_pose(AXN, 0.0, 0.8, "given", math.sin(t * 14.0))
        tired["pelvis"] = (AXN, -58.0)
        tired["fL"], tired["fR"] = (AXN - 16.0, -3.0), (AXN + 14.0, -3.0)
        tired["hN"], tired["hF"] = (AXN + 38.0, -34.0), (AXN + 30.0, -38.0)
        return blend_pose(blend_pose(stand, g, k), tired, k2), "worried"
    if t < T_CUP:
        k2 = smoothstep((t - T_STOP) / 0.5)
        up_ = smoothstep((t - 16.2) / 0.6)
        tired = stand_pose(AXN, 0.0, 0.8, "given", math.sin(t * 14.0 - 6.0 * up_))
        tired["pelvis"] = (AXN, -58.0)
        tired["hN"], tired["hF"] = (AXN + 38.0, -34.0), (AXN + 30.0, -38.0)
        tired["fL"], tired["fR"] = (AXN - 16.0, -3.0), (AXN + 14.0, -3.0)
        st = stand_pose(AXN, 0.0, 0.30, "hang", math.sin(t * 5.0))
        return blend_pose(tired, st, up_), ("worried" if t < 16.4 else "sad")
    # cups the flame, then stands calm
    cup = smoothstep((t - T_CUP) / 0.5) * (1.0 - smoothstep((t - 18.6) / 0.6))
    lean = lerp(0.30, 0.10, smoothstep((t - T_CUP) / 0.6))
    p = stand_pose(AXN, 0.0, lean if t < 18.8 else lerp(lean, 0.0, smoothstep((t - 18.8) / 0.5)), "given", math.sin(t * 4.0))
    sh = shoulder(p)
    tip = head_frame(p)[4]
    hang_n, hang_f = (sh[0] + 6, sh[1] + 50), (sh[0] - 2, sh[1] + 52)
    p["hN"] = (lerp(hang_n[0], tip[0] + 9.0, cup), lerp(hang_n[1], tip[1] + 12.0, cup))
    p["hF"] = (lerp(hang_f[0], tip[0] - 9.0, cup), lerp(hang_f[1], tip[1] + 14.0, cup))
    return p, ("determined" if t < 18.6 else "happy")


def flame_new(t):
    if t < T_LIGHT:
        return 0.0
    k = smoothstep((t - T_LIGHT) / 0.7)
    if t < T_TIRED:
        return 1.25 * k
    if t < T_CUP + 0.4:
        return lerp(1.25, 1.55, smoothstep((t - T_TIRED) / 0.6))
    return lerp(1.55, 0.52, smoothstep((t - (T_CUP + 0.4)) / 1.0))


def burn_new(t):
    return 0.62 * smoothstep((t - 7.2) / 8.0) if t < T_CUP else 0.62


def drips_new(t):
    if t < T_LIGHT + 0.6:
        return 0.0
    a = smoothstep((t - 7.5) / 7.0)
    if t > T_CUP + 0.6:
        a = a * (1.0 - 0.35 * smoothstep((t - T_CUP - 0.6) / 0.6))
    return a


def puddle_new(t):
    return 14.0 + 36.0 * smoothstep((t - 7.5) / 7.5) * (1.0 if t < T_CUP else 1.0)


# ----------------------------------------------------------------------------------------------------------- 2026 (old)
OLD_X = [(0.0, -80.0), (2.0, -80.0), (5.3, -46.0), (5.9, -20.0), (30.0, -20.0)]


def old_pose(t):
    """returns pose, expression, anchor x"""
    if t < 5.3:
        x = pw_keys(OLD_X, t)
        s = (x + 4000.0) / 26.0 - 0.5
        p = flat_gait(-4000.0, 0.0, s, 26.0, t, hip=52.0, lift=4.0, lean=0.6 + 0.02 * math.sin(t * 3.0), ysw=None)
        p["arms"] = "hang"
        p["slump"] = 0.4
        k = clamp((t - 2.0) / 0.3)
        p = blend_pose(stand_pose(-80.0, 0.0, 0.6, "hang", math.sin(t * 6.0), slump=0.4), p, k) if t < 2.3 else p
        tr = 0.8 * math.sin(t * 23.0)
        p["pelvis"] = (p["pelvis"][0] + tr, p["pelvis"][1])
        return hip_hang(p), "sad"
    if t < 6.9:
        k = smoothstep((t - 5.3) / 0.7)
        x = pw_keys(OLD_X, t)
        hip = lerp(52.0, 72.0, k)
        p = stand_pose(x, 0.0, lerp(0.6, 0.45, k), "given", math.sin(t * 8.0))
        p["pelvis"] = (x, -hip)
        p["fL"], p["fR"] = (x - 10.0, -3.0), (x + 14.0, -3.0)
        hip_hang(p, 0.0)
        return p, "determined"
    k = smoothstep((t - 6.9) / 1.3)
    st = stand_pose(-20.0, 0.0, 0.45, "given", 0.0)
    st["pelvis"] = (-20.0, -72.0)
    st["fL"], st["fR"] = (-30.0, -3.0), (-6.0, -3.0)
    hip_hang(st, 0.0)
    heap = sit_pose(-24.0, -26.0, (-48.0, -3.0), (-14.0, -3.0), 1.0, math.sin(t * 2.0), 0.0)
    heap["lean"] = 1.05
    hip_hang(heap, 14.0)
    heap["hN"], heap["hF"] = (-2.0, -18.0), (-8.0, -14.0)
    return blend_pose(st, heap, k), ("sleep" if k > 0.6 else "sad")


def flame_old(t):
    if t < 6.5:
        return 0.50 + 0.04 * math.sin(t * 9.0)
    if t < 7.4:
        return 0.50 * (1.0 - smoothstep((t - 6.5) / 0.9))
    return 0.0


def melt_old(t):
    return 1.0 - 0.38 * smoothstep((t - 6.9) / 1.3)


# ----------------------------------------------------------------------------------------------------------- the candle person
def flame(ctx, x, y, size, t, tilt=0.0, seed=0.0, colr=(255, 150, 40)):
    if size <= 0.02:
        return
    fl = 1.0 + 0.10 * math.sin(t * 17.0 + seed) + 0.06 * math.sin(t * 29.0 + seed * 2.0)
    h = 46.0 * size * fl
    w = 15.0 * size
    radial(ctx, (x, y - h * 0.45), 120.0 * size, colr, 0.35)
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(tilt + 0.06 * math.sin(t * 13.0 + seed))
    for sc, c, a in ((1.0, (255, 130, 30), 0.95), (0.72, (255, 205, 80), 1.0), (0.38, (255, 250, 220), 1.0)):
        ctx.set_source_rgba(c[0] / 255, c[1] / 255, c[2] / 255, a)
        ctx.move_to(0, 0)
        ctx.curve_to(-w * sc * 1.2, -h * sc * 0.15, -w * sc * 0.7, -h * sc * 0.65, 0, -h * sc)
        ctx.curve_to(w * sc * 0.7, -h * sc * 0.65, w * sc * 1.2, -h * sc * 0.15, 0, 0)
        ctx.fill()
    ctx.restore()


SKIN_OK = (244, 240, 232)
SKIN_CHAR = (72, 64, 60)


def embers(ctx, p, t, amount, seed):
    """glowing cracks in the burnt skin along the torso and the arms"""
    if amount <= 0.02:
        return
    N = head_frame(p)[0]
    pel = p["pelvis"]
    hN = p.get("hN", (N[0] + 10.0, N[1] + 40.0))
    hF = p.get("hF", (N[0] - 4.0, N[1] + 42.0))
    segs = [(pel, N), (N, hN), (N, hF), (pel, p["fR"]), (pel, p["fL"])]
    for si, (a, b) in enumerate(segs):
        for i in range(3):
            u0 = 0.12 + 0.68 * hn(seed + si * 7 + i)
            ax_, ay_ = lerp(a[0], b[0], u0), lerp(a[1], b[1], u0)
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / d, dx / d
            L = 7.0 + 8.0 * hn(seed + si * 3 + i + 5)
            al = amount * (0.55 + 0.45 * math.sin(t * 5.0 + si * 2.0 + i))
            ctx.set_source_rgba(1.0, 0.45, 0.10, 0.9 * al)
            ctx.set_line_width(1.5)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(ax_, ay_)
            ctx.line_to(ax_ + dx / d * L * 0.5 + nx * 2.5, ay_ + dy / d * L * 0.5 + ny * 2.5)
            ctx.line_to(ax_ + dx / d * L - nx * 1.5, ay_ + dy / d * L - ny * 1.5)
            ctx.stroke()


def draw_person(ctx, p, who, t, ax, f, expr, fl, melt, burn, seed, pile, soot):
    """who 'old': charred, cracked, on fire.  who 'new': a healthy person whose head is on fire and who slowly chars. burn 0..1"""
    ctx.save()
    ctx.translate(ax, 0.0)
    ctx.scale(f if abs(f) > 0.02 else 0.02, 1.0)
    ctx.translate(-ax, 0.0)
    px = (p["fL"][0] + p["fR"][0]) / 2
    if pile > 0.5:                                                          # a pile of ash under the body
        ctx.save()
        ctx.translate(px, 0.0)
        ctx.scale(1.0, 0.16)
        ctx.set_source_rgba(0.28, 0.25, 0.24, 0.95)
        ctx.arc(0, 0, pile, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    skin = SKIN_CHAR if who == "old" else tuple(int(lerp(SKIN_OK[i], SKIN_CHAR[i], burn)) for i in range(3))
    pp = dict(p)
    pp["skin"] = skin
    pp["bulk"] = 0.95 if who == "old" else 1.08
    ea.draw_char(ctx, pp, "E", t)
    N, up, head, wick, tip = head_frame(p)
    # soot patches and the glowing cracks
    sootamt = 1.0 if who == "old" else burn
    for i in range(10):
        a = lerp(0.05, 0.95, hn(seed + i))
        x_ = p["pelvis"][0] + (N[0] - p["pelvis"][0]) * a + (hn(seed + i + 9) - 0.5) * 9
        y_ = p["pelvis"][1] + (N[1] - p["pelvis"][1]) * a
        ctx.set_source_rgba(0.05, 0.04, 0.04, 0.55 * sootamt)
        ctx.arc(x_, y_, 4.0 + 3.5 * hn(seed + i + 3), 0, 2 * math.pi)
        ctx.fill()
    embers(ctx, p, t, 1.0 if (who == "old" and t < 7.6) else (0.35 if who == "old" else burn * 1.2), seed)
    ea.disc(ctx, head, 14.6, skin, 1.0, 2.3)
    if sootamt > 0.05:                                                       # a scorched face
        ctx.set_source_rgba(0.04, 0.03, 0.03, 0.45 * sootamt)
        ctx.arc(head[0] + up[0] * 6.0, head[1] + up[1] * 6.0, 10.0, 0, 2 * math.pi)
        ctx.fill()
    face(ctx, p, expr, t, "E")
    # fire on the head (and on the shoulders of the old one)
    if fl > 0.02:
        flame(ctx, tip[0], tip[1] + 6.0, fl, t, tilt=0.0, seed=seed)
        flame(ctx, tip[0] - 9.0 * f * 0.0 - 8.0, tip[1] + 8.0, fl * 0.55, t + 0.3, tilt=-0.35, seed=seed + 2.0)
        flame(ctx, tip[0] + 8.0, tip[1] + 8.0, fl * 0.5, t + 0.7, tilt=0.35, seed=seed + 4.0)
    if who == "old" and t < 6.6:
        for k, (dx, dy, sz) in enumerate(((-6.0, 0.0, 0.34), (10.0, 10.0, 0.26))):
            flame(ctx, N[0] + dx, N[1] + dy, sz, t + k, tilt=0.0, seed=seed + 7 + k)
        for i in range(5):                                                   # smoke
            u = (t * 0.6 + i / 5.0) % 1.0
            ctx.set_source_rgba(0.55, 0.55, 0.58, 0.40 * (1 - u))
            ctx.arc(N[0] - 4.0 + 10.0 * math.sin(u * 5 + i), N[1] - 18.0 - 70.0 * u, 3.0 + 8.0 * u, 0, 2 * math.pi)
            ctx.fill()
    if who == "old" and t >= 7.4:                                            # a thin curl of smoke from the pile
        for i in range(4):
            u = (t * 0.5 + i / 4.0) % 1.0
            ctx.set_source_rgba(0.55, 0.55, 0.58, 0.32 * (1 - u))
            ctx.arc(N[0] + 6.0 * math.sin(u * 5 + i), N[1] - 4.0 - 50.0 * u, 3.0 + 6.0 * u, 0, 2 * math.pi)
            ctx.fill()
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- backgrounds
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def month_y(i):
    return -235.0 + 19.0 * i


def bg_left(ctx, t):
    ctx.save()
    ctx.rectangle(-300, -600, 300, 900)
    ctx.clip()
    g = cairo.LinearGradient(0, -400, 0, 100)
    g.add_color_stop_rgb(0, 0.14, 0.11, 0.16)
    g.add_color_stop_rgb(1, 0.34, 0.22, 0.20)
    ctx.set_source(g)
    ctx.rectangle(-300, -600, 300, 900)
    ctx.fill()
    ctx.set_source_rgb(0.11, 0.09, 0.10)                                  # floor
    ctx.rectangle(-300, 0, 300, 200)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.5)
    for i in range(14):
        ctx.arc(-110 + hn(i) * 110, 6 + 20 * hn(i + 30), 5 + 8 * hn(i + 50), 0, 2 * math.pi)
        ctx.fill()
    # a shelf with the stubs of the years before
    ctx.set_source_rgb(0.22, 0.16, 0.12)
    ctx.rectangle(-112, -196, 78, 4)
    ctx.fill()
    for i, yr in enumerate(("2023", "2024", "2025")):
        x = -100.0 + i * 24.0
        ctx.set_source_rgb(0.30, 0.27, 0.26)
        ctx.move_to(x - 9, -196)
        ctx.curve_to(x - 5, -206, x + 5, -206, x + 9, -196)
        ctx.close_path()
        ctx.fill()
        for k in range(3):
            u = (t * 0.4 + k / 3.0 + i * 0.2) % 1.0
            ctx.set_source_rgba(0.6, 0.6, 0.62, 0.35 * (1 - u))
            ctx.arc(x + 3.0 * math.sin(u * 5 + k), -204 - 20 * u, 2.0 + 3.0 * u, 0, 2 * math.pi)
            ctx.fill()
        text(ctx, yr, x, -184, 6.0, (140, 130, 118), 0.9, "c", False, "mono")
    # drifting ash
    for i in range(46):
        u = (t * (0.05 + 0.06 * hn(i)) + hn(i + 70)) % 1.0
        x = -110 + hn(i + 20) * 110 + 8.0 * math.sin(t * 0.8 + i)
        y = -300 + u * 330
        ctx.set_source_rgba(0.75, 0.72, 0.70, 0.45 * (1.0 - u * 0.5))
        ctx.arc(x, y, 0.9 + 1.4 * hn(i + 3), 0, 2 * math.pi)
        ctx.fill()
    # a smudge of vignette
    radial(ctx, (-48, -90), 150, (255, 140, 70), 0.30 * (1.0 - smoothstep((t - 6.8) / 1.2)))
    ctx.restore()


def bg_right(ctx, t):
    X = 20.0 + run_x(t)
    ctx.save()
    ctx.rectangle(0, -600, 300, 900)
    ctx.clip()
    g = cairo.LinearGradient(0, -400, 0, 0)
    g.add_color_stop_rgb(0, 0.26, 0.48, 0.86)
    g.add_color_stop_rgb(0.7, 0.96, 0.72, 0.46)
    g.add_color_stop_rgb(1, 0.98, 0.80, 0.55)
    ctx.set_source(g)
    ctx.rectangle(0, -600, 300, 900)
    ctx.fill()
    radial(ctx, (88, -210), 150, (255, 225, 150), 0.30)
    ctx.set_source_rgb(1.0, 0.96, 0.78)
    ctx.arc(88, -210, 20, 0, 2 * math.pi)
    ctx.fill()
    # hills + trees (parallax)
    for layer, (par, c, hmax, base) in enumerate(((0.05, (0.62, 0.78, 0.66), 50, -20), (0.14, (0.42, 0.66, 0.50), 34, -8))):
        ctx.set_source_rgb(*c)
        ctx.move_to(0, 0)
        for xx in range(0, 130, 6):
            wx = xx + X * par
            ctx.line_to(xx, base - hmax * (0.5 + 0.5 * math.sin(wx * 0.05 + layer * 1.7)) * (0.7 + 0.3 * math.sin(wx * 0.13)))
        ctx.line_to(130, 0)
        ctx.close_path()
        ctx.fill()
    # track
    ctx.set_source_rgb(0.90, 0.58, 0.34)
    ctx.rectangle(0, 0, 300, 200)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.75)
    ctx.set_line_width(2.4)
    off = (-X) % 40.0
    for k in range(-1, 5):
        ctx.move_to(k * 40.0 + off, 30)
        ctx.line_to(k * 40.0 + off + 22.0, 30)
        ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.set_line_width(2.4)
    ctx.move_to(0, 12)
    ctx.line_to(300, 12)
    ctx.stroke()
    # hurdles scroll with the run
    for tj in JUMPS:
        hx = AXN + (20.0 + run_x(tj + JD / 2) - X)
        if -30 < hx < 130:
            ctx.set_source_rgb(0.95, 0.95, 0.98)
            ctx.set_line_width(3.0)
            ctx.move_to(hx - 12, 0)
            ctx.line_to(hx - 12, -26)
            ctx.move_to(hx + 12, 0)
            ctx.line_to(hx + 12, -26)
            ctx.stroke()
            ctx.set_source_rgb(0.90, 0.20, 0.22)
            ctx.set_line_width(5.0)
            ctx.move_to(hx - 13, -24)
            ctx.line_to(hx + 13, -24)
            ctx.stroke()
    ctx.restore()


def divider(ctx, t):
    # the line itself
    g = cairo.LinearGradient(0, -330, 0, 80)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.0)
    g.add_color_stop_rgba(0.12, 0.98, 0.94, 0.84, 0.95)
    g.add_color_stop_rgba(0.9, 0.98, 0.94, 0.84, 0.95)
    g.add_color_stop_rgba(1, 1, 1, 1, 0.0)
    ctx.set_source(g)
    ctx.rectangle(-0.9, -330, 1.8, 410)
    ctx.fill()
    # the months ruler
    m27 = 0.0
    if t > T_RUN:
        m27 = 5.0 * smoothstep((t - 8.0) / (T_STOP - 8.0))
    for i, mn in enumerate(MONTHS):
        y = month_y(i)
        on_ = (abs(i - m27) < 0.5 and t > T_RUN - 0.2)
        ctx.set_source_rgba(0.98, 0.94, 0.84, 0.9)
        ctx.set_line_width(1.2)
        ctx.move_to(0, y)
        ctx.line_to(-5.5 if not on_ else -8.0, y)
        ctx.stroke()
        text(ctx, mn, -8.5, y + 2.2, 6.0, (255, 226, 140) if on_ else (225, 216, 196), 0.98 if on_ else 0.75, "r", False, "mono", 0.6)
    # 2026 marker (always at DEC), 2027 marker (moves)
    ya = month_y(11)
    radial(ctx, (-6, ya), 20, (255, 70, 40), 0.55 * (0.7 + 0.3 * math.sin(t * 4.0)))
    ctx.set_source_rgb(0.95, 0.25, 0.18)
    ctx.arc(-6, ya, 3.2, 0, 2 * math.pi)
    ctx.fill()
    if t > T_RUN - 0.4:
        yb = lerp(month_y(0), month_y(5), m27 / 5.0)
        radial(ctx, (-6, yb), 20, (255, 214, 110), 0.6)
        ctx.set_source_rgb(1.0, 0.84, 0.35)
        ctx.arc(-6, yb, 3.2, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.84, 0.35, 0.35)
        ctx.set_line_width(1.6)
        ctx.move_to(-6, month_y(0))
        ctx.line_to(-6, yb)
        ctx.stroke()


# ----------------------------------------------------------------------------------------------------------- fx
def transfer_spark(ctx, t):
    """the flame leaps from 2026's wick to 2027's"""
    if not (6.0 <= t < 6.7):
        return
    po, _ = old_pose(6.2)
    pn, _ = new_pose(6.2)
    a = head_frame(po)[4]
    ax = AXN
    tipn = head_frame(pn)[4]
    b = (2 * ax - tipn[0], tipn[1])                                         # 2027 is mirrored about its anchor
    u = smoothstep((t - 6.0) / 0.45)
    x = lerp(a[0], b[0], u)
    y = lerp(a[1], b[1], u) - 6.0 * math.sin(math.pi * u)
    radial(ctx, (x, y), 40, (255, 200, 90), 0.9)
    ctx.set_source_rgb(1, 0.95, 0.7)
    ctx.arc(x, y, 2.6, 0, 2 * math.pi)
    ctx.fill()


def sparks(ctx, t, pn, f):
    """sparks and ember trail while 2027 sprints"""
    if not (T_RUN + 0.5 < t < T_TIRED + 0.4):
        return
    tip = head_frame(pn)[4]
    v = run_v(t)
    for i in range(18):
        u = (t * 1.8 + hn(i * 3)) % 1.0
        x = tip[0] - 20.0 * u * (0.4 + v / 300.0) - 6.0 * hn(i)
        y = tip[1] - 16.0 + 20.0 * u * u - 30.0 * hn(i + 9) * (1 - u)
        ctx.set_source_rgba(1.0, 0.7 + 0.2 * hn(i), 0.2, 0.9 * (1 - u))
        ctx.arc(x, y, 1.0 + 1.4 * (1 - u), 0, 2 * math.pi)
        ctx.fill()


def smoke(ctx, t, tip, t0, a=1.0):
    if not (t0 <= t < t0 + 1.6):
        return
    u = (t - t0) / 1.6
    for i in range(6):
        k = clamp(u - 0.07 * i)
        ctx.set_source_rgba(0.75, 0.75, 0.78, 0.45 * (1 - k) * a)
        ctx.arc(tip[0] + 6.0 * math.sin(k * 5 + i), tip[1] - 40.0 * k - 5.0 * i, 3.0 + 7.0 * k, 0, 2 * math.pi)
        ctx.fill()


# ----------------------------------------------------------------------------------------------------------- camera
def cam_of(t):
    z = Z0
    cy = CY0
    push = smoothstep((t - 5.1) / 0.7) * (1.0 - smoothstep((t - 7.0) / 0.7))
    z = lerp(Z0, 6.3, push)
    cy = lerp(CY0, -130.0, push)
    cx = lerp(0.0, 8.0, push)
    return cx, cy, z


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_LIGHT, 1.4), (9.1 + JD, 0.6), (10.7 + JD, 0.6), (12.3 + JD, 0.6)):
        if 0 <= t - tt < 0.5:
            e = amp * math.exp(-(t - tt) * 9.0)
            sx += e * math.sin((t - tt) * 55.0)
            sy += e * math.cos((t - tt) * 47.0)
    return sx, sy


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, z = cam_of(t)
    sx, sy = shake(t)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    bg_left(ctx, t)
    bg_right(ctx, t)
    divider(ctx, t)
    po, ex_o = old_pose(t)
    pn, ex_n = new_pose(t)
    fo = 1.0
    # 2026
    ax_o = po["pelvis"][0]
    draw_person(ctx, po, "old", t, ax_o, fo, ex_o, flame_old(t), 1.0, 1.0, 11.0, 30.0 * smoothstep((t - 7.2) / 1.5), 1.0)
    # 2027
    draw_person(ctx, pn, "new", t, AXN, flip_new(t), ex_n, flame_new(t), 1.0, burn_new(t), 3.0, 0.0, 0.0)
    transfer_spark(ctx, t)
    tipn = head_frame(pn)[4]
    f = flip_new(t)
    wx = AXN + (tipn[0] - AXN) * f
    sparks(ctx, t, pn, f)
    smoke(ctx, t, head_frame(po)[4], 6.9)
    if t > T_CUP + 0.2:
        smoke(ctx, t, (wx, tipn[1]), T_CUP + 0.5, 0.8)
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    # grade: left cold and dull, right warm and bright (the divider is vertical, the figures cross it)
    out = post(arr, 0.22, None, t)
    xd = int(round(W / 2 + (0.0 - cx) * z + sx))
    xd = max(1, min(W - 1, xd))
    left = out[:, :xd].astype(np.float32)
    gray = left.mean(axis=2, keepdims=True)
    left = (gray * 0.30 + left * 0.70) * np.array([1.0, 0.98, 0.96], np.float32) * 0.98       # B, G, R order
    out[:, :xd] = np.clip(left, 0, 255).astype(np.uint8)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    # the year labels: 2026 dull and cracked, 2027 bright gold
    text(c2, "2026", W / 4, 250, 150, (150, 140, 130), 0.80, "c", False, "serif")
    c2.set_source_rgba(0.05, 0.04, 0.05, 0.7)
    c2.set_line_width(3)
    c2.move_to(W / 4 - 70, 170)
    c2.line_to(W / 4 - 40, 215)
    c2.line_to(W / 4 - 60, 245)
    c2.move_to(W / 4 + 55, 160)
    c2.line_to(W / 4 + 30, 205)
    c2.stroke()
    radial(c2, (3 * W / 4, 215), 200, GOLD, 0.25 * smoothstep((t - T_LIGHT) / 0.6))
    text(c2, "2027", 3 * W / 4, 250, 150, GOLD, 1.0, "c", True, "serif")
    # ignition flash
    fl = max(0.0, 1.0 - abs(t - T_LIGHT - 0.05) / 0.18)
    if fl > 0:
        c2.set_source_rgba(1, 0.95, 0.8, 0.55 * fl)
        c2.rectangle(0, 0, W, H)
        c2.fill()
    if t > T_END_TXT:
        k1 = ease_out_cubic(prog(t, T_END_TXT, T_END_TXT + 0.6))
        k2 = ease_out_cubic(prog(t, T_END_TXT + 0.6, T_END_TXT + 1.2))
        shade = cairo.LinearGradient(0, 1380, 0, 1920)
        shade.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        shade.add_color_stop_rgba(0.55, 0, 0, 0, 0.62 * max(k1, k2))
        shade.add_color_stop_rgba(1, 0, 0, 0, 0.70 * max(k1, k2))
        c2.set_source(shade)
        c2.rectangle(0, 1380, W, 540)
        c2.fill()
        text(c2, "BURN SLOW.", W / 2, 1668 + 12 * (1 - k1), 92, CREAM, k1, face="serif", stroke=False)
        text(c2, "LAST LONGER.", W / 2, 1778 + 12 * (1 - k2), 92, (232, 190, 86), k2, face="serif", stroke=False)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ----------------------------------------------------------------------------------------------------------- jobs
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
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 2.5, 4.8, 5.8, 6.3, 6.7, 7.6, 8.8, 9.5, 11.5, 14.0, 15.4, 16.6, 17.8, 18.8, 20.0, 21.0, 21.8]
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
