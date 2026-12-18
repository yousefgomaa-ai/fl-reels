#!/usr/bin/env python3
"""THE CLIMB - YOU and BRO climb a volcanic mountain while a grey crowd laughs at the base.  No rope: burning boulders roll down at them, the mountain splits
open, and each one saves the other (YOU yanks BRO up and they leap a boulder together; BRO lands the crack but YOU hangs from the lip and BRO pulls him up;
BRO tackles YOU flat as a boulder bounces over both).  Summit at sunrise.  25 s, 60 fps, silent.

  python3 ea17.py stills [t ...]  |  python3 ea17.py motion  |  python3 ea17.py render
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
import ea16 as R
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post, old_lines
from ea4 import blend_pose, clamp_reach, pw_keys, sit_pose
from ea16 import ground_at, slope_at, walk, lying, kneel

R.ICE = False
R.T_SLIDE0 = 1.55

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "climb_60fps.mp4"
QA = "qa17"
PARTS = "parts17"
RESCUE_T = [9.0, 14.2, 17.65]
T_END = 21.4
OFF = -250.0
BL = 0.22                                                       # blend time between script segments

# ---- the beats
T_HIT = 1.35
XG, G_END = 830.0, 190.0                                        # where the mountain splits and how wide it gets
T_CRACK0 = 11.8
LIP_X = XG + G_END
BR2 = 420.0                                                     # where BRO trips
ROCKS = [dict(t=T_HIT, x=-80.0, vx=-300.0, kind="hit", R=42.0), dict(t=9.4, x=432.0, vx=-330.0, kind="over", R=44.0), dict(t=17.95, x=1262.0, vx=-340.0, kind="over", R=46.0)]


def gap(t):
    return G_END * smoothstep((t - T_CRACK0) / 1.5) if t > T_CRACK0 else 0.0


# ----------------------------------------------------------------------------------------------------------- poses
def air(x0, x1, t, t0, dur, h, arms="jump"):
    u = clamp((t - t0) / dur)
    x = lerp(x0, x1, u)
    gy = lerp(ground_at(x0), ground_at(x1), u)
    lift = 4.0 * h * u * (1.0 - u)
    pel = (x, gy - 76.0 - lift)
    tuck = math.sin(math.pi * u)
    fL = (x - 14 - 8 * tuck, pel[1] + 52 - 14 * tuck)
    fR = (x + 16 + 10 * tuck, pel[1] + 44 - 10 * tuck)
    p = dict(pelvis=pel, fL=fL, fR=fR, plL=False, plR=False, lean=0.22 + 0.1 * (1 - u), swing=0.0, c=0.0, kind="climb", arms=arms, slump=0.0, breath=math.sin(t * 9))
    return clamp_reach(p, 78.0)


def hang(x_pel, lip, t, hand_x=None):
    """hanging below the lip by the hands"""
    lx, ly = lip
    pel = (x_pel, ly + 74.0 + 2.5 * math.sin(t * 6))
    fL = (pel[0] - 8 + 4 * math.sin(t * 8), pel[1] + 66)
    fR = (pel[0] + 6 + 4 * math.sin(t * 8 + 1), pel[1] + 68)
    p = dict(pelvis=pel, fL=fL, fR=fR, plL=False, plR=False, lean=0.05, swing=0.0, c=0.0, kind="stand", arms="given", slump=0.0, breath=math.sin(t * 10))
    p["hN"] = (hand_x if hand_x is not None else lx, ly - 2.0)
    p["hF"] = ((hand_x if hand_x is not None else lx) - 6.0, ly + 1.0)
    return clamp_reach(p, 78.0)


def reach_pose(base, hand):
    p = dict(base)
    p["arms"] = "given"
    sh = (base["pelvis"][0] + math.sin(base["lean"]) * 50, base["pelvis"][1] - math.cos(base["lean"]) * 50)
    p["hN"] = hand
    p["hF"] = (sh[0] + 14, sh[1] + 30)
    return p


def seq(t, segs):
    """segs: [(t0, fn)]; the pose of the active segment, cross-faded from the previous one for BL seconds after each switch"""
    i = 0
    while i + 1 < len(segs) and t >= segs[i + 1][0]:
        i += 1
    t0, fn = segs[i]
    cur = fn(t)
    if i > 0 and t < t0 + BL:
        k = smoothstep((t - t0) / BL)
        prev = segs[i - 1][1](t)
        return clamp_reach(blend_pose(prev, cur, k, planted=(k > 0.97)), 79.0)
    return cur


# ----------------------------------------------------------------------------------------------------------- YOU
WYK = [(0.0, -250.0), (T_HIT, -80.0), (4.5, -300.0), (5.6, -140.0), (7.0, 70.0), (8.85, 340.0), (9.65, 450.0), (12.2, 780.0), (12.95, 790.0), (15.3, 1050.0), (17.25, 1230.0),
       (18.9, 1285.0), (20.2, 1480.0), (T_END, 1650.0), (30.0, 1650.0)]


def y_walk(t):
    return walk(pw_keys(WYK, t), t, OFF, lean_add=0.04)


def y_hit(t):
    u = clamp((t - T_HIT) / 1.25)
    x = lerp(-80.0, -300.0, 1.0 - (1.0 - u) ** 2)
    p = lying(x, t, crawl=1.0 if u < 1 else 0.0)
    if t < T_HIT + 0.35:                                                   # thrown into the air by the hit
        v = (t - T_HIT) / 0.35
        p["pelvis"] = (p["pelvis"][0], p["pelvis"][1] - 46.0 * math.sin(math.pi * v))
    return p


def y_getup(t):
    k = smoothstep((t - 3.7) / 0.7)
    return blend_pose(lying(-300.0, t), stand_pose(-300.0, ground_at(-300.0), 0.25, "shrug", math.sin(t * 8)), k, planted=(k > 0.97))


def y_run_to_bro(t):
    xb = BR2
    p = walk(pw_keys(WYK, t), t, OFF, lean_add=0.12)
    return reach_pose(p, (xb - 30.0, ground_at(xb) - 92.0))


def y_haul(t):
    x = BR2 - 66.0
    base = stand_pose(x, ground_at(x), 0.55, "hang", math.sin(t * 12))
    base["fL"] = (x - 20, ground_at(x - 20) - 3)
    base["fR"] = (x + 18, ground_at(x + 18) - 3)
    return reach_pose(base, (BR2 - 26.0, ground_at(BR2) - 96.0 + 24.0 * smoothstep((t - 8.95) / 0.2)))


def y_leap_rock(t):
    return air(360.0, 452.0, t, 9.1, 0.5, 125.0)


def y_leap_crack(t):
    p = air(785.0, 1002.0, t, 12.95, 0.62, 118.0)
    return p


def y_hang(t):
    lip = (LIP_X, ground_at(LIP_X))
    return hang(LIP_X - 14.0, lip, t, hand_x=LIP_X - 4.0)


def y_pulled(t):
    k = smoothstep((t - 14.45) / 0.95)
    lip = (LIP_X, ground_at(LIP_X))
    a = hang(LIP_X - 14.0, lip, t, hand_x=LIP_X - 4.0)
    x = LIP_X + 30.0
    b = stand_pose(x, ground_at(x), 0.20, "shrug", math.sin(t * 8))
    p = blend_pose(a, b, k, planted=(k > 0.97))
    if k < 0.97:
        p["arms"] = "given"
        p["hN"] = (LIP_X + 18.0 - 14.0 * k, lerp(lip[1] - 2.0, lip[1] - 54.0, k))
        p["hF"] = (p["hN"][0] - 6, p["hN"][1] + 4)
    return p


def y_shoved(t):
    u = clamp((t - 17.6) / 0.85)
    x = lerp(1250.0, 1292.0, 1.0 - (1.0 - u) ** 2)
    p = lying(x, t, crawl=0.0)
    if t < 17.6 + 0.22:
        v = (t - 17.6) / 0.22
        p["pelvis"] = (p["pelvis"][0], p["pelvis"][1] - 22.0 * math.sin(math.pi * v))
    return p


def y_up2(t):
    k = smoothstep((t - 18.45) / 0.55)
    return blend_pose(lying(1292.0, t), stand_pose(1292.0, ground_at(1292.0), 0.3, "shrug", math.sin(t * 9)), k, planted=(k > 0.97))


def y_victory(t):
    return stand_pose(1650.0, ground_at(1650.0), math.radians(-6), "victory", math.sin(t * 7))


YOU = [(0.0, y_walk), (T_HIT, y_hit), (3.7, y_getup), (4.5, y_walk), (8.2, y_run_to_bro), (8.95, y_haul), (9.1, y_leap_rock), (9.62, y_walk), (12.95, y_leap_crack),
       (13.57, y_hang), (14.45, y_pulled), (15.5, y_walk), (17.6, y_shoved), (18.45, y_up2), (19.0, y_walk), (T_END, y_victory)]


def you_pose(t):
    return seq(t, YOU)


# ----------------------------------------------------------------------------------------------------------- BRO
WBK = [(0.0, -330.0), (T_HIT, -230.0), (3.6, -230.0), (5.0, -50.0), (7.0, 200.0), (8.0, BR2), (9.65, 520.0), (12.0, 790.0), (12.65, 800.0), (15.4, 1130.0), (17.15, 1170.0),
       (18.9, 1252.0), (20.2, 1440.0), (T_END + 0.5, 1600.0), (30.0, 1600.0)]


def b_walk(t):
    return walk(pw_keys(WBK, t), t, -330.0 + 3.0, lean_add=0.03)


def b_dodge(t):
    return air(-262.0, -190.0, t, 1.62, 0.5, 105.0)


def b_wait(t):
    return stand_pose(-230.0, ground_at(-230.0), 0.20, "shrug", math.sin(t * 9))


def b_trip(t):
    x = pw_keys([(7.95, BR2), (8.4, BR2 + 30.0)], t)
    p = lying(x, t, crawl=1.0)
    return p


def b_kneel(t):
    x = BR2 + 30.0 + 0.0
    p = kneel(x, t, 0.75)
    p["arms"] = "given"
    p["hN"] = (x - 40.0, ground_at(x) - 92.0)
    p["hF"] = (x - 20.0, ground_at(x) - 70.0)
    return p


def b_pulled_up(t):
    x = BR2 + 30.0
    k = smoothstep((t - 8.95) / 0.2)
    a = b_kneel(t)
    b = stand_pose(x, ground_at(x), 0.25, "shrug", math.sin(t * 9))
    p = blend_pose(a, b, k, planted=(k > 0.97))
    p["arms"] = "given"
    p["hN"] = (x - 36.0, ground_at(x) - 96.0 + 20.0 * k)
    p["hF"] = (x - 18.0, ground_at(x) - 60.0)
    return p


def b_leap_rock(t):
    return air(BR2 + 30.0, 520.0, t, 9.15, 0.5, 125.0)


def b_leap_crack(t):
    return air(800.0, 1042.0, t, 12.62, 0.62, 118.0)


def b_kneel_lip(t):
    x = LIP_X + 22.0
    k = smoothstep((t - 13.25) / 0.35)
    p = kneel(x, t, 0.4)
    p["lean"] = 0.55
    p["arms"] = "given"
    lip = (LIP_X, ground_at(LIP_X))
    p["hN"] = (LIP_X - 4.0 - 6.0 * (1 - k) + 4.0, lip[1] - 2.0)
    p["hF"] = (LIP_X - 2.0, lip[1] - 6.0)
    return p


def b_pull(t):
    k = smoothstep((t - 14.45) / 0.95)
    x = LIP_X + 22.0
    p = kneel(x, t, 0.4)
    p["lean"] = lerp(0.55, -0.25, k)
    p["arms"] = "given"
    ya = y_pulled(t)
    p["hN"] = (ya["pelvis"][0] + 10.0, ya["pelvis"][1] - 70.0 * (1 - k) - 20.0)
    p["hF"] = (p["hN"][0] + 6, p["hN"][1] + 6)
    return p


def b_up_lip(t):
    k = smoothstep((t - 15.2) / 0.5)
    x = LIP_X + 22.0
    return blend_pose(kneel(x, t, 0.4), stand_pose(x, ground_at(x), 0.25, "shrug", math.sin(t * 8)), k, planted=(k > 0.97))


def b_tackle(t):
    u = clamp((t - 17.3) / 0.32)
    x = lerp(1196.0, 1240.0, u)
    p = walk(x, t, -330.0, lean_add=0.5)
    return reach_pose(p, (x + 62.0, ground_at(x) - 56.0))


def b_floor(t):
    u = clamp((t - 17.62) / 0.8)
    x = lerp(1240.0, 1256.0, 1.0 - (1.0 - u) ** 2)
    p = lying(x, t)
    if t < 17.62 + 0.2:
        v = (t - 17.62) / 0.2
        p["pelvis"] = (p["pelvis"][0], p["pelvis"][1] - 18.0 * math.sin(math.pi * v))
    return p


def b_up2(t):
    k = smoothstep((t - 18.5) / 0.5)
    return blend_pose(lying(1256.0, t), stand_pose(1256.0, ground_at(1256.0), 0.3, "shrug", math.sin(t * 9)), k, planted=(k > 0.97))


def b_victory(t):
    return stand_pose(1600.0, ground_at(1600.0), math.radians(-6), "victory", math.sin(t * 7 + 1.0))


BRO = [(0.0, b_walk), (T_HIT - 0.12, b_wait), (1.62, b_dodge), (2.14, b_wait), (3.6, b_walk), (7.95, b_trip), (8.4, b_kneel), (8.95, b_pulled_up), (9.15, b_leap_rock), (9.65, b_walk),
       (12.62, b_leap_crack), (13.25, b_kneel_lip), (14.45, b_pull), (15.2, b_up_lip), (15.7, b_walk), (17.1, b_tackle), (17.62, b_floor), (18.5, b_up2), (19.05, b_walk),
       (T_END + 0.5, b_victory)]


def bro_pose(t):
    return seq(t, BRO)


# ----------------------------------------------------------------------------------------------------------- boulders
def rock_state(r, t):
    x = r["x"] + r["vx"] * (t - r["t"])
    dt = t - r["t"]
    if r["kind"] == "over":
        hop = 150.0 * max(0.0, 1.0 - (dt / 0.5) ** 2)
    else:
        v = clamp(dt / 0.6)
        hop = 96.0 * math.sin(math.pi * v) if 0 <= dt <= 0.6 else 0.0
    hop += 10.0 * abs(math.sin(dt * 9.0))
    y = ground_at(x) - r["R"] - hop
    ang = -x / r["R"]
    return x, y, ang


def draw_rock(ctx, r, t):
    x, y, ang = rock_state(r, t)
    if x < -390.0 or t < r["t"] - 1.7 or t > r["t"] + 2.6:
        if x < -390.0 and t < r["t"] + 2.8 and t > r["t"] - 0.1:
            u = clamp((t - (r["t"] + (r["x"] + 390.0) / -r["vx"])) / 0.7)
            for i in range(16):
                a = hn(i + 5) * 2 * math.pi
                d = 80.0 * u * (0.4 + hn(i))
                ctx.set_source_rgba(1.0, 0.55 + 0.3 * hn(i + 2), 0.15, 0.9 * (1 - u))
                ctx.arc(-390.0 + math.cos(a) * d, ground_at(-390.0) - 20 - abs(math.sin(a)) * d, 4.5 * (1 - u * 0.6), 0, 2 * math.pi)
                ctx.fill()
        return
    Rr = r["R"]
    ctx.save()                                                              # the fire trail first
    ctx.set_operator(cairo.OPERATOR_ADD)
    sgn = -1.0 if r["vx"] < 0 else 1.0
    for q in range(9):
        k = q / 9.0
        radial(ctx, (x - sgn * (-1) * 0 + (-r["vx"]) / abs(r["vx"]) * (24.0 + 62.0 * k), y + 4 * k + 6 * math.sin(t * 20 + q)), Rr * (1.5 - 0.9 * k), (255, 130 - 60 * k, 30), 0.34 * (1 - k))
    radial(ctx, (x, y), Rr * 2.2, (255, 120, 40), 0.30)
    ctx.restore()
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.set_source_rgb(0.10, 0.07, 0.07)                                    # the low-poly body
    n = 9
    pts = [(math.cos(2 * math.pi * i / n) * Rr * (0.86 + 0.16 * hn(i + int(r["x"]))), math.sin(2 * math.pi * i / n) * Rr * (0.86 + 0.16 * hn(i + 9 + int(r["x"])))) for i in range(n)]
    ctx.move_to(*pts[0])
    for p_ in pts[1:]:
        ctx.line_to(*p_)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgba(0.9, 0.35, 0.08, 0.8)
    ctx.set_line_width(3)
    ctx.stroke()
    ctx.set_source_rgb(0.2, 0.13, 0.12)                                     # a lit facet
    ctx.move_to(*pts[0])
    ctx.line_to(*pts[1])
    ctx.line_to(0, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_line_width(4)                                                   # glowing cracks
    ctx.set_source_rgba(1.0, 0.62, 0.15, 0.95)
    for i in (1, 4, 6):
        ctx.move_to(0, 0)
        ctx.line_to(*pts[i])
        ctx.stroke()
    ctx.restore()
    for i in range(7):                                                      # sparks thrown off
        u = (t * 4.0 + hn(i + 3)) % 1.0
        ctx.set_source_rgba(1.0, 0.7, 0.2, 0.9 * (1 - u))
        ctx.arc(x + (-r["vx"] / abs(r["vx"])) * (30 + 50 * u), y - 20 + 40 * (hn(i) - 0.5) - 30 * u, 3.0 * (1 - u * 0.5), 0, 2 * math.pi)
        ctx.fill()


# ----------------------------------------------------------------------------------------------------------- the world
def crack(ctx, t):
    G = gap(t)
    if G <= 1.0:
        return
    y0, y1 = ground_at(XG), ground_at(XG + G)
    depth = 520.0
    ctx.new_path()
    ctx.move_to(XG, y0)
    j = 0
    for k in range(1, 8):                                                   # jagged left wall
        ctx.line_to(XG + 6 + (k % 2) * 8 + 4 * hn(k), y0 + depth * k / 8)
    ctx.line_to(XG + G * 0.5, y0 + depth + 40)
    for k in range(7, 0, -1):
        ctx.line_to(XG + G - 6 - (k % 2) * 8 - 4 * hn(k + 5), y1 + depth * k / 8)
    ctx.line_to(XG + G, y1)
    ctx.close_path()
    g = cairo.LinearGradient(0, y0, 0, y0 + depth)
    g.add_color_stop_rgb(0, 0.05, 0.02, 0.03)
    g.add_color_stop_rgb(0.45, 0.45, 0.10, 0.03)
    g.add_color_stop_rgb(1, 1.0, 0.62, 0.15)
    ctx.set_source(g)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (XG + G / 2, y0 + 60), 280 + G, (255, 120, 30), 0.34 * smoothstep((t - T_CRACK0) / 0.5))
    ctx.restore()
    ctx.set_source_rgba(1.0, 0.55, 0.12, 0.9)                               # glowing lips
    ctx.set_line_width(5)
    ctx.move_to(XG - 2, y0 - 1)
    ctx.line_to(XG + 7, y0 + 60)
    ctx.stroke()
    ctx.move_to(XG + G + 2, y1 - 1)
    ctx.line_to(XG + G - 7, y1 + 60)
    ctx.stroke()
    for i in range(14):                                                     # lava sparks rising out of the crack
        u = (t * 1.3 + hn(i + 11)) % 1.0
        ctx.set_source_rgba(1.0, 0.65, 0.2, 0.9 * (1 - u))
        ctx.arc(XG + G * hn(i) + 12 * math.sin(t * 3 + i), y0 + 10 - 230 * u, 3.5 * (1 - 0.5 * u), 0, 2 * math.pi)
        ctx.fill()


def sky_tint(ctx, t):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, 0.35, 0.06, 0.04, 0.08)
    g.add_color_stop_rgba(0.55, 0.60, 0.16, 0.05, 0.30 * (1 - 0.6 * smoothstep((t - 20.5) / 1.5)))
    g.add_color_stop_rgba(1, 0.20, 0.05, 0.04, 0.0)
    ctx.set_source(g)
    ctx.paint()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (W * 0.5, H * 0.50), 900, (255, 110, 40), 0.16 * (1 - 0.7 * smoothstep((t - 20.5) / 1.5)))
    ctx.restore()


def embers(ctx, t, cam):
    cx, cy, z = cam
    for i in range(110):
        d = 0.3 + 0.7 * hn(i + 3)
        x = (hn(i) * (W + 300) + 40 * math.sin(t * 0.9 + i) - cx * z * 0.2 * d - t * 45 * d) % (W + 300) - 150
        y = (hn(i + 90) * (H + 200) - t * (60 + 150 * d) * (1 if i % 3 else -0.6)) % (H + 200) - 100
        r_ = 1.4 + 3.0 * d
        c = (1.0, 0.45 + 0.4 * hn(i + 8), 0.12)
        a = 0.55 * (0.5 + 0.5 * math.sin(t * 6 + i))
        ctx.set_source_rgba(c[0], c[1], c[2], a * 0.5 + 0.2)
        ctx.arc(x, y, r_, 0, 2 * math.pi)
        ctx.fill()
        radial(ctx, (x, y), r_ * 4, (255, 130, 40), 0.07)


def cam_of(t):
    ya, yb = you_pose(t)["pelvis"], bro_pose(t)["pelvis"]
    mx, my = (ya[0] + yb[0]) / 2, (ya[1] + yb[1]) / 2
    keys = [(0.0, 2.0, -110, -90), (1.6, 2.0, -70, -90), (3.0, 2.0, -110, -90), (5.0, 2.1, -20, -100), (7.0, 2.2, 40, -110), (11.4, 2.2, 40, -110), (12.6, 1.55, 70, -90),
            (14.0, 1.55, 70, -90), (15.4, 2.2, 40, -110), (T_END, 2.2, 40, -110), (23.4, 1.0, 20, -250), (25.0, 1.0, 20, -250)]
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    z = math.exp(lerp(math.log(a[1]), math.log(b[1]), k))
    return (mx + lerp(a[2], b[2], k), my + lerp(a[3], b[3], k), z)


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_HIT, 10.0), (9.4, 9.0), (T_CRACK0, 9.0), (13.3, 7.0), (14.0, 4.0), (17.95, 11.0), (T_END, 5.0)):
        if t >= tt and t - tt < 1.3:
            e = amp * math.exp(-(t - tt) * 6.0)
            sx += e * math.sin((t - tt) * 43.0)
            sy += e * math.cos((t - tt) * 37.0)
    if T_CRACK0 < t < 13.6:                                                 # the mountain rumbles
        e = 4.5 * smoothstep((t - T_CRACK0) / 0.3) * (1.0 - smoothstep((t - 13.0) / 0.6))
        sx += e * math.sin(t * 61.0)
        sy += e * math.cos(t * 53.0)
    return sx, sy


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    R.mountains(ctx, t, cam)
    sky_tint(ctx, t)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    R.world(ctx, t, cam)
    crack(ctx, t)
    R.crowd(ctx, t)
    R.ha_pops(ctx, t)
    pa, pb = you_pose(t), bro_pose(t)
    for r in ROCKS:
        if r["x"] + r["vx"] * (t - r["t"]) > pb["pelvis"][0]:             # still above them: behind the characters
            draw_rock(ctx, r, t)
    ea.draw_char(ctx, pb, "E", t)
    ea.draw_char(ctx, pa, "A", t)
    for r in ROCKS:
        if r["x"] + r["vx"] * (t - r["t"]) <= pb["pelvis"][0]:
            draw_rock(ctx, r, t)
    if 14.45 < t < 15.5 or 8.9 < t < 9.15:                                  # the grip
        pass
    ta = smoothstep((t - 0.2) / 0.4) * (1.0 - smoothstep((t - 22.8) / 0.6))
    R.tag(ctx, pa, "YOU", ta)
    R.tag(ctx, pb, "BRO", ta, up=(46.0 if abs(pa["pelvis"][0] - pb["pelvis"][0]) < 70 else 0.0))
    ctx.restore()
    embers(ctx, t, cam)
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
        old_lines(c2, "THEY SAID WE'D FALL.", "WE CAUGHT EACH OTHER.", ease_out_cubic(prog(t, 23.0, 23.6)), ease_out_cubic(prog(t, 23.6, 24.2)))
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
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 1.5, 1.9, 2.8, 8.2, 8.8, 9.35, 11.6, 12.6, 13.1, 13.9, 14.7, 15.6, 17.3, 17.9, 18.5, 20.5, 23.8]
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
