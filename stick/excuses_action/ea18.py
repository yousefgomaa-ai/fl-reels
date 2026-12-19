#!/usr/bin/env python3
"""THE MINE - TALENT vs DISCIPLINE vs OBSESSION vs LUCK: who finds the treasure?
Four miners dig four tunnels toward one hidden vault.  TALENT blasts ahead and hits granite, LUCK finds fool's gold, OBSESSION digs like a machine and the tunnel
collapses one metre short, DISCIPLINE digs the same way every day and breaks through.  Twist: the chest holds only a note, DAY 1, and a brighter wall behind it.
25 s, 60 fps, silent.

  python3 ea18.py stills [t ...]  |  python3 ea18.py motion  |  python3 ea18.py render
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
from ea4 import blend_pose, clamp_reach, pw_keys, sit_pose, flat_gait

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "mine_60fps.mp4"
QA = "qa18"
PARTS = "parts18"

FLOOR = [420.0, 820.0, 1220.0, 1620.0]
CEIL_H = 210.0
NAMES = ["TALENT", "LUCK", "OBSESSION", "DISCIPLINE"]
TINT = [(150, 190, 255), (150, 232, 160), (206, 160, 248), None]
LAMP = [(130, 190, 255), (160, 255, 175), (210, 150, 255), (255, 214, 130)]
X_START = 40.0
X_T = 1975.0                                                      # the vault wall
T_BREAK = 19.4
T_COLLAPSE = 11.2
CHEST_X = 2430.0
WALL_X = 2735.0

# ----------------------------------------------------------------------------------------------------------- the dig schedule
STR = [
    [0.10 + 0.30 * k for k in range(12)] + [3.75 + 0.34 * j for j in range(4)],
    [0.25 + 0.62 * k + 0.10 * math.sin(2.3 * k) for k in range(9)],
    [0.05 + 0.34 * k for k in range(33)],
    [0.30 + 0.50 * k for k in range(39)],
]
ADV = [56.0, 38.0, 55.0, 50.0]
NADV = [12, 9, 33, 39]                                              # how many strikes actually move the face
T_QUIT = [4.95, None, None, None]
T_GOLD = STR[1][8]


def face_x(lane, t):
    n = 0.0
    for k, ts in enumerate(STR[lane]):
        if k >= NADV[lane]:
            break
        if t >= ts:
            n += smoothstep((t - ts) / 0.12)
    return X_START + ADV[lane] * n


def last_next(lane, t):
    ts_list = STR[lane]
    prev, nxt = ts_list[0] - 0.4, ts_list[0]
    for ts in ts_list:
        if ts <= t:
            prev = ts
        else:
            nxt = ts
            break
    else:
        nxt = prev + 0.5
    return prev, nxt


# ----------------------------------------------------------------------------------------------------------- the diggers
def swing(lane, t, wild=0.0):
    """returns (pose, alpha, strike) for a miner mid-dig"""
    f = FLOOR[lane]
    ts, tn = last_next(lane, t)
    u = clamp((t - ts) / (tn - ts)) if tn > ts else 1.0
    if u < 0.8:
        al = lerp(math.radians(5), math.radians(-108), smoothstep(u / 0.8))
        s = 0.0
    else:
        v = (u - 0.8) / 0.2
        al = lerp(math.radians(-108), math.radians(5), v * v)
        s = v * v
    after = clamp(1.0 - (t - ts) / 0.18) if t >= ts else 0.0               # recoil right after the hit
    xc = face_x(lane, t) - 100.0
    lean = 0.04 + 0.34 * max(s, after * 0.8)
    pelvis = (xc + wild * 1.6 * math.sin(t * 60), f - 66.0 + 5.0 * max(s, after) + wild * 1.4 * math.sin(t * 47))
    p = dict(pelvis=pelvis, fL=(xc - 22.0, f - 3), fR=(xc + 24.0, f - 3), plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind="climb", arms="given", slump=0.0,
             breath=math.sin(t * (14 + 10 * wild)))
    sh = (pelvis[0] + math.sin(lean) * 50, pelvis[1] - math.cos(lean) * 50)
    beta = al * 0.55
    hN = (sh[0] + 12 + 26 * math.cos(beta), sh[1] + 18 + 26 * math.sin(beta))
    u_ = (math.cos(al), math.sin(al))
    hF = (hN[0] - 17 * u_[0], hN[1] - 17 * u_[1])
    p["hN"], p["hF"] = hN, hF
    return p, al, s


def sitting(lane, t, slump=0.9, dx=-34.0):
    f = FLOOR[lane]
    x = face_x(lane, t) - 100.0 + dx
    return sit_pose(x, f - 38.0, (x - 30.0, f - 3), (x - 4.0, f - 3), slump, math.sin(t * 6), 24.0)


def lane_pose(lane, t):
    """pose, alpha (pick angle or None), strike, extras"""
    f = FLOOR[lane]
    if lane == 0:
        if t < T_QUIT[0]:
            p, al, s = swing(0, t)
            return p, al, s
        k = smoothstep((t - T_QUIT[0]) / 0.5)
        a, _, _ = swing(0, T_QUIT[0] - 0.01)
        a = dict(a)
        b = sitting(0, t, 0.35 + 0.55 * smoothstep((t - 5.4) / 0.6), dx=-24.0)
        return blend_pose(a, b, k, planted=(k > 0.97)), None, 0.0
    if lane == 1:
        tg = T_GOLD
        if t < tg + 0.1:
            p, al, s = swing(1, t)
            return p, al, s
        xc = face_x(1, tg + 0.2) - 100.0
        u = t - (tg + 0.1)
        if u < 1.5:                                                         # JACKPOT: bounces with the nugget over his head
            hop = 34.0 * abs(math.sin(u * 7.0))
            p = stand_pose(xc, f - hop, 0.0, "victory", math.sin(t * 9))
            return p, None, 0.0
        if u < 2.1:                                                         # bites it
            p = stand_pose(xc, f, 0.08, "given", math.sin(t * 8))
            sh = (p["pelvis"][0] + math.sin(0.08) * 50, p["pelvis"][1] - math.cos(0.08) * 50)
            head = (sh[0] + 6, sh[1] - 30)
            k = smoothstep((u - 1.5) / 0.25)
            p["hN"] = (lerp(sh[0] + 22, head[0] + 10, k), lerp(sh[1] - 52, head[1] + 6, k))
            p["hF"] = (sh[0] + 6, sh[1] + 34)
            return p, None, 0.0
        k = smoothstep((u - 2.1) / 0.7)
        a = stand_pose(xc, f, 0.08, "shrug", math.sin(t * 8))
        b = sit_pose(xc - 26.0, f - 38.0, (xc - 54.0, f - 3), (xc - 24.0, f - 3), 0.9, math.sin(t * 6), 24.0)
        return blend_pose(a, b, k, planted=(k > 0.97)), None, 0.0
    if lane == 2:
        if t < T_COLLAPSE - 0.05:
            p, al, s = swing(2, t, wild=0.8 + 0.5 * smoothstep((t - 7.0) / 4.0))
            return p, al, s
        xc = face_x(2, T_COLLAPSE) - 100.0
        k = smoothstep((t - (T_COLLAPSE - 0.05)) / 0.25)
        a, _, _ = swing(2, T_COLLAPSE - 0.06, wild=1.3)
        b = stand_pose(xc, f, 0.55, "jump", math.sin(t * 30))
        return blend_pose(a, b, k, planted=(k > 0.97)), None, 0.0
    # DISCIPLINE
    if t < T_BREAK - 0.02:
        p, al, s = swing(3, t)
        return p, al, s
    if t >= 23.0:
        return D_final(t)
    return D_after(t), None, 0.0


XD_WALK = [(T_BREAK - 0.02, X_T - 112.0), (T_BREAK + 0.45, X_T - 112.0), (21.0, 2325.0), (22.25, 2330.0), (22.95, WALL_X - 100.0), (30.0, WALL_X - 100.0)]


def D_after(t):
    f = FLOOR[3]
    x = pw_keys(XD_WALK, t)
    if t < T_BREAK + 0.45:                                                  # the rock gives way: he staggers back a step
        a, _, _ = swing(3, T_BREAK - 0.03)
        b = stand_pose(x, f, -0.04, "shrug", math.sin(t * 9))
        return blend_pose(a, b, smoothstep((t - (T_BREAK - 0.02)) / 0.3), planted=False)
    if t < 21.0:
        p = flat_gait(X_T - 112.0 - 3.0, f, (x - (X_T - 115.0)) / 58.0, 58.0, t, hip=62.0, lift=18.0, lean=0.16)
        p["arms"] = "swing"
        return clamp_reach(p, 78.0)
    if t < 22.25:                                                           # opens the chest
        k = smoothstep((t - 21.0) / 0.3)
        a = flat_gait(X_T - 112.0 - 3.0, f, (x - (X_T - 115.0)) / 58.0, 58.0, t, hip=62.0, lift=18.0, lean=0.16)
        a["arms"] = "swing"
        b = stand_pose(x, f, 0.22, "given", math.sin(t * 7))
        lid = chest_open(t)
        sh = (b["pelvis"][0] + math.sin(0.22) * 50, b["pelvis"][1] - math.cos(0.22) * 50)
        b["hN"] = (CHEST_X - 36.0, f - 72.0 - 26.0 * lid)
        b["hF"] = (CHEST_X - 52.0, f - 60.0 - 20.0 * lid)
        return clamp_reach(blend_pose(a, b, k, planted=(k > 0.97)), 78.0)
    k = smoothstep((t - 22.25) / 0.25)
    a = stand_pose(2330.0, f, 0.22, "given", math.sin(t * 7))
    a["hN"] = (CHEST_X - 36.0, f - 98.0)
    a["hF"] = (CHEST_X - 52.0, f - 80.0)
    p = flat_gait(2330.0 - 3.0, f, (x - 2327.0) / 70.0, 70.0, t, hip=58.0, lift=26.0, lean=0.30)
    p["arms"] = "swing"
    return clamp_reach(blend_pose(a, p, k), 78.0) if k < 1 else clamp_reach(p, 78.0)


def D_final(t):
    f = FLOOR[3]
    xc = WALL_X - 100.0
    u = t - 23.0
    if u < 0.4:
        al = lerp(math.radians(5), math.radians(-108), smoothstep(u / 0.4))
        s_ = 0.0
    elif u < 0.5:
        v = (u - 0.4) / 0.1
        al = lerp(math.radians(-108), math.radians(5), v * v)
        s_ = v * v
    else:
        al = math.radians(5)
        s_ = max(0.0, 1.0 - (u - 0.5) / 0.2)
    lean = 0.10 + 0.30 * s_
    pelvis = (xc, f - 66.0 + 5.0 * s_)
    p = dict(pelvis=pelvis, fL=(xc - 22.0, f - 3), fR=(xc + 24.0, f - 3), plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind="climb", arms="given", slump=0.0,
             breath=math.sin(t * 12))
    sh = (pelvis[0] + math.sin(lean) * 50, pelvis[1] - math.cos(lean) * 50)
    beta = al * 0.55
    hN = (sh[0] + 12 + 26 * math.cos(beta), sh[1] + 18 + 26 * math.sin(beta))
    u_ = (math.cos(al), math.sin(al))
    p["hN"], p["hF"] = hN, (hN[0] - 17 * u_[0], hN[1] - 17 * u_[1])
    return p, al, s_


# ----------------------------------------------------------------------------------------------------------- the pickaxe
def draw_pick(ctx, p, al, t, flip=False):
    if al is None:
        return
    hN, hF = p["hN"], p["hF"]
    u = (math.cos(al), math.sin(al))
    butt = (hF[0] - 14 * u[0], hF[1] - 14 * u[1])
    tip = (hN[0] + 40 * u[0], hN[1] + 40 * u[1])
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.07, 0.05, 0.04)
    ctx.set_line_width(9)
    ctx.move_to(*butt)
    ctx.line_to(*tip)
    ctx.stroke()
    ctx.set_source_rgb(0.62, 0.42, 0.22)
    ctx.set_line_width(5.5)
    ctx.move_to(*butt)
    ctx.line_to(*tip)
    ctx.stroke()
    nx, ny = -u[1], u[0]                                                     # the double-pointed steel head
    ctx.set_source_rgb(0.80, 0.84, 0.90)
    ctx.move_to(tip[0] + nx * 26 - u[0] * 8, tip[1] + ny * 26 - u[1] * 8)
    ctx.curve_to(tip[0] + nx * 12 + u[0] * 10, tip[1] + ny * 12 + u[1] * 10, tip[0] - nx * 12 + u[0] * 10, tip[1] - ny * 12 + u[1] * 10, tip[0] - nx * 26 - u[0] * 8,
                 tip[1] - ny * 26 - u[1] * 8)
    ctx.curve_to(tip[0] - nx * 10, tip[1] - ny * 10, tip[0] + nx * 10, tip[1] + ny * 10, tip[0] + nx * 26 - u[0] * 8, tip[1] + ny * 26 - u[1] * 8)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgb(0.12, 0.12, 0.18)
    ctx.set_line_width(2.4)
    ctx.stroke()


def draw_carried_pick(ctx, p):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
    al = math.radians(-58)
    fake = dict(hN=(sh[0] + 6, sh[1] - 4), hF=(sh[0] - 8, sh[1] + 4))
    draw_pick(ctx, fake, al, 0.0)


# ----------------------------------------------------------------------------------------------------------- the world
def rock_bg(ctx, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 130, cx + W / (2 * z) + 130
    yt, yb = cy - H / (2 * z) - 130, cy + H / (2 * z) + 130
    g = cairo.LinearGradient(0, yt, 0, yb)
    g.add_color_stop_rgb(0, 0.20, 0.36, 0.46)
    g.add_color_stop_rgb(0.5, 0.15, 0.27, 0.40)
    g.add_color_stop_rgb(1, 0.12, 0.20, 0.34)
    ctx.set_source(g)
    ctx.rectangle(xl, yt, xr - xl, yb - yt)
    ctx.fill()
    S = 150
    for gy in range(int(yt // S) - 1, int(yb // S) + 2):
        for gx in range(int(xl // S) - 1, int(xr // S) + 2):
            k = hn(gx * 31 + gy * 17 + 5)
            l_ = 0.80 + 0.40 * k
            c = (0.17 * l_, 0.30 * l_, 0.42 * l_)
            ctx.set_source_rgba(c[0], c[1], c[2], 0.50)
            x0, y0 = gx * S + 20 * hn(gx + 3 * gy), gy * S + 20 * hn(gy + 5 * gx)
            ctx.move_to(x0, y0)
            ctx.line_to(x0 + S, y0 + S * 0.25 * (hn(gx + 7) - 0.5))
            ctx.line_to(x0 + S * 0.5, y0 + S)
            ctx.close_path()
            ctx.fill()
            if hn(gx * 5 + gy * 11) > 0.86:                                    # crystals glowing in the rock
                cc = (0.45, 0.95, 1.0) if hn(gx) > 0.45 else (1.0, 0.62, 0.88)
                ctx.set_source_rgba(cc[0], cc[1], cc[2], 0.9)
                hh = 40 + 36 * hn(gx + gy)
                ctx.move_to(x0 + 30, y0 + 90)
                ctx.line_to(x0 + 42, y0 + 90 - hh)
                ctx.line_to(x0 + 56, y0 + 90)
                ctx.close_path()
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.55)
                ctx.move_to(x0 + 42, y0 + 90 - hh)
                ctx.line_to(x0 + 46, y0 + 90)
                ctx.line_to(x0 + 36, y0 + 90)
                ctx.close_path()
                ctx.fill()
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (x0 + 42, y0 + 90 - hh * 0.4), 90, tuple(int(c * 255) for c in cc), 0.30)
                ctx.restore()


def tunnel(ctx, lane, t, cam):
    cx, cy, z = cam
    f = FLOOR[lane]
    top = f - CEIL_H
    xr = face_x(lane, t)
    if lane == 3 and t >= T_BREAK:
        xr = X_T + 2400.0
    xl = cx - W / (2 * z) - 80
    if xr <= xl:
        return
    g = cairo.LinearGradient(0, top, 0, f)
    g.add_color_stop_rgb(0, 0.30, 0.18, 0.11)
    g.add_color_stop_rgb(1, 0.78, 0.50, 0.26)
    ctx.set_source(g)
    ctx.rectangle(xl, top, xr - xl, CEIL_H)
    ctx.fill()
    ctx.set_source_rgb(0.62, 0.40, 0.20)                                            # floor planks
    ctx.rectangle(xl, f, xr - xl, 26)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.12, 0.07)
    ctx.rectangle(xl, f + 26, xr - xl, 10)
    ctx.fill()
    ctx.set_source_rgb(0.45, 0.46, 0.52)                                            # rails
    ctx.rectangle(xl, f + 5, xr - xl, 4)
    ctx.fill()
    for xs in range(int(xl // 70) * 70, int(xr) + 1, 70):
        if xs < xr:
            ctx.set_source_rgb(0.30, 0.18, 0.09)
            ctx.rectangle(xs, f + 2, 14, 12)
            ctx.fill()
    for xs in range(int(xl // 190) * 190, int(min(xr, X_T + 1) if lane < 3 else xr) + 1, 190):   # timber frames
        if xs + 14 < xr - 60:
            ctx.set_source_rgb(0.66, 0.42, 0.20)
            ctx.rectangle(xs, top, 16, CEIL_H)
            ctx.fill()
            ctx.rectangle(xs - 10, top - 4, 150, 18)
            ctx.fill()
            ctx.set_source_rgba(0.9, 0.7, 0.4, 0.25)
            ctx.rectangle(xs + 2, top, 4, CEIL_H)
            ctx.fill()
            if (xs // 190) % 2 == 0:                                                 # a hanging lantern
                ly = top + 38
                ctx.set_source_rgb(0.12, 0.08, 0.05)
                ctx.rectangle(xs + 60, top + 10, 3, 28)
                ctx.fill()
                ctx.set_source_rgb(1.0, 0.82, 0.45)
                ctx.arc(xs + 61, ly + 8, 9, 0, 2 * math.pi)
                ctx.fill()
                radial(ctx, (xs + 61, ly + 8), 150, (255, 190, 90), 0.30)
    if lane == 3:                                                                    # tally marks of the days
        n = sum(1 for ts in STR[3] if ts <= t)
        for k in range(n):
            gx = 70.0 + (k // 5) * 62.0 + (k % 5) * 10.0
            ctx.set_source_rgba(0.95, 0.92, 0.85, 0.55)
            ctx.set_line_width(3)
            if k % 5 == 4:
                ctx.move_to(gx - 44, f - 66)
                ctx.line_to(gx + 6, f - 142)
            else:
                ctx.move_to(gx, f - 142)
                ctx.line_to(gx, f - 66)
            ctx.stroke()


def rock_face(ctx, lane, t):
    f = FLOOR[lane]
    top = f - CEIL_H
    xf = face_x(lane, t)
    if lane == 3 and t >= T_BREAK:
        return
    g = cairo.LinearGradient(xf, 0, xf + 120, 0)
    g.add_color_stop_rgb(0, 0.86, 0.62, 0.46)
    g.add_color_stop_rgb(1, 0.56, 0.40, 0.38)
    ctx.set_source(g)
    ctx.move_to(xf, top)
    for q in range(0, 9):
        ctx.line_to(xf + 8 * (hn(q + lane * 9) - 0.2) + 6, top + CEIL_H * q / 8)
    ctx.line_to(xf + 40, f)
    ctx.line_to(xf + 200, f)
    ctx.line_to(xf + 200, top)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.10, 0.06, 0.05, 0.55)
    ctx.set_line_width(2.4)
    for q in range(6):                                                               # cracks and seams
        y = top + 20 + (CEIL_H - 40) * hn(q + 3 * lane)
        ctx.move_to(xf + 4, y)
        ctx.line_to(xf + 30 + 40 * hn(q + 9), y + 18 * (hn(q + 5) - 0.5))
        ctx.stroke()
    if lane == 1:                                                                    # a glint of "gold" in LUCK's wall
        for q in range(4):
            ctx.set_source_rgba(1.0, 0.86, 0.35, 0.7)
            ctx.arc(xf + 14 + 16 * q, top + 70 + 28 * hn(q + 2) * 3, 3.2, 0, 2 * math.pi)
            ctx.fill()
    if lane == 0 and t > 3.5:                                                        # granite: pale, hard
        ctx.set_source_rgba(0.78, 0.80, 0.86, 0.85)
        ctx.move_to(xf, top)
        ctx.line_to(xf + 90, top + 20)
        ctx.line_to(xf + 120, f)
        ctx.line_to(xf, f)
        ctx.close_path()
        ctx.fill()


def chunks(ctx, lane, t):
    f = FLOOR[lane]
    n_now = sum(1 for ts in STR[lane] if ts <= t)
    for k in range(max(0, n_now - 3), n_now):
        ts = STR[lane][k]
        dt = t - ts
        if dt > 0.8:
            continue
        xf = X_START + ADV[lane] * min(k + 1, NADV[lane])
        if lane == 0 and k >= NADV[0]:
            xf = X_START + ADV[0] * NADV[0]
        if dt < 0.10:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (xf, f - 74), 70 * (1 - dt / 0.10) + 20, (255, 220, 140), 0.75)
            ctx.restore()
        for i in range(8):
            vx = -(80 + 340 * hn(i + 3 * k)) * (0.8 if lane != 0 else 1.0)
            vy = -(140 + 380 * hn(i + 9 + k))
            x = xf + vx * dt
            y = f - 74 + vy * dt + 0.5 * 1500 * dt * dt
            y = min(y, f - 4)
            r_ = 3.5 + 6.0 * hn(i + 5 + k)
            a = 1.0 - smoothstep((dt - 0.45) / 0.35)
            ctx.set_source_rgba(0.55, 0.40, 0.26, a)
            ctx.arc(x, y, r_, 0, 2 * math.pi)
            ctx.fill()
        ctx.set_source_rgba(0.80, 0.68, 0.52, 0.45 * (1 - dt / 0.8))                   # dust
        ctx.arc(xf - 24 - 40 * dt, f - 70, 18 + 60 * dt, 0, 2 * math.pi)
        ctx.fill()
        if lane == 0 and k >= NADV[0] and dt < 0.4:                                    # CLANG
            text(ctx, "CLANG!", xf - 90, f - 150 - 30 * dt, 30, (255, 236, 150), 1.0 - dt / 0.4, "c", True, "cond", 1.0)


def vault(ctx, t, cam):
    """the hidden chamber: drawn under a rock cover that breaks at T_BREAK"""
    if t < T_BREAK - 1.0:
        return
    top, bot = FLOOR[2] - 235.0, FLOOR[3] + 36.0
    x0, x1 = X_T, X_T + 1100.0
    g = cairo.LinearGradient(0, top, 0, bot)
    g.add_color_stop_rgb(0, 0.30, 0.18, 0.08)
    g.add_color_stop_rgb(0.6, 0.65, 0.42, 0.14)
    g.add_color_stop_rgb(1, 0.95, 0.70, 0.22)
    ctx.set_source(g)
    ctx.rectangle(x0, top, x1 - x0, bot - top)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (X_T + 480, FLOOR[3] - 110), 700, (255, 200, 90), 0.34)
    ctx.restore()
    for i in range(14):                                                                   # crystals on the walls
        cxp = x0 + 60 + 70 * i
        cyp = top + 14 if i % 2 == 0 else bot - 10
        cc = (0.45, 0.95, 1.0) if i % 3 else (1.0, 0.60, 0.88)
        h = 44 + 36 * hn(i + 4)
        s_ = -1 if i % 2 == 0 else 1
        ctx.set_source_rgba(cc[0], cc[1], cc[2], 0.85)
        ctx.move_to(cxp - 12, cyp)
        ctx.line_to(cxp, cyp + s_ * -h if False else cyp - s_ * h)
        ctx.line_to(cxp + 12, cyp)
        ctx.close_path()
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (cxp, cyp - s_ * h * 0.5), 60, tuple(int(c * 255) for c in cc), 0.35)
        ctx.restore()
    for q in range(40):                                                                   # gold heaps on the floor
        gx = x0 + 40 + (q * 27) % 1000
        gh = 14 + 46 * math.exp(-((gx - (x0 + 480)) / 240.0) ** 2) * hn(q + 3)
        ctx.set_source_rgb(0.96, 0.74, 0.20)
        ctx.arc(gx, FLOOR[3] - gh * 0.3, 14 + gh * 0.3, math.pi, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.95, 0.6, 0.6)
        ctx.arc(gx - 4, FLOOR[3] - gh * 0.5 - 4, 3, 0, 2 * math.pi)
        ctx.fill()
    for i in range(5):                                                                    # shafts of light from the ceiling
        sx = x0 + 160 + 200 * i
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        gl = cairo.LinearGradient(0, top, 0, bot)
        gl.add_color_stop_rgba(0, 1.0, 0.92, 0.6, 0.16)
        gl.add_color_stop_rgba(1, 1.0, 0.92, 0.6, 0.0)
        ctx.set_source(gl)
        ctx.move_to(sx - 20, top)
        ctx.line_to(sx + 20, top)
        ctx.line_to(sx + 90, bot)
        ctx.line_to(sx - 60, bot)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    # the brighter wall behind the chest: the next treasure
    wx = WALL_X
    gw = 0.45 + 0.55 * smoothstep((t - 21.9) / 1.2)
    ctx.set_source_rgb(0.25 + 0.2 * gw, 0.15 + 0.2 * gw, 0.07)
    ctx.rectangle(wx, top, x1 - wx, bot - top)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for q in range(16):
        yy = top + 30 + (bot - top - 60) * hn(q + 40)
        ctx.set_source_rgba(1.0, 0.86, 0.35, 0.8 * gw)
        ctx.set_line_width(5)
        ctx.move_to(wx + 4, yy)
        ctx.line_to(wx + 40 + 100 * hn(q + 7), yy + 30 * (hn(q + 8) - 0.5))
        ctx.stroke()
    radial(ctx, (wx + 60, FLOOR[3] - 100), 480, (255, 210, 100), 0.55 * gw)
    ctx.restore()




GEM_COLS = [((235, 40, 70), (255, 140, 160)), ((40, 200, 110), (150, 255, 190)), ((60, 120, 255), (170, 205, 255)), ((250, 250, 255), (255, 255, 255)),
            ((255, 170, 30), (255, 225, 140)), ((190, 70, 240), (230, 170, 255))]
N_GEMS = 44
T_GEMS = 21.45


def draw_gem(ctx, x, y, size, idx, t, spin=0.0, glow=1.0):
    base, light = GEM_COLS[idx % len(GEM_COLS)]
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(spin)
    pts = [(0, -size), (size * 0.85, -size * 0.35), (size * 0.6, size * 0.75), (-size * 0.6, size * 0.75), (-size * 0.85, -size * 0.35)]
    ctx.set_source_rgb(base[0] / 255, base[1] / 255, base[2] / 255)
    ctx.move_to(*pts[0])
    for p_ in pts[1:]:
        ctx.line_to(*p_)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_source_rgba(0.05, 0.03, 0.08, 0.9)
    ctx.set_line_width(2)
    ctx.stroke()
    ctx.set_source_rgba(light[0] / 255, light[1] / 255, light[2] / 255, 0.95)           # the lit facets
    ctx.move_to(*pts[0])
    ctx.line_to(*pts[1])
    ctx.line_to(0, size * 0.1)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.move_to(-size * 0.85, -size * 0.35)
    ctx.line_to(0, -size)
    ctx.line_to(-size * 0.2, -size * 0.2)
    ctx.close_path()
    ctx.fill()
    ctx.restore()
    tw = max(0.0, math.sin(t * 5.0 + idx * 1.7)) ** 6                                  # a star glint
    if tw > 0.05 and glow > 0:
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1, 1, 1, 0.9 * tw * glow)
        ctx.set_line_width(2.2)
        L = size * (1.1 + 1.4 * tw)
        ctx.move_to(x - L, y - size * 0.5)
        ctx.line_to(x + L, y - size * 0.5)
        ctx.move_to(x, y - size * 0.5 - L)
        ctx.line_to(x, y - size * 0.5 + L)
        ctx.stroke()
        radial(ctx, (x, y - size * 0.4), size * 2.6, (light[0], light[1], light[2]), 0.35 * glow)
        ctx.restore()


def gem_path(i):
    """launch velocity and the landing point of jewel i out of the chest"""
    ang = math.radians(-60 - 60 * hn(i + 3))
    sp = 260.0 + 380.0 * hn(i + 11)
    vx, vy = math.cos(ang) * sp * 0.9 + (hn(i + 5) - 0.5) * 140, math.sin(ang) * sp
    g = 1500.0
    y0 = FLOOR[3] - 66.0
    yl = FLOOR[3] - 12.0 - 8.0 * hn(i + 8)
    a, b, c = 0.5 * g, vy, y0 - yl
    dl = (-b + math.sqrt(max(b * b - 4 * a * c, 0.0))) / (2 * a)
    return vx, vy, g, y0, yl, dl


def gem_fountain(ctx, t):
    if t < T_GEMS:
        return
    x = CHEST_X
    for i in range(N_GEMS):
        t0 = T_GEMS + 0.04 * i
        dt = t - t0
        if dt < 0:
            continue
        vx, vy, g, y0, yl, dl = gem_path(i)
        size = 11.0 + 9.0 * hn(i + 2)
        if dt < dl:
            px, py = x + vx * dt, y0 + vy * dt + 0.5 * g * dt * dt
            draw_gem(ctx, px, py, size, i, t, spin=dt * (6 + 8 * hn(i)))
        else:
            land = x + vx * dl
            bounce = 14.0 * max(0.0, 1.0 - (dt - dl) / 0.35) * abs(math.sin((dt - dl) * 14))
            draw_gem(ctx, land, yl - bounce - size * 0.2, size, i, t, spin=0.4 * (hn(i) - 0.5))


def gem_total(t):
    return int(128 * smoothstep((t - T_GEMS) / 1.2))


def chest_open(t):
    return smoothstep((t - 21.25) / 0.55)


def draw_chest(ctx, t):
    if t < T_BREAK:
        return
    f = FLOOR[3]
    x = CHEST_X
    lid = chest_open(t)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (x, f - 60), 130 + 80 * lid, (255, 214, 120), 0.10 + 0.10 * lid)
    ctx.restore()
    ctx.set_source_rgb(0.30, 0.17, 0.08)                                                  # the chest
    ea.rrect(ctx, x - 52, f - 62, 104, 62, 6)
    ctx.fill()
    ctx.set_source_rgb(0.94, 0.72, 0.22)
    ctx.rectangle(x - 52, f - 40, 104, 6)
    ctx.fill()
    ctx.rectangle(x - 6, f - 48, 12, 22)
    ctx.fill()
    if lid > 0.1:                                                                           # the heap of gold inside
        ctx.set_source_rgb(0.97, 0.76, 0.22)
        ctx.move_to(x - 48, f - 62)
        ctx.curve_to(x - 34, f - 62 - 30 * lid, x + 34, f - 62 - 30 * lid, x + 48, f - 62)
        ctx.close_path()
        ctx.fill()
        for q in range(14):
            ctx.set_source_rgba(1.0, 0.96, 0.62, 0.95)
            ctx.arc(x - 40 + 80 * hn(q + 6), f - 64 - 22 * lid * hn(q + 9), 3.2, 0, 2 * math.pi)
            ctx.fill()
    ctx.save()                                                                              # the lid swings up on a back hinge
    ctx.translate(x + 52, f - 62)
    ctx.rotate(-lid * 1.9)
    ctx.set_source_rgb(0.38, 0.22, 0.10)
    ea.rrect(ctx, -104, -34, 104, 34, 8)
    ctx.fill()
    ctx.set_source_rgb(0.94, 0.72, 0.22)
    ctx.rectangle(-104, -14, 104, 6)
    ctx.fill()
    ctx.restore()
    if lid > 0.5:                                                                           # the note rises out of the chest
        u = smoothstep((t - 21.75) / 0.8)
        ny = f - 120 - 170 * u
        ctx.save()
        ctx.translate(x + 50, ny)
        ctx.rotate(-0.08 + 0.05 * math.sin(t * 3))
        ctx.set_source_rgb(0.97, 0.94, 0.82)
        ctx.rectangle(-48, -34, 96, 68)
        ctx.fill()
        ctx.set_source_rgba(0.5, 0.4, 0.2, 0.5)
        ctx.set_line_width(2)
        ctx.rectangle(-48, -34, 96, 68)
        ctx.stroke()
        text(ctx, "DAY 1", 0, 8, 34, (60, 40, 25), u, "c", False, "serif")
        ctx.restore()
    gem_fountain(ctx, t)


# ----------------------------------------------------------------------------------------------------------- effects around the miners
def headlamp(ctx, p, lane, t):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 55, p["pelvis"][1] - math.cos(p["lean"]) * 55)
    head = (sh[0] + 6, sh[1] - 24)
    c = LAMP[lane]
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    gl = cairo.LinearGradient(head[0], 0, head[0] + 360, 0)
    gl.add_color_stop_rgba(0, c[0] / 255, c[1] / 255, c[2] / 255, 0.32)
    gl.add_color_stop_rgba(1, c[0] / 255, c[1] / 255, c[2] / 255, 0.0)
    ctx.set_source(gl)
    ctx.move_to(head[0] + 10, head[1] - 2)
    ctx.line_to(head[0] + 360, head[1] - 90)
    ctx.line_to(head[0] + 360, head[1] + 110)
    ctx.line_to(head[0] + 10, head[1] + 4)
    ctx.close_path()
    ctx.fill()
    radial(ctx, (head[0] + 10, head[1]), 44, c, 0.85)
    ctx.restore()
    ctx.set_source_rgb(1.0, 0.95, 0.75)
    ctx.arc(head[0] + 11, head[1], 4.5, 0, 2 * math.pi)
    ctx.fill()


def collapse(ctx, t):
    """OBSESSION's tunnel falls in, one metre from the vault"""
    f = FLOOR[2]
    top = f - CEIL_H
    xf = face_x(2, T_COLLAPSE)
    if t < T_COLLAPSE - 0.9:
        return
    u = t - T_COLLAPSE
    if u < 0:                                                                               # creaking: dust trickles, the beam shakes
        for i in range(30):
            x = xf - 260 + 240 * hn(i)
            y = top + ((t * 90 + 80 * hn(i + 4)) % 120)
            ctx.set_source_rgba(0.72, 0.6, 0.45, 0.7)
            ctx.arc(x, y, 2.4, 0, 2 * math.pi)
            ctx.fill()
        return
    # rocks fall from the ceiling
    for i in range(12):
        t0 = 0.04 * i
        dt = u - t0
        if dt <= 0:
            continue
        x = xf - 250 + 230 * hn(i + 20)
        y = top + 400 * dt * dt * 2.2
        ground = f - 12 - 40 * (hn(i + 6) * (1 - 0.5 * abs((x - (xf - 135)) / 120)))
        y = min(y, ground)
        ctx.set_source_rgb(0.34 + 0.1 * hn(i), 0.25, 0.20)
        r_ = 26 + 22 * hn(i + 3)
        ctx.arc(x, y - r_ * 0.4, r_, 0, 2 * math.pi)
        ctx.fill()
    pile = smoothstep(u / 0.5)                                                              # the pile that buries him
    ctx.set_source_rgb(0.30, 0.22, 0.18)
    ctx.move_to(xf - 280, f)
    ctx.curve_to(xf - 230, f - 40 * pile, xf - 170, f - 128 * pile, xf - 120, f - 112 * pile)
    ctx.curve_to(xf - 70, f - 90 * pile, xf - 40, f - 36 * pile, xf, f)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.55, 0.42, 0.30, 0.9)
    ctx.set_line_width(3)
    for i in range(7):
        ctx.move_to(xf - 230 + 30 * i, f - 4)
        ctx.line_to(xf - 215 + 30 * i, f - 70 * pile * (0.5 + hn(i)))
        ctx.stroke()
    ctx.save()                                                                              # the pickaxe sticking out of the pile
    ctx.translate(xf - 128, f - 112 * pile)
    ctx.rotate(-0.5)
    ctx.set_source_rgb(0.62, 0.42, 0.22)
    ctx.rectangle(-3, -78 * pile, 6, 78 * pile)
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.84, 0.90)
    ctx.rectangle(-22, -84 * pile, 44, 8)
    ctx.fill()
    ctx.restore()
    for i in range(26):                                                                     # the dust cloud
        dd = u - 0.03 * i
        if dd <= 0:
            continue
        a = 0.5 * (1 - smoothstep((dd - 0.8) / 1.2))
        ctx.set_source_rgba(0.62, 0.50, 0.38, a)
        ctx.arc(xf - 160 + 150 * (hn(i) - 0.5) * (1 + dd), f - 60 - 70 * dd * hn(i + 3) - 20, 40 + 60 * dd, 0, 2 * math.pi)
        ctx.fill()


