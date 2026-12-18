#!/usr/bin/env python3
"""THE ROPE - 'They said we'd fall. We held each other.'  YOU and BRO climb a snow mountain tied by one rope while a grey crowd laughs at the base.
YOU slips and BRO arrests him; a storm drops BRO to his knees and YOU hauls him up; BRO slips and YOU holds. A rope-less climber far below slides
off the mountain. Summit at sunrise. 25 s, 60 fps, silent.

  python3 ea16.py stills [t ...]  |  python3 ea16.py motion  |  python3 ea16.py render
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
import ea9
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post, old_lines
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys, sit_pose

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "rope_60fps.mp4"
QA = "qa16"
PARTS = "parts16"

SEG = [(-3000.0, -380.0, 0.0), (-380.0, 480.0, 0.30), (480.0, 570.0, 0.0), (570.0, 1100.0, 0.40), (1100.0, 1190.0, 0.0), (1190.0, 1650.0, 0.45),
       (1650.0, 6000.0, 0.0)]
SL = 58.0
ICE = True
ROPE_L = 178.0
RESCUE_T = [2.95, 10.55, 15.05]
# the events
T_SLIP, T_SLIDE0, T_TAUT, T_UP0, T_UP1, T_WALK1 = 1.45, 1.85, 2.85, 3.5, 4.5, 5.0
X_SLIP = -80.0
X_SLIDE_END = -380.0
T_COLL0, T_COLL1, T_HAUL1, T_STAND = 9.35, 9.9, 11.5, 11.9
T_BSLIP, T_BTAUT, T_BUP = 14.55, 14.8, 16.0
T_END = 21.4


def ground_at(x):
    y = 0.0
    for a, b, m in SEG:
        if x <= a:
            break
        y -= m * (min(x, b) - a)
        if x < b:
            break
    return y


def slope_at(x):
    for a, b, m in SEG:
        if a <= x < b:
            return m
    return 0.0


# ----------------------------------------------------------------------------------------------------------- the walk lattices
XY = [(0.0, -250.0), (T_SLIP, X_SLIP), (T_WALK1, X_SLIDE_END), (6.4, -150.0), (7.4, 10.0), (8.6, 230.0), (9.6, 385.0), (10.1, 425.0), (T_HAUL1, 425.0), (12.6, 575.0),
      (14.55, 880.0), (16.4, 880.0), (18.4, 1170.0), (20.0, 1400.0), (T_END, 1650.0), (30.0, 1650.0)]
XB_A = [(0.0, -400.0), (T_SLIP, -230.0), (T_WALK1, -252.0), (6.0, -252.0), (7.2, -60.0), (8.0, 30.0), (9.0, 180.0), (T_COLL0, 266.0), (T_COLL1, 286.0)]
XB_B = [(T_HAUL1, 392.0), (12.6, 470.0), (13.6, 650.0), (T_BSLIP, 790.0)]


def x_you(t):
    if T_SLIDE0 <= t < T_UP0:
        u = clamp((t - T_SLIDE0) / (T_TAUT - T_SLIDE0))
        return lerp(X_SLIP, X_SLIDE_END, 1.0 - (1.0 - u) ** 2) if t < T_TAUT else X_SLIDE_END
    if T_TAUT <= t < T_WALK1:
        return X_SLIDE_END
    return pw_keys(XY, t)


def x_bro(t):
    if t < T_COLL1:
        return pw_keys(XB_A, t)
    if t < T_HAUL1:                                           # dragged up the slope by the rope
        return lerp(286.0, 392.0, smoothstep((t - 10.3) / (T_HAUL1 - 10.3)))
    if t < T_BSLIP:
        return pw_keys(XB_B, t)
    if t < T_BUP:
        return 790.0 - 55.0 * smoothstep((t - T_BSLIP) / 0.25) + 55.0 * smoothstep((t - 15.2) / (T_BUP - 15.2))
    yv = x_you(t)
    return min(yv - lerp(90.0, 112.0, prog(t, 16.0, 18.0)), 1640.0 + 5.0 * 0)


def x_bro_final(t):
    xb = x_bro(t)
    if t > 20.0:
        xb = lerp(xb, 1560.0, smoothstep((t - 20.0) / 1.9))
    return xb


# ----------------------------------------------------------------------------------------------------------- poses
def walk(x, t, off, hip=60.0, lift=18.0, lean_add=0.0):
    m = slope_at(x)
    s = (x - off) / SL
    p = flat_gait(off, 0.0, s, SL, t, hip=hip, lift=lift, lean=0.20 + 0.75 * m + lean_add, ysw=ground_at)
    p["arms"] = "swing"
    return clamp_reach(p, 78.0)


def lying(x, t, m=None, crawl=0.0):
    """on the belly / back on the slope, feet downhill"""
    m = slope_at(x) if m is None else m
    a = math.atan(m)
    g = ground_at(x)
    pel = (x, g - 17.0)
    ca, sa = math.cos(a), math.sin(a)
    fL = (x - 66 * ca - 6, g + 66 * sa * 0 - 9 + 0 * sa)
    fR = (x - 58 * ca - 4, g - 7)
    fL = (x - 66 * ca, ground_at(x - 66 * ca) - 8)
    fR = (x - 60 * ca, ground_at(x - 60 * ca) - 6)
    p = dict(pelvis=pel, fL=fL, fR=fR, plL=False, plR=False, lean=math.pi / 2 - a - 0.04, swing=0.0, c=0.0, kind="stand", arms="given", slump=0.0, breath=math.sin(t * 9))
    N = (pel[0] + math.sin(p["lean"]) * 55, pel[1] - math.cos(p["lean"]) * 55)
    flail = math.sin(t * 17) * 6
    p["hN"] = (N[0] + 34 + crawl * 8, N[1] + 8 + flail)
    p["hF"] = (N[0] + 26, N[1] + 16 - flail)
    return p


def brace(x, t, lean, wide=22.0, drag=0.0, dip=0.0):
    """feet planted wide, leaning on the rope: hands at the waist, rope behind"""
    g = ground_at(x)
    fL = (x - wide + drag, ground_at(x - wide) - 3)
    fR = (x + wide * 0.8 + drag, ground_at(x + wide * 0.8) - 3)
    pel = (x + drag * 0.5, min(fL[1], fR[1]) - 66.0 + dip)
    p = dict(pelvis=pel, fL=fL, fR=fR, plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind="climb", arms="given", slump=0.0, breath=math.sin(t * 14))
    sh = (pel[0] + math.sin(lean) * 50, pel[1] - math.cos(lean) * 50)
    p["hN"] = (pel[0] - 26.0, pel[1] - 4.0)
    p["hF"] = (pel[0] - 18.0, pel[1] - 12.0)
    return clamp_reach(p, 78.0)


def kneel(x, t, slump=0.8):
    g = ground_at(x)
    br = math.sin(t * 7)
    return sit_pose(x, g - 40.0, (x - 28, ground_at(x - 28) - 3), (x + 2, g - 3), slump, br, 28.0)


def you_pose(t):
    x = x_you(t)
    if t < T_SLIP:
        return walk(x, t, -250.0 + 0.0)
    if t < T_SLIDE0:
        k = smoothstep((t - T_SLIP) / (T_SLIDE0 - T_SLIP))
        return blend_pose(walk(X_SLIP, t, -250.0), lying(X_SLIP, t), k)
    if t < T_UP0:
        return lying(x, t, crawl=1.0 if t > T_TAUT else 0.0)
    if t < T_UP1:                                             # gets up, shakes the snow off
        k = smoothstep((t - T_UP0) / (T_UP1 - T_UP0))
        return blend_pose(lying(x, t), stand_pose(x, ground_at(x), 0.25, "shrug", math.sin(t * 8)), k, planted=(k > 0.97))
    if t < T_WALK1:
        return stand_pose(x, ground_at(x), 0.25, "shrug", math.sin(t * 8))
    if T_WALK1 <= t < T_WALK1 + 0.3:
        k = smoothstep((t - T_WALK1) / 0.3)
        return blend_pose(stand_pose(x, ground_at(x), 0.25, "shrug", math.sin(t * 8)), walk(x, t, -380.0), k)
    # the storm haul
    if 10.05 <= t < T_STAND + 0.2:
        k = smoothstep((t - 10.05) / 0.28) * (1.0 - smoothstep((t - T_HAUL1) / 0.4))
        jerk = 10.0 * math.exp(-(t - 10.1) * 9.0) if t > 10.1 else 0.0
        b = brace(x - jerk, t, 0.60, drag=0.0, dip=4.0 * math.sin(t * 13) * (1 if t < T_HAUL1 else 0))
        return blend_pose(walk(x, t, -380.0 + 0.0), b, k, planted=(k > 0.97))
    # E3: BRO slips, YOU holds
    if T_BSLIP + 0.05 <= t < T_BUP + 0.55:
        k = smoothstep((t - (T_BSLIP + 0.05)) / 0.22) * (1.0 - smoothstep((t - (T_BUP + 0.15)) / 0.4))
        snap = 12.0 * math.exp(-(t - T_BTAUT) * 10.0) if t > T_BTAUT else 0.0
        b = brace(x - snap, t, 0.62, dip=3.0 * math.sin(t * 15))
        return blend_pose(walk(x, t, -380.0), b, k, planted=(k > 0.97))
    if t >= T_END:
        u = smoothstep((t - T_END) / 0.4)
        return blend_pose(walk(T_END and 1650.0, t, -380.0, lean_add=-0.1), stand_pose(1650.0, 0.0 + ground_at(1650.0), math.radians(-6), "victory", math.sin(t * 7)), u,
                          planted=(u > 0.97))
    return walk(x, t, -380.0)


def bro_pose(t):
    x = x_bro_final(t)
    OFF = -400.0
    if t < T_SLIP - 0.25:
        return walk(x, t, OFF)
    if t < T_TAUT + 0.5:                                      # stops, sees him go, braces
        k1 = smoothstep((t - (T_SLIP - 0.25)) / 0.35)
        k2 = smoothstep((t - 2.1) / 0.5)
        xs = pw_keys(XB_A, T_SLIP - 0.25)
        stop = blend_pose(walk(xs, t, OFF), stand_pose(-230.0, ground_at(-230.0), 0.20, "shrug", math.sin(t * 9)), k1, planted=(k1 > 0.97))
        jerk = (22.0 * smoothstep((t - T_TAUT) / 0.22)) if t >= T_TAUT else 0.0
        b = brace(-230.0 - jerk, t, 0.55, wide=24.0, dip=0.0)
        return blend_pose(stop, b, k2, planted=(k2 > 0.97))
    if t < T_UP1 + 0.1:
        jerk = 22.0
        b = brace(-230.0 - jerk, t, 0.55, wide=24.0, dip=0.0)
        if t > T_UP0:
            k = smoothstep((t - T_UP0) / 0.9)
            return blend_pose(b, stand_pose(-230.0 - jerk, ground_at(-230.0 - jerk), 0.20, "hang", math.sin(t * 6)), k, planted=(k > 0.97))
        return b
    if t < 5.9:
        k = smoothstep((t - 5.2) / 0.7)
        return blend_pose(stand_pose(-252.0, ground_at(-252.0), 0.20, "hang", math.sin(t * 6)), walk(pw_keys(XB_A, t), t, OFF), k, planted=(k > 0.97))
    if t < T_COLL0 - 0.4:
        xx = pw_keys(XB_A, t)
        return walk(xx, t, OFF, hip=57.0, lean_add=0.14 * smoothstep((t - 7.5) / 1.4))
    if t < T_COLL1:                                           # staggers, drops to the knees
        k = smoothstep((t - (T_COLL0 - 0.4)) / 0.9)
        xx = pw_keys(XB_A, t)
        return blend_pose(walk(xx, t, OFF, hip=56.0, lean_add=0.22), kneel(xx, t, 0.7), k, planted=(k > 0.97))
    if t < T_HAUL1:                                           # dragged forward, crawling
        xx = x_bro(t)
        return kneel(xx, t, 0.8 - 0.25 * smoothstep((t - 10.5) / 1.0))
    if t < T_STAND + 0.4:
        k = smoothstep((t - T_HAUL1) / (T_STAND - T_HAUL1 + 0.4))
        xx = x_bro(t)
        return blend_pose(kneel(xx, t, 0.55), stand_pose(xx, ground_at(xx), 0.32, "shrug", math.sin(t * 8)), k, planted=(k > 0.97))
    if t < T_BSLIP - 0.05:
        k = smoothstep((t - (T_STAND + 0.4)) / 0.4)
        xx = x_bro(t)
        return blend_pose(stand_pose(xx, ground_at(xx), 0.32, "shrug", math.sin(t * 8)), walk(xx, t, OFF, hip=58.0, lean_add=0.08), k)
    if t < T_BSLIP + 0.05:
        return walk(x, t, OFF, hip=58.0)
    if t < T_BUP:                                             # slips, the rope snaps tight, he claws back
        xs = x_bro(t)
        k = smoothstep((t - T_BSLIP) / 0.25)
        low = lying(xs, t, crawl=1.0)
        if t < T_BUP - 0.7:
            return blend_pose(walk(790.0, t, OFF), low, k, planted=(k > 0.97)) if t < T_BSLIP + 0.3 else low
        k2 = smoothstep((t - (T_BUP - 0.7)) / 0.7)
        return blend_pose(low, kneel(xs, t, 0.6), k2, planted=(k2 > 0.97))
    if t < T_BUP + 0.5:
        k = smoothstep((t - T_BUP) / 0.5)
        xs = x_bro(t)
        return blend_pose(kneel(xs, t, 0.6), stand_pose(xs, ground_at(xs), 0.3, "shrug", math.sin(t * 8)), k, planted=(k > 0.97))
    if t < T_END + 0.5:
        xx = x
        k = smoothstep((t - (T_BUP + 0.5)) / 0.4)
        if t < T_BUP + 0.9:
            return blend_pose(stand_pose(xx, ground_at(xx), 0.3, "shrug", math.sin(t * 8)), walk(xx, t, OFF), k)
        return walk(xx, t, OFF, lean_add=0.04)
    u = smoothstep((t - (T_END + 0.5)) / 0.4)
    return blend_pose(walk(1560.0, t, OFF), stand_pose(1560.0, ground_at(1560.0), math.radians(-6), "victory", math.sin(t * 7 + 1.0)), u, planted=(u > 0.97))


# the one without a rope
LONE_KEYS = [(16.2, 560.0), (17.6, 700.0)]
T_LSLIP = 17.9


def lone_pose(t):
    if t < T_LSLIP:
        xx = pw_keys(LONE_KEYS, t)
        return walk(xx, t, 560.0, hip=57.0, lean_add=0.20)
    if t < T_LSLIP + 0.3:
        k = smoothstep((t - T_LSLIP) / 0.3)
        return blend_pose(walk(700.0, t, 560.0, hip=57.0, lean_add=0.20), lying(700.0, t), k)
    u = clamp((t - (T_LSLIP + 0.3)) / 1.1)
    xx = lerp(700.0, 392.0, 1.0 - (1.0 - u) ** 2)
    return lying(xx, t, crawl=1.0 if u < 1.0 else 0.0)


# ----------------------------------------------------------------------------------------------------------- the world
def mountains(ctx, t, cam):
    ea9.mountains(ctx, t + 0.7, cam)                           # the sun comes up at about 20.6 s


def world(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 60.0, cx + W / (2 * z) + 60.0
    xs = [xl]
    for a, b, m in SEG:
        for x in (a, b):
            if xl < x < xr:
                xs.append(x)
    xs.append(xr)
    xs = sorted(set(xs))
    yb = 3000.0
    ctx.move_to(xs[0], yb)
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.line_to(xs[-1], yb)
    ctx.close_path()
    g = cairo.LinearGradient(0, cy - 400, 0, cy + 900)
    g.add_color_stop_rgb(0, 0.84, 0.90, 0.98)
    g.add_color_stop_rgb(0.28, 0.55, 0.64, 0.80)
    g.add_color_stop_rgb(0.6, 0.20, 0.27, 0.43)
    g.add_color_stop_rgb(1, 0.07, 0.10, 0.18)
    ctx.set_source(g)
    ctx.fill()
    for x in range(int(xl // 90) * 90, int(xr) + 90, 90):                    # rock facets under the snow lip
        gy = ground_at(x)
        k = hn(x // 90 + 23)
        ctx.set_source_rgba(0.06, 0.09, 0.16, 0.55)
        ctx.move_to(x, gy + 26)
        ctx.line_to(x + 40, gy + 26 + 70 * k)
        ctx.line_to(x + 90, gy + 26)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.95)
    ctx.set_line_width(3.4)
    ctx.move_to(xs[0], ground_at(xs[0]))
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.stroke()
    # the icy patch where YOU slips
    if ICE:
        ctx.set_source_rgba(0.55, 0.85, 1.0, 0.55)
        ctx.set_line_width(5)
        ctx.move_to(-150, ground_at(-150) - 3)
        for xq in range(-150, 40, 10):
            ctx.line_to(xq, ground_at(xq) - 3)
        ctx.stroke()
    # pines
    for gi in range(int(xl // 260) - 1, int(xr // 260) + 2):
        if hn(gi * 5 + 3) < 0.55 and gi * 260 < 1150:
            px = gi * 260 + 60 * hn(gi)
            ctx.set_source_rgb(0.03, 0.06, 0.10)
            hh = 120 + 90 * hn(gi + 4)
            for q in range(3):
                w_ = 52 - q * 12
                ctx.move_to(px - w_, ground_at(px) + 6 - q * hh * 0.28)
                ctx.line_to(px, ground_at(px) - hh * (0.55 + 0.2 * q))
                ctx.line_to(px + w_, ground_at(px) + 6 - q * hh * 0.28)
                ctx.close_path()
                ctx.fill()
    # the summit flag
    gy = ground_at(1650.0)
    ctx.set_source_rgb(0.22, 0.14, 0.10)
    ctx.set_line_width(4)
    ctx.move_to(1700, gy)
    ctx.line_to(1700, gy - 170)
    ctx.stroke()
    ctx.set_source_rgb(*[c / 255 for c in RED])
    wv = 6 * math.sin(t * 5)
    ctx.move_to(1700, gy - 170)
    ctx.line_to(1752, gy - 156 + wv)
    ctx.line_to(1700, gy - 134)
    ctx.close_path()
    ctx.fill()


def crowd(ctx, t):
    """the grey 9-5 crowd at the base: they watch, then laugh once YOU has fallen"""
    xs = [-700.0, -650.0, -600.0, -552.0, -505.0]
    for i, x in enumerate(xs):
        laugh = t > T_SLIDE0 + 0.3 + 0.12 * i
        bob = (4.0 * abs(math.sin(t * 9.0 + i * 1.3))) if laugh else 0.0
        p = stand_pose(x, ground_at(x) - bob, 0.05 + (0.18 * math.sin(t * 11 + i) if laugh else 0.0), "hang", math.sin(t * 5 + i))
        p["pelvis"] = (p["pelvis"][0], p["pelvis"][1])
        ea.draw_char(ctx, p, "E", t, 0.0, flat=(88, 94, 108))
        ctx.set_source_rgb(0.20, 0.14, 0.10)                                 # a briefcase
        ea.rrect(ctx, x + 14, ground_at(x) - 34 - bob, 24, 17, 3)
        ctx.fill()
        ctx.set_source_rgb(0.10, 0.08, 0.06)
        ctx.set_line_width(3)
        ctx.arc(x + 26, ground_at(x) - 38 - bob, 6, math.pi, 2 * math.pi)
        ctx.stroke()


def ha_pops(ctx, t):
    if not (T_SLIDE0 + 0.4 < t < 6.4):
        return
    tt = t - T_SLIDE0
    for i, (hx, hy, ph) in enumerate(((-690.0, -180.0, 0.0), (-600.0, -204.0, 0.45), (-520.0, -186.0, 0.8))):
        u = ((tt * 2.2 + ph) % 1.0)
        a = min(1.0, u * 6.0) * (1.0 - smoothstep((u - 0.7) / 0.3)) * (1.0 - smoothstep((t - 5.6) / 0.8))
        sz = 28.0 * (1.0 + 0.35 * math.exp(-u * 8.0))
        ctx.save()
        ctx.translate(hx, hy - 18.0 * u)
        ctx.rotate((-0.12, 0.1, -0.08)[i])
        text(ctx, "HA HA HA" if i % 2 == 0 else "HA HA", 0, 0, sz, (255, 226, 120), a, "c", True, "cond", 1.0)
        ctx.restore()


def waist(p):
    return (p["pelvis"][0] + 2.0, p["pelvis"][1] - 6.0)


def draw_rope(ctx, pa, pb, t):
    A, B = waist(pa), waist(pb)
    d = math.hypot(A[0] - B[0], A[1] - B[1])
    taut = d >= ROPE_L * 0.97
    sag = 0.0 if taut else min(math.sqrt(max(ROPE_L ** 2 - d ** 2, 0.0)) * 0.5, 46.0)
    M = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2 + sag)
    for wdt, c in ((8.5, (0.07, 0.06, 0.08)), (5.2, (0.93, 0.58, 0.22))):
        ctx.set_source_rgb(*c)
        ctx.set_line_width(wdt)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(*A)
        ctx.curve_to(A[0] + (M[0] - A[0]) * 0.7, A[1] + (M[1] - A[1]) * 0.7, B[0] + (M[0] - B[0]) * 0.7, B[1] + (M[1] - B[1]) * 0.7, *B)
        ctx.stroke()
    ctx.set_source_rgba(0.07, 0.06, 0.08, 0.7)                               # twist marks
    ctx.set_line_width(2)
    for q in range(1, 9):
        u = q / 9.0
        px = (1 - u) ** 2 * A[0] + 2 * u * (1 - u) * M[0] + u * u * B[0]
        py = (1 - u) ** 2 * A[1] + 2 * u * (1 - u) * M[1] + u * u * B[1]
        ctx.move_to(px - 2, py - 3)
        ctx.line_to(px + 2, py + 3)
        ctx.stroke()
    if taut:                                                                 # the rope sings
        ctx.set_source_rgba(1, 0.95, 0.8, 0.25)
        ctx.set_line_width(2)
        ctx.move_to(*A)
        ctx.line_to(*B)
        ctx.stroke()


def tag(ctx, p, name, a=1.0, up=0.0):
    pel, lean = p["pelvis"], p["lean"]
    hx = pel[0] + math.sin(lean) * 55
    hy = pel[1] - math.cos(lean) * 55 - 72 - up
    sz = 26.0
    tw = text_w(ctx, name, sz, "cond") + 22
    ctx.set_source_rgba(1, 1, 1, 0.95 * a)
    ea.rrect(ctx, hx - tw / 2, hy - 20, tw, 36, 17)
    ctx.fill()
    ctx.move_to(hx - 5, hy + 16)
    ctx.line_to(hx + 5, hy + 16)
    ctx.line_to(hx, hy + 25)
    ctx.close_path()
    ctx.fill()
    text(ctx, name, hx, hy + 1, sz, (20, 20, 28), a, "c", False, "cond")


def snow(ctx, t, cam):
    cx, cy, z = cam
    storm = smoothstep((t - 8.2) / 0.8) * (1.0 - smoothstep((t - 12.6) / 1.2))
    storm = max(storm, 0.9 * smoothstep((t - 14.3) / 0.3) * (1.0 - smoothstep((t - 16.2) / 0.9)))
    wind = 0.25 + 0.95 * storm
    sunk = 1.0 - 0.8 * smoothstep((t - 20.6) / 1.4)
    n = 90 + int(80 * storm)
    for i in range(n):
        d = 0.35 + 0.65 * hn(i + 3)
        sp = (60 + 300 * d) * (0.35 + 1.4 * wind)
        x = (hn(i) * (W + 400) - t * sp - cx * z * 0.25 * d) % (W + 400) - 200
        y = (hn(i + 90) * (H + 200) + t * (70 + 120 * d) + 20 * math.sin(t * 1.3 + i)) % (H + 200) - 100
        r_ = 1.2 + 3.4 * d
        ctx.set_source_rgba(1, 1, 1, (0.30 + 0.5 * d) * (0.35 + 0.65 * wind) * sunk)
        ctx.arc(x, y, r_, 0, 2 * math.pi)
        ctx.fill()
        if d > 0.7 and wind > 0.6:
            ctx.set_line_width(r_ * 0.8)
            ctx.move_to(x, y)
            ctx.line_to(x + 34 * wind, y - 3)
            ctx.stroke()
    if storm > 0:                                                             # whiteout
        gl = cairo.LinearGradient(0, 0, W, 0)
        gl.add_color_stop_rgba(0, 0.85, 0.9, 1.0, 0.0)
        gl.add_color_stop_rgba(1, 0.85, 0.9, 1.0, 0.32 * storm)
        ctx.set_source(gl)
        ctx.paint()


# ----------------------------------------------------------------------------------------------------------- camera
def cam_of(t):
    ya, yb = you_pose(t)["pelvis"], bro_pose(t)["pelvis"]
    mx, my = (ya[0] + yb[0]) / 2, (ya[1] + yb[1]) / 2
    keys = [(0.0, 2.0, -110, -90), (1.6, 2.0, -70, -90), (3.0, 2.0, -110, -90), (5.0, 2.1, -20, -100), (6.5, 2.3, 50, -110), (16.0, 2.3, 50, -110), (17.0, 0.82, 0, -60),
            (19.2, 0.82, 0, -60), (20.2, 2.0, 40, -110), (T_END, 2.0, 40, -110), (23.4, 1.0, 20, -250), (25.0, 1.0, 20, -250)]
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    z = math.exp(lerp(math.log(a[1]), math.log(b[1]), k))
    ox, oy = lerp(a[2], b[2], k), lerp(a[3], b[3], k)
    cx, cy = mx + ox, my + oy
    if 16.4 < t < 20.4:                                                       # look across to the one without a rope
        wgt = smoothstep((t - 16.6) / 0.8) * (1.0 - smoothstep((t - 19.4) / 0.9))
        lp = lone_pose(t)["pelvis"]
        cx = lerp(cx, (mx + lp[0]) / 2 + 40, wgt)
        cy = lerp(cy, (my + lp[1]) / 2 - 70, wgt)
    return (cx, cy, z)


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_TAUT, 8.0), (10.1, 6.0), (T_BTAUT, 8.0), (T_END, 5.0)):
        if t >= tt and t - tt < 1.2:
            e = amp * math.exp(-(t - tt) * 7.0)
            sx += e * math.sin((t - tt) * 43.0)
            sy += e * math.cos((t - tt) * 37.0)
    return sx, sy


def spray(ctx, p, t, a=1.0):
    """snow thrown up under a sliding body"""
    f = p["fL"]
    for i in range(14):
        u = (t * 3.0 + hn(i + 7)) % 1.0
        ctx.set_source_rgba(1, 1, 1, 0.7 * (1 - u) * a)
        ctx.arc(f[0] - 10 - 50 * u * hn(i) + 18 * hn(i + 3), f[1] - 6 - 36 * u * hn(i + 2), 3.5 * (1 - u * 0.6), 0, 2 * math.pi)
        ctx.fill()


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    mountains(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world(ctx, t, cam)
    crowd(ctx, t)
    ha_pops(ctx, t)
    pa, pb = you_pose(t), bro_pose(t)
    if t > 16.0:
        pl = lone_pose(t)
        ea.draw_char(ctx, pl, "E", t, 0.55, flat=(140, 148, 165))
        if t > T_LSLIP + 0.2:
            spray(ctx, pl, t, a=1.0 - smoothstep((t - 19.0) / 0.6))
        la = smoothstep((t - 16.6) / 0.4) * (1.0 - smoothstep((t - 20.2) / 0.6))
        tag(ctx, pl, "ALONE", la)
    ea.draw_char(ctx, pb, "E", t)
    draw_rope(ctx, pa, pb, t)
    ea.draw_char(ctx, pa, "A", t)
    if T_SLIDE0 < t < T_TAUT + 0.3:
        spray(ctx, pa, t, a=1.0 - smoothstep((t - T_TAUT) / 0.3))
    if T_BSLIP < t < T_BUP:
        spray(ctx, pb, t, a=0.8)
    ta = smoothstep((t - 0.2) / 0.4) * (1.0 - smoothstep((t - 22.8) / 0.6))
    tag(ctx, pa, "YOU", ta)
    tag(ctx, pb, "BRO", ta, up=(46.0 if abs(pa["pelvis"][0] - pb["pelvis"][0]) < 70 else 0.0))
    radial(ctx, (pa["pelvis"][0] + 20, pa["pelvis"][1] - 30), 150, (200, 220, 255), 0.12)
    ctx.restore()
    snow(ctx, t, cam)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    n = sum(1 for tr in RESCUE_T if t >= tr)
    a = smoothstep(prog(t, 0.2, 0.6))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "RESCUES", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    pulse = 1.0 + 0.25 * max((math.exp(-(t - tr) * 7.0) for tr in RESCUE_T if 0 <= t - tr < 1.0), default=0.0)
    text(c2, f"{n}", 84, 242, 84 * pulse, RED if n < 3 else CREAM, a, anchor="l", face="mono")
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    if t > 23.0:
        old_lines(c2, "THEY SAID WE'D FALL.", "WE HELD EACH OTHER.", ease_out_cubic(prog(t, 23.0, 23.6)), ease_out_cubic(prog(t, 23.6, 24.2)))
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


def motion_report():
    out = []
    for name, fn in (("YOU", you_pose), ("BRO", bro_pose)):
        prev, slip, st_, jumps, worst, wt = None, 0.0, 0.0, [], 0.0, 0.0
        for f in range(NF):
            t = f / FPS
            r = fn(t)
            cur = dict(p=r["pelvis"], L=r["fL"], R=r["fR"], pl=(r["plL"], r["plR"]))
            for k_ in ("fL", "fR"):
                d_ = math.hypot(r[k_][0] - r["pelvis"][0], r[k_][1] - r["pelvis"][1])
                if d_ > worst:
                    worst, wt = d_, t
            if prev:
                for kk, fl in (("L", 0), ("R", 1)):
                    if prev["pl"][fl] and cur["pl"][fl]:
                        d = math.hypot(cur[kk][0] - prev[kk][0], cur[kk][1] - prev[kk][1])
                        if d < 8 and d > slip:
                            slip, st_ = d, t
                dp = math.hypot(cur["p"][0] - prev["p"][0], cur["p"][1] - prev["p"][1])
                if dp > 14:
                    jumps.append((round(t, 2), round(dp, 1)))
            prev = cur
        out.append(f"{name}: planted-foot drift max {slip:.2f}px/frame (at {st_:.2f}s) | pelvis jumps >14px/frame: {jumps[:10]} | max foot reach {worst:.0f} at {wt:.2f}s (limit 80)")
    dmax, dmin = 0.0, 1e9
    for f in range(NF):
        t = f / FPS
        a, b = waist(you_pose(t)), waist(bro_pose(t))
        d = math.hypot(a[0] - b[0], a[1] - b[1])
        dmax, dmin = max(dmax, d), min(dmin, d)
    out.append(f"rope: waist distance {dmin:.0f}..{dmax:.0f} (length {ROPE_L:.0f})")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.4, 1.4, 2.2, 3.0, 4.0, 6.5, 9.0, 10.0, 11.0, 13.0, 14.9, 15.6, 17.6, 18.8, 20.0, 21.8, 23.6, 24.6]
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
    elif mode == "motion":
        motion_report()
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
