#!/usr/bin/env python3
"""WHO DOES THE WORK? - a cut-away tower: HIM cranks the money machine on the ground floor, BOSS (middle) skims it and tosses HIM one coin, CEO (top) swims in
the rest. Four moments: the money, the trophy (BOSS takes the credit), the blame (YOUR PROBLEM. passed down the chain), the twist (HIM pulls the crank handle out
and walks away; the lights go out floor by floor). 28 s, 60 fps, 1080x1920, silent.

  python3 ea22.py stills [t ...]  |  python3 ea22.py render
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
from ea4 import flat_gait, blend_pose, pw_keys, sit_pose
from ea19 import bubble
from ea20 import face

DUR = 28.0
NF = int(DUR * FPS)
OUT_NAME = "tower_60fps.mp4"
QA = "qa22"
PARTS = "parts22"

FY = {1: 1700.0, 2: 1260.0, 3: 820.0}
RH = 410.0
X_IN0, X_IN1 = 100.0, 980.0
HATCH = (620.0, 660.0)
HX = 381.0                                              # HIM at the crank
AX, AY = 430.0, FY[1] - 128.0                           # crank axle
BX = 500.0                                              # BOSS at his desk
TABLE_X = 585.0
SACK_X = 790.0
MOUND_X = 420.0
CAB_X = 165.0
DOOR_X = 985.0
GOLD = (244, 196, 62)

ON = [(0.0, 6.0), (7.6, 14.2), (16.4, 20.6)]            # the crank turns
T_DING, T_LAUNCH, T_TABLE = 6.0, 7.4, 8.75
T_TOSS = 3.0
T_STAMP, T_TROPHY_FALL, T_BREAK = 15.85, 15.95, 16.55
T_QUIT = 21.0
T_MED = 12.9
T_END_TXT = 25.5


def on(t):
    return any(a <= t < b for a, b in ON)


def crank_time(t):
    return sum(max(0.0, min(t, b) - a) for a, b in ON)


def THETA(t):
    return 2 * math.pi * 1.5 * crank_time(t)


# ----------------------------------------------------------------------------------------------------------- the money path
SPD = 700.0
PATH_BASE = [(560.0, FY[1] - 150.0), (940.0, FY[1] - 150.0), (940.0, FY[2] - 190.0)]
PATH_B = PATH_BASE + [(SACK_X, FY[2] - 190.0), (SACK_X, FY[2] - 112.0)]
PATH_C = PATH_BASE + [(940.0, FY[3] - 190.0), (MOUND_X + 20.0, FY[3] - 190.0), (MOUND_X + 20.0, FY[3] - 130.0)]
PATH_T = [(495.0, FY[1] - 250.0), (560.0, FY[1] - 150.0), (940.0, FY[1] - 150.0), (940.0, FY[2] - 190.0), (TABLE_X, FY[2] - 190.0), (TABLE_X, FY[2] - 96.0)]


def plen(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path[:-1], path[1:]))


def pos_at(path, u):
    for a, b in zip(path[:-1], path[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if u <= d:
            k = u / d if d else 0.0
            return (lerp(a[0], b[0], k), lerp(a[1], b[1], k))
        u -= d
    return path[-1]


COINS = []
_k = 0
_s = 0.35
while _s < 20.6:
    if on(_s):
        dest = "B" if hn(_k * 7 + 3) < 0.28 else "C"
        L = plen(PATH_B if dest == "B" else PATH_C)
        COINS.append((_s, dest, L, _s + L / SPD))
        _k += 1
    _s += 0.28


def n_arrived(t, dest):
    return sum(1 for s, d, L, ta in COINS if d == dest and ta <= t)


# ----------------------------------------------------------------------------------------------------------- elevator
def cab_floor(t):
    if t < 10.9:
        return FY[2]
    if t < 11.7:
        return lerp(FY[2], FY[3], ease_in_out_sine(prog(t, 10.9, 11.7)))
    if t < 22.2:
        return FY[3]
    stall = lerp(FY[3], FY[2], 0.42)
    if t < 22.9:
        return lerp(FY[3], stall, ease_in_out_sine(prog(t, 22.2, 22.9)))
    return stall + 3.0 * math.sin((t - 22.9) * 9.0) * math.exp(-(t - 22.9) * 1.5)


def power(f, t):
    t0 = {1: 21.6, 2: 22.0, 3: 22.4}[f]
    return 1.0 - smoothstep((t - t0) / 0.4)


# ----------------------------------------------------------------------------------------------------------- poses
def wk(x, t, y, SL=62.0, hip=71.0, lean=0.10, lift=14.0):
    s = (x + 4000.0) / SL - 0.5
    p = flat_gait(-4000.0, y, s, SL, t, hip=hip, lift=lift, lean=lean)
    p["arms"] = "swing"
    return p


def hands_behind_head(p):
    lean = p["lean"]
    pel = p["pelvis"]
    head = (pel[0] + math.sin(lean) * 76, pel[1] - math.cos(lean) * 76)
    fw = (math.cos(lean), math.sin(lean))
    bh = (head[0] - fw[0] * 12.0 + 4.0, head[1] - fw[1] * 12.0 + 10.0)
    p["arms"] = "given"
    p["hN"], p["hF"] = (bh[0] + 5.0, bh[1] + 3.0), bh
    return p


def shoulder(p):
    return (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)


def crank_pose(t, sad=0.0):
    th = THETA(t)
    kA = (AX + 22.0 * math.cos(th), AY + 22.0 * math.sin(th))
    kB = (AX - 22.0 * math.cos(th), AY - 22.0 * math.sin(th))
    p = stand_pose(HX, FY[1], 0.28 + 0.05 * math.sin(th) + 0.12 * sad, "given", math.sin(t * 12.0))
    p["pelvis"] = (HX, FY[1] - 71.0 + 3.0 * math.sin(2 * th))
    p["fL"], p["fR"] = (HX - 12.0, FY[1] - 3.0), (HX + 12.0, FY[1] - 3.0)
    p["hN"], p["hF"] = kA, kB
    p["slump"] = 0.12
    return p


def kneel_pose(x, y, t, slump=0.7):
    return sit_pose(x, y - 42.0, (x - 30.0, y - 3.0), (x + 2.0, y - 3.0), slump, math.sin(t * 7), 0.0)


CRATE_T0 = 14.2
CRATE_X0 = 230.0
CRATE_TRIP = 14.75
CRATE_REST = (292.0, FY[1] - 22.0)


def him_x_walk(t):
    return CRATE_X0 + (t - CRATE_T0) * 200.0


def him_pose(t):
    """returns (pose, expression, held)"""
    F = FY[1]
    if t < 6.0 - 0.15:
        return crank_pose(t, 0.0), ("determined" if t > 1.0 else "worried"), None
    if t < T_LAUNCH + 0.25:
        k = smoothstep((t - 5.85) / 0.2)
        ch = stand_pose(HX, F, 0.0, "victory", math.sin(t * 9.0))
        ch["pelvis"] = (HX, F - 71.0 - 7.0 * abs(math.sin((t - 6.0) * 7.0)) * smoothstep((t - 6.0) / 0.2))
        return blend_pose(crank_pose(t), ch, k, planted=(k > 0.97)), "happy", None
    if t < CRATE_T0:
        k = smoothstep((t - (T_LAUNCH + 0.25)) / 0.35)
        sad = smoothstep((t - 11.9) / 1.0)
        ch = stand_pose(HX, F, 0.0, "victory", math.sin(t * 9.0))
        return blend_pose(ch, crank_pose(t, sad), k, planted=(k > 0.97)), ("sad" if sad > 0.5 else "determined"), None
    if t < CRATE_TRIP:
        x = him_x_walk(t)
        p = wk(x, t, F, SL=54.0, hip=70.0, lean=0.10)
        sh = shoulder(p)
        p["arms"] = "given"
        p["hN"], p["hF"] = (sh[0] + 26.0, sh[1] + 30.0), (sh[0] + 20.0, sh[1] + 34.0)
        return p, "worried", "crate"
    if t < 15.15:
        k = smoothstep((t - CRATE_TRIP) / 0.3)
        x = him_x_walk(CRATE_TRIP) + 30.0 * k
        w = wk(x, t, F, SL=54.0, hip=70.0, lean=0.10)
        fall = stand_pose(x + 20.0, F - 14.0 * k, 1.25, "given", 0.0)
        fall["fL"], fall["fR"] = (x - 14.0, F - 3.0), (x + 6.0, F - 3.0)
        fall["pelvis"] = (x + 14.0, F - 56.0 + 14.0 * (1 - k))
        sh = shoulder(fall)
        fall["hN"], fall["hF"] = (sh[0] + 50.0, sh[1] + 20.0), (sh[0] + 46.0, sh[1] + 28.0)
        return blend_pose(w, fall, k, planted=(k > 0.97)), "shocked", ("crate" if t < CRATE_TRIP + 0.1 else None)
    if t < 16.15:
        x = him_x_walk(CRATE_TRIP) + 30.0
        kn = kneel_pose(x + 14.0, F, t, 0.55)
        kn["lean"] = math.radians(10.0)
        return kn, "sad", None
    if t < 16.6:
        k = smoothstep((t - 16.15) / 0.45)
        x = him_x_walk(CRATE_TRIP) + 30.0
        kn = kneel_pose(x + 14.0, F, t, 0.55)
        return blend_pose(kn, stand_pose(HX, F, 0.2, "given", 0.0) if False else crank_pose(t, 1.0), k, planted=(k > 0.97)), "sad", None
    if t < 20.6:
        return crank_pose(t, 1.0), "angry" if t > 19.5 else "sad", None
    if t < 21.4:                                                   # tugs the handle out
        th = THETA(20.6)
        u = prog(t, 20.6, 21.0)
        kA = (AX + 22.0 * math.cos(th), AY + 22.0 * math.sin(th))
        kB = (AX - 22.0 * math.cos(th), AY - 22.0 * math.sin(th))
        p = stand_pose(HX, F, 0.28 - 0.5 * smoothstep((t - 20.85) / 0.2), "given", math.sin(t * 12.0))
        p["pelvis"] = (HX - 14.0 * smoothstep((t - 20.85) / 0.2), F - 71.0)
        p["fL"], p["fR"] = (HX - 12.0, F - 3.0), (HX + 12.0, F - 3.0)
        if t < T_QUIT:
            p["hN"], p["hF"] = kA, kB
        else:
            sh = shoulder(p)
            p["hN"], p["hF"] = (sh[0] + 26.0, sh[1] + 22.0), (sh[0] + 20.0, sh[1] + 26.0)
        return p, "determined", ("handle" if t >= T_QUIT else None)
    xs = pw_keys([(21.4, HX), (23.5, DOOR_X), (24.4, 1085.0), (28.5, 1450.0)], t)
    u = smoothstep((t - 21.4) / 0.3)
    st = stand_pose(HX, F, 0.0, "given", 0.0)
    sh0 = shoulder(st)
    st["hN"], st["hF"] = (sh0[0] + 26.0, sh0[1] + 22.0), (sh0[0] + 20.0, sh0[1] + 26.0)
    p = wk(xs, t, F, SL=64.0, hip=71.0, lean=0.12)
    sh = shoulder(p)
    p["arms"] = "given"
    sw = p["swing"]
    p["hN"], p["hF"] = (sh[0] + 20.0 + 12.0 * sw, sh[1] + 30.0), (sh[0] - 12.0 - 12.0 * sw, sh[1] + 34.0)
    return blend_pose(st, p, u, planted=(u > 0.97)), ("angry" if t < 22.5 else "happy" if t > 24.6 else "determined"), "handle"


# ---- the boss
def cab_y(t):
    return cab_floor(t)


def boss_pose(t):
    """returns (pose in DESIGN coordinates (x_d = -x when flipped), flip, expression, held)"""
    F2, F3 = FY[2], FY[3]
    flip = False
    held = None
    expr = "happy"
    p = None
    if t < T_TOSS - 0.25:
        p = hands_behind_head(stand_pose(BX, F2, -0.08, "given", math.sin(t * 5.0)))
    elif t < T_TOSS + 0.35:                                          # flick a coin down the hatch
        p = stand_pose(BX, F2, 0.02, "given", math.sin(t * 5.0))
        sh = shoulder(p)
        wind = smoothstep((t - (T_TOSS - 0.25)) / 0.2)
        thr = smoothstep((t - T_TOSS) / 0.08)
        hand = (lerp(lerp(sh[0] + 4, sh[0] + 22, wind), sh[0] + 66, thr), lerp(lerp(sh[1] + 20, sh[1] - 4, wind), sh[1] + 8, thr))
        p["hN"], p["hF"] = hand, (sh[0] + 4.0, sh[1] + 34.0)
        expr = "laugh"
    elif t < T_TABLE - 0.3:
        p = hands_behind_head(stand_pose(BX, F2, -0.08, "given", math.sin(t * 5.0)))
    elif t < 10.0:                                                    # grabs the trophy, swaps the plate
        k = smoothstep((t - (T_TABLE - 0.3)) / 0.3)
        a = hands_behind_head(stand_pose(BX, F2, -0.08, "given", 0.0))
        g = stand_pose(BX + 14.0, F2, 0.22, "given", math.sin(t * 5.0))
        sh = shoulder(g)
        lift = smoothstep((t - 9.2) / 0.3)
        g["hN"] = (lerp(TABLE_X + 6.0, sh[0] + 34.0, lift), lerp(F2 - 96.0, sh[1] + 12.0, lift))
        g["hF"] = (g["hN"][0] - 8.0, g["hN"][1] + 4.0)
        p = blend_pose(a, g, k, planted=(k > 0.97))
        held = "trophy" if t > 9.2 else None
        if t < 9.2:
            held = None
    elif t < 11.0:                                                    # runs left to the elevator, trophy in both hands
        xw = lerp(BX + 14.0, CAB_X, ease_in_out_sine(prog(t, 10.0, 11.0)))
        p = wk(-xw, t, F2, SL=84.0, hip=68.0, lean=0.20)
        sh = shoulder(p)
        p["arms"] = "given"
        p["hN"], p["hF"] = (sh[0] + 30.0, sh[1] + 14.0), (sh[0] + 22.0, sh[1] + 20.0)
        flip = True
        held = "trophy"
        expr = "smug"
    elif t < 11.9:
        y = cab_y(t)
        p = stand_pose(CAB_X, y, 0.04, "given", math.sin(t * 5.0))
        sh = shoulder(p)
        p["hN"], p["hF"] = (sh[0] + 30.0, sh[1] - 10.0), (sh[0] + 22.0, sh[1] - 4.0)
        held = "trophy"
    elif t < 12.4:
        xw = CAB_X + (t - 11.9) * 240.0
        p = wk(xw, t, F3, SL=60.0, hip=71.0, lean=0.06)
        sh = shoulder(p)
        p["arms"] = "given"
        p["hN"], p["hF"] = (sh[0] + 30.0, sh[1] - 4.0), (sh[0] + 22.0, sh[1] + 2.0)
        held = "trophy"
    elif t < 13.7:                                                     # presents it, CEO claps
        xw = CAB_X + 0.5 * 240.0
        p = stand_pose(xw, F3, 0.0, "given", math.sin(t * 5.0))
        sh = shoulder(p)
        up = smoothstep((t - 12.4) / 0.4)
        p["hN"] = (sh[0] + 22.0, sh[1] - 20.0 - 40.0 * up)
        p["hF"] = (sh[0] + 14.0, sh[1] - 16.0 - 40.0 * up)
        held = "trophy"
        expr = "happy"
    elif t < 15.5:
        p = hands_behind_head(stand_pose(BX, F2, -0.08, "given", math.sin(t * 5.0)))
    elif t < T_STAMP + 0.6:                                            # stamps a fine, slams the table, flicks the paper down the hatch
        sh0 = shoulder(stand_pose(BX, F2, 0.0, "given", 0.0))
        wind = smoothstep((t - 15.5) / 0.3)
        slam = smoothstep((t - 15.78) / 0.07)
        p = stand_pose(BX, F2, lerp(-0.08, 0.20, wind) - 0.1 * slam, "given", math.sin(t * 5.0))
        sh = shoulder(p)
        hand = (lerp(sh[0] + 10.0, sh[0] + 28.0, wind) + 20.0 * slam, lerp(sh[1] + 24.0, sh[1] - 52.0, wind) + 96.0 * slam)
        if t > T_STAMP + 0.1:
            u = smoothstep((t - (T_STAMP + 0.1)) / 0.2)
            hand = (lerp(sh[0] + 48.0, sh[0] + 64.0, u), lerp(sh[1] + 66.0, sh[1] + 8.0, u))
        p["hN"], p["hF"] = hand, (sh[0] + 4.0, sh[1] + 34.0)
        held = "stamp" if t < T_STAMP + 0.1 else None
        expr = "laugh"
    elif t < 17.4:                                                     # the trophy breaks: hands on head
        p = stand_pose(BX, F2, 0.0, "given", math.sin(t * 12.0))
        sh = shoulder(p)
        k = smoothstep((t - 16.4) / 0.2)
        p["hN"] = (lerp(sh[0] + 20.0, sh[0] + 8.0, k), lerp(sh[1] + 20.0, sh[1] - 48.0, k))
        p["hF"] = (lerp(sh[0] + 10.0, sh[0] - 2.0, k), lerp(sh[1] + 24.0, sh[1] - 54.0, k))
        expr = "shocked"
    elif t < 18.4:
        p = stand_pose(BX, F2, -0.02, "given", math.sin(t * 14.0))
        sh = shoulder(p)
        p["hN"], p["hF"] = (sh[0] + 14.0, sh[1] + 40.0), (sh[0] + 6.0, sh[1] + 44.0)
        expr = "worried"
    elif t < 20.6:                                                     # blames HIM: points down the hatch and flicks the paper
        wind = smoothstep((t - 18.5) / 0.3)
        p = stand_pose(BX, F2, lerp(0.0, 0.10, wind), "given", math.sin(t * 5.0))
        sh = shoulder(p)
        pt = smoothstep((t - 18.6) / 0.25)
        hand = (lerp(sh[0] + 14.0, sh[0] + 78.0, pt), lerp(sh[1] + 40.0, sh[1] + 40.0 + 24.0 * math.sin(t * 22.0) * (1 if t < 19.1 else 0), pt))
        if t > 19.0:
            u = smoothstep((t - 19.0) / 0.2)
            hand = (lerp(sh[0] + 78.0, sh[0] + 60.0, u), lerp(sh[1] + 40.0, sh[1] + 10.0, u))
        p["hN"], p["hF"] = hand, (sh[0] + 4.0, sh[1] + 34.0)
        expr = "angry"
    else:                                                              # the tube is empty
        p = stand_pose(BX, F2, 0.0, "given", math.sin(t * 16.0))
        sh = shoulder(p)
        shake = math.sin(t * 20.0)
        p["hN"], p["hF"] = (sh[0] + 26.0, sh[1] - 40.0 + 6.0 * shake), (sh[0] + 14.0, sh[1] - 44.0 - 6.0 * shake)
        expr = "shocked"
    p["skin"] = (46, 54, 84)
    return p, flip, expr, held


# ---- the CEO (always drawn flipped: he faces left, toward the room)
def mound_h(t):
    nc = n_arrived(t, "C")
    return 44.0 + 1.7 * nc


def ceo_pose(t):
    """pose in design coordinates (x_d = -x), expression, which cabin/ground state"""
    F3 = FY[3]
    mh = mound_h(t)
    top = F3 - mh
    xd = -MOUND_X
    expr = "smug"
    if t < 20.7:
        p = sit_pose(xd, top - 36.0, (xd + 54.0, top - 12.0), (xd + 72.0, top - 18.0), 0.0, math.sin(t * 4.0), -10.0)
        lean = p["lean"]
        if 12.5 < t < 13.7:                                            # claps
            sh = shoulder(p)
            cl = 0.5 + 0.5 * math.sin((t - 12.5) * 22.0)
            p["arms"] = "given"
            p["hN"], p["hF"] = (sh[0] + 22.0 + 6.0 * cl, sh[1] + 34.0), (sh[0] + 30.0 - 6.0 * cl, sh[1] + 30.0)
            expr = "laugh"
        elif 17.3 < t < 18.5:                                          # scolds: points down at the boss
            k = smoothstep((t - 17.3) / 0.2)
            p["lean"] = lean + 0.35 * k
            sh = shoulder(p)
            p["arms"] = "given"
            wag = 8.0 * math.sin(t * 24.0)
            p["hN"] = (sh[0] + 56.0 * k, sh[1] + 44.0 * k + wag)
            p["hF"] = (sh[0] + 4.0, sh[1] + 40.0)
            expr = "angry"
        else:
            hands_behind_head(p)
            if t > 20.0:
                expr = "shocked"
        p["bulk"] = 1.25
        p["skin"] = (70, 36, 84)
        return p, expr, False
    if t < 21.9:                                                       # storms to the elevator
        k = smoothstep((t - 20.7) / 0.25)
        xw = lerp(MOUND_X, CAB_X + 6.0, ease_in_out_sine(prog(t, 20.8, 21.9)))
        w = wk(-xw, t, F3 - 0.0, SL=70.0, hip=70.0, lean=0.18)
        sit = sit_pose(xd, top - 36.0, (xd + 54.0, top - 12.0), (xd + 72.0, top - 18.0), 0.0, 0.0, -10.0)
        p = blend_pose(sit, w, k, planted=(k > 0.97))
        p["bulk"] = 1.25
        p["skin"] = (70, 36, 84)
        return p, "angry", False
    y = cab_y(t)
    p = stand_pose(-(CAB_X + 6.0), y, 0.05, "given", math.sin(t * 5.0))
    sh = shoulder(p)
    bang = math.sin(t * 18.0)
    p["hN"] = (sh[0] + 46.0 + 8.0 * bang, sh[1] + 4.0)
    p["hF"] = (sh[0] + 40.0 - 8.0 * bang, sh[1] + 12.0)
    p["bulk"] = 1.25
    p["skin"] = (70, 36, 84)
    return p, ("angry" if t < 24.0 else "worried"), True


# ----------------------------------------------------------------------------------------------------------- drawing of characters
def head_frame(p):
    lean, pel = p["lean"], p["pelvis"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    fw = (math.cos(lean), math.sin(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)
    return N, up, fw, head


def draw_item(ctx, kind, p, t, flip):
    sh = shoulder(p)
    hN, hF = p["hN"], p["hF"]
    mid = ((hN[0] + hF[0]) / 2, (hN[1] + hF[1]) / 2)
    if kind == "trophy":
        draw_trophy(ctx, mid[0] + 2.0, mid[1] + 8.0, 0.0, "BOSS" if (t > 9.65 and not flip) else ("HIM" if not flip else ""), 1.0, plate=not flip)
    elif kind == "crate":
        ctx.save()
        ctx.translate(mid[0] + 8.0, mid[1] - 8.0)
        draw_crate(ctx)
        ctx.restore()
    elif kind == "handle":
        ctx.save()
        ctx.translate(hN[0], hN[1])
        ctx.rotate(-0.9)
        ctx.set_source_rgb(0.30, 0.30, 0.36)
        ctx.set_line_width(7)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(-24, 0)
        ctx.line_to(24, 0)
        ctx.stroke()
        for sx in (-24, 24):
            ctx.set_source_rgb(0.95, 0.55, 0.15)
            ctx.arc(sx, 0, 7.5, 0, 2 * math.pi)
            ctx.fill()
        ctx.restore()
    elif kind == "stamp":
        ctx.save()
        ctx.translate(hN[0], hN[1] - 8.0)
        ctx.set_source_rgb(0.55, 0.10, 0.12)
        ea.rrect(ctx, -12, -6, 24, 12, 3)
        ctx.fill()
        ctx.set_source_rgb(0.15, 0.10, 0.10)
        ctx.rectangle(-4, -22, 8, 16)
        ctx.fill()
        ctx.restore()


def sweat(ctx, p, t, n=4):
    N, up, fw, head = head_frame(p)
    for i in range(n):
        u = (t * 1.3 + hn(i) * 3.1 + i / n) % 1.0
        ctx.set_source_rgba(0.55, 0.78, 1.0, 0.9 * (1 - u))
        ctx.arc(head[0] - 18 - 12 * u + 6 * hn(i + 9), head[1] - 14 + 44 * u * u, 3.2 * (1 - 0.4 * u), 0, 2 * math.pi)
        ctx.fill()


def fig(ctx, p, who, t, expr, flip=False, held=None):
    ctx.save()
    if flip:
        ctx.scale(-1, 1)
    if who == "him":
        ea.draw_char(ctx, p, "A", t)
        face(ctx, p, expr, t, "A")
        if t < 21.0:
            sweat(ctx, p, t, 3 + int(t / 6.0))
    else:
        ea.draw_char(ctx, p, "E", t)
        N, up, fw, head = head_frame(p)
        P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
        ea.disc(ctx, head, 14.4, (232, 234, 240), 1.0, 2.3)
        sh = (N[0] - up[0] * 8, N[1] - up[1] * 8)
        tp = (sh[0] + fw[0] * 6, sh[1] + fw[1] * 6)
        ctx.set_source_rgb(0.85, 0.12, 0.16) if who == "boss" else ctx.set_source_rgb(0.95, 0.78, 0.22)
        ctx.move_to(*tp)
        ctx.line_to(tp[0] + fw[0] * 7 - up[0] * 2, tp[1] + fw[1] * 7 - up[1] * 2)
        ctx.line_to(tp[0] - up[0] * 30 + fw[0] * 4, tp[1] - up[1] * 30 + fw[1] * 4)
        ctx.line_to(tp[0] - up[0] * 4 - fw[0] * 2, tp[1] - up[1] * 4 - fw[1] * 2)
        ctx.close_path()
        ctx.fill()
        face(ctx, p, "smug" if expr == "smug" else expr, t, "E")
        if who == "boss":                                              # fedora
            ctx.set_source_rgb(0.20, 0.20, 0.26)
            ctx.set_line_width(5)
            ctx.move_to(*P(-12, 10.5))
            ctx.line_to(*P(14, 10.5))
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
            if t >= T_MED:                                              # the medal
                m = (sh[0] + fw[0] * 12 - up[0] * 14, sh[1] + fw[1] * 12 - up[1] * 14)
                ctx.set_source_rgb(0.85, 0.12, 0.16)
                ctx.set_line_width(4)
                ctx.move_to(sh[0] + fw[0] * 6, sh[1] + fw[1] * 6)
                ctx.line_to(*m)
                ctx.stroke()
                ea.disc(ctx, (m[0], m[1] - 8), 8.5, (250, 206, 70), 1.0, 1.6)
        else:                                                          # CEO: top hat, monocle, cigar, chain
            ctx.set_source_rgb(0.08, 0.06, 0.10)
            ctx.set_line_width(5)
            ctx.move_to(*P(-12, 10))
            ctx.line_to(*P(15, 10))
            ctx.stroke()
            ctx.move_to(*P(-8, 10))
            ctx.line_to(*P(-8, 38))
            ctx.line_to(*P(10, 38))
            ctx.line_to(*P(10, 10))
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgb(0.96, 0.78, 0.22)
            ctx.move_to(*P(-8, 14))
            ctx.line_to(*P(10, 14))
            ctx.line_to(*P(10, 18))
            ctx.line_to(*P(-8, 18))
            ctx.close_path()
            ctx.fill()
            mc = P(11.0, 2.0)
            ctx.set_source_rgb(0.96, 0.78, 0.22)
            ctx.set_line_width(2.2)
            ctx.arc(mc[0], mc[1], 5.2, 0, 2 * math.pi)
            ctx.stroke()
            mo = P(12.5, -5.5)
            ctx.set_source_rgb(0.45, 0.28, 0.12)
            ctx.set_line_width(4.2)
            ctx.move_to(*mo)
            ctx.line_to(mo[0] + fw[0] * 14, mo[1] + fw[1] * 14)
            ctx.stroke()
            ctx.set_source_rgb(1.0, 0.5, 0.15)
            ctx.arc(mo[0] + fw[0] * 15, mo[1] + fw[1] * 15, 2.6, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(0.95, 0.78, 0.22)
            ctx.set_line_width(5)
            c0 = (sh[0] - up[0] * 6, sh[1] - up[1] * 6)
            ctx.arc(c0[0] + fw[0] * 4, c0[1] + fw[1] * 4, 17, 0, math.pi)
            ctx.stroke()
    if held:
        draw_item(ctx, held, p, t, flip)
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- props
def draw_trophy(ctx, x, y, rot, plate_text, sc=1.0, plate=True):
    """gold cup, base at y (centre-bottom)"""
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(sc, sc)
    ctx.set_source_rgb(0.97, 0.80, 0.24)
    ctx.set_line_width(5)
    ctx.arc(-17, -34, 9, math.pi * 0.5, math.pi * 1.5)                  # handles
    ctx.stroke()
    ctx.arc(17, -34, 9, -math.pi * 0.5, math.pi * 0.5)
    ctx.stroke()
    ctx.move_to(-17, -52)                                              # cup
    ctx.line_to(17, -52)
    ctx.curve_to(17, -28, 8, -26, 5, -22)
    ctx.line_to(5, -14)
    ctx.line_to(-5, -14)
    ctx.line_to(-5, -22)
    ctx.curve_to(-8, -26, -17, -28, -17, -52)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.move_to(-12, -48)
    ctx.line_to(-8, -48)
    ctx.curve_to(-8, -32, -9, -30, -10, -30)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.72, 0.52, 0.12)
    ea.rrect(ctx, -14, -14, 28, 10, 2)
    ctx.fill()
    if plate:
        ctx.set_source_rgb(0.98, 0.95, 0.80)
        ea.rrect(ctx, -12, -12, 24, 7, 1.5)
        ctx.fill()
        if plate_text:
            text(ctx, plate_text, 0, -5.6, 8, (60, 40, 10), 1.0, "c", False, "cond")
    ctx.restore()


def draw_crate(ctx):
    ctx.set_source_rgb(0.62, 0.40, 0.18)
    ea.rrect(ctx, -22, -18, 44, 36, 3)
    ctx.fill()
    ctx.set_source_rgb(0.40, 0.24, 0.10)
    ctx.set_line_width(3)
    ctx.rectangle(-22, -18, 44, 36)
    ctx.stroke()
    ctx.move_to(-22, -18)
    ctx.line_to(22, 18)
    ctx.move_to(22, -18)
    ctx.line_to(-22, 18)
    ctx.stroke()


def draw_coin(ctx, x, y, r=9.0, a=1.0):
    ctx.set_source_rgba(0.45, 0.30, 0.06, a)
    ctx.arc(x, y, r + 1.6, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.99, 0.82, 0.25, a)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(1, 0.95, 0.65, 0.8 * a)
    ctx.arc(x - r * 0.25, y - r * 0.25, r * 0.45, 0, 2 * math.pi)
    ctx.fill()


def draw_paper(ctx, x, y, rot, label, a=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.set_source_rgba(0.98, 0.96, 0.90, a)
    ea.rrect(ctx, -22, -15, 44, 30, 2)
    ctx.fill()
    ctx.set_source_rgba(0.80, 0.10, 0.12, a)
    ctx.set_line_width(2)
    ctx.rectangle(-18, -10, 36, 20)
    ctx.stroke()
    text(ctx, label, 0, 5, 12, (200, 24, 30), a, "c", False, "cond")
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- the building
FLOOR_COL = {1: (0.10, 0.19, 0.23), 2: (0.12, 0.13, 0.30), 3: (0.30, 0.09, 0.16)}
LIGHT_COL = {1: (200, 235, 255), 2: (200, 210, 255), 3: (255, 215, 150)}


def sky(ctx, t, cam):
    dawn = smoothstep((t - 22.2) / 2.2)
    g = cairo.LinearGradient(0, 0, 0, H)
    n = ((0.04, 0.06, 0.14), (0.10, 0.12, 0.24), (0.22, 0.17, 0.27))
    d = ((0.30, 0.45, 0.80), (0.95, 0.58, 0.42), (1.0, 0.80, 0.45))
    for i, s_ in enumerate((0.0, 0.6, 1.0)):
        g.add_color_stop_rgb(s_, *[lerp(n[i][j], d[i][j], dawn) for j in range(3)])
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()


def outside(ctx, t):
    dawn = smoothstep((t - 22.2) / 2.2)
    # sun
    sx, sy = 1560.0, lerp(FY[1] + 80.0, FY[1] - 170.0, smoothstep((t - 22.6) / 5.0))
    if dawn > 0.0:
        radial(ctx, (sx, sy), 700, (255, 200, 120), 0.55 * dawn)
        ctx.set_source_rgba(1.0, 0.92, 0.65, dawn)
        ctx.arc(sx, sy, 90, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(lerp(0.06, 0.30, dawn), lerp(0.07, 0.20, dawn), lerp(0.10, 0.18, dawn))
    ctx.rectangle(-3000, FY[1], 6200, 900)
    ctx.fill()
    # a small city skyline far away
    for i in range(22):
        x = -900 + i * 190 + hn(i + 3) * 40
        hh = 140 + 340 * hn(i + 9)
        ctx.set_source_rgb(lerp(0.07, 0.34, dawn), lerp(0.08, 0.22, dawn), lerp(0.16, 0.28, dawn))
        ctx.rectangle(x, FY[1] - hh, 110, hh)
        ctx.fill()


def building(ctx, t):
    # outer shell
    ctx.set_source_rgb(0.08, 0.09, 0.13)
    ctx.rectangle(60, FY[3] - RH - 30, 960, 1730 - (FY[3] - RH - 30))
    ctx.fill()
    for f in (1, 2, 3):
        y1 = FY[f]
        y0 = y1 - RH
        c = FLOOR_COL[f]
        g = cairo.LinearGradient(0, y0, 0, y1)
        g.add_color_stop_rgb(0, c[0] * 0.8, c[1] * 0.8, c[2] * 0.8)
        g.add_color_stop_rgb(1, c[0] * 1.35, c[1] * 1.35, c[2] * 1.35)
        ctx.set_source(g)
        ctx.rectangle(X_IN0, y0, X_IN1 - X_IN0, RH)
        ctx.fill()
        # wall panels
        ctx.set_source_rgba(1, 1, 1, 0.045)
        for x in range(int(X_IN0) + 20, int(X_IN1), 160):
            ctx.rectangle(x, y0 + 40, 120, 300)
            ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.rectangle(X_IN0, y1 - 28, X_IN1 - X_IN0, 28)                # skirting
        ctx.fill()
        # ceiling lamp
        lc = LIGHT_COL[f]
        pw = power(f, t)
        flick = 1.0 if pw >= 1.0 else pw * (0.8 + 0.2 * math.sin(t * 40.0))
        ctx.set_source_rgba(0.9, 0.9, 0.95, 0.9)
        ea.rrect(ctx, 480, y0, 120, 12, 4)
        ctx.fill()
        radial(ctx, (540, y0 + 20), 380, lc, 0.20 * flick)
    decor(ctx, t)
    # slabs with the hatch
    for f in (2, 3):
        y = FY[f]
        ctx.set_source_rgb(0.05, 0.06, 0.09)
        ctx.rectangle(60, y, HATCH[0] - 60, 30)
        ctx.fill()
        ctx.rectangle(HATCH[1], y, 1020 - HATCH[1], 30)
        ctx.fill()
        ctx.set_source_rgb(0.72, 0.58, 0.30)
        ctx.rectangle(X_IN0, y, HATCH[0] - X_IN0, 4)
        ctx.fill()
        ctx.rectangle(HATCH[1], y, X_IN1 - HATCH[1], 4)
        ctx.fill()
    ctx.set_source_rgb(0.05, 0.06, 0.09)                                # ground slab + roof
    ctx.rectangle(60, FY[1], 960, 40)
    ctx.fill()
    ctx.rectangle(60, FY[3] - RH - 30, 960, 30)
    ctx.fill()
    # elevator shaft
    ctx.set_source_rgba(0, 0, 0, 0.45)
    ctx.rectangle(110, FY[3] - RH, 120, FY[1] - FY[3] + RH)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.12)
    ctx.set_line_width(3)
    ctx.move_to(110, FY[3] - RH)
    ctx.line_to(110, FY[1])
    ctx.move_to(230, FY[3] - RH)
    ctx.line_to(230, FY[1])
    ctx.stroke()
    # nameplates + payslips
    for f, nm in ((1, "HIM"), (2, "BOSS"), (3, "CEO")):
        ctx.set_source_rgb(0.85, 0.68, 0.30)
        ea.rrect(ctx, 270, FY[f] - 372, 120, 40, 6)
        ctx.fill()
        text(ctx, nm, 330, FY[f] - 341, 34, (50, 34, 10), 1.0, "c", False, "cond", 3.0)


# ----------------------------------------------------------------------------------------------------------- office decor and the colleagues
GREY = (92, 104, 132)


def window(ctx, x, y, w, h, t, seed=0):
    dawn = smoothstep((t - 22.2) / 2.2)
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgb(0, lerp(0.05, 0.35, dawn), lerp(0.07, 0.45, dawn), lerp(0.18, 0.80, dawn))
    g.add_color_stop_rgb(1, lerp(0.20, 0.95, dawn), lerp(0.18, 0.60, dawn), lerp(0.32, 0.45, dawn))
    ctx.set_source(g)
    ctx.rectangle(x, y, w, h)
    ctx.fill()
    for i in range(7):
        bx = x + 6 + i * (w / 7.0)
        bh = (0.25 + 0.6 * hn(seed * 11 + i)) * h * 0.8
        ctx.set_source_rgba(0.05, 0.06, 0.14, 0.9)
        ctx.rectangle(bx, y + h - bh, w / 7.0 - 6, bh)
        ctx.fill()
        for k in range(int(bh // 16)):
            if hn(seed * 31 + i * 7 + k) > 0.5:
                ctx.set_source_rgba(1.0, 0.85, 0.5, 0.75 * (1.0 - 0.7 * dawn))
                ctx.rectangle(bx + 6, y + h - bh + 6 + k * 16, 6, 8)
                ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    ctx.move_to(x + w * 0.15, y + h)
    ctx.line_to(x + w * 0.45, y)
    ctx.line_to(x + w * 0.62, y)
    ctx.line_to(x + w * 0.32, y + h)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.85, 0.80, 0.70)
    ctx.set_line_width(5)
    ctx.rectangle(x, y, w, h)
    ctx.stroke()
    ctx.move_to(x + w / 2, y)
    ctx.line_to(x + w / 2, y + h)
    ctx.stroke()


def plant(ctx, x, y, s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgb(0.55, 0.30, 0.20)
    ctx.move_to(-16, -34)
    ctx.line_to(16, -34)
    ctx.line_to(11, 0)
    ctx.line_to(-11, 0)
    ctx.close_path()
    ctx.fill()
    for i, (dx, dy, r) in enumerate(((-18, -62, 0.0), (0, -80, 0.0), (18, -62, 0.0), (-8, -52, 0.0), (9, -54, 0.0))):
        ctx.set_source_rgb(0.18 + 0.05 * (i % 2), 0.55 + 0.1 * (i % 3) * 0.3, 0.28)
        ctx.save()
        ctx.translate(dx * 0.4, -34)
        ctx.rotate((dx / 40.0))
        ctx.scale(1, 1)
        ctx.move_to(0, 0)
        ctx.curve_to(-14, -26, -8, dy + 34, 0, dy + 30)
        ctx.curve_to(10, dy + 34, 14, -26, 0, 0)
        ctx.fill()
        ctx.restore()
    ctx.restore()


def painting(ctx, x, y, w, h, seed=0):
    ctx.set_source_rgb(0.85, 0.68, 0.30)
    ctx.rectangle(x - 6, y - 6, w + 12, h + 12)
    ctx.fill()
    g = cairo.LinearGradient(x, y, x + w, y + h)
    g.add_color_stop_rgb(0, 0.15 + 0.4 * hn(seed), 0.25, 0.45)
    g.add_color_stop_rgb(1, 0.85, 0.55 + 0.2 * hn(seed + 1), 0.25)
    ctx.set_source(g)
    ctx.rectangle(x, y, w, h)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.25)
    ctx.arc(x + w * 0.7, y + h * 0.35, h * 0.18, 0, 2 * math.pi)
    ctx.fill()


def shelf(ctx, x, y, w, h):
    ctx.set_source_rgb(0.25, 0.15, 0.09)
    ctx.rectangle(x, y, w, h)
    ctx.fill()
    for r in range(3):
        yy = y + 8 + r * (h - 10) / 3.0
        ctx.set_source_rgb(0.15, 0.09, 0.06)
        ctx.rectangle(x + 4, yy + (h - 10) / 3.0 - 6, w - 8, 5)
        ctx.fill()
        bx = x + 8
        i = 0
        while bx < x + w - 14:
            bw = 7 + 8 * hn(r * 13 + i)
            bh = (h - 10) / 3.0 - 14 - 10 * hn(r * 7 + i)
            ctx.set_source_rgb(0.3 + 0.5 * hn(i + r), 0.2 + 0.4 * hn(i * 3 + r), 0.2 + 0.4 * hn(i * 5 + r + 2))
            ctx.rectangle(bx, yy + (h - 10) / 3.0 - 6 - bh, bw, bh)
            ctx.fill()
            bx += bw + 2
            i += 1


def desk_set(ctx, x, F, t, seed, working=True, powered=1.0):
    """a colleague at a desk: grey silhouette typing, monitor with a chart"""
    ctx.set_source_rgb(0.40, 0.27, 0.16)                                 # desk
    ea.rrect(ctx, x - 22, F - 74, 112, 9, 3)
    ctx.fill()
    ctx.rectangle(x - 14, F - 66, 7, 66)
    ctx.fill()
    ctx.rectangle(x + 76, F - 66, 7, 66)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.18, 0.24)                                 # monitor
    ea.rrect(ctx, x + 38, F - 128, 52, 38, 4)
    ctx.fill()
    ctx.rectangle(x + 60, F - 90, 8, 16)
    ctx.fill()
    ctx.set_source_rgba(0.45, 0.80, 1.0, 0.9 * powered)
    ctx.rectangle(x + 42, F - 124, 44, 30)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.1, 0.2, 0.9)
    ctx.set_line_width(2)
    ctx.move_to(x + 45, F - 98)
    for i in range(1, 6):
        ctx.line_to(x + 45 + i * 7, F - 98 - 8 - 10 * hn(seed * 5 + i + int(t * 0.5)))
    ctx.stroke()
    ctx.set_source_rgb(0.12, 0.12, 0.16)                                 # chair
    ctx.rectangle(x - 34, F - 66, 6, 40)
    ctx.fill()
    ea.rrect(ctx, x - 30, F - 50, 36, 8, 3)
    ctx.fill()
    ctx.rectangle(x - 14, F - 42, 5, 40)
    ctx.fill()
    # the figure, seated and typing
    px = x - 8.0
    br = math.sin(t * 5.0 + seed)
    p = sit_pose(px, F - 54.0, (px + 34.0, F - 3.0), (px + 50.0, F - 3.0), 0.0, br, 18.0)
    sh = shoulder(p)
    tp = 4.0 * math.sin(t * 17.0 + seed * 2.0) if working else 0.0
    p["arms"] = "given"
    p["hN"], p["hF"] = (px + 34.0 + tp, F - 82.0), (px + 28.0 - tp, F - 82.0)
    ea.draw_char(ctx, p, "E", t, 0.0, flat=GREY)


def servant(ctx, x, F, t):
    """stands behind the CEO and fans him (drawn facing left)"""
    xd = -x
    p = stand_pose(xd, F, 0.05, "given", math.sin(t * 4.0))
    sh = shoulder(p)
    sw = math.sin(t * 6.0)
    p["hN"], p["hF"] = (sh[0] + 30.0 + 10.0 * sw, sh[1] + 14.0 - 6.0 * sw), (sh[0] + 4.0, sh[1] + 36.0)
    ctx.save()
    ctx.scale(-1, 1)
    ea.draw_char(ctx, p, "E", t, 0.0, flat=GREY)
    h = p["hN"]
    ctx.translate(h[0], h[1])
    ctx.rotate(-0.5 + 0.5 * sw)
    ctx.set_source_rgb(0.95, 0.40, 0.45)
    ctx.move_to(0, 0)
    ctx.line_to(26, -22)
    ctx.line_to(40, -2)
    ctx.line_to(24, 16)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


def decor(ctx, t):
    # F1: open-plan floor
    F = FY[1]
    window(ctx, 620, F - 372, 200, 128, t, 1)
    plant(ctx, 255, F, 1.0)
    ctx.set_source_rgb(0.65, 0.78, 0.90)                                 # water cooler
    ea.rrect(ctx, 290, F - 86, 24, 28, 4)
    ctx.fill()
    ctx.set_source_rgb(0.85, 0.88, 0.92)
    ea.rrect(ctx, 286, F - 60, 32, 60, 4)
    ctx.fill()
    for i, x in enumerate((700.0, 830.0)):
        desk_set(ctx, x, F, t, i + 1, True, power(1, t))
    ctx.set_source_rgb(0.40, 0.27, 0.16)
    painting(ctx, 880, F - 360, 60, 44, 4)
    # F2: the boss floor, with a rug and two assistants
    F = FY[2]
    window(ctx, 640, F - 372, 200, 128, t, 2)
    shelf(ctx, 250, F - 250, 110, 150)
    ctx.set_source_rgb(0.55, 0.14, 0.18)
    ctx.rectangle(400, F - 6, 260, 6)
    ctx.fill()
    plant(ctx, 700, F, 1.1)
    desk_set(ctx, 300, F, t, 7, True, power(2, t))
    painting(ctx, 880, F - 360, 60, 44, 6)
    # F3: the CEO's lounge
    F = FY[3]
    painting(ctx, 560, F - 372, 160, 110, 9)
    shelf(ctx, 760, F - 360, 150, 220)
    plant(ctx, 250, F, 1.2)
    plant(ctx, 735, F, 1.2)
    ctx.set_source_rgb(0.70, 0.20, 0.25)
    ctx.rectangle(300, F - 6, 400, 6)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.80, 0.35)                                  # chandelier
    ctx.set_line_width(3)
    ctx.move_to(540, F - RH)
    ctx.line_to(540, F - RH + 40)
    ctx.stroke()
    for dx in (-36, -18, 0, 18, 36):
        ctx.arc(540 + dx, F - RH + 52 + abs(dx) * 0.2, 6, 0, 2 * math.pi)
        ctx.fill()
    radial(ctx, (540, F - RH + 56), 120, (255, 220, 150), 0.25 * power(3, t))
    servant(ctx, 540.0, F, t)


def tubes(ctx, t):
    def tube(path):
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(*path[0])
        for pt in path[1:]:
            ctx.line_to(*pt)
        ctx.set_source_rgba(0.62, 0.68, 0.80, 0.55)
        ctx.set_line_width(28)
        ctx.stroke()
        ctx.move_to(*path[0])
        for pt in path[1:]:
            ctx.line_to(*pt)
        ctx.set_source_rgba(0.04, 0.05, 0.09, 0.75)
        ctx.set_line_width(19)
        ctx.stroke()
    tube([(560.0, FY[1] - 150.0), (940.0, FY[1] - 150.0), (940.0, FY[3] - 190.0), (MOUND_X + 20.0, FY[3] - 190.0)])
    tube([(940.0, FY[2] - 190.0), (TABLE_X, FY[2] - 190.0)])
    # spouts
    ctx.set_source_rgba(0.62, 0.68, 0.80, 0.55)
    ctx.set_line_width(14)
    for (x, ya, yb) in ((SACK_X, FY[2] - 190.0, FY[2] - 120.0), (TABLE_X, FY[2] - 190.0, FY[2] - 100.0), (MOUND_X + 20.0, FY[3] - 190.0, FY[3] - 130.0)):
        ctx.move_to(x, ya)
        ctx.line_to(x, yb)
        ctx.stroke()


def machine(ctx, t):
    F = FY[1]
    th = THETA(t)
    # body
    ctx.set_source_rgb(0.30, 0.34, 0.40)
    ea.rrect(ctx, 430, F - 220, 130, 220, 10)
    ctx.fill()
    ctx.set_source_rgb(0.20, 0.23, 0.28)
    ea.rrect(ctx, 442, F - 232, 106, 18, 6)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    ctx.rectangle(440, F - 210, 12, 200)
    ctx.fill()
    # gauge
    ctx.set_source_rgb(0.95, 0.94, 0.88)
    ctx.arc(495, F - 165, 26, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.15, 0.15, 0.2)
    ctx.set_line_width(3)
    ctx.move_to(495, F - 165)
    ang = -2.4 + 1.5 * (0.5 + 0.5 * math.sin(th * 0.5)) if on(t) else -2.4
    ctx.line_to(495 + 21 * math.cos(ang), F - 165 + 21 * math.sin(ang))
    ctx.stroke()
    # lamp
    lamp = 1.0 if (T_DING <= t < T_LAUNCH) else 0.0
    ctx.set_source_rgb(0.2 + 0.8 * lamp, 0.8 * lamp + 0.15, 0.1)
    ctx.arc(535, F - 120, 9, 0, 2 * math.pi)
    ctx.fill()
    if lamp:
        radial(ctx, (535, F - 120), 90, (120, 255, 150), 0.5)
    # spout
    ctx.set_source_rgb(0.20, 0.23, 0.28)
    ea.rrect(ctx, 552, F - 164, 22, 30, 4)
    ctx.fill()
    # gear + crank
    ctx.save()
    ctx.translate(AX, AY)
    ctx.rotate(th)
    ctx.set_source_rgb(0.55, 0.58, 0.66)
    ctx.arc(0, 0, 40, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.30, 0.32, 0.40)
    for i in range(10):
        ctx.save()
        ctx.rotate(i * math.pi / 5)
        ctx.rectangle(-3, -40, 6, 80)
        ctx.fill()
        ctx.restore()
    ctx.set_source_rgb(0.22, 0.24, 0.30)
    ctx.arc(0, 0, 13, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    if t < T_QUIT:
        ctx.save()
        ctx.translate(AX, AY)
        ctx.rotate(th)
        ctx.set_source_rgb(0.30, 0.30, 0.36)
        ctx.set_line_width(7)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(-22, 0)
        ctx.line_to(22, 0)
        ctx.stroke()
        for sx in (-22, 22):
            ctx.set_source_rgb(0.95, 0.55, 0.15)
            ctx.arc(sx, 0, 7.5, 0, 2 * math.pi)
            ctx.fill()
        ctx.restore()


def sack(ctx, t):
    nb = n_arrived(t, "B")
    s = clamp(0.80 + 0.034 * nb, 0.8, 1.55)
    ctx.save()
    ctx.translate(SACK_X, FY[2])
    ctx.scale(s, s)
    ctx.set_source_rgb(0.62, 0.48, 0.28)
    ctx.move_to(-44, 0)
    ctx.curve_to(-70, -30, -52, -80, -22, -96)
    ctx.line_to(22, -96)
    ctx.curve_to(52, -80, 70, -30, 44, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.45, 0.33, 0.18)
    ctx.set_line_width(5)
    ctx.move_to(-22, -96)
    ctx.line_to(22, -96)
    ctx.stroke()
    text(ctx, "$", 0, -34, 52, (70, 48, 14), 1.0, "c", False, "cond")
    ctx.restore()


def mound(ctx, t):
    nc = n_arrived(t, "C")
    mh = mound_h(t)
    hw = 105.0 + 1.1 * nc
    F = FY[3]
    g = cairo.LinearGradient(0, F - mh, 0, F)
    g.add_color_stop_rgb(0, 1.0, 0.86, 0.34)
    g.add_color_stop_rgb(1, 0.78, 0.52, 0.12)
    ctx.set_source(g)
    ctx.move_to(MOUND_X - hw, F)
    ctx.curve_to(MOUND_X - hw * 0.6, F - mh * 1.05, MOUND_X - hw * 0.25, F - mh * 1.15, MOUND_X, F - mh * 1.1)
    ctx.curve_to(MOUND_X + hw * 0.3, F - mh * 1.15, MOUND_X + hw * 0.6, F - mh * 1.05, MOUND_X + hw, F)
    ctx.close_path()
    ctx.fill()
    for i in range(int(18 + 1.6 * nc)):
        u = hn(i + 50)
        x = MOUND_X + (u - 0.5) * hw * 1.7
        yy = F - hn(i + 80) * mh * (1.0 - abs(u - 0.5) * 1.7)
        draw_coin(ctx, x, yy - 4, 8.0)
    for i in range(6):
        a = 0.5 + 0.5 * math.sin(t * 5 + i * 1.9)
        sx = MOUND_X + (hn(i + 7) - 0.5) * hw * 1.2
        sy = F - mh * (0.3 + 0.8 * hn(i + 17))
        ctx.set_source_rgba(1, 1, 1, 0.7 * a)
        ctx.move_to(sx - 7, sy)
        ctx.line_to(sx + 7, sy)
        ctx.move_to(sx, sy - 7)
        ctx.line_to(sx, sy + 7)
        ctx.set_line_width(2)
        ctx.stroke()


def jar(ctx, t):
    x, F = 640.0, FY[1]
    ctx.set_source_rgba(0.75, 0.88, 1.0, 0.35)
    ea.rrect(ctx, x - 20, F - 52, 40, 52, 8)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.set_line_width(3)
    ea.rrect(ctx, x - 20, F - 52, 40, 52, 8)
    ctx.stroke()
    if t >= T_TOSS + 0.92:
        draw_coin(ctx, x - 2, F - 10, 9.0)


def elevator(ctx, t):
    y = cab_floor(t)
    top = y - 235.0
    ctx.set_source_rgba(0.08, 0.09, 0.12, 1)
    ctx.set_line_width(4)
    ctx.move_to(CAB_X, FY[3] - RH)
    ctx.line_to(CAB_X, top)
    ctx.stroke()
    ctx.set_source_rgb(0.22, 0.25, 0.32)
    ea.rrect(ctx, 116, top, 108, 235, 6)
    ctx.fill()
    ctx.set_source_rgb(0.52, 0.60, 0.72)
    ctx.set_line_width(5)
    ea.rrect(ctx, 116, top, 108, 235, 6)
    ctx.stroke()
    ctx.set_source_rgb(0.85, 0.68, 0.30)
    ctx.rectangle(116, y - 6, 108, 6)
    ctx.fill()


def elevator_glass(ctx, t):
    y = cab_floor(t)
    top = y - 235.0
    ctx.set_source_rgba(0.7, 0.85, 1.0, 0.13)
    ea.rrect(ctx, 116, top, 108, 235, 6)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.30)
    ctx.set_line_width(3)
    ctx.move_to(126, top + 14)
    ctx.line_to(176, top + 14 + 90)
    ctx.stroke()


def payslip(ctx, f, value, t):
    x, y = 330.0, FY[f] - 288.0
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate((-0.03, 0.02, -0.02)[f - 1])
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ea.rrect(ctx, -66 + 5, -38 + 7, 132, 76, 4)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.96, 0.90)
    ea.rrect(ctx, -66, -38, 132, 76, 4)
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.78, 0.70)
    ctx.set_line_width(2)
    for i in range(7):
        ctx.arc(-66 + i * 22, -38, 3, 0, math.pi)
    ctx.stroke()
    text(ctx, "PAY", 0, -20, 16, (110, 100, 80), 1.0, "c", False, "cond", 4.0)
    neg = value < 0
    s = f"-${abs(value):,}" if neg else f"${value:,}"
    sz = 44 if len(s) <= 5 else 36 if len(s) <= 7 else 30
    text(ctx, s, 0, 16, sz, (200, 30, 36) if neg else (30, 90, 40), 1.0, "c", False, "mono")
    ctx.restore()


def hold_val(t):
    him = 0
    if t >= T_TOSS + 0.92:
        him += 1
    if t >= 16.9:
        him -= 1
    if t >= 20.2:
        him -= 50
    boss = 25 * n_arrived(t, "B") + (2000 if t >= T_MED else 0)
    ceo = 100 * n_arrived(t, "C")
    return him, boss, ceo


def door(ctx, t):
    y = FY[1]
    u = smoothstep((t - 23.0) / 0.6)
    ctx.save()
    ctx.translate(DOOR_X, y)
    ctx.set_source_rgb(0.04, 0.04, 0.06)
    ea.rrect(ctx, -34, -222, 70, 222, 4)
    ctx.fill()
    if u > 0:
        ctx.set_source_rgba(1.0, 0.85, 0.55, 0.9 * u)
        ctx.rectangle(-28, -214, 58, 214)
        ctx.fill()
    ctx.set_source_rgb(0.40, 0.26, 0.12)
    ctx.rectangle(-28, -214, 58 * (1.0 - 0.85 * u), 214)
    ctx.fill()
    ctx.restore()
    if u > 0:
        radial(ctx, (DOOR_X + 20, y - 120), 300, (255, 220, 150), 0.30 * u)


def dark_overlay(ctx, t):
    for f in (1, 2, 3):
        pw = power(f, t)
        if pw >= 1.0:
            continue
        y1 = FY[f]
        ctx.set_source_rgba(0.01, 0.01, 0.03, 0.80 * (1.0 - pw))
        ctx.rectangle(X_IN0, y1 - RH, X_IN1 - X_IN0, RH)
        ctx.fill()
        if pw < 0.2:
            bl = 0.5 + 0.5 * math.sin(t * 7.0 + f)
            radial(ctx, (X_IN0 + 90.0 + 60 * f, y1 - 380.0), 160, (255, 40, 40), 0.55 * bl)


def coins_flying(ctx, t):
    for s, dest, L, ta in COINS:
        if s <= t < ta:
            x, y = pos_at(PATH_B if dest == "B" else PATH_C, (t - s) * SPD)
            draw_coin(ctx, x, y, 8.5)


def flick_coin(ctx, t):
    t0 = T_TOSS
    if t < t0 or t >= t0 + 0.92:
        return
    u = t - t0
    sx, sy = BX + 70.0, FY[2] - 92.0
    if u < 0.2:
        k = u / 0.2
        x, y = lerp(sx, 640.0, k), lerp(sy, FY[2] + 6.0, k) - 26.0 * math.sin(math.pi * k)
    else:
        v = u - 0.2
        x, y = 640.0, FY[2] + 6.0 + 0.5 * 1800.0 * v * v
        y = min(y, FY[1] - 38.0)
    draw_coin(ctx, x, y, 9.0)


def paper_fall(ctx, t):
    for t0, label, tl in ((T_STAMP + 0.3, "FINED -1", 16.9), (19.2, "FINED -50", 20.2)):
        if t < t0:
            continue
        u = t - t0
        if u < 0.25:
            k = u / 0.25
            x, y, r = lerp(BX + 70.0, 640.0, k), lerp(FY[2] - 80.0, FY[2] + 4.0, k), 0.3 * k
        else:
            v = u - 0.25
            fall = min(v * 520.0, FY[1] - 3.0 - (FY[2] + 4.0) - 12.0)
            x, y, r = 640.0 + 16.0 * math.sin(v * 7.0), FY[2] + 4.0 + fall, 0.4 * math.sin(v * 7.0)
            if fall >= FY[1] - 3.0 - (FY[2] + 4.0) - 12.0:
                x, r = 640.0 + 22.0 * (1 if label.endswith("1") else -1) * 0.0, 0.1
        draw_paper(ctx, x, y, r, label)


def trophy_scene(ctx, t):
    """the trophy when it is not in the boss's hands"""
    if t < T_DING:
        return
    F1, F2 = FY[1], FY[2]
    if t < T_LAUNCH:
        k = ease_out_cubic(prog(t, T_DING, T_DING + 0.8))
        y = F1 - 232.0 - 34.0 * k + 34.0
        radial(ctx, (495.0, y - 36.0), 120, (255, 230, 120), 0.5 * k)
        draw_trophy(ctx, 495.0, y, 0.0, "HIM", 1.0)
        return
    if t < T_TABLE:
        u = t - T_LAUNCH
        if u < 0.3:
            k = u / 0.3
            x, y = lerp(495.0, 560.0, k), lerp(F1 - 232.0, F1 - 150.0, k)
        else:
            x, y = pos_at(PATH_T[1:], (u - 0.3) * 1300.0)
        draw_trophy(ctx, x, y + 26.0, 0.5 * math.sin(t * 20.0), "", 0.8, plate=False)
        return
    if t < 9.2:
        draw_trophy(ctx, TABLE_X, F2 - 70.0, 0.0, "HIM", 1.0)
        return
    if t < 13.7:
        return
    if t < T_TROPHY_FALL:
        draw_trophy(ctx, TABLE_X, F2 - 70.0, 0.0, "BOSS", 1.0)
        return
    if t < T_BREAK:
        u = (t - T_TROPHY_FALL) / (T_BREAK - T_TROPHY_FALL)
        x = TABLE_X + 40.0 * u
        y = F2 - 70.0 + (70.0 - 6.0) * u * u
        draw_trophy(ctx, x, y, 2.8 * u, "BOSS", 1.0)
        return
    u = t - T_BREAK
    for i in range(7):                                                   # pieces
        ang = -math.pi * (0.2 + 0.6 * hn(i + 21))
        sp = 160.0 + 120.0 * hn(i + 31)
        dx = math.cos(ang) * sp * min(u, 0.5) * 0.5
        dy = math.sin(ang) * sp * min(u, 0.5) - 0.0
        y = F2 - 8.0 + min(0.0, dy + 700.0 * u * u * 0.0)
        ctx.save()
        ctx.translate(TABLE_X + 44.0 + dx + 14.0 * i - 40.0, F2 - 8.0 - max(0.0, 40.0 * math.sin(min(u * 6.0, math.pi)) * (1.0 - hn(i + 3))))
        ctx.rotate(hn(i + 4) * 6.0)
        ctx.set_source_rgb(0.97, 0.80, 0.24)
        ctx.move_to(-8, 0)
        ctx.line_to(6, -6)
        ctx.line_to(9, 4)
        ctx.close_path()
        ctx.fill()
        ctx.restore()