def gold_burst(ctx, t):
    """LUCK's strike: a nugget flies out, glitters, then shows its true colour"""
    tg = T_GOLD
    u = t - tg
    if u < 0 or u > 4.0:
        return
    f = FLOOR[1]
    xf = X_START + ADV[1] * 9
    # the nugget: arcs out, is caught above the miner's head
    xc = xf - 100.0
    if u < 0.4:
        k = u / 0.4
        pos = (lerp(xf, xc, k), f - 76 - 140 * math.sin(math.pi * k) - 40 * k)
    elif u < 1.5:
        pos = (xc + 6, f - 210 - 30 * abs(math.sin((u - 0.4) * 7.0)))
    elif u < 2.1:
        pos = (xc + 14, f - 150 - 10 * smoothstep((u - 1.5) / 0.3))
    else:
        pos = None
    if pos is not None:
        real = u < 1.95
        c = (1.0, 0.82, 0.28) if real else (0.55, 0.5, 0.46)
        ctx.set_source_rgb(*c)
        ctx.move_to(pos[0] - 14, pos[1] + 8)
        ctx.line_to(pos[0] - 8, pos[1] - 10)
        ctx.line_to(pos[0] + 6, pos[1] - 14)
        ctx.line_to(pos[0] + 14, pos[1] + 4)
        ctx.line_to(pos[0], pos[1] + 12)
        ctx.close_path()
        ctx.fill_preserve()
        ctx.set_source_rgb(0.12, 0.08, 0.04)
        ctx.set_line_width(2.2)
        ctx.stroke()
        if real:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, pos, 70, (255, 220, 110), 0.6)
            ctx.restore()
            for q in range(6):
                a = t * 7 + q
                ctx.set_source_rgba(1, 0.95, 0.6, 0.9)
                ctx.arc(pos[0] + 28 * math.cos(a), pos[1] + 28 * math.sin(a), 2.4, 0, 2 * math.pi)
                ctx.fill()
    if 1.75 < u < 3.8:                                                                      # the verdict
        a = smoothstep((u - 1.75) / 0.2) * (1 - smoothstep((u - 3.3) / 0.5))
        text(ctx, "FOOL'S GOLD", xc + 10, f - 250, 40, (235, 230, 220), a, "c", True, "cond", 1.5)


