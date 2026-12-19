#!/usr/bin/env python3
"""THE CHAIR - 'He pushed his boss up for 5 years. Then he let go.'  HIM pushes his BOSS (in an office chair) up a long ramp through the years, the boss
gets promoted at every landing, HIM slips and keeps going, at the top HIM lets go, the chair rolls all the way back down, HIM walks through the CEO door.
25 s, 60 fps, 1080x1920, silent.

  python3 ea21.py stills [t ...]  |  python3 ea21.py motion  |  python3 ea21.py render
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
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post, old_lines
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys, sit_pose
from ea19 import bubble
from ea20 import face

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "chair_60fps.mp4"
QA = "qa21"
PARTS = "parts21"

M = 0.30                                                    # ramp slope
A_RAMP = math.atan(M)
# (x0, x1, slope): ramps and landings, measured on the CHAIR x
SEG = [(-6000.0, -300.0, 0.0), (-300.0, 360.0, M), (360.0, 430.0, 0.0), (430.0, 850.0, M), (850.0, 920.0, 0.0), (920.0, 1220.0, M), (1220.0, 1290.0, 0.0),
       (1290.0, 1626.0, M), (1626.0, 6000.0, 0.0)]
LANDS = [395.0, 885.0, 1255.0]                              # landing centres (YEAR 2, 3, 4)
YEAR_X = [-120.0, 395.0, 885.0, 1255.0, 1560.0]
DOOR_X = 1650.0
CH_D = 118.0                                                # nominal hero pelvis behind the chair

# the events
T_SLIP, T_BACK, T_KNEEL, T_UP0, T_UP1 = 10.3, 10.9, 11.6, 11.9, 12.5
T_STOP, T_REL, T_ROLL = 16.6, 17.9, 17.95
T_CRASH = 21.3
T_WALK, T_DOOR, T_END = 22.5, 23.3, 25.0
ROLL_FROM, ROLL_TO = 1560.0, -1000.0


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


def slope_s(x):
    """slope smoothed over +-50 px so the chair tilts gradually at the landings"""
    ds = [-60.0 + 3.0 * i for i in range(41)]
    return sum(slope_at(x + d) for d in ds) / len(ds)


# ----------------------------------------------------------------------------------------------------------- chair x(t)
CK = [(0.0, -60.0), (4.0, 360.0), (4.6, 430.0), (8.6, 850.0), (9.2, 920.0), (T_SLIP, 1036.0), (T_BACK, 1005.0), (T_KNEEL, 1030.0), (T_UP1, 1075.0),
      (13.5, 1220.0), (14.1, 1290.0), (15.9, 1520.0), (T_STOP, 1560.0), (30.0, 1560.0)]


def x_chair(t):
    if t >= T_ROLL:
        u = t - T_ROLL
        a = (ROLL_FROM - ROLL_TO) / ((T_CRASH - T_ROLL - 0.35) ** 2 * 0.5)
        d = 6.0 * u * u * 0.0 + (14.0 * u + 0.5 * a * u * u) if u < T_CRASH - T_ROLL else (14.0 * (T_CRASH - T_ROLL) + 0.5 * a * (T_CRASH - T_ROLL) ** 2)
        return max(ROLL_FROM - d, ROLL_TO)
    return pw_keys(CK, t)


def level_of(t):
    """promotion level of the boss at time t"""
    lv = 0
    for i, xl in enumerate(LANDS):
        if t >= pw_time(xl):
            lv = i + 1
    if t >= T_STOP - 0.2:
        lv = 4
    if t >= T_ROLL:
        lv = 4
    return lv


def pw_time(x):
    """time at which the chair first reaches x on the way up"""
    for (t0, x0), (t1, x1) in zip(CK[:-1], CK[1:]):
        if x0 <= x <= x1 and x1 > x0:
            return t0 + (x - x0) / (x1 - x0) * (t1 - t0)
    return 1e9


def T_LAND(i):
    return pw_time(LANDS[i])


# ----------------------------------------------------------------------------------------------------------- geometry of the chair
def rot(a, x, y):
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


def chair_frame(t):
    xc = x_chair(t)
    a = math.atan(slope_s(xc))
    gc = ground_at(xc) * 0.0 + (ground_at(xc - 26.0) + ground_at(xc + 26.0)) / 2.0
    return xc, gc, a


def to_world(t, lx, ly):
    xc, gc, a = chair_frame(t)
    rx, ry = rot(a, lx, ly)
    return (xc + rx, gc + ry)


HANDLE = (-37.0, -98.0)


def handle(t):
    return to_world(t, *HANDLE)


def boss_pose(t):
    xc, gc, a = chair_frame(t)
    rolling = t >= T_ROLL
    lv = level_of(t)
    # sits back, relaxed; leans forward when shouting
    base = -4.0
    if T_SLIP - 0.1 < t < T_UP1:
        base = 12.0 * math.sin(t * 20.0) + 6.0                  # laughs, shakes
    lean0 = base
    if rolling:
        u = prog(t, T_ROLL, T_ROLL + 0.5)
        lean0 = lerp(-4.0, 26.0, u)
        if t >= T_CRASH:
            lean0 = 26.0 + 40.0 * (1 - math.exp(-(t - T_CRASH) * 9.0))
    slump = 0.0
    br = math.sin(t * 5.0)
    P = lambda lx, ly: to_world(t, lx, ly)
    pel = P(-8.0, -57.0)
    p = sit_pose(pel[0], pel[1], P(64.0, -80.0), P(80.0, -75.0), slump, br, lean0)
    p["lean"] = math.radians(lean0) - a
    p["arms"] = "given"
    sh = (pel[0] + math.sin(p["lean"]) * 50, pel[1] - math.cos(p["lean"]) * 50)
    head = (pel[0] + math.sin(p["lean"]) * 76, pel[1] - math.cos(p["lean"]) * 76)
    fw = (math.cos(p["lean"]), math.sin(p["lean"]))
    shout = (T_SLIP - 0.1 > t and (t * 1.0) % 2.0 < 0.9) or rolling
    if rolling and t < T_CRASH:                                   # arms flung up, reaching for the door
        p["hN"] = (sh[0] + 34 + 4 * math.sin(t * 30), sh[1] - 52 + 5 * math.sin(t * 26))
        p["hF"] = (sh[0] + 24 + 4 * math.sin(t * 27), sh[1] - 60)
    elif t >= T_CRASH:
        p["hN"] = (sh[0] + 24, sh[1] + 30)
        p["hF"] = (sh[0] + 14, sh[1] + 36)
    elif T_STOP <= t < T_ROLL:                                    # arms up: 'I made it!'
        k = smoothstep((t - T_STOP) / 0.25)
        p["hN"] = (sh[0] + lerp(26, 20, k), sh[1] + lerp(30, -58, k))
        p["hF"] = (sh[0] + lerp(14, 4, k), sh[1] + lerp(36, -62, k))
    else:                                                         # megaphone at the mouth / mug on the knee
        mouth = (head[0] + fw[0] * 18.0, head[1] + fw[1] * 18.0 + 6.0)
        k = 1.0 if shout else 0.0
        p["hN"] = (lerp(sh[0] + 26, mouth[0] - 4, k), lerp(sh[1] + 30, mouth[1] + 4, k))
        bh = (head[0] - fw[0] * 12.0 + 4.0, head[1] - fw[1] * 12.0 + 10.0)
        p["hF"] = bh
        if k < 0.5:
            p["hN"] = (bh[0] + 5.0, bh[1] + 3.0)
    p["skin"] = (46, 54, 84)
    return p


# ----------------------------------------------------------------------------------------------------------- the hero
SL = 40.0
LEAN_PUSH = 0.78


def hero_x_for(hx, hy, lean, pel_dy, reach=50.0):
    """pelvis x so that the shoulder is `reach` from the handle; pel_dy = pelvis height above the ground under it"""
    lo, hi = hx - 220.0, hx - 40.0
    for _ in range(40):
        mid = (lo + hi) / 2
        pel = (mid, ground_at(mid) - pel_dy)
        sh = (pel[0] + math.sin(lean) * 50, pel[1] - math.cos(lean) * 50)
        d = math.hypot(hx - sh[0], hy - sh[1])
        if d > reach:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def hands_to(p, hn_, hf_):
    p["arms"] = "given"
    p["hN"], p["hF"] = hn_, (hn_[0] - 3, hn_[1] + 3)
    return p


def push_pose(t):
    hx, hy = handle(t)
    xh = hero_x_for(hx, hy, LEAN_PUSH, 66.0)
    off = -4000.0
    s = (xh - off) / SL - 0.5
    p = flat_gait(off, 0.0, s, SL, t, hip=66.0, lift=10.0, lean=LEAN_PUSH, ysw=ground_at)
    p["pelvis"] = (p["pelvis"][0], p["pelvis"][1] + 0.0)
    p["breath"] = math.sin(t * 12.0)
    hands_to(p, (hx, hy), (hx, hy))
    return p


def kneel_pose(t, slump=0.0):
    hx, hy = handle(t)
    lean = 0.95
    xh = hero_x_for(hx, hy, lean, 44.0, 46.0)
    g = ground_at(xh)
    p = sit_pose(xh, g - 44.0, (xh - 30, ground_at(xh - 30) - 3), (xh + 2, g - 3), 0.0, math.sin(t * 9), 0.0)
    p["lean"] = lean
    p["kind"] = "sit"
    hands_to(p, (hx, hy), (hx, hy))
    return p


def hang_hands(p):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
    return (sh[0] + 6, sh[1] + 50), (sh[0] - 2, sh[1] + 52)


def wk(x, t, lean=0.10, hip=71.0):
    s = (x - -4000.0) / 62.0
    p = flat_gait(-4000.0, 0.0, s, 62.0, t, hip=hip, lift=14.0, lean=lean, ysw=ground_at)
    p["arms"] = "swing"
    return clamp_reach(p, 78.0)


X_STAND = 1418.0


def hero_pose(t):
    if t < T_SLIP:
        return push_pose(t)
    if t < T_KNEEL:
        k = smoothstep((t - T_SLIP) / 0.22)
        return blend_pose(push_pose(t), kneel_pose(t), k, planted=(k > 0.97))
    if t < T_UP1:
        k = smoothstep((t - T_UP0) / (T_UP1 - T_UP0)) if t > T_UP0 else 0.0
        return blend_pose(kneel_pose(t), push_pose(t), k, planted=(k > 0.97))
    if t < T_STOP:
        return push_pose(t)
    if t < T_REL:                                                  # stops, straightens up, looks at his hands
        hx, hy = handle(T_STOP)
        k = smoothstep((t - T_STOP) / 0.5)
        stand = stand_pose(X_STAND, ground_at(X_STAND), 0.10, "hang", math.sin(t * 9.0))
        pp = push_pose(T_STOP)
        p = blend_pose(pp, stand, k, planted=(k > 0.97))
        kk = smoothstep((t - 17.35) / 0.5)
        hn_, hf_ = hang_hands(p)
        hN = (lerp(hx, hn_[0], kk), lerp(hy, hn_[1], kk))
        hands_to(p, hN, hN)
        return p
    if t < T_WALK:
        p = stand_pose(X_STAND, ground_at(X_STAND), 0.10, "hang", math.sin(t * 6.0))
        return p
    u = smoothstep((t - T_WALK) / 0.3)
    x = lerp(X_STAND, X_STAND, 0.0) + max(0.0, (t - T_WALK)) * 160.0
    x = min(x, DOOR_X - 10.0)
    return blend_pose(stand_pose(X_STAND, ground_at(X_STAND), 0.10, "hang", math.sin(t * 6.0)), wk(x, t), u, planted=(u > 0.97))


def hero_expr(t):
    if t < T_SLIP - 0.1:
        return "determined" if t > 1.2 else "worried"
    if t < T_UP1:
        return "sad"
    if t < T_STOP:
        return "determined"
    if t < T_REL:
        return "worried" if t < 17.3 else "determined"
    if t < T_CRASH:
        return "determined"
    return "happy" if t > T_DOOR else "determined"


def boss_expr(t):
    if T_SLIP - 0.1 < t < T_UP1:
        return "laugh"
    if t >= T_ROLL:
        return "shocked"
    if t >= T_STOP:
        return "happy"
    return "angry" if (t % 2.0) < 0.9 else "happy"


# ----------------------------------------------------------------------------------------------------------- the world
SKY_SEED = [(hn(i * 3 + 1), hn(i * 3 + 2), hn(i * 3 + 3)) for i in range(80)]


def city(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.05, 0.07, 0.16)
    g.add_color_stop_rgb(0.55, 0.12, 0.13, 0.26)
    g.add_color_stop_rgb(1.0, 0.30, 0.20, 0.28)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    for layer, (par, col_, hmax, base) in enumerate(((0.12, (0.13, 0.15, 0.28), 520, 1500), (0.28, (0.09, 0.10, 0.20), 700, 1650))):
        ox = -cx * par
        oy = -cy * par * 0.6
        x = -400 + (ox % 190) - 190
        i = int((ox - (ox % 190)) / 190)
        k = 0
        while x < W + 200:
            hh = 160 + hmax * hn(layer * 50 + ((k - i) % 40))
            ww = 130 + 60 * hn(layer * 70 + 3 + ((k - i) % 40))
            ctx.set_source_rgb(*col_)
            ctx.rectangle(x, base + oy - hh, ww, hh + 900)
            ctx.fill()
            for wy in range(0, int(hh) - 30, 34):                 # lit windows
                for wx in range(10, int(ww) - 14, 28):
                    if hn(layer * 90 + k * 13 + wy + wx) > 0.55:
                        ctx.set_source_rgba(1.0, 0.82, 0.45, 0.55)
                        ctx.rectangle(x + wx, base + oy - hh + 14 + wy, 12, 17)
                        ctx.fill()
            x += ww + 40
            k += 1


def structure(ctx, t, cam):
    """glass curtain wall (mullions), the ramp slab, carpet, handrail posts, year signs, landing doors"""
    cx, cy, z = cam
    x0, x1 = cx - 700 / z * 1.0, cx + 700 / z * 1.0
    # mullions
    ctx.set_source_rgba(0.04, 0.05, 0.09, 0.82)
    k0 = int(math.floor((x0 - 40) / 300.0))
    for k in range(k0, k0 + int((x1 - x0) / 300.0) + 3):
        ctx.rectangle(k * 300.0, -1800, 14, 3600)
        ctx.fill()
    for yy in range(-1500, 1500, 340):
        ctx.rectangle(x0 - 40, yy, x1 - x0 + 80, 12)
        ctx.fill()
    # slab + carpet
    xs = [x0 - 60 + i * 30.0 for i in range(int((x1 - x0 + 120) / 30.0) + 2)]
    ctx.move_to(xs[0], ground_at(xs[0]))
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.line_to(xs[-1], ground_at(xs[-1]) + 3000)
    ctx.line_to(xs[0], ground_at(xs[0]) + 3000)
    ctx.close_path()
    ctx.set_source_rgb(0.10, 0.11, 0.17)
    ctx.fill()
    ctx.move_to(xs[0], ground_at(xs[0]))                                        # carpet strip
    for x in xs:
        ctx.line_to(x, ground_at(x))
    for x in reversed(xs):
        ctx.line_to(x, ground_at(x) + 14)
    ctx.close_path()
    ctx.set_source_rgb(0.55, 0.13, 0.17)
    ctx.fill()
    ctx.move_to(xs[0], ground_at(xs[0]))
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.set_source_rgba(1, 0.86, 0.60, 0.9)
    ctx.set_line_width(3)
    ctx.stroke()
    # step lines on the ramp
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(2)
    for x in range(int(x0 // 60) * 60, int(x1) + 60, 60):
        ctx.move_to(x, ground_at(x) + 2)
        ctx.line_to(x, ground_at(x) + 14)
        ctx.stroke()
    # rail (behind the characters)
    ctx.set_source_rgba(0.85, 0.68, 0.30, 0.9)
    ctx.set_line_width(6)
    ctx.move_to(xs[0], ground_at(xs[0]) - 118)
    for x in xs:
        ctx.line_to(x, ground_at(x) - 118)
    ctx.stroke()
    ctx.set_line_width(4)
    for x in range(int(x0 // 90) * 90, int(x1) + 90, 90):
        ctx.move_to(x, ground_at(x) - 118)
        ctx.line_to(x, ground_at(x))
        ctx.stroke()


def landing_doors(ctx, t):
    for i, xl in enumerate(LANDS):
        y = ground_at(xl)
        ctx.set_source_rgba(0.95, 0.80, 0.45, 0.10)
        ea.rrect(ctx, xl - 120, y - 280, 240, 280, 10)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.80, 0.45, 0.55)
        ctx.set_line_width(5)
        ea.rrect(ctx, xl - 120, y - 280, 240, 280, 10)
        ctx.stroke()
        passed = t >= T_LAND(i) and t < T_ROLL
        after = t >= T_ROLL
        for j, dx in enumerate((-62.0, -8.0, 50.0)):
            bob = (5.0 * abs(math.sin(t * 10.0 + j * 1.7))) if (passed and t < T_LAND(i) + 1.6) else 0.0
            up = (t >= T_LAND(i) - 0.5 and t < T_LAND(i) + 1.6) or (after and (xl > x_chair(t) - 60 and xl < x_chair(t) + 400))
            arms = "victory" if (t >= T_LAND(i) - 0.5 and t < T_LAND(i) + 1.6) else ("jump" if (after and abs(xl - x_chair(t)) < 520) else "hang")
            p = stand_pose(xl + dx, y - bob, 0.04, arms, math.sin(t * 5 + j))
            ea.draw_char(ctx, p, "E", t, 0.0, flat=(72, 82, 108))


def year_signs(ctx, t):
    for i, xs_ in enumerate(YEAR_X):
        y = ground_at(xs_) - 300
        ctx.save()
        ctx.translate(xs_, y)
        ctx.rotate((-0.03, 0.04, -0.02, 0.03, -0.04)[i])
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ea.rrect(ctx, -92 + 6, -38 + 8, 184, 76, 6)
        ctx.fill()
        ctx.set_source_rgb(0.98, 0.96, 0.90)
        ea.rrect(ctx, -92, -38, 184, 76, 6)
        ctx.fill()
        ctx.set_source_rgba(0.9, 0.85, 0.6, 0.9)
        ctx.rectangle(-20, -48, 40, 18)
        ctx.fill()
        text(ctx, f"YEAR {i + 1}", 0, 12, 46, (30, 30, 44), 1.0, "c", False, "cond")
        ctx.restore()


def door_ceo(ctx, t):
    """the CEO door at the top: opens with light when the hero arrives"""
    y = ground_at(DOOR_X)
    u = smoothstep((t - T_DOOR) / 0.9)
    ctx.save()
    ctx.translate(DOOR_X, y)
    ctx.set_source_rgb(0.30, 0.22, 0.10)
    ea.rrect(ctx, -86, -330, 172, 330, 8)
    ctx.fill()
    if u > 0.0:
        g = cairo.LinearGradient(0, -330, 0, 0)
        g.add_color_stop_rgba(0, 1.0, 0.95, 0.75, 1.0)
        g.add_color_stop_rgba(1, 1.0, 0.82, 0.45, 1.0)
        ctx.set_source(g)
        ea.rrect(ctx, -74, -318, 148, 318, 6)
        ctx.fill()
        # the door leaf swings open (narrow panel on the left, squashed)
        wd = 148.0 * (1.0 - u * 0.86)
        ctx.set_source_rgb(0.48, 0.32, 0.12)
        ctx.rectangle(-74, -318, wd, 318)
        ctx.fill()
    else:
        ctx.set_source_rgb(0.48, 0.32, 0.12)
        ctx.rectangle(-74, -318, 148, 318)
        ctx.fill()
        ctx.set_source_rgba(1, 0.86, 0.5, 0.85)
        ctx.arc(52, -150, 8, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(0.85, 0.68, 0.30)
    ea.rrect(ctx, -70, -392, 140, 50, 8)
    ctx.fill()
    text(ctx, "CEO", 0, -354, 46, (40, 28, 10), 1.0, "c", False, "cond", 4.0)
    ctx.restore()
    if u > 0.0:
        radial(ctx, (DOOR_X, y - 160), 420, (255, 230, 150), 0.30 * u)


# ----------------------------------------------------------------------------------------------------------- the chair, drawn in its own frame
def draw_chair(ctx, t, gold=False):
    xc, gc, a = chair_frame(t)
    ctx.save()
    ctx.translate(xc, gc)
    ctx.rotate(-a)
    metal = (0.62, 0.64, 0.72)
    seat = (0.86, 0.70, 0.26) if gold else (0.18, 0.20, 0.28)
    # base + wheels
    spin = (xc / 9.0) % (2 * math.pi)
    ctx.set_source_rgb(0.08, 0.08, 0.12)
    ctx.set_line_width(7)
    ctx.move_to(-30, -13)
    ctx.line_to(30, -13)
    ctx.stroke()
    ctx.move_to(0, -13)
    ctx.line_to(0, -42)
    ctx.stroke()
    for wx in (-30.0, 30.0):
        ctx.set_source_rgb(0.05, 0.05, 0.08)
        ctx.arc(wx, -10, 10, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.55, 0.57, 0.65)
        ctx.arc(wx, -10, 3.5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_line_width(2)
        ctx.move_to(wx, -10)
        ctx.line_to(wx + 8 * math.cos(spin), -10 + 8 * math.sin(spin))
        ctx.stroke()
    # rolling desk in front: the boss puts his feet up on it
    dk = (0.86, 0.70, 0.26) if gold else (0.36, 0.22, 0.12)
    ctx.set_source_rgb(0.08, 0.08, 0.12)
    ctx.set_line_width(7)
    ctx.move_to(30, -13)
    ctx.line_to(130, -13)
    ctx.stroke()
    for wx in (70.0, 126.0):
        ctx.set_source_rgb(0.05, 0.05, 0.08)
        ctx.arc(wx, -10, 10, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.55, 0.57, 0.65)
        ctx.arc(wx, -10, 3.5, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(*dk)
    ea.rrect(ctx, 44, -72, 100, 9, 3)
    ctx.fill()
    ctx.rectangle(50, -64, 7, 52)
    ctx.fill()
    ctx.rectangle(130, -64, 7, 52)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.22, 0.30)                            # laptop
    ctx.move_to(92, -72)
    ctx.line_to(116, -72)
    ctx.line_to(110, -100)
    ctx.line_to(94, -100)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.5, 0.8, 1.0, 0.8)
    ctx.move_to(97, -75)
    ctx.line_to(112, -75)
    ctx.line_to(108, -96)
    ctx.line_to(96, -96)
    ctx.close_path()
    ctx.fill()
    # seat cushion + back
    ctx.set_source_rgb(*seat)
    ea.rrect(ctx, -42, -52, 78, 16, 8)
    ctx.fill()
    ctx.set_source_rgb(*seat)
    ctx.move_to(-44, -48)
    ctx.line_to(-30, -48)
    ctx.line_to(-24, -160)
    ctx.line_to(-48, -162)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    ctx.move_to(-44, -50)
    ctx.line_to(-38, -50)
    ctx.line_to(-34, -158)
    ctx.line_to(-47, -160)
    ctx.close_path()
    ctx.fill()
    # push handle
    ctx.set_source_rgb(*metal)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-46, HANDLE[1] + 2)
    ctx.line_to(-30, HANDLE[1] + 2)
    ctx.stroke()
    ctx.restore()


def draw_boss(ctx, p, t):
    """the suit is the body colour; the head, face, hat, glasses, cigar, chain, tie are added on top"""
    lv = level_of(t)
    ea.draw_char(ctx, p, "E", t)
    lean = p["lean"]
    pel = p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    fw = (math.cos(lean), math.sin(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ea.disc(ctx, head, 14.4, (232, 234, 240), 1.0, 2.3)
    # tie + chain
    sh = (N[0] - up[0] * 8, N[1] - up[1] * 8)
    ctx.set_source_rgb(0.85, 0.12, 0.16)
    tp = (sh[0] + fw[0] * 6, sh[1] + fw[1] * 6)
    ctx.move_to(*tp)
    ctx.line_to(tp[0] + fw[0] * 7 - up[0] * 2, tp[1] + fw[1] * 7 - up[1] * 2)
    ctx.line_to(tp[0] - up[0] * 30 + fw[0] * 4, tp[1] - up[1] * 30 + fw[1] * 4)
    ctx.line_to(tp[0] - up[0] * 4 - fw[0] * 2, tp[1] - up[1] * 4 - fw[1] * 2)
    ctx.close_path()
    ctx.fill()
    if lv >= 3:
        ctx.set_source_rgb(0.95, 0.78, 0.22)
        ctx.set_line_width(4)
        c0 = (sh[0] - up[0] * 6, sh[1] - up[1] * 6)
        ctx.arc(c0[0] + fw[0] * 4, c0[1] + fw[1] * 4, 15, 0, math.pi)
        ctx.stroke()
    face(ctx, p, boss_expr(t), t, "E")
    # sunglasses
    if lv >= 3:
        ctx.set_source_rgb(0.04, 0.04, 0.07)
        a_, b_ = P(0.5, 5.2), P(13.0, 5.2)
        ctx.set_line_width(7.5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(*a_)
        ctx.line_to(*b_)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.set_line_width(1.6)
        ctx.move_to(*P(2.0, 6.4))
        ctx.line_to(*P(5.0, 6.4))
        ctx.stroke()
    # hats
    if lv in (1, 2, 3):
        ctx.set_source_rgb(0.20, 0.20, 0.26)
        b0, b1 = P(-12, 10.5), P(14, 10.5)
        ctx.set_line_width(5)
        ctx.move_to(*b0)
        ctx.line_to(*b1)
        ctx.stroke()
        ctx.move_to(*P(-7, 10.5))
        ctx.line_to(*P(-6, 22))
        ctx.line_to(*P(8, 22))
        ctx.line_to(*P(9, 10.5))
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(0.85, 0.12, 0.16)
        ctx.move_to(*P(-7, 12.5))
        ctx.line_to(*P(9, 12.5))
        ctx.line_to(*P(9, 15))
        ctx.line_to(*P(-7, 15))
        ctx.close_path()
        ctx.fill()
    elif lv >= 4:
        ctx.set_source_rgb(0.96, 0.78, 0.22)
        ctx.move_to(*P(-11, 9))
        ctx.line_to(*P(-12, 25))
        ctx.line_to(*P(-6, 18))
        ctx.line_to(*P(-1, 27))
        ctx.line_to(*P(5, 18))
        ctx.line_to(*P(11, 25))
        ctx.line_to(*P(11, 9))
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(0.9, 0.2, 0.2)
        ctx.arc(*P(-1, 14), 2.2, 0, 2 * math.pi)
        ctx.fill()
    # cigar + smoke
    if lv >= 2:
        m = P(12.5, -5.5)
        ctx.set_source_rgb(0.45, 0.28, 0.12)
        ctx.set_line_width(4.2)
        ctx.move_to(*m)
        ctx.line_to(m[0] + fw[0] * 14, m[1] + fw[1] * 14)
        ctx.stroke()
        tipx, tipy = m[0] + fw[0] * 15, m[1] + fw[1] * 15
        ctx.set_source_rgb(1.0, 0.5, 0.15)
        ctx.arc(tipx, tipy, 2.6, 0, 2 * math.pi)
        ctx.fill()
        if t < T_ROLL:
            for i in range(5):
                u = (t * 0.7 + i / 5.0) % 1.0
                ctx.set_source_rgba(0.9, 0.9, 0.95, 0.40 * (1 - u))
                ctx.arc(tipx + 8 * math.sin(u * 6 + i) + 14 * u, tipy - 70 * u, 4 + 8 * u, 0, 2 * math.pi)
                ctx.fill()
    # megaphone / mug
    sh2 = (N[0] - up[0] * 5, N[1] - up[1] * 5)
    shout = p["hN"]
    mouth = P(14.0, -4.0)
    if t < T_STOP - 0.3 and (T_SLIP - 0.1 > t or t > T_UP1) and math.hypot(shout[0] - mouth[0], shout[1] - mouth[1]) < 40:
        ctx.set_source_rgb(0.92, 0.72, 0.18)
        c1 = shout
        ctx.move_to(c1[0] - fw[0] * 6 - up[0] * 7, c1[1] - fw[1] * 6 - up[1] * 7)
        ctx.line_to(c1[0] + fw[0] * 32 - up[0] * 22, c1[1] + fw[1] * 32 - up[1] * 22)
        ctx.line_to(c1[0] + fw[0] * 32 + up[0] * 22, c1[1] + fw[1] * 32 + up[1] * 22)
        ctx.line_to(c1[0] - fw[0] * 6 + up[0] * 7, c1[1] - fw[1] * 6 + up[1] * 7)
        ctx.close_path()
        ctx.fill()
    mug = to_world(t, 112.0, -68.0)
    if t < T_STOP:
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ea.rrect(ctx, mug[0] - 8, mug[1] - 18, 17, 20, 3)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ctx.set_line_width(2.6)
        ctx.arc(mug[0] + 11, mug[1] - 8, 5, -math.pi / 2, math.pi / 2)
        ctx.stroke()


def hero_head_fx(ctx, p, t):
    """sweat drops (more every year)"""
    lean = p["lean"]
    pel = p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    if t < T_STOP + 0.4:
        n = 3 + int(t / 4.0)
        for i in range(n):
            u = (t * 1.3 + hn(i) * 3.1 + i / n) % 1.0
            x = head[0] - 18 - 12 * u + 6 * hn(i + 9)
            y = head[1] - 14 + 44 * u * u
            ctx.set_source_rgba(0.55, 0.78, 1.0, 0.9 * (1 - u))
            ctx.arc(x, y, 3.2 * (1 - 0.4 * u), 0, 2 * math.pi)
            ctx.fill()


def tag(ctx, p, name, a=1.0, up=0.0):
    pel, lean = p["pelvis"], p["lean"]
    hx = pel[0] + math.sin(lean) * 55
    hy = pel[1] - math.cos(lean) * 55 - 80 - up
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


def puffs(ctx, p, t):
    """dust under the pushing feet"""
    if t >= T_STOP:
        return
    for f in (p["fL"], p["fR"]):
        for i in range(3):
            u = (t * 2.2 + hn(i + int(f[0]) % 7)) % 1.0
            ctx.set_source_rgba(0.85, 0.80, 0.75, 0.35 * (1 - u))
            ctx.arc(f[0] - 6 - 24 * u, f[1] - 2 - 10 * u, 3 + 6 * u, 0, 2 * math.pi)
            ctx.fill()


def promoted(ctx, t):
    for i in range(3):
        t0 = T_LAND(i)
        u = t - t0
        if 0 <= u < 1.4:
            xc, gc, a = chair_frame(t)
            k = smoothstep(u / 0.12) * (1.0 - smoothstep((u - 1.0) / 0.4))
            sc = 1.0 + 0.5 * math.exp(-u * 12.0)
            ctx.save()
            ctx.translate(xc + 10, ground_at(xc) - 300 - 24 * u)
            ctx.rotate(-0.12)
            ctx.scale(sc, sc)
            ctx.set_source_rgba(0.95, 0.76, 0.20, k)
            ea.rrect(ctx, -126, -30, 252, 60, 10)
            ctx.fill()
            ctx.set_source_rgba(0.45, 0.30, 0.05, k)
            ctx.set_line_width(3)
            ea.rrect(ctx, -120, -24, 240, 48, 7)
            ctx.stroke()
            text(ctx, "PROMOTED!", 0, 12, 42, (70, 44, 6), k, "c", False, "cond", 2.0)
            ctx.restore()


def crash_fx(ctx, t):
    if t < T_CRASH:
        return
    u = t - T_CRASH
    xc, gc, a = chair_frame(t)
    g = ground_at(xc)
    # a stack of file boxes is smashed
    if u < 0.12:
        pass
    for i in range(18):
        ang = -math.pi * (0.15 + 0.7 * hn(i + 3))
        sp = 220 + 330 * hn(i + 11)
        x = xc + 40 + math.cos(ang) * sp * u + 80 * hn(i)
        y = g - 40 + math.sin(ang) * sp * u + 700 * u * u
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(6.0 * u * (hn(i + 5) - 0.5) * 4)
        ctx.set_source_rgba(0.98, 0.97, 0.92, clamp(1.0 - u / 2.2))
        ctx.rectangle(-9, -12, 18, 24)
        ctx.fill()
        ctx.set_source_rgba(0.5, 0.55, 0.7, clamp(1.0 - u / 2.2))
        for k in range(3):
            ctx.rectangle(-6, -8 + k * 7, 12, 1.6)
            ctx.fill()
        ctx.restore()
    # the mug lands on the head
    pb = boss_pose(t)
    lean = pb["lean"]
    pel = pb["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    land = 0.75
    if u < land:
        s = u / land
        mx = lerp(xc + 30, head[0], s)
        my = lerp(head[1] + 260, head[1] - 34, s) - 4 * 220 * s * (1 - s) * 0 - 260 * math.sin(math.pi * s)
        ctx.save()
        ctx.translate(mx, my)
        ctx.rotate(6.0 * s)
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ea.rrect(ctx, -9, -10, 18, 20, 3)
        ctx.fill()
        ctx.restore()
    else:
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ea.rrect(ctx, head[0] - 9 + 8 * math.sin(u * 25) * math.exp(-(u - land) * 5), head[1] - 46, 18, 20, 3)
        ctx.fill()
        ctx.set_source_rgba(0.35, 0.22, 0.10, 0.85)               # coffee drips
        for i in range(3):
            d = clamp((u - land) * 1.4 - 0.1 * i)
            ctx.rectangle(head[0] - 7 + i * 7, head[1] - 28, 3.4, 26 * d)
            ctx.fill()
    # dizzy stars
    if u > 0.5:
        for i in range(3):
            ang = t * 5 + i * 2.09
            sx, sy = head[0] + 30 * math.cos(ang), head[1] - 56 + 8 * math.sin(ang)
            ctx.set_source_rgba(1.0, 0.9, 0.3, 0.95)
            ctx.save()
            ctx.translate(sx, sy)
            ctx.rotate(ang)
            ctx.move_to(0, -7)
            for k in range(1, 10):
                r = 7 if k % 2 == 0 else 3
                ctx.line_to(r * math.sin(k * math.pi / 5), -r * math.cos(k * math.pi / 5))
            ctx.close_path()
            ctx.fill()
            ctx.restore()


# ----------------------------------------------------------------------------------------------------------- camera
SHOTS = [(0.0, 17.95), (17.95, 21.3), (21.3, 22.6), (22.6, 25.1)]


def cam_of(t):
    if t < 17.95:
        ph = hero_pose(t)
        pb = boss_pose(t)
        mx = (ph["pelvis"][0] + pb["pelvis"][0]) / 2
        my = (ph["pelvis"][1] + pb["pelvis"][1]) / 2
        z = pw_keys([(0.0, 2.5), (1.2, 2.15), (9.5, 2.05), (10.3, 2.5), (12.4, 2.5), (13.2, 2.05), (16.0, 2.05), (16.8, 2.3), (17.95, 2.2)], t)
        ox = pw_keys([(0.0, 50.0), (16.0, 50.0), (17.95, 30.0)], t)
        return (mx + ox, my - 190.0, z)
    if t < 21.3:
        xc = x_chair(t)
        return (xc + 60.0, ground_at(xc) - 130.0, pw_keys([(17.95, 1.3), (19.4, 0.95), (21.3, 1.1)], t))
    if t < 22.6:
        xc = x_chair(T_CRASH + 0.4)
        return (xc + 80.0, ground_at(xc) - 200.0, 2.0)
    x = 1450.0
    return (x + 100.0 * smoothstep((t - 22.6) / 2.0), ground_at(1500.0) - 330.0, 1.8)


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_SLIP, 7.0), (T_CRASH, 16.0), (T_ROLL, 4.0)):
        if t >= tt and t - tt < 1.0:
            e = amp * math.exp(-(t - tt) * 7.0)
            sx += e * math.sin((t - tt) * 43.0)
            sy += e * math.cos((t - tt) * 37.0)
    if T_ROLL + 0.2 < t < T_CRASH:
        sx += 2.5 * math.sin(t * 70.0)
        sy += 2.5 * math.cos(t * 63.0)
    return sx, sy


def speed_lines(ctx, t):
    if not (T_ROLL + 0.2 < t < T_CRASH):
        return
    a = smoothstep((t - T_ROLL - 0.2) / 0.5) * (1.0 - smoothstep((t - T_CRASH + 0.2) / 0.2))
    ctx.set_source_rgba(1, 1, 1, 0.20 * a)
    ctx.set_line_width(3)
    for i in range(22):
        y = (hn(i + 40) * H)
        x = ((hn(i + 70) * W + t * 3200 * (0.6 + hn(i))) % (W + 300)) - 150
        L = 140 + 160 * hn(i + 100)
        ctx.move_to(x, y)
        ctx.line_to(x + L, y - L * 0.30)
        ctx.stroke()


def bubbles(ctx, t):
    ph = hero_pose(t)
    pb = boss_pose(t)
    head_b = (pb["pelvis"][0] + math.sin(pb["lean"]) * 76, pb["pelvis"][1] - math.cos(pb["lean"]) * 76)
    # FASTER! pops every 2 s while he pushes
    for k in range(0, 9):
        t0 = 0.25 + 2.0 * k
        if t0 < 9.8 or (t0 > 12.6 and t0 < T_STOP - 0.5):
            bubble(ctx, head_b[0] + 30, head_b[1] - 118, ("FASTER!", "FASTER!", "I SAID FASTER!", "FASTER!", "FASTER!")[k % 5], t0, t0 + 0.95, t, (-6.0, 28.0), 34)
    bubble(ctx, head_b[0] + 30, head_b[1] - 118, "HA HA HA!", T_SLIP + 0.2, T_UP0, t, (-6.0, 28.0), 34)
    bubble(ctx, head_b[0] + 30, head_b[1] - 118, "I MADE IT!", T_STOP + 0.15, T_REL - 0.1, t, (-6.0, 28.0), 34)
    bubble(ctx, head_b[0] + 30, head_b[1] - 120, "NOOOO!", T_ROLL + 0.3, T_CRASH - 0.15, t, (-6.0, 28.0), 40)


def dip(t):
    d = 1.0
    for tc in (17.95, 21.3, 22.6):
        if abs(t - tc) < 0.05:
            d = min(d, 0.25 + 0.75 * abs(t - tc) / 0.05)
    return d


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    city(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    structure(ctx, t, cam)
    year_signs(ctx, t)
    landing_doors(ctx, t)
    door_ceo(ctx, t)
    ph, pb = hero_pose(t), boss_pose(t)
    if t >= T_CRASH:                                                      # the stack of boxes the chair smashed into
        pass
    else:
        pass
    ctx.save()
    draw_chair(ctx, t, gold=(level_of(t) >= 4))
    ctx.restore()
    draw_boss(ctx, pb, t)
    puffs(ctx, ph, t)
    if t < T_WALK + 1.6 or True:
        ea.draw_char(ctx, ph, "A", t)
        face(ctx, ph, hero_expr(t), t, "A")
        hero_head_fx(ctx, ph, t)
    # hero's hands on the handle (drawn above the chair back)
    if t < T_REL - 0.5:
        hx, hy = handle(t)
        ctx.set_source_rgb(0.96, 0.96, 0.98)
        ctx.arc(hx, hy, 6.5, 0, 2 * math.pi)
        ctx.fill()
    promoted(ctx, t)
    crash_fx(ctx, t)
    bubbles(ctx, t)
    ta = smoothstep((t - 0.2) / 0.4) * (1.0 - smoothstep((t - 2.0) / 0.4))
    tag(ctx, ph, "HIM", ta)
    tag(ctx, pb, "BOSS", ta, up=0.0)
    radial(ctx, (ph["pelvis"][0] + 20, ph["pelvis"][1] - 30), 150, (255, 220, 160), 0.08)
    ctx.restore()
    speed_lines(ctx, t)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.55, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    if t > 23.4:
        old_lines(c2, "HE PUSHED THEM UP.", "THEN HE LET GO.", ease_out_cubic(prog(t, 23.4, 24.0)), ease_out_cubic(prog(t, 24.0, 24.6)))
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4) * dip(t)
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
    prev = None
    worst_reach, wt = 0.0, 0.0
    slip, st_ = 0.0, 0.0
    jumps = []
    for f in range(NF):
        t = f / FPS
        r = hero_pose(t)
        cur = dict(p=r["pelvis"], L=r["fL"], R=r["fR"], pl=(r["plL"], r["plR"]))
        for k_ in ("fL", "fR"):
            d_ = math.hypot(r[k_][0] - r["pelvis"][0], r[k_][1] - r["pelvis"][1])
            if d_ > worst_reach:
                worst_reach, wt = d_, t
        if prev:
            for kk, fl in (("L", 0), ("R", 1)):
                if prev["pl"][fl] and cur["pl"][fl]:
                    d = math.hypot(cur[kk][0] - prev[kk][0], cur[kk][1] - prev[kk][1])
                    if d < 8 and d > slip:
                        slip, st_ = d, t
            dp = math.hypot(cur["p"][0] - prev["p"][0], cur["p"][1] - prev["p"][1])
            if dp > 14 and not (T_ROLL <= t):
                jumps.append((round(t, 2), round(dp, 1)))
        prev = cur
    out.append(f"HIM: planted-foot drift max {slip:.2f}px/frame (at {st_:.2f}s) | pelvis jumps >14px/frame: {jumps[:10]} | max foot reach {worst_reach:.0f} at {wt:.2f}s (limit 80)")
    far, at = 0.0, 0.0
    for f in range(0, int(T_REL * FPS)):
        t = f / FPS
        r = hero_pose(t)
        if t > T_STOP + 0.3:
            continue
        sh = (r["pelvis"][0] + math.sin(r["lean"]) * 50, r["pelvis"][1] - math.cos(r["lean"]) * 50)
        hx, hy = handle(t)
        d = math.hypot(hx - sh[0], hy - sh[1])
        if d > far:
            far, at = d, t
    out.append(f"HIM: farthest shoulder-to-handle {far:.1f} at {at:.2f}s (arm reach 58)")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.0, 1.0, 2.5, 4.4, 6.5, 9.0, 10.5, 11.2, 12.2, 14.0, 16.0, 17.2, 18.3, 19.8, 21.2, 21.9, 23.4, 24.8]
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