def crate_scene(ctx, t):
    if t < CRATE_TRIP + 0.1:
        return
    u = t - (CRATE_TRIP + 0.1)
    sx, sy = him_x_walk(CRATE_TRIP) + 56.0, FY[1] - 70.0
    if u < 0.32:                                                        # flies at the machine
        x = lerp(sx, 424.0, u / 0.32)
        y = lerp(sy, FY[1] - 96.0, u / 0.32) - 20.0 * math.sin(math.pi * u / 0.32)
        r = 3.0 * u
    else:
        v = u - 0.32
        x = 424.0 - 120.0 * min(v / 0.45, 1.0)
        y = FY[1] - 96.0 + 0.5 * 1500.0 * v * v
        y = min(y, FY[1] - 21.0)
        if v > 0.45:
            x = 424.0 - 120.0
        r = 3.0 * 0.32 + 4.0 * min(v, 0.5)
    if x < 380.0 and u > 0.8:
        x = max(x, CRATE_REST[0] + 0.0)
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(r)
    draw_crate(ctx)
    ctx.restore()
    # sparks + smoke at the machine
    w = u - 0.3
    if 0.0 < w < 1.2:
        for i in range(16):
            ang = -math.pi * (0.1 + 0.8 * hn(i + 61))
            sp = 200 + 240 * hn(i + 71)
            ctx.set_source_rgba(1.0, 0.8, 0.3, clamp(1.0 - w / 0.7))
            ctx.arc(430 + math.cos(ang) * sp * w * 0.4, FY[1] - 130 + math.sin(ang) * sp * w * 0.4 + 500 * w * w, 3.0, 0, 2 * math.pi)
            ctx.fill()
        for i in range(5):
            ctx.set_source_rgba(0.3, 0.3, 0.34, 0.5 * (1.0 - w / 1.2))
            ctx.arc(500 + 14 * math.sin(i * 2 + t * 3), FY[1] - 232 - 90 * w - 16 * i, 14 + 14 * w, 0, 2 * math.pi)
            ctx.fill()