def dig_stack(ctx, lane, t):
    pass


def talent_throw(ctx, t):
    """TALENT gives up: the pick is thrown away"""
    u = t - T_QUIT[0]
    if u < 0 or u > 0.9:
        return
    f = FLOOR[0]
    x0 = face_x(0, t) - 60
    x = x0 - 330 * u
    y = f - 110 - 220 * u + 1100 * u * u * 0.5
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(-14 * u)
    fake = dict(hN=(0, 0), hF=(-20, 0))
    draw_pick(ctx, fake, 0.0, t)
    ctx.restore()
    if u < 0.7:
        text(ctx, "TOO HARD", x0 - 40, f - 210, 34, (210, 225, 255), 1 - u / 0.7, "c", True, "cond", 1.5)


def obsession_eyes(ctx, p, t):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 55, p["pelvis"][1] - math.cos(p["lean"]) * 55)
    head = (sh[0] + math.sin(p["lean"]) * 21, sh[1] - math.cos(p["lean"]) * 21)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for ex in (2.0, 11.0):
        radial(ctx, (head[0] + ex, head[1] - 3), 11, (255, 40, 40), 0.95)
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- the day counter, the race board, the camera
def day_of(t):
    if t >= 21.95:
        return 1
    return 1 + int(364 * smoothstep(clamp(t / T_BREAK)) ** 0.9)


