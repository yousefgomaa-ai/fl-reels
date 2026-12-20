#!/usr/bin/env python3
"""THE WEIGHT (our design of the 'dad carries it alone' idea). Dad holds a stone slab (LIFE) over his head; his little boy wants to help and is gently pushed
aside ("I'VE GOT IT."). RENT lands on top. The boy grows up studying at night, gets his ACCEPTED letter, runs to dad ("I GOT IN!", "GO MAKE ME PROUD.");
TUITION lands. Graduation: the boy on stage, an empty RESERVED DAD chair ("DAD?"). Back in the cellar dad is on his knees under three slabs ("THEN I
UNDERSTOOD."). The boy runs in: "MY TURN, DAD." - the slabs burst away, he takes LIFE on his own hands, dad stands and hugs him ("WE DID IT.").
30 s, 60 fps, 1080x1920, silent.

  python3 ea25.py stills [t ...]  |  python3 ea25.py render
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
OUT_NAME = "weight_60fps.mp4"
QA = "qa25"
PARTS = "parts25"

GOLD = (244, 196, 62)
# scenes
T_S2, T_S3, T_S4, T_S5, T_S6 = 5.6, 8.2, 13.2, 16.8, 21.2
T_RENT, T_TUI = 6.0, 15.9
T_ACC = 12.4
T_BURST = 25.5
SX = 20.0                                                # dad stands here
SLAB_W, SLAB_H = 230.0, 46.0
GROW = [(0.0, 0.55), (8.2, 0.78), (11.8, 0.97), (13.2, 0.97), (16.8, 1.0), (40.0, 1.0)]      # the boy's height: 6, 12, 18, 22


def boy_scale(t):
    return pw_keys(GROW, t)


def scene_of(t):
    if t < T_S3:
        return "cellar"
    if t < T_S4:
        return "room"
    if t < T_S5:
        return "cellar"
    if t < T_S6:
        return "stadium"
    return "cellar"


def head_frame(p):
    lean, pel = p["lean"], p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    fw = (math.cos(lean), math.sin(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    return N, up, fw, head


def shoulder(p):
    return (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)


# ----------------------------------------------------------------------------------------------------------- load on dad
def load_dad(t):
    """0..1.2: how much weight he carries (with a jolt at each impact)"""
    if t < T_RENT:
        L = 0.30
    elif t < T_TUI:
        L = lerp(0.58, 0.58, 1.0)
        L = 0.58 + 0.32 * math.exp(-(t - T_RENT) * 5.0)
    else:
        L = 0.84 + 0.30 * math.exp(-(t - T_TUI) * 5.0)
    if t >= T_S6:
        L = 1.0 + 0.04 * math.sin(t * 9.0)
    if t >= T_BURST:
        L = lerp(1.0, 0.45, smoothstep((t - T_BURST) / 0.5))
    return L


def n_slabs(t):
    if t < T_RENT - FALL_T:
        return 1
    if t < T_TUI - FALL_T:
        return 2
    if t < T_BURST:
        return 3
    return 1


def dad_pose(t):
    """returns pose, expression, slab_bottom_y"""
    F = 0.0
    L = load_dad(t)
    x = SX
    hip = 76.0 - 32.0 * clamp(L, 0.0, 1.1)
    tr = (0.2 + 1.8 * clamp(L - 0.5, 0.0, 1.0)) * math.sin(t * 27.0)
    p = stand_pose(x, F, 0.0, "given", math.sin(t * (4.0 + 6.0 * L)))
    p["pelvis"] = (x + tr, F - hip)
    spread = 12.0 + 22.0 * clamp(L, 0.0, 1.0)
    p["fL"], p["fR"] = (x - spread, F - 3.0), (x + spread, F - 3.0)
    p["lean"] = 0.02 + 0.20 * clamp(L - 0.8, 0.0, 1.0)
    sh = shoulder(p)
    yb = sh[1] - 52.0
    sx = SLAB_X(t)
    p["hN"], p["hF"] = (sx + 26.0, yb), (sx - 26.0, yb)
    p["slump"] = 0.5 * clamp(L - 0.6, 0.0, 1.0)
    ex = "determined"
    if 2.7 < t < 4.4:
        ex = "happy"
    elif t >= T_RENT and t < 7.6:
        ex = "angry"
    elif T_S4 <= t < T_TUI - 0.2:
        ex = "happy"
    elif t >= T_TUI and t < T_S5:
        ex = "angry"
    elif t >= T_S6 and t < 25.4:
        ex = "worried"
    elif t >= 25.4:
        ex = "happy" if t > 26.8 else "determined"
    # S7: the weight moves from dad to the boy, dad rests on a knee, then stands and hugs him
    if t >= 26.1:
        u = smoothstep((t - 26.1) / 0.9)                          # the slab slides over to the boy
        k = smoothstep((t - 26.9) / 0.5)                          # dad lets go and sags
        r = smoothstep((t - 27.6) / 0.8)                          # stands and hugs
        sag = stand_pose(x, F, 0.25, "given", math.sin(t * 5.0))
        sag["pelvis"] = (x - 6.0, F - 44.0)
        sag["fL"], sag["fR"] = (x - 40.0, F - 3.0), (x + 2.0, F - 3.0)
        shs = shoulder(sag)
        sag["hN"], sag["hF"] = (shs[0] + 8.0, shs[1] + 42.0), (shs[0] - 2.0, shs[1] + 44.0)
        hug = stand_pose(x, F, 0.12, "given", math.sin(t * 4.0))
        hug["pelvis"] = (x, F - 74.0)
        shh = shoulder(hug)
        bs = BOY_HUG_SHOULDER()
        hug["hN"], hug["hF"] = (bs[0] + 4.0, bs[1] + 4.0), (bs[0] - 6.0, bs[1] + 8.0)
        if t < 26.9:
            pass
        elif t < 27.6:
            p = blend_pose(p, sag, k, planted=(k > 0.97))
        else:
            p = blend_pose(sag, hug, r, planted=(r > 0.97))
        ex = "happy" if t > 26.9 else ex
    return p, ex, yb


def BOY_HUG_SHOULDER():
    # where the boy's shoulder is while he holds the slab (world coordinates)
    return (SX + 34.0 + 4.0, -122.0)


def SLAB_X(t):
    if t >= 26.1:
        return lerp(SX, SX + 34.0, smoothstep((t - 26.1) / 0.9))
    return SX


# ----------------------------------------------------------------------------------------------------------- the boy
def boy_draw_params(t):
    s = boy_scale(t)
    return s


def wk(x, t, SL=40.0, hip=71.0, lean=0.1, lift=14.0):
    s = (x + 4000.0) / SL - 0.5
    p = flat_gait(-4000.0, 0.0, s, SL, t, hip=hip, lift=lift, lean=lean)
    p["arms"] = "swing"
    return p


def boy_pose(t):
    """returns (pose in LOCAL unscaled coordinates, flip, expression, scale, held) - the figure is drawn scaled about the floor"""
    s = boy_scale(t)
    F = 0.0
    flip = False
    held = None
    ex = "happy"
    sc_x = lambda xw: xw / s                                          # local x from world x
    # ---- scene 1 + 2: the little boy
    if t < T_S3:
        if t < 0.95:
            xw = lerp(-150.0, -34.0, ease_in_out_sine(clamp(t / 0.95)))
            p = wk(sc_x(xw), t, SL=34.0, hip=68.0, lean=0.22, lift=12.0)
            return p, False, "happy", s, None
        if t < 2.9:                                                     # jumps, reaching for the slab
            xw = -34.0
            u = ((t - 0.95) * 2.4) % 1.0
            H_ = 20.0 * math.sin(math.pi * u) if u < 1.0 else 0.0
            p = stand_pose(sc_x(xw), F, 0.04, "jump", math.sin(t * 9.0))
            p["pelvis"] = (sc_x(xw), F - 72.0 - H_)
            p["fL"], p["fR"] = (sc_x(xw) - 8.0, F - 3.0 - 0.8 * H_), (sc_x(xw) + 10.0, F - 3.0 - 0.7 * H_)
            if H_ > 1.0:
                p["plL"] = p["plR"] = False
            ex = "determined"
            return p, False, ex, s, None
        if t < 3.6:                                                     # dad's hip sends him sliding back
            u = smoothstep((t - 2.9) / 0.55)
            xw = lerp(-34.0, -74.0, u)
            p = stand_pose(sc_x(xw), F, lerp(0.04, -0.30, math.sin(math.pi * u)), "swing", 0.0)
            p["swing"] = 0.8 * math.sin(math.pi * u)
            p["fL"], p["fR"] = (sc_x(xw) - 10.0, F - 3.0 - 8.0 * math.sin(math.pi * u)), (sc_x(xw) + 10.0, F - 3.0)
            return p, False, "shocked", s, None
        xw = -74.0
        sad = smoothstep((t - 3.6) / 0.5)
        p = stand_pose(sc_x(xw), F, lerp(-0.05, 0.10, sad), "hang", math.sin(t * 5.0))
        if t < T_S2:
            ex = "sad"
        else:
            ex = "shocked" if t < 7.0 else "determined"
        if t >= T_RENT:
            k = smoothstep((t - T_RENT) / 0.15)
            p["lean"] = -0.2 * k
            xw = -74.0 - 10.0 * math.exp(-(t - T_RENT) * 4.0)
            p = stand_pose(sc_x(xw), F, -0.18, "given", math.sin(t * 5.0))
            sh = shoulder(p)
            p["hN"], p["hF"] = (sh[0] + 14.0, sh[1] - 20.0), (sh[0] + 8.0, sh[1] - 16.0)               # hands to the mouth
            if t > 7.0:
                p["lean"] = 0.05
                p["hN"], p["hF"] = (sh[0] + 8.0, sh[1] + 40.0), (sh[0] + 2.0, sh[1] + 44.0)
        return p, False, ex, s, None
    # ---- scene 3: at the desk (handled in the room scene: pose in local coords with a constant seat height)
    if t < T_S4:
        px = ROOM_BX / s
        seat = 46.0 / s
        p = sit_pose(px, F - seat, (px + 30.0, F - 3.0), (px + 46.0, F - 3.0), 0.0, math.sin(t * 4.0), 8.0)
        p["lean"] = 0.38 + 0.03 * math.sin(t * 11.0)
        hy = -66.0 / s
        wr = 3.0 * math.sin(t * 13.0)
        p["arms"] = "given"
        p["hN"], p["hF"] = (px + 36.0 / s * s + wr, hy), (px + 28.0 + wr * 0.5, hy)
        ex = "determined"
        if t >= 11.9:                                                   # the letter lands: he jumps up
            k = smoothstep((t - 12.15) / 0.3)
            st = stand_pose(px, F, 0.0, "victory", math.sin(t * 8.0))
            p = blend_pose(p, st, k, planted=(k > 0.97))
            ex = "shocked" if t < 12.5 else "happy"
        return p, False, ex, s, ("letter" if t >= 12.3 else None)
    # ---- scene 4: runs to dad with the letter, then runs off
    if t < T_S5:
        if t < 14.1:
            xw = lerp(-150.0, -26.0, ease_in_out_sine(clamp((t - T_S4) / 0.9)))
            p = wk(sc_x(xw), t, SL=46.0, hip=70.0, lean=0.2, lift=14.0)
            sh = shoulder(p)
            p["arms"] = "given"
            p["hN"], p["hF"] = (sh[0] + 30.0, sh[1] - 6.0), (sh[0] + 22.0, sh[1] - 2.0)
            return p, False, "happy", s, "letter"
        if t < 15.2:
            xw = -26.0
            u = ((t - 14.1) * 2.2) % 1.0
            H_ = 16.0 * math.sin(math.pi * u)
            p = stand_pose(sc_x(xw), F, 0.0, "victory", math.sin(t * 9.0))
            p["pelvis"] = (sc_x(xw), F - 76.0 - H_)
            p["fL"], p["fR"] = (sc_x(xw) - 8.0, F - 3.0 - 0.8 * H_), (sc_x(xw) + 10.0, F - 3.0 - 0.7 * H_)
            if H_ > 1.0:
                p["plL"] = p["plR"] = False
            return p, False, "laugh", s, "letter"
        xw = lerp(-26.0, -170.0, ease_in_out_sine(clamp((t - 15.2) / 0.9)))
        p = wk(-sc_x(xw), t, SL=46.0, hip=70.0, lean=0.18, lift=14.0)                          # design coords (x_d = -x)
        return p, True, "happy", s, None
    # ---- scene 5: on the graduation stage
    if t < T_S6:
        xd = STAGE_BX
        p = stand_pose(xd, F, 0.0, "given", math.sin(t * 4.0))
        sh = shoulder(p)
        if t < 19.0:
            wave = math.sin((t - T_S5) * 7.0)
            p["hN"], p["hF"] = (sh[0] + 20.0 + 6.0 * wave, sh[1] - 52.0 + 4.0 * wave), (sh[0] + 6.0, sh[1] + 42.0)
            ex = "laugh" if t < 18.4 else "happy"
            held = "diploma"
        else:
            k = smoothstep((t - 19.0) / 0.5)
            p["hN"] = (lerp(sh[0] + 20.0, sh[0] + 10.0, k), lerp(sh[1] - 52.0, sh[1] + 36.0, k))
            p["hF"] = (sh[0] + 6.0, sh[1] + 42.0)
            p["lean"] = 0.05 * k
            ex = "sad" if t > 19.3 else "happy"
            held = "diploma"
        return p, False, ex, 1.0, held
    # ---- scenes 6 + 7: in the cellar again
    if t < 23.2:
        return None, False, "sad", 1.0, None
    if t < 24.5:
        xw = lerp(-160.0, -34.0, ease_in_out_sine(clamp((t - 23.2) / 1.3)))
        p = wk(xw, t, SL=52.0, hip=70.0, lean=0.30, lift=16.0)
        return p, False, "determined", 1.0, None
    if t < T_BURST:
        xw = -34.0
        p = stand_pose(xw, F, 0.10, "given", math.sin(t * 7.0))
        sh = shoulder(p)
        p["hN"], p["hF"] = (sh[0] + 8.0, sh[1] + 40.0), (sh[0] + 2.0, sh[1] + 44.0)
        k = smoothstep((t - 25.0) / 0.4)                                 # steps up beside dad and raises his hands
        p["hN"] = (lerp(p["hN"][0], SX + 36.0, k), lerp(p["hN"][1], -158.0, k))
        p["hF"] = (lerp(p["hF"][0], SX + 6.0, k), lerp(p["hF"][1], -156.0, k))
        return p, False, ("determined" if t < 25.2 else "angry"), 1.0, None
    # the boy takes the slab
    u = smoothstep((t - 26.1) / 0.9)
    xw = lerp(-34.0, SX + 34.0, smoothstep((t - 25.5) / 0.6))
    p = stand_pose(xw, F, 0.0, "given", math.sin(t * 6.0))
    p["pelvis"] = (xw, F - (74.0 - 6.0 * math.sin(math.pi * clamp((t - 26.1) / 0.9))))
    p["fL"], p["fR"] = (xw - 16.0, F - 3.0), (xw + 16.0, F - 3.0)
    sh = shoulder(p)
    yb = sh[1] - 52.0
    sx = SLAB_X(t)
    p["hN"], p["hF"] = (sx + 22.0, yb), (sx - 22.0, yb)
    return p, False, ("determined" if t < 27.0 else "happy"), 1.0, None


ROOM_BX = 20.0
STAGE_BX = -20.0


# ----------------------------------------------------------------------------------------------------------- drawing of people
def draw_dad(ctx, p, ex, t):
    pp = dict(p)
    pp["skin"] = (198, 198, 208)
    pp["bulk"] = 1.12
    ea.draw_char(ctx, pp, "E", t)
    N, up, fw, head = head_frame(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    face(ctx, p, ex, t, "E")
    ctx.set_source_rgb(0.30, 0.28, 0.28)                                   # moustache
    ctx.set_line_width(2.8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    a, b = P(8.5, -3.2), P(14.0, -2.4)
    ctx.move_to(*a)
    ctx.line_to(*b)
    ctx.stroke()
    if t < 22.0 or t > 26.9:
        # sweat
        for i in range(3):
            u = (t * 1.2 + hn(i) * 3.1 + i / 3.0) % 1.0
            ctx.set_source_rgba(0.55, 0.78, 1.0, 0.9 * (1 - u))
            ctx.arc(head[0] - 14 - 10 * u, head[1] - 10 + 40 * u * u, 2.6, 0, 2 * math.pi)
            ctx.fill()


def mortarboard(ctx, p):
    N, up, fw, head = head_frame(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ctx.set_source_rgb(0.06, 0.10, 0.14)
    ctx.move_to(*P(-17, 12))
    ctx.line_to(*P(2, 18))
    ctx.line_to(*P(19, 12))
    ctx.line_to(*P(0, 8))
    ctx.close_path()
    ctx.fill()
    ctx.rectangle(0, 0, 0, 0)
    ctx.set_source_rgb(0.06, 0.10, 0.14)
    ctx.arc(*P(0, 11), 9.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.set_line_width(1.6)
    ctx.move_to(*P(1, 15))
    ctx.line_to(*P(13, 9))
    ctx.line_to(*P(14, -2))
    ctx.stroke()
    ctx.arc(*P(14, -3.5), 2.2, 0, 2 * math.pi)
    ctx.fill()


def draw_boy(ctx, p, ex, t, s, flip, held, gown=False, who_t=0.0):
    F = 0.0
    ctx.save()
    ctx.translate(0.0, F)
    if flip:
        ctx.scale(-1.0, 1.0)
    ctx.scale(s, s)
    ctx.translate(0.0, -F)
    pp = dict(p)
    if gown:
        pp["skin"] = (30, 90, 112)
    ea.draw_char(ctx, pp, "A", t)
    if gown:
        N, up, fw, head = head_frame(p)
        ea.disc(ctx, head, 14.6, (244, 240, 232), 1.0, 2.3)
    face(ctx, p, ex, t, "A")
    if gown:
        mortarboard(ctx, p)
    if held == "diploma":
        hn_ = p["hN"]
        ctx.save()
        ctx.translate(hn_[0], hn_[1])
        ctx.rotate(-0.5 + 0.2 * math.sin(t * 7.0))
        ctx.set_source_rgb(0.98, 0.96, 0.88)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(7.0)
        ctx.move_to(-16, 0)
        ctx.line_to(16, 0)
        ctx.stroke()
        ctx.set_source_rgb(0.85, 0.15, 0.18)
        ctx.set_line_width(2.4)
        ctx.move_to(0, -4)
        ctx.line_to(0, 4)
        ctx.stroke()
        ctx.restore()
    if held == "letter":
        shp = shoulder(p)
        hn_ = p.get("hN", (shp[0] + 16.0, shp[1] - 54.0))
        hf_ = p.get("hF", (shp[0] + 8.0, shp[1] - 54.0))
        mid = ((hn_[0] + hf_[0]) / 2, (hn_[1] + hf_[1]) / 2)
        ctx.save()
        ctx.translate(mid[0] + 4, mid[1] - 8)
        ctx.rotate(-0.15 + 0.1 * math.sin(t * 9.0))
        ctx.set_source_rgb(0.98, 0.97, 0.92)
        ea.rrect(ctx, -13, -17, 26, 34, 2)
        ctx.fill()
        ctx.set_source_rgb(0.15, 0.55, 0.30)
        ctx.set_line_width(2)
        ctx.rectangle(-9, 2, 18, 6)
        ctx.stroke()
        ctx.set_source_rgba(0.3, 0.3, 0.35, 0.7)
        ctx.set_line_width(1.2)
        for yy in (-10, -6, -2):
            ctx.move_to(-9, yy)
            ctx.line_to(9, yy)
        ctx.stroke()
        ctx.restore()
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- slabs
def slab(ctx, x, yb, label, t, crack=0.0, seed=0, a=1.0, rot=0.0):
    ctx.save()
    ctx.translate(x, yb - SLAB_H / 2)
    ctx.rotate(rot)
    ctx.translate(0, SLAB_H / 2)
    y0 = -SLAB_H
    g = cairo.LinearGradient(0, y0, 0, 0)
    g.add_color_stop_rgba(0, 0.58, 0.55, 0.50, a)
    g.add_color_stop_rgba(1, 0.30, 0.28, 0.27, a)
    ctx.set_source(g)
    ea.rrect(ctx, -SLAB_W / 2, y0, SLAB_W, SLAB_H, 5)
    ctx.fill()
    ctx.set_source_rgba(0.08, 0.07, 0.07, 0.9 * a)
    ctx.set_line_width(2.0)
    ea.rrect(ctx, -SLAB_W / 2, y0, SLAB_W, SLAB_H, 5)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.18 * a)                                # top light edge
    ctx.rectangle(-SLAB_W / 2 + 4, y0 + 2, SLAB_W - 8, 3)
    ctx.fill()
    for i in range(40):                                                   # speckles
        ctx.set_source_rgba(0.1, 0.09, 0.09, 0.25 * a)
        ctx.arc(-SLAB_W / 2 + 6 + (SLAB_W - 12) * hn(seed * 40 + i), y0 + 5 + (SLAB_H - 10) * hn(seed * 40 + i + 99), 0.9 + hn(i + seed) * 1.2, 0, 2 * math.pi)
        ctx.fill()
    if crack > 0.01:
        ctx.set_source_rgba(0.05, 0.04, 0.04, 0.85 * crack * a)
        ctx.set_line_width(1.4)
        for k in range(3):
            cx0 = -SLAB_W / 2 + 40 + 70 * k + 20 * hn(seed + k)
            ctx.move_to(cx0, y0)
            ctx.line_to(cx0 + 6, y0 + SLAB_H * 0.35 * crack)
            ctx.line_to(cx0 - 4, y0 + SLAB_H * 0.7 * crack)
            ctx.stroke()
    ctx.set_source_rgba(0.05, 0.04, 0.04, 0.8 * a)                        # chiselled letters (shadow, then warm light)
    text(ctx, label, 1.2, y0 + SLAB_H * 0.66, 32, (14, 12, 10), 0.85 * a, "c", False, "cond", 5.0)
    text(ctx, label, 0.0, y0 + SLAB_H * 0.62, 32, (255, 214, 120), (0.75 + 0.1 * math.sin(t * 3.0 + seed)) * a, "c", False, "cond", 5.0)
    ctx.set_source_rgba(0.85, 0.7, 0.35, 0.8 * a)                          # rivets
    for sx in (-1, 1):
        ctx.arc(sx * (SLAB_W / 2 - 9), y0 + SLAB_H / 2, 2.2, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


FALL_T, FALL_D = 0.55, 210.0


def slab_fx(ctx, t, yb):
    """warning dust before a slab falls, and the dust ring + debris when it lands"""
    sx = SLAB_X(t)
    for ii, ti in ((1, T_RENT), (2, T_TUI)):
        top = yb - (ii - 1) * (SLAB_H + 4.0) - SLAB_H - 4.0
        u = t - (ti - FALL_T - 0.55)
        if 0.0 <= u < FALL_T + 0.55:                                          # the ceiling rains pebbles and dust
            for k in range(26):
                x = sx - 105.0 + 210.0 * hn(k + ii * 40)
                v = (u * (1.6 + hn(k + 9)) + hn(k + 77)) % 1.0
                ctx.set_source_rgba(0.82, 0.74, 0.60, 0.8 * (1 - v))
                ctx.arc(x, top - 120.0 + 150.0 * v, 1.0 + 1.6 * hn(k + 3), 0, 2 * math.pi)
                ctx.fill()
        w = t - ti
        if 0.0 <= w < 0.9:                                                     # impact: dust ring, chips, flash
            e = 1.0 - w / 0.9
            for k in range(16):
                dirn = -1.0 if k % 2 else 1.0
                r_ = (14.0 + 90.0 * w * (0.5 + hn(k + ii))) * dirn
                ctx.set_source_rgba(0.85, 0.78, 0.65, 0.55 * e)
                ctx.arc(sx + r_ + dirn * SLAB_W / 2 * 0.9, top + SLAB_H + 10.0 - 22.0 * w * hn(k + 5), 4.0 + 9.0 * w, 0, 2 * math.pi)
                ctx.fill()
            for k in range(12):
                ang = -math.pi * (0.1 + 0.8 * hn(k + 31 + ii))
                sp = 110.0 + 160.0 * hn(k + 51)
                ctx.set_source_rgba(0.55, 0.50, 0.45, e)
                ctx.arc(sx + math.cos(ang) * sp * w, top + SLAB_H + math.sin(ang) * sp * w + 380.0 * w * w, 1.8, 0, 2 * math.pi)
                ctx.fill()
            if w < 0.12:
                radial(ctx, (sx, top + SLAB_H), 240.0, (255, 230, 170), 0.55 * (1 - w / 0.12))


def slabs(ctx, t, yb):
    n = n_slabs(t)
    sx = SLAB_X(t)
    labels = ["LIFE", "RENT", "TUITION"]
    gap = 4.0
    wob = 0.6 * math.sin(t * 26.0) * clamp(load_dad(t) - 0.5, 0.0, 1.0)
    if t >= T_BURST:
        n_show = 1
        for i in (1, 2):                                                    # the other two blocks are thrown off
            u = t - T_BURST
            if u < 1.4:
                yb_i = yb - i * (SLAB_H + gap)
                dir_ = 1.0 if i == 1 else -1.0
                x = sx + dir_ * (60.0 * u + 340.0 * u * u * 0.5)
                y = yb_i - 280.0 * u + 700.0 * u * u * 0.6
                slab(ctx, x, y, labels[i], t, 0.9, i, a=clamp(1.0 - (u - 0.8) / 0.6), rot=dir_ * 3.5 * u)
    else:
        n_show = n
    for i in range(n_show):
        y_i = yb - i * (SLAB_H + gap) + wob * (i + 1)
        if i == 1 and t < T_RENT - FALL_T:
            continue
        for ii, ti in ((1, T_RENT), (2, T_TUI)):
            if i == ii and ti - FALL_T <= t < ti:
                u = (t - (ti - FALL_T)) / FALL_T
                y_i = y_i - FALL_D * (1.0 - u * u)
                for k in range(5):                                           # motion streaks above the falling slab
                    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.16 * (1 - k / 5.0) * u)
                    ctx.rectangle(sx - SLAB_W / 2 + 14 + 42 * k, y_i - SLAB_H - 60 * u * (1 + k * 0.2), 5, 60 * u * (1 + k * 0.2))
                    ctx.fill()
        crack = clamp((load_dad(t) - 0.5) * 1.4) if i == 0 else 0.0
        slab(ctx, sx, y_i, labels[i], t, crack, i)
    # dust under the strain
    if n_show >= 1:
        for k in range(10):
            u = (t * 0.9 + hn(k * 3)) % 1.0
            ctx.set_source_rgba(0.85, 0.78, 0.65, 0.5 * (1 - u) * clamp(load_dad(t) - 0.3, 0.0, 1.0))
            ctx.arc(sx - 100.0 + 200.0 * hn(k + 7), yb + 8.0 + 60.0 * u, 1.2 + 1.2 * hn(k), 0, 2 * math.pi)
            ctx.fill()


# ----------------------------------------------------------------------------------------------------------- backgrounds
def cellar(ctx, t):
    # wall
    g = cairo.LinearGradient(0, -520, 0, 40)
    g.add_color_stop_rgb(0, 0.04, 0.06, 0.09)
    g.add_color_stop_rgb(1, 0.15, 0.17, 0.17)
    ctx.set_source(g)
    ctx.rectangle(-600, -700, 1200, 800)
    ctx.fill()
    # stone blocks
    for r in range(18):
        y = -520.0 + r * 32.0
        off = 0.0 if r % 2 == 0 else 46.0
        x = -600.0 + off
        k = 0
        while x < 600.0:
            w_ = 70.0 + 36.0 * hn(r * 31 + k)
            shade = 0.85 + 0.30 * hn(r * 17 + k + 5)
            ctx.set_source_rgba(0.20 * shade, 0.21 * shade, 0.21 * shade, 0.75)
            ctx.rectangle(x + 1.5, y + 1.5, w_ - 3.0, 29.0)
            ctx.fill()
            x += w_
            k += 1
    # the arched window at the back (sunrise comes through it in the last scene)
    sun = smoothstep((t - 25.4) / 2.6) if t > 25.0 else 0.0
    ctx.save()
    ctx.translate(150.0, 0.0)
    ctx.move_to(-46, 0)
    ctx.line_to(-46, -190)
    ctx.arc(0, -190, 46, math.pi, 2 * math.pi)
    ctx.line_to(46, 0)
    ctx.close_path()
    sg = cairo.LinearGradient(0, -240, 0, 0)
    sg.add_color_stop_rgb(0, lerp(0.05, 1.0, sun), lerp(0.08, 0.80, sun), lerp(0.14, 0.50, sun))
    sg.add_color_stop_rgb(1, lerp(0.08, 1.0, sun), lerp(0.10, 0.60, sun), lerp(0.16, 0.30, sun))
    ctx.set_source(sg)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.30, 0.26, 0.22, 1.0)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.restore()
    if sun > 0.01:
        radial(ctx, (150.0, -110.0), 520.0, (255, 200, 110), 0.55 * sun)
        ctx.set_source_rgba(1.0, 0.85, 0.5, 0.16 * sun)                    # a shaft of light across the floor
        ctx.move_to(110, -100)
        ctx.line_to(190, -100)
        ctx.line_to(-90, 0)
        ctx.line_to(-170, 0)
        ctx.close_path()
        ctx.fill()
    # lanterns
    for lx, ph in ((-110.0, 0.0), (170.0, 1.7)):
        fl = 0.85 + 0.15 * math.sin(t * 9.0 + ph) * math.sin(t * 5.3 + ph)
        ctx.set_source_rgba(0.2, 0.15, 0.1, 1.0)
        ctx.set_line_width(2)
        ctx.move_to(lx, -420)
        ctx.line_to(lx, -330)
        ctx.stroke()
        ctx.set_source_rgb(0.30, 0.22, 0.12)
        ea.rrect(ctx, lx - 11, -332, 22, 30, 4)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.78, 0.35, 0.95)
        ea.rrect(ctx, lx - 8, -329, 16, 24, 3)
        ctx.fill()
        radial(ctx, (lx, -318), 260.0, (255, 170, 70), 0.30 * fl * (1.0 - 0.5 * sun))
    # floor
    ctx.set_source_rgb(0.10, 0.09, 0.09)
    ctx.rectangle(-600, 0, 1200, 400)
    ctx.fill()
    ctx.set_source_rgba(0.5, 0.42, 0.32, 0.25)
    ctx.set_line_width(1.5)
    for i in range(-12, 13):
        ctx.move_to(i * 60.0, 0)
        ctx.line_to(i * 150.0, 220.0)
        ctx.stroke()
    ctx.move_to(-600, 6)
    ctx.line_to(600, 6)
    ctx.stroke()
    radial(ctx, (SX, -4.0), 190.0, (255, 190, 100), 0.18)
    # dust motes
    for i in range(36):
        u = (t * (0.03 + 0.04 * hn(i)) + hn(i + 50)) % 1.0
        ctx.set_source_rgba(1.0, 0.85, 0.55, 0.40 * (1.0 - u))
        ctx.arc(-200.0 + 400.0 * hn(i + 20) + 8.0 * math.sin(t + i), -300.0 + 300.0 * u, 0.7 + hn(i + 70), 0, 2 * math.pi)
        ctx.fill()


def room(ctx, t):
    # wall paper
    ctx.set_source_rgb(0.10, 0.20, 0.24)
    ctx.rectangle(-600, -700, 1200, 800)
    ctx.fill()
    for i in range(-20, 20):
        ctx.set_source_rgba(1, 1, 1, 0.04)
        ctx.rectangle(i * 40.0, -700, 18.0, 800)
        ctx.fill()
    # window: the nights and mornings go by
    cyc = 0.5 + 0.5 * math.sin((t - T_S3) * 3.6 - 1.2)
    ctx.save()
    ctx.translate(-70.0, -190.0)
    wg = cairo.LinearGradient(0, -60, 0, 60)
    wg.add_color_stop_rgb(0, lerp(0.04, 0.45, cyc), lerp(0.06, 0.60, cyc), lerp(0.16, 0.90, cyc))
    wg.add_color_stop_rgb(1, lerp(0.08, 1.0, cyc), lerp(0.10, 0.70, cyc), lerp(0.22, 0.45, cyc))
    ctx.set_source(wg)
    ctx.rectangle(-50, -60, 100, 120)
    ctx.fill()
    ctx.set_source_rgba(0.9, 0.85, 0.7, 1.0)
    ctx.set_line_width(5)
    ctx.rectangle(-50, -60, 100, 120)
    ctx.stroke()
    ctx.move_to(0, -60)
    ctx.line_to(0, 60)
    ctx.move_to(-50, 0)
    ctx.line_to(50, 0)
    ctx.stroke()
    ctx.restore()
    # the clock, hands racing
    ctx.save()
    ctx.translate(60.0, -250.0)
    ctx.set_source_rgb(0.95, 0.93, 0.86)
    ctx.arc(0, 0, 30, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.15, 0.12, 0.10)
    ctx.set_line_width(3)
    ctx.arc(0, 0, 30, 0, 2 * math.pi)
    ctx.stroke()
    for h_, spd, L in ((1, 14.0, 24.0), (2, 1.2, 15.0)):
        a_ = (t - T_S3) * spd
        ctx.set_line_width(3.0 if h_ == 2 else 2.0)
        ctx.move_to(0, 0)
        ctx.line_to(L * math.sin(a_), -L * math.cos(a_))
        ctx.stroke()
    ctx.restore()
    # floor + desk
    ctx.set_source_rgb(0.20, 0.13, 0.09)
    ctx.rectangle(-600, 0, 1200, 400)
    ctx.fill()
    ctx.set_source_rgb(0.45, 0.29, 0.16)
    ea.rrect(ctx, -10, -66, 170, 9, 3)
    ctx.fill()
    ctx.rectangle(-2, -58, 8, 58)
    ctx.fill()
    ctx.rectangle(146, -58, 8, 58)
    ctx.fill()
    # chair
    ctx.set_source_rgb(0.12, 0.09, 0.08)
    ctx.rectangle(ROOM_BX - 36, -46, 8, 46)
    ctx.fill()
    ea.rrect(ctx, ROOM_BX - 40, -50, 44, 7, 3)
    ctx.fill()
    ctx.rectangle(ROOM_BX - 40, -120, 6, 70)
    ctx.fill()
    # the lamp and its cone
    lamp = 0.9 + 0.1 * math.sin(t * 17.0)
    ctx.set_source_rgb(0.15, 0.15, 0.18)
    ctx.set_line_width(4)
    ctx.move_to(110, -66)
    ctx.line_to(116, -112)
    ctx.line_to(86, -128)
    ctx.stroke()
    ctx.move_to(70, -124)
    ctx.line_to(100, -134)
    ctx.line_to(92, -118)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.85, 0.5, 0.16 * lamp)
    ctx.move_to(78, -120)
    ctx.line_to(96, -118)
    ctx.line_to(140, -62)
    ctx.line_to(20, -62)
    ctx.close_path()
    ctx.fill()
    radial(ctx, (80, -100), 220.0, (255, 200, 120), 0.35 * lamp)
    # the books pile up
    nb = int(clamp((t - 8.5) / 3.3) * 7.5)
    cols = ((0.75, 0.25, 0.22), (0.2, 0.45, 0.6), (0.85, 0.65, 0.2), (0.3, 0.55, 0.35), (0.55, 0.3, 0.55), (0.85, 0.4, 0.2), (0.25, 0.3, 0.6), (0.7, 0.7, 0.75))
    y = -66.0
    for i in range(nb):
        c = cols[i % len(cols)]
        ctx.set_source_rgb(*c)
        ctx.rectangle(124 - 3 * (i % 2), y - 9, 38, 9)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.rectangle(124 - 3 * (i % 2) + 4, y - 6, 30, 1.6)
        ctx.fill()
        y -= 9.4
    # the letter arrives
    if t >= 11.7:
        u = clamp((t - 11.7) / 0.35)
        ctx.save()
        ctx.translate(lerp(40.0, 52.0, u), lerp(-300.0, -70.0, u * u))
        ctx.rotate(0.4 * (1.0 - u))
        ctx.set_source_rgb(0.98, 0.96, 0.90)
        ea.rrect(ctx, -16, -10, 32, 20, 2)
        ctx.fill()
        ctx.set_source_rgb(0.7, 0.6, 0.4)
        ctx.move_to(-16, -10)
        ctx.line_to(0, 3)
        ctx.line_to(16, -10)
        ctx.stroke()
        ctx.restore()


def stadium(ctx, t):
    g = cairo.LinearGradient(0, -520, 0, 0)
    g.add_color_stop_rgb(0, 0.36, 0.62, 0.92)
    g.add_color_stop_rgb(1, 1.0, 0.86, 0.62)
    ctx.set_source(g)
    ctx.rectangle(-600, -700, 1200, 800)
    ctx.fill()
    radial(ctx, (-160.0, -230.0), 420.0, (255, 235, 170), 0.45)
    # the stands: rows of silhouettes cheering
    for r in range(6):
        y = -70.0 - r * 42.0
        shade = 0.10 + 0.04 * r
        ctx.set_source_rgb(0.10 + 0.06 * r, 0.12 + 0.05 * r, 0.22 + 0.04 * r)
        ctx.rectangle(-600, y, 1200, 44)
        ctx.fill()
        x = -330.0 + 9.0 * (r % 2)
        for i in range(48):
            xx = x + i * 16.0
            ph = hn(r * 60 + i) * 6.28
            bob = 3.0 * abs(math.sin(t * 5.0 + ph))
            ctx.set_source_rgb(0.05 + 0.02 * r, 0.06 + 0.02 * r, 0.12 + 0.02 * r)
            ctx.arc(xx, y - 10 - bob, 5.0, 0, 2 * math.pi)
            ctx.fill()
            ctx.rectangle(xx - 5, y - 6 - bob, 10, 14)
            ctx.fill()
            ctx.set_line_width(2.4)
            ctx.set_source_rgb(0.05 + 0.02 * r, 0.06 + 0.02 * r, 0.12 + 0.02 * r)
            ctx.move_to(xx + 4, y - 4 - bob)
            ctx.line_to(xx + 7 + 2 * math.sin(t * 6 + ph), y - 20 - bob - 4 * abs(math.sin(t * 6 + ph)))
            ctx.stroke()
    # bunting
    ctx.set_source_rgba(0.1, 0.1, 0.12, 0.8)
    ctx.set_line_width(2)
    ctx.move_to(-300, -300)
    ctx.curve_to(-100, -250, 100, -250, 300, -300)
    ctx.stroke()
    for i in range(14):
        u = i / 13.0
        x = lerp(-290.0, 290.0, u)
        y = -300 + 50 * math.sin(math.pi * u) * 0.9 + 0.0
        ctx.set_source_rgb(*[(0.9, 0.3, 0.25), (0.95, 0.75, 0.2), (0.2, 0.55, 0.6)][i % 3])
        ctx.move_to(x - 8, y)
        ctx.line_to(x + 8, y)
        ctx.line_to(x, y + 18)
        ctx.close_path()
        ctx.fill()
    # the stage
    ctx.set_source_rgb(0.38, 0.27, 0.18)
    ctx.rectangle(-600, -2, 1200, 120)
    ctx.fill()
    ctx.set_source_rgb(0.85, 0.68, 0.3)
    ctx.rectangle(-600, -2, 1200, 4)
    ctx.fill()
    ctx.set_source_rgb(0.7, 0.14, 0.18)
    ctx.rectangle(-120, -1, 200, 5)
    ctx.fill()
    ea_rrect = ea.rrect
    ctx.set_source_rgb(0.92, 0.80, 0.45)                                    # the banner
    ea_rrect(ctx, -110, -340, 220, 30, 6)
    ctx.fill()
    text(ctx, "GRADUATION", 0, -319, 20, (60, 40, 10), 1.0, "c", False, "cond", 5.0)
    # the empty chair with the placard
    cx = 98.0
    ctx.set_source_rgb(0.40, 0.14, 0.14)
    ea_rrect(ctx, cx - 18, -46, 36, 9, 3)
    ctx.fill()
    ctx.rectangle(cx - 16, -37, 4, 37)
    ctx.fill()
    ctx.rectangle(cx + 12, -37, 4, 37)
    ctx.fill()
    ctx.rectangle(cx - 17, -88, 5, 44)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.95, 0.85)
    ea_rrect(ctx, cx - 28, -104, 56, 36, 4)
    ctx.fill()
    ctx.set_source_rgb(0.7, 0.14, 0.18)
    ctx.set_line_width(1.6)
    ea_rrect(ctx, cx - 25, -101, 50, 30, 3)
    ctx.stroke()
    text(ctx, "RESERVED", cx, -90, 7, (150, 40, 40), 1.0, "c", False, "mono", 0.8)
    text(ctx, "DAD", cx, -76, 17, (50, 30, 20), 1.0, "c", False, "cond", 2.0)
    # confetti
    for i in range(60):
        u = (t * (0.16 + 0.1 * hn(i)) + hn(i + 7)) % 1.0
        x = -250.0 + 500.0 * hn(i + 3) + 14.0 * math.sin(t * 2 + i)
        y = -400.0 + 400.0 * u
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(t * 3.0 + i)
        ctx.set_source_rgba(*[(0.95, 0.3, 0.25), (0.95, 0.78, 0.2), (0.25, 0.7, 0.75), (0.95, 0.95, 0.95)][i % 4], 0.9)
        ctx.rectangle(-2.4, -1.4, 4.8, 2.8)
        ctx.fill()
        ctx.restore()


# ----------------------------------------------------------------------------------------------------------- camera
def cam_of(t):
    if t < T_S3:
        return (6.0, -150.0, 3.45)
    if t < T_S4:
        k = ease_in_out_sine(prog(t, T_S3, T_S4))
        return (lerp(60.0, 50.0, k), -150.0, lerp(3.5, 4.0, k))
    if t < T_S5:
        return (6.0, -150.0, 3.45)
    if t < T_S6:
        k = ease_in_out_sine(prog(t, 19.4, T_S6))
        return (lerp(10.0, 70.0, k), lerp(-135.0, -95.0, k), lerp(3.3, 5.4, k))
    if t < 23.4:
        k = ease_in_out_sine(prog(t, T_S6, 23.4))
        return (lerp(12.0, 14.0, k), lerp(-150.0, -140.0, k), lerp(3.45, 3.9, k))
    k = ease_in_out_sine(prog(t, 24.0, 26.8))
    return (lerp(14.0, 26.0, k), lerp(-140.0, -165.0, k), lerp(3.9, 3.4, k))


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((T_RENT, 9.0), (T_TUI, 11.0), (T_BURST, 12.0), (T_ACC + 0.25, 10.0)):
        if t >= tt and t - tt < 0.9:
            e = amp * math.exp(-(t - tt) * 8.0)
            sx += e * math.sin((t - tt) * 47.0)
            sy += e * math.cos((t - tt) * 39.0)
    if T_S6 <= t < T_BURST:
        sy += 1.2 * math.sin(t * 40.0)
    return sx, sy


CUTS = [T_S2 * 0 + T_S3, T_S4, T_S5, T_S6]


def dip(t):
    d = 1.0
    for tc in CUTS:
        if abs(t - tc) < 0.05:
            d = min(d, 0.3 + 0.7 * abs(t - tc) / 0.05)
    return d


# ----------------------------------------------------------------------------------------------------------- captions + growth chart
CAPS = [("LET ME HELP!", 0.95, 2.7, "boy"), ("I'VE GOT IT.", 2.8, 4.7, "dad"), ("I GOT IN!", 13.5, 14.6, "boy"), ("GO MAKE ME PROUD.", 14.6, 16.0, "dad"),
        ("DAD?", 19.4, 21.0, "boy"), ("THEN I UNDERSTOOD.", 21.5, 23.8, "boy"), ("MY TURN, DAD.", 24.5, 26.0, "boy"), ("WE DID IT.", 27.6, 29.6, "boy")]


def captions(c2, t):
    for s_, t0, t1, who in CAPS:
        a = smoothstep((t - t0) / 0.18) * (1.0 - smoothstep((t - t1 + 0.2) / 0.2))
        if a > 0.01:
            colr = GOLD if who == "boy" else CREAM
            w = text_w(c2, s_, 62, "cond", 3.0) + 60
            c2.set_source_rgba(0.02, 0.02, 0.03, 0.55 * a)
            ea.rrect(c2, W / 2 - w / 2, 1640, w, 96, 48)
            c2.fill()
            text(c2, s_, W / 2, 1708, 62, colr, a, "c", False, "cond", 3.0)


def growth_chart(c2, t):
    """a pencil-marked doorframe on the left edge: the boy's height at 6, 12, 18 and 22"""
    base, top = 1500.0, 360.0
    x = 62.0
    c2.set_source_rgba(0.40, 0.26, 0.14, 0.92)
    ea.rrect(c2, x - 16, top - 30, 34, base - top + 60, 6)
    c2.fill()
    c2.set_source_rgba(0.1, 0.06, 0.03, 0.8)
    c2.set_line_width(2)
    ea.rrect(c2, x - 16, top - 30, 34, base - top + 60, 6)
    c2.stroke()
    c2.set_source_rgba(0.95, 0.85, 0.65, 0.55)
    c2.set_line_width(1.6)
    for i in range(0, 26):
        yy = base - i * (base - top) / 25.0
        c2.move_to(x - 16, yy)
        c2.line_to(x - 16 + (14 if i % 5 == 0 else 8), yy)
    c2.stroke()
    marks = [(6, 0.55, 0.0), (12, 0.78, T_S3), (18, 0.97, 11.8), (22, 1.0, T_S5)]
    for age, h, t0 in marks:
        if t < t0:
            continue
        y = base - h * (base - top)
        cur = (age == 6 and t < T_S3) or (age == 12 and T_S3 <= t < 11.8) or (age == 18 and 11.8 <= t < T_S5) or (age == 22 and t >= T_S5)
        a = smoothstep((t - t0) / 0.3)
        colr = (1.0, 0.82, 0.30) if cur else (0.96, 0.92, 0.82)
        c2.set_source_rgba(colr[0], colr[1], colr[2], a * (1.0 if cur else 0.75))
        c2.set_line_width(5 if cur else 3)
        c2.move_to(x - 16, y)
        c2.line_to(x + 18, y)
        c2.stroke()
        text(c2, str(age), x + 28, y + 11, 34, (255, 210, 90) if cur else (240, 232, 214), a * (1.0 if cur else 0.8), "l", False, "cond")