# ----------------------------------------------------------------------------------------------------------- bubbles
def bubbles(ctx, t):
    pb = boss_pose(t)[0]
    flipb = boss_pose(t)[1]
    hb = head_frame(pb)[3]
    hbx = -hb[0] if flipb else hb[0]
    bubble(ctx, 560.0, FY[3] - 290.0, "YOUR PROBLEM.", 17.4, 18.4, t, (-20.0, 30.0), 38)
    bubble(ctx, hbx + 60.0, hb[1] - 120.0, "YOUR PROBLEM.", 18.6, 19.9, t, (-20.0, 30.0), 38)
    ph = head_frame(him_pose(t)[0])[3]
    bubble(ctx, ph[0] + 20.0, ph[1] - 90.0, "THAT WAS MINE.", 13.65, 14.2, t, (-20.0, 30.0), 34)
    pc = ceo_pose(t)
    hc = head_frame(pc[0])[3]
    bubble(ctx, -hc[0] + 60.0, hc[1] - 110.0, "HELLO?!", 23.3, 24.4, t, (-10.0, 30.0), 38)


# ----------------------------------------------------------------------------------------------------------- camera
def sh(cx, cy, z):
    return (cx, cy, z)


F1c = lambda x0, z0, x1=None, z1=None, dy=250.0: (x0, FY[1] - dy, z0, x1 if x1 is not None else x0, FY[1] - dy, z1 if z1 is not None else z0)
F2c = lambda x0, z0, x1=None, z1=None, dy=250.0: (x0, FY[2] - dy, z0, x1 if x1 is not None else x0, FY[2] - dy, z1 if z1 is not None else z0)
F3c = lambda x0, z0, x1=None, z1=None, dy=250.0: (x0, FY[3] - dy, z0, x1 if x1 is not None else x0, FY[3] - dy, z1 if z1 is not None else z0)
WIDE = (540.0, 1050.0, 1.1, 540.0, 1060.0, 1.14)
ELEV = (CAB_X + 60.0, 0.0, 2.6, CAB_X + 60.0, 0.0, 2.6)

