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
from ea import (W, H, HERE, GOLD, RED, GREY, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, draw_char, radial, col, light_cone)
from ea3 import cam_from, with_shake, begin_world, particles_generic, aura_draw, stand_pose, Chal

ea3.NAME_E, ea3.NAME_A = "COMFORT", "GROWTH"
ea3.WIN_WORDS = ("GROWTH", "WINS")
ea3.OUT_NAME = "comfort_growth_60fps.mp4"
ea3.CH_LENS = [11.4, 11.0, 12.0]               # shorter celebrations after the first two challenges
ea3.END_CARD = ("COMFORT IS EASY.", "GROWTH IS WORTH IT.")
ea3.HDR_OLD = [("GROW WHERE", "IT'S HARD."), ("FEAR FADES", "AS YOU WALK.")]
ea3.HDR_APPEAR = -0.8                          # the lesson shows while he is still finishing the climb
ea3.DUR = sum(ea3.CH_LENS)
ea3.NF = int(ea3.DUR * ea3.FPS)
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
        if d > 79.0:
            out[key] = (out["pelvis"][0] + dx * 79.0 / d, out["pelvis"][1] + dy * 79.0 / d)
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
    """STORM SPIRE: a night storm over a black sea - a moon with god rays behind cloud banks, forked lightning, crystal-veined sea stacks, rain"""
    cx, cy, z = cam[0], cam[1], cam[2]
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.012, 0.025, 0.060)
    g.add_color_stop_rgb(0.45, 0.030, 0.075, 0.135)
    g.add_color_stop_rgb(0.72, 0.060, 0.170, 0.210)
    g.add_color_stop_rgb(1, 0.020, 0.060, 0.090)
    ctx.set_source(g)
    ctx.paint()
    _stars(ctx, t, cam, 90, 0.55)
    mx, my = W * 0.26 - cx * 0.03, H * 0.22 - cy * z * 0.02
    radial(ctx, (mx, my), 520, (150, 215, 230), 0.30)
    ctx.save()                                                       # god rays fanning down from the moon
    ctx.set_operator(cairo.OPERATOR_ADD)
    for k in range(7):
        a0 = math.radians(52 + k * 11 + 3 * math.sin(t * 0.4 + k))
        gr = cairo.LinearGradient(mx, my, mx + math.cos(a0) * 1500, my + math.sin(a0) * 1500)
        gr.add_color_stop_rgba(0, 0.7, 0.95, 1.0, 0.13)
        gr.add_color_stop_rgba(1, 0.7, 0.95, 1.0, 0.0)
        ctx.set_source(gr)
        ctx.move_to(mx, my)
        ctx.line_to(mx + math.cos(a0 - 0.035) * 1500, my + math.sin(a0 - 0.035) * 1500)
        ctx.line_to(mx + math.cos(a0 + 0.035) * 1500, my + math.sin(a0 + 0.035) * 1500)
        ctx.close_path()
        ctx.fill()
    ctx.restore()
    ctx.set_source_rgba(0.95, 1.0, 0.98, 1)
    ctx.arc(mx, my, 66, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.62, 0.78, 0.82, 0.55)                      # maria on the moon
    for (dx_, dy_, rr) in ((-20, -10, 18), (14, 12, 12), (-6, 26, 9)):
        ctx.arc(mx + dx_, my + dy_, rr, 0, 2 * math.pi)
        ctx.fill()
    # storm cloud banks with lit rims, three depths
    for layer, (par, yb, sc, a) in enumerate(((0.03, 0.20, 1.0, 0.85), (0.07, 0.34, 1.35, 0.9), (0.14, 0.50, 1.8, 0.95))):
        off = cx * z * par + t * (12 + 10 * layer)
        step = 420.0 * sc
        k0 = int(off // step) - 1
        for j in range(int(W / step) + 4):
            gi = k0 + j
            x0 = gi * step - off
            y0 = H * yb * (0.85 + 0.3 * hn(gi * 3 + layer)) - cy * z * par * 0.5
            for q in range(5):
                rx = x0 + q * 70 * sc + 30 * hn(gi * 7 + q)
                ry_ = y0 + 20 * hn(gi * 5 + q)
                rr = (110 + 80 * hn(gi * 11 + q)) * sc
                ctx.set_source_rgba(0.015, 0.03, 0.06, a * 0.8)
                ctx.arc(rx, ry_, rr, 0, 2 * math.pi)
                ctx.fill()
            ctx.set_source_rgba(0.45, 0.72, 0.80, 0.10 * (1.2 - layer * 0.3))            # the moonlit rim
            ctx.set_line_width(3 * sc)
            ctx.move_to(x0 - 40 * sc, y0 - 30 * sc)
            ctx.curve_to(x0 + 90 * sc, y0 - 140 * sc, x0 + 260 * sc, y0 - 150 * sc, x0 + 360 * sc, y0 - 40 * sc)
            ctx.stroke()
    fl = int(t * 0.55)                                               # forked lightning + a short flash
    ph_ = (t * 0.55) % 1.0
    if hn(fl + 11) > 0.35 and ph_ < 0.14:
        x = W * (0.35 + 0.5 * hn(fl + 2))
        y = H * 0.12
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        for br in range(3):
            xx, yy = x, y
            ctx.set_source_rgba(0.85, 0.95, 1.0, 0.95 if br == 0 else 0.55)
            ctx.set_line_width(5 if br == 0 else 2.4)
            ctx.move_to(xx, yy)
            for j in range(11):
                xx += (hn(fl * 13 + j + br * 5) - 0.5) * 120 + (25 if br else 0) * (1 if br == 1 else -1)
                yy += 70 + 20 * hn(j + br)
                ctx.line_to(xx, yy)
            ctx.stroke()
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.16 * (1 - ph_ / 0.14))
        ctx.paint()
        ctx.restore()
    hy = H * 0.66 - cy * z * 0.10
    ctx.set_source_rgb(0.012, 0.045, 0.065)
    ctx.rectangle(0, hy, W, H)
    ctx.fill()
    for k in range(40):                                              # moon glitter on the black water
        ctx.set_source_rgba(0.8, 1.0, 0.95, 0.20 * (0.4 + 0.6 * math.sin(t * 2 + k)))
        ctx.rectangle(mx - 70 + hn(k) * 140, hy + 8 + k * 11, 30 + 50 * hn(k + 5), 2)
        ctx.fill()
    for layer, (par, c0, hh) in enumerate(((0.05, (10, 26, 34), 300), (0.12, (5, 14, 20), 380))):   # sea stacks threaded with glowing crystal
        ctx.set_source_rgb(*[v / 255 for v in c0])
        off = cx * z * par
        k0 = int(off // 380)
        x = -(off % 380) - 380
        k = 0
        while x < W + 380:
            w_ = 90 + 70 * hn(k0 + k + layer * 7)
            h_ = hh * (0.5 + hn(k0 + k * 3 + layer))
            ctx.move_to(x, hy + 4)
            ctx.line_to(x + w_ * 0.18, hy - h_ * 0.72)
            ctx.line_to(x + w_ * 0.34, hy - h_ * 0.60)
            ctx.line_to(x + w_ * 0.50, hy - h_)
            ctx.line_to(x + w_ * 0.74, hy - h_ * 0.55)
            ctx.line_to(x + w_ * 0.86, hy - h_ * 0.62)
            ctx.line_to(x + w_, hy + 4)
            ctx.close_path()
            ctx.fill()
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(0.47, 1.0, 0.78, 0.45 + 0.25 * math.sin(t * 2 + k))
            ctx.set_line_width(2.2)
            ctx.move_to(x + w_ * 0.50, hy - h_)
            ctx.line_to(x + w_ * 0.44, hy - h_ * 0.62)
            ctx.line_to(x + w_ * 0.53, hy - h_ * 0.36)
            ctx.line_to(x + w_ * 0.47, hy - h_ * 0.08)
            ctx.stroke()
            ctx.restore()
            x += 380 * (0.8 + 0.6 * hn(k0 + k + 3))
            k += 1


def wall_sea(ctx, t, cam):
    """the black sea in world space: layered swells with foam and bioluminescent glints"""
    cx = cam[0]
    xl, xr = cx - 900.0, cx + 900.0
    gs = cairo.LinearGradient(0, 40, 0, 900)
    gs.add_color_stop_rgb(0, 0.02, 0.15, 0.19)
    gs.add_color_stop_rgb(0.3, 0.01, 0.06, 0.10)
    gs.add_color_stop_rgb(1, 0.0, 0.015, 0.03)
    ctx.set_source(gs)
    ctx.rectangle(xl, 40, xr - xl, 1400)
    ctx.fill()
    for i in range(18):
        y0 = 48 + i * 26
        a = 0.5 * (1 - i / 22.0)
        ctx.set_source_rgba(0.55, 0.95, 1.0, a * 0.6)
        ctx.set_line_width(max(1.4, 3.6 - i * 0.15))
        ctx.move_to(xl, y0)
        for x in range(int(xl), int(xr) + 24, 24):
            ctx.line_to(x, y0 + (9 + 0.4 * i) * math.sin(x * 0.012 + t * 1.5 + i * 1.3) + 5 * math.sin(x * 0.031 - t * 2.2 + i))
        ctx.stroke()
        for q in range(8):                                           # foam fleck on the crests
            fx = xl + ((hn(i * 9 + q) * (xr - xl)) + t * (20 + 6 * i)) % (xr - xl)
            fy = y0 + (9 + 0.4 * i) * math.sin(fx * 0.012 + t * 1.5 + i * 1.3) + 5 * math.sin(fx * 0.031 - t * 2.2 + i)
            ctx.set_source_rgba(1, 1, 1, a * 0.9)
            ctx.rectangle(fx, fy - 1, 14 + 10 * hn(q + i), 2.4)
            ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for q in range(46):                                              # bioluminescent glints
        gx_ = xl + (hn(q) * (xr - xl) + t * 8 * (1 + hn(q + 3))) % (xr - xl)
        gy_ = 70 + hn(q + 9) * 360
        ctx.set_source_rgba(0.45, 1.0, 0.85, 0.5 * (0.5 + 0.5 * math.sin(t * 3 + q)))
        ctx.arc(gx_, gy_, 2.2, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def wall_cliff_fx(ctx, t, wx, top, lane, rA):
    """facets, glowing crystal veins and waterfalls on a cliff face (called with the cliff polygon already clipped)"""
    h_ = -top
    n = int(h_ / 70)
    for j in range(n):
        for q in range(5):
            x = wx + q * 62 + 20 * hn(j * 5 + q + (0 if lane == "A" else 70))
            y = -j * 70.0 + 20 * hn(j + q * 3)
            k = hn(j * 11 + q * 7 + (0 if lane == "A" else 70))
            ctx.set_source_rgba(1.0 if k > 0.55 else 0.0, 1.0 if k > 0.55 else 0.0, 1.0 if k > 0.55 else 0.0, 0.05 + 0.07 * abs(k - 0.5))
            ctx.move_to(x, y)
            ctx.line_to(x + 70, y - 36 + 40 * hn(j + q))
            ctx.line_to(x + 30, y - 78)
            ctx.close_path()
            ctx.fill()
    py = rA["pelvis"][1] if lane == "A" else 0.0
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for v in range(5):
        x = wx + 40 + 220 * hn(v * 3 + (0 if lane == "A" else 50))
        y = -h_ * hn(v * 5 + 2) * 0.9 - 20
        pts = [(x, y)]
        for s in range(7):
            x += (hn(v * 17 + s) - 0.5) * 60
            y -= 40 + 36 * hn(v * 19 + s)
            pts.append((x, y))
        near = clamp(1.0 - abs(py - pts[0][1]) / 900.0) if lane == "A" else 0.25
        pul = 0.5 + 0.5 * math.sin(t * 2.4 + v)
        ctx.set_line_width(9)
        ctx.set_source_rgba(0.35, 1.0, 0.75, 0.10 * (0.4 + near) * pul)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
        ctx.set_line_width(2.2)
        ctx.set_source_rgba(0.6, 1.0, 0.85, 0.45 * (0.25 + near) * (0.6 + 0.4 * pul))
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
    for w_i in range(2):                                             # waterfalls pouring down the face
        fx = wx + 90 + 140 * w_i + 20 * hn(w_i + (0 if lane == "A" else 9))
        for q in range(38):
            ph = (t * 0.6 + hn(q + w_i * 7)) % 1.0
            ctx.set_source_rgba(0.8, 0.95, 1.0, 0.30 * (1 - 0.5 * ph))
            ctx.rectangle(fx + 2 * math.sin(q), -ph * h_ * 1.0 - 30, 3, 34)
            ctx.fill()
    ctx.restore()


def wall_spray(ctx, t, wx):
    """waves breaking on the shelf: spray that rises and falls back"""
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for q in range(34):
        ph = (t * (0.55 + 0.3 * hn(q)) + hn(q + 5)) % 1.0
        x0 = wx - 300 - 150 * hn(q + 1)
        ctx.set_source_rgba(0.85, 1.0, 1.0, 0.8 * (1 - ph))
        ctx.arc(x0 + (hn(q + 2) - 0.5) * 70 * ph - 26 * ph, 48 - 190 * hn(q + 3) * (4 * ph * (1 - ph)) * 1.8, 2.8 * (1 - 0.5 * ph), 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def storm_fx(ctx, t):
    """rain in screen space"""
    ctx.save()
    ctx.set_line_width(1.6)
    for i in range(120):
        d = 0.4 + 0.6 * hn(i + 1)
        ph = (t * (1.6 + 1.2 * d) + hn(i)) % 1.0
        x = (hn(i + 7) * (W + 300) - ph * 160) % (W + 300) - 100
        y = ph * (H + 200) - 100
        ctx.set_source_rgba(0.8, 0.95, 1.0, 0.18 + 0.20 * d)
        ctx.move_to(x, y)
        ctx.line_to(x - 12 * d, y + 38 * d)
        ctx.stroke()
    ctx.restore()


def draw_wall(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_wall(t), rig_A_wall(t)
    wall_sea(ctx, t, cam)
    for lane in ("E", "A"):
        wx = WX[lane]
        # shelf (a rock platform with a rounded edge and a foam line)
        ctx.set_source_rgb(0.08, 0.13, 0.16)
        ctx.move_to(wx - 430, 0)
        ctx.line_to(wx + 300, 0)
        ctx.line_to(wx + 300, 60)
        ctx.curve_to(wx + 180, 110, wx - 120, 100, wx - 290, 70)
        ctx.curve_to(wx - 380, 56, wx - 420, 40, wx - 430, 0)
        ctx.fill()
        ctx.set_source_rgba(0.9, 1.0, 1.0, 0.45)
        ctx.set_line_width(3)
        ctx.move_to(wx - 430, 2)
        ctx.line_to(wx + 300, 2)
        ctx.stroke()
        # the cliff face: a jagged edge, strata, cracks
        top = LEDGE_Y if lane == "A" else -(NR + 0.7) * RUNG
        edge = [(wx + 6.0 * math.sin(j * 1.9) + 5.0 * hn(j + (3 if lane == "A" else 9)) , -j * 22.0) for j in range(0, int(-top / 22) + 2)]
        ctx.new_path()
        ctx.move_to(wx + 300, 0)
        for (ex, ey) in edge:
            ctx.line_to(ex, ey)
        ctx.line_to(wx + 300, top - 10)
        ctx.close_path()
        gr = cairo.LinearGradient(0, top, 0, 60)
        gr.add_color_stop_rgb(0, 0.20, 0.21, 0.24)
        gr.add_color_stop_rgb(1, 0.06, 0.07, 0.09)
        ctx.set_source(gr)
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        wall_cliff_fx(ctx, t, wx, top, lane, rA)
        ctx.restore()
        for j in range(0, int(-top / 38)):
            yy = -j * 38.0 - 12
            ctx.set_source_rgba(0, 0, 0, 0.30)
            ctx.set_line_width(2.5)
            ctx.move_to(wx + 4, yy)
            ctx.line_to(wx + 120 + 60 * hn(j), yy - 14 - 10 * hn(j + 4))
            ctx.line_to(wx + 300, yy - 4)
            ctx.stroke()
        for j in range(0, int(-top / 150)):                          # a few deep cracks
            yy = -j * 150.0 - 60
            ctx.set_source_rgba(0, 0, 0, 0.5)
            ctx.set_line_width(3)
            ctx.move_to(wx + 40 + 120 * hn(j + 20), yy)
            ctx.line_to(wx + 70 + 120 * hn(j + 21), yy - 30)
            ctx.line_to(wx + 52 + 120 * hn(j + 22), yy - 64)
            ctx.stroke()
        # the ledge: a rocky cap
        ctx.set_source_rgb(0.12, 0.16, 0.20)
        ctx.move_to(wx - 12, top)
        ctx.line_to(wx + 420, top)
        ctx.line_to(wx + 420, top + 34)
        ctx.line_to(wx + 40, top + 30)
        ctx.line_to(wx - 6, top + 12)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(0.47, 1.0, 0.78, 0.9 if lane == "A" else 0.3)
        ctx.set_line_width(4)
        ctx.move_to(wx - 12, top)
        ctx.line_to(wx + 420, top)
        ctx.stroke()
        # irregular rock holds; GROWTH's light up as he passes
        grip = rA["grip"] if lane == "A" and "grip" in rA else None
        for j in range(0, NR + 2):
            lit = lane == "A" and (grip is not None and j <= max(grip) + 3 or t >= W_ARR)
            hy_ = ry(j)
            ox = wx - 3
            pts = [(ox + 2, hy_ - 8), (ox - 11 - 3 * hn(j), hy_ - 4 + 2 * hn(j + 1)), (ox - 14 + 2 * hn(j + 2), hy_ + 3), (ox - 6, hy_ + 9), (ox + 2, hy_ + 6)]
            ctx.new_path()
            ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            ctx.close_path()
            ctx.set_source_rgb(*((0.47, 1.0, 0.78) if lit else (0.52, 0.60, 0.64)))
            ctx.fill_preserve()
            ctx.set_source_rgba(0.02, 0.05, 0.07, 0.9)
            ctx.set_line_width(2)
            ctx.stroke()
            if lit:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (ox - 4, hy_), 24, GOLD, 0.35)
                ctx.restore()
    for lane_ in ("E", "A"):
        wall_spray(ctx, t, WX[lane_])
    # the lighthouse on GROWTH's cliff: the goal, with a sweeping beam
    lx, ly = WX["A"] + 300, LEDGE_Y
    ctx.set_source_rgb(0.93, 0.92, 0.86)
    ctx.move_to(lx - 44, ly)
    ctx.line_to(lx + 44, ly)
    ctx.line_to(lx + 28, ly - 280)
    ctx.line_to(lx - 28, ly - 280)
    ctx.close_path()
    ctx.fill()
    for bnd in (0, 2):
        y0 = ly - 60 - bnd * 92
        ctx.set_source_rgb(0.86, 0.26, 0.22)
        ctx.move_to(lx - 40 + 6 * (bnd == 2) * 0 + (y0 - ly) * 0.057, y0)
        ctx.line_to(lx + 40 - (ly - y0) * 0.057, y0)
        ctx.line_to(lx + 40 - (ly - y0 + 46) * 0.057, y0 - 46)
        ctx.line_to(lx - 40 + (ly - y0 + 46) * 0.057, y0 - 46)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    ctx.rectangle(lx - 36, ly - 330, 72, 50)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.95, 0.75)
    ctx.rectangle(lx - 26, ly - 322, 52, 34)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.26, 0.22)
    ctx.move_to(lx - 44, ly - 330)
    ctx.line_to(lx, ly - 372)
    ctx.line_to(lx + 44, ly - 330)
    ctx.close_path()
    ctx.fill()
    beam = math.radians(18 * math.sin(t * 1.1))
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.translate(lx, ly - 305)
    ctx.rotate(beam)
    for sgn in (-1, 1):
        gb = cairo.LinearGradient(0, 0, sgn * 900, 0)
        gb.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.30)
        gb.add_color_stop_rgba(1, 1, 0.95, 0.7, 0.0)
        ctx.set_source(gb)
        ctx.move_to(0, -6)
        ctx.line_to(sgn * 900, -70)
        ctx.line_to(sgn * 900, 70)
        ctx.line_to(0, 6)
        ctx.close_path()
        ctx.fill()
    ctx.restore()
    radial(ctx, (lx, ly - 305), 120, (255, 240, 190), 0.5)
    # COMFORT's corner on his shelf: a driftwood hut, a log to sit on, a campfire
    hxx = WX["E"] - 330.0
    ctx.set_source_rgb(0.28, 0.17, 0.12)
    ctx.rectangle(hxx - 70, -120, 140, 120)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.10, 0.08)
    ctx.move_to(hxx - 92, -118)
    ctx.line_to(hxx, -190)
    ctx.line_to(hxx + 92, -118)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.78, 0.45)
    ctx.rectangle(hxx - 22, -88, 44, 44)
    ctx.fill()
    radial(ctx, (hxx, -66), 150, (255, 170, 90), 0.30)
    cx0 = WX["E"] - 175.0
    ctx.set_source_rgb(0.34, 0.20, 0.14)
    ea.rrect(ctx, cx0 - 78, -34, 156, 34, 15)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.13, 0.10)
    ctx.arc(cx0 + 78, -17, 15, 0, 2 * math.pi)
    ctx.fill()
    fx_, fy_ = cx0 + 150, -6
    for j in range(16):                                               # the campfire flickers
        ph = (t * 1.6 + hn(j)) % 1.0
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.45 + 0.4 * (1 - ph), 0.1, (1 - ph) * 0.8)
        ctx.arc(fx_ + 8 * math.sin(t * 7 + j), fy_ - ph * 60, 7 * (1 - ph) + 2, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    radial(ctx, (fx_, fy_ - 12), 150, (255, 150, 70), 0.30)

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
    storm_fx(ctx, t)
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


def _stars(ctx, t, cam, n, fade):
    for i in range(n):
        px = (hn(i) * W - cam[0] * cam[2] * 0.02) % W
        py = (hn(i + 300) * H * 0.55 - cam[1] * cam[2] * 0.03) % (H * 0.7)
        ctx.set_source_rgba(1, 1, 1, (0.25 + 0.6 * hn(i + 5)) * (0.6 + 0.4 * math.sin(t * 2 + i)) * fade)
        ctx.arc(px, py, 0.8 + 1.5 * hn(i + 11), 0, 2 * math.pi)
        ctx.fill()


def island_shape(ctx, x0, x1, y, depth, flip=False, seed=0):
    """a floating island: flat top, a crag of rock hanging underneath"""
    w = x1 - x0
    pts = [(x0, y)]
    n = 7
    for k in range(1, n):
        f = k / n
        prof = math.sin(math.pi * f) ** 0.8
        pts.append((x0 + w * f, y + depth * prof * (0.55 + 0.5 * hn(seed + k * 3))))
    pts.append((x1, y))
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def sky_bridge(ctx, t, cam):
    """AURORA CANYON: ribbons of aurora over a giant banded planet with rings, a sky-whale drifting past, floating islands with glowing crystals and falls"""
    cx, cy, z = cam[0], cam[1], cam[2]
    dawn = smoothstep((t - 9.0) / 2.5)
    g = cairo.LinearGradient(0, 0, 0, H)
    for pos, a, b in ((0.0, (5, 6, 26), (30, 24, 64)), (0.45, (22, 14, 66), (80, 50, 120)), (0.80, (70, 28, 104), (170, 96, 140)), (1.0, (120, 48, 120), (230, 150, 150))):
        g.add_color_stop_rgb(pos, *[lerp(x, y, dawn * 0.7) / 255 for x, y in zip(a, b)])
    ctx.set_source(g)
    ctx.paint()
    _stars(ctx, t, cam, 110, 0.9 * (1 - 0.8 * dawn))
    # aurora ribbons: wavy curtains with vertical rays, two colours
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for rb, (yb, hgt, c0, c1) in enumerate(((0.16, 520, (0.2, 1.0, 0.75), (0.1, 0.5, 1.0)), (0.26, 420, (1.0, 0.3, 0.85), (0.5, 0.3, 1.0)))):
        pts = []
        for xx in range(-40, W + 80, 40):
            pts.append((xx, H * yb + 70 * math.sin(xx * 0.004 + t * 0.35 + rb * 2) + 40 * math.sin(xx * 0.011 - t * 0.6) - cy * z * 0.02))
        for (xx, yy) in pts:
            ray = 0.5 + 0.5 * math.sin(xx * 0.05 + t * 0.9 + rb)
            gr = cairo.LinearGradient(xx, yy - hgt, xx, yy)
            gr.add_color_stop_rgba(0, *c1, 0.0)
            gr.add_color_stop_rgba(0.75, *c0, 0.16 * (0.3 + ray))
            gr.add_color_stop_rgba(1, *c0, 0.0)
            ctx.set_source(gr)
            ctx.rectangle(xx, yy - hgt, 42, hgt)
            ctx.fill()
    ctx.restore()
    # the giant planet: banded body, lit rim, shadowed ring in front and behind
    px, py = W * 0.72 - cx * 0.03, H * 0.24 - cy * z * 0.02
    radial(ctx, (px, py), 520, (190, 150, 240), 0.22)
    ctx.save()
    ctx.translate(px, py)
    ctx.rotate(math.radians(-18))
    ctx.scale(1.0, 0.22)
    ctx.set_source_rgba(1.0, 0.82, 0.95, 0.40)                      # the back half of the ring
    ctx.set_line_width(22)
    ctx.arc(0, 0, 250, math.pi, 2 * math.pi)
    ctx.stroke()
    ctx.set_line_width(7)
    ctx.arc(0, 0, 285, math.pi, 2 * math.pi)
    ctx.stroke()
    ctx.restore()
    gp = cairo.RadialGradient(px - 55, py - 55, 14, px, py, 150)
    gp.add_color_stop_rgb(0, 0.98, 0.90, 0.96)
    gp.add_color_stop_rgb(0.55, 0.70, 0.50, 0.78)
    gp.add_color_stop_rgb(1, 0.18, 0.10, 0.30)
    ctx.set_source(gp)
    ctx.arc(px, py, 150, 0, 2 * math.pi)
    ctx.fill()
    ctx.save()                                                       # bands
    ctx.arc(px, py, 150, 0, 2 * math.pi)
    ctx.clip()
    for k in range(8):
        ctx.set_source_rgba(0.35, 0.18, 0.45, 0.20 + 0.12 * (k % 2))
        ctx.rectangle(px - 160, py - 150 + k * 40 + 8 * math.sin(t * 0.3 + k), 320, 14 + 10 * (k % 3))
        ctx.fill()
    sh = cairo.RadialGradient(px + 70, py + 70, 20, px + 70, py + 70, 200)
    sh.add_color_stop_rgba(0, 0.02, 0.0, 0.08, 0.0)
    sh.add_color_stop_rgba(1, 0.02, 0.0, 0.08, 0.7)
    ctx.set_source(sh)
    ctx.paint()
    ctx.restore()
    ctx.save()
    ctx.translate(px, py)
    ctx.rotate(math.radians(-18))
    ctx.scale(1.0, 0.22)
    ctx.set_source_rgba(1.0, 0.88, 0.96, 0.85)                      # the front half of the ring
    ctx.set_line_width(22)
    ctx.arc(0, 0, 250, 0, math.pi)
    ctx.stroke()
    ctx.set_line_width(7)
    ctx.arc(0, 0, 285, 0, math.pi)
    ctx.stroke()
    ctx.restore()
    for (mxo, myo, mr) in ((-330, 90, 16), (300, -120, 11)):         # two small moons
        ctx.set_source_rgba(0.9, 0.9, 1.0, 0.9)
        ctx.arc(px + mxo, py + myo, mr, 0, 2 * math.pi)
        ctx.fill()
    # a sky-whale drifting across the far layer
    wx_ = (-300 + (t * 22 + 900) % (W + 900)) - cx * 0.02
    wy_ = H * 0.40 + 18 * math.sin(t * 0.5) - cy * z * 0.03
    ctx.save()
    ctx.translate(wx_, wy_)
    ctx.set_source_rgba(0.04, 0.03, 0.10, 0.85)
    ctx.move_to(-190, 0)
    ctx.curve_to(-170, -66, 40, -84, 150, -18)
    ctx.curve_to(210, 6, 250, -30, 280, -58)
    ctx.curve_to(262, -6, 262, 14, 292, 46)
    ctx.curve_to(236, 24, 200, 24, 150, 22)
    ctx.curve_to(40, 62, -150, 52, -190, 0)
    ctx.fill()
    ctx.set_source_rgba(0.6, 0.9, 1.0, 0.7)
    ctx.arc(-150, -10, 3.2, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    # floating islands at three depths: dark bodies, glowing crystals, thin falls, little lights
    for layer, (par, base, size, c0) in enumerate(((0.05, 0.54, 150, (38, 30, 70)), (0.12, 0.64, 220, (22, 18, 46)), (0.24, 0.76, 330, (10, 8, 24)))):
        off = cx * z * par
        k0 = int(off // 520)
        x = -(off % 520) - 520
        k = 0
        while x < W + 520:
            w_ = size * (0.9 + 0.7 * hn(k0 + k + layer * 11))
            y_ = H * base * (0.8 + 0.4 * hn(k0 + k * 5 + layer * 3)) - cy * z * par * 0.6 + 14 * math.sin(t * 0.5 + k + layer)
            island_shape(ctx, x, x + w_, y_, w_ * 0.9, seed=k0 + k + layer * 13)
            ctx.set_source_rgb(*[v / 255 for v in c0])
            ctx.fill()
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(0.6, 0.9, 1.0, 0.35)                 # lit grass lip
            ctx.set_line_width(2.4 + layer)
            ctx.move_to(x, y_ - 1)
            ctx.line_to(x + w_, y_ - 1)
            ctx.stroke()
            for q in range(3 + layer):                              # glowing crystal spikes hanging underneath
                qx = x + w_ * (0.2 + 0.6 * hn(k0 + k * 3 + q + layer * 5))
                ql = (40 + 70 * hn(q + k + layer)) * (0.6 + 0.4 * layer)
                col_ = (0.6, 0.4, 1.0) if (q + k) % 2 else (0.3, 1.0, 0.85)
                ctx.set_source_rgba(*col_, 0.65 + 0.3 * math.sin(t * 2 + q + k))
                ctx.move_to(qx - 6, y_ + w_ * 0.2)
                ctx.line_to(qx, y_ + w_ * 0.2 + ql)
                ctx.line_to(qx + 6, y_ + w_ * 0.2)
                ctx.close_path()
                ctx.fill()
                radial(ctx, (qx, y_ + w_ * 0.2 + ql * 0.5), 26 + 12 * layer, tuple(int(c * 255) for c in col_), 0.20)
            if hn(k0 + k + layer) > 0.45:
                fxw = x + w_ * 0.3
                for q in range(14):
                    ph = (t * 0.7 + hn(q + k)) % 1.0
                    ctx.set_source_rgba(0.8, 0.9, 1.0, 0.45 * (1 - ph))
                    ctx.rectangle(fxw + 2 * math.sin(q), y_ + w_ * 0.25 + ph * 520, 2.6, 22)
                    ctx.fill()
            ctx.restore()
            x += 520 * (0.9 + 0.5 * hn(k0 + k + 4))
            k += 1
    # a pink mist bank at the bottom lit by the dawn of the underworld
    mg = cairo.LinearGradient(0, H * 0.80, 0, H)
    mg.add_color_stop_rgba(0, 0.9, 0.5, 0.8, 0.0)
    mg.add_color_stop_rgba(1, 0.9, 0.5, 0.8, 0.28)
    ctx.set_source(mg)
    ctx.rectangle(0, H * 0.80, W, H * 0.2)
    ctx.fill()
    for i in range(46):                                              # drifting spores
        ph = (t * (0.05 + 0.08 * hn(i)) + hn(i + 4)) % 1.0
        ctx.set_source_rgba(0.8, 1.0, 0.9, 0.5 * (1 - ph) * (0.5 + 0.5 * math.sin(t * 3 + i)))
        ctx.arc((hn(i + 7) * W + 40 * math.sin(t * 0.7 + i)) % W, H * 0.98 - ph * H * 0.9, 1.4 + 1.8 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def bridge_lanterns(ctx, t, lane_y, rA, lane):
    """paper lanterns hanging from the rope: they glow warmer as GROWTH passes"""
    sw = sway(t)
    for i in range(1, 8):
        x = i * B_END / 8.0
        cy_ = (lane_y - 88) + 40 * 3 * (x / B_END) * (1 - x / B_END) * 1.33
        near = 0.0
        if lane == "A":
            near = 1.0 if rA["pelvis"][0] > x else 0.0
        bob = 3 * math.sin(t * 2 + i)
        ctx.set_source_rgba(0.85, 0.80, 0.9, 0.5)
        ctx.set_line_width(1.6)
        ctx.move_to(x, cy_)
        ctx.line_to(x, cy_ + 20 + bob)
        ctx.stroke()
        col_ = (1.0, 0.75, 0.4) if near else (0.65, 0.55, 0.85)
        ctx.set_source_rgba(*col_, 0.95)
        ea.rrect(ctx, x - 9, cy_ + 20 + bob, 18, 24, 8)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (x, cy_ + 32 + bob), 64 if near else 36, tuple(int(c * 255) for c in col_), 0.50 if near else 0.22)
        ctx.restore()


def sky_gap(ctx, t, cam):
    """ASHFALL: a black eclipse with a burning ring, a giant erupting volcano throwing lava bombs, volcanic lightning in the ash,
    floating obsidian isles streaming lava falls, a glowing lava sea"""
    dawn = smoothstep((t - 9.0) / 2.5)
    g = cairo.LinearGradient(0, 0, 0, H)
    stops = ((0.0, (10, 6, 24), (60, 40, 84)), (0.34, (44, 12, 44), (130, 60, 96)), (0.60, (120, 30, 36), (230, 110, 90)),
             (0.80, (236, 100, 38), (255, 170, 100)), (1.0, (255, 176, 72), (255, 214, 140)))
    for pos, a, b in stops:
        g.add_color_stop_rgb(pos, *[lerp(x, y, dawn * 0.8) / 255 for x, y in zip(a, b)])
    ctx.set_source(g)
    ctx.paint()
    cx, cy, z = cam[0], cam[1], cam[2]
    # stars in the upper dark
    for i in range(60):
        ctx.set_source_rgba(1.0, 0.9, 0.85, (0.15 + 0.5 * hn(i + 5)) * (0.5 + 0.5 * math.sin(t * 2 + i)) * (1 - dawn))
        ctx.arc(hn(i) * W, hn(i + 50) * H * 0.40, 0.8 + 1.1 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()
    # the eclipse: a black disc, a burning ring, a diamond flare
    ex, ey = W * 0.76 - cx * 0.01, H * 0.13 - cy * z * 0.01
    radial(ctx, (ex, ey), 560, (255, 120, 50), 0.40)
    radial(ctx, (ex, ey), 260, (255, 190, 110), 0.45)
    ctx.set_source_rgb(0.015, 0.008, 0.02)
    ctx.arc(ex, ey, 128, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.82, 0.5, 0.95)
    ctx.set_line_width(6)
    ctx.arc(ex, ey, 130, 0, 2 * math.pi)
    ctx.stroke()
    ctx.set_source_rgba(1.0, 0.55, 0.2, 0.45)
    ctx.set_line_width(20)
    ctx.arc(ex, ey, 136, 0, 2 * math.pi)
    ctx.stroke()
    fa = 0.6 + 0.2 * t
    radial(ctx, (ex + 130 * math.cos(fa), ey + 130 * math.sin(fa)), 80, (255, 245, 220), 0.95)
    # the volcano and its eruption
    vx, vy = W * 0.30 - cx * 0.04, H * 0.38 - cy * z * 0.02
    ctx.set_source_rgb(0.05, 0.015, 0.05)
    ctx.move_to(vx - 760, H * 0.80)
    ctx.line_to(vx - 120, vy + 70)
    ctx.line_to(vx - 56, vy)
    ctx.line_to(vx + 60, vy + 8)
    ctx.line_to(vx + 130, vy + 76)
    ctx.line_to(vx + 780, H * 0.80)
    ctx.close_path()
    ctx.fill()
    for k, (ox, bx, cw_) in enumerate(((-40, -330, 0.9), (-12, -120, 0.6), (18, 70, 1.0), (44, 330, 0.7))):   # four uneven lava rivers, glowing wide and hot narrow
        path = ((vx + ox, vy + 16), (vx + ox + bx * 0.25, vy + 150), (vx + ox + bx * 0.9 + 60 * hn(k), vy + 300), (vx + bx, H * 0.80))
        for wdt, alp, rgb in ((16 * cw_, 0.25, (1.0, 0.35, 0.1)), (7 * cw_, 0.85, (1.0, 0.55, 0.14)), (2.6 * cw_, 1.0, (1.0, 0.9, 0.5))):
            ctx.set_source_rgba(*rgb, alp)
            ctx.set_line_width(wdt)
            ctx.move_to(*path[0])
            ctx.curve_to(*path[1], *path[2], *path[3])
            ctx.stroke()
    radial(ctx, (vx, vy + 10), 420, (255, 120, 40), 0.55)
    ctx.set_source_rgba(1.0, 0.78, 0.35, 1.0)
    ctx.move_to(vx - 58, vy + 2)
    ctx.line_to(vx + 58, vy + 10)
    ctx.line_to(vx + 32, vy + 24)
    ctx.line_to(vx - 38, vy + 20)
    ctx.close_path()
    ctx.fill()
    for i in range(16):                                               # towering ash plume, lit orange from below
        ph = (t * 0.10 + hn(i)) % 1.0
        px, py, pr = vx + 60 * math.sin(i * 2 + t * 0.3) + ph * 160, vy - ph * 700, 50 + ph * 150
        ctx.set_source_rgba(0.09, 0.04, 0.07, 0.62 * (1 - ph))
        ctx.arc(px, py, pr, 0, 2 * math.pi)
        ctx.fill()
        radial(ctx, (px, py + pr * 0.4), pr * 1.1, (255, 110, 40), 0.20 * (1 - ph))
    fl = int(t * 1.3)
    if hn(fl + 7) > 0.45 and (t * 1.3) % 1.0 < 0.16:                  # volcanic lightning in the ash
        r_ = hn(fl + 3)
        x, y = vx + 40 + 120 * r_, vy - 380
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.85, 0.82, 1.0, 0.95)
        ctx.set_line_width(4)
        ctx.move_to(x, y)
        for j in range(9):
            x += (hn(fl * 9 + j) - 0.5) * 90 + 10
            y += 62
            ctx.line_to(x, y)
        ctx.stroke()
        radial(ctx, (vx + 60, vy - 340), 380, (190, 170, 255), 0.30)
        ctx.restore()
    for i in range(34):                                               # lava bombs on glowing arcs
        ph = (t * 0.42 + hn(i + 20)) % 1.0
        V, Gg = 900.0 * (0.6 + 0.4 * hn(i + 31)), 1150.0
        bx0 = (hn(i + 40) - 0.5) * 760.0
        for tr in range(5):
            p2 = ph - tr * 0.018
            if p2 < 0:
                continue
            x = vx + bx0 * p2
            y = vy - V * p2 + Gg * p2 * p2
            if y > H * 0.78:
                continue
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(1.0, 0.62 - 0.07 * tr, 0.2, (1.0 - tr * 0.2) * (1 - ph) * 0.9)
            ctx.arc(x, y, 4.2 - 0.6 * tr, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
    # floating obsidian isles on two depths, with lava falls
    for layer, (par, ybase, sz, shade) in enumerate(((0.10, 0.46, 0.7, 0.0), (0.22, 0.56, 1.0, 0.3))):
        off = cx * z * par
        step = 760.0
        k0 = int(off // step) - 1
        for j in range(4):
            gi = k0 + j
            x0 = gi * step - off + 200 * hn(gi * 5 + layer)
            y0 = H * (ybase + 0.10 * hn(gi * 3 + layer * 7)) - cy * z * par * 0.5
            w_ = (300 + 220 * hn(gi * 7 + layer)) * sz
            d_ = (200 + 160 * hn(gi * 11 + layer)) * sz
            ctx.set_source_rgb(0.07 + 0.06 * shade, 0.04 + 0.02 * shade, 0.09 + 0.05 * shade)
            ctx.move_to(x0, y0)
            ctx.line_to(x0 + w_, y0)
            ctx.line_to(x0 + w_ * 0.78, y0 + d_ * 0.55)
            ctx.line_to(x0 + w_ * 0.52, y0 + d_)
            ctx.line_to(x0 + w_ * 0.30, y0 + d_ * 0.50)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgba(1.0, 0.55, 0.22, 0.85)
            ctx.set_line_width(3 * sz)
            ctx.move_to(x0, y0)
            ctx.line_to(x0 + w_, y0)
            ctx.stroke()
            lx = x0 + w_ * 0.52
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            for q in range(12):                                       # a thin lava fall pouring off the tip
                qq = (q / 12.0 + t * 0.9) % 1.0
                ctx.set_source_rgba(1.0, 0.6, 0.22, 0.85 * (1 - qq))
                ctx.arc(lx + 3 * math.sin(q), y0 + d_ + qq * H * 0.35, 2.2 * sz, 0, 2 * math.pi)
                ctx.fill()
            ctx.restore()
    # the lava sea at the bottom: waves of light and the eclipse's reflection
    ys = H * 0.80
    ls = cairo.LinearGradient(0, ys, 0, H)
    ls.add_color_stop_rgb(0, 1.0, 0.50, 0.14)
    ls.add_color_stop_rgb(0.4, 0.62, 0.16, 0.08)
    ls.add_color_stop_rgb(1, 0.18, 0.04, 0.05)
    ctx.set_source(ls)
    ctx.rectangle(0, ys, W, H - ys)
    ctx.fill()
    for i in range(26):
        y = ys + 8 + i * (H - ys) / 26.0 + 4 * math.sin(t * 1.1 + i)
        ctx.set_source_rgba(1.0, 0.82 - 0.012 * i, 0.32, 0.55 * (1 - i / 30.0))
        ctx.set_line_width(2 + i * 0.25)
        ctx.move_to(0, y)
        for xx in range(0, W + 40, 40):
            ctx.line_to(xx, y + 5 * math.sin(xx * 0.02 + t * 1.6 + i))
        ctx.stroke()
    for i in range(20):                                               # reflection glitter under the eclipse
        ctx.set_source_rgba(1.0, 0.85, 0.5, 0.18 + 0.3 * hn(i + int(t * 3)))
        ctx.rectangle(ex - 130 + hn(i) * 260, ys + 6 + (i * 37) % (H - ys), 2 + 8 * hn(i + 4), 2)
        ctx.fill()
    for i in range(80):                                               # embers rising across the whole sky
        ph = (t * (0.10 + 0.12 * hn(i)) + hn(i + 4)) % 1.0
        ctx.set_source_rgba(1.0, 0.6, 0.2, 0.7 * (1 - ph) * (0.5 + 0.5 * math.sin(t * 5 + i)))
        ctx.arc((hn(i + 7) * W + ph * 80 + 30 * math.sin(t + i)) % W, H * 0.95 - ph * H * 0.95, 1.5 + 2.0 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def draw_bridge(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_bridge(t), rig_A_bridge(t)
    # the void under the bridges and the two islands each lane stands on
    g = cairo.LinearGradient(0, BYE, 0, 900)
    g.add_color_stop_rgba(0, 0.02, 0.0, 0.05, 0.0)
    g.add_color_stop_rgba(0.25, 0.02, 0.02, 0.04, 0.75)
    g.add_color_stop_rgba(1, 0.0, 0.0, 0.02, 1.0)
    ctx.set_source(g)
    ctx.rectangle(-1100, BYE - 20, 3200, 1400)
    ctx.fill()
    for i in range(10):
        ctx.set_source_rgba(0.75, 0.55, 0.85, 0.05)
        ctx.rectangle(-1100, 70 + i * 60 + 10 * math.sin(t * 0.7 + i), 3200, 16)
        ctx.fill()
    for lane, y in (("E", BYE), ("A", BYA)):
        for (xa, xb, seed) in ((-1000.0, 10.0, 3), (B_END - 10.0, B_END + 1000.0, 7)):
            island_shape(ctx, xa, xb, y - 3, 520 if lane == "A" else 430, seed=seed + (0 if lane == "A" else 40))
            gi = cairo.LinearGradient(0, y, 0, y + 520)
            gi.add_color_stop_rgb(0, 0.22, 0.21, 0.26)
            gi.add_color_stop_rgb(1, 0.05, 0.05, 0.07)
            ctx.set_source(gi)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.02, 0.0, 0.05, 0.7)
            ctx.set_line_width(3)
            ctx.stroke()
            ctx.set_source_rgba(0.47, 1.0, 0.78, 0.55 if lane == "A" else 0.28)            # a mossy lip along the top
            ctx.set_line_width(5)
            ctx.move_to(xa, y - 4)
            ctx.line_to(xb, y - 4)
            ctx.stroke()
            for j in range(9):                                                              # hanging roots
                rx = xa + (xb - xa) * (0.1 + 0.8 * hn(j + seed))
                ctx.set_source_rgba(0.35, 0.8, 0.6, 0.45)
                ctx.set_line_width(2.5)
                ctx.move_to(rx, y)
                ctx.curve_to(rx + 12, y + 30, rx - 10, y + 60, rx + 6 * math.sin(t + j), y + 40 + 60 * hn(j + 5))
                ctx.stroke()
            fxw = xa + (xb - xa) * 0.55                                                       # a waterfall pouring off the underside
            for q in range(24):
                ph = (t * 0.9 + hn(q + seed)) % 1.0
                ctx.set_source_rgba(0.8, 0.92, 1.0, 0.45 * (1 - ph))
                ctx.rectangle(fxw + 3 * math.sin(q), y + 120 + ph * 700, 3, 24)
                ctx.fill()
    # the bridges: rope cables, planks that turn mint behind GROWTH
    for lane, y in (("E", BYE), ("A", BYA)):
        sw = sway(t)
        ctx.set_source_rgba(0.85, 0.80, 0.9, 0.55)
        ctx.set_line_width(3)
        ctx.move_to(0, y - 88)
        ctx.curve_to(B_END * 0.3, y - 88 + 40, B_END * 0.7, y - 88 + 40, B_END, y - 88)
        ctx.stroke()
        for i in range(0, int(B_END), 46):
            cy_ = (y - 88) + 40 * 3 * (i / B_END) * (1 - i / B_END) * 1.33
            ctx.set_source_rgba(0.85, 0.80, 0.9, 0.35)
            ctx.set_line_width(1.8)
            ctx.move_to(i, cy_)
            ctx.line_to(i, y + sw(i))
            ctx.stroke()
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
            ctx.set_source_rgb(*((0.47, 1.0, 0.78) if glow > 0.4 else (0.34, 0.26, 0.38)))
            ctx.rectangle(x, yy, 18, 5)
            ctx.fill()
            if glow > 0.01:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (x + 9, yy), 22, GOLD, 0.30 * glow)
                ctx.restore()
        bridge_lanterns(ctx, t, y, rA, lane)
        for px_ in (-6, B_END - 2):
            ctx.set_source_rgb(0.05, 0.03, 0.08)
            ctx.rectangle(px_, y - 92, 8, 92)
            ctx.fill()
    # the far shrine on GROWTH's island: two pillars and a glowing gate
    gx, gy = B_END + 210, BYA - 4
    for sg in (-1, 1):
        ctx.set_source_rgb(0.20, 0.13, 0.26)
        ctx.rectangle(gx + sg * 54 - 12, gy - 190, 24, 190)
        ctx.fill()
    ctx.set_source_rgb(0.26, 0.17, 0.32)
    ctx.rectangle(gx - 82, gy - 214, 164, 26)
    ctx.fill()
    radial(ctx, (gx, gy - 90), 170, GOLD, 0.30 + 0.45 * smoothstep(t / 9))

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


def gap_slab(ctx, t, x0, x1, y, lit, seed):
    """a floating obsidian slab: a bevelled top, a runic front, a jagged faceted underside with lava drips"""
    w_ = x1 - x0
    ctx.set_source_rgb(0.12, 0.07, 0.14)
    ctx.rectangle(x0, y, w_, 46)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.11, 0.20)
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.line_to(x1 - 14, y + 12)
    ctx.line_to(x0 + 14, y + 12)
    ctx.close_path()
    ctx.fill()
    n = max(3, int(w_ // 70))
    depth = 170 + 110 * hn(seed)
    hub = (x0 + w_ / 2, y + 46)
    prev = (x0, y + 46)
    for j in range(1, n + 1):
        px = x0 + w_ * j / n
        py = y + 46 + (depth * (0.35 + 0.65 * (1 - abs(2.0 * j / n - 1.0)))) * (0.75 + 0.25 * hn(seed * 7 + j))
        if j == n:
            py = y + 46
        k = 0.45 + 0.45 * hn(seed * 13 + j)
        ctx.set_source_rgb(0.06 + 0.10 * k, 0.035 + 0.05 * k, 0.08 + 0.09 * k)
        ctx.move_to(*hub)
        ctx.line_to(*prev)
        ctx.line_to(px, py)
        ctx.close_path()
        ctx.fill()
        prev = (px, py)
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.5)                          # the glowing seam where slab and rock meet
    ctx.rectangle(x0, y + 44, w_, 3)
    ctx.fill()
    rc = (0.47, 1.0, 0.78) if lit else (1.0, 0.45, 0.2)
    pul = 0.65 + 0.35 * math.sin(t * 3.0 + seed)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source_rgba(*rc, 0.95 if lit else 0.55)
    ctx.set_line_width(4)
    ctx.move_to(x0, y - 1)
    ctx.line_to(x1, y - 1)
    ctx.stroke()
    ctx.set_source_rgba(*rc, 0.55 * pul)                             # runes along the front face
    ctx.set_line_width(2.4)
    for j in range(int(w_ // 38)):
        rx = x0 + 22 + j * 38
        ctx.move_to(rx, y + 14)
        ctx.line_to(rx + 10 * (1 if hn(seed + j) > 0.5 else -1), y + 24)
        ctx.line_to(rx, y + 34)
        ctx.stroke()
    gh = cairo.LinearGradient(0, y + 40, 0, y + depth + 60)          # the lava sea lights the belly of the rock
    gh.add_color_stop_rgba(0, 1.0, 0.4, 0.1, 0.0)
    gh.add_color_stop_rgba(1, 1.0, 0.45, 0.12, 0.38)
    ctx.set_source(gh)
    ctx.rectangle(x0, y + 40, w_, depth + 20)
    ctx.fill()
    for j in range(max(2, int(w_ // 160))):                          # drips falling into the sea
        dx = x0 + w_ * (0.15 + 0.7 * hn(seed * 3 + j))
        for q in range(3):
            qq = (t * 0.7 + hn(j * 5 + q) + q / 3.0) % 1.0
            ctx.set_source_rgba(1.0, 0.65, 0.25, 0.9 * (1 - qq))
            ctx.arc(dx, y + 60 + depth * 0.5 + qq * 380, 2.6, 0, 2 * math.pi)
            ctx.fill()
    ctx.restore()


def gap_gate(ctx, t, gx, gy):
    """the goal: a towering obsidian arch with a golden portal and a beam to the sky"""
    pa = smoothstep(t / 9.0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    bm = cairo.LinearGradient(0, gy - 1000, 0, gy - 100)
    bm.add_color_stop_rgba(0, 1.0, 0.85, 0.45, 0.0)
    bm.add_color_stop_rgba(1, 1.0, 0.85, 0.45, 0.20 + 0.25 * pa)
    ctx.set_source(bm)
    ctx.move_to(gx - 60, gy - 100)
    ctx.line_to(gx + 60, gy - 100)
    ctx.line_to(gx + 170, gy - 1000)
    ctx.line_to(gx - 170, gy - 1000)
    ctx.close_path()
    ctx.fill()
    ctx.restore()
    for sg in (-1, 1):
        ctx.set_source_rgb(0.04, 0.02, 0.06)
        ctx.move_to(gx + sg * 96 - 26, gy)
        ctx.line_to(gx + sg * 96 + 26, gy)
        ctx.line_to(gx + sg * 82 + 16, gy - 300)
        ctx.line_to(gx + sg * 82 - 18, gy - 318)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.8, 0.4, 0.8)
        ctx.set_line_width(3)
        ctx.move_to(gx + sg * 82 - sg * 16, gy - 20)
        ctx.line_to(gx + sg * 82 - sg * 12, gy - 300)
        ctx.stroke()
    ctx.set_source_rgb(0.04, 0.02, 0.06)
    ctx.move_to(gx - 150, gy - 296)
    ctx.line_to(gx + 150, gy - 296)
    ctx.line_to(gx + 112, gy - 356)
    ctx.line_to(gx - 112, gy - 356)
    ctx.close_path()
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    pg = cairo.RadialGradient(gx, gy - 150, 0, gx, gy - 150, 150)
    pg.add_color_stop_rgba(0, 1.0, 0.96, 0.78, 0.95 * (0.3 + 0.7 * pa))
    pg.add_color_stop_rgba(1, 1.0, 0.6, 0.2, 0.0)
    ctx.set_source(pg)
    ctx.rectangle(gx - 90, gy - 296, 180, 296)
    ctx.fill()
    for r_i in range(4):                                             # swirling portal rings
        ctx.set_source_rgba(1.0, 0.9, 0.6, 0.55 * pa)
        ctx.set_line_width(3)
        a0 = t * (1.4 - 0.3 * r_i) + r_i
        ctx.save()
        ctx.translate(gx, gy - 150)
        ctx.scale(0.55, 1.0)
        ctx.arc(0, 0, 30 + 28 * r_i, a0, a0 + 3.2)
        ctx.stroke()
        ctx.restore()
    ctx.restore()
    radial(ctx, (gx, gy - 150), 380, (255, 200, 100), 0.30 + 0.3 * pa)


def gap_env(ctx, t, rA):
    # the world behind the runners: the lava sea far below, heat glow, and the slabs
    ls = cairo.LinearGradient(0, GY_A + 330, 0, GY_A + 1000)
    ls.add_color_stop_rgb(0, 1.0, 0.50, 0.16)
    ls.add_color_stop_rgb(0.3, 0.55, 0.14, 0.08)
    ls.add_color_stop_rgb(1, 0.14, 0.03, 0.05)
    ctx.set_source(ls)
    ctx.rectangle(-1700, GY_A + 330, 4600, 900)
    ctx.fill()
    for i in range(34):
        y = GY_A + 346 + i * 18 + 5 * math.sin(t * 1.2 + i)
        ctx.set_source_rgba(1.0, 0.82, 0.35, 0.5 * (1 - i / 38.0))
        ctx.set_line_width(2 + i * 0.12)
        ctx.move_to(-1700, y)
        for xx in range(-1700, 2900, 60):
            ctx.line_to(xx, y + 6 * math.sin(xx * 0.02 + t * 1.8 + i))
        ctx.stroke()
    for q in range(34):                                               # lava bursts leaping out of the gaps
        ph = (t * (0.5 + 0.5 * hn(q)) + hn(q + 3)) % 1.0
        qx = -400 + hn(q + 11) * 1800
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.65, 0.22, 0.95 * (1 - ph))
        ctx.arc(qx + 24 * math.sin(q + t), GY_A + 340 - ph * 500 + 520 * ph * ph, 3.0, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    for lane, y in (("E", GY_E), ("A", GY_A)):
        plats = PLATS if lane == "A" else PLATS[:1]
        for pi_, (x0, x1) in enumerate(plats):
            lit = lane == "A" and (rA["pelvis"][0] > x0 + 20 or t > G_LAND)
            gap_slab(ctx, t, x0, x1, y, lit, pi_ * 5 + (0 if lane == "A" else 3))
    gap_gate(ctx, t, 1560.0, GY_A - 2)


def draw_gap(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_gap(t), rig_A_gap(t)
    gap_env(ctx, t, rA)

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
         (["GROW", "WHERE", "IT'S", "HARD"], 3), grade=None),
    Chal("bridge", cam_bridge, sky_bridge, draw_bridge, B_BUB, bridge_counter, lambda u: 0.6 + 0.5 * (0.6 * smoothstep((u - 2.5) / 6.0) if u < B_TOP else 1.0), B_TOP,
         (["FEAR", "FADES", "AS", "YOU", "WALK"], 0), grade=None),
    Chal("gap", cam_gap, sky_gap, draw_gap, G_BUB, gap_counter, lambda u: 0.6 + 0.5 * g_aura(u), G_TOP, (["GROWTH", "WINS"], 0), grade=None),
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
        ts = [float(x) for x in sys.argv[2:]] or [9.4, 9.9, 10.2, 10.7, 20.0, 20.6, 21.0, 21.4, 32.2, 33.0, 34.0]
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
