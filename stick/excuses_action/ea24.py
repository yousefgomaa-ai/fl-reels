#!/usr/bin/env python3
"""PRESSURE (BURN SLOW v2) - a split screen, one world. Left: 2026, a candle-person burned almost to nothing. Right: 2027, a candle-person at full energy.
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

JUMPS = []
JD = 0.75


def run_x(t):
    return 0.0


DUR = 21.5
REAL_DUR = 16.0
T_CUT = 12.9                                            # real time at which the pressures end (they are played 1.43x faster)
NF = int(REAL_DUR * FPS)
OUT_NAME = "pressure_60fps.mp4"
QA = "qa24"
PARTS = "parts24"

Z0, CY0 = 5.0, -105.0
AXN = 62.0                                              # 2027 stands here (treadmill)
T_LIGHT, T_END_TXT = 19.9, 20.15
T_RUN = 1e9
GOLD = (255, 214, 110)
WAX_NEW = (252, 244, 214)
WAX_OLD = (176, 162, 138)
SL = 86.0


# ----------------------------------------------------------------------------------------------------------- the pressures of 2026
OLD_X0 = -54.0


def pw(keys, t):
    return pw_keys(keys, t)


PHASES = [("DEADLINES", 0.0, 3.6), ("BILLS", 3.6, 7.2), ("NOTIFICATIONS", 7.2, 10.8), ("EXPECTATIONS", 10.8, 14.4), ("BURNOUT", 14.4, 18.4)]
LOAD = [(0.0, 0.0), (3.6, 0.25), (7.2, 0.55), (10.8, 0.72), (14.4, 0.88), (18.0, 1.0), (40.0, 1.0)]
BURN = [(0.0, 0.03), (3.6, 0.20), (7.2, 0.42), (10.8, 0.60), (14.4, 0.80), (18.0, 1.0), (40.0, 1.0)]
CLOCKS = [0.45, 1.25, 2.05, 2.85]
HITS = CLOCKS + [7.0, 8.4, 9.2, 10.0, 11.0, 11.8, 12.6, 13.4]


def hit_amt(t):
    return max((math.exp(-(t - h) * 9.0) for h in HITS if 0.0 <= t - h < 0.8), default=0.0)


def burn_old(t):
    b = pw(BURN, t) + 0.05 * hit_amt(t)
    return clamp(b)


def load_old(t):
    return pw(LOAD, t)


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


def phase_of(t):
    for nm, t0, t1 in PHASES:
        if t0 <= t < t1:
            return nm
    return None


def old_pose(t):
    """2026 under pressure: returns pose, expression"""
    F = 0.0
    L = load_old(t)
    if t < 18.4:
        x = OLD_X0
        hip = 77.0 - 28.0 * L
        lean = 0.08 + 0.78 * L
        p = stand_pose(x, F, lean, "given", math.sin(t * (6.0 + 8.0 * L)), slump=0.5 * L)
        tr = (0.4 + 1.6 * L) * math.sin(t * 27.0) + 3.0 * hit_amt(t) * math.sin(t * 60.0)
        p["pelvis"] = (x + tr, F - hip + 4.0 * hit_amt(t))
        p["fL"], p["fR"] = (x - 9.0 - 5.0 * L, F - 3.0), (x + 9.0 + 5.0 * L, F - 3.0)
        N, up, head, wick, tip = head_frame(p)
        sh = shoulder(p)
        ph = phase_of(t)
        ear = ((head[0] + 5.0, head[1] + 4.0), (head[0] - 7.0, head[1] + 6.0))
        up_ = ((x + 16.0, head[1] - 10.0), (x + 2.0, head[1] - 14.0))
        knees = ((p["pelvis"][0] + 24.0, p["pelvis"][1] + 32.0), (p["pelvis"][0] + 18.0, p["pelvis"][1] + 36.0))
        shrug = ((sh[0] + 14.0, sh[1] + 30.0), (sh[0] + 2.0, sh[1] + 34.0))
        tgt = {"DEADLINES": ear, "BILLS": up_, "NOTIFICATIONS": ear, "EXPECTATIONS": shrug, "BURNOUT": knees}.get(ph, ear)
        # blend between phases
        prev = {"BILLS": ear, "NOTIFICATIONS": up_, "EXPECTATIONS": ear, "BURNOUT": shrug}.get(ph)
        for nm, t0, t1 in PHASES:
            if nm == ph and prev is not None:
                k = smoothstep((t - t0) / 0.35)
                tgt = (lerp(prev[0][0], tgt[0][0], k), lerp(prev[0][1], tgt[0][1], k)), (lerp(prev[1][0], tgt[1][0], k), lerp(prev[1][1], tgt[1][1], k))
        p["hN"], p["hF"] = tgt
        ex = {"DEADLINES": "shocked", "BILLS": "worried", "NOTIFICATIONS": "angry", "EXPECTATIONS": "sad", "BURNOUT": "sleep" if (t % 3.0) < 0.25 else "worried"}.get(ph, "sad")
        return p, ex
    if t < T_LIGHT - 0.7:                                                     # drags himself to the divider
        u = (t - 18.4) / (T_LIGHT - 0.7 - 18.4)
        x = lerp(OLD_X0, -22.0, smoothstep(u))
        s_ = (x + 4000.0) / 24.0 - 0.5
        p = flat_gait(-4000.0, 0.0, s_, 24.0, t, hip=48.0, lift=4.0, lean=0.9, ysw=None)
        p["pelvis"] = (p["pelvis"][0] + 1.0 * math.sin(t * 25.0), p["pelvis"][1])
        return hip_hang(p), "sad"
    if t < T_LIGHT + 0.25:                                                    # rises one last time and leans in
        k = smoothstep((t - (T_LIGHT - 0.7)) / 0.6)
        x = -20.0
        p = stand_pose(x, 0.0, lerp(0.9, 0.45, k), "given", math.sin(t * 8.0))
        p["pelvis"] = (x, -lerp(48.0, 72.0, k))
        p["fL"], p["fR"] = (x - 10.0, -3.0), (x + 14.0, -3.0)
        hip_hang(p, 0.0)
        return p, "determined"
    k = smoothstep((t - (T_LIGHT + 0.25)) / 1.0)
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
    if t < T_LIGHT:
        return 0.0 if t < 0.35 else clamp(0.10 + 1.15 * burn_old(t) + 0.25 * hit_amt(t), 0.0, 1.55)
    return clamp((0.10 + 1.15) * (1.0 - smoothstep((t - T_LIGHT) / 0.9)), 0.0, 1.55)


# ----------------------------------------------------------------------------------------------------------- 2027: waiting, smiling
def flip_new(t):
    return -1.0


def new_pose(t):
    """2027 stands facing 2026, relaxed, hands behind his back, and never stops smiling"""
    lean = 0.06 + 0.20 * smoothstep((t - 18.6) / 0.8)
    p = stand_pose(AXN, 0.0, lean, "given", math.sin(t * 2.2))
    p["pelvis"] = (AXN, -77.0 + 1.0 * math.sin(t * 2.2))
    p["fL"], p["fR"] = (AXN - 6.0, -3.0), (AXN + 8.0, -3.0)
    sh = shoulder(p)
    p["hN"], p["hF"] = (sh[0] - 8.0, sh[1] + 40.0), (sh[0] - 14.0, sh[1] + 42.0)         # behind the back (design coords: forward is +x)
    return p, "happy"


def flame_new(t):
    if t < T_LIGHT + 0.12:
        return 0.0
    return 1.05 * smoothstep((t - T_LIGHT - 0.12) / 0.35)


def burn_new(t):
    return 0.0


def melt_new(t):
    return 1.0


def melt_old(t):
    return 1.0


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
    skin = tuple(int(lerp(SKIN_OK[i], SKIN_CHAR[i], clamp(burn))) for i in range(3))
    pp = dict(p)
    pp["skin"] = skin
    pp["bulk"] = 0.95 if who == "old" else 1.08
    ea.draw_char(ctx, pp, "E", t)
    N, up, head, wick, tip = head_frame(p)
    # soot patches and the glowing cracks
    sootamt = clamp(burn)
    for i in range(10):
        a = lerp(0.05, 0.95, hn(seed + i))
        x_ = p["pelvis"][0] + (N[0] - p["pelvis"][0]) * a + (hn(seed + i + 9) - 0.5) * 9
        y_ = p["pelvis"][1] + (N[1] - p["pelvis"][1]) * a
        ctx.set_source_rgba(0.05, 0.04, 0.04, 0.55 * sootamt)
        ctx.arc(x_, y_, 4.0 + 3.5 * hn(seed + i + 3), 0, 2 * math.pi)
        ctx.fill()
    embers(ctx, p, t, (burn if t < T_LIGHT else 0.35 * burn) if who == "old" else burn * 1.2, seed)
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
    if who == "old" and fl > 0.45 and t < T_LIGHT + 0.9:
        for k, (dx, dy, sz) in enumerate(((-6.0, 0.0, 0.30 * fl), (10.0, 10.0, 0.24 * fl), (-14.0, 22.0, 0.2 * fl))):
            flame(ctx, N[0] + dx, N[1] + dy, sz, t + k, tilt=0.0, seed=seed + 7 + k)
        for i in range(5):                                                   # smoke
            u = (t * 0.6 + i / 5.0) % 1.0
            ctx.set_source_rgba(0.55, 0.55, 0.58, 0.40 * (1 - u))
            ctx.arc(N[0] - 4.0 + 10.0 * math.sin(u * 5 + i), N[1] - 18.0 - 70.0 * u, 3.0 + 8.0 * u, 0, 2 * math.pi)
            ctx.fill()
    if who == "old" and t >= T_LIGHT + 1.0:                                  # a thin curl of smoke from the pile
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
    X = 20.0
    sunp = smoothstep(t / 19.0)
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
    sy_ = lerp(-60.0, -210.0, sunp)
    radial(ctx, (88, sy_), 150, (255, 225, 150), 0.30)
    ctx.set_source_rgb(1.0, 0.96, 0.78)
    ctx.arc(88, sy_, 20, 0, 2 * math.pi)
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
        on_ = (abs(i - 11.0 * clamp(t / 18.4)) < 0.5)
        ctx.set_source_rgba(0.98, 0.94, 0.84, 0.9)
        ctx.set_line_width(1.2)
        ctx.move_to(0, y)
        ctx.line_to(-5.5 if not on_ else -8.0, y)
        ctx.stroke()
        text(ctx, mn, -8.5, y + 2.2, 6.0, (255, 226, 140) if on_ else (225, 216, 196), 0.98 if on_ else 0.75, "r", False, "mono", 0.6)
    # 2026 marker walks down the months while the pressure builds; 2027 waits at JAN
    m26 = 11.0 * clamp(t / 18.4)
    ya = lerp(month_y(0), month_y(11), m26 / 11.0)
    ctx.set_source_rgba(0.95, 0.25, 0.18, 0.35)
    ctx.set_line_width(1.6)
    ctx.move_to(-6, month_y(0))
    ctx.line_to(-6, ya)
    ctx.stroke()
    radial(ctx, (-6, ya), 20, (255, 70, 40), 0.55 * (0.7 + 0.3 * math.sin(t * 4.0)))
    ctx.set_source_rgb(0.95, 0.25, 0.18)
    ctx.arc(-6, ya, 3.2, 0, 2 * math.pi)
    ctx.fill()
    radial(ctx, (6, month_y(0)), 16, (255, 214, 110), 0.5)
    ctx.set_source_rgb(1.0, 0.84, 0.35)
    ctx.arc(6, month_y(0), 3.0, 0, 2 * math.pi)
    ctx.fill()


# ----------------------------------------------------------------------------------------------------------- fx
def transfer_spark(ctx, t):
    """the flame leaps from 2026's wick to 2027's"""
    if not (T_LIGHT - 0.5 <= t < T_LIGHT + 0.2):
        return
    po, _ = old_pose(T_LIGHT - 0.2)
    pn, _ = new_pose(T_LIGHT - 0.2)
    a = head_frame(po)[4]
    ax = AXN
    tipn = head_frame(pn)[4]
    b = (2 * ax - tipn[0], tipn[1])                                         # 2027 is mirrored about its anchor
    u = smoothstep((t - (T_LIGHT - 0.5)) / 0.5)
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
    push = smoothstep((t - (T_LIGHT - 1.1)) / 0.8)
    z = lerp(Z0, 6.2, push)
    cy = lerp(CY0, -128.0, push)
    cx = lerp(0.0, 8.0, push)
    return cx, cy, z


def shake(t):
    sx = sy = 0.0
    for tt, amp in [(h, 1.1) for h in HITS] + [(T_LIGHT, 1.4)]:
        if 0 <= t - tt < 0.5:
            e = amp * math.exp(-(t - tt) * 9.0)
            sx += e * math.sin((t - tt) * 55.0)
            sy += e * math.cos((t - tt) * 47.0)
    return sx, sy


# ----------------------------------------------------------------------------------------------------------- the pressures (objects that hit 2026)
def clock_obj(ctx, x, y, rot, ring, a=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    j = 1.2 * math.sin(ring * 60.0)
    for sx in (-1, 1):                                                       # the two bells
        ctx.set_source_rgba(0.95, 0.75, 0.2, a)
        ctx.arc(sx * 8 + j, -13, 5.2, math.pi, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgba(0.12, 0.10, 0.12, a)
    ctx.arc(0, 0, 14.6, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.92, 0.18, 0.16, a)
    ctx.arc(0, 0, 13.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.98, 0.96, 0.90, a)
    ctx.arc(0, 0, 10.2, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.1, 0.1, 0.12, a)
    ctx.set_line_width(1.4)
    ctx.move_to(0, 0)
    ctx.line_to(0, -7)
    ctx.move_to(0, 0)
    ctx.line_to(5.0, 2.0)
    ctx.stroke()
    ctx.restore()


def mini_bubble(ctx, x, y, s, t0, t1, t, size=9.0):
    u = smoothstep((t - t0) / 0.15) * (1.0 - smoothstep((t - t1 + 0.2) / 0.2))
    if u < 0.01:
        return
    w = text_w(ctx, s, size, "cond") + 11.0
    h = size * 1.9
    ctx.save()
    ctx.translate(x + 0.8 * math.sin(t * 40.0 + x), y)
    sc = 0.8 + 0.2 * u
    ctx.scale(sc, sc)
    ctx.set_source_rgba(1, 1, 1, 0.96 * u)
    ea.rrect(ctx, -w / 2, -h / 2, w, h, h / 2)
    ctx.fill()
    ctx.move_to(w / 2 - 14, h / 2 - 1)
    ctx.line_to(w / 2 - 5, h / 2 - 1)
    ctx.line_to(w / 2 + 2, h / 2 + 9)
    ctx.close_path()
    ctx.fill()
    text(ctx, s, 0, size * 0.32, size, (25, 25, 35), u, "c", False, "cond")
    ctx.restore()


def pressures(ctx, t, po):
    N, up, head, wick, tip = head_frame(po)
    top_y = head[1] - 16.0
    hx = head[0]
    # DEADLINES: alarm clocks crash onto his head
    for i, tl in enumerate(CLOCKS):
        u = t - (tl - 0.5)
        if u < 0.0 or u > 1.9:
            continue
        land_y = top_y + 4.0
        xj = OLD_X0 + (-10.0 + 20.0 * hn(i + 4))
        if u < 0.5:
            k = u / 0.5
            y = lerp(-340.0, land_y, k * k)
            clock_obj(ctx, xj, y, 0.3 * math.sin(u * 30.0), t)
        else:
            v = u - 0.5
            vx = (-30.0 + 80.0 * hn(i + 9))
            y = land_y - 40.0 * v + 160.0 * v * v
            if y > -14.0:
                y = -14.0
            clock_obj(ctx, xj + vx * v, y, 6.0 * v * (1 if i % 2 else -1), t, a=clamp(1.0 - v / 1.3))
            if v < 0.25:
                for k_ in range(8):
                    ang = -math.pi * hn(i * 8 + k_ + 3)
                    r_ = 40.0 * v * (0.4 + hn(k_ + i))
                    ctx.set_source_rgba(1.0, 0.85, 0.3, 1.0 - v / 0.25)
                    ctx.arc(xj + math.cos(ang) * r_ * 2.0, land_y + math.sin(ang) * r_ * 2.0, 1.6, 0, 2 * math.pi)
                    ctx.fill()
    # BILLS: papers pile up over his head, the stack grows taller than him
    if 3.5 <= t < 7.4:
        n_land = 0
        base_y = top_y - 2.0
        for k in range(30):
            ts = 3.65 + 0.115 * k
            if ts > 6.9:
                break
            tl = ts + 0.45
            if t >= tl:
                n_land += 1
            elif t >= ts:
                w = (t - ts) / 0.45
                y = lerp(-330.0, base_y - 3.2 * k, w * w)
                ctx.save()
                ctx.translate(hx - 10.0 + 14.0 * hn(k + 3), y)
                ctx.rotate(0.6 * math.sin(w * 9.0 + k))
                ctx.set_source_rgba(0.98, 0.96, 0.90, 1.0)
                ctx.rectangle(-13, -9, 26, 18)
                ctx.fill()
                text(ctx, ("RENT", "TAX", "LOANS", "$", "DEBT")[k % 5], 0, 3.5, 7.5, (200, 30, 36), 1.0, "c", False, "cond")
                ctx.restore()
        fade = 1.0 - smoothstep((t - 7.0) / 0.35)
        slide = smoothstep((t - 7.0) / 0.35) * 40.0
        for k in range(n_land):
            ctx.save()
            ctx.translate(hx - 10.0 + 14.0 * hn(k + 3) - slide, base_y - 3.2 * k + 0.7 * math.sin(t * 30.0 + k))
            ctx.rotate(0.12 * (hn(k + 11) - 0.5) + slide * 0.01)
            ctx.set_source_rgba(0.98 - 0.03 * (k % 3), 0.96, 0.90, fade)
            ctx.rectangle(-13, -9, 26, 18)
            ctx.fill()
            ctx.set_source_rgba(0.35, 0.30, 0.25, 0.9 * fade)
            ctx.set_line_width(0.9)
            ctx.rectangle(-13, -9, 26, 18)
            ctx.stroke()
            ctx.set_source_rgba(0.75, 0.2, 0.22, 0.8 * fade)
            ctx.rectangle(-10, -5, 20, 1.6)
            ctx.fill()
            ctx.rectangle(-10, -1, 14, 1.6)
            ctx.fill()
            ctx.restore()
    # NOTIFICATIONS: phones circle his head and zap him
    if 7.2 <= t < 11.0:
        a_in = smoothstep((t - 7.2) / 0.4) * (1.0 - smoothstep((t - 10.6) / 0.35))
        burst = smoothstep((t - 10.6) / 0.4)
        for i in range(7):
            ang = t * 2.3 + i * 2 * math.pi / 7.0
            dep = math.cos(ang)
            px = hx + (34.0 + 90.0 * burst) * math.sin(ang)
            py = head[1] - 8.0 + 14.0 * dep - 60.0 * burst * hn(i)
            sc = 0.9 + 0.25 * dep
            ctx.save()
            ctx.translate(px + 0.8 * math.sin(t * 50.0 + i), py)
            ctx.rotate(0.35 * math.sin(t * 7.0 + i))
            ctx.scale(sc, sc)
            ctx.set_source_rgba(0.08, 0.08, 0.10, a_in * (1 - burst))
            ea.rrect(ctx, -7.5, -12.5, 15, 25, 3)
            ctx.fill()
            ctx.set_source_rgba(0.45, 0.80, 1.0, a_in * (1 - burst))
            ea.rrect(ctx, -6.2, -11.0, 12.4, 22, 2)
            ctx.fill()
            ctx.set_source_rgba(0.92, 0.15, 0.15, a_in * (1 - burst))
            ctx.arc(6.5, -11.0, 5.0, 0, 2 * math.pi)
            ctx.fill()
            text(ctx, "99+" if i % 2 else str(int(t * 7 + i) % 90 + 9), 6.5, -9.0, 5.0, (255, 255, 255), a_in * (1 - burst), "c", False, "cond")
            ctx.restore()
        for h in (8.4, 9.2, 10.0):                                        # zaps
            if 0 <= t - h < 0.25:
                for i in range(3):
                    ang = t * 2.3 + (i * 2 + int(h)) * 2 * math.pi / 7.0
                    ctx.set_source_rgba(1.0, 0.92, 0.3, 1.0 - (t - h) / 0.25)
                    ctx.set_line_width(1.4)
                    x0, y0 = hx + 34.0 * math.sin(ang), head[1] - 8.0
                    ctx.move_to(x0, y0)
                    ctx.line_to((x0 + hx) / 2 + 3.0, (y0 + head[1]) / 2 - 4.0)
                    ctx.line_to(hx, head[1])
                    ctx.stroke()
    # EXPECTATIONS: voices pile up on him
    for i, (s_, t0) in enumerate((("WHEN?", 11.0), ("FASTER!", 11.8), ("BE BETTER!", 12.6), ("YOU'RE LATE!", 13.4), ("HOW MUCH?", 14.0))):
        mini_bubble(ctx, -76.0 + 18.0 * (i % 2), -246.0 + 22.0 * i * 0.0 - 30.0 * (i % 3), s_, t0, 14.8, t, 8.5)
    # BURNOUT: coffee cups and a giant clock racing behind him
    if 14.4 <= t < 18.6:
        for k in range(9):
            tl = 14.7 + 0.42 * k
            u = t - tl
            if 0.0 <= u < 1.1:
                x = OLD_X0 + (-26.0 + 52.0 * hn(k + 20))
                y = -340.0 + (340.0 - 20.0) * clamp(u / 0.5) ** 2 if u < 0.5 else -20.0 - 18.0 * math.sin(clamp((u - 0.5) / 0.6) * math.pi)
                a_ = 1.0 - smoothstep((u - 0.8) / 0.3)
                ctx.save()
                ctx.translate(x + 30.0 * (hn(k + 5) - 0.5) * clamp((u - 0.5) / 0.6), y)
                ctx.rotate(2.0 * clamp((u - 0.5) / 0.6) * (1 if k % 2 else -1))
                ctx.set_source_rgba(0.96, 0.96, 0.98, a_)
                ea.rrect(ctx, -6.5, -8, 13, 16, 2)
                ctx.fill()
                ctx.set_source_rgba(0.35, 0.2, 0.1, a_)
                ctx.rectangle(-6.5, -8, 13, 4)
                ctx.fill()
                ctx.restore()


def clock_back(ctx, t):
    if not (14.0 <= t < 19.0):
        return
    a = smoothstep((t - 14.0) / 0.6) * (1.0 - smoothstep((t - 18.6) / 0.4))
    ctx.save()
    ctx.translate(-56.0, -112.0)
    ctx.set_source_rgba(0.9, 0.9, 0.95, 0.10 * a)
    ctx.arc(0, 0, 92.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.22 * a)
    ctx.set_line_width(2.4)
    ctx.arc(0, 0, 92.0, 0, 2 * math.pi)
    ctx.stroke()
    for h_, spd, L in ((1, 14.0, 62.0), (2, 1.2, 40.0)):
        ang = t * spd
        ctx.move_to(0, 0)
        ctx.line_to(L * math.sin(ang), -L * math.cos(ang))
        ctx.set_line_width(3.0 if h_ == 2 else 2.0)
        ctx.stroke()
    ctx.restore()


def tmap(t):
    return t * 18.4 / T_CUT if t < T_CUT else 18.4 + (t - T_CUT)


def render_frame(t):
    return render_frame_int(tmap(t))


def render_frame_int(t):
    """PURE: a function of the (internal) time only. returns BGR uint8 (H, W, 3)"""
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
    clock_back(ctx, t)
    po, ex_o = old_pose(t)
    pn, ex_n = new_pose(t)
    fo = 1.0
    # 2026
    ax_o = po["pelvis"][0]
    draw_person(ctx, po, "old", t, ax_o, fo, ex_o, flame_old(t), 1.0, burn_old(t), 11.0, 30.0 * smoothstep((t - (T_LIGHT + 0.3)) / 1.5), 1.0)
    # 2027
    draw_person(ctx, pn, "new", t, AXN, flip_new(t), ex_n, flame_new(t), 1.0, burn_new(t), 3.0, 0.0, 0.0)
    transfer_spark(ctx, t)
    tipn = head_frame(pn)[4]
    f = flip_new(t)
    wx = AXN + (tipn[0] - AXN) * f
    sparks(ctx, t, pn, f)
    smoke(ctx, t, head_frame(po)[4], T_LIGHT + 0.3)
    pressures(ctx, t, po)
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
    ph_ = phase_of(t)
    for nm, t0, t1 in PHASES:
        a_ = smoothstep((t - t0) / 0.25) * (1.0 - smoothstep((t - t1 + 0.15) / 0.25))
        if a_ > 0.01:
            wtxt = text_w(c2, nm, 66, "cond", 4.0) + 56
            c2.set_source_rgba(0.03, 0.03, 0.04, 0.62 * a_)
            ea.rrect(c2, W / 4 - wtxt / 2, 1630, wtxt, 104, 52)
            c2.fill()
            c2.set_source_rgba(0.95, 0.30, 0.18, a_)
            ea.rrect(c2, W / 4 - wtxt / 2 + 14, 1630 + 50 - 9, 18, 18, 9)
            c2.fill()
            text(c2, nm, W / 4 + 12, 1700, 66, CREAM, a_, "c", False, "cond", 4.0)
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
        text(c2, "HAPPY NEW YEAR.", W / 2, 1668 + 12 * (1 - k1), 88, CREAM, k1, face="serif", stroke=False)
        text(c2, "DON'T BURN OUT.", W / 2, 1778 + 12 * (1 - k2), 88, (232, 190, 86), k2, face="serif", stroke=False)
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
        ts = [float(x) for x in sys.argv[2:]] or [0.2, 0.7, 1.6, 2.6, 3.6, 4.6, 5.4, 6.4, 7.4, 8.4, 9.4, 10.4, 11.4, 12.4, 13.2, 14.1, 14.7, 15.7]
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