def accepted_card(c2, t):
    if not (T_ACC <= t < T_S4):
        return
    a = smoothstep((t - T_ACC) / 0.18)
    sc = lerp(0.82, 1.0, ease_out_cubic(prog(t, T_ACC, T_ACC + 0.3)))
    c2.save()
    c2.translate(W / 2, 800)
    c2.scale(sc, sc)
    c2.set_source_rgba(0, 0, 0, 0.45 * a)
    ea.rrect(c2, -330 + 14, -420 + 18, 660, 840, 14)
    c2.fill()
    c2.set_source_rgba(0.98, 0.96, 0.90, a)
    ea.rrect(c2, -330, -420, 660, 840, 14)
    c2.fill()
    c2.set_source_rgba(0.78, 0.65, 0.35, a)
    c2.set_line_width(5)
    ea.rrect(c2, -308, -398, 616, 796, 8)
    c2.stroke()
    text(c2, "UNIVERSITY", 0, -290, 72, (60, 45, 25), a, "c", False, "serif")
    c2.set_source_rgba(0.55, 0.45, 0.30, a)                                     # a little building
    c2.rectangle(-70, -250, 140, 10)
    c2.fill()
    for i in range(5):
        c2.rectangle(-60 + i * 26, -240, 12, 50)
        c2.fill()
    c2.rectangle(-76, -190, 152, 10)
    c2.fill()
    c2.set_source_rgba(0.35, 0.35, 0.40, 0.6 * a)
    for yy in (-120, -80, -40, 0):
        c2.rectangle(-230, yy, 460 - (60 if yy == 0 else 0), 10)
        c2.fill()
    u = clamp((t - (T_ACC + 0.22)) / 0.16)
    if u > 0:
        k = 1.0 + 0.8 * (1 - u)
        c2.save()
        c2.translate(0, 220)
        c2.rotate(-0.16)
        c2.scale(k, k)
        c2.set_source_rgba(0.10, 0.55, 0.28, u)
        c2.set_line_width(12)
        ea.rrect(c2, -250, -66, 500, 132, 10)
        c2.stroke()
        text(c2, "ACCEPTED", 0, 34, 112, (22, 140, 70), u, "c", False, "cond", 4.0)
        c2.restore()
    c2.restore()