SHOTS = [
    (0.0, 2.0, F1c(520.0, 2.25, 500.0, 2.4)),
    (2.0, 3.5, F2c(640.0, 2.2, 640.0, 2.3)),
    (3.5, 4.4, F1c(620.0, 2.5, 640.0, 2.7, 200.0)),
    (4.4, 5.2, F3c(480.0, 2.1, 470.0, 2.25)),
    (5.2, 6.0, WIDE),
    (6.0, 7.4, F1c(500.0, 2.3, 500.0, 2.4)),
    (7.4, 8.8, WIDE),
    (8.8, 10.0, F2c(570.0, 2.3, 570.0, 2.45)),
    (10.0, 11.0, F2c(370.0, 1.9, 340.0, 1.9, 230.0)),
    (11.0, 11.9, ELEV),
    (11.9, 13.6, F3c(330.0, 2.2, 350.0, 2.3)),
    (13.6, 14.2, F1c(430.0, 2.6, 430.0, 2.7, 200.0)),
    (14.2, 16.0, F1c(400.0, 2.2, 440.0, 2.2)),
    (16.0, 17.4, F2c(590.0, 2.2, 600.0, 2.3)),
    (17.4, 18.4, F3c(500.0, 2.1, 470.0, 2.3)),
    (18.4, 19.6, F2c(600.0, 2.2, 610.0, 2.3)),
    (19.6, 20.6, F1c(480.0, 2.2, 450.0, 2.3)),
    (20.6, 21.8, F1c(420.0, 2.5, 450.0, 2.4, 220.0)),
    (21.8, 23.2, WIDE),
    (23.2, 24.4, ELEV),
    (24.4, 28.1, (1200.0, FY[1] - 300.0, 1.5, 1260.0, FY[1] - 300.0, 1.5)),
]
CUT_T = [s[0] for s in SHOTS[1:]]