def cam_of(t):
    xs = [face_x(i, t) for i in range(4)]
    pe = [lane_pose(i, t)[0]["pelvis"][0] for i in range(4)]
    wide = (330.0, 950.0, 0.98)
    shots = [(1.35, 0), (4.55, 1), (7.55, 2), (11.9, 3)]                                         # (switch time, lane) for the close shots
    if t < 0.45:
        return wide
    def shot(lane, tt):
        x = lane_pose(lane, tt)[0]["pelvis"][0] + 75
        return (x, FLOOR[lane] - 175, 2.15)
    if t < 1.0:
        return tuple(lerp(a, b, smoothstep((t - 0.45) / 0.55)) for a, b in zip(wide, shot(0, t)))
    seq = [(1.0, 0), (4.4, 1), (7.4, 2), (11.7, 3)]
    lane_t = 0
    for ts_, ln in seq:
        if t >= ts_:
            lane_t = ln
    cur = shot(lane_t, t)
    for i, (ts_, ln) in enumerate(seq):
        if i > 0 and ts_ <= t < ts_ + 0.4:
            prev = shot(seq[i - 1][1], t)
            k = smoothstep((t - ts_) / 0.4)
            cur = tuple(lerp(a, b, k) for a, b in zip(prev, cur))
    if t < T_BREAK + 0.2:
        return cur
    # reveal: pull back to show the dead end of the collapsed tunnel next to the vault, then push in on the chest
    if t < 21.1:
        k = smoothstep((t - (T_BREAK + 0.2)) / 0.7) * (1.0 - smoothstep((t - 20.35) / 0.7))
        tgt = (X_T + 130.0, (FLOOR[2] + FLOOR[3]) / 2 - 20.0, 0.95)
        base = shot(3, t)
        return tuple(lerp(a, b, k) for a, b in zip(base, tgt))
    base = shot(3, t)
    if t < 22.7:
        zc = 2.05 + 0.65 * smoothstep((t - 21.4) / 0.5) * (1.0 - smoothstep((t - 22.15) / 0.5))
        base = (lerp(base[0], CHEST_X - 70, smoothstep((t - 21.1) / 0.6)), FLOOR[3] - lerp(175, 130, smoothstep((t - 21.4) / 0.5) * (1.0 - smoothstep((t - 22.15) / 0.5))), zc)
        return base
    return (lerp(CHEST_X - 60, pe[3] + 160, smoothstep((t - 22.7) / 0.5)), FLOOR[3] - 175, 2.0)


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_COLLAPSE, 16.0), (T_BREAK, 14.0), (T_GOLD, 5.0), (T_QUIT[0], 4.0), (23.5, 8.0)):
        if t >= tt and t - tt < 1.2:
            e = amp * math.exp(-(t - tt) * 6.0)
            sx += e * math.sin((t - tt) * 43.0)
            sy += e * math.cos((t - tt) * 37.0)
    if T_COLLAPSE - 0.9 < t < T_COLLAPSE:
        sx += 2.5 * math.sin(t * 70.0)
    if 21.9 < t < 23.5:
        e = 3.0 * smoothstep((t - 21.9) / 0.6)
        sx += e * math.sin(t * 55.0)
        sy += e * math.cos(t * 47.0)
    return sx, sy