# ----------------------------------------------------------------------------------------------------------- the frame
def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, z = cam_of(t)
    sx, sy = shake(t)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    sc = scene_of(t)
    if sc == "cellar":
        cellar(ctx, t)
        pd, exd, yb = dad_pose(t)
        draw_dad(ctx, pd, exd, t)
        slabs(ctx, t, yb)
        slab_fx(ctx, t, yb)
        pb, flip, exb, sb, held = boy_pose(t) if (t < T_S3 or T_S4 <= t < T_S5 or t >= 23.2) else (None, False, "", 1.0, None)
        if pb is not None:
            draw_boy(ctx, pb, exb, t, sb, flip, held, gown=(t >= T_S6))
        if t >= T_BURST and t < T_BURST + 0.5:
            u = (t - T_BURST) / 0.5
            radial(ctx, (SX, yb - 40.0), 320.0, (255, 220, 130), 0.8 * (1 - u))
            for k in range(22):
                ang = -math.pi * hn(k + 11)
                r_ = 190.0 * u * (0.4 + hn(k))
                ctx.set_source_rgba(1.0, 0.85, 0.35, 1.0 - u)
                ctx.arc(SX + math.cos(ang) * r_, yb - 40.0 + math.sin(ang) * r_, 2.2, 0, 2 * math.pi)
                ctx.fill()
    elif sc == "room":
        room(ctx, t)
        pb, flip, exb, sb, held = boy_pose(t)
        ctx.save()
        draw_boy(ctx, pb, exb, t, sb, flip, held)
        ctx.restore()
    else:
        stadium(ctx, t)
        pb, flip, exb, sb, held = boy_pose(t)
        draw_boy(ctx, pb, exb, t, sb, flip, held, gown=True)
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.30, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    growth_chart(c2, t)
    accepted_card(c2, t)
    captions(c2, t)
    if t > 28.3:
        k1 = ease_out_cubic(prog(t, 28.3, 28.9))
        k2 = ease_out_cubic(prog(t, 28.9, 29.5))
        old_lines(c2, "HE NEVER ASKED FOR HELP.", "HE JUST CARRIED IT.", k1, k2)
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
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 1.6, 3.2, 4.8, 6.2, 7.4, 9.0, 11.0, 12.6, 14.0, 15.0, 16.2, 18.0, 20.0, 22.0, 24.2, 25.6, 27.0, 28.6, 29.8]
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
