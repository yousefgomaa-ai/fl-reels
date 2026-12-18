#!/usr/bin/env python3
"""THE CROWD - 'Noise fades. Results stay.'  One hero (red scarf) climbs through three worlds while a crowd of doubters shouts at him.
The DOUBTERS counter falls from 999 to 0: the crowd flips one figure at a time from shouting to clapping. 29 s, 60 fps, silent.

  1 STADIUM   a floodlit night stadium: he climbs the aisle stairs through the stands
  2 TIGHTROPE a neon dusk city: he walks a steel cable between two towers, the crowd on the roofs
  3 THE TEMPLE a dawn ziggurat above the clouds: the crowd on the terraces turns to applause

  python3 ea11.py stills [t ...]  |  python3 ea11.py motion  |  python3 ea11.py render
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
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, INK, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp, hn, radial, col, text, text_w, rrect)
from ea3 import stand_pose, post
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys
from ea5 import stair_pose

DUR = 29.0
NF = int(DUR * FPS)
OUT_NAME = "crowd_60fps.mp4"
QA = "qa11"
CH = [0.0, 9.4, 18.8, 29.0]
SL = 70.0

# the doubters, global time: 999 -> 0
DKEYS = [(0.0, 999.0), (3.0, 930.0), (9.4, 640.0), (14.0, 430.0), (18.8, 270.0), (23.0, 110.0), (26.0, 0.0), (99.0, 0.0)]


def doubters(t):
    return pw_keys(DKEYS, t)


# ===================================================================================================== the crowd
WORDS = {0: [["YOU", "CAN'T"], ["TOO", "SLOW"], ["WHY", "BOTHER"], ["QUIT"], ["NOT", "YOU"], ["LOL"]],
         1: [["TOO", "RISKY"], ["YOU'LL", "FALL"], ["TURN", "BACK"], ["SHOW", "OFF"], ["NO", "WAY"], ["LOL"]],
         2: [["TOO", "LATE"], ["STILL", "HERE?"], ["GIVE", "UP"], ["WHO", "ARE", "YOU"], ["NOT", "YOU"], ["LOL"]]}
CHEERS = [["GO!"], ["YES!"], ["WOW"], ["KEEP", "GOING"]]


def draw_fig(ctx, x, y, s, role, t, seed):
    """a crowd figure from the back: head, shoulders, arms. D = doubter (dark, fist shaking), S = supporter (lit, clapping)"""
    ph = t * (2.4 + 1.8 * hn(seed)) + seed
    if role == "D":
        body = (0.09, 0.10, 0.18)
        rim = (1.0, 0.42, 0.36, 0.80)
    else:
        body = (0.34, 0.28, 0.30)
        rim = (1.0, 0.86, 0.52, 0.75)
    bob = (3.0 if role == "S" else 1.5) * s * abs(math.sin(ph * 1.3))
    y = y - bob
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(*body)
    ctx.set_line_width(7 * s)
    if role == "D":
        ctx.move_to(x + 11 * s, y - 38 * s)                                           # the right arm punches the air
        ctx.line_to(x + 26 * s + 6 * s * math.sin(ph * 2.0), y - 74 * s - 12 * s * abs(math.sin(ph * 2.0)))
        ctx.stroke()
        ctx.move_to(x - 11 * s, y - 38 * s)
        ctx.line_to(x - 28 * s, y - 56 * s + 8 * s * math.sin(ph * 1.5))
        ctx.stroke()
    else:
        c_ = 4 + 8 * abs(math.sin(ph * 3.0))
        ctx.move_to(x - 11 * s, y - 38 * s)
        ctx.line_to(x - c_ * s, y - 56 * s)
        ctx.stroke()
        ctx.move_to(x + 11 * s, y - 38 * s)
        ctx.line_to(x + c_ * s, y - 56 * s)
        ctx.stroke()
    rrect(ctx, x - 15 * s, y - 44 * s, 30 * s, 44 * s, 10 * s)
    ctx.fill()
    ctx.arc(x, y - 58 * s, 12 * s, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(*rim)
    ctx.set_line_width(2.0 * s)
    ctx.arc(x, y - 58 * s, 12 * s, math.radians(200), math.radians(340))
    ctx.stroke()
    ctx.move_to(x - 15 * s, y - 36 * s)
    ctx.curve_to(x - 14 * s, y - 44 * s, x + 14 * s, y - 44 * s, x + 15 * s, y - 36 * s)
    ctx.stroke()


def make_rows(specs):
    """static lists of figures: (x, y, scale, seed)"""
    figs = []
    seed = 1
    for (x0, x1, yf, sp, s) in specs:
        n = int((x1 - x0) / sp)
        for i in range(n):
            seed += 1
            figs.append((x0 + i * sp + 12 * (hn(seed) - 0.5), yf(x0 + i * sp) if callable(yf) else yf, s, seed))
    return figs


def role_of(seed, t):
    return "D" if hn(seed * 7 + 3) < doubters(t) / 999.0 else "S"


def draw_crowd(ctx, figs, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 60, cx + W / (2 * z) + 60
    for (x, y, s, seed) in figs:
        if xl < x < xr:
            draw_fig(ctx, x, y, s, role_of(seed, t), t, seed)


def w2s(p, cam, shake=(0.0, 0.0)):
    return (W / 2 + shake[0] + (p[0] - cam[0]) * cam[2], H / 2 + shake[1] + (p[1] - cam[1]) * cam[2])


def pick_bubbles(figs, t, cam, ci):
    """a few bubbles at once: jeers over the doubters, cheers over the supporters once the crowd has turned"""
    out = []
    taken = []
    P = 2.1
    for j in range(4):
        off = j * 0.53
        c = int((t + off) // P)
        ph = ((t + off) % P) / P
        if ph > 0.78:
            continue
        k = ease_out_cubic(prog(ph, 0.0, 0.12)) * (1 - ease_in_cubic(prog(ph, 0.66, 0.78)))
        frac = doubters(t) / 999.0
        cheer = hn(c * 5 + j * 3) > frac + 0.25
        want = "S" if cheer else "D"
        cands = []
        for (x, y, s, seed) in figs:
            sp = w2s((x, y - 70 * s), cam)
            if 130 < sp[0] < W - 130 and 380 < sp[1] < 1500 and role_of(seed, t) == want:
                cands.append((x, y, s, seed))
        if not cands:
            continue
        order = [cands[(int(hn(c * 11 + j * 7) * len(cands)) + q) % len(cands)] for q in range(min(len(cands), 8))]
        f = None
        for cand in order:
            sp_ = w2s((cand[0], cand[1] - 82 * cand[2]), cam)
            if all(abs(sp_[0] - tx) > 330 or abs(sp_[1] - ty) > 130 for (tx, ty) in taken):
                f = cand
                taken.append(sp_)
                break
        if f is None:
            continue
        words = (CHEERS if cheer else WORDS[ci])[int(hn(c * 13 + j) * 97) % (len(CHEERS) if cheer else len(WORDS[ci]))]
        out.append((f[0], f[1] - 82 * f[2], words, k, cheer))
    return out


def draw_speech(ctx, sx, sy, words, k, cheer):
    size = 48
    ws = [text_w(ctx, w_, size) for w_ in words]
    tw = sum(ws) + 16 * (len(words) - 1)
    bw, bh = tw + 44, size * 1.4
    bx, by = clamp(sx - bw / 2, 24, W - bw - 24), sy - bh - 34
    if by < 170 or k < 0.02:
        return
    ctx.save()
    ctx.translate(bx + bw / 2, by + bh / 2)
    ctx.scale(k, k)
    ctx.translate(-(bx + bw / 2), -(by + bh / 2))
    fill = (255, 226, 150) if cheer else CREAM
    tx_ = clamp(sx, bx + 30, bx + bw - 30)
    ctx.new_path()
    ctx.move_to(tx_ - 14, by + bh - 2)
    ctx.line_to(sx + 2, by + bh + 28)
    ctx.line_to(tx_ + 10, by + bh - 2)
    ctx.close_path()
    ctx.set_source_rgba(*col(fill, 0.97))
    ctx.fill_preserve()
    ctx.set_source_rgba(*col(INK, 1.0))
    ctx.set_line_width(4)
    ctx.stroke()
    rrect(ctx, bx, by, bw, bh, 22)
    ctx.set_source_rgba(*col(fill, 0.97))
    ctx.fill_preserve()
    ctx.set_source_rgba(*col(INK, 1.0))
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.new_path()
    ctx.move_to(tx_ - 11, by + bh - 2)
    ctx.line_to(tx_ + 7, by + bh - 2)
    ctx.set_source_rgba(*col(fill, 0.97))
    ctx.set_line_width(7)
    ctx.stroke()
    x = bx + 22
    for i, w_ in enumerate(words):
        text(ctx, w_, x, by + bh * 0.72, size, RED if (i == len(words) - 1 and not cheer and len(words) > 1) else INK, anchor="l", stroke=False)
        x += ws[i] + 16
    ctx.restore()


# ===================================================================================================== 1  THE STADIUM
S1_X0, S1_DX, S1_DY, S1_N = -40.0, 52.0, 34.0, 22
T1_RUN, T1_TOP = 0.8, 8.6
TOP1 = -S1_N * S1_DY
XE1 = S1_X0 + S1_N * S1_DX


def ground1(x):
    if x < S1_X0:
        return 0.0
    if x < XE1:
        return -(x - S1_X0) / S1_DX * S1_DY
    return TOP1


def hero1(t):
    def run(tt):
        return flat_gait(-250.0, 0.0, 264.0 * tt / 88.0, 88.0, tt, hip=62.0, lift=30.0, lean=0.30)
    if t < T1_RUN:
        return run(t)
    if t < T1_TOP:
        s = S1_N * (t - T1_RUN) / (T1_TOP - T1_RUN)
        g = stair_pose(S1_X0, 0.0, S1_DX, S1_DY, min(s, S1_N - 0.001), t, hip=54.0, lean=0.26)
        if t < T1_RUN + 0.3:
            return blend_pose(run(T1_RUN), g, smoothstep((t - T1_RUN) / 0.3), planted=False)
        return g
    g = flat_gait(XE1 + 40.0, TOP1, 200.0 * (t - T1_TOP) / 80.0, 80.0, t, hip=64.0, lift=16.0, lean=0.14)
    if t < T1_TOP + 0.3:
        end = stair_pose(S1_X0, 0.0, S1_DX, S1_DY, S1_N - 0.001, t, hip=54.0, lean=0.26)
        return blend_pose(end, g, smoothstep((t - T1_TOP) / 0.3), planted=False)
    return clamp_reach(g, 78.0)


FIGS1 = make_rows([(-700.0, XE1 + 500.0, (lambda x: ground1(x) - 70.0 - r * 64.0), 44.0, 0.92) for r in range(4)])


def sky1(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.012, 0.018, 0.060)
    g.add_color_stop_rgb(0.55, 0.045, 0.065, 0.150)
    g.add_color_stop_rgb(1, 0.10, 0.13, 0.22)
    ctx.set_source(g)
    ctx.paint()
    for i in range(50):
        ctx.set_source_rgba(1, 1, 1, 0.2 + 0.4 * hn(i + 5))
        ctx.arc(hn(i) * W, hn(i + 50) * H * 0.35, 0.8 + hn(i + 9), 0, 2 * math.pi)
        ctx.fill()
    # the stadium bowl far behind: dark tiers with lit seats
    for layer, (par, base, c0) in enumerate(((0.04, 0.50, (10, 14, 34)), (0.10, 0.60, (6, 9, 24)))):
        off = cx * z * par
        yb = H * base - cy * z * par * 0.5
        ctx.set_source_rgb(*[v / 255 for v in c0])
        ctx.move_to(-20, H)
        for xx in range(-20, W + 80, 60):
            ctx.line_to(xx, yb - 90 * math.sin((xx + off) * 0.0022 + layer) - 40 * math.sin((xx + off) * 0.006))
        ctx.line_to(W + 80, H)
        ctx.close_path()
        ctx.fill()
        for q in range(120):
            qx = (hn(q + layer * 100) * (W + 200) - off) % (W + 200) - 100
            qy = yb - 70 - hn(q + 3 + layer * 100) * 260
            ctx.set_source_rgba(1.0, 0.95, 0.75, 0.25 + 0.4 * hn(q + 9))
            ctx.rectangle(qx, qy, 3, 3)
            ctx.fill()
    # floodlight towers: lamp banks and great beams sweeping the night
    for k, fx in enumerate((0.14, 0.52, 0.88)):
        x = W * fx - cx * z * 0.06
        ctx.set_source_rgb(0.03, 0.04, 0.08)
        ctx.rectangle(x - 6, H * 0.18, 12, H * 0.5)
        ctx.fill()
        ctx.rectangle(x - 70, H * 0.12, 140, 70)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        for q in range(8):
            ctx.set_source_rgba(1.0, 0.96, 0.82, 0.95)
            ctx.arc(x - 56 + q * 16, H * 0.12 + 35, 6, 0, 2 * math.pi)
            ctx.fill()
        a0 = math.radians(95 + 14 * math.sin(t * 0.6 + k * 2))
        gr = cairo.LinearGradient(x, H * 0.13, x + math.cos(a0) * 1700, H * 0.13 + math.sin(a0) * 1700)
        gr.add_color_stop_rgba(0, 1.0, 0.95, 0.8, 0.30)
        gr.add_color_stop_rgba(1, 1.0, 0.95, 0.8, 0.0)
        ctx.set_source(gr)
        ctx.move_to(x - 40, H * 0.14)
        ctx.line_to(x + 40, H * 0.14)
        ctx.line_to(x + math.cos(a0) * 1700 + 360, H * 0.13 + math.sin(a0) * 1700)
        ctx.line_to(x + math.cos(a0) * 1700 - 360, H * 0.13 + math.sin(a0) * 1700)
        ctx.close_path()
        ctx.fill()
        radial(ctx, (x, H * 0.14), 220, (255, 245, 210), 0.45)
        ctx.restore()


def world1(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 80, cx + W / (2 * z) + 80
    # the stand under the crowd: stepped concrete rising with the stairs
    for r in range(5):
        ctx.set_source_rgb(0.05 + 0.01 * r, 0.06 + 0.01 * r, 0.10 + 0.012 * r)
        ctx.move_to(xl, 1200)
        for x in range(int(xl // 26) * 26, int(xr) + 26, 26):
            ctx.line_to(x, ground1(x) - 6 - r * 64.0)
        ctx.line_to(xr, 1200)
        ctx.close_path()
        ctx.fill()
    draw_crowd(ctx, FIGS1, t, cam)
    # the aisle stairs he climbs
    def blockc(x0, x1, y0):
        gg = cairo.LinearGradient(0, y0, 0, y0 + 420)
        gg.add_color_stop_rgb(0, 0.62, 0.64, 0.70)
        gg.add_color_stop_rgb(0.2, 0.30, 0.32, 0.38)
        gg.add_color_stop_rgb(1, 0.05, 0.06, 0.09)
        ctx.set_source(gg)
        ctx.rectangle(x0, y0, x1 - x0, 1400)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.75)
        ctx.set_line_width(2.6)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y0)
        ctx.stroke()
    blockc(xl - 2000, S1_X0, 0.0)
    for i in range(S1_N):
        x, y = S1_X0 + i * S1_DX, -i * S1_DY
        blockc(x, x + S1_DX + 0.6, y - S1_DY)
        if i % 3 == 0:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (x + 8, y - S1_DY - 6), 38, (255, 200, 120), 0.45)
            ctx.restore()
    blockc(XE1, xr + 800, TOP1)
    # a giant goal banner at the top
    ctx.set_source_rgb(0.04, 0.05, 0.09)
    ctx.rectangle(XE1 + 240, TOP1 - 360, 12, 360)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.82, 0.4, 0.95)
    ctx.move_to(XE1 + 252, TOP1 - 360)
    ctx.line_to(XE1 + 420, TOP1 - 330 + 8 * math.sin(t * 3))
    ctx.line_to(XE1 + 252, TOP1 - 290)
    ctx.close_path()
    ctx.fill()


# ===================================================================================================== 2  THE TIGHTROPE
ROPE_L = 800.0
T2_ROPE = 2.8


def rope_y(x, t):
    return 34.0 * math.sin(math.pi * clamp(x / ROPE_L)) + 5.0 * math.sin(t * 2.1 + x * 0.012) * math.sin(math.pi * clamp(x / ROPE_L))


def ground2(x, t):
    if x < 0.0 or x > ROPE_L:
        return 0.0
    return rope_y(x, t)


def hero2(t):
    x = pw_keys([(0.0, -420.0), (T2_ROPE, 0.0), (T2_ROPE + 5.6, ROPE_L), (9.4, ROPE_L + 150.0)], t)
    s = (x + 420.0) / 62.0
    p = flat_gait(-420.0, 0.0, s, 62.0, t, hip=64.0, lift=14.0, lean=0.10 + 0.05 * math.sin(t * 3.0), ysw=lambda xx: ground2(xx, t))
    p["arms"] = "swing"
    return clamp_reach(p, 78.0)


FIGS2 = make_rows([(-1000.0, -60.0, 0.0, 44.0, 1.25), (-960.0, -100.0, -30.0, 48.0, 1.05), (-930.0, -130.0, -56.0, 52.0, 0.88),
                   (ROPE_L + 60.0, ROPE_L + 1000.0, 0.0, 44.0, 1.25), (ROPE_L + 100.0, ROPE_L + 960.0, -30.0, 48.0, 1.05), (ROPE_L + 130.0, ROPE_L + 930.0, -56.0, 52.0, 0.88)])


def sky2(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    for pos, c in ((0.0, (10, 6, 30)), (0.4, (46, 16, 70)), (0.68, (150, 44, 100)), (1.0, (255, 120, 90))):
        g.add_color_stop_rgb(pos, *[v / 255 for v in c])
    ctx.set_source(g)
    ctx.paint()
    # a huge sliced neon sun
    sx_, sy_ = W * 0.62 - cx * 0.02, H * 0.42 - cy * z * 0.02
    ctx.save()
    ctx.arc(sx_, sy_, 250, 0, 2 * math.pi)
    ctx.clip()
    gsun = cairo.LinearGradient(0, sy_ - 250, 0, sy_ + 250)
    gsun.add_color_stop_rgb(0, 1.0, 0.82, 0.35)
    gsun.add_color_stop_rgb(1, 1.0, 0.25, 0.55)
    ctx.set_source(gsun)
    ctx.paint()
    ctx.set_source_rgba(0.04, 0.02, 0.10, 1.0)
    for k in range(9):
        yy = sy_ + 10 + k * 26
        ctx.rectangle(sx_ - 260, yy, 520, 4 + k * 2.4)
        ctx.fill()
    ctx.restore()
    radial(ctx, (sx_, sy_), 520, (255, 90, 140), 0.30)
    # far skyline layers with lit windows
    for layer, (par, base, c0, hh) in enumerate(((0.05, 0.62, (40, 18, 70), 360), (0.12, 0.70, (22, 10, 44), 440), (0.22, 0.80, (10, 5, 24), 520))):
        off = cx * z * par
        yb = H * base - cy * z * par * 0.5
        x = -(off % 160) - 160
        i0 = int(off // 160)
        k = 0
        while x < W + 160:
            w_ = 90 + 70 * hn(i0 + k + layer * 31)
            h_ = hh * (0.25 + 0.75 * hn(i0 + k * 3 + layer))
            ctx.set_source_rgb(*[v / 255 for v in c0])
            ctx.rectangle(x, yb - h_, w_, h_ + 600)
            ctx.fill()
            for wy in range(int(yb - h_ + 18), int(yb), 26):
                for wx in range(int(x + 10), int(x + w_ - 10), 20):
                    if hn(wx * 3 + wy + layer) > 0.55:
                        ctx.set_source_rgba(1.0, 0.8 - 0.3 * layer * 0.3, 0.5, 0.45)
                        ctx.rectangle(wx, wy, 8, 10)
                        ctx.fill()
            x += w_ + 6
            k += 1
    # the abyss: lights of the avenue far below, cars streaming
    for q in range(60):
        xx = (hn(q) * (W + 200) - cx * z * 0.30 + t * (30 + 120 * hn(q + 3))) % (W + 200) - 100
        yy = H * 0.90 + 60 * hn(q + 4) - cy * z * 0.1
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.35 + 0.5 * hn(q + 6), 0.25, 0.55)
        ctx.rectangle(xx, yy, 16 + 20 * hn(q + 7), 3)
        ctx.fill()
        ctx.restore()


def world2(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 80, cx + W / (2 * z) + 80

    def tower(x0, x1):
        gg = cairo.LinearGradient(0, 0, 0, 900)
        gg.add_color_stop_rgb(0, 0.10, 0.09, 0.18)
        gg.add_color_stop_rgb(1, 0.02, 0.02, 0.05)
        ctx.set_source(gg)
        ctx.rectangle(x0, 0, x1 - x0, 1600)
        ctx.fill()
        for wy in range(40, 1400, 56):
            for wx in range(int(x0) + 20, int(x1) - 20, 46):
                if hn(wx * 7 + wy) > 0.5:
                    ctx.set_source_rgba(1.0, 0.78, 0.45, 0.55)
                    ctx.rectangle(wx, wy, 22, 30)
                    ctx.fill()
        ctx.set_source_rgba(1.0, 0.25, 0.45, 0.95)                                    # a neon roof line
        ctx.set_line_width(4)
        ctx.move_to(x0, 0)
        ctx.line_to(x1, 0)
        ctx.stroke()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.3, 0.5, 0.18)
        ctx.rectangle(x0, -6, x1 - x0, 30)
        ctx.fill()
        ctx.restore()
    tower(-1400.0, 0.0)
    tower(ROPE_L, ROPE_L + 1400.0)
    draw_crowd(ctx, FIGS2, t, cam)
    # the cable: a thin steel line with red beacons at its anchors
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(0.82, 0.84, 0.95, 0.9)
    ctx.set_line_width(3.2)
    ctx.move_to(0, 0)
    for x in range(0, int(ROPE_L) + 1, 8):
        ctx.line_to(x, rope_y(x, t) - 2)
    ctx.stroke()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for bx in (6.0, ROPE_L - 6.0):
        radial(ctx, (bx, -30), 70, (255, 60, 70), 0.5 + 0.4 * math.sin(t * 6))
    ctx.restore()
    for bx in (6.0, ROPE_L - 6.0):
        ctx.set_source_rgb(0.1, 0.08, 0.14)
        ctx.rectangle(bx - 5, -64, 10, 64)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.25, 0.3, 1.0)
        ctx.arc(bx, -70, 6, 0, 2 * math.pi)
        ctx.fill()
    for i in range(40):                                                              # wind streaks across the gap
        ph = (t * (1.2 + hn(i)) + hn(i + 3)) % 1.0
        x = xl + ph * (xr - xl)
        y = -240 + hn(i + 9) * 520
        ctx.set_source_rgba(0.9, 0.85, 1.0, 0.16)
        ctx.set_line_width(1.6)
        ctx.move_to(x, y)
        ctx.line_to(x - 70, y + 6)
        ctx.stroke()


# ===================================================================================================== 3  THE TEMPLE
S3_X0, S3_DX, S3_DY, S3_N = 0.0, 56.0, 38.0, 24
T3_RUN, T3_TOP = 0.8, 8.0
TOP3 = -S3_N * S3_DY
XE3 = S3_X0 + S3_N * S3_DX
LEDGES3 = [(-1100.0, -60.0, -k * 150.0) for k in range(0, 7)]


def ground3(x):
    if x < S3_X0:
        return 0.0
    if x < XE3:
        return -(x - S3_X0) / S3_DX * S3_DY
    return TOP3


def hero3(t):
    def run(tt):
        return flat_gait(-220.0, 0.0, 250.0 * tt / 88.0, 88.0, tt, hip=62.0, lift=30.0, lean=0.30)
    if t < T3_RUN:
        return run(t)
    if t < T3_TOP:
        s = S3_N * (t - T3_RUN) / (T3_TOP - T3_RUN)
        g = stair_pose(S3_X0, 0.0, S3_DX, S3_DY, min(s, S3_N - 0.001), t, hip=54.0, lean=0.26)
        if t < T3_RUN + 0.3:
            return blend_pose(run(T3_RUN), g, smoothstep((t - T3_RUN) / 0.3), planted=False)
        return g
    up = stand_pose(XE3 + 90.0, TOP3, math.radians(-6), "victory", math.sin(t * 7))
    g = flat_gait(XE3 + 40.0, TOP3, 160.0 * (t - T3_TOP) / 80.0, 80.0, t, hip=64.0, lift=14.0, lean=0.14)
    if t < T3_TOP + 0.3:
        end = stair_pose(S3_X0, 0.0, S3_DX, S3_DY, S3_N - 0.001, t, hip=54.0, lean=0.26)
        return blend_pose(end, g, smoothstep((t - T3_TOP) / 0.3), planted=False)
    k = smoothstep((t - (T3_TOP + 0.9)) / 0.5)
    return blend_pose(clamp_reach(g, 78.0), up, k, planted=(k >= 1.0))


FIGS3 = make_rows([(-700.0, XE3 + 700.0, (lambda x, r=r: ground3(x) - 70.0 - r * 64.0), 46.0, 0.92) for r in range(4)])


def sky3(ctx, t, cam):
    cx, cy, z = cam
    sun = smoothstep((t - 1.0) / 8.0)
    g = cairo.LinearGradient(0, 0, 0, H)
    for pos, a, b in ((0.0, (24, 14, 50), (60, 40, 110)), (0.45, (90, 44, 100), (200, 100, 130)), (0.75, (220, 110, 100), (255, 170, 110)), (1.0, (255, 190, 120), (255, 220, 160))):
        g.add_color_stop_rgb(pos, *[lerp(x, y, sun) / 255 for x, y in zip(a, b)])
    ctx.set_source(g)
    ctx.paint()
    sx_, sy_ = W * 0.70 - cx * 0.01, H * (0.52 - 0.05 * sun) - cy * z * 0.01
    radial(ctx, (sx_, sy_), 700, (255, 190, 110), 0.55)
    ctx.set_source_rgba(1.0, 0.96, 0.78, 1.0)
    ctx.arc(sx_, sy_, 120, 0, 2 * math.pi)
    ctx.fill()
    for layer, (par, base, c0) in enumerate(((0.04, 0.60, (120, 60, 110)), (0.10, 0.66, (84, 42, 94)), (0.20, 0.72, (46, 24, 70)))):
        off = cx * z * par
        yb = H * base - cy * z * par * 0.5
        ctx.set_source_rgb(*[v / 255 for v in c0])
        ctx.move_to(-20, H)
        for xx in range(-20, W + 80, 50):
            ctx.line_to(xx, yb - (150 - 30 * layer) * (0.5 + 0.5 * math.sin((xx + off) * 0.004 + layer * 2)) * (0.6 + 0.4 * math.sin((xx + off) * 0.013)))
        ctx.line_to(W + 80, H)
        ctx.close_path()
        ctx.fill()
    # a sea of cloud, lit pink and gold
    for layer in range(3):
        off = cx * z * (0.12 + 0.08 * layer) + t * (6 + 5 * layer)
        yb = H * (0.74 + 0.06 * layer) - cy * z * 0.1
        for i in range(14):
            x = (i * 190 - off) % (W + 400) - 200
            ctx.save()
            ctx.translate(x, yb + 20 * math.sin(t * 0.3 + i))
            ctx.scale(1.0, 0.24)
            gg = cairo.RadialGradient(0, 0, 0, 0, 0, 260)
            gg.add_color_stop_rgba(0, 1.0, 0.82 - 0.1 * layer, 0.80, 0.55)
            gg.add_color_stop_rgba(1, 1.0, 0.7, 0.8, 0.0)
            ctx.set_source(gg)
            ctx.arc(0, 0, 260, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()


def world3(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 80, cx + W / (2 * z) + 80
    # stone terraces rising behind the stairs, full of people
    for r in range(5):
        ctx.set_source_rgb(0.20 + 0.03 * r, 0.12 + 0.02 * r, 0.16 + 0.02 * r)
        ctx.move_to(xl, 1300)
        for x in range(int(xl // 26) * 26, int(xr) + 26, 26):
            ctx.line_to(x, ground3(x) - 6 - r * 64.0)
        ctx.line_to(xr, 1300)
        ctx.close_path()
        ctx.fill()
    draw_crowd(ctx, FIGS3, t, cam)

    def blockt(x0, x1, y0):
        gg = cairo.LinearGradient(0, y0, 0, y0 + 460)
        gg.add_color_stop_rgb(0, 0.78, 0.55, 0.42)
        gg.add_color_stop_rgb(0.25, 0.46, 0.28, 0.28)
        gg.add_color_stop_rgb(1, 0.10, 0.06, 0.10)
        ctx.set_source(gg)
        ctx.rectangle(x0, y0, x1 - x0, 1800)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.88, 0.55, 0.85)
        ctx.set_line_width(3)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y0)
        ctx.stroke()
    blockt(xl - 2000, S3_X0, 0.0)
    for i in range(S3_N):
        x, y = S3_X0 + i * S3_DX, -i * S3_DY
        blockt(x, x + S3_DX + 0.6, y - S3_DY)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(1.0, 0.8, 0.4, 0.55)
        ctx.set_line_width(2.2)
        ctx.move_to(x + 8, y - S3_DY + 12)
        ctx.line_to(x + S3_DX - 8, y - S3_DY + 12)
        ctx.stroke()
        if i % 6 == 3:                                                               # braziers
            for q in range(10):
                ph = (t * 1.5 + hn(q + i)) % 1.0
                ctx.set_source_rgba(1.0, 0.5 + 0.4 * (1 - ph), 0.15, 0.85 * (1 - ph))
                ctx.arc(x + 14 + 4 * math.sin(t * 6 + q), y - S3_DY - 18 - ph * 48, 7 * (1 - ph) + 2, 0, 2 * math.pi)
                ctx.fill()
            radial(ctx, (x + 14, y - S3_DY - 20), 90, (255, 160, 70), 0.42)
        ctx.restore()
    blockt(XE3, xr + 800, TOP3)
    ox = XE3 + 330.0                                                                  # the obelisk with its beam
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    bm = cairo.LinearGradient(0, TOP3 - 1200, 0, TOP3 - 200)
    bm.add_color_stop_rgba(0, 1.0, 0.9, 0.55, 0.0)
    bm.add_color_stop_rgba(1, 1.0, 0.9, 0.55, 0.30)
    ctx.set_source(bm)
    ctx.move_to(ox - 40, TOP3 - 200)
    ctx.line_to(ox + 40, TOP3 - 200)
    ctx.line_to(ox + 220, TOP3 - 1200)
    ctx.line_to(ox - 220, TOP3 - 1200)
    ctx.close_path()
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(0.12, 0.07, 0.12)
    ctx.move_to(ox - 46, TOP3)
    ctx.line_to(ox + 46, TOP3)
    ctx.line_to(ox + 14, TOP3 - 340)
    ctx.line_to(ox, TOP3 - 380)
    ctx.line_to(ox - 14, TOP3 - 340)
    ctx.close_path()
    ctx.fill()
    radial(ctx, (ox, TOP3 - 360), 150, (255, 220, 130), 0.7)


# ===================================================================================================== chapters, camera, frame
def hero_of(ci, t):
    return (hero1, hero2, hero3)[ci](t)


def cam_of(ci, t):
    p = hero_of(ci, t)["pelvis"]
    if ci == 0:
        return (p[0] + 150.0, p[1] - 130.0, 1.5)
    if ci == 1:
        k = smoothstep((t - 7.8) / 1.4)
        return (p[0] + lerp(120.0, 40.0, k), p[1] - lerp(110.0, 60.0, k), lerp(1.55, 1.05, k))
    k = smoothstep((t - 8.2) / 1.8)
    return (p[0] + lerp(150.0, -420.0, k), p[1] - lerp(130.0, 250.0, k), lerp(1.5, 0.80, k))


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    ci = 0 if t < CH[1] else (1 if t < CH[2] else 2)
    tl = t - CH[ci]
    cam = cam_of(ci, tl)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    (sky1, sky2, sky3)[ci](ctx, tl, cam)
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.scale(cam[2], cam[2])
    ctx.translate(-cam[0], -cam[1])
    (world1, world2, world3)[ci](ctx, tl, cam)
    pose = hero_of(ci, tl)
    radial(ctx, (pose["pelvis"][0] + 20, pose["pelvis"][1] - 30), 150, (255, 215, 160), 0.12)
    ea.draw_char(ctx, pose, "A", tl)
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, tl)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    figs = (FIGS1, FIGS2, FIGS3)[ci]
    for (wx, wy, words, k, cheer) in pick_bubbles(figs, t, cam, ci):
        sp = w2s((wx, wy), cam)
        draw_speech(c2, sp[0], sp[1], words, k, cheer)
    n = int(round(doubters(t)))
    a = smoothstep(prog(tl, 0.1, 0.5))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "DOUBTERS", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{n}", 84, 242, 84, RED if n > 300 else CREAM, a, anchor="l", face="mono")
    text(c2, f"{ci + 1}/3", W - 60, 168, 30, SAND, 0.8 * a, anchor="r", face="mono", track=5, stroke=False)
    if ci == 2 and tl > 7.0:                                                          # the old-system ending, over the last scene
        ea3.old_lines(c2, "NOISE FADES.", "RESULTS STAY.", ease_out_cubic(prog(tl, 7.0, 7.5)), ease_out_cubic(prog(tl, 7.4, 7.9)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    dip = min(1.0, tl / 0.12, (CH[ci + 1] - t) / (0.12 if ci < 2 else 0.4))
    return (res * clamp(dip)).astype(np.uint8) if dip < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts11", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts11"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    rep = []
    for name, fn, L in (("stadium", hero1, CH[1] - CH[0]), ("tightrope", hero2, CH[2] - CH[1]), ("temple", hero3, CH[3] - CH[2])):
        prev, slip, st_, jumps, worst, wt = None, 0.0, 0.0, [], 0.0, 0.0
        for f in range(int(L * FPS)):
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
        ts = [float(x) for x in sys.argv[2:]] or [0.4, 3.0, 6.0, 8.6, 10.5, 12.6, 15.2, 17.4, 19.4, 22.0, 24.2, 26.4, 27.6, 28.7]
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
        lst = os.path.join(HERE, "parts11", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
