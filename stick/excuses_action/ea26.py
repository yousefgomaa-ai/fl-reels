#!/usr/bin/env python3
"""GOOD ENOUGH vs NOT YET (our design of the 'celebrated too early' idea): two diggers in the same desert. GOOD ENOUGH finds a small golden idol on day 3,
celebrates and leaves. NOT YET keeps digging (the sign in the sand counts DAY 13, 45, 87), cracks spread, he collapses. Training montage (curls, pull-ups, bench
press, the forge). 1 YEAR LATER he is back with a forged pickaxe: light pours out of the cracks, the wall explodes and a giant golden temple face appears.
GOOD ENOUGH returns with his little idol: "GOOD ENOUGH?"
30 s, 60 fps, 1080x1920, silent.

  python3 ea26.py stills [t ...]  |  python3 ea26.py render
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
from ea3 import stand_pose, post, old_lines
from ea4 import flat_gait, blend_pose, pw_keys, sit_pose
from ea20 import face

DUR = 30.0
NF = int(DUR * FPS)
OUT_NAME = "notyet_60fps.mp4"
QA = "qa26"
PARTS = "parts26"

GOLD = (244, 196, 62)
TEAL = (38, 144, 152)
# scenes
T_S2, T_TRAIN, T_YEAR, T_REVEAL = 5.4, 12.4, 19.0, 24.0
T_FIND, T_LEAVE = 2.0, 4.1
T_BOOM = 22.5
NY_X, GE_X = 40.0, -80.0
WALL_X = 100.0
MOUND_X = -10.0
DAYS = [(7.0, "13"), (9.2, "45"), (10.8, "87")]


def scene_of(t):
    if t < T_S2:
        return "dig1"
    if t < T_TRAIN:
        return "dig2"
    if t < 14.0:
        return "curl"
    if t < 15.6:
        return "pull"
    if t < 17.2:
        return "bench"
    if t < T_YEAR:
        return "forge"
    return "dig3"


def head_frame(p):
    lean, pel = p["lean"], p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    fw = (math.cos(lean), math.sin(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    return N, up, fw, head


def shoulder(p):
    return (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)


def wk(x, t, SL=60.0, hip=71.0, lean=0.10, lift=14.0):
    s = (x + 4000.0) / SL - 0.5
    p = flat_gait(-4000.0, 0.0, s, SL, t, hip=hip, lift=lift, lean=lean)
    p["arms"] = "swing"
    return p


# ----------------------------------------------------------------------------------------------------------- the swing
def swing_u(t, t0, period):
    return ((t - t0) / period) % 1.0


def swing_hands(S, u, lean_k=1.0):
    rest = ((S[0] + 22.0, S[1] + 26.0), (S[0] + 8.0, S[1] + 30.0))
    up = ((S[0] - 4.0, S[1] - 56.0), (S[0] - 14.0, S[1] - 32.0))
    hit = ((S[0] + 38.0, S[1] + 16.0), (S[0] + 18.0, S[1] + 8.0))
    if u < 0.52:
        k = ease_in_out_sine(u / 0.52)
        a, b = rest, up
    elif u < 0.62:
        k = ((u - 0.52) / 0.10) ** 1.6
        a, b = up, hit
    else:
        k = ease_in_out_sine((u - 0.62) / 0.38)
        a, b = hit, rest
    hN = (lerp(a[0][0], b[0][0], k), lerp(a[0][1], b[0][1], k))
    hF = (lerp(a[1][0], b[1][0], k), lerp(a[1][1], b[1][1], k))
    return hN, hF


def digger_pose(x, t, t0, period, lean0=0.10, hip=71.0, bulk=1.0):
    u = swing_u(t, t0, period)
    p = stand_pose(x, 0.0, lean0, "given", math.sin(t * 6.0))
    hit = smoothstep((u - 0.5) / 0.10) * (1.0 - smoothstep((u - 0.66) / 0.2))
    p["lean"] = lean0 + 0.26 * hit - 0.10 * smoothstep(u / 0.5) * (1.0 - hit)
    p["pelvis"] = (x, -hip + 3.0 * hit)
    p["fL"], p["fR"] = (x - 14.0, -3.0), (x + 16.0, -3.0)
    S = shoulder(p)
    p["hN"], p["hF"] = swing_hands(S, u)
    return p, u


def draw_pick(ctx, hN, hF, glow=0.0, forged=False, scale=1.0):
    dx, dy = hN[0] - hF[0], hN[1] - hF[1]
    d = math.hypot(dx, dy) or 1.0
    ux, uy = dx / d, dy / d
    nx, ny = -uy, ux
    a = (hF[0] - ux * 14.0, hF[1] - uy * 14.0)
    b = (hN[0] + ux * 26.0 * scale, hN[1] + uy * 26.0 * scale)
    ctx.set_source_rgb(0.42, 0.28, 0.14)
    ctx.set_line_width(4.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*a)
    ctx.line_to(*b)
    ctx.stroke()
    L = 21.0 * scale
    p0 = (b[0] - nx * L, b[1] - ny * L)
    p1 = (b[0] + nx * L, b[1] + ny * L)
    steel = (0.28, 0.30, 0.34) if not forged else (0.72, 0.68, 0.45)
    ctx.set_source_rgb(*steel)
    ctx.set_line_width(5.0)
    ctx.move_to(*p0)
    ctx.curve_to(b[0] - nx * L * 0.5 + ux * 7, b[1] - ny * L * 0.5 + uy * 7, b[0] + nx * L * 0.5 + ux * 7, b[1] + ny * L * 0.5 + uy * 7, p1[0], p1[1])
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.set_line_width(1.2)
    ctx.move_to(p0[0] + ux, p0[1] + uy)
    ctx.curve_to(b[0] - nx * L * 0.5 + ux * 8, b[1] - ny * L * 0.5 + uy * 8, b[0] + nx * L * 0.5 + ux * 8, b[1] + ny * L * 0.5 + uy * 8, p1[0] + ux, p1[1] + uy)
    ctx.stroke()
    if glow > 0.01:
        radial(ctx, b, 36.0 * scale, (255, 190, 80), 0.6 * glow)
        ctx.set_source_rgba(1.0, 0.55, 0.15, 0.9 * glow)
        ctx.set_line_width(2.4)
        ctx.move_to(*p0)
        ctx.curve_to(b[0] - nx * L * 0.5 + ux * 7, b[1] - ny * L * 0.5 + uy * 7, b[0] + nx * L * 0.5 + ux * 7, b[1] + ny * L * 0.5 + uy * 7, p1[0], p1[1])
        ctx.stroke()
    return b


# ----------------------------------------------------------------------------------------------------------- characters
def draw_ge(ctx, p, ex, t, flip=False, held=None):
    ctx.save()
    if flip:
        ctx.scale(-1, 1)
    pp = dict(p)
    pp["skin"] = TEAL
    ea.draw_char(ctx, pp, "E", t)
    N, up, fw, head = head_frame(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ea.disc(ctx, head, 14.6, (240, 234, 222), 1.0, 2.3)
    face(ctx, p, ex, t, "E")
    ctx.set_source_rgb(0.93, 0.86, 0.66)                                  # pith helmet
    ctx.move_to(*P(-16, 9))
    ctx.curve_to(*P(-14, 26), *P(14, 26), *P(16, 9))
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.70, 0.48)
    ctx.set_line_width(4)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*P(-21, 8))
    ctx.line_to(*P(21, 8))
    ctx.stroke()
    ctx.set_source_rgb(0.15, 0.55, 0.60)
    ctx.set_line_width(3)
    ctx.move_to(*P(-14, 12))
    ctx.line_to(*P(14, 12))
    ctx.stroke()
    if held == "pick":
        draw_pick(ctx, p["hN"], p["hF"])
    if held in ("idol", "idol_up"):
        mid = ((p["hN"][0] + p["hF"][0]) / 2, (p["hN"][1] + p["hF"][1]) / 2)
        draw_idol(ctx, mid[0], mid[1] + 4.0, 1.0, t)
    ctx.restore()


def draw_ny(ctx, p, ex, t, held=None, bulk=1.0, forged=False, glow=0.0):
    pp = dict(p)
    pp["bulk"] = bulk
    ea.draw_char(ctx, pp, "A", t)
    face(ctx, p, ex, t, "A")
    if held == "pick":
        draw_pick(ctx, p["hN"], p["hF"], glow=glow, forged=forged)
    sweat = 3
    N, up, fw, head = head_frame(p)
    for i in range(sweat):
        u = (t * 1.2 + hn(i) * 3.1 + i / sweat) % 1.0
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.85 * (1 - u))
        ctx.arc(head[0] - 14 - 10 * u, head[1] - 10 + 38 * u * u, 2.4, 0, 2 * math.pi)
        ctx.fill()


def draw_idol(ctx, x, y, s, t):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    radial(ctx, (0, -12), 40.0, (255, 230, 120), 0.5)
    ctx.set_source_rgb(0.96, 0.78, 0.22)
    ctx.move_to(-8, 0)
    ctx.line_to(-6, -14)
    ctx.line_to(-9, -22)
    ctx.line_to(0, -30)
    ctx.line_to(9, -22)
    ctx.line_to(6, -14)
    ctx.line_to(8, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.55, 0.38, 0.08)
    ctx.set_line_width(1.2)
    ctx.stroke()
    ctx.set_source_rgb(0.2, 0.12, 0.04)
    ctx.arc(-3, -21, 1.2, 0, 2 * math.pi)
    ctx.arc(3, -21, 1.2, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- timeline of the two diggers
def ge_state(t):
    """returns (pose, expression, flip, held, show)"""
    if t < T_FIND - 0.3:
        p, u = digger_pose(GE_X, t, 0.1, 0.95)
        return p, "determined", False, "pick", True
    if t < T_FIND + 0.5:                                                   # the glint, he stops, stares
        p = stand_pose(GE_X, 0.0, 0.18, "given", math.sin(t * 8.0))
        S = shoulder(p)
        p["hN"], p["hF"] = (S[0] + 30.0, S[1] + 14.0), (S[0] + 20.0, S[1] + 10.0)
        return p, "shocked", False, None, True
    if t < 3.6:                                                           # holds the idol up and celebrates
        k = smoothstep((t - 2.5) / 0.3)
        p = stand_pose(GE_X, 0.0, 0.0, "given", math.sin(t * 9.0))
        hop = 10.0 * abs(math.sin((t - 2.8) * 6.0)) * k
        p["pelvis"] = (GE_X, -76.0 - hop)
        p["fL"], p["fR"] = (GE_X - 8.0, -3.0 - 0.8 * hop), (GE_X + 10.0, -3.0 - 0.7 * hop)
        S = shoulder(p)
        p["hN"] = (lerp(S[0] + 30.0, S[0] + 12.0, k), lerp(S[1] + 14.0, S[1] - 54.0, k))
        p["hF"] = (lerp(S[0] + 20.0, S[0] + 4.0, k), lerp(S[1] + 10.0, S[1] - 54.0, k))
        return p, "laugh", False, "idol_up", True
    if t < T_LEAVE:
        p = stand_pose(GE_X, 0.0, 0.0, "given", math.sin(t * 6.0))
        S = shoulder(p)
        p["hN"], p["hF"] = (S[0] + 20.0, S[1] + 28.0), (S[0] + 12.0, S[1] + 30.0)
        return p, "happy", False, "idol", True
    if t < 5.4:                                                           # walks off to the left with the idol
        xw = lerp(GE_X, -230.0, ease_in_out_sine(prog(t, T_LEAVE, 5.4)))
        p = wk(-xw, t, SL=58.0, hip=71.0, lean=0.08)
        S = shoulder(p)
        p["arms"] = "given"
        p["hN"], p["hF"] = (S[0] + 20.0, S[1] + 28.0), (S[0] + 12.0, S[1] + 30.0)
        return p, "happy", True, "idol", True
    if t < 25.6:
        return None, "", False, None, False
    # comes back with his little idol and sees the temple
    xw = lerp(-190.0, -20.0, ease_in_out_sine(prog(t, 25.6, 27.4)))
    if t < 27.4:
        p = wk(xw, t, SL=58.0, hip=71.0, lean=0.08)
        S = shoulder(p)
        p["arms"] = "given"
        p["hN"], p["hF"] = (S[0] + 20.0, S[1] + 28.0), (S[0] + 12.0, S[1] + 30.0)
        return p, "happy", False, "idol", True
    p = stand_pose(-20.0, 0.0, -0.10, "given", math.sin(t * 5.0))
    S = shoulder(p)
    k = smoothstep((t - 27.4) / 0.4)
    p["hN"], p["hF"] = (lerp(S[0] + 20.0, S[0] + 8.0, k), lerp(S[1] + 28.0, S[1] + 34.0, k)), (S[0] + 12.0, S[1] + 30.0)
    return p, ("shocked" if t < 28.2 else "sad"), False, "idol", True


def ny_state(t):
    """returns (pose, expression, held, bulk, extra)"""
    sc = scene_of(t)
    F = 0.0
    if sc in ("dig1", "dig2"):
        per = 0.95 if t < T_S2 else 0.9
        lean0 = 0.10 + 0.25 * smoothstep((t - 7.0) / 4.0)
        p, u = digger_pose(NY_X, t, 0.4, per, lean0=lean0, hip=71.0 - 8.0 * smoothstep((t - 7.0) / 4.0))
        ex = "determined"
        if t > 9.2:
            ex = "worried"
        if t < T_S2 - 0.4:
            ex = "determined"
        # day 87: kneels with a chisel
        if 10.8 <= t < 11.9:
            k = smoothstep((t - 10.8) / 0.4)
            kn = sit_pose(NY_X, -38.0, (NY_X - 30.0, -3.0), (NY_X + 6.0, -3.0), 0.5, math.sin(t * 8.0), 0.0)
            kn["lean"] = 0.35
            S = shoulder(kn)
            sw = swing_u(t, 10.8, 0.5)
            hit = smoothstep((sw - 0.5) / 0.1) * (1 - smoothstep((sw - 0.7) / 0.2))
            kn["arms"] = "given"
            kn["hN"] = (S[0] + 32.0 + 8.0 * hit, S[1] + 28.0 + 3.0 * hit)
            kn["hF"] = (S[0] + 26.0, S[1] + 34.0 - 14.0 * (1 - hit))
            p = blend_pose(p, kn, k, planted=(k > 0.97))
            return p, "worried", "chisel", 1.0, None
        if t >= 11.9:                                                      # exhausted, sinks to his knees
            k = smoothstep((t - 11.9) / 0.5)
            kn = sit_pose(NY_X, -34.0, (NY_X - 30.0, -3.0), (NY_X + 6.0, -3.0), 1.0, math.sin(t * 5.0), 0.0)
            kn["lean"] = 0.9
            S = shoulder(kn)
            kn["arms"] = "given"
            kn["hN"], kn["hF"] = (S[0] + 4.0, S[1] + 40.0), (S[0] - 4.0, S[1] + 44.0)
            kn0 = sit_pose(NY_X, -38.0, (NY_X - 30.0, -3.0), (NY_X + 6.0, -3.0), 0.5, 0.0, 0.0)
            kn0["lean"] = 0.35
            S0 = shoulder(kn0)
            kn0["arms"] = "given"
            kn0["hN"], kn0["hF"] = (S0[0] + 32.0, S0[1] + 28.0), (S0[0] + 26.0, S0[1] + 34.0)
            return blend_pose(kn0, kn, k, planted=(k > 0.97)), "sleep" if t > 12.1 else "sad", None, 1.0, None
        return p, ex, "pick", 1.0, None
    if sc == "curl":
        u = (t - T_TRAIN) * 0.8
        p = stand_pose(0.0, 0.0, 0.0, "given", math.sin(t * 6.0))
        p["fL"], p["fR"] = (-14.0, -3.0), (16.0, -3.0)
        S = shoulder(p)
        cyc = 0.5 - 0.5 * math.cos((t - T_TRAIN) * 5.0)
        ang = lerp(0.1, 2.3, cyc)
        arm = lambda sgn, ph: (S[0] + 4.0 * sgn + 28.0 * math.sin(lerp(0.1, 2.3, 0.5 - 0.5 * math.cos((t - T_TRAIN) * 5.0 + ph))), S[1] + 6.0 + 40.0 * math.cos(lerp(0.1, 2.3, 0.5 - 0.5 * math.cos((t - T_TRAIN) * 5.0 + ph))))
        p["hN"], p["hF"] = arm(1, 0.0), arm(-1, math.pi)
        return p, "determined", "dumbbells", 1.04, None
    if sc == "pull":
        c = 0.5 - 0.5 * math.cos((t - 14.0) * 4.2)
        bar_y = -190.0
        p = stand_pose(0.0, 0.0, 0.0, "given", 0.0)
        sh_y = lerp(bar_y + 58.0, bar_y + 20.0, c)
        pel_y = sh_y + 50.0
        p["pelvis"] = (0.0, pel_y)
        k = lerp(0.0, 1.0, c)
        p["fL"], p["fR"] = (-6.0, pel_y + lerp(78.0, 44.0, k)), (8.0, pel_y + lerp(76.0, 40.0, k))
        p["plL"] = p["plR"] = False
        p["hN"], p["hF"] = (8.0, bar_y), (-6.0, bar_y)
        p["lean"] = 0.0
        return p, "determined", None, 1.04, None
    if sc == "bench":
        c = 0.5 - 0.5 * math.cos((t - 15.6) * 3.6)
        px = -20.0
        p = sit_pose(px, -24.0, (px - 38.0, -3.0), (px - 20.0, -3.0), 0.0, math.sin(t * 6.0), 0.0)
        p["lean"] = math.pi / 2 - 0.02
        p["kind"] = "sit"
        S = shoulder(p)
        up_ = 54.0 * (0.25 + 0.75 * c)
        p["arms"] = "given"
        p["hN"], p["hF"] = (S[0] + 2.0, S[1] - up_ * 0.0 - 40.0 - 24.0 * c), (S[0] - 4.0, S[1] - 40.0 - 24.0 * c)
        return p, "angry" if c > 0.6 else "determined", None, 1.06, None
    if sc == "forge":
        u = ((t - 17.2) / 0.75) % 1.0
        x = -30.0
        p = stand_pose(x, 0.0, 0.14, "given", math.sin(t * 6.0))
        S = shoulder(p)
        up = ((S[0] - 2.0, S[1] - 50.0), (S[0] - 10.0, S[1] - 28.0))
        hit = ((S[0] + 38.0, S[1] + 34.0), (S[0] + 20.0, S[1] + 24.0))
        if u < 0.55:
            k = ease_in_out_sine(u / 0.55)
            a, b = hit, up
        elif u < 0.68:
            k = ((u - 0.55) / 0.13) ** 1.5
            a, b = up, hit
        else:
            k = 1.0
            a, b = hit, hit
        p["hN"] = (lerp(a[0][0], b[0][0], k), lerp(a[0][1], b[0][1], k))
        p["hF"] = (lerp(a[1][0], b[1][0], k), lerp(a[1][1], b[1][1], k))
        p["lean"] = 0.14 + 0.2 * smoothstep((u - 0.55) / 0.13) * (1 - smoothstep((u - 0.7) / 0.2))
        return p, "determined", "hammer", 1.06, u
    # dig3: one year later
    per = 0.85 if t < 21.0 else 0.7
    p, u = digger_pose(NY_X, t, 19.6, per, lean0=0.10, hip=73.0)
    ex = "determined"
    if t > 22.1:
        ex = "angry"
    if t >= T_BOOM:
        k = smoothstep((t - T_BOOM) / 0.3)
        p["lean"] = lerp(p["lean"], -0.25, k)
        S = shoulder(p)
        p["hN"] = (lerp(p["hN"][0], S[0] + 6.0, k), lerp(p["hN"][1], S[1] - 56.0, k))
        p["hF"] = (lerp(p["hF"][0], S[0] - 4.0, k), lerp(p["hF"][1], S[1] - 54.0, k))
        ex = "shocked" if t < 23.6 else "happy"
        if t >= T_BOOM + 0.5:
            p["lean"] = -0.15
            return p, ex, None, 1.10, None
    return p, ex, "pick", 1.10, None


# ----------------------------------------------------------------------------------------------------------- impacts
def impacts(t):
    """times of the pick hitting the wall (for puffs and cracks)"""
    out = []
    k = 0
    while True:
        tt = 0.4 + 0.95 * k + 0.95 * 0.58
        if tt > T_S2:
            break
        out.append(tt)
        k += 1
    k = 0
    while True:
        tt = 0.4 + 0.9 * k + 0.9 * 0.58
        if tt > 10.8:
            break
        if tt >= 5.4:
            out.append(tt)
        k += 1
    k = 0
    while True:
        per = 0.85 if (19.6 + k * 0.85) < 21.0 else 0.7
        tt = 19.6 + k * 0.85 + per * 0.58 if (19.6 + k * 0.85) < 21.0 else None
        if tt is None or tt > T_BOOM:
            break
        out.append(tt)
        k += 1
    return out


def crack_level(t):
    """0..1 how much the wall is cracked (it keeps its cracks across the training)"""
    if t < T_S2:
        return 0.05 * clamp(t / T_S2)
    if t < T_YEAR:
        return 0.05 + 0.60 * smoothstep((t - 5.4) / 6.5)
    return 0.65 + 0.35 * smoothstep((t - 19.6) / 2.8)


def impact_fx(ctx, t, x, y, hits, seed, t_from=0.0):
    for k, th in enumerate(hits):
        w = t - th
        if 0.0 <= w < 0.6:
            e = 1.0 - w / 0.6
            for i in range(14):
                ang = -math.pi * (0.1 + 0.8 * hn(k * 17 + i))
                sp = 70.0 + 120.0 * hn(k * 31 + i + 5)
                ctx.set_source_rgba(0.90, 0.78, 0.55, 0.9 * e)
                ctx.arc(x + math.cos(ang) * sp * w * 0.5 - 6.0, y + math.sin(ang) * sp * w + 260.0 * w * w, 1.2 + 1.2 * hn(i + k), 0, 2 * math.pi)
                ctx.fill()
            for i in range(5):
                ctx.set_source_rgba(0.88, 0.75, 0.55, 0.30 * e)
                ctx.arc(x - 6.0 - 12.0 * w * (1 + i * 0.3), y - 6.0 * i * w, 5.0 + 11.0 * w, 0, 2 * math.pi)
                ctx.fill()
            if w < 0.08:
                radial(ctx, (x, y), 36.0, (255, 220, 150), 0.6 * (1 - w / 0.08))


# ----------------------------------------------------------------------------------------------------------- the world
def sky(ctx, t, tone=0.0):
    """tone 0 = golden hour, 1 = night"""
    g = cairo.LinearGradient(0, -700, 0, 0)
    c0 = (lerp(0.30, 0.04, tone), lerp(0.22, 0.05, tone), lerp(0.46, 0.14, tone))
    c1 = (lerp(0.98, 0.20, tone), lerp(0.56, 0.12, tone), lerp(0.30, 0.26, tone))
    g.add_color_stop_rgb(0, *c0)
    g.add_color_stop_rgb(1, *c1)
    ctx.set_source(g)
    ctx.rectangle(-900, -900, 1800, 920)
    ctx.fill()
    sx, sy = -140.0, lerp(-70.0, 60.0, tone)
    radial(ctx, (sx, sy), 330.0, (255, 190, 100), 0.55 * (1 - tone))
    ctx.set_source_rgba(1.0, 0.90, 0.62, 1.0 - tone)
    ctx.arc(sx, sy, 24, 0, 2 * math.pi)
    ctx.fill()
    if tone > 0.3:
        for i in range(40):
            ctx.set_source_rgba(1, 1, 0.9, (tone - 0.3) * (0.4 + 0.5 * hn(i)))
            ctx.arc(-400 + 800 * hn(i + 3), -600 + 420 * hn(i + 9), 0.9, 0, 2 * math.pi)
            ctx.fill()
    for layer, (base, hh, c) in enumerate(((-30.0, 42.0, (0.46, 0.28, 0.30)), (-6.0, 30.0, (0.62, 0.38, 0.28)))):
        ctx.set_source_rgb(c[0] * (1 - 0.6 * tone), c[1] * (1 - 0.6 * tone), c[2] * (1 - 0.5 * tone))
        ctx.move_to(-900, 20)
        for x in range(-900, 901, 20):
            ctx.line_to(x, base - hh * (0.5 + 0.5 * math.sin(x * 0.012 + layer * 2.0)) * (0.7 + 0.3 * math.sin(x * 0.037)))
        ctx.line_to(900, 20)
        ctx.close_path()
        ctx.fill()


def ground(ctx, t, tone=0.0):
    g = cairo.LinearGradient(0, 0, 0, 300)
    g.add_color_stop_rgb(0, lerp(0.86, 0.22, tone), lerp(0.66, 0.16, tone), lerp(0.40, 0.20, tone))
    g.add_color_stop_rgb(1, lerp(0.62, 0.14, tone), lerp(0.44, 0.10, tone), lerp(0.28, 0.14, tone))
    ctx.set_source(g)
    ctx.rectangle(-900, 0, 1800, 400)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10 * (1 - tone))
    ctx.set_line_width(1.2)
    for i in range(14):
        y = 6 + i * 11 + 6 * (i % 3)
        ctx.move_to(-600, y)
        ctx.curve_to(-300, y - 3, 100, y + 3, 600, y - 2)
        ctx.stroke()
    ctx.set_source_rgba(0.30, 0.18, 0.10, 0.35)
    ctx.rectangle(-900, 0, 1800, 3)
    ctx.fill()
    # blown sand
    for i in range(30):
        u = (t * (0.25 + 0.2 * hn(i)) + hn(i + 40)) % 1.0
        ctx.set_source_rgba(0.95, 0.80, 0.55, 0.30 * (1 - tone) * (1 - u))
        ctx.arc(-300 + 700 * u, -10 - 90 * hn(i + 3), 0.9 + hn(i + 8), 0, 2 * math.pi)
        ctx.fill()


def ruin_arch(ctx, x, h=210.0, a=1.0, tone=0.0):
    c = (lerp(0.55, 0.20, tone), lerp(0.38, 0.14, tone), lerp(0.28, 0.16, tone))
    ctx.set_source_rgba(*c, a)
    ctx.rectangle(x - 60, -h, 22, h)
    ctx.rectangle(x + 38, -h, 22, h)
    ctx.fill()
    ctx.move_to(x - 60, -h)
    ctx.arc(x, -h, 60, math.pi, 2 * math.pi)
    ctx.line_to(x + 38, -h)
    ctx.arc_negative(x, -h, 38, 2 * math.pi, math.pi)
    ctx.close_path()
    ctx.fill()


def wall(ctx, t, glow_level, shatter=0.0):
    """the sandstone wall NOT YET attacks: strata, cracks that glow from inside"""
    x0 = WALL_X
    g = cairo.LinearGradient(x0, 0, x0 + 300, 0)
    g.add_color_stop_rgb(0, 0.78, 0.60, 0.40)
    g.add_color_stop_rgb(1, 0.60, 0.43, 0.28)
    ctx.set_source(g)
    ctx.rectangle(x0, -520, 420, 520)
    ctx.fill()
    for r in range(18):
        y = -520.0 + r * 29.0
        off = 0.0 if r % 2 == 0 else 34.0
        x = x0 + off - 34.0
        k = 0
        while x < x0 + 420:
            w_ = 54.0 + 34.0 * hn(r * 23 + k)
            sh_ = 0.88 + 0.22 * hn(r * 13 + k + 5)
            ctx.set_source_rgba(0.74 * sh_, 0.56 * sh_, 0.38 * sh_, 0.55)
            ctx.rectangle(max(x, x0) + 1.0, y + 1.0, w_ - 2.0 - max(0.0, x0 - x), 27.0)
            ctx.fill()
            x += w_
            k += 1
    ctx.set_source_rgba(0.2, 0.12, 0.06, 0.5)
    ctx.rectangle(x0 - 2, -520, 3, 520)
    ctx.fill()
    # the cracks: they grow with the days and they glow
    lv = crack_level(t)
    cracks = [((x0, -72.0), [(-14, -30), (-8, -70), (-22, -118), (-12, -170)]),
              ((x0, -72.0), [(14, 20), (6, 50), (20, 80)]),
              ((x0 + 6, -110.0), [(40, -20), (84, -46), (130, -34), (176, -70)]),
              ((x0 + 6, -40.0), [(50, 14), (92, 6), (140, 24)]),
              ((x0 + 30, -150.0), [(30, -40), (70, -60), (116, -120), (150, -160)]),
              ((x0 + 60, -30.0), [(20, -50), (60, -40), (96, -90), (130, -140), (170, -150)]),
              ((x0 + 80, -200.0), [(-20, 40), (20, 90), (60, 110)]),
              ((x0 + 20, -230.0), [(40, -20), (80, -50), (130, -40), (200, -90)])]
    for ci, (start, pts) in enumerate(cracks):
        need = ci / len(cracks)
        a = clamp((lv - need * 0.85) / 0.25)
        if a <= 0.0:
            continue
        n = max(1, int(math.ceil(len(pts) * a)))
        path = [start] + [(start[0] + dx, start[1] + dy) for dx, dy in pts[:n]]
        for width, colr, al in ((7.0, (1.0, 0.78, 0.30), 0.18 * lv), (3.0, (1.0, 0.85, 0.40), 0.55 * lv), (1.4, (1.0, 0.98, 0.80), 0.9 * lv)):
            ctx.set_source_rgba(colr[0], colr[1], colr[2], al * (0.85 + 0.15 * math.sin(t * 4.0 + ci)))
            ctx.set_line_width(width)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.move_to(*path[0])
            for pt in path[1:]:
                ctx.line_to(*pt)
            ctx.stroke()
    if lv > 0.35:
        radial(ctx, (x0 + 30, -90), 220.0, (255, 200, 90), 0.35 * (lv - 0.35))
    # chunks and sand that fall from the cracks at the end
    if 21.0 < t < T_BOOM:
        u = smoothstep((t - 21.0) / 1.5)
        for i in range(24):
            v = (t * (1.0 + hn(i)) + hn(i + 20)) % 1.0
            ctx.set_source_rgba(0.80, 0.65, 0.42, 0.8 * u * (1 - v))
            ctx.arc(x0 + 12.0 + 90.0 * hn(i + 5), -250.0 + 250.0 * v, 1.4 + 1.4 * hn(i), 0, 2 * math.pi)
            ctx.fill()


def mound(ctx, t, found):
    """GOOD ENOUGH's little dune: he digs into it and hits gold"""
    ctx.set_source_rgb(0.80, 0.62, 0.40)
    ctx.move_to(MOUND_X - 40, 0)
    ctx.curve_to(MOUND_X - 20, -4, MOUND_X - 10, -50, MOUND_X + 4, -52)
    ctx.curve_to(MOUND_X + 60, -52, MOUND_X + 100, -10, MOUND_X + 140, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.55, 0.38, 0.22, 0.5)
    ctx.set_line_width(1.6)
    ctx.move_to(MOUND_X - 6, -44)
    ctx.curve_to(MOUND_X + 40, -34, MOUND_X + 90, -22, MOUND_X + 130, -6)
    ctx.stroke()
    if t > T_FIND - 0.5 and t < T_FIND + 0.9:
        k = smoothstep((t - (T_FIND - 0.5)) / 0.4)
        radial(ctx, (MOUND_X + 2, -30), 70.0 + 30.0 * math.sin(t * 20.0), (255, 235, 140), 0.9 * k)
        ctx.set_source_rgba(1.0, 0.95, 0.6, k)
        for i in range(6):
            a = i * math.pi / 3 + t * 3
            ctx.move_to(MOUND_X + 2, -30)
            ctx.line_to(MOUND_X + 2 + 38 * math.cos(a), -30 + 38 * math.sin(a))
            ctx.set_line_width(1.8)
            ctx.stroke()
    if t < T_FIND + 0.3 and t > T_FIND - 0.4:
        ctx.set_source_rgb(0.96, 0.78, 0.22)
        ctx.arc(MOUND_X + 2, -30, 4.0, 0, 2 * math.pi)
        ctx.fill()


