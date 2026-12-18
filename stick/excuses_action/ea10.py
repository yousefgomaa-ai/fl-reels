#!/usr/bin/env python3
"""3 THINGS SLOWING YOU DOWN - three chapters, one hero (red scarf), three worlds, then the old black end card.

  1 THE BAG   snow mountain: three stone weights (DOUBT / COMPARISON / REGRET) cut loose, the pack shrinks, he climbs faster
  2 THE LIGHT mine tunnel: the headlamp shows only the next three steps - that is all he needs; the dark lifts at the exit
  3 THE GATE  desert crossing: he waits for the green light (time-lapse, DAYS WAITED), then touches the gate - it was never locked

36 s, 60 fps, silent.   python3 ea10.py stills [t ...]  |  python3 ea10.py motion  |  python3 ea10.py render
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
from ea3 import stand_pose, post
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys
from ea5 import stair_pose

DUR = 36.4
NF = int(DUR * FPS)
OUT_NAME = "three_things_60fps.mp4"
QA = "qa10"
CH = [0.0, 11.2, 21.8, 32.4]                  # chapter starts; the end card runs from 32.4 to 36.4
OLD_GOLD = (232, 190, 86)

# ===================================================================================================== 1  THE BAG (the ea9 mountain, faster)
ea9.SEG = [(-3000.0, 430.0, 0.20), (430.0, 700.0, 0.0), (700.0, 1230.0, 0.24), (1230.0, 1500.0, 0.0), (1500.0, 2150.0, 0.28), (2150.0, 6000.0, 0.0)]
ea9.SL = 80.0
ea9.HOLDS = [(3.1, 3.95, 3.35), (6.5, 7.35, 6.75), (9.85, 99.0, 10.1)]
ea9.XK = [(0.0, ea9.X0), (2.6, 430.0), (3.1, 540.0), (3.95, 540.0), (4.5, 700.0), (6.0, 1230.0), (6.5, 1360.0), (7.35, 1360.0), (7.8, 1500.0), (9.6, 2150.0),
          (9.85, 2230.0), (99.0, 2230.0)]
ea9.T_END = 1e9
T_VIC = 10.55


def _camp_pose(i, t):
    p = ea9.camp_pose_orig(i, t)
    dx = ea9.walk_pose(ea9.HOLDS[i][0])["pelvis"][0] - ea9.xh(ea9.HOLDS[i][0])
    for k in ("pelvis", "fL", "fR"):
        p[k] = (p[k][0] + dx, p[k][1])
    return p


ea9.camp_pose_orig = ea9.camp_pose
ea9.camp_pose = _camp_pose


def ch1_pose(t):
    if t >= T_VIC:
        x = ea9.walk_pose(ea9.HOLDS[2][0])["pelvis"][0]
        up = stand_pose(x, ea9.ground_at(x), math.radians(-6), "victory", math.sin(t * 7))
        return blend_pose(ea9.camp_pose(2, t), up, smoothstep((t - T_VIC) / 0.4), planted=(t > T_VIC + 0.4))
    return ea9.hero_pose(t)


def ch1_cam(t):
    p = ch1_pose(t)["pelvis"]
    z = 1.95 - 0.35 * smoothstep((t - 10.3) / 0.7)
    return (p[0] + 110.0, p[1] - 110.0 - 40.0 * smoothstep((t - 10.3) / 0.7), z)


def draw_ch1(ctx, t):
    cam = ch1_cam(t)
    cx, cy, z = cam
    sx, sy = ea9.shake(t)
    ea9.mountains(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    ea9.world(ctx, t, cam)
    pose = ch1_pose(t)
    ea9.draw_attached(ctx, pose, t)
    ea9.draw_pack(ctx, pose, t)
    radial(ctx, (pose["pelvis"][0] + 20, pose["pelvis"][1] - 30), 150, (200, 220, 255), 0.14)
    ea.draw_char(ctx, pose, "A", t)
    ea9.draw_straps(ctx, pose)
    ea9.draw_rolling(ctx, t)
    ctx.restore()
    ea9.snow(ctx, t, cam)


def hud1(t):
    w = int(round(ea9.weight(t)))
    return "WEIGHT", f"{w}", "KG", (RED if w > 60 else CREAM), None


# ===================================================================================================== 2  THE LIGHT (mine tunnel)
SL2 = 70.0
X20 = -100.0
PIT = (560.0, 800.0)
BEAM_X = 1010.0
ST2_X, ST2_N, ST2_DX, ST2_DY = 1300.0, 6, 52.0, 34.0
TOP2 = -ST2_N * ST2_DY
XE2 = ST2_X + ST2_N * ST2_DX
EXIT_X = 2200.0
ST2_T0, ST2_T1 = 7.5, 8.9
X2K = [(0.0, X20), (3.2, 560.0), (4.7, 800.0), (5.6, 950.0), (6.6, 1090.0), (7.5, 1300.0)]


def ceil2(x):
    return -420.0 - 230.0 * clamp((x - ST2_X) / 312.0)


def ground2(x):
    if x < ST2_X:
        return 0.0
    if x < XE2:
        return -(x - ST2_X) / ST2_DX * ST2_DY
    return TOP2


def top_x(t):
    return XE2 + 40.0 + 235.0 * (t - ST2_T1)


def hero2(t):
    hip = pw_keys([(0.0, 62.0), (5.1, 62.0), (5.6, 40.0), (6.5, 40.0), (7.0, 62.0)], t)
    lean = pw_keys([(0.0, 0.14), (5.1, 0.14), (5.6, 0.85), (6.5, 0.85), (7.0, 0.14)], t)

    def walk(tt):
        s = (pw_keys(X2K, tt) - X20) / SL2
        p = flat_gait(X20, 0.0, s, SL2, tt, hip=pw_keys([(0.0, 62.0), (5.1, 62.0), (5.6, 40.0), (6.5, 40.0), (7.0, 62.0)], tt), lift=14.0,
                      lean=pw_keys([(0.0, 0.14), (5.1, 0.14), (5.6, 0.85), (6.5, 0.85), (7.0, 0.14)], tt))
        return clamp_reach(p, 78.0)
    if t < ST2_T0:
        return walk(t)
    if t < ST2_T1:
        s = ST2_N * (t - ST2_T0) / (ST2_T1 - ST2_T0)
        g = stair_pose(ST2_X, 0.0, ST2_DX, ST2_DY, min(s, ST2_N - 0.001), t, hip=54.0, lean=0.26)
        if t < ST2_T0 + 0.3:
            return blend_pose(walk(ST2_T0), g, smoothstep((t - ST2_T0) / 0.3), planted=False)
        return g
    xt = top_x(t)
    g = flat_gait(XE2 + 40.0, TOP2, 235.0 * (t - ST2_T1) / SL2, SL2, t, hip=62.0, lift=14.0, lean=0.14)
    if t < ST2_T1 + 0.3:
        end = stair_pose(ST2_X, 0.0, ST2_DX, ST2_DY, ST2_N - 0.001, t, hip=54.0, lean=0.26)
        return blend_pose(end, g, smoothstep((t - ST2_T1) / 0.3), planted=False)
    return clamp_reach(g, 78.0)


def prog_x2(t):
    if t < ST2_T0:
        return pw_keys(X2K, t)
    if t < ST2_T1:
        return ST2_X + (XE2 - ST2_X) * (t - ST2_T0) / (ST2_T1 - ST2_T0)
    return top_x(t)


def lamp_pos(p):
    a = p["lean"]
    pel = p["pelvis"]
    head = (pel[0] + math.sin(a) * 76.0, pel[1] - math.cos(a) * 76.0)
    return (head[0] + math.cos(a) * 12.0, head[1] + math.sin(a) * 12.0)


def cam2(t):
    p = hero2(t)["pelvis"]
    k = smoothstep((t - 9.3) / 1.2)
    return (p[0] + lerp(110.0, 330.0, k), p[1] - lerp(110.0, 260.0, k), lerp(1.9, 0.78, k))


def reveal2(t):
    return smoothstep((t - 9.2) / 1.3)


def tunnel_back(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.05, 0.045, 0.06)
    g.add_color_stop_rgb(1, 0.09, 0.075, 0.08)
    ctx.set_source(g)
    ctx.paint()
    for i in range(34):                                                          # dust in the lamp light
        px = (hn(i) * W + 8 * t - cx * z * 0.05) % W
        py = (hn(i + 100) * H + 18 * math.sin(t * 0.7 + i)) % H
        ctx.set_source_rgba(1.0, 0.9, 0.7, 0.06 + 0.10 * hn(i + 7))
        ctx.arc(px, py, 1.3 + 1.6 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def world2(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 80.0, cx + W / (2 * z) + 80.0
    # back wall: rock with timber frames
    bw = cairo.LinearGradient(0, -900, 0, 700)
    bw.add_color_stop_rgb(0, 0.20, 0.16, 0.15)
    bw.add_color_stop_rgb(1, 0.13, 0.11, 0.11)
    ctx.set_source(bw)
    ctx.rectangle(xl, -1400, xr - xl, 2400)
    ctx.fill()
    for xx in range(int(xl // 110) * 110, int(xr) + 110, 110):                    # rock facets on the back wall
        k = hn(xx // 110 + 41)
        ctx.set_source_rgba(0.05, 0.04, 0.05, 0.30 + 0.25 * k)
        ctx.move_to(xx, -380 - 160 * k)
        ctx.line_to(xx + 70, -90 + 60 * k)
        ctx.line_to(xx + 130, -400 - 120 * k)
        ctx.close_path()
        ctx.fill()
    for xx in range(int(xl // 300) * 300, int(xr) + 300, 300):                    # timber frames
        top = ceil2(xx)
        ctx.set_source_rgb(0.30, 0.20, 0.13)
        ctx.rectangle(xx - 12, top, 24, 900)
        ctx.fill()
        ctx.rectangle(xx - 12, top + 4, 300, 20)
        ctx.fill()
        ctx.set_source_rgba(0.0, 0.0, 0.0, 0.3)
        ctx.rectangle(xx + 6, top, 6, 900)
        ctx.fill()
    # ceiling
    ctx.set_source_rgb(0.12, 0.10, 0.10)
    ctx.move_to(xl, -1500)
    for xx in range(int(xl // 60) * 60, int(xr) + 60, 60):
        ctx.line_to(xx, ceil2(xx) + 14 * hn(xx // 60 + 5))
    ctx.line_to(xr, -1500)
    ctx.close_path()
    ctx.fill()
    # floor: left part, the pit with its plank, the rest
    def rock(x0, x1, y0):
        gg = cairo.LinearGradient(0, y0, 0, y0 + 500)
        gg.add_color_stop_rgb(0, 0.34, 0.28, 0.24)
        gg.add_color_stop_rgb(1, 0.07, 0.06, 0.07)
        ctx.set_source(gg)
        ctx.rectangle(x0, y0, x1 - x0, 1200)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.80, 0.60, 0.7)
        ctx.set_line_width(3)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y0)
        ctx.stroke()
    rock(xl - 2000, PIT[0], 0.0)
    rock(PIT[1], ST2_X, 0.0)
    ctx.set_source_rgb(0.02, 0.02, 0.03)                                          # the pit
    ctx.rectangle(PIT[0], 0, PIT[1] - PIT[0], 1200)
    ctx.fill()
    ctx.set_source_rgb(0.42, 0.22, 0.14)
    for xx in range(int(PIT[0]) + 10, int(PIT[1]), 36):                           # spikes at the bottom
        ctx.move_to(xx, 520)
        ctx.line_to(xx + 12, 380)
        ctx.line_to(xx + 24, 520)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.40, 0.28, 0.18)
    ctx.rectangle(PIT[0] - 24, -6, PIT[1] - PIT[0] + 48, 12)                      # the plank
    ctx.fill()
    for i in range(ST2_N):
        x, y = ST2_X + i * ST2_DX, -i * ST2_DY
        rock(x, x + ST2_DX + 0.6, y - ST2_DY)
    rock(XE2, EXIT_X + 400.0, TOP2)
    # rails (a line and sleepers) on the flat parts
    ctx.set_source_rgba(0.55, 0.45, 0.38, 0.8)
    ctx.set_line_width(3)
    for a, b, y in ((xl - 2000, PIT[0] - 30, 0.0), (PIT[1] + 30, ST2_X, 0.0), (XE2, EXIT_X, TOP2)):
        ctx.move_to(a, y + 8)
        ctx.line_to(b, y + 8)
        ctx.stroke()
        for xx in range(int(max(a, xl) // 70) * 70, int(min(b, xr)), 70):
            ctx.rectangle(xx, y + 8, 12, 9)
            ctx.fill()
    # the low beam, hung on two chains
    ctx.set_source_rgb(0.34, 0.23, 0.15)
    ctx.rectangle(BEAM_X - 58, -150.0, 116, 46)
    ctx.fill()
    ctx.set_source_rgb(0.55, 0.52, 0.50)
    ctx.set_line_width(4)
    for dx_ in (-40, 40):
        ctx.move_to(BEAM_X + dx_, ceil2(BEAM_X))
        ctx.line_to(BEAM_X + dx_, -150.0)
        ctx.stroke()
    # a wrecked cart before the pit
    ctx.set_source_rgb(0.22, 0.18, 0.17)
    ctx.move_to(250, -4)
    ctx.line_to(262, -64)
    ctx.line_to(372, -64)
    ctx.line_to(384, -4)
    ctx.close_path()
    ctx.fill()
    ctx.arc(282, -2, 14, 0, 2 * math.pi)
    ctx.arc(352, -2, 14, 0, 2 * math.pi)
    ctx.fill()


def darkness(ctx, t, cam, lamp, k):
    cx, cy, z = cam
    R = 285.0 * (1.0 + 5.0 * k)
    cxl, cyl = lamp[0] + 70.0, lamp[1] + 40.0
    g = cairo.RadialGradient(cxl, cyl, 0, cxl, cyl, R)
    a = 1.0 - 0.80 * k
    g.add_color_stop_rgba(0.0, 0.01, 0.01, 0.02, 0.0)
    g.add_color_stop_rgba(0.45, 0.01, 0.01, 0.02, 0.10 * a)
    g.add_color_stop_rgba(0.80, 0.01, 0.01, 0.02, 0.70 * a)
    g.add_color_stop_rgba(1.0, 0.01, 0.01, 0.02, 0.97 * a)
    ctx.save()
    ctx.set_source(g)
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.rectangle(cx - W / (2 * z) - 50, cy - H / (2 * z) - 50, W / z + 100, H / z + 100)
    ctx.fill()
    ctx.restore()


def draw_ch2(ctx, t):
    cam = cam2(t)
    cx, cy, z = cam
    pose = hero2(t)
    lamp = lamp_pos(pose)
    k = reveal2(t)
    tunnel_back(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world2(ctx, t, cam)
    darkness(ctx, t, cam, lamp, k)
    # the lit trail he leaves: small lamps on the back wall where he passed
    xp = prog_x2(t)
    for i in range(0, 40):
        lx = X20 + 100.0 * i
        if lx > xp - 130.0:
            break
        age = (xp - 130.0 - lx) / 150.0
        a = smoothstep(age) * 0.65
        ly = ceil2(lx) + 70.0
        radial(ctx, (lx, ly), 46, (255, 190, 110), a)
        ctx.set_source_rgba(1.0, 0.86, 0.6, a)
        ctx.arc(lx, ly, 3.2, 0, 2 * math.pi)
        ctx.fill()
    if k > 0:                                                                    # daylight from the exit
        ex = EXIT_X
        radial(ctx, (ex, TOP2 - 140), 900, (255, 226, 170), 0.85 * k)
        ctx.set_source_rgba(1.0, 0.97, 0.88, min(1.0, 0.2 + k))
        ctx.rectangle(ex - 70, TOP2 - 300, 140, 300)
        ctx.arc(ex, TOP2 - 300, 70, math.pi, 2 * math.pi)
        ctx.fill()
    radial(ctx, (lamp[0] + 30, lamp[1] + 10), 190, (255, 214, 150), 0.32 * (1.0 - k))
    ea.draw_char(ctx, pose, "A", t)
    ctx.restore()


def hud2(t):
    n = int(max(0.0, prog_x2(t) - X20) / SL2)
    return "STEPS SEEN", "3", "", RED, ("TAKEN", n)


# ===================================================================================================== 3  THE GATE (time-lapse)
GATE_X = 330.0
HERO3_X = 200.0
T_GO = 8.7
T_TOUCH = 9.25
P_END = 4.25
X3K = [(T_GO, HERO3_X), (9.25, 285.0), (9.9, 420.0), (10.6, 640.0)]
PASS = [0.0, 2.0, 3.7, 5.6]


def phase3(t):
    u = clamp(t / T_GO)
    return P_END * (1.0 - (1.0 - u) ** 1.5)


def bright3(t):
    return 0.5 - 0.5 * math.cos(2 * math.pi * phase3(t))


def days3(t):
    return int(round(999 * smoothstep(t / (T_GO + 0.3))))


def hero3(t):
    if t < T_GO - 0.1:
        arms = "shrug" if (int(t * 0.8) % 3 == 1 and (t * 0.8) % 1 < 0.45) else "hang"
        slump = 0.50 * smoothstep(t / T_GO)
        return stand_pose(HERO3_X, 0.0, 0.05 + 0.10 * slump, arms, math.sin(t * 5.0), slump=slump)
    s = (pw_keys(X3K, t) - HERO3_X) / SL2
    g = clamp_reach(flat_gait(HERO3_X, 0.0, s, 78.0, t, hip=62.0, lift=14.0, lean=0.10), 78.0)
    g["arms"] = "swing"
    g["slump"] = 0.0
    st = stand_pose(HERO3_X, 0.0, 0.18, "hang", math.sin(t * 5.0), slump=0.5)
    if t < T_GO + 0.45:
        return blend_pose(st, g, smoothstep((t - (T_GO - 0.1)) / 0.55), planted=False)
    return g


def cam3(t):
    p = hero3(t)["pelvis"]
    k = smoothstep((t - 9.4) / 1.2)
    return (p[0] + lerp(120.0, 230.0, k), p[1] - lerp(110.0, 150.0, k), lerp(1.9, 1.2, k))


def sky3(ctx, t, cam):
    b = bright3(t)
    p = phase3(t)
    g = cairo.LinearGradient(0, 0, 0, H)
    top = (lerp(8, 70, b), lerp(10, 96, b), lerp(26, 150, b))
    mid = (lerp(22, 130, b), lerp(24, 150, b), lerp(48, 190, b))
    low = (lerp(40, 214, b), lerp(36, 190, b), lerp(66, 170, b))
    g.add_color_stop_rgb(0, *[c / 255 for c in top])
    g.add_color_stop_rgb(0.6, *[c / 255 for c in mid])
    g.add_color_stop_rgb(1, *[c / 255 for c in low])
    ctx.set_source(g)
    ctx.paint()
    for i in range(70):
        ctx.set_source_rgba(1, 1, 1, (0.2 + 0.5 * hn(i + 5)) * (1.0 - b) ** 2)
        ctx.arc(hn(i) * W, hn(i + 50) * H * 0.55, 0.9 + 1.1 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()
    horizon = H * 0.60
    a = 2 * math.pi * (p - 0.25)
    sx_, sy_ = W * 0.5 + W * 0.85 * math.cos(a), horizon - H * 0.42 * math.sin(a) - 30
    if math.sin(a) > -0.15:
        radial(ctx, (sx_, sy_), 420, (255, 200, 130), 0.55 * (1.0 - 0.6 * b))
        ctx.set_source_rgba(1.0, 0.94, 0.72, 1.0)
        ctx.arc(sx_, sy_, 70, 0, 2 * math.pi)
        ctx.fill()
    mx_, my_ = W * 0.5 - W * 0.85 * math.cos(a), horizon + H * 0.42 * math.sin(a) - 30
    if math.sin(a) < 0.15:
        radial(ctx, (mx_, my_), 300, (170, 200, 255), 0.30)
        ctx.set_source_rgba(0.93, 0.95, 1.0, 1.0)
        ctx.arc(mx_, my_, 52, 0, 2 * math.pi)
        ctx.fill()
    cx, cy, z = cam
    for layer, (par, base, hgt, shade) in enumerate(((0.05, 0.60, 160, 0.0), (0.12, 0.64, 120, 0.25))):    # far dunes
        off = cx * z * par
        yb = H * base - cy * z * par * 0.5
        ctx.set_source_rgb(lerp(0.07, 0.30, b) * (1 + shade), lerp(0.07, 0.26, b) * (1 + shade), lerp(0.12, 0.34, b) * (1 + shade))
        ctx.move_to(-20, H)
        for xx in range(-20, W + 120, 60):
            ctx.line_to(xx, yb - hgt * (0.5 + 0.5 * math.sin((xx + off) * 0.004 + layer * 2.0)) * (0.7 + 0.3 * math.sin((xx + off) * 0.011)))
        ctx.line_to(W + 100, H)
        ctx.close_path()
        ctx.fill()


def world3(ctx, t, cam):
    cx, cy, z = cam
    b = bright3(t)
    xl, xr = cx - W / (2 * z) - 60.0, cx + W / (2 * z) + 60.0
    gg = cairo.LinearGradient(0, 0, 0, 500)
    gg.add_color_stop_rgb(0, lerp(0.20, 0.50, b), lerp(0.18, 0.43, b), lerp(0.22, 0.40, b))
    gg.add_color_stop_rgb(1, 0.05, 0.045, 0.06)
    ctx.set_source(gg)
    ctx.rectangle(xl, 0, xr - xl, 1400)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.95, 0.85, 0.25 + 0.5 * b)                          # lit edge of the road
    ctx.set_line_width(3)
    ctx.move_to(xl, 0)
    ctx.line_to(xr, 0)
    ctx.stroke()
    ctx.set_source_rgba(0.9, 0.85, 0.7, 0.35)                                     # dashes
    for xx in range(int(xl // 140) * 140, int(xr) + 140, 140):
        ctx.rectangle(xx, 22, 70, 5)
        ctx.fill()
    # passers-by running along the path behind
    for i, t0 in enumerate(PASS):
        xx = -700.0 + 380.0 * (t - t0)
        if xx < xl - 150 or xx > xr + 150 or t < t0:
            continue
        p = flat_gait(-700.0, 0.0, (xx + 700.0) / 110.0, 110.0, t * 1.0 + i, hip=62.0, lift=26.0, lean=0.30)
        ctx.save()
        ctx.translate(0, -62.0)
        ctx.translate(xx, 0)
        ctx.scale(0.62, 0.62)
        ctx.translate(-xx, 0)
        ea.draw_char(ctx, p, "E", t + i, tint=0.45)
        ctx.restore()
    # the signal post
    sxp = GATE_X + 56.0
    ctx.set_source_rgb(0.10, 0.10, 0.13)
    ctx.rectangle(sxp - 7, -300, 14, 300)
    ctx.fill()
    ctx.rectangle(sxp - 26, -388, 52, 100)
    ctx.fill()
    blink = 0.5 + 0.5 * math.sin(t * 7.0) if t < T_TOUCH + 0.6 else 0.6
    for j, c3 in enumerate(((255, 70, 60), (255, 190, 70), (70, 230, 120))):
        lit = (j == 0)
        ctx.set_source_rgba(*[c / 255 for c in c3], (0.35 + 0.65 * blink) if lit else 0.10)
        ctx.arc(sxp, -364 + 30 * j, 10, 0, 2 * math.pi)
        ctx.fill()
    radial(ctx, (sxp, -364), 150, (255, 70, 60), 0.35 * blink)
    # the gate: a striped bar hinged on the ground with a no-entry sign and a padlock
    fall = ease_out_cubic(clamp((t - T_TOUCH) / 0.55))
    ang = fall * (math.pi / 2 - 0.06)
    ctx.save()
    ctx.translate(GATE_X, 0)
    ctx.rotate(ang)
    ctx.set_source_rgb(0.92, 0.92, 0.92)
    ctx.rectangle(-11, -250, 22, 250)
    ctx.fill()
    ctx.set_source_rgb(0.85, 0.12, 0.10)
    for q in range(0, 250, 50):
        ctx.move_to(-11, -q)
        ctx.line_to(11, -q - 14)
        ctx.line_to(11, -q - 36)
        ctx.line_to(-11, -q - 22)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.85, 0.12, 0.10)
    ctx.arc(0, -276, 30, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(1, 1, 1)
    ctx.rectangle(-20, -283, 40, 13)
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.66, 0.20)                                          # padlock: open all along, the shackle hangs loose
    ctx.rectangle(-13, -140, 26, 22)
    ctx.fill()
    ctx.set_source_rgb(0.7, 0.7, 0.72)
    ctx.set_line_width(4)
    open_k = smoothstep((t - 8.0) / 0.4)
    ctx.arc(-4 - 8 * open_k, -146 - 4 * open_k, 8, math.pi, 2 * math.pi)
    ctx.stroke()
    ctx.restore()


def sand_mound(ctx, t):
    h = 44.0 * smoothstep(t / T_GO)
    if h < 1:
        return
    ctx.set_source_rgb(0.48, 0.40, 0.34)
    ctx.move_to(HERO3_X - 120, 4)
    ctx.curve_to(HERO3_X - 70, -h * 0.6, HERO3_X - 20, -h, HERO3_X + 10, -h * 0.9)
    ctx.curve_to(HERO3_X + 50, -h * 0.7, HERO3_X + 90, -h * 0.2, HERO3_X + 130, 4)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgba(1.0, 0.92, 0.78, 0.45)
    ctx.set_line_width(2.4)
    ctx.stroke()


def draw_ch3(ctx, t):
    cam = cam3(t)
    cx, cy, z = cam
    sky3(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world3(ctx, t, cam)
    pose = hero3(t)
    radial(ctx, (pose["pelvis"][0] + 20, pose["pelvis"][1] - 30), 140, (255, 205, 150), 0.10)
    ea.draw_char(ctx, pose, "A", t)
    sand_mound(ctx, t)
    if T_TOUCH < t < T_TOUCH + 1.0:                                              # dust where the bar lands
        age = t - T_TOUCH
        for j in range(9):
            ctx.set_source_rgba(0.9, 0.82, 0.7, 0.4 * (1 - age))
            ctx.arc(GATE_X + 30 + 40 * age * (j + 1) / 3, -6 - 12 * age, 6 + 22 * age, 0, 2 * math.pi)
            ctx.fill()
    ctx.restore()


def hud3(t):
    return "DAYS WAITED", f"{days3(t)}", "", (RED if days3(t) > 500 else CREAM), None


# ===================================================================================================== the old end card
def end_card(c2, t):
    k1 = ease_out_cubic(prog(t, CH[3] + 0.5, CH[3] + 1.2))
    k2 = ease_out_cubic(prog(t, CH[3] + 1.7, CH[3] + 2.4))

    def fit(s, size):
        w = text_w(c2, s, size, "serif")
        return size if w < 960 else size * 960.0 / w
    for s, y, c3, k in (("YOU'RE NOT SLOW.", 930, CREAM, k1), ("YOU'RE JUST OVERLOADED.", 1030, OLD_GOLD, k2)):
        text(c2, s, W / 2, y + 12 * (1 - k), fit(s, 76), c3, k, face="serif", stroke=False)


# ===================================================================================================== frame
CHAPTERS = [(draw_ch1, hud1, "1/3"), (draw_ch2, hud2, "2/3"), (draw_ch3, hud3, "3/3")]


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    ci = 0 if t < CH[1] else (1 if t < CH[2] else (2 if t < CH[3] else 3))
    if ci == 3:
        bgra = np.zeros((H, W, 4), np.uint8)
        bgra[..., 3] = 255
        s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
        c2 = cairo.Context(s2)
        c2.set_antialias(cairo.ANTIALIAS_BEST)
        end_card(c2, t)
        text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
        s2.flush()
        res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
        return (res * clamp((DUR - t) / 0.4)).astype(np.uint8) if DUR - t < 0.4 else res
    tl = t - CH[ci]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    draw, hud, tag = CHAPTERS[ci]
    draw(ctx, tl)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, tl)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    label, num, unit, ncol, second = hud(tl)
    a = smoothstep(prog(tl, 0.1, 0.5))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, label, 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, num, 84, 242, 84, ncol, a, anchor="l", face="mono")
    if unit:
        text(c2, unit, 84 + text_w(c2, num, 84, "mono") + 14, 242, 34, SAND, 0.9 * a, anchor="l", face="mono", track=4, stroke=False)
    if second:
        text(c2, second[0], 86, 306, 26, SAND, 0.9 * a, anchor="l", face="mono", track=6, stroke=False)
        text(c2, str(second[1]), 86 + text_w(c2, second[0], 26, "mono", 6) + 22, 306, 40, CREAM, a, anchor="l", face="mono")
    text(c2, tag, W - 60, 168, 30, SAND, 0.8 * a, anchor="r", face="mono", track=5, stroke=False)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    dip = min(1.0, tl / 0.12, (CH[ci + 1] - t) / 0.12)                              # a quick dip to black between chapters
    return (res * clamp(dip)).astype(np.uint8) if dip < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts10", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts10"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    rep = []
    for name, fn, T0, T1 in (("bag", ch1_pose, 0.0, CH[1]), ("light", hero2, 0.0, CH[2] - CH[1]), ("gate", hero3, 0.0, CH[3] - CH[2])):
        prev, slip, st_, jumps, worst, wt = None, 0.0, 0.0, [], 0.0, 0.0
        for f in range(int((T1 - T0) * FPS)):
            t = T0 + f / FPS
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
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 3.1, 6.6, 9.8, 10.4, 11.3, 14.0, 16.4, 17.3, 18.4, 19.4, 20.4, 21.6, 24.0, 26.5, 29.0, 30.6, 31.4, 33.6, 35.2]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 7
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
        lst = os.path.join(HERE, "parts10", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
