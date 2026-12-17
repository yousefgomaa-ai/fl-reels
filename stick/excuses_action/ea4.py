#!/usr/bin/env python3
"""COMFORT vs GROWTH - three challenges (CLIMB A WALL / CROSS A NARROW BRIDGE / JUMP A GAP), 12 s each, 36 s, 60 fps, silent.
Same engine as ea3.py (rig, IK, cel-shaded stickmen, post, UI). Handle @Two_PathsStories at the top.

  python3 ea4.py stills [t ...]   |   python3 ea4.py motion   |   python3 ea4.py render
"""
import math
import os
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

import ea
import ea3
from ea import (W, H, HERE, GOLD, RED, GREY, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, draw_char, radial, col, light_cone)
from ea3 import cam_from, with_shake, begin_world, particles_generic, aura_draw, stand_pose, Chal

ea3.NAME_E, ea3.NAME_A = "COMFORT", "GROWTH"
ea3.WIN_WORDS = ("GROWTH", "WINS")
ea3.OUT_NAME = "comfort_growth_60fps.mp4"
ea3.WATERMARK = ea.WATERMARK


def dim_y(ctx, cam, yE, yA, rectE, rectA, fin=1.0):
    wa = smoothstep(clamp((cam[1] - yE) / (yA - yE)))
    for r, d in ((rectE, 0.5 * wa * fin), (rectA, 0.5 * (1 - wa) * fin)):
        if d > 0.01:
            ctx.set_source_rgba(0.02, 0.02, 0.04, d)
            ctx.rectangle(*r)
            ctx.fill()


def dim_x(ctx, cam, xE, xA, rectE, rectA, fin=1.0):
    wa = smoothstep(clamp((cam[0] - xE) / (xA - xE)))
    for r, d in ((rectE, 0.5 * wa * fin), (rectA, 0.5 * (1 - wa) * fin)):
        if d > 0.01:
            ctx.set_source_rgba(0.02, 0.02, 0.04, d)
            ctx.rectangle(*r)
            ctx.fill()