def signpost(ctx, t):
    """the counter: a wooden sign in the sand that shows the day"""
    x = -34.0
    lab = None
    for tt, s in DAYS:
        if t >= tt:
            lab = (tt, s)
    if lab is None or t >= T_TRAIN:
        return
    tt, s = lab
    ctx.set_source_rgb(0.30, 0.20, 0.12)
    ctx.rectangle(x - 3, -118, 6, 118)
    ctx.fill()
    sw = 7.0 * math.exp(-(t - tt) * 5.0) * math.sin((t - tt) * 30.0) * 0.1
    ctx.save()
    ctx.translate(x, -108.0)
    ctx.rotate(sw)
    ctx.set_source_rgb(0.56, 0.38, 0.20)
    ea.rrect(ctx, -34, -2, 68, 30, 4)
    ctx.fill()
    ctx.set_source_rgb(0.30, 0.20, 0.10)
    ctx.set_line_width(2)
    ea.rrect(ctx, -34, -2, 68, 30, 4)
    ctx.stroke()
    text(ctx, "DAY " + s, 0, 20, 21, (255, 240, 205), 1.0, "c", False, "cond", 2.0)
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- the reveal
def temple(ctx, t):
    if t < T_BOOM:
        return
    u = smoothstep((t - T_BOOM) / 1.2)
    cx_, cy_ = 230.0, -250.0
    radial(ctx, (cx_, cy_), 700.0, (255, 215, 120), 0.55 * u)
    ctx.save()
    ctx.translate(cx_, cy_ + 40.0 * (1 - u))
    s = 1.0
    # rays
    ctx.set_source_rgba(1.0, 0.9, 0.5, 0.10 * u)
    for i in range(14):
        a = i * math.pi / 7 + t * 0.15
        ctx.move_to(0, 0)
        ctx.arc(0, 0, 520, a, a + 0.12)
        ctx.close_path()
        ctx.fill()
    # the headdress
    ctx.set_source_rgb(0.95, 0.74, 0.18)
    ctx.move_to(-150, -170)
    ctx.line_to(150, -170)
    ctx.line_to(210, 200)
    ctx.line_to(120, 210)
    ctx.line_to(-120, 210)
    ctx.line_to(-210, 200)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.35, 0.22, 0.05, 0.55)
    ctx.set_line_width(5)
    for i in range(-5, 6):
        ctx.move_to(i * 24, -170)
        ctx.line_to(i * 34, 205)
        ctx.stroke()
    # the face
    g = cairo.RadialGradient(-30, -60, 10, 0, 0, 160)
    g.add_color_stop_rgb(0, 1.0, 0.92, 0.55)
    g.add_color_stop_rgb(1, 0.90, 0.66, 0.16)
    ctx.set_source(g)
    ctx.save()
    ctx.scale(0.78, 1.0)
    ctx.arc(0, 0, 150, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.10, 0.07, 0.04)                                    # kohl eyes and brows
    for ex_ in (-52, 52):
        ctx.save()
        ctx.translate(ex_, -34)
        ctx.scale(1.0, 0.45)
        ctx.arc(0, 0, 30, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
        ctx.set_line_width(7)
        ctx.move_to(ex_ - 36, -62)
        ctx.line_to(ex_ + 36, -66 if ex_ > 0 else -62)
        ctx.stroke()
    ctx.set_source_rgba(1.0, 0.95, 0.7, 0.9)
    for ex_ in (-52, 52):
        ctx.arc(ex_, -34, 5, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(0.60, 0.40, 0.08)
    ctx.set_line_width(6)
    ctx.move_to(-22, 60)
    ctx.curve_to(-8, 72, 8, 72, 22, 60)
    ctx.stroke()
    ctx.move_to(0, -10)
    ctx.line_to(-10, 40)
    ctx.line_to(10, 40)
    ctx.stroke()
    ctx.restore()
    # sparkles
    for i in range(30):
        a = 0.5 + 0.5 * math.sin(t * 5 + i * 2.1)
        ctx.set_source_rgba(1, 0.98, 0.8, a * u)
        sx_, sy_ = cx_ - 230 + 460 * hn(i + 3), cy_ - 260 + 520 * hn(i + 9)
        ctx.set_line_width(1.6)
        ctx.move_to(sx_ - 6, sy_)
        ctx.line_to(sx_ + 6, sy_)
        ctx.move_to(sx_, sy_ - 6)
        ctx.line_to(sx_, sy_ + 6)
        ctx.stroke()


def boom_fx(ctx, t):
    if not (T_BOOM <= t < T_BOOM + 1.6):
        return
    w = t - T_BOOM
    e = 1.0 - w / 1.6
    for i in range(46):
        ang = -math.pi * (0.0 + 1.0 * hn(i + 3)) * 0.9 - 0.05
        sp = 120.0 + 420.0 * hn(i + 17)
        x = WALL_X + 30.0 + math.cos(ang) * sp * w * 0.9
        y = -90.0 + math.sin(ang) * sp * w + 420.0 * w * w
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(w * 6.0 * (hn(i) - 0.5) * 4)
        ctx.set_source_rgba(0.72, 0.55, 0.36, clamp(e * 1.5))
        ctx.rectangle(-7 - 6 * hn(i + 8), -5 - 5 * hn(i + 9), 14 + 12 * hn(i + 8), 10 + 10 * hn(i + 9))
        ctx.fill()
        ctx.restore()
    for i in range(10):
        ctx.set_source_rgba(0.9, 0.78, 0.55, 0.35 * e)
        ctx.arc(WALL_X + 40.0 + 120.0 * w * (0.4 + hn(i)), -80.0 - 60.0 * hn(i + 4) * w, 30.0 + 70.0 * w, 0, 2 * math.pi)
        ctx.fill()
    if w < 0.18:
        radial(ctx, (WALL_X + 30.0, -100.0), 700.0, (255, 240, 190), 0.95 * (1 - w / 0.18))


# ----------------------------------------------------------------------------------------------------------- training props
def draw_dumbbells(ctx, p, t):
    for h in (p["hN"], p["hF"]):
        ctx.set_source_rgb(0.28, 0.27, 0.30)
        ctx.set_line_width(3.0)
        ctx.move_to(h[0] - 9, h[1])
        ctx.line_to(h[0] + 9, h[1])
        ctx.stroke()
        for sx in (-10, 10):
            ctx.set_source_rgb(0.50, 0.46, 0.42)
            ea.rrect(ctx, h[0] + sx - 6, h[1] - 9, 12, 18, 3)
            ctx.fill()
            ctx.set_source_rgb(0.15, 0.13, 0.12)
            ctx.set_line_width(1.2)
            ea.rrect(ctx, h[0] + sx - 6, h[1] - 9, 12, 18, 3)
            ctx.stroke()


def pullup_props(ctx):
    ctx.set_source_rgb(0.62, 0.45, 0.30)
    for x in (-52, 52):
        ctx.rectangle(x - 9, -200, 18, 200)
        ctx.fill()
    ctx.set_source_rgb(0.40, 0.24, 0.12)
    ctx.rectangle(-60, -208, 120, 10)
    ctx.fill()
    ctx.set_source_rgb(0.75, 0.75, 0.80)
    ctx.set_line_width(4)
    ctx.move_to(-52, -190)
    ctx.line_to(52, -190)
    ctx.stroke()


def bench_props(ctx, p, c):
    ctx.set_source_rgb(0.55, 0.45, 0.35)                                      # a stone slab on two blocks
    ctx.rectangle(-70, -28, 100, 10)
    ctx.fill()
    ctx.set_source_rgb(0.42, 0.34, 0.27)
    ctx.rectangle(-62, -18, 20, 18)
    ctx.rectangle(10, -18, 20, 18)
    ctx.fill()
    h = p["hN"]
    ctx.set_source_rgb(0.75, 0.75, 0.80)
    ctx.set_line_width(3.5)
    ctx.move_to(h[0] - 50, h[1])
    ctx.line_to(h[0] + 50, h[1])
    ctx.stroke()
    for sx in (-1, 1):
        for k in range(2):
            ctx.set_source_rgb(0.50 - 0.1 * k, 0.46 - 0.1 * k, 0.42 - 0.1 * k)
            ea.rrect(ctx, h[0] + sx * (40 + 9 * k) - 4, h[1] - 14 + 3 * k, 8, 28 - 6 * k, 2)
            ctx.fill()


def forge_props(ctx, t, u):
    # the furnace behind him
    ctx.set_source_rgb(0.38, 0.25, 0.16)
    ctx.rectangle(40, -170, 120, 170)
    ctx.fill()
    ctx.set_source_rgb(0.10, 0.06, 0.04)
    ea.rrect(ctx, 56, -128, 88, 76, 10)
    ctx.fill()
    fl = 0.8 + 0.2 * math.sin(t * 17.0)
    radial(ctx, (100, -88), 160.0, (255, 130, 40), 0.6 * fl)
    ctx.set_source_rgba(1.0, 0.55, 0.15, 0.9)
    ea.rrect(ctx, 62, -100, 76, 36, 8)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.85, 0.35, 0.9)
    ea.rrect(ctx, 72, -90, 56, 20, 6)
    ctx.fill()
    # the anvil
    ctx.set_source_rgb(0.18, 0.18, 0.22)
    ctx.rectangle(-4, -30, 26, 30)
    ctx.fill()
    ctx.move_to(-26, -36)
    ctx.line_to(48, -36)
    ctx.line_to(36, -48)
    ctx.line_to(-12, -48)
    ctx.close_path()
    ctx.fill()
    # the hot pick head
    hot = clamp(0.5 + 0.5 * math.sin(t * 2.0)) * 0.3 + 0.7
    ctx.set_source_rgb(1.0, 0.5 * hot, 0.12)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-4, -50)
    ctx.curve_to(8, -62, 22, -62, 34, -50)
    ctx.stroke()
    radial(ctx, (15, -55), 50.0, (255, 150, 60), 0.7)