def cam_of(t):
    for t0, t1, c in SHOTS:
        if t0 <= t < t1 or (t1 >= DUR and t >= t0):
            k = ease_in_out_sine(prog(t, t0, t1))
            cx0, cy0, z0, cx1, cy1, z1 = c
            if cy0 == 0.0:                                              # elevator follow
                y = cab_floor(t)
                return (cx0, y - 150.0, z0)
            return (lerp(cx0, cx1, k), lerp(cy0, cy1, k), math.exp(lerp(math.log(z0), math.log(z1), k)))
    return (540.0, 960.0, 1.0)


def shake(t):
    sx = sy = 0.0
    for tt, amp in ((CRATE_TRIP + 0.4, 10.0), (T_STAMP, 8.0), (T_BREAK, 8.0), (T_QUIT, 6.0), (22.9, 8.0)):
        if t >= tt and t - tt < 1.0:
            e = amp * math.exp(-(t - tt) * 7.0)
            sx += e * math.sin((t - tt) * 43.0)
            sy += e * math.cos((t - tt) * 37.0)
    if on(t):
        sy += 0.8 * math.sin(t * 25.0)
    return sx, sy


def dip(t):
    d = 1.0
    for tc in CUT_T:
        if abs(t - tc) < 0.05:
            d = min(d, 0.3 + 0.7 * abs(t - tc) / 0.05)
    return d


