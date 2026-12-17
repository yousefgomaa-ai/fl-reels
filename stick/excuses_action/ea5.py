#!/usr/bin/env python3
"""CASH CLIMBED FAST. SWEAT CLIMBED HIGHER. - MONEY (top lane) vs HARD WORK (bottom lane) on a night construction tower. 36 s, 60 fps, silent.
Same idea and beats as the owner's reference, our own world and our own code (rig, IK, cel-shaded stickmen from ea.py).

  1 laser gate   2 long stairs   3 boulder smash   4 swinging crates   5 rivet wall   6 storm tower   7 the top
  MONEY: cash stairs, an escalator, a gold bridge, VIP doors + a lift, a cash tower that collapses, and he falls.

  python3 ea5.py stills [t ...]  |  python3 ea5.py motion  |  python3 ea5.py render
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
import ea4
from ea import (W, H, FPS, HERE, GOLD, RED, GREY, CREAM, SAND, INK, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp, hn,
                draw_char, radial, col, text, text_w, rrect)
from ea3 import stand_pose, post, begin_world
from ea4 import flat_gait, blend_pose, clamp_reach, sit_pose, pw_keys, ladder_pose, RUNG, ry

DUR = 36.0
NF = int(DUR * FPS)
OUT_NAME = "hardwork_money_60fps.mp4"
SLR, SLW = 88.0, 46.0
GOLDY = (255, 205, 90)                       # MONEY's colour: gold
CASH = (92, 214, 130)                         # cash green
REDL = (255, 70, 56)                           # laser red


def shift_pose(p, dx, dy):
    q = dict(p)
    for k in ("pelvis", "fL", "fR", "hN", "hF"):
        if k in q:
            q[k] = (q[k][0] + dx, q[k][1] + dy)
    return q


def stair_pose(x0, y0, dx, dy, s, t, hip=54.0, lift=26.0, lean=0.22):
    n = int(math.floor(s))
    c = s - n
    P = lambda i: (x0 + (i + 0.5) * dx, y0 - i * dy - 3)
    e = ease_in_out_sine(prog(c, 0.08, 0.92))
    a, b = P(n), P(n + 2)
    rear = (lerp(a[0], b[0], e), lerp(a[1], b[1], e) - lift * math.sin(math.pi * e))
    front = P(n + 1)
    if n % 2 == 0:
        fL, fR, plL, plR = rear, front, (c < 0.08 or c > 0.92), True
    else:
        fL, fR, plL, plR = front, rear, True, (c < 0.08 or c > 0.92)
    mid = ((fL[0] + fR[0]) / 2, (fL[1] + fR[1]) / 2)
    return dict(pelvis=(mid[0], mid[1] - hip + 3.0 * math.sin(2 * math.pi * c)), fL=fL, fR=fR, plL=plL, plR=plR, lean=lean, swing=math.sin(math.pi * s), c=c,
                kind="climb", arms="swing", slump=0.0, breath=math.sin(t * 6))


def arms_given(p, hN, hF):
    p["arms"] = "given"
    p["hN"], p["hF"] = hN, hF
    return p


def shoulder(p):
    pel, lean = p["pelvis"], p["lean"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    return (N[0] - math.sin(lean) * 5, N[1] + math.cos(lean) * 5)


def guard_arms(p, t, ext=0.0):
    sh = shoulder(p)
    return arms_given(p, (sh[0] + 22 + 34 * ext, sh[1] + 22 - 18 * ext), (sh[0] + 16, sh[1] + 8))


# =============================================================================================  HARD WORK (bottom lane)
LASER_X = 440.0
HW = dict(t_hit=2.55, t_up=3.7, t_dash=4.8, t_st0=6.0, t_st1=10.2, t_walk=10.9, t_shatter=15.2, t_cwalk=15.7, t_wall1=21.83, t_top1=26.2, t_wall2=27.6, t_top2=33.9,
          t_vic=34.6)
ST_X0, ST_DX, ST_DY, ST_N = 640.0, 52.0, 36.0, 16
PLAT_Y = -ST_DY * ST_N                     # -576
BOULDER = (1625.0, PLAT_Y - 108.0, 108.0)
HITS = [11.7, 12.5, 13.3, 14.1]
BIG = 15.2
PIV_X = [1696.0, 1861.0, 2026.0]
CRATE_T = [17.5, 19.0, 20.5]
WALL1 = 2210.0
WALL2 = 2370.0
W1_N, W2_N = 10, 14
LEDGE1 = PLAT_Y - (W1_N + 0.7) * RUNG
LEDGE2 = LEDGE1 - (W2_N + 0.7) * RUNG
HW_RUN_X0 = -300.0


def _hw_xs():
    base = flat_gait(HW_RUN_X0, 0.0, (264.0 * HW["t_hit"]) / SLR, SLR, 0.0, hip=62.0, lift=30.0, lean=0.30)
    return base["pelvis"][0] - 70.0 + 30.0, base["pelvis"][0]


HW_XS, HW_HITX = _hw_xs()


def knocked_pose(x, t):
    p = dict(pelvis=(x, -16.0), fL=(x + 54, -3.0), fR=(x + 70, -3.0), plL=False, plR=False, lean=-0.95 + 0.10 * math.sin(t * 7), swing=0.0, c=0.0, kind="sit",
             arms="jump", slump=0.0, breath=math.sin(t * 3))
    return p


def hw_pose(t):
    T = HW
    base_run = lambda tt: flat_gait(HW_RUN_X0, 0.0, 264.0 * tt / SLR, SLR, tt, hip=62.0, lift=30.0, lean=0.30)
    if t < T["t_hit"]:
        return base_run(t)
    kx = HW_HITX - 70.0
    if t < T["t_hit"] + 0.5:                                         # the laser slams him backwards
        return blend_pose(base_run(T["t_hit"]), knocked_pose(kx, t), smoothstep((t - T["t_hit"]) / 0.5))
    if t < T["t_up"]:
        return knocked_pose(kx, t)
    stand0 = stand_pose(HW_XS, 0.0, math.radians(8), "hang", math.sin(t * 6))
    if t < T["t_up"] + 0.6:
        return blend_pose(knocked_pose(kx, t), stand0, smoothstep((t - T["t_up"]) / 0.6))
    if t < T["t_dash"]:
        st = stand_pose(HW_XS, 0.0, math.radians(8 + 4 * math.sin(t * 5)), "hang", math.sin(t * 6))
        return st
    if t < T["t_st0"]:
        x_now = lerp(HW_XS, ST_X0, (t - T["t_dash"]) / (T["t_st0"] - T["t_dash"]))
        g = flat_gait(HW_XS, 0.0, (x_now - HW_XS) / SLR, SLR, t, hip=62.0, lift=30.0, lean=0.30)
        return blend_pose(stand0, g, smoothstep((t - T["t_dash"]) / 0.25), planted=(t > T["t_dash"] + 0.25))
    if t < T["t_st1"]:
        s = (t - T["t_st0"]) / (T["t_st1"] - T["t_st0"]) * ST_N
        g = stair_pose(ST_X0, 0.0, ST_DX, ST_DY, min(s, ST_N - 0.001), t, hip=54.0, lift=26.0, lean=0.26)
        pre = flat_gait(HW_XS, 0.0, (ST_X0 - HW_XS) / SLR, SLR, t, hip=62.0, lift=30.0, lean=0.30)
        return blend_pose(pre, g, smoothstep((t - T["t_st0"]) / 0.3), planted=(t > T["t_st0"] + 0.3))
    bx = BOULDER[0] - BOULDER[2] - 22.0                                # where he stands to punch (pelvis x)
    stand_b = stand_pose(bx, PLAT_Y, math.radians(14), "hang", math.sin(t * 6))
    if t < T["t_walk"]:
        endst = stair_pose(ST_X0, 0.0, ST_DX, ST_DY, ST_N - 0.001, t)
        return blend_pose(endst, guard_arms(stand_b, t), smoothstep((t - T["t_st1"]) / (T["t_walk"] - T["t_st1"])), planted=(t >= T["t_walk"] - 0.02))
    if t < T["t_shatter"] + 0.5:                                       # the punches
        ext = 0.0
        wind = 0.0
        off = 0.0
        for th in HITS + [BIG]:
            d = t - th
            if -0.30 < d < 0.0:
                wind = max(wind, 1.0 + d / 0.30)
                off = min(off, -8.0 * (1.0 + d / 0.30))
            if 0.0 <= d < 0.35:
                r_ = min(1.0, d / 0.07)
                ext = max(ext, r_ * (1.0 - d / 0.35))
                off = max(off, -8.0 * (1.0 - r_) + 14.0 * r_ * (1.0 - d / 0.35))
        p = stand_pose(bx, PLAT_Y, math.radians(18 + 10 * ext - 8 * wind), "hang", math.sin(t * 6))
        p["pelvis"] = (bx + off, p["pelvis"][1] + 3 * wind)
        p = clamp_reach(guard_arms(p, t, ext))
        if wind > 0:
            sh = shoulder(p)
            p["hN"] = (sh[0] - 6 * wind, sh[1] + 20)
        return p
    walk0 = stand_pose(bx, PLAT_Y, math.radians(10), "hang", math.sin(t * 6))
    x_now = bx + 110.0 * (t - T["t_cwalk"])
    if t < T["t_cwalk"]:
        return blend_pose(walk0, walk0, 0.0)
    crouch = 0.0
    for tk in CRATE_T:
        crouch = max(crouch, 1.0 - smoothstep(abs(t - tk) / 0.5 - 0.2) if abs(t - tk) < 0.7 else 0.0)
    if t < T["t_wall1"]:
        g = flat_gait(bx, PLAT_Y, max(0.0, (x_now - bx) / SLW), SLW, t, hip=lerp(72.0, 50.0, crouch), lift=12.0, lean=0.12 + 0.55 * crouch)
        return blend_pose(walk0, g, smoothstep((t - T["t_cwalk"]) / 0.3), planted=(t > T["t_cwalk"] + 0.3))
    # the two rivet walls
    if t < T["t_top1"] + 0.6:
        s = pw_keys([(T["t_wall1"], 0.0), (T["t_top1"], float(W1_N))], t)
        fat = smoothstep((t - 21.0) / 8.0)
        g = shift_pose(ladder_pose(WALL1, s, t, fat, 0.8 * fat), 0.0, PLAT_Y)
        if t < T["t_wall1"] + 0.35:
            xw = bx + 110.0 * (T["t_wall1"] - T["t_cwalk"])
            wlk = flat_gait(bx, PLAT_Y, max(0.0, (xw - bx) / SLW), SLW, t, hip=72.0, lift=12.0, lean=0.12)
            return blend_pose(wlk, g, smoothstep((t - T["t_wall1"]) / 0.35), planted=False)
        if t >= T["t_top1"]:
            return mantle(g, WALL1, LEDGE1, (t - T["t_top1"]) / 0.6, t)
        return g
    if t < T["t_wall2"]:                                                # a short walk across the ledge
        k = (t - (T["t_top1"] + 0.6)) / (T["t_wall2"] - T["t_top1"] - 0.6)
        x0 = WALL1 + 70
        xs_ = lerp(x0, WALL2 - 38, ease_in_out_sine(k))
        g = flat_gait(x0, LEDGE1, max(0.0, (xs_ - x0) / SLW), SLW, t, hip=72.0, lift=12.0, lean=0.12)
        top = stand_pose(WALL1 + 70, LEDGE1, math.radians(-3), "hang", math.sin(t * 6))
        return blend_pose(top, g, smoothstep(k * 4), planted=(k > 0.25))
    if t < T["t_top2"] + 0.6:
        s = pw_keys([(T["t_wall2"], 0.0), (T["t_top2"], float(W2_N))], t)
        fat = smoothstep((t - 26.0) / 8.0)
        g = shift_pose(ladder_pose(WALL2, s, t, fat, 1.1 * fat), 0.0, LEDGE1)
        if t < T["t_wall2"] + 0.3:
            x0 = WALL1 + 70
            wlk = flat_gait(x0, LEDGE1, (WALL2 - 38 - x0) / SLW, SLW, t, hip=72.0, lift=12.0, lean=0.12)
            return blend_pose(wlk, g, smoothstep((t - T["t_wall2"]) / 0.3), planted=False)
        if t >= T["t_top2"]:
            return mantle(g, WALL2, LEDGE2, (t - T["t_top2"]) / 0.6, t)
        return g
    vic = stand_pose(WALL2 + 70, LEDGE2, math.radians(-4), "victory", math.sin(t * 6))
    k = smoothstep((t - T["t_vic"]) / 0.3)
    vic["pelvis"] = (vic["pelvis"][0], vic["pelvis"][1] - 6 * abs(math.sin((t - T["t_vic"]) * 7)) * k)
    return vic


def mantle(g, wx, ledge_y, k, t):
    k = clamp(k)
    top = stand_pose(wx + 70, ledge_y, math.radians(-3), "hang", math.sin(t * 6))
    out = blend_pose(g, top, smoothstep(k), planted=False)
    out["pelvis"] = (out["pelvis"][0], out["pelvis"][1] - 36 * math.sin(math.pi * k))
    out["arms"] = "given"
    hands = ((wx + 20, ledge_y - 3), (wx + 6, ledge_y - 3))
    out["hN"] = (lerp(g["hN"][0], hands[0][0], smoothstep(k)), lerp(g["hN"][1], hands[0][1], smoothstep(k)))
    out["hF"] = (lerp(g["hF"][0], hands[1][0], smoothstep(k)), lerp(g["hF"][1], hands[1][1], smoothstep(k)))
    if k >= 1.0:
        out["arms"] = "hang"
        out["plL"] = out["plR"] = True
    return clamp_reach(out)


# =============================================================================================  MONEY (top lane)
M_CS_N, M_CS_DX, M_CS_DY = 9, 46.0, 34.0               # cash stairs
M_ESC = dict(x0=470.0, y0=-306.0, x1=1170.0, y1=-691.0, t0=4.3, t1=10.4)
M_BR = dict(x0=1230.0, y=-691.0, t0=10.6, t1=15.8)       # the gold bridge
M_DOORS = [1900.0, 2080.0]
M_LIFT = dict(x=2230.0, y0=-691.0, y1=-991.0, t0=20.7, t1=22.5)
M_TW = dict(x0=2330.0, y0=-991.0, dx=46.0, dy=36.0, n=16, t0=22.8, t1=29.4)
M_FALL = 29.55
M_LAND = 30.8
M_GROUND = 0.0


def money_pose(t):
    breath = math.sin(t * 2.2)
    if t < 1.0:                                                           # a finger snap
        p = stand_pose(-10.0, 0.0, math.radians(-2), "hang", breath)
        sh = shoulder(p)
        snap = 0.5 + 0.5 * math.sin(t * 14)
        return arms_given(p, (sh[0] + 18, sh[1] - 40 - 10 * snap), (sh[0] - 4, sh[1] + 40))
    if t < 4.3:
        s = (t - 1.0) / 3.0 * M_CS_N
        g = stair_pose(0.0, 0.0, M_CS_DX, M_CS_DY, min(s, M_CS_N - 0.001), t, hip=54.0, lean=0.12)
        g["arms"] = "swing"
        s0 = stand_pose(-10.0, 0.0, math.radians(-2), "hang", breath)
        return blend_pose(s0, g, smoothstep((t - 1.0) / 0.3), planted=(t > 1.3))
    if t < M_ESC["t1"]:                                                   # rides an escalator, hands in his pockets
        e = M_ESC
        kk = clamp((t - e["t0"]) / (e["t1"] - e["t0"]))
        xa = lerp(e["x0"] + 30, e["x1"] - 20, kk)
        ya = lerp(e["y0"], e["y1"], kk)
        p = stand_pose(xa, ya, math.radians(-4), "hang", breath)
        p["plL"] = p["plR"] = False                                       # the floor under his feet is moving
        arms_given(p, (p["pelvis"][0] + 12, p["pelvis"][1] + 6), (p["pelvis"][0] - 6, p["pelvis"][1] + 8))
        if t < e["t0"] + 0.5:
            endst = stair_pose(0.0, 0.0, M_CS_DX, M_CS_DY, M_CS_N - 0.001, t, hip=54.0, lean=0.12)
            return blend_pose(endst, p, smoothstep((t - e["t0"]) / 0.5), planted=False)
        return p
    b = M_BR
    if t < b["t0"]:
        p = stand_pose(M_ESC["x1"] + 55, b["y"], math.radians(-2), "hang", breath)
        e = M_ESC
        esc = stand_pose(e["x1"] - 20, e["y1"], math.radians(-4), "hang", breath)
        esc["plL"] = esc["plR"] = False
        arms_given(esc, (esc["pelvis"][0] + 12, esc["pelvis"][1] + 6), (esc["pelvis"][0] - 6, esc["pelvis"][1] + 8))
        return blend_pose(esc, p, smoothstep((t - e["t1"]) / (b["t0"] - e["t1"])), planted=(t >= b["t0"] - 0.01))
    if t < b["t1"] + 0.3:
        x0 = M_ESC["x1"] + 55
        x_now = x0 + 101.0 * (t - b["t0"])
        g = flat_gait(x0, b["y"], max(0.0, (x_now - x0) / SLW), SLW, t, hip=72.0, lift=12.0, lean=0.06)
        g["arms"] = "swing"
        return blend_pose(stand_pose(x0, b["y"], 0.0, "hang", breath), g, smoothstep((t - b["t0"]) / 0.3), planted=(t > b["t0"] + 0.3))
    # past the bridge: doors, then the lift
    x0 = M_ESC["x1"] + 55
    if t < M_LIFT["t0"]:
        x_now = x0 + 101.0 * (t - b["t0"])
        x_now = min(x_now, M_LIFT["x"] - 20.0)
        g = flat_gait(x0, b["y"], max(0.0, (x_now - x0) / SLW), SLW, t, hip=72.0, lift=12.0, lean=0.06)
        g["arms"] = "swing"
        return g
    if t < M_TW["t0"]:
        k = prog(t, M_LIFT["t0"], M_LIFT["t1"])
        y = lerp(M_LIFT["y0"], M_LIFT["y1"], ease_in_out_sine(k))
        p = stand_pose(M_LIFT["x"], y, math.radians(-4), "hang", breath)
        p["plL"] = p["plR"] = False
        return arms_given(p, (p["pelvis"][0] + 12, p["pelvis"][1] + 6), (p["pelvis"][0] - 6, p["pelvis"][1] + 8))
    tw = M_TW
    if t < M_FALL:
        s = pw_keys([(tw["t0"], 0.0), (tw["t1"], float(tw["n"]))], t)
        g = stair_pose(tw["x0"], tw["y0"], tw["dx"], tw["dy"], min(s, tw["n"] - 0.001), t, hip=54.0, lean=0.12)
        g["arms"] = "swing"
        st = stand_pose(M_LIFT["x"], M_LIFT["y1"], math.radians(-4), "hang", breath)
        return blend_pose(st, g, smoothstep((t - tw["t0"]) / 0.4), planted=(t > tw["t0"] + 0.4)) if t < tw["t0"] + 0.4 else g
    # the fall: a backflip down the whole tower, then lying on his back
    s_at = pw_keys([(tw["t0"], 0.0), (tw["t1"], float(tw["n"]))], M_FALL)
    g0 = stair_pose(tw["x0"], tw["y0"], tw["dx"], tw["dy"], min(s_at, tw["n"] - 0.001), M_FALL, hip=54.0, lean=0.12)
    px0, py0 = g0["pelvis"]
    fall_t = M_LAND - M_FALL
    if t < M_LAND:
        k = (t - M_FALL) / fall_t
        py = lerp(py0, M_GROUND - 16.0, k * k)
        px = px0 + 40.0 * k
        ang = -7.0 * k
        sw = math.sin((t - M_FALL) * 11.0)
        p = dict(pelvis=(px, py), fL=(px - 22 + 16 * sw, py + 54), fR=(px + 26 - 16 * sw, py + 48), plL=False, plR=False, lean=ang, swing=0.0, c=0.0,
                 kind="sit", arms="jump", slump=0.0, breath=0.0)
        return p
    land = dict(pelvis=(px0 + 40.0, M_GROUND - 15.0), fL=(px0 + 40 + 58, M_GROUND - 9.0), fR=(px0 + 40 + 72, M_GROUND - 9.0), plL=True, plR=True,
                lean=-1.50, swing=0.0, c=0.0, kind="sit", arms="hang", slump=0.0, breath=math.sin(t * 2.0))
    if t < 32.2:
        return land
    kx = px0 + 40.0
    kneel = sit_pose(kx - 24.0, M_GROUND - 24.0, (kx + 18, M_GROUND - 3), (kx + 40, M_GROUND - 3), smoothstep((t - 34.0) / 2.0), breath, lean0=30.0)
    return blend_pose(land, kneel, smoothstep((t - 32.2) / 1.0), planted=(t > 33.3))


# =============================================================================================  the world
def tower_bg(ctx, cam, t, lane):
    """a neutral night: charcoal sky, far city lights, thin scaffold lattices drifting past at two depths"""
    cx, cy, z = cam[0], cam[1], cam[2]
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.010, 0.012, 0.018)
    g.add_color_stop_rgb(1, 0.075, 0.078, 0.09)
    ctx.set_source(g)
    ctx.paint()
    for i in range(70):
        px = (hn(i + lane * 40) * W * 1.2 - cx * z * 0.04) % W
        py = (hn(i + 100 + lane * 40) * H * 0.9 + cy * z * 0.03) % H
        ctx.set_source_rgba(1, 0.9, 0.7, 0.14 + 0.22 * hn(i + 7))
        ctx.rectangle(px, py, 3, 5)
        ctx.fill()
    for depth, (par, alpha, step) in enumerate(((0.22, 0.22, 240), (0.5, 0.34, 170))):
        off_x = cx * z * par
        off_y = cy * z * par
        ctx.set_source_rgba(0.50, 0.52, 0.58, alpha)
        ctx.set_line_width(2.4 + depth)
        x = -(off_x % step) - step
        k0 = int(off_x // step)
        while x < W + step:
            ctx.move_to(x, -200)
            ctx.line_to(x, H + 200)
            ctx.stroke()
            x += step
        y = -(off_y % (step * 1.1)) - step
        while y < H + step:
            ctx.move_to(0, y)
            ctx.line_to(W, y)
            ctx.stroke()
            y += step * 1.1
        x = -(off_x % step) - step
        n = 0
        while x < W + step:                                                   # diagonal cross-braces on some bays
            if hn(k0 + n + depth * 17 + lane * 5) > 0.55:
                ctx.move_to(x, 0)
                ctx.line_to(x + step, step * 1.1 * 3)
                ctx.stroke()
            x += step
            n += 1
    for i in range(5):                                                        # a few warm work-lamps on the scaffold
        lx = (hn(i + 300 + lane) * W * 1.4 - cx * z * 0.5) % (W * 1.2) - 60
        ly = 200 + hn(i + 310) * 600
        radial(ctx, (lx, ly), 90, (255, 190, 110), 0.18)


def slab(ctx, x0, x1, y, edge, depth=700.0, seams=True):
    g = cairo.LinearGradient(0, y, 0, y + depth)
    g.add_color_stop_rgb(0, 0.20, 0.21, 0.24)
    g.add_color_stop_rgb(1, 0.03, 0.03, 0.04)
    ctx.set_source(g)
    ctx.rectangle(x0, y, x1 - x0, depth)
    ctx.fill()
    if seams:
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.set_line_width(2)
        xs = int(x0 // 70) * 70
        for xx in range(xs, int(x1), 70):
            if x0 < xx < x1:
                ctx.move_to(xx, y)
                ctx.line_to(xx, y + depth)
                ctx.stroke()
        for yy in range(int(y) + 60, int(y + depth), 60):
            ctx.move_to(x0, yy)
            ctx.line_to(x1, yy)
            ctx.stroke()
    ctx.set_source_rgba(*col(edge, 0.9))
    ctx.set_line_width(4)
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.stroke()


def steel_stairs(ctx, x0, y0, dx, dy, n, edge, upto=None, light=(255, 120, 90)):
    upto = n if upto is None else upto
    for i in range(0, int(min(n, upto))):
        x, y = x0 + i * dx, y0 - i * dy
        g = cairo.LinearGradient(0, y, 0, y + 520)
        g.add_color_stop_rgb(0, 0.22, 0.23, 0.27)
        g.add_color_stop_rgb(1, 0.03, 0.03, 0.05)
        ctx.set_source(g)
        ctx.rectangle(x, y - dy, dx + 0.6, dy + 520)
        ctx.fill()
        ctx.set_source_rgba(*col(edge, 0.9))
        ctx.set_line_width(3.2)
        ctx.move_to(x, y - dy)
        ctx.line_to(x + dx, y - dy)
        ctx.stroke()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (x + dx / 2, y - dy + 4), 12, light, 0.5)
        ctx.restore()


def rivet_wall(ctx, wx, y_base, n, ledge_y, lit_upto=None, edge=(150, 255, 215)):
    top = ledge_y
    g = cairo.LinearGradient(0, top, 0, y_base)
    g.add_color_stop_rgb(0, 0.26, 0.27, 0.31)
    g.add_color_stop_rgb(1, 0.07, 0.07, 0.09)
    ctx.set_source(g)
    ctx.rectangle(wx, top, 240, y_base - top + 40)
    ctx.fill()
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.35)
    for j in range(0, int((y_base - top) / 90) + 1):
        ctx.rectangle(wx, y_base - j * 90 - 3, 240, 3)
        ctx.fill()
    for j in range(0, n + 2):                                                  # rivet bumps are the holds
        yy = y_base + ry(j)
        lit = lit_upto is not None and j <= lit_upto
        ctx.set_source_rgb(*((0.47, 1.0, 0.78) if lit else (0.55, 0.57, 0.63)))
        ctx.arc(wx - 4, yy, 6.5, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.7)
        ctx.set_line_width(2)
        ctx.arc(wx - 4, yy, 6.5, 0, 2 * math.pi)
        ctx.stroke()
        if lit:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (wx - 4, yy), 22, GOLD, 0.30)
            ctx.restore()
    ctx.set_source_rgba(*col(edge, 0.55))
    ctx.set_line_width(3)
    ctx.move_to(wx, top)
    ctx.line_to(wx, y_base)
    ctx.stroke()


def lit_rung(rig):
    g = rig.get("grip")
    return None if g is None else int(max(g)) + 3


def chain_crate(ctx, px, py, L, theta, red_on):
    cx_ = px + L * math.sin(theta)
    cy_ = py + L * math.cos(theta)
    ctx.set_source_rgba(0.65, 0.66, 0.72, 0.9)
    ctx.set_line_width(3)
    ctx.move_to(px, py)
    ctx.line_to(cx_, cy_ - 28)
    ctx.stroke()
    ctx.save()
    ctx.translate(cx_, cy_)
    ctx.rotate(theta)
    g = cairo.LinearGradient(0, -28, 0, 28)
    g.add_color_stop_rgb(0, 0.32, 0.33, 0.38)
    g.add_color_stop_rgb(1, 0.12, 0.12, 0.15)
    ctx.set_source(g)
    ea.rrect(ctx, -30, -28, 60, 56, 5)
    ctx.fill_preserve()
    ctx.set_source_rgba(0, 0, 0, 0.8)
    ctx.set_line_width(3)
    ctx.stroke()
    for sx in range(-24, 28, 16):                                                 # hazard stripes
        ctx.set_source_rgba(*col(REDL, 0.85))
        ctx.move_to(sx, -28)
        ctx.line_to(sx + 8, -28)
        ctx.line_to(sx - 2, -16)
        ctx.line_to(sx - 10, -16)
        ctx.close_path()
        ctx.fill()
    ctx.restore()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (cx_, cy_), 60, REDL, 0.22)
    ctx.restore()


def boulder_draw(ctx, t):
    bx, by, r = BOULDER
    if t >= BIG:
        age = t - BIG
        for i in range(16):
            ang = -math.pi * (0.1 + 0.8 * hn(i + 3)) + (hn(i + 9) - 0.5) * 0.6
            sp = 260 + 360 * hn(i + 5)
            x = bx + 40 * math.cos(i) + math.cos(ang) * sp * age * 0.8 * (1 if i % 2 else 1.1) + 100 * age
            y = by + 30 * math.sin(i) + math.sin(ang) * sp * age + 0.5 * 1900 * age * age
            if y > PLAT_Y - 6:
                y = PLAT_Y - 6 - 5 * hn(i)
                x -= 0
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(age * (2 + 5 * hn(i + 1)) * (1 if i % 2 else -1))
            sz = 10 + 22 * hn(i + 11)
            ctx.set_source_rgb(0.30 - 0.1 * hn(i), 0.30 - 0.1 * hn(i), 0.35)
            ctx.move_to(-sz, -sz * 0.4)
            ctx.line_to(sz * 0.6, -sz)
            ctx.line_to(sz, sz * 0.5)
            ctx.line_to(-sz * 0.3, sz)
            ctx.close_path()
            ctx.fill()
            ctx.restore()
        for i in range(10):                                                      # dust cloud
            ph = clamp(age / 1.2)
            ctx.set_source_rgba(0.6, 0.6, 0.66, 0.30 * (1 - ph))
            ctx.arc(bx + 60 * math.sin(i * 2) * (0.4 + ph), PLAT_Y - 20 - 60 * ph * hn(i + 4), 30 + 70 * ph, 0, 2 * math.pi)
            ctx.fill()
        return
    nh = sum(1 for th in HITS if t >= th)
    shake = 0.0
    for th in HITS + [BIG]:
        if 0 <= t - th < 0.25:
            shake = 6.0 * math.exp(-(t - th) * 14.0) * math.sin((t - th) * 90.0)
    g = cairo.RadialGradient(bx - 30, by - 36, 10, bx, by, r)
    g.add_color_stop_rgb(0, 0.46, 0.47, 0.53)
    g.add_color_stop_rgb(1, 0.10, 0.10, 0.13)
    ctx.set_source(g)
    ctx.arc(bx + shake, by, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.8)
    ctx.set_line_width(3)
    ctx.arc(bx + shake, by, r, 0, 2 * math.pi)
    ctx.stroke()
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.85)                                      # cracks grow with every hit
    ctx.set_line_width(2.6)
    for c in range(nh * 2 + (2 if t > BIG - 0.7 else 0)):
        ang = math.pi + 0.15 * c + (hn(c) - 0.5) * 0.4
        x, y = bx - r * 0.95 + shake, by - r * 0.4 + (c % 4) * 40
        ctx.move_to(x, y)
        for q in range(1, 5):
            x += 14 + 12 * hn(c + q)
            y += (hn(c * 3 + q) - 0.4) * 36
            ctx.line_to(x, y)
        ctx.stroke()


def laser_state(t):
    """0 off (safe), 1 on"""
    if t < 1.6:
        return 0.0
    if t < 2.4:
        return 0.35 + 0.35 * math.sin(t * 40)                                    # warning flicker
    if t < 2.9:
        return 1.0
    if t < 4.9:
        return 1.0 if (t % 1.4) < 0.7 else 0.0
    return 0.0


def draw_laser(ctx, t):
    on = laser_state(t)
    safe = t >= 4.9
    colr = (110, 255, 190) if safe else REDL
    for dxp in (-5, 5):
        ctx.set_source_rgb(0.12, 0.12, 0.15)
        ctx.rectangle(LASER_X + dxp * 5 - 6, -230, 12, 230)
        ctx.fill()
    for j in range(6):
        ctx.set_source_rgba(*col(colr, 0.9))
        ctx.arc(LASER_X + (-25 if j % 2 else 25), -40 - j * 36, 4, 0, 2 * math.pi)
        ctx.fill()
    if on > 0.01 or safe:
        a = on if not safe else 0.30
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        for off, wd, al in ((0, 5, 0.9), (0, 22, 0.28), (0, 60, 0.12)):
            ctx.set_source_rgba(*col(colr, al * a))
            ctx.set_line_width(wd)
            ctx.move_to(LASER_X, -240)
            ctx.line_to(LASER_X, 0)
            ctx.stroke()
        radial(ctx, (LASER_X, -90), 160, colr, 0.35 * a)
        ctx.restore()


def rain(ctx, t, cam, power):
    if power <= 0.01:
        return
    for i in range(160):
        ph = (t * (1.6 + 0.8 * hn(i)) + hn(i + 3)) % 1.0
        x = hn(i + 8) * (W + 300) - 150 - ph * 160
        y = ph * (H + 200) - 100
        ctx.set_source_rgba(0.75, 0.82, 1.0, 0.28 * power)
        ctx.set_line_width(1.6)
        ctx.move_to(x, y)
        ctx.line_to(x - 12, y + 44)
        ctx.stroke()


def lane_char_parts(ctx, rig, who, t, tint=0.0):
    return draw_char(ctx, rig, who, t, tint=tint)


# ---------------------------------------------------------------------------- the two lane renderers (world coordinates)
def cam_hw(t):
    p = hw_pose(t)
    x, y = p["pelvis"]
    z = 2.1
    if HW["t_walk"] < t < BIG + 0.8:
        z = lerp(2.1, 2.6, smoothstep((t - HW["t_walk"]) / 0.6)) * 1.0
        if t > BIG + 0.4:
            z = lerp(2.6, 2.1, smoothstep((t - BIG - 0.4) / 0.6))
    return (x + 90.0, y - 20.0, z, 0.0)


def cam_money(t):
    p = money_pose(t)
    x, y = p["pelvis"]
    if M_FALL - 0.05 < t < M_LAND + 0.6:
        y = lerp(p["pelvis"][1], p["pelvis"][1], 1.0)
    z = 2.1
    return (x + 80.0, y - 20.0, z, 0.0)


def draw_hw_world(ctx, t, cam):
    rig = hw_pose(t)
    tower_bg(ctx, cam, t, 1)
    begin_lane(ctx, cam)
    edge = (150, 255, 215)
    slab(ctx, -900, ST_X0 + 4, 0.0, edge)
    steel_stairs(ctx, ST_X0, 0.0, ST_DX, ST_DY, ST_N, edge)
    slab(ctx, ST_X0 + ST_N * ST_DX - 4, 2216, PLAT_Y, edge)
    draw_laser(ctx, t)
    # the first beam of the crates and the boulder
    boulder_draw(ctx, t)
    cr = smoothstep((t - 15.3) / 0.7)                                                  # the crates come to life only after the boulder is gone
    for k, tk in enumerate(CRATE_T):
        if cr <= 0.01:
            break
        th = 0.62 * math.sin(2.1 * (t - tk)) * cr
        ctx.set_source_rgba(0.5, 0.52, 0.58, 0.8 * cr)
        ctx.rectangle(PIV_X[k] - 80, PLAT_Y - 480, 160, 10)
        ctx.fill()
        chain_crate(ctx, PIV_X[k], PLAT_Y - 470 + 120 * (1 - cr), 330.0 - 120 * (1 - cr), th, True)
    rivet_wall(ctx, WALL1, PLAT_Y, W1_N, LEDGE1, lit_upto=lit_rung(rig) if rig.get("grip") and HW["t_wall1"] <= t < HW["t_top1"] + 0.6 else (W1_N + 2 if t >= HW["t_top1"] else None))
    slab(ctx, WALL1 - 4, WALL1 + 320, LEDGE1, edge, depth=260)
    rivet_wall(ctx, WALL2, LEDGE1, W2_N, LEDGE2, lit_upto=lit_rung(rig) if rig.get("grip") and HW["t_wall2"] <= t < HW["t_top2"] + 0.6 else (W2_N + 2 if t >= HW["t_top2"] else None))
    slab(ctx, WALL2 - 4, WALL2 + 360, LEDGE2, edge, depth=260)
    if t >= HW["t_top2"]:                                                           # the dawn beam on the roof
        a = smoothstep((t - HW["t_top2"]) / 1.2)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        for i in range(5):
            g = cairo.LinearGradient(0, LEDGE2 - 1100, 0, LEDGE2)
            g.add_color_stop_rgba(0, 1.0, 0.85, 0.55, 0.0)
            g.add_color_stop_rgba(1, 1.0, 0.85, 0.55, 0.26 * a)
            ctx.set_source(g)
            ctx.rectangle(WALL2 + 20 + i * 70, LEDGE2 - 1100, 40, 1100)
            ctx.fill()
        radial(ctx, (WALL2 + 160, LEDGE2 - 40), 420, (255, 210, 140), 0.40 * a)
        ctx.restore()
    p = draw_char(ctx, rig, "A", t)
    # speed lines and sparks on the stairs
    if HW["t_st0"] + 0.2 < t < HW["t_st1"]:
        for i in range(14):
            ph = (t * 3.0 + hn(i)) % 1.0
            x = rig["pelvis"][0] - 60 - ph * 220
            y = rig["pelvis"][1] + 20 - 60 * hn(i + 4) - (x - rig["pelvis"][0]) * -0.0
            ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - ph))
            ctx.set_line_width(2)
            ctx.move_to(x, y)
            ctx.line_to(x - 36, y + 8)
            ctx.stroke()
    for th in HITS + [BIG]:
        age = t - th
        if 0 <= age < 0.5:
            for i in range(14):
                a_ = -math.pi * hn(i + int(th * 10)) * 0.9 - 0.2
                v = 200 + 320 * hn(i + 3)
                x = BOULDER[0] - BOULDER[2] + math.cos(a_) * v * age * -0.4 - 20
                y = PLAT_Y - 90 + math.sin(a_) * v * age + 0.5 * 1500 * age * age
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                ctx.set_source_rgba(1.0, 0.85, 0.5, 1 - age / 0.5)
                ctx.arc(x, y, 3, 0, 2 * math.pi)
                ctx.fill()
                ctx.restore()
    if t > 1.0:
        ctx3_particles(ctx, t, rig, p)
    ctx.restore()
    return p


def ctx3_particles(ctx, t, rig, p):
    fat = smoothstep((t - 8.0) / 20.0)
    ea3.particles_generic(ctx, t, "A", rig["pelvis"], p["head"], fat, 0.0, HW["t_vic"])


def begin_lane(ctx, cam):
    cx, cy, z, rot = cam
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.rotate(rot)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


def draw_money_world(ctx, t, cam):
    rig = money_pose(t)
    tower_bg(ctx, cam, t, 2)
    begin_lane(ctx, cam)
    edge = GOLDY
    slab(ctx, -900, 14, 0.0, edge)
    # cash stairs grow bar by bar
    for i in range(M_CS_N):
        ti = 1.0 + i * (3.0 / M_CS_N)
        if t < ti - 0.2:
            continue
        k = ease_out_cubic(prog(t, ti - 0.2, ti + 0.15))
        x, y = i * M_CS_DX, -i * M_CS_DY
        h = (i + 1) * M_CS_DY * k + 4
        g = cairo.LinearGradient(0, y - M_CS_DY, 0, y - M_CS_DY + h)
        g.add_color_stop_rgb(0, 0.38, 0.88, 0.50)
        g.add_color_stop_rgb(1, 0.10, 0.36, 0.20)
        ctx.set_source(g)
        ctx.rectangle(x, y - M_CS_DY + ((i + 1) * M_CS_DY - h) * 1.0 + 0, M_CS_DX - 3, h)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (x + M_CS_DX / 2, y - M_CS_DY), 26, CASH, 0.35 * k)
        ctx.restore()
    cs_top = -M_CS_N * M_CS_DY
    slab(ctx, M_CS_N * M_CS_DX - 4, M_ESC["x0"] + 20, cs_top, edge, depth=220)
    # the escalator
    e = M_ESC
    ang = math.atan2(e["y1"] - e["y0"], e["x1"] - e["x0"])
    ctx.set_source_rgb(0.12, 0.11, 0.08)
    ctx.move_to(e["x0"], e["y0"])
    ctx.line_to(e["x1"], e["y1"])
    ctx.line_to(e["x1"], e["y1"] + 90)
    ctx.line_to(e["x0"], e["y0"] + 90)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*col(edge, 0.95))
    ctx.set_line_width(5)
    ctx.move_to(e["x0"], e["y0"])
    ctx.line_to(e["x1"], e["y1"])
    ctx.stroke()
    length = math.hypot(e["x1"] - e["x0"], e["y1"] - e["y0"])
    for q in range(0, int(length / 34)):
        d = (q * 34 + (t * 120.0) % 34)
        if d > length:
            continue
        px = e["x0"] + (e["x1"] - e["x0"]) * d / length
        py = e["y0"] + (e["y1"] - e["y0"]) * d / length
        ctx.set_source_rgba(1.0, 0.82, 0.38, 0.55)
        ctx.arc(px, py + 6, 3, 0, 2 * math.pi)
        ctx.fill()
    slab(ctx, e["x1"] - 6, M_TW["x0"] + 700, e["y1"], edge, depth=260)
    # the gold bridge extends ahead of him as he walks
    b = M_BR
    reach = clamp(rig["pelvis"][0] + 160, b["x0"], b["x0"] + 101.0 * (b["t1"] - b["t0"]) + 200) if t >= b["t0"] else b["x0"]
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.6)
    ctx.rectangle(b["x0"], b["y"] + 10, 900, 600)
    ctx.fill()
    if t >= b["t0"] - 0.1:
        n = int((reach - b["x0"]) // 30)
        for i in range(n):
            x = b["x0"] + i * 30
            g = cairo.LinearGradient(0, b["y"], 0, b["y"] + 12)
            g.add_color_stop_rgb(0, 1.0, 0.85, 0.40)
            g.add_color_stop_rgb(1, 0.55, 0.38, 0.10)
            ctx.set_source(g)
            ctx.rectangle(x, b["y"], 27, 12)
            ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (reach, b["y"]), 70, GOLDY, 0.4)
        ctx.restore()
    # VIP doors that slide open for him; the lift
    px_ = rig["pelvis"][0]
    for dx_ in M_DOORS:
        near = clamp(1.0 - abs(px_ - dx_) / 140.0)
        op = ease_in_out_sine(near) if M_BR["t1"] - 1.0 < t < M_LIFT["t0"] + 1 else 0.0
        ctx.set_source_rgb(0.08, 0.07, 0.05)
        ctx.rectangle(dx_ - 40, M_BR["y"] - 190, 80, 190)
        ctx.fill()
        ctx.set_source_rgba(*col(edge, 0.95))
        ctx.set_line_width(5)
        ctx.rectangle(dx_ - 40, M_BR["y"] - 190, 80, 190)
        ctx.stroke()
        for sgn in (-1, 1):
            ctx.set_source_rgb(0.20, 0.17, 0.10)
            ctx.rectangle(dx_ + sgn * (op * 38) - (40 if sgn < 0 else 0) * (1 - op) - (0 if sgn < 0 else 0), M_BR["y"] - 186, 40 * (1 - op), 186)
            ctx.fill()
        text(ctx, "VIP", dx_, M_BR["y"] - 205, 34, (255, 210, 120), 0.95, face="mono", track=4, stroke=False)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (dx_, M_BR["y"] - 95), 120, GOLDY, 0.25 + 0.3 * op)
        ctx.restore()
    L = M_LIFT
    ly = lerp(L["y0"], L["y1"], ease_in_out_sine(prog(t, L["t0"], L["t1"]))) if t > L["t0"] else L["y0"]
    if t >= L["t1"]:
        ly = L["y1"]
    ctx.set_source_rgba(0.5, 0.45, 0.3, 0.5)
    ctx.set_line_width(4)
    for sg in (-1, 1):
        ctx.move_to(L["x"] + sg * 46, L["y0"] + 20)
        ctx.line_to(L["x"] + sg * 46, L["y1"] - 160)
        ctx.stroke()
    ctx.set_source_rgb(0.20, 0.17, 0.10)
    ctx.rectangle(L["x"] - 56, ly, 112, 14)
    ctx.fill()
    ctx.set_source_rgba(*col(edge, 0.95))
    ctx.set_line_width(4)
    ctx.move_to(L["x"] - 56, ly)
    ctx.line_to(L["x"] + 56, ly)
    ctx.stroke()
    slab(ctx, L["x"] + 56, M_TW["x0"] + 10, L["y1"], edge, depth=260)
    # the cash tower: bars, trembling, then breaking from the bottom up
    tw = M_TW
    collapse = clamp((t - (M_FALL - 0.3)) / 0.5)
    for i in range(tw["n"]):
        x, y = tw["x0"] + i * tw["dx"], tw["y0"] - i * tw["dy"]
        off = 0.0
        if t > M_FALL - 0.9:
            off = 5.0 * math.sin(t * 46 + i) * clamp((t - (M_FALL - 0.9)) / 0.6)
        fall_y = 0.0
        if t > M_FALL - 0.1:
            age = t - (M_FALL - 0.1) - (tw["n"] - i) * 0.02
            if age > 0:
                fall_y = 0.5 * 1500 * age * age
        yy = y + fall_y
        if yy > 600:
            continue
        g = cairo.LinearGradient(0, yy - tw["dy"], 0, yy + 520)
        g.add_color_stop_rgb(0, 0.40, 0.90, 0.52)
        g.add_color_stop_rgb(1, 0.06, 0.20, 0.11)
        ctx.set_source(g)
        ctx.save()
        ctx.translate(x + off, yy)
        ctx.rotate(0.0 if fall_y == 0 else 0.002 * fall_y * (1 if i % 2 else -1))
        ctx.rectangle(0, -tw["dy"], tw["dx"] - 3, 520 if fall_y == 0 else 40)
        ctx.fill()
        ctx.restore()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (x + tw["dx"] / 2 + off, yy - tw["dy"]), 24, CASH, 0.30 * (1 - collapse))
        ctx.restore()
    slab(ctx, tw["x0"] + tw["n"] * tw["dx"] - 4, tw["x0"] + tw["n"] * tw["dx"] + 200, tw["y0"] - tw["n"] * tw["dy"], edge, depth=200) if t < M_FALL - 0.3 else None
    # the ground far below, where he lands
    slab(ctx, 2300, 3600, M_GROUND, edge, depth=500)
    if t >= M_LAND - 0.05:                                                              # cash bursts out of his bag on impact
        age = t - (M_LAND - 0.05)
        for i in range(60):
            ang = -math.pi * hn(i) * 0.95 - 0.1
            v = 140 + 520 * hn(i + 20)
            x = rig["pelvis"][0] + math.cos(ang) * v * age * 0.7
            y = M_GROUND - 20 + math.sin(ang) * v * age + 0.5 * 900 * age * age
            if age < 2.4 and y < M_GROUND - 2:
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(age * (3 + 6 * hn(i + 4)))
                ctx.set_source_rgba(0.38, 0.88, 0.50, max(0.0, 1 - age / 2.4))
                ctx.rectangle(-9, -5, 18, 10)
                ctx.fill()
                ctx.restore()
    p = draw_char(ctx, rig, "E", t, tint=smoothstep((t - 29.5) / 3.0) * 0.6)
    # his gold briefcase hangs from his near hand
    if t < M_LAND:
        hnd = rig.get("hN") if rig.get("arms") == "given" else None
    ctx.restore()
    return p


def lane_dim_label(ctx, text_, y):
    pass


# =============================================================================================  frame
def counter_value(t):
    for i, te in enumerate((HW["t_st0"], HW["t_walk"], HW["t_cwalk"], HW["t_wall1"], HW["t_wall2"], HW["t_top2"] + 0.6)):
        if t < te:
            return i + 1
    return 7


def render_frame(t):
    """PURE: a function of time only. top half = MONEY, bottom half = HARD WORK. returns BGR uint8"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    shake_m = ea3.shake_of(t, [(M_LAND, 18.0)])
    shake_h = ea3.shake_of(t, [(HW["t_hit"], 14.0)] + [(th, 6.0) for th in HITS] + [(BIG, 16.0), (HW["t_vic"] - 0.3, 10.0)])
    # MONEY (top lane)
    ctx.save()
    ctx.rectangle(0, 0, W, H / 2 - 3)
    ctx.clip()
    ctx.translate(shake_m[0], shake_m[1])
    cm = cam_money(t)
    cm = (cm[0], cm[1] - 0.0, cm[2], cm[3])
    ctx.translate(0, -H / 4)                                                           # the camera centre sits in the middle of the top half
    pm = draw_money_world(ctx, t, cm)
    ctx.restore()
    # HARD WORK (bottom lane)
    ctx.save()
    ctx.rectangle(0, H / 2 + 3, W, H / 2 - 3)
    ctx.clip()
    ctx.translate(shake_h[0], shake_h[1])
    ch_ = cam_hw(t)
    ctx.translate(0, H / 4)
    ph_ = draw_hw_world(ctx, t, ch_)
    ctx.restore()
    # the divider
    ctx.set_source_rgba(*col(CREAM, 0.55))
    ctx.set_line_width(3)
    ctx.move_to(0, H / 2)
    ctx.line_to(W, H / 2)
    ctx.stroke()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    storm = smoothstep((t - 29.0) / 1.5)
    out = post(arr, 0.60 + 0.25 * storm, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    rain(c2, t, None, storm)
    # lightning
    fl = 0.0
    for tl in (30.4, 31.6, 33.2, 33.45):
        if 0 <= t - tl < 0.18:
            fl = max(fl, 0.55 * (1 - (t - tl) / 0.18))
    if fl > 0.01:
        c2.set_source_rgba(0.85, 0.9, 1.0, fl)
        c2.paint()
    # labels over the heads, HUD, end card
    def tag(p, cam, lane_cy, name, c):
        hx, hy = p["head"]
        sx_ = W / 2 + (hx - cam[0]) * cam[2]
        sy_ = lane_cy + (hy - cam[1]) * cam[2] - 70
        w_ = text_w(c2, name, 28, "mono", 5)
        c2.set_source_rgba(*col(c, 0.95))
        c2.arc(sx_ - w_ / 2 - 16, sy_ - 9, 7, 0, 2 * math.pi)
        c2.fill()
        text(c2, name, sx_ + 8, sy_, 28, CREAM, 0.95, face="mono", track=5)
    tag(pm, cm, H / 4, "MONEY", GOLDY)
    tag(ph_, ch_, H * 3 / 4, "HARD WORK", GOLD)
    n = counter_value(t)
    a = smoothstep(prog(t, 0.2, 0.7))
    c2.set_source_rgba(*col(GOLD, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "OBSTACLE", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{n}/7", 84, 242, 84, CREAM if n == 7 else GOLD, a, anchor="l", face="mono")
    if t > HW["t_vic"] + 0.4:
        k = ease_out_cubic(prog(t, HW["t_vic"] + 0.4, HW["t_vic"] + 0.9))
        ea3.marker_words(c2, ["HARD", "WORK", "WINS"], 2, W / 2, 330, 96, k)
        if t > HW["t_vic"] + 0.9:
            text(c2, "FOLLOW FOR MORE", W / 2, 400, 34, CREAM, smoothstep(prog(t, HW["t_vic"] + 0.9, HW["t_vic"] + 1.3)), face="mono", track=9)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# =============================================================================================  jobs
def part_path(i):
    return os.path.join(HERE, "parts", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    out = []
    for who, fn in (("HARD WORK", hw_pose), ("MONEY", money_pose)):
        prev, slip, jumps, worst, wt, st_ = None, 0.0, [], 0.0, 0.0, 0.0
        for f in range(int(DUR * FPS)):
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
                if dp > 14 and not (who == "MONEY" and M_FALL <= t <= M_LAND + 0.1):
                    jumps.append((round(t, 2), round(dp, 1)))
            prev = cur
        out.append(f"{who:10s} planted-foot drift max {slip:.2f}px/frame (at {st_:.2f}s) | pelvis jumps >14px/frame: {jumps[:10]} | max foot reach {worst:.0f} at {wt:.2f}s (limit 80)")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, "qa5"), exist_ok=True)
    open(os.path.join(HERE, "qa5", "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa5"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 2.3, 2.9, 3.9, 5.2, 8.0, 10.5, 12.5, 14.2, 15.4, 17.5, 19.0, 21.0, 23.5, 25.0, 28.0, 30.2, 31.9, 33.0, 35.3]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, "qa5", f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, "qa5", "contact_sheet.png"), sheet)
        print("qa5/contact_sheet.png")
    elif mode == "motion":
        motion_report()
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