def forge_hammer(ctx, p, u):
    hN, hF = p["hN"], p["hF"]
    dx, dy = hN[0] - hF[0], hN[1] - hF[1]
    d = math.hypot(dx, dy) or 1.0
    ux, uy = dx / d, dy / d
    nx, ny = -uy, ux
    b = (hN[0] + ux * 22.0, hN[1] + uy * 22.0)
    ctx.set_source_rgb(0.42, 0.28, 0.14)
    ctx.set_line_width(4.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(hF[0] - ux * 10, hF[1] - uy * 10)
    ctx.line_to(*b)
    ctx.stroke()
    ctx.set_source_rgb(0.25, 0.26, 0.30)
    ctx.save()
    ctx.translate(*b)
    ctx.rotate(math.atan2(uy, ux))
    ea.rrect(ctx, -4, -11, 14, 22, 2)
    ctx.fill()
    ctx.restore()


def training_bg(ctx, t):
    sky(ctx, t, 0.35)
    ground(ctx, t, 0.35)


# ----------------------------------------------------------------------------------------------------------- camera
def cam_of(t):
    sc = scene_of(t)
    if sc == "dig1":
        return (-4.0, -118.0, 3.3)
    if sc == "dig2":
        k = ease_in_out_sine(prog(t, T_S2, T_S2 + 1.2))
        return (lerp(-4.0, 62.0, k), -115.0, lerp(3.3, 3.4, k))
    if sc in ("curl", "pull", "bench", "forge"):
        if sc == "forge":
            return (30.0, -105.0, 3.4)
        if sc == "pull":
            return (0.0, -120.0, 3.4)
        return (0.0, -105.0, 3.4)
    if t < T_BOOM + 0.2:
        k = ease_in_out_sine(prog(t, T_YEAR, T_YEAR + 0.9))
        return (62.0, -115.0, 3.4)
    k = ease_in_out_sine(prog(t, T_BOOM + 0.6, T_REVEAL + 1.2))
    return (lerp(62.0, 120.0, k), lerp(-115.0, -235.0, k), lerp(3.4, 1.55, k))


def shake(t):
    sx = sy = 0.0
    hits = impacts(t)
    for tt in hits:
        if 0 <= t - tt < 0.3:
            e = 1.3 * math.exp(-(t - tt) * 14.0)
            sx += e * math.sin((t - tt) * 70.0)
            sy += e * math.cos((t - tt) * 60.0)
    if T_BOOM <= t < T_BOOM + 1.0:
        e = 14.0 * math.exp(-(t - T_BOOM) * 6.0)
        sx += e * math.sin((t - T_BOOM) * 47.0)
        sy += e * math.cos((t - T_BOOM) * 41.0)
    if 21.0 < t < T_BOOM:
        sx += 1.6 * math.sin(t * 64.0) * smoothstep((t - 21.0) / 1.2)
        sy += 1.6 * math.cos(t * 57.0) * smoothstep((t - 21.0) / 1.2)
    return sx, sy


CUTS = [T_S2, T_TRAIN, 14.0, 15.6, 17.2, T_YEAR, T_REVEAL]


def dip(t):
    d = 1.0
    for tc in CUTS:
        if abs(t - tc) < 0.05:
            d = min(d, 0.3 + 0.7 * abs(t - tc) / 0.05)
    return d


CAPS = [("NOT YET", 20.4, 22.1, "ny"), ("NOW.", 22.4, 23.7, "ny"), ("GOOD ENOUGH?", 27.4, 29.4, "ge")]


def captions(c2, t):
    for s_, t0, t1, who in CAPS:
        a = smoothstep((t - t0) / 0.18) * (1.0 - smoothstep((t - t1 + 0.2) / 0.2))
        if a > 0.01:
            colr = CREAM if who == "ny" else (126, 226, 232)
            w = text_w(c2, s_, 70, "cond", 4.0) + 70
            c2.set_source_rgba(0.02, 0.02, 0.03, 0.55 * a)
            ea.rrect(c2, W / 2 - w / 2, 1620, w, 108, 54)
            c2.fill()
            text(c2, s_, W / 2, 1696, 70, colr, a, "c", False, "cond", 4.0)


def tags(c2, t, cam):
    """GOOD ENOUGH / NOT YET labels over the heads in the first scene"""
    if t > T_S2 - 0.2:
        return
    cx, cy, z = cam
    a = smoothstep((t - 0.1) / 0.3) * (1.0 - smoothstep((t - 4.0) / 0.5))
    for name, x, colr in (("GOOD ENOUGH", GE_X + 8.0, (126, 226, 232)), ("NOT YET", NY_X + 8.0, CREAM)):
        if name == "GOOD ENOUGH" and t > T_LEAVE:
            continue
        sx = W / 2 + (x - cx) * z
        sy = H / 2 + (-210.0 - cy) * z
        w = text_w(c2, name, 44, "cond", 3.0) + 40
        c2.set_source_rgba(0.02, 0.02, 0.03, 0.6 * a)
        ea.rrect(c2, sx - w / 2, sy - 34, w, 62, 31)
        c2.fill()
        text(c2, name, sx, sy + 14, 44, colr, a, "c", False, "cond", 3.0)


# ----------------------------------------------------------------------------------------------------------- the frame
def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    sc = scene_of(t)
    if sc in ("dig1", "dig2", "dig3"):
        # time passes: the sky runs through days and nights while the sign counts
        tone = 0.0
        if T_S2 <= t < T_TRAIN:
            tone = 0.5 - 0.5 * math.cos((t - T_S2) * 3.2)
            tone = 0.85 * tone
        if sc == "dig3":
            tone = 0.0 if t < T_BOOM else 0.0
        sky(ctx, t, tone)
        ruin_arch(ctx, -180.0, 190.0, 1.0, tone)
        ground(ctx, t, tone)
        mound(ctx, t, t > T_FIND)
        if t >= T_BOOM:
            temple(ctx, t)
        if t < T_BOOM:
            wall(ctx, t, crack_level(t))
        else:
            ctx.save()
            ctx.rectangle(WALL_X, -600, 1.0, 1.0)
            ctx.restore()
        signpost(ctx, t)
        if t < T_BOOM + 0.1 or t >= T_BOOM:
            pass
        hits = impacts(t)
        ge = ge_state(t)
        if ge[4]:
            draw_ge(ctx, ge[0], ge[1], t, ge[2], ge[3])
        ny, ex_n, held, bulk, extra = ny_state(t)
        if held == "chisel":
            draw_ny(ctx, ny, ex_n, t, None, bulk)
            h = ny["hN"]
            ctx.set_source_rgb(0.62, 0.62, 0.68)
            ctx.set_line_width(3)
            ctx.move_to(h[0] - 2, h[1] + 2)
            ctx.line_to(h[0] + 14, h[1] - 4)
            ctx.stroke()
        else:
            draw_ny(ctx, ny, ex_n, t, held, bulk, forged=(sc == "dig3"), glow=(0.5 if sc == "dig3" else 0.0))
        impact_fx(ctx, t, WALL_X, -62.0, [h for h in hits if h >= 5.4], 3)
        impact_fx(ctx, t, MOUND_X + 8.0, -34.0, [h for h in hits if h < 4.0], 9)
        boom_fx(ctx, t)
        if t >= T_BOOM + 0.8 and ge[4]:
            pass
    elif sc == "curl":
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        ctx.save()
        draw_ny(ctx, ny, ex_n, t, None, bulk)
        draw_dumbbells(ctx, ny, t)
        ctx.restore()
    elif sc == "pull":
        training_bg(ctx, t)
        pullup_props(ctx)
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, None, bulk)
    elif sc == "bench":
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, None, bulk)
        bench_props(ctx, ny, 0.0)
    else:
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        forge_props(ctx, t, extra)
        draw_ny(ctx, ny, ex_n, t, None, bulk)
        forge_hammer(ctx, ny, extra)
        u = extra
        if 0.66 < u < 1.0 or u < 0.05:
            e = 1.0 - clamp((u - 0.66) / 0.3) if u > 0.66 else 0.6
            for i in range(24):
                ang = -math.pi * (0.1 + 0.8 * hn(i + int(t * 1.3) * 7))
                sp = 60.0 + 160.0 * hn(i + 31)
                tt = ((u - 0.66) % 1.0) if u > 0.66 else (u + 0.34)
                ctx.set_source_rgba(1.0, 0.75, 0.3, e)
                ctx.arc(15 + math.cos(ang) * sp * tt * 0.5, -50 + math.sin(ang) * sp * tt * 0.6 + 300 * tt * tt, 1.6, 0, 2 * math.pi)
                ctx.fill()
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.30, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    # the hook line
    a = smoothstep((t - 0.1) / 0.3) * (1.0 - smoothstep((t - 2.4) / 0.4))
    if a > 0.01:
        text(c2, "SAME DESERT.", W / 2, 250, 84, CREAM, a, "c", True, "cond", 4.0)
        text(c2, "TWO ANSWERS.", W / 2, 342, 84, GOLD, a, "c", True, "cond", 4.0)
    tags(c2, t, cam)
    # 1 YEAR LATER
    if T_YEAR - 0.05 <= t < T_YEAR + 1.6:
        a_ = smoothstep((t - T_YEAR) / 0.2) * (1.0 - smoothstep((t - T_YEAR - 1.1) / 0.4))
        text(c2, "1 YEAR LATER", W / 2, 260, 96, CREAM, a_, "c", True, "cond", 5.0)
    # a flash between the collapse and the training
    if T_TRAIN - 0.15 <= t < T_TRAIN + 0.35:
        fa = 1.0 - abs(t - (T_TRAIN + 0.08)) / 0.27
        if fa > 0:
            c2.set_source_rgba(1.0, 0.96, 0.88, clamp(fa))
            c2.rectangle(0, 0, W, H)
            c2.fill()
    captions(c2, t)
    if t > 28.3:
        k1 = ease_out_cubic(prog(t, 28.3, 28.9))
        k2 = ease_out_cubic(prog(t, 28.9, 29.5))
        old_lines(c2, "GOOD ENOUGH.", "OR NOT YET.", k1, k2)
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


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 1.8, 2.6, 3.6, 4.8, 6.2, 7.6, 9.4, 11.2, 12.2, 13.0, 14.8, 16.4, 18.0, 19.5, 21.2, 22.9, 24.6, 26.4, 28.0, 29.8]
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