def pw_keys(keys, t, default=None):
    """piecewise-linear value from (t, v) keys"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return lerp(v0, v1, (t - t0) / (t1 - t0))
    return keys[-1][1]


def blend_pose(a, b, k, planted=False):
    out = dict(b)
    for key in ("pelvis", "fL", "fR"):
        out[key] = (lerp(a[key][0], b[key][0], k), lerp(a[key][1], b[key][1], k))
    out["lean"] = lerp(a["lean"], b["lean"], k)
    for key in ("fL", "fR"):                                        # keep both feet within the leg's reach (76) of the pelvis
        dx, dy = out[key][0] - out["pelvis"][0], out[key][1] - out["pelvis"][1]
        d = math.hypot(dx, dy)
        if d > 76.0:
            out[key] = (out["pelvis"][0] + dx * 76.0 / d, out["pelvis"][1] + dy * 76.0 / d)
    if planted is False:
        out["plL"] = out["plR"] = False
    return out


def clamp_reach(p, lim=76.0):
    for key in ("fL", "fR"):
        dx, dy = p[key][0] - p["pelvis"][0], p[key][1] - p["pelvis"][1]
        d = math.hypot(dx, dy)
        if d > lim:
            p[key] = (p["pelvis"][0] + dx * lim / d, p["pelvis"][1] + dy * lim / d)
    return p


def sit_pose(px, py, fL, fR, slump, br, lean0=22.0):
    return dict(pelvis=(px, py), fL=fL, fR=fR, plL=True, plR=True, lean=math.radians(lean0 + 42 * slump), swing=0.0, c=0.0, kind="sit", arms="knees",
                slump=slump, breath=br)


def flat_gait(x0, y, s, SL, t, hip=72.0, lift=16.0, lean=0.12, ysw=None):
    """walk/run along a flat line: feet on a lattice x0 + i*SL (they never slide); the rear foot swings past the front one"""
    n = int(math.floor(s))
    c = s - n
    fy = (lambda x: y + (ysw(x) if ysw else 0.0))
    P = lambda i: (x0 + i * SL, fy(x0 + i * SL) - 3)
    e = ease_in_out_sine(prog(c, 0.08, 0.92))
    a, b = P(n), P(n + 2)
    rear = (lerp(a[0], b[0], e), lerp(a[1], b[1], e) - lift * math.sin(math.pi * e))
    front = P(n + 1)
    L_even = (n % 2 == 0)
    if L_even:
        fL, fR = rear, front
        plL, plR = (c < 0.08 or c > 0.92), True
    else:
        fL, fR = front, rear
        plL, plR = True, (c < 0.08 or c > 0.92)
    mid = ((fL[0] + fR[0]) / 2, (fL[1] + fR[1]) / 2)
    pelvis = (mid[0], mid[1] - hip + 3.0 * math.sin(2 * math.pi * c))
    return dict(pelvis=pelvis, fL=fL, fR=fR, plL=plL, plR=plR, lean=lean, swing=math.sin(math.pi * s), c=c, kind="climb", arms="swing", slump=0.0,
                breath=math.sin(t * 6))


def mono_slow(t, at, k):
    return t if t < at else at + k * (t - at)


# =====================================================================================================  1. CLIMB A WALL
WX = {"E": -560.0, "A": 330.0}
RUNG = 44.0
NR = 19
LEDGE_Y = -(NR + 0.7) * RUNG
W_SLOW_AT, W_SLOW_K = 8.2, 0.35
W_KEYS = [(0.0, 0.0), (8.2, 17.0), (8.7, 19.0)]
W_ARR = W_SLOW_AT + (8.7 - W_SLOW_AT) / W_SLOW_K                # about 9.63 s: Growth reaches the top
W_MANTLE = 0.55
W_TOP = W_ARR + W_MANTLE


def ry(j):
    return -(j * RUNG) - 16.0


def ladder_pose(wx, s, t, fat=0.0, shake=0.0):
    m = s / 2.0

    def A(mm):
        fl = math.floor(mm)
        return 2 * fl + 2 * ease_in_out_sine(clamp((mm - fl) * 2))
    a, b = A(m), 1 + A(m - 0.5)
    fr = m - math.floor(m)
    mean = (a + b) / 2
    sx, sy = shake * math.sin(t * 61), shake * math.sin(t * 47)
    pel = (wx - 38 + sx, ry(mean) - 48 + sy)
    return dict(pelvis=pel, fL=(wx - 15, ry(a) - 2), fR=(wx - 12, ry(b) - 2), plL=fr >= 0.5, plR=fr < 0.5, lean=math.radians(16 + 6 * fat), swing=0.0, c=0.0,
                kind="climb", arms="given", hN=(wx - 5, ry(a + 3)), hF=(wx - 3, ry(b + 3)), slump=0.0, breath=math.sin(t * 6), grip=(a, b))


def w_tau(t):
    return mono_slow(t, W_SLOW_AT, W_SLOW_K)


def w_s(t):
    return pw_keys(W_KEYS, w_tau(t))


def rig_A_wall(t):
    wx = WX["A"]
    fat = smoothstep((t - 2.0) / 5.0)
    g = ladder_pose(wx, min(w_s(t), NR + 0.0), t, fat, 0.9 * fat)
    if t < W_ARR:
        return g
    k = clamp((t - W_ARR) / W_MANTLE)
    top = stand_pose(wx + 70, LEDGE_Y, math.radians(-4), "victory", math.sin(t * 6))
    top["pelvis"] = (wx + 70, LEDGE_Y - 82 - 5 * abs(math.sin((t - W_TOP) * 7)) * smoothstep((t - W_TOP) / 0.3))
    out = blend_pose(g, top, smoothstep(k), planted=False)
    out["pelvis"] = (out["pelvis"][0], out["pelvis"][1] - 38 * math.sin(math.pi * k))
    clamp_reach(out)
    hands = ((wx + 20, LEDGE_Y - 3), (wx + 6, LEDGE_Y - 3))
    out["arms"] = "victory" if t >= W_TOP else "given"
    out["hN"] = (lerp(g["hN"][0], hands[0][0], smoothstep(k)), lerp(g["hN"][1], hands[0][1], smoothstep(k)))
    out["hF"] = (lerp(g["hF"][0], hands[1][0], smoothstep(k)), lerp(g["hF"][1], hands[1][1], smoothstep(k)))
    out["plL"] = out["plR"] = t >= W_TOP
    out["kind"] = "stand" if t >= W_TOP else "climb"
    return out


E_W_KEYS = [(0.0, 0.0), (1.1, 3.0), (2.3, 3.0), (3.0, 0.0), (99.0, 0.0)]


def rig_E_wall(t):
    wx = WX["E"]
    br = math.sin(t * 2.2)
    couch_x = wx - 175.0
    if t < 3.0:
        s = pw_keys(E_W_KEYS, t)
        shake = 2.2 * smoothstep((t - 1.1) / 0.6) * (t < 2.3) * 1.0
        return ladder_pose(wx, s, t, 0.0, shake)
    slump = smoothstep((t - 5.6) / 3.0)
    sit = sit_pose(couch_x, -26.0, (couch_x + 52, -3.0), (couch_x + 66, -3.0), slump, br)
    if t >= 4.0:
        return sit
    base = ladder_pose(wx, 0.0, t)
    base = dict(base, pelvis=(wx - 34, -78), fL=(wx - 28, -3), fR=(wx - 12, -3), plL=True, plR=True, lean=math.radians(6), arms="hang", kind="stand")
    return blend_pose(base, dict(sit), smoothstep(t - 3.0), planted=False) if t > 3.0 else base


W_BUB = [("E", 0.4, 2.2, ["TOO", "HIGH"], 1), ("A", 2.3, 3.6, ["ONE", "MORE"], 1), ("E", 4.4, 6.3, ["SO", "COMFY"], 1), ("A", 5.4, 6.8, ["NOT", "STOPPING"], 1),
         ("E", 7.0, 9.0, ["MAYBE", "TOMORROW"], 1)]
W_CAM = [(0.0, "A", 2.7, 0, 80, -40), (0.8, "A", 2.6, 0, 80, -40), (1.5, "E", 2.9, 0, 80, -35), (3.2, "E", 2.9, 0, 80, -35), (4.1, "A", 2.5, 0, 80, -45),
         (6.2, "A", 2.6, 0, 80, -50), (6.8, "E", 3.0, -4, 60, -35), (8.0, "E", 3.1, -5, 60, -35), (8.7, "A", 2.7, 0, 80, -45),
         (W_ARR, "A", 3.1, 0, 60, -50), (W_TOP + 0.2, "A", 3.2, 0, 40, -70), (W_TOP + 1.2, "wide", 0.62, 0, 0, 0), (12.0, "wide", 0.56, 0, 0, 0)]


def w_target(name, t):
    if name == "wide":
        return (-120.0, -430.0)
    return (rig_A_wall(t) if name == "A" else rig_E_wall(t))["pelvis"]


def cam_wall(t):
    return with_shake(cam_from(W_CAM, w_target, t), t, [(W_ARR, 12.0), (W_TOP, 16.0)])


def sky_wall(ctx, t, cam):
    ea.sky_and_city(ctx, t, (cam[0], cam[1], cam[2], cam[3], 0, 0))


def draw_wall(ctx, t, cam):
    begin_world(ctx, cam)
    ea.cloud_sea(ctx, t, cam, False)
    rE, rA = rig_E_wall(t), rig_A_wall(t)
    for lane in ("E", "A"):
        wx = WX[lane]
        top = LEDGE_Y if lane == "A" else -(NR + 0.7) * RUNG
        g = cairo.LinearGradient(0, top, 0, 60)
        g.add_color_stop_rgb(0, 0.26, 0.28, 0.44)
        g.add_color_stop_rgb(1, 0.09, 0.09, 0.15)
        ctx.set_source(g)
        ctx.rectangle(wx, top, 230, -top + 900)
        ctx.fill()
        for j in range(0, 22):
            ctx.set_source_rgba(0, 0, 0, 0.30)
            ctx.rectangle(wx, ry(j) - 6, 230, 3)
            ctx.fill()
        ctx.set_source_rgba(0.62, 0.66, 0.82, 0.55)
        ctx.set_line_width(3)
        ctx.move_to(wx, top)
        ctx.line_to(wx, 0)
        ctx.stroke()
        # the ledge at the top
        ctx.set_source_rgb(0.20, 0.21, 0.30)
        ctx.rectangle(wx - 4, top, 420, 30)
        ctx.fill()
        ctx.set_source_rgba(1, 0.8, 0.3, 0.9 if lane == "A" else 0.35)
        ctx.set_line_width(4)
        ctx.move_to(wx - 4, top)
        ctx.line_to(wx + 416, top)
        ctx.stroke()
        # the holds; GROWTH's light up as his hands pass them
        grip = rA["grip"] if lane == "A" and "grip" in rA else None
        for j in range(0, NR + 2):
            lit = lane == "A" and (grip is not None and j <= max(grip) + 3 or t >= W_ARR)
            ctx.set_source_rgb(*((1.0, 0.8, 0.35) if lit else (0.38, 0.42, 0.58)))
            rrect_ = (wx - 9, ry(j) - 4, 18, 9)
            ea.rrect(ctx, *rrect_, 3)
            ctx.fill()
            if lit:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (wx - 2, ry(j)), 24, GOLD, 0.35)
                ctx.restore()
    # the ground and COMFORT's corner: a couch and a warm lamp
    ctx.set_source_rgb(0.07, 0.07, 0.10)
    ctx.rectangle(-1800, 0, 4200, 900)
    ctx.fill()
    ctx.set_source_rgba(0.62, 0.66, 0.82, 0.5)
    ctx.set_line_width(3)
    ctx.move_to(-1800, 0)
    ctx.line_to(2400, 0)
    ctx.stroke()
    cx0 = WX["E"] - 175.0
    ctx.set_source_rgb(0.42, 0.20, 0.16)
    ea.rrect(ctx, cx0 - 90, -44, 180, 44, 14)
    ctx.fill()
    ctx.set_source_rgb(0.55, 0.26, 0.20)
    ea.rrect(ctx, cx0 - 108, -96, 46, 96, 14)
    ctx.fill()
    ctx.set_source_rgb(0.62, 0.30, 0.22)
    ea.rrect(ctx, cx0 - 80, -58, 160, 22, 10)
    ctx.fill()
    radial(ctx, (cx0 + 120, -170), 190, (255, 180, 90), 0.22)
    ctx.set_source_rgb(0.2, 0.2, 0.25)
    ctx.rectangle(cx0 + 118, -170, 4, 170)
    ctx.fill()
    disc(ctx, (cx0 + 120, -176), 11, (255, 220, 150))
    # characters
    light_cone(ctx, "E", rE, 1.0 if t < 5.5 else 0.0 if t > 8.5 else lerp(1.0, 0.2, prog(t, 5.5, 8.5)) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 31) * math.sin(t * 17))))
    pe = draw_char(ctx, rE, "E", t, tint=smoothstep((t - 6.0) / 2.6))
    light_cone(ctx, "A", rA, 1.0)
    a = 0.6 * smoothstep((t - 2.0) / 6.0)
    a = lerp(a, 1.0, smoothstep((t - W_TOP) / 0.8)) if t >= W_TOP else a
    aura_draw(ctx, rA["pelvis"], a)
    pa = draw_char(ctx, rA, "A", t)
    particles_generic(ctx, t, "A", rA["pelvis"], pa["head"], smoothstep((t - 2.0) / 5.0), a, W_TOP)
    ea.cloud_sea(ctx, t, cam, True)
    dim_x(ctx, cam, WX["E"], WX["A"], (WX["E"] - 800, -1500, 1200, 1700), (WX["A"] - 500, -1500, 1400, 1700), 1 - smoothstep(prog(t, W_TOP + 0.3, W_TOP + 1.3)))
    ctx.restore()
    return pe, pa


def disc(ctx, p, r, c):
    ea.disc(ctx, p, r, c)


def wall_counter(u):
    return ("HEIGHT", f"{int(max(0, round(w_s(u) * 0.55)))}M") if u < W_TOP else ("HEIGHT", f"{int(NR * 0.55)}M")


# =====================================================================================================  2. NARROW BRIDGE
SL = 46.0
BX0 = -SL * 2                     # foot lattice origin
B_END = 15 * SL                   # the bridge spans x = 0 .. 690
B_SLOW_AT, B_SLOW_K = 8.4, 0.35
B_KEYS = [(0.0, 0.0), (8.4, 17.5), (8.9, 19.0)]
B_TOP = B_SLOW_AT + (8.9 - B_SLOW_AT) / B_SLOW_K
BYA, BYE = 0.0, -330.0


def b_tau(t):
    return mono_slow(t, B_SLOW_AT, B_SLOW_K)


def b_s(t):
    return pw_keys(B_KEYS, b_tau(t))


def gust(t):
    return smoothstep((t - 1.5) / 3.0) * (1.0 + 0.5 * math.sin(t * 2.3))


def sway(t, amp=3.0):
    return lambda x: amp * math.sin(x * 0.011 + t * 1.6) if 0 < x < B_END else 0.0


def rig_A_bridge(t):
    s = b_s(t)
    g = flat_gait(BX0, BYA, min(s, 19.0), SL, t, hip=72.0, lift=14.0, lean=math.radians(10) + math.radians(8) * gust(t), ysw=sway(t))
    wob = 7.0 * gust(t) * math.sin(t * 5.3) + 2.5 * math.sin(t * 9)
    g["arms"] = "given"
    sh = (g["pelvis"][0] + 14, g["pelvis"][1] - 50)
    g["hN"], g["hF"] = (sh[0] + 40, sh[1] + 6 + wob), (sh[0] - 38, sh[1] + 6 - wob)
    if t >= B_TOP:
        base = flat_gait(BX0, BYA, 18.999, SL, t, hip=72.0, ysw=sway(t))
        mx_ = (base["fL"][0] + base["fR"][0]) / 2
        top = stand_pose(mx_, BYA, math.radians(-4), "victory", math.sin(t * 6))
        k = smoothstep((t - B_TOP) / 0.35)
        out = blend_pose(dict(base, lean=g["lean"], pelvis=g["pelvis"]), top, k, planted=(k >= 1.0))
        out["arms"] = "victory"
        out["pelvis"] = (out["pelvis"][0], out["pelvis"][1] - 6 * abs(math.sin((t - B_TOP) * 7)) * k)
        out["kind"] = "stand"
        return out
    return g


E_B_KEYS = [(0.0, 0.0), (2.2, 5.0), (3.4, 5.0), (5.2, 1.0), (99.0, 1.0)]


def rig_E_bridge(t):
    br = math.sin(t * 2.2)
    if t < 5.2:
        s = pw_keys(E_B_KEYS, t)
        g = flat_gait(BX0, BYE, s, SL, t, hip=72.0, lift=14.0, lean=math.radians(8), ysw=sway(t))
        wob = (9.0 if t > 2.0 else 3.0) * math.sin(t * 6.1)
        sh = (g["pelvis"][0] + 12, g["pelvis"][1] - 50)
        if 2.2 <= t < 3.6:                                          # the wind catches him: windmilling arms
            w_ = (t - 2.2) * 14.0
            g["arms"] = "given"
            g["hN"] = (sh[0] + 44 * math.cos(w_), sh[1] + 44 * math.sin(w_))
            g["hF"] = (sh[0] + 44 * math.cos(w_ + math.pi), sh[1] + 44 * math.sin(w_ + math.pi))
            g["pelvis"] = (g["pelvis"][0] + 3 * math.sin(t * 17), g["pelvis"][1])
        else:
            g["arms"] = "given"
            g["hN"], g["hF"] = (sh[0] + 38, sh[1] + 6 + wob), (sh[0] - 36, sh[1] + 6 - wob)
        return g
    x0 = -150.0
    slump = smoothstep((t - 7.0) / 3.0)
    sit = sit_pose(x0, BYE - 11, (x0 + 40, BYE - 3), (x0 + 54, BYE - 3), slump, br)
    if t >= 6.0:
        return sit
    last = flat_gait(BX0, BYE, 1.0, SL, t, hip=72.0, ysw=sway(t))
    last["arms"] = "hang"
    return blend_pose(last, sit, smoothstep((t - 5.2) / 0.8), planted=False)


B_BUB = [("E", 0.4, 2.3, ["TOO", "NARROW"], 1), ("A", 1.0, 2.6, ["EYES", "AHEAD"], 1), ("E", 3.7, 5.4, ["NOT", "WORTH", "IT"], 1),
         ("A", 3.4, 4.9, ["DON'T", "LOOK", "DOWN"], 2), ("E", 6.2, 8.2, ["STAY", "SAFE"], 1), ("A", 5.6, 7.2, ["KEEP", "WALKING"], 1)]
B_CAM = [(0.0, "A", 2.6, 0, 70, -45), (0.9, "A", 2.6, 0, 70, -45), (1.5, "E", 2.9, 0, 60, -40), (3.0, "E", 2.9, 0, 60, -40), (4.0, "A", 2.5, 0, 70, -45),
         (5.6, "A", 2.6, 0, 70, -45), (6.3, "E", 3.1, -3, 40, -40), (7.8, "E", 3.2, -4, 40, -40), (8.6, "A", 2.7, 0, 70, -45),
         (B_TOP - 0.6, "A", 3.1, 0, 60, -50), (B_TOP + 0.3, "A", 3.2, 0, 30, -60), (B_TOP + 1.3, "wide", 0.5, 0, 0, 0), (12.0, "wide", 0.46, 0, 0, 0)]


def b_target(name, t):
    if name == "wide":
        return (B_END / 2, -190.0)
    return (rig_A_bridge(t) if name == "A" else rig_E_bridge(t))["pelvis"]


def cam_bridge(t):
    c = with_shake(cam_from(B_CAM, b_target, t), t, [(B_TOP, 14.0)])
    return (c[0], c[1], c[2], c[3] + math.radians(2.0) * gust(t) * math.sin(t * 1.9) * (1 - smoothstep((t - B_TOP) / 0.5)), c[4], c[5])


def sky_cliffs(ctx, t, cam):
    g = cairo.LinearGradient(0, 0, 0, H)
    dawn = smoothstep((t - 9.0) / 2.5)
    g.add_color_stop_rgb(0, *[lerp(a, b, dawn) / 255 for a, b in zip((4, 5, 14), (40, 26, 60))])
    g.add_color_stop_rgb(1, *[lerp(a, b, dawn) / 255 for a, b in zip((52, 36, 66), (214, 124, 66))])
    ctx.set_source(g)
    ctx.paint()
    for i in range(110):
        px = (hn(i) * W - cam[0] * cam[2] * 0.02) % W
        py = (hn(i + 300) * H * 0.55 - cam[1] * cam[2] * 0.03) % (H * 0.7)
        ctx.set_source_rgba(1, 1, 1, (0.25 + 0.6 * hn(i + 5)) * (0.6 + 0.4 * math.sin(t * 2 + i)) * (1 - 0.7 * dawn))
        ctx.arc(px, py, 0.8 + 1.5 * hn(i + 11), 0, 2 * math.pi)
        ctx.fill()
    radial(ctx, (W * 0.78 - cam[0] * 0.04, H * 0.20), 240, (190, 205, 255), 0.35 * (1 - dawn))
    ctx.set_source_rgba(0.93, 0.95, 1.0, 1 - 0.8 * dawn)
    ctx.arc(W * 0.78 - cam[0] * 0.04, H * 0.20, 70, 0, 2 * math.pi)
    ctx.fill()
    for layer, (par, base, amp, c0) in enumerate(((0.05, 0.60, 340, (26, 22, 44)), (0.12, 0.66, 300, (16, 15, 30)), (0.22, 0.74, 260, (9, 9, 18)))):
        ctx.set_source_rgb(*[v / 255 for v in c0])
        ctx.move_to(0, H)
        for x in range(0, W + 30, 30):
            wx = x + (cam[0] * cam[2] * par)
            y = H * base - amp * (0.5 + 0.30 * math.sin(wx * 0.0042 + layer * 2) + 0.16 * math.sin(wx * 0.012 + layer) + 0.08 * math.sin(wx * 0.03)) - cam[1] * cam[2] * par * 0.6
            ctx.line_to(x, y)
        ctx.line_to(W, H)
        ctx.close_path()
        ctx.fill()


def draw_bridge(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_bridge(t), rig_A_bridge(t)
    # the chasm
    g = cairo.LinearGradient(0, BYE, 0, 900)
    g.add_color_stop_rgba(0, 0.02, 0.03, 0.08, 0.0)
    g.add_color_stop_rgba(0.2, 0.02, 0.03, 0.08, 0.85)
    g.add_color_stop_rgba(1, 0.0, 0.0, 0.02, 1.0)
    ctx.set_source(g)
    ctx.rectangle(-900, BYE - 20, 2600, 1400)
    ctx.fill()
    for i in range(12):                                             # mist bands drifting in the chasm
        ctx.set_source_rgba(0.55, 0.62, 0.85, 0.05)
        ctx.rectangle(-900, 60 + i * 55 + 10 * math.sin(t * 0.7 + i), 2600, 18)
        ctx.fill()
    # cliffs left and right, both lanes
    for (x0, x1) in ((-900, 0.0), (B_END, 1700)):
        cg = cairo.LinearGradient(0, BYE, 0, 900)
        cg.add_color_stop_rgb(0, 0.20, 0.21, 0.30)
        cg.add_color_stop_rgb(1, 0.05, 0.05, 0.09)
        ctx.set_source(cg)
        ctx.rectangle(x0, BYE - 12, x1 - x0, 1300)
        ctx.fill()
        ctx.set_source_rgba(0.62, 0.66, 0.82, 0.55)
        ctx.set_line_width(3)
        for yy in (BYE - 12, BYA - 12):
            ctx.move_to(x0, yy)
            ctx.line_to(x1, yy)
            ctx.stroke()
    # the planks: GROWTH's turn gold behind him
    for lane, y in (("E", BYE), ("A", BYA)):
        sw = sway(t)
        ctx.set_source_rgba(0.45, 0.48, 0.62, 0.9)
        ctx.set_line_width(4)
        ctx.move_to(0, y + sw(0.0))
        for x in range(0, int(B_END) + 1, 8):
            ctx.line_to(x, y + sw(x) + 1)
        ctx.stroke()
        for i in range(0, int(B_END / 23)):
            x = i * 23.0
            glow = 0.0
            if lane == "A" and rA["pelvis"][0] - 12 > x:
                glow = 0.45 + 0.55 * math.exp(-(rA["pelvis"][0] - x) / 120)
            yy = y + sw(x) + 2
            ctx.set_source_rgb(*((1.0, 0.8, 0.35) if glow > 0.4 else (0.34, 0.30, 0.38)))
            ctx.rectangle(x, yy, 18, 5)
            ctx.fill()
            if glow > 0.01:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (x + 9, yy), 22, GOLD, 0.30 * glow)
                ctx.restore()
        # two cable posts at the start
        ctx.set_source_rgb(0.05, 0.05, 0.08)
        ctx.rectangle(-6, y - 90, 8, 90)
        ctx.fill()
        ctx.rectangle(B_END - 2, y - 90, 8, 90)
        ctx.fill()
    radial(ctx, (B_END + 140, BYA - 40), 300, GOLD, 0.30 + 0.35 * smoothstep(t / 9))
    light_cone(ctx, "E", rE, 1.0 if t < 5.0 else 0.0 if t > 7.8 else lerp(1.0, 0.2, prog(t, 5.0, 7.8)) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 31) * math.sin(t * 17))))
    pe = draw_char(ctx, rE, "E", t, tint=smoothstep((t - 5.0) / 2.6))
    light_cone(ctx, "A", rA, 1.0)
    a = 0.6 * smoothstep((t - 2.5) / 6.0)
    a = lerp(a, 1.0, smoothstep((t - B_TOP) / 0.8)) if t >= B_TOP else a
    aura_draw(ctx, rA["pelvis"], a)
    pa = draw_char(ctx, rA, "A", t)
    particles_generic(ctx, t, "A", rA["pelvis"], pa["head"], smoothstep((t - 2.0) / 5.0), a, B_TOP)
    for i in range(70):                                             # wind streaks
        ph = (t * (1.4 + 0.8 * hn(i)) + hn(i + 3)) % 1.0
        x = cam[0] - 380 + ph * 900 - 120
        y = cam[1] - 520 + hn(i + 9) * 1000
        ctx.set_source_rgba(0.85, 0.9, 1.0, 0.20 * gust(t))
        ctx.set_line_width(1.6)
        ctx.move_to(x, y)
        ctx.line_to(x - 60, y + 6)
        ctx.stroke()
    dim_y(ctx, cam, BYE, BYA, (-900, BYE - 200, 2600, 330), (-900, BYA - 190, 2600, 330), 1 - smoothstep(prog(t, B_TOP + 0.3, B_TOP + 1.3)))
    ctx.restore()
    return pe, pa


def bridge_counter(u):
    return ("STEP", str(int(max(0, min(19, math.floor(b_s(u) + 1e-6))))))


# =====================================================================================================  3. JUMP A GAP
SLR = 88.0
G_SLOW_AT, G_SLOW_K = 6.2, 0.35
GY_A, GY_E = 0.0, -330.0
PLATS = [(-1500.0, 0.0), (120.0, 420.0), (580.0, 880.0), (1180.0, 2600.0)]
G_LAND = (G_SLOW_AT + 0.95 / G_SLOW_K)                           # the slow-motion jump lands here (about 8.9 s)
G_TOP = G_LAND + 0.1


def g_tau(t):
    return mono_slow(t, G_SLOW_AT, G_SLOW_K)


# (tau start, tau end, kind, x0, x1, apex)
G_SEG = [(0.0, 2.9, "run", -850.0, -34.0, 0), (2.9, 3.55, "jump", -34.0, 150.0, 70), (3.55, 4.55, "run", 150.0, 390.0, 0), (4.55, 5.3, "jump", 390.0, 610.0, 82),
         (5.3, 6.2, "run", 610.0, 862.0, 0), (6.2, 7.15, "jump", 862.0, 1215.0, 125), (7.15, 99.0, "stand", 1215.0, 1215.0, 0)]


def g_run_pose(x_start, x_now, y, t, SLv=SLR):
    s = max(0.0, (x_now - x_start) / SLv)
    return flat_gait(x_start, y, s, SLv, t, hip=64.0, lift=30.0, lean=math.radians(18))


def rig_A_gap(t):
    ta = g_tau(t)
    y = GY_A
    run_start = {0: -850.0, 2: 150.0, 4: 610.0}
    for i, (t0, t1, kind, x0, x1, apex) in enumerate(G_SEG):
        if t0 <= ta < t1:
            break
    if kind == "run":
        xs = run_start[i]
        x_now = lerp(x0, x1, (ta - t0) / (t1 - t0))
        return g_run_pose(xs, x_now, y, t)
    if kind == "jump":
        k = (ta - t0) / (t1 - t0)
        xs_prev = run_start[i - 1]
        a = g_run_pose(xs_prev, x0, y, t)
        b = g_run_pose(x1, x1, y, t)                                # landing: the next run starts here (s=0)
        e = k
        pel = (lerp(a["pelvis"][0], b["pelvis"][0], e), lerp(a["pelvis"][1], b["pelvis"][1], e) - 4 * apex * k * (1 - k))
        sp = math.sin(math.pi * k)
        w1, w2 = smoothstep(k / 0.18), smoothstep((k - 0.82) / 0.18)
        res = {}
        for key, lead in (("fL", False), ("fR", True)):
            a_rel = (a[key][0] - a["pelvis"][0], a[key][1] - a["pelvis"][1])
            b_rel = (b[key][0] - b["pelvis"][0], b[key][1] - b["pelvis"][1])
            fl_rel = (38.0 * sp if lead else -32.0 * sp, 50.0 - 16.0 * sp if lead else 58.0 - 8.0 * sp)
            rel = [lerp(lerp(a_rel[i], fl_rel[i], w1), b_rel[i], w2) for i in (0, 1)]
            res[key] = (pel[0] + rel[0], pel[1] + rel[1])
        out = dict(pelvis=pel, fL=res["fL"], fR=res["fR"], plL=k >= 1.0, plR=k >= 1.0, lean=math.radians(22 - 10 * k), swing=0.0, c=k, kind="climb",
                   arms="jump", slump=0.0, breath=math.sin(t * 6))
        return out
    top = stand_pose(1215.0, y, math.radians(-4), "victory", math.sin(t * 6))
    k = smoothstep((t - G_LAND) / 0.4)
    arr = g_run_pose(1215.0, 1215.0, y, t)
    out = blend_pose(arr, top, k, planted=(k >= 1.0))
    out["pelvis"] = (out["pelvis"][0], out["pelvis"][1] - 6 * abs(math.sin((t - G_TOP) * 7)) * smoothstep((t - G_TOP) / 0.4))
    out["arms"] = "victory"
    out["kind"] = "stand"
    return clamp_reach(out)


def rig_E_gap(t):
    br = math.sin(t * 2.2)
    y = GY_E
    xs = -690.0
    if t < 2.3:
        return g_run_pose(xs, xs + 283.0 * t, y, t)
    if t < 2.9:                                                     # the skid: heels dug in, arms out
        k = (t - 2.3) / 0.6
        x = lerp(xs + 283.0 * 2.3, -24.0, ease_out_cubic(k))
        base = g_run_pose(xs, xs + 283.0 * 2.3, y, t)
        g = stand_pose(x, y, math.radians(-16), "hang", br)
        g["arms"] = "given"
        sh = (g["pelvis"][0], g["pelvis"][1] - 50)
        g["hN"], g["hF"] = (sh[0] + 40, sh[1] + 14), (sh[0] + 22, sh[1] + 24)
        g["plL"] = g["plR"] = False
        run = g_run_pose(xs, xs + 283.0 * t, y, t)
        return blend_pose(run, g, smoothstep((t - 2.3) / 0.3), planted=False)
    if t < 4.6:
        g = stand_pose(-24.0, y, math.radians(14 + 8 * math.sin(t * 2.0)), "hang", br)
        return g
    x0 = -30.0
    slump = smoothstep((t - 6.3) / 3.0)
    sit = sit_pose(x0, y - 11, (x0 + 32, y + 42), (x0 + 44, y + 48), slump, br)
    sit["plL"] = sit["plR"] = False
    if t >= 5.4:
        return sit
    base = stand_pose(-24.0, y, math.radians(14), "hang", br)
    return blend_pose(base, sit, smoothstep((t - 4.6) / 0.8), planted=False)


G_BUB = [("E", 2.4, 4.4, ["TOO", "FAR"], 1), ("A", 1.2, 2.6, ["JUST", "JUMP"], 1), ("A", 3.8, 5.0, ["FURTHER"], 0), ("E", 5.6, 7.4, ["NOT", "WORTH", "IT"], 1),
         ("A", 6.0, 7.8, ["ONE", "MORE"], 1), ("E", 7.8, 9.6, ["MAYBE", "TOMORROW"], 1)]
G_CAM = [(0.0, "A", 2.6, 0, 120, -45), (1.4, "A", 2.5, 0, 150, -45), (2.0, "E", 2.9, 0, 90, -40), (4.0, "E", 2.9, 0, 90, -40), (4.9, "A", 2.4, 0, 140, -50),
         (6.1, "A", 2.2, 0, 160, -60), (G_LAND - 0.3, "A", 2.4, 0, 120, -60), (G_LAND + 0.5, "A", 3.2, 0, 0, -60), (G_LAND + 1.5, "wide", 0.42, 0, 0, 0), (12.0, "wide", 0.38, 0, 0, 0)]


def g_target(name, t):
    if name == "wide":
        return (350.0, -170.0)
    return (rig_A_gap(t) if name == "A" else rig_E_gap(t))["pelvis"]


def cam_gap(t):
    return with_shake(cam_from(G_CAM, g_target, t), t, [(G_LAND, 16.0)])


def g_aura(t):
    a = 0.6 * smoothstep((t - 2.0) / 6.0)
    return lerp(a, 1.0, smoothstep((t - G_TOP) / 0.8)) if t >= G_TOP else a


def draw_gap(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_gap(t), rig_A_gap(t)
    g = cairo.LinearGradient(0, GY_E, 0, 900)
    g.add_color_stop_rgba(0, 0.02, 0.03, 0.08, 0.0)
    g.add_color_stop_rgba(0.2, 0.02, 0.03, 0.08, 0.85)
    g.add_color_stop_rgba(1, 0.0, 0.0, 0.02, 1.0)
    ctx.set_source(g)
    ctx.rectangle(-1700, GY_E - 20, 4600, 1400)
    ctx.fill()
    for i in range(12):
        ctx.set_source_rgba(0.55, 0.62, 0.85, 0.05)
        ctx.rectangle(-1700, 60 + i * 55 + 10 * math.sin(t * 0.7 + i), 4600, 18)
        ctx.fill()
    for lane, y in (("E", GY_E), ("A", GY_A)):
        plats = PLATS if lane == "A" else PLATS[:1]
        for (x0, x1) in plats:
            cg = cairo.LinearGradient(0, y, 0, y + 500)
            cg.add_color_stop_rgb(0, 0.20, 0.21, 0.30)
            cg.add_color_stop_rgb(1, 0.05, 0.05, 0.09)
            ctx.set_source(cg)
            ctx.rectangle(x0, y - 2, x1 - x0, 500)
            ctx.fill()
            lit = lane == "A" and (rA["pelvis"][0] > x0 + 20 or t > G_LAND)
            ctx.set_source_rgba(*((1.0, 0.82, 0.38, 0.95) if lit else (0.62, 0.66, 0.82, 0.55)))
            ctx.set_line_width(4)
            ctx.move_to(x0, y - 2)
            ctx.line_to(x1, y - 2)
            ctx.stroke()
        if lane == "E":
            ctx.set_source_rgb(0.20, 0.21, 0.30)
            ctx.rectangle(PLATS[1][0] - 40, y - 2, 40, 0)        # (his far side is the unreachable dark)
            ctx.fill()
    # a sign of the gap widths glows over each gap
    for (gx0, gx1), lab in ((((0.0, 120.0)), "1.2M"), ((420.0, 580.0), "1.6M"), ((880.0, 1180.0), "3.0M")):
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, ((gx0 + gx1) / 2, GY_A + 150), 130, (255, 90, 60), 0.10)
        ctx.restore()
    radial(ctx, (1500, GY_A - 40), 320, GOLD, 0.30 + 0.35 * smoothstep(t / 9))
    light_cone(ctx, "E", rE, 1.0 if t < 5.6 else 0.0 if t > 8.2 else lerp(1.0, 0.2, prog(t, 5.6, 8.2)) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 31) * math.sin(t * 17))))
    pe = draw_char(ctx, rE, "E", t, tint=smoothstep((t - 5.6) / 2.6))
    light_cone(ctx, "A", rA, 1.0)
    a = g_aura(t)
    aura_draw(ctx, rA["pelvis"], a)
    pa = draw_char(ctx, rA, "A", t)
    particles_generic(ctx, t, "A", rA["pelvis"], pa["head"], smoothstep((t - 2.0) / 5.0), a, G_TOP)
    # dust at the takeoffs and the skid
    for (td, xd, yd) in ((2.9, -30.0, GY_A), (4.55, 390.0, GY_A), (6.2 + 0.0, 862.0, GY_A), (2.3, -60.0, GY_E)):
        tt_ = td if td != 6.2 else G_SLOW_AT
        age = t - (tt_ if td not in (2.9, 4.55) else td)
        if 0 <= age < 0.7:
            for j in range(8):
                ctx.set_source_rgba(0.7, 0.7, 0.8, 0.30 * (1 - age / 0.7))
                ctx.arc(xd - 30 * age * (j + 1) / 4 + 6 * j, yd - 4 - 16 * age, 6 + 22 * age, 0, 2 * math.pi)
                ctx.fill()
    dim_y(ctx, cam, GY_E, GY_A, (-1700, GY_E - 200, 4600, 330), (-1700, GY_A - 190, 4600, 330), 1 - smoothstep(prog(t, G_TOP + 0.3, G_TOP + 1.3)))
    ctx.restore()
    return pe, pa


def gap_counter(u):
    return ("GAP", "1.2M" if u < 3.55 else "1.6M" if u < G_SLOW_AT else "3.0M")


# =====================================================================================================  glue
CHS = [
    Chal("wall", cam_wall, sky_wall, draw_wall, W_BUB, wall_counter, lambda u: 0.6 + 0.5 * (0.6 * smoothstep((u - 2.0) / 6.0) if u < W_TOP else 1.0), W_TOP,
         (["GROW", "WHERE", "IT'S", "HARD"], 3)),
    Chal("bridge", cam_bridge, sky_cliffs, draw_bridge, B_BUB, bridge_counter, lambda u: 0.6 + 0.5 * (0.6 * smoothstep((u - 2.5) / 6.0) if u < B_TOP else 1.0), B_TOP,
         (["FEAR", "FADES", "AS", "YOU", "WALK"], 0)),
    Chal("gap", cam_gap, sky_cliffs, draw_gap, G_BUB, gap_counter, lambda u: 0.6 + 0.5 * g_aura(u), G_TOP, (["GROWTH", "WINS"], 0)),
]
ea3.CHS = CHS
render_frame = ea3.render_frame


def motion_report():
    out = []
    for name, fnA, fnE in (("wall", rig_A_wall, rig_E_wall), ("bridge", rig_A_bridge, rig_E_bridge), ("gap", rig_A_gap, rig_E_gap)):
        for who, fn in (("GROWTH", fnA), ("COMFORT", fnE)):
            prev, slip, jumps = None, 0.0, []
            for f in range(0, int(12.0 * ea3.FPS)):
                t = f / ea3.FPS
                r = fn(t)
                cur = dict(p=r["pelvis"], L=r["fL"], R=r["fR"], pl=(r["plL"], r["plR"]))
                if prev:
                    for kk, fl in (("L", 0), ("R", 1)):
                        if prev["pl"][fl] and cur["pl"][fl]:
                            d = math.hypot(cur[kk][0] - prev[kk][0], cur[kk][1] - prev[kk][1])
                            if d < 8:
                                slip = max(slip, d)
                    dp = math.hypot(cur["p"][0] - prev["p"][0], cur["p"][1] - prev["p"][1])
                    if dp > 14:
                        jumps.append((round(t, 2), round(dp, 1)))
                prev = cur
            # reach check: the IK clamps; report the worst foot-to-pelvis distance
            worst = 0.0
            for f in range(0, int(12.0 * ea3.FPS), 3):
                r = fn(f / ea3.FPS)
                for k_ in ("fL", "fR"):
                    worst = max(worst, math.hypot(r[k_][0] - r["pelvis"][0], r[k_][1] - r["pelvis"][1]))
            out.append(f"{name:6s} {who:8s} planted-foot drift max {slip:.2f}px/frame | pelvis jumps >14px/frame: {jumps[:8]} | max foot reach {worst:.0f} (limit 80)")
    mx, pc = 0.0, None
    for f in range(ea3.NF):
        t = f / ea3.FPS
        idx = min(2, int(t // 12))
        c = CHS[idx].cam(t - idx * 12.0)
        if pc and int(t // 12) == int((t - 1 / ea3.FPS) // 12):
            mx = max(mx, abs(c[0] - pc[0]) * c[2], abs(c[1] - pc[1]) * c[2])
        pc = c
    out.append(f"camera: max per-frame pan {mx:.1f}px")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, "qa4"), exist_ok=True)
    open(os.path.join(HERE, "qa4", "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa4"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 1.8, 4.0, 6.5, 8.5, 10.4, 12.3, 14.0, 16.0, 18.5, 20.8, 22.5, 24.3, 26.0, 28.5, 30.5, 33.0, 35.0]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, "qa4", f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, "qa4", "contact_sheet.png"), sheet)
        print("qa4/contact_sheet.png")
    elif mode == "motion":
        motion_report()
    elif mode == "render":
        import subprocess
        with Pool(4) as pool:
            for i in pool.imap_unordered(ea3.render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{ea3.part_path(i)}'\n")
        out = os.path.join(HERE, ea3.OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