# ----------------------------------------------------------------------------------------------------------- the frame
def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    sky(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    outside(ctx, t)
    building(ctx, t)
    elevator(ctx, t)
    tubes(ctx, t)
    door(ctx, t)
    machine(ctx, t)
    jar(ctx, t)
    sack(ctx, t)
    mound(ctx, t)
    for f, v in zip((1, 2, 3), hold_val(t)):
        payslip(ctx, f, v, t)
    coins_flying(ctx, t)
    flick_coin(ctx, t)
    # characters
    ph, ex_h, held_h = him_pose(t)
    fig(ctx, ph, "him", t, ex_h, False, held_h)
    pb, flip_b, ex_b, held_b = boss_pose(t)
    fig(ctx, pb, "boss", t, ex_b, flip_b, held_b)
    pc, ex_c, _ = ceo_pose(t)
    fig(ctx, pc, "ceo", t, ex_c, True, None)
    trophy_scene(ctx, t)
    crate_scene(ctx, t)
    paper_fall(ctx, t)
    elevator_glass(ctx, t)
    dark_overlay(ctx, t)
    bubbles(ctx, t)
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.5, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    if t > T_END_TXT:
        old_lines(c2, "THEY SIT ON TOP.", "HE HELD IT UP.", ease_out_cubic(prog(t, T_END_TXT, T_END_TXT + 0.6)), ease_out_cubic(prog(t, T_END_TXT + 0.6, T_END_TXT + 1.2)))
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
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 2.6, 3.9, 4.8, 5.6, 6.6, 8.0, 9.0, 10.5, 11.4, 12.8, 13.9, 15.0, 16.2, 17.8, 19.0, 20.0, 21.0, 22.4, 23.8, 25.0, 27.5]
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