# ----------------------------------------------------------------------------------------------------------- frame
def draw_miner(ctx, lane, t):
    p, al, s = lane_pose(lane, t)
    who = "A" if lane == 3 else "E"
    if lane == 2 and t >= T_COLLAPSE + 0.6:
        return p
    tint = TINT[lane]
    if tint is not None:
        p = dict(p)
        p["skin"] = tint
    if lane == 3 and t >= T_BREAK:
        pass
    headlamp(ctx, p, lane, t)
    ea.draw_char(ctx, p, who, t)
    if lane == 2 and t < T_COLLAPSE + 0.2:
        obsession_eyes(ctx, p, t)
    if al is not None:
        draw_pick(ctx, p, al, t)
    elif lane == 3 and 20.5 < t < 21.0:
        draw_carried_pick(ctx, p)
    return p


def day_medal(c2, t, d, a):
    """the DAY counter: a gold coin medal hanging top-right (navy face, gold ring, studded with tiny gems)"""
    cx_, cy_, r = 900.0, 232.0, 92.0
    pulse = 1.0 + 0.12 * max(0.0, 1.0 - abs(t - 21.95) / 0.35) if abs(t - 21.95) < 0.35 else 1.0
    c2.save()
    c2.translate(cx_, cy_)
    c2.scale(pulse, pulse)
    c2.set_source_rgba(0, 0, 0, 0.35 * a)                                              # soft shadow
    c2.arc(5, 8, r + 4, 0, 2 * math.pi)
    c2.fill()
    g = cairo.LinearGradient(-r, -r, r, r)
    g.add_color_stop_rgba(0, 1.0, 0.90, 0.55, a)
    g.add_color_stop_rgba(0.5, 0.90, 0.64, 0.20, a)
    g.add_color_stop_rgba(1, 0.60, 0.38, 0.10, a)
    c2.set_source(g)
    c2.arc(0, 0, r, 0, 2 * math.pi)
    c2.fill()
    gi = cairo.RadialGradient(-20, -26, 10, 0, 0, r - 12)
    gi.add_color_stop_rgba(0, 0.16, 0.24, 0.46, a)
    gi.add_color_stop_rgba(1, 0.05, 0.08, 0.20, a)
    c2.set_source(gi)
    c2.arc(0, 0, r - 12, 0, 2 * math.pi)
    c2.fill()
    for k in range(12):                                                                 # gem studs round the rim
        ang = 2 * math.pi * k / 12
        base, light = GEM_COLS[k % len(GEM_COLS)]
        c2.set_source_rgba(base[0] / 255, base[1] / 255, base[2] / 255, a)
        c2.arc((r - 6) * math.cos(ang), (r - 6) * math.sin(ang), 4.2, 0, 2 * math.pi)
        c2.fill()
    sa = (t * 1.2) % 1.0                                                               # a shine sweeping round the ring
    c2.set_source_rgba(1, 1, 1, 0.55 * a)
    c2.set_line_width(5)
    c2.arc(0, 0, r - 2, 2 * math.pi * sa, 2 * math.pi * sa + 0.45)
    c2.stroke()
    text(c2, "DAY", 0, -34, 24, (255, 238, 200), 0.95 * a, anchor="c", face="cond", track=6, stroke=False)
    colr = (255, 214, 110) if t < T_BREAK else (255, 255, 255)
    text(c2, f"{d}", 0, 34, 76 if d < 100 else 66, colr, a, anchor="c", face="cond")
    c2.restore()


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    rock_bg(ctx, cam)
    vault(ctx, t, cam)
    if t < T_BREAK + 0.3:                                                              # the rock cover over the vault; it blasts apart at T_BREAK
        a = 1.0 - smoothstep((t - T_BREAK) / 0.3)
        ctx.save()
        ctx.rectangle(X_T, FLOOR[2] - 235.0, 1100.0, FLOOR[3] + 36.0 - (FLOOR[2] - 235.0))
        ctx.clip()
        ctx.push_group()
        rock_bg(ctx, cam)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
        ctx.restore()
    for lane in range(4):
        tunnel(ctx, lane, t, cam)
    for lane in range(4):
        rock_face(ctx, lane, t)
    for lane in range(4):
        chunks(ctx, lane, t)
    draw_chest(ctx, t)
    gold_burst(ctx, t)
    talent_throw(ctx, t)
    poses = [draw_miner(ctx, i, t) for i in range(4)]
    collapse(ctx, t)
    if T_BREAK - 0.05 < t < T_BREAK + 0.9:                                             # the break-through: blast of rock and light
        u = t - T_BREAK
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (X_T, FLOOR[3] - 100), 700 * (0.4 + u), (255, 225, 140), 0.9 * (1.0 - smoothstep(u / 0.9)))
        ctx.restore()
        for i in range(18):
            vx = (60 + 520 * hn(i)) * (1 if hn(i + 40) > 0.1 else -0.4)
            vy = -(100 + 380 * hn(i + 8))
            x = X_T + vx * u
            y = FLOOR[3] - 90 + vy * u + 0.5 * 1500 * u * u
            ctx.set_source_rgba(0.45, 0.32, 0.22, 1.0 - smoothstep((u - 0.5) / 0.4))
            ctx.arc(x, min(y, FLOOR[3] - 6), 5 + 8 * hn(i + 3), 0, 2 * math.pi)
            ctx.fill()
    if t > 22.9 and t < 24.0:                                                           # the first swing at the new wall
        u = t - 23.5
        if 0 <= u < 0.6:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (WALL_X, FLOOR[3] - 90), 360 * (0.5 + u), (255, 225, 140), 0.85 * (1.0 - u / 0.6))
            ctx.restore()
    if 19.7 < t < 21.0:                                                                 # how close OBSESSION got
        a_ = smoothstep((t - 19.7) / 0.25) * (1.0 - smoothstep((t - 20.6) / 0.35))
        xo = face_x(2, 12.0) + 52.0
        yo = FLOOR[2] - 120.0
        ctx.set_source_rgba(1, 1, 1, 0.95 * a_)
        ea.rrect(ctx, xo - 90, yo - 24, 180, 46, 22)
        ctx.fill()
        text(ctx, "1 M SHORT", xo, yo + 3, 30, (200, 40, 40), a_, "c", False, "cond", 1.0)
    for lane in range(4):                                                               # names above the miners
        if lane == 2 and t >= T_COLLAPSE + 0.5:
            continue
        ta = smoothstep((t - 0.1) / 0.3) * (1.0 - smoothstep((t - 20.2) / 0.4)) if lane == 3 else smoothstep((t - 0.1) / 0.3)
        if lane == 0 and t > T_QUIT[0] + 1.5:
            ta *= 0.6
        if t > 23.3:
            ta *= 0.0
        R.tag(ctx, poses[lane], NAMES[lane], ta * 0.95)
    # vignette in world space is applied by post()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    a = smoothstep(prog(t, 0.1, 0.5))
    d = day_of(t)
    day_medal(c2, t, d, a)
    # the race board: how deep each miner is (left, under the channel name)
    for i in range(4):
        by = 150 + 38 * i
        frac = clamp(face_x(i, t) / X_T)
        c2.set_source_rgba(1, 1, 1, 0.14 * a)
        ea.rrect(c2, 60, by, 330, 16, 8)
        c2.fill()
        cc = LAMP[i]
        alive = not (i == 0 and t > T_QUIT[0] + 0.3) and not (i == 1 and t > T_GOLD + 3.0) and not (i == 2 and t > T_COLLAPSE)
        c2.set_source_rgba(cc[0] / 255, cc[1] / 255, cc[2] / 255, (0.95 if alive else 0.35) * a)
        ea.rrect(c2, 60, by, max(16.0, 330 * frac), 16, 8)
        c2.fill()
        text(c2, NAMES[i], 402, by + 14, 25, CREAM, (0.9 if alive else 0.4) * a, anchor="l", face="mono", track=2, stroke=False)
    if t > T_GEMS:                                                                       # the loot
        la = smoothstep((t - T_GEMS) / 0.3)
        n = gem_total(t)
        bx, by = 900, 346
        c2.set_source_rgba(0.04, 0.08, 0.16, 0.75 * la)
        ea.rrect(c2, bx - 120, by - 30, 240, 62, 31)
        c2.fill()
        c2.set_source_rgba(0.95, 0.72, 0.25, 0.95 * la)
        c2.set_line_width(3)
        ea.rrect(c2, bx - 120, by - 30, 240, 62, 31)
        c2.stroke()
        c2.save()
        draw_gem(c2, bx - 84, by + 2, 15, 0, 0.0, glow=0.0)
        draw_gem(c2, bx - 62, by + 6, 11, 1, 0.0, glow=0.0)
        c2.restore()
        text(c2, f"{n}", bx + 36, by + 16, 52, (255, 222, 130), la, anchor="c", face="cond")
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    if t > 23.55:
        sh_ = cairo.LinearGradient(0, 300, 0, 640)
        kk = ease_out_cubic(prog(t, 23.55, 23.9))
        sh_.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        sh_.add_color_stop_rgba(0.4, 0.02, 0.01, 0.0, 0.72 * kk)
        sh_.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        c2.set_source(sh_)
        c2.rectangle(0, 300, W, 340)
        c2.fill()
        old_lines(c2, "THE TREASURE WAS NEVER THE END.", "DAY 1 AGAIN.", ease_out_cubic(prog(t, 23.55, 23.9)), ease_out_cubic(prog(t, 23.9, 24.25)))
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
    for lane in range(4):
        prev, jumps, worst = None, [], 0.0
        for f in range(NF):
            t = f / FPS
            r = lane_pose(lane, t)[0]
            for k_ in ("fL", "fR"):
                worst = max(worst, math.hypot(r[k_][0] - r["pelvis"][0], r[k_][1] - r["pelvis"][1]))
            if prev is not None:
                dp = math.hypot(r["pelvis"][0] - prev[0], r["pelvis"][1] - prev[1])
                if dp > 14:
                    jumps.append((round(t, 2), round(dp, 1)))
            prev = r["pelvis"]
        out.append(f"{NAMES[lane]}: pelvis jumps >14px/frame: {jumps[:8]} | max foot reach {worst:.0f} (limit 80)")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.4, 1.0, 2.0, 3.4, 4.4, 5.4, 6.4, 8.0, 10.4, 11.4, 12.4, 15.0, 18.0, 19.5, 20.4, 21.8, 22.4, 24.0]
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
