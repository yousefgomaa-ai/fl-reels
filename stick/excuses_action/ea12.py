#!/usr/bin/env python3
"""THE ESCALATOR STOPS - 'Easy rides end. Built stairs stay.'   17 s, 60 fps, silent.

Beats (same order as the reference, our own design):
  1  TALENT rides a moving escalator. HARD WORK stands at the foot of a huge concrete wall and hits it with a sledgehammer: blocks fly.
  2  Every strike turns the rubble into one glowing, numbered step; he climbs it as it forms and the wall shrinks ahead of him.
  3  The escalator rails turn red, it jolts and reverses: TALENT is carried back down while he runs up it.
  4  HARD WORK reaches the platform and breaks the last block. TALENT ends on the floor at the bottom.
  5  The old-system two serif lines over the last scene.

Swap against the reference: the escalator is the upper-LEFT lane, the stairs the lower-RIGHT lane. A derelict metro station instead of the grey hall.

  python3 ea12.py stills [t ...]  |  python3 ea12.py motion  |  python3 ea12.py render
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
import ea3
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, INK, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w, rrect)
from ea3 import stand_pose, post
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys
from ea5 import stair_pose

DUR = 17.0
NF = int(DUR * FPS)
OUT_NAME = "escalator_60fps.mp4"
QA = "qa12"

DX, DY, N = 52.0, 34.0, 16
M = DY / DX
TOP = -N * DY                       # -544: the platform
XE = N * DX                         # 832
DELTA = 440.0                       # the escalator lane sits this far to the LEFT of the stairs lane (swapped against the reference)
P = 0.92                            # one swing of the hammer
PH0 = 0.42                          # the video opens in the wind-up of the first swing
GOLD2 = (255, 205, 110)

_P0 = stair_pose(0.0, 0.0, DX, DY, 0.001, 0.0, hip=54.0, lean=0.2)
PEL0X = _P0["pelvis"][0]


# ===================================================================================================== the swing and the stairs
def cyc(t):
    c = (t + PH0 * P) / P
    i = int(math.floor(c))
    return i, c - i


def strike_t(i):
    return (i + 0.13) * P                       # the hammer lands at phase 0.55 of swing i


def step_c(t):
    """continuous count of cut layers: the wall front retreats one step the moment the hammer lands"""
    i, ph = cyc(t)
    return i + smoothstep((ph - 0.55) / 0.08)


def s_hw(t):
    i, ph = cyc(t)
    return min(float(N), i + smoothstep((ph - 0.62) / 0.34))


def built(t):
    return int(clamp(math.floor(step_c(t) + 0.5), 0, N)) if step_c(t) >= 0 else 0


def hammer_hands(ph):
    """hands (relative to the shoulder) and the handle angle through one swing"""
    keys = [(0.0, (30.0, 38.0), 70.0), (0.10, (22.0, 30.0), 40.0), (0.50, (-16.0, -52.0), -115.0), (0.58, (48.0, 22.0), 20.0), (0.72, (36.0, 34.0), 40.0), (1.0, (30.0, 38.0), 70.0)]
    for (p0, h0, a0), (p1, h1, a1) in zip(keys, keys[1:]):
        if ph <= p1:
            k = (ph - p0) / (p1 - p0)
            if p0 == 0.10:
                k = ease_in_out_sine(k)
            elif p0 == 0.50:
                k = k ** 0.6
            return (lerp(h0[0], h1[0], k), lerp(h0[1], h1[1], k)), lerp(a0, a1, k)
    return keys[-1][1], keys[-1][2]


def lean_sw(ph):
    return pw_keys([(0.0, 0.18), (0.10, 0.14), (0.50, -0.10), (0.58, 0.34), (0.72, 0.22), (1.0, 0.18)], ph)


def hero_pose(t):
    i, ph = cyc(t)
    hands, ang = hammer_hands(ph)
    lean = lean_sw(ph)
    if i < N:
        p = stair_pose(0.0, 0.0, DX, DY, s_hw(t), t, hip=54.0, lean=0.2)
    else:
        end = stair_pose(0.0, 0.0, DX, DY, N - 0.001, t, hip=54.0, lean=0.2)
        xt = end["pelvis"][0]
        p = stand_pose(xt, TOP, 0.18, "hang", math.sin(t * 6))
        k = smoothstep((t - (N - PH0 + 0.9) * P) / 0.3)
        p = blend_pose(end, p, k, planted=(k >= 1.0))
    if t > strike_t(N + 1) + 0.25:
        p["arms"] = "hang"
        p["lean"] = lerp(p["lean"], 0.04, smoothstep((t - strike_t(N + 1) - 0.25) / 0.5))
        return clamp_reach(p, 78.0), None
    L = lean
    sh = (p["pelvis"][0] + math.sin(L) * 55.0, p["pelvis"][1] - math.cos(L) * 55.0)
    mid = (sh[0] + hands[0], sh[1] + hands[1])
    p["lean"] = L
    p["arms"] = "given"
    p["hN"] = (mid[0] - 4.0, mid[1] + 3.0)
    p["hF"] = (mid[0] + 6.0, mid[1] - 3.0)
    return clamp_reach(p, 78.0), (mid, ang)


# ===================================================================================================== TALENT on the escalator
def esc_y(x):
    return -(x + DELTA) * M


def esc_x(t):
    if t <= 9.6:
        return -380.0 + 74.0 * t
    if t <= 10.0:
        return 330.0 + 12.0 * smoothstep((t - 9.6) / 0.4)
    u = clamp((t - 10.0) / 5.0)
    return lerp(342.0, -400.0, smoothstep(u))


def esc_state(t):
    """0 running (green), 1 failing (red)"""
    return 1.0 if t >= 6.6 else 0.0


def talent_pose(t):
    x = esc_x(t)
    if t < 9.6:
        arms = "shrug" if 2.4 < t < 3.4 else "hang"
        p = stand_pose(x, esc_y(x), 0.0, arms, math.sin(t * 5.0))
        p["fL"] = (x - 7, esc_y(x - 7) - 3)
        p["fR"] = (x + 10, esc_y(x + 10) - 3)
        return p
    if t < 10.4:                                                                   # the jolt
        k = smoothstep((t - 9.6) / 0.4)
        p = stand_pose(x, esc_y(x), lerp(0.0, 0.25, k) + 0.12 * math.sin(t * 30.0), "given", math.sin(t * 5.0))
        p["hN"] = (x + 30, p["pelvis"][1] - 20)
        p["hF"] = (x + 18, p["pelvis"][1] - 8)
        p["fL"] = (x - 7, esc_y(x - 7) - 3)
        p["fR"] = (x + 10, esc_y(x + 10) - 3)
        return p
    if t < 14.8:                                                                   # running up the way down
        s = (t - 10.4) * 3.4
        g = flat_gait(0.0, 0.0, s, 88.0, t, hip=62.0, lift=30.0, lean=0.30)
        dx_, dy_ = x - g["pelvis"][0], esc_y(x) - 0.0
        for k in ("pelvis", "fL", "fR"):
            g[k] = (g[k][0] + dx_, g[k][1] + dy_)
        g["plL"] = g["plR"] = False
        g = clamp_reach(g, 78.0)
        if t < 10.7:
            return blend_pose(talent_pose(10.39), g, smoothstep((t - 10.4) / 0.3), planted=False)
        return g
    # the fall at the foot of the escalator
    xf = esc_x(14.8)
    base = flat_gait(0.0, 0.0, (14.8 - 10.4) * 3.4, 88.0, 14.8, hip=62.0, lift=30.0, lean=0.30)
    dx_ = xf - base["pelvis"][0]
    kf = smoothstep((t - 14.8) / 0.6)
    dy_ = lerp(esc_y(xf), 0.0, kf)
    for k in ("pelvis", "fL", "fR"):
        base[k] = (base[k][0] + dx_, base[k][1] + dy_)
    base["plL"] = base["plR"] = False
    low = stand_pose(xf - 10.0, 0.0, 0.70, "knees", math.sin(t * 3.0), slump=0.6)
    low["plL"] = low["plR"] = False
    return blend_pose(base, low, smoothstep((t - 14.8) / 0.6), planted=False)


# ===================================================================================================== the world
def bg(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.015, 0.045, 0.060)
    g.add_color_stop_rgb(0.55, 0.035, 0.085, 0.105)
    g.add_color_stop_rgb(1, 0.020, 0.040, 0.055)
    ctx.set_source(g)
    ctx.paint()
    # tiled wall, in screen space with a light parallax
    off_x, off_y = cx * z * 0.35, cy * z * 0.35
    ctx.set_source_rgba(0.55, 0.85, 0.85, 0.045)
    ctx.set_line_width(2)
    for xx in range(-90, W + 120, 90):
        x = xx - (off_x % 90)
        ctx.move_to(x, 0)
        ctx.line_to(x, H)
        ctx.stroke()
    for yy in range(-90, H + 120, 90):
        y = yy - (off_y % 90)
        ctx.move_to(0, y)
        ctx.line_to(W, y)
        ctx.stroke()
    # concrete pillars with a warm work light each
    for k in range(-1, 4):
        px = (k * 420 + 120) - (cx * z * 0.5) % 420 * 1.0
        ctx.set_source_rgba(0.02, 0.03, 0.04, 0.85)
        ctx.rectangle(px - 40, 0, 80, H)
        ctx.fill()
        ctx.set_source_rgba(0.5, 0.75, 0.8, 0.06)
        ctx.rectangle(px - 40, 0, 6, H)
        ctx.fill()
    # fluorescent tubes on the ceiling, one of them failing
    for k in range(5):
        x = 40 + k * 230
        fl = 1.0 if k != 2 else (0.35 + 0.65 * (math.sin(t * 23.0) > 0.2))
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.85, 1.0, 1.0, 0.9 * fl)
        ctx.rectangle(x, 22, 150, 8)
        ctx.fill()
        gr = cairo.LinearGradient(0, 30, 0, 700)
        gr.add_color_stop_rgba(0, 0.6, 0.95, 1.0, 0.16 * fl)
        gr.add_color_stop_rgba(1, 0.6, 0.95, 1.0, 0.0)
        ctx.set_source(gr)
        ctx.move_to(x, 30)
        ctx.line_to(x + 150, 30)
        ctx.line_to(x + 270, 700)
        ctx.line_to(x - 120, 700)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    for i in range(34):
        ctx.set_source_rgba(0.9, 1.0, 1.0, 0.06 + 0.10 * hn(i + 7))
        ctx.arc((hn(i) * W + 8 * t) % W, (hn(i + 100) * H + 14 * math.sin(t * 0.6 + i)) % H, 1.3 + 1.6 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def floor_world(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 80, cx + W / (2 * z) + 80
    gg = cairo.LinearGradient(0, 0, 0, 700)
    gg.add_color_stop_rgb(0, 0.20, 0.25, 0.30)
    gg.add_color_stop_rgb(0.2, 0.09, 0.12, 0.16)
    gg.add_color_stop_rgb(1, 0.02, 0.03, 0.05)
    ctx.set_source(gg)
    ctx.rectangle(xl, 0, xr - xl, 1600)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.25)                                               # tile seams
    ctx.set_line_width(2)
    for xx in range(int(xl // 120) * 120, int(xr) + 120, 120):
        ctx.move_to(xx, 0)
        ctx.line_to(xx - 70, 400)
        ctx.stroke()
    ctx.set_source_rgba(1.0, 0.82, 0.25, 0.85)                                       # the yellow safety line
    ctx.rectangle(xl, 14, xr - xl, 5)
    ctx.fill()
    ctx.set_source_rgba(0.9, 1.0, 1.0, 0.55)
    ctx.set_line_width(2.4)
    ctx.move_to(xl, 0)
    ctx.line_to(xr, 0)
    ctx.stroke()
    ctx.save()                                                                        # the escalator's light pooled on the wet floor
    ctx.set_operator(cairo.OPERATOR_ADD)
    st_ = (1.0, 0.2, 0.15) if esc_state(t) else (0.3, 1.0, 0.55)
    radial(ctx, (-DELTA + 40, 60), 260, tuple(int(c * 255) for c in st_), 0.20)
    radial(ctx, (60, 70), 320, GOLD2, 0.10 * smoothstep(t / 2.0))
    ctx.restore()


def back_platform(ctx, t, cam):
    """the upper landing: where the escalator ends and the stairs end"""
    x0 = XE - DELTA - 30
    gg = cairo.LinearGradient(0, TOP, 0, TOP + 460)
    gg.add_color_stop_rgb(0, 0.30, 0.36, 0.40)
    gg.add_color_stop_rgb(0.25, 0.14, 0.18, 0.22)
    gg.add_color_stop_rgb(1, 0.03, 0.04, 0.06)
    ctx.set_source(gg)
    ctx.rectangle(x0, TOP, 2400, 1700)
    ctx.fill()
    ctx.set_source_rgba(0.9, 1.0, 1.0, 0.65)
    ctx.set_line_width(3)
    ctx.move_to(x0, TOP)
    ctx.line_to(x0 + 2400, TOP)
    ctx.stroke()
    ctx.set_source_rgba(1.0, 0.82, 0.25, 0.85)
    ctx.rectangle(x0, TOP + 14, 2400, 5)
    ctx.fill()
    ctx.set_source_rgba(0.7, 0.9, 0.95, 0.10)                                         # tiles on the platform's front
    ctx.set_line_width(2)
    for xx in range(int(x0) + 60, int(x0) + 2400, 120):
        ctx.move_to(xx, TOP + 24)
        ctx.line_to(xx, TOP + 700)
        ctx.stroke()
    for yy in range(int(TOP) + 90, int(TOP) + 700, 90):
        ctx.move_to(x0, yy)
        ctx.line_to(x0 + 2400, yy)
        ctx.stroke()
    for q in range(3):                                                                # lit poster frames on the far wall
        px_, py_ = XE - DELTA + 120 + q * 230, TOP - 430
        ctx.set_source_rgb(0.02, 0.05, 0.07)
        ctx.rectangle(px_, py_, 140, 200)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.35 + 0.2 * q, 0.75 - 0.15 * q, 0.95, 0.22)
        ctx.rectangle(px_ + 8, py_ + 8, 124, 184)
        ctx.fill()
        ctx.restore()
    bx_ = XE + 200.0                                                                  # a bench
    ctx.set_source_rgb(0.08, 0.08, 0.10)
    ctx.rectangle(bx_, TOP - 40, 150, 10)
    ctx.fill()
    ctx.rectangle(bx_ + 14, TOP - 30, 8, 30)
    ctx.rectangle(bx_ + 128, TOP - 30, 8, 30)
    ctx.fill()
    ctx.set_source_rgb(0.04, 0.08, 0.10)                                              # a station clock
    ctx.arc(XE + 560.0, TOP - 360.0, 46, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.9, 1.0, 1.0, 0.85)
    ctx.set_line_width(3)
    ctx.arc(XE + 560.0, TOP - 360.0, 46, 0, 2 * math.pi)
    ctx.stroke()
    ang_ = t * 0.6
    ctx.move_to(XE + 560.0, TOP - 360.0)
    ctx.line_to(XE + 560.0 + 34 * math.sin(ang_), TOP - 360.0 - 34 * math.cos(ang_))
    ctx.stroke()
    # the EXIT sign above the goal
    ex, ey = XE + 330.0, TOP - 330.0
    ctx.set_source_rgb(0.02, 0.10, 0.06)
    ea.rrect(ctx, ex - 80, ey - 30, 160, 60, 8)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (ex, ey), 190, (80, 255, 150), 0.40)
    ctx.restore()
    text(ctx, "EXIT", ex, ey + 14, 42, (130, 255, 175), 1.0, face="mono", stroke=False, track=6)


def escalator(ctx, t, cam):
    x0, x1 = -DELTA, XE - DELTA
    red = esc_state(t)
    off = esc_x(t)
    th = 74.0
    # the truss
    ctx.set_source_rgb(0.05, 0.06, 0.08)
    ctx.move_to(x0 - 30, esc_y(x0 - 30))
    ctx.line_to(x1 + 30, esc_y(x1 + 30))
    ctx.line_to(x1 + 30, esc_y(x1 + 30) + th)
    ctx.line_to(x0 - 30, esc_y(x0 - 30) + th)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.35, 0.42, 0.48, 0.7)
    ctx.set_line_width(2.4)
    ctx.move_to(x0 - 30, esc_y(x0 - 30))
    ctx.line_to(x1 + 30, esc_y(x1 + 30))
    ctx.stroke()
    pil_x = (x0 + x1) / 2
    ctx.set_source_rgb(0.07, 0.07, 0.09)                                              # a support pillar under the middle
    ctx.rectangle(pil_x - 20, esc_y(pil_x) + th - 4, 40, -esc_y(pil_x) - th + 6)
    ctx.fill()
    # the treads, travelling with the belt
    k0 = int(math.floor((x0 - off) / DX)) - 1
    for k in range(k0, k0 + int((x1 - x0) / DX) + 4):
        xa = k * DX + (off % DX) - (off % DX) + off - math.floor(off / DX) * DX + math.floor(off / DX) * DX
    ph = off % DX
    for k in range(-1, int((x1 - x0) / DX) + 2):
        xa = x0 + k * DX + ph
        if xa < x0 - 2 or xa + DX > x1 + 2:
            continue
        ya, yb = esc_y(xa), esc_y(xa + DX)
        ctx.set_source_rgb(0.26, 0.29, 0.34)
        ctx.move_to(xa, ya)
        ctx.line_to(xa + DX - 4, yb)
        ctx.line_to(xa + DX - 4, yb + 12)
        ctx.line_to(xa, ya + 12)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.82, 0.25, 0.95)                                    # the yellow edge of each tread
        ctx.set_line_width(5)
        ctx.move_to(xa, ya)
        ctx.line_to(xa + 16, esc_y(xa + 16))
        ctx.stroke()
    # balustrade: a glass panel, a coloured light strip, the black handrail
    hh = 92.0
    ctx.set_source_rgba(0.5, 0.75, 0.85, 0.10)
    ctx.move_to(x0, esc_y(x0))
    ctx.line_to(x1, esc_y(x1))
    ctx.line_to(x1, esc_y(x1) - hh)
    ctx.line_to(x0, esc_y(x0) - hh)
    ctx.close_path()
    ctx.fill()
    st = (1.0, 0.18, 0.12) if red else (0.30, 1.0, 0.55)
    blink = (0.55 + 0.45 * math.sin(t * 9.0)) if red and t < 10.0 else 1.0
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source_rgba(*st, 0.95 * blink)
    ctx.set_line_width(4)
    ctx.move_to(x0, esc_y(x0) + 30)
    ctx.line_to(x1, esc_y(x1) + 30)
    ctx.stroke()
    ctx.set_source_rgba(*st, 0.16 * blink)
    ctx.set_line_width(14)
    ctx.move_to(x0, esc_y(x0) + 30)
    ctx.line_to(x1, esc_y(x1) + 30)
    ctx.stroke()
    ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    ctx.set_line_width(13)
    ctx.move_to(x0 - 30, esc_y(x0 - 30) + 50 - hh)
    ctx.curve_to(x0 - 10, esc_y(x0) - hh - 24, x0, esc_y(x0) - hh, x0 + 30, esc_y(x0 + 30) - hh)
    ctx.line_to(x1 - 30, esc_y(x1 - 30) - hh)
    ctx.curve_to(x1, esc_y(x1) - hh, x1 + 10, esc_y(x1) - hh - 24, x1 + 30, esc_y(x1 + 30) - hh + 50)
    ctx.stroke()
    ctx.set_source_rgba(0.7, 0.8, 0.9, 0.35)                                          # a highlight sliding along the rail
    ctx.set_line_width(3)
    for q in range(6):
        px = x0 + ((q * 150.0 + off) % (x1 - x0))
        ctx.move_to(px, esc_y(px) - hh - 4)
        ctx.line_to(px + 26, esc_y(px + 26) - hh - 4)
        ctx.stroke()
    # a red emergency light at the foot, a spinning beacon at the top once it fails
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    gc = st
    radial(ctx, (x0 - 10, 8), 170, tuple(int(c * 255) for c in gc), (0.45 if red else 0.35) * (0.7 + 0.3 * blink))
    if red and t < 15.0:
        radial(ctx, (x1 + 10, esc_y(x1) - 120), 150, (255, 40, 30), 0.50 * (0.5 + 0.5 * math.sin(t * 8.0)))
    ctx.restore()
    if 9.6 < t < 10.5:                                                                # sparks at the jolt
        age = t - 9.6
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        for j in range(22):
            a = -math.pi * (0.1 + 0.8 * hn(j))
            v = 120 + 260 * hn(j + 5)
            px = off - 20 + math.cos(a) * v * age * 0.7
            py = esc_y(off) + 10 + math.sin(a) * v * age + 500 * age * age
            ctx.set_source_rgba(1.0, 0.8, 0.3, max(0.0, 1 - age / 0.9))
            ctx.arc(px, py, 2.4, 0, 2 * math.pi)
            ctx.fill()
        ctx.restore()


def stairs_world(ctx, t, cam):
    # the dark concrete spine the steps sit on
    ctx.set_source_rgb(0.05, 0.06, 0.08)
    ctx.move_to(-30, 0)
    ctx.line_to(XE + 30, TOP)
    ctx.line_to(XE + 30, TOP + 64)
    ctx.line_to(-30, 64)
    ctx.close_path()
    ctx.fill()
    for pxx in (180.0, 520.0):                                                         # posts under the stairs
        ctx.set_source_rgb(0.06, 0.06, 0.08)
        ctx.rectangle(pxx - 14, -pxx * M + 60, 28, pxx * M - 56)
        ctx.fill()
    nb = built(t)
    for k in range(1, N + 1):
        tk = strike_t(k - 1)
        age = t - tk
        if age < 0:
            continue
        a = ease_out_cubic(clamp(age / 0.35))
        xk = k * DX
        yk = -k * DY + (1 - a) * 46.0
        ctx.set_source_rgb(0.70, 0.66, 0.56)
        ctx.rectangle(xk, yk, DX + 0.6, 22)
        ctx.fill()
        ctx.set_source_rgb(0.28, 0.24, 0.22)
        ctx.rectangle(xk, yk + 22, DX + 0.6, 12)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        hot = 1.0 + 1.3 * max(0.0, 1 - age / 0.8)
        ctx.set_source_rgba(1.0, 0.82, 0.45, 0.85 * a)
        ctx.set_line_width(3.2)
        ctx.move_to(xk, yk)
        ctx.line_to(xk + DX, yk)
        ctx.stroke()
        radial(ctx, (xk + DX / 2, yk - 4), 64, GOLD2, 0.30 * hot * a)
        ctx.restore()
        text(ctx, str(k), xk + DX / 2, yk + 17, 15, (70, 50, 30), 0.9 * a, face="mono", stroke=False)


def wall(ctx, t, cam):
    c = step_c(t)
    cw = min(c, float(N))
    hgt = 70.0 + 450.0 * (1.0 - clamp(c / (N + 1.0))) ** 1.15
    wid = 86.0 + 96.0 * (1.0 - clamp(c / (N + 1.0)))
    xw = PEL0X + 138.0 + DX * cw
    last = strike_t(N + 1)
    if t > last + 0.05:
        return
    fade = 1.0 - clamp((t - last) / 0.05)

    def yb(x):
        return -(x * M) if x < XE else TOP
    base = yb(xw)
    ctx.save()
    ctx.translate(0, 0)
    x1 = xw + wid
    gc = cairo.LinearGradient(xw, base - hgt, x1, base)
    gc.add_color_stop_rgb(0, 0.62, 0.62, 0.60)
    gc.add_color_stop_rgb(1, 0.38, 0.38, 0.38)
    ctx.set_source(gc)
    ctx.move_to(xw, base)
    ctx.line_to(x1, yb(x1))
    ctx.line_to(x1, base - hgt)
    ctx.line_to(xw, base - hgt)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.save()
    ctx.clip()
    for q in range(60):                                                              # concrete blotches
        ctx.set_source_rgba(0, 0, 0, 0.06 + 0.10 * hn(q + 3))
        ctx.arc(xw + hn(q) * wid, base - hn(q + 40) * hgt, 8 + 22 * hn(q + 9), 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.35)                                               # form-work lines
    ctx.set_line_width(2)
    for yy in range(int(base - hgt) + 70, int(base), 70):
        ctx.move_to(xw, yy)
        ctx.line_to(x1, yy)
        ctx.stroke()
    # the exposed stone edge, which the hammer chips at
    for r in range(int(hgt // 24) + 1):
        for cc in range(2):
            ctx.set_source_rgb(0.34 + 0.2 * hn(r * 3 + cc), 0.30 + 0.15 * hn(r + cc * 7), 0.26)
            ctx.rectangle(xw + cc * 17, base - 24 * (r + 1), 16, 22)
            ctx.fill()
    ctx.restore()
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.set_line_width(2)
    ctx.move_to(xw, base - hgt)
    ctx.line_to(x1, base - hgt)
    ctx.stroke()
    ctx.restore()


def debris(ctx, t):
    for i in range(0, N + 2):
        ts = strike_t(i)
        age = t - ts
        if not (0 <= age < 1.0):
            continue
        cw = min(float(i), float(N))
        xw = PEL0X + 138.0 + DX * cw
        yb = -(xw * M) if xw < XE else TOP
        n = 26 if i == N + 1 else 11
        ctx.save()
        for q in range(n):
            vx = -(30 + 220 * hn(q + i * 7))
            vy = -(140 + 330 * hn(q * 3 + i * 11))
            px = xw + 10 + vx * age
            py = yb - 60 - 30 * hn(q + 5) + vy * age + 0.5 * 1000 * age * age
            sz = 9 + 17 * hn(q + i)
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(age * (4 + 8 * hn(q + 2)) * (1 if q % 2 else -1))
            g_ = 0.40 + 0.35 * hn(q + 9)
            ctx.set_source_rgba(g_, g_, g_ * 0.95, 1.0 - age)
            ctx.rectangle(-sz / 2, -sz / 2, sz, sz * 0.8)
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - age))
            ctx.rectangle(-sz / 2, -sz / 2, sz, 2.4)
            ctx.fill()
            ctx.restore()
        # a puff of dust and the impact ring
        ctx.set_source_rgba(0.75, 0.75, 0.72, 0.30 * (1 - age))
        ctx.arc(xw + 20 - 40 * age, yb - 50, 26 + 60 * age, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.95, 0.8, 0.9 * (1 - age / 0.5)) if age < 0.5 else None
        if age < 0.5:
            ctx.set_line_width(4 * (1 - age / 0.5))
            ctx.arc(xw, yb - 50, 18 + 160 * age / 0.5, 0, 2 * math.pi)
            ctx.stroke()
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (xw, yb - 50), 130, GOLD2, 0.9 * (1 - age / 0.35) if age < 0.35 else 0.0)
            ctx.restore()
        ctx.restore()


def draw_hammer(ctx, grip):
    if grip is None:
        return
    mid, ang = grip
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    b = (mid[0] - ux * 22, mid[1] - uy * 22)
    e = (mid[0] + ux * 80, mid[1] + uy * 80)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.30, 0.18, 0.10)
    ctx.set_line_width(8)
    ctx.move_to(*b)
    ctx.line_to(*e)
    ctx.stroke()
    ctx.save()
    ctx.translate(*e)
    ctx.rotate(a)
    ctx.set_source_rgb(0.20, 0.22, 0.26)
    rrect(ctx, -8, -17, 30, 34, 4)
    ctx.fill()
    ctx.set_source_rgba(0.8, 0.85, 0.95, 0.7)
    ctx.set_line_width(2)
    ctx.move_to(-6, -15)
    ctx.line_to(20, -15)
    ctx.stroke()
    ctx.restore()


# ===================================================================================================== camera + frame
def cam_of(t, pa, pt):
    ax, ay = pa["pelvis"]
    tx, ty = pt["pelvis"]
    cx, cy = lerp(tx, ax, 0.62) + 40.0, lerp(ty, ay, 0.62) - 110.0
    dx, dy = abs(ax - tx), abs(ay - ty)
    z = clamp(min(900.0 / (dx + 330.0), 1500.0 / (dy + 560.0)), 0.66, 1.25)
    k = smoothstep((t - 15.5) / 1.4)
    return (lerp(cx, 330.0, k), lerp(cy, -320.0, k), lerp(z, 0.72, k))


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    pa, grip = hero_pose(t)
    pt = talent_pose(t)
    cam = cam_of(t, pa, pt)
    cx, cy, z = cam
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    bg(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    floor_world(ctx, t, cam)
    back_platform(ctx, t, cam)
    escalator(ctx, t, cam)
    radial(ctx, (pt["pelvis"][0], pt["pelvis"][1] - 30), 120, (200, 240, 255), 0.10)
    parts_t = ea.draw_char(ctx, pt, "E", t)
    stairs_world(ctx, t, cam)
    wall(ctx, t, cam)
    radial(ctx, (pa["pelvis"][0] + 20, pa["pelvis"][1] - 30), 150, (255, 215, 150), 0.14)
    parts_a = ea.draw_char(ctx, pa, "A", t)
    draw_hammer(ctx, grip)
    debris(ctx, t)
    if 15.0 < t < 16.2:                                                              # TALENT's red ring on the floor
        k = smoothstep((t - 15.0) / 0.3)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.25, 0.2, 0.6 * k)
        ctx.set_line_width(4)
        ctx.save()
        ctx.translate(pt["pelvis"][0], 6)
        ctx.scale(1.0, 0.28)
        ctx.arc(0, 0, 90, 0, 2 * math.pi)
        ctx.stroke()
        ctx.restore()
        radial(ctx, (pt["pelvis"][0], 4), 160, (255, 50, 40), 0.35 * k)
        ctx.restore()
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    # name tags above the heads
    for nm, pp, parts in (("TALENT", pt, parts_t), ("HARD WORK", pa, parts_a)):
        sp = ea.w2s((parts["head"][0], parts["head"][1] - 40), (cx, cy, z, 0.0, 0.0, 0.0))
        if 40 < sp[0] < W - 40 and 150 < sp[1] < H - 160:
            text(c2, nm, sp[0], sp[1], 24, CREAM, 0.9, face="mono", track=5)
    n = built(t)
    a = smoothstep(prog(t, 0.1, 0.5))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "STEP", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{n}", 84, 242, 84, CREAM if n >= N else (255, 205, 110), a, anchor="l", face="mono")
    text(c2, f"/{N}", 84 + text_w(c2, f"{n}", 84, "mono") + 10, 242, 34, SAND, 0.9 * a, anchor="l", face="mono", track=4, stroke=False)
    if t > 14.3:
        ea3.old_lines(c2, "EASY RIDES END.", "BUILT STAIRS STAY.", ease_out_cubic(prog(t, 14.3, 14.8)), ease_out_cubic(prog(t, 15.5, 16.0)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts12", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts12"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    rep = []
    for name, fn in (("hard work", lambda t: hero_pose(t)[0]), ("talent", talent_pose)):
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
        rep.append(f"{name}: planted-foot drift max {slip:.2f}px/frame (at {st_:.2f}s) | pelvis jumps >14px/frame: {jumps[:8]} | max foot reach {worst:.0f} at {wt:.2f}s (limit 80)")
    s = "\n".join(rep)
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.1, 0.9, 2.5, 4.5, 6.8, 8.5, 10.3, 11.6, 13.0, 14.6, 15.8, 16.6]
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
        lst = os.path.join(HERE, "parts12", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
