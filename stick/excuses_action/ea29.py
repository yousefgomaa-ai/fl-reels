#!/usr/bin/env python3
"""GOOD ENOUGH vs NOT YET v2 - every movement is real CMU motion capture (ea_mocap). (our design of the 'celebrated too early' idea): two diggers in the same desert. GOOD ENOUGH finds a small golden idol on day 3,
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
import ea_mocap as MC

DUR = 30.0
NF = int(DUR * FPS)
OUT_NAME = "notyet4_60fps.mp4"
QA = "qa29"
PARTS = "parts29"

GOLD = (244, 196, 62)
GEM = (96, 206, 255)
TEAL = (38, 144, 152)
# scenes
T_S2, T_TRAIN, T_YEAR, T_REVEAL = 5.4, 12.4, 19.0, 24.0
T_FIND, T_LEAVE = 2.0, 4.1
T_BOOM = 22.5
NY_X, GE_X = 34.0, -62.0
YAW = -0.85
WALL_X = 100.0
MOUND_X = -10.0
DAYS = [(7.0, "13"), (9.2, "45"), (10.8, "87")]


def scene_of(t):
    if t < T_S2:
        return "dig1"
    if t < T_TRAIN:
        return "dig2"
    if t < 14.2:
        return "curl"
    if t < 15.8:
        return "squat"
    if t < 17.4:
        return "push"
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


def mp(name, t, x, loop=None, rate=1.0, mirror=False, yaw=None):
    return MC.mocap_view(name, t, x, 0.0, yaw=(YAW if yaw is None else yaw), loop=loop, rate=rate, mirror=mirror)


def face_front(ctx, p, expr, t):
    """the face when he looks at us (3/4 front view): symmetric eyes, brows, mouth"""
    N, up, fw, head = head_frame(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    gaze = 2.0
    ink = (28, 24, 34)
    blink = 0.0 if (t % 3.4) > 0.13 else 1.0
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(ink[0] / 255, ink[1] / 255, ink[2] / 255)
    e1, e2 = P(-5.0 + gaze, 1.5), P(5.0 + gaze, 1.5)
    ctx.set_line_width(2.4)
    if expr in ("happy", "laugh"):
        for e in (e1, e2):
            ctx.arc(e[0], e[1] + 1.5, 3.0, math.pi * 1.1, math.pi * 1.9)
            ctx.stroke()
    elif expr == "sleep" or blink:
        for e in (e1, e2):
            ctx.move_to(e[0] - 3, e[1])
            ctx.line_to(e[0] + 3, e[1])
            ctx.stroke()
    else:
        r = 3.6 if expr == "shocked" else 2.7
        for e in (e1, e2):
            ctx.arc(e[0], e[1], r, 0, 2 * math.pi)
            ctx.fill()
    ctx.set_line_width(2.2)
    if expr in ("sad", "worried"):
        ctx.move_to(*P(-9.0 + gaze, 6.0))
        ctx.line_to(*P(-2.5 + gaze, 8.5))
        ctx.move_to(*P(2.5 + gaze, 8.5))
        ctx.line_to(*P(9.0 + gaze, 6.0))
        ctx.stroke()
    elif expr in ("determined", "angry"):
        ctx.move_to(*P(-9.0 + gaze, 8.5))
        ctx.line_to(*P(-2.5 + gaze, 5.5))
        ctx.move_to(*P(2.5 + gaze, 5.5))
        ctx.line_to(*P(9.0 + gaze, 8.5))
        ctx.stroke()
    elif expr == "shocked":
        ctx.move_to(*P(-9.0 + gaze, 8.5))
        ctx.line_to(*P(-2.5 + gaze, 9.0))
        ctx.move_to(*P(2.5 + gaze, 9.0))
        ctx.line_to(*P(9.0 + gaze, 8.5))
        ctx.stroke()
    m = P(0.0 + gaze, -6.0)
    if expr == "happy":
        ctx.arc(m[0], m[1] + 1, 4.2, 0.2, math.pi - 0.2)
        ctx.stroke()
    elif expr == "laugh":
        ctx.arc(m[0], m[1], 5.2, 0, math.pi)
        ctx.close_path()
        ctx.fill()
    elif expr in ("sad", "worried"):
        ctx.arc(m[0], m[1] + 4, 4.0, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()
    elif expr == "shocked":
        ctx.arc(m[0], m[1], 3.6, 0, 2 * math.pi)
        ctx.fill()
    elif expr in ("determined", "angry"):
        ctx.move_to(m[0] - 4.5, m[1])
        ctx.line_to(m[0] + 4.5, m[1])
        ctx.stroke()
    elif expr == "sleep":
        ctx.arc(m[0], m[1], 2.3, 0, 2 * math.pi)
        ctx.stroke()
    else:
        ctx.move_to(m[0] - 3, m[1])
        ctx.line_to(m[0] + 3, m[1])
        ctx.stroke()
    ctx.restore()


def draw_face(ctx, p, ex, t, who):
    fc = p.get("facing_cam", 0.0)
    if fc > 0.25:
        face_front(ctx, p, ex, t)
    elif fc > -0.25:
        face(ctx, p, ex, t, who)


def shadow_on_wall(ctx, p, who, t, dx=-26.0, dy=-4.0, bulk=1.0):
    """his soft dark shadow thrown on the wall behind him"""
    ctx.push_group()
    ctx.save()
    ctx.translate(dx, dy)
    pp = dict(p)
    pp["bulk"] = bulk
    ea.draw_char(ctx, pp, who, t, 0.0, flat=(6, 3, 2))
    ctx.restore()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(0.30)


def wk(x, t, SL=60.0, hip=71.0, lean=0.10, lift=14.0):
    s = (x + 4000.0) / SL - 0.5
    p = flat_gait(-4000.0, 0.0, s, SL, t, hip=hip, lift=lift, lean=lean)
    p["arms"] = "swing"
    return p


# ----------------------------------------------------------------------------------------------------------- characters
def draw_ge(ctx, p, ex, t, flip=False, held=None):
    shadow_on_wall(ctx, p, "E", t)
    pp = dict(p)
    pp["skin"] = TEAL
    ea.draw_char(ctx, pp, "E", t)
    N, up, fw, head = head_frame(p)
    P = lambda f, u: (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ea.disc(ctx, head, 14.6, (240, 234, 222), 1.0, 2.3)
    draw_face(ctx, p, ex, t, "E")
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
    if held == "shovel":
        draw_shovel(ctx, p)
    if held in ("idol", "idol_up"):
        h = min((p["hN"], p["hF"]), key=lambda v: v[1]) if held == "idol_up" else ((p["hN"][0] + p["hF"][0]) / 2, (p["hN"][1] + p["hF"][1]) / 2 + 6.0)
        draw_idol(ctx, h[0], h[1] + 2.0, 1.0, t)


def draw_ny(ctx, p, ex, t, held=None, bulk=1.0, forged=False, glow=0.0):
    shadow_on_wall(ctx, p, "A", t, bulk=bulk)
    pp = dict(p)
    pp["bulk"] = bulk
    ea.draw_char(ctx, pp, "A", t)
    draw_face(ctx, p, ex, t, "A")
    if held == "shovel":
        draw_shovel(ctx, p, golden=forged, glow=glow)
    if held == "dumbbells":
        draw_dumbbells(ctx, p, t)
    if held == "slab":
        draw_slab_on_shoulders(ctx, p)
    if held == "block":
        draw_push_block(ctx, p, t)
    if held == "hammer":
        draw_hammer(ctx, p)
    N, up, fw, head = head_frame(p)
    for i in range(3):
        u = (t * 1.2 + hn(i) * 3.1 + i / 3.0) % 1.0
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.85 * (1 - u))
        ctx.arc(head[0] - 14 - 10 * u, head[1] - 10 + 38 * u * u, 2.4, 0, 2 * math.pi)
        ctx.fill()


def draw_idol(ctx, x, y, s, t):
    """the small gem (a chip of the big one)"""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    radial(ctx, (0, -10), 46.0, (140, 220, 255), 0.55)
    ctx.set_source_rgb(0.38, 0.80, 1.0)
    ctx.move_to(0, -26)
    ctx.line_to(11, -15)
    ctx.line_to(7, 0)
    ctx.line_to(-7, 0)
    ctx.line_to(-11, -15)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.65)
    ctx.move_to(0, -26)
    ctx.line_to(-4, -15)
    ctx.line_to(0, 0)
    ctx.line_to(4, -15)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.10, 0.35, 0.55)
    ctx.set_line_width(1.3)
    ctx.move_to(0, -26)
    ctx.line_to(11, -15)
    ctx.line_to(7, 0)
    ctx.line_to(-7, 0)
    ctx.line_to(-11, -15)
    ctx.close_path()
    ctx.stroke()
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- real mocap states
DIG = "079/79_04"
DIG_LOOP = (0.6, 3.1)
JOY, IDLE, WALK = "079/79_69", "079/79_73", "007/07_01"
CURL, SQUAT, PUSH, HAMMER = "079/79_93", "013/13_29", "081/81_06", "062/62_10"


def dig_clock(t):
    """accumulated digging time: normal speed at first, then the time-lapse of the days"""
    if t < T_S2:
        return t
    if t < 10.8:
        return T_S2 + 1.6 * (t - T_S2)
    return T_S2 + 1.6 * (10.8 - T_S2)


def shovel_tip(p):
    h = [p["hN"], p["hF"]]
    hu = min(h, key=lambda v: v[1])
    hl = max(h, key=lambda v: v[1])
    d = np.array(hl) - np.array(hu)
    n = np.linalg.norm(d) or 1.0
    d = d / n
    return hu, hl, d


def draw_shovel(ctx, p, golden=False, glow=0.0):
    hu, hl, d = shovel_tip(p)
    top = (hu[0] - d[0] * 22.0, hu[1] - d[1] * 22.0)
    tip = (hl[0] + d[0] * 62.0, hl[1] + d[1] * 62.0)
    ctx.set_source_rgb(0.42, 0.28, 0.14)
    ctx.set_line_width(4.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*top)
    ctx.line_to(hl[0] + d[0] * 40.0, hl[1] + d[1] * 40.0)
    ctx.stroke()
    nx, ny = -d[1], d[0]
    b0 = (hl[0] + d[0] * 38.0, hl[1] + d[1] * 38.0)
    steel = (0.30, 0.32, 0.36) if not golden else (0.78, 0.90, 1.0)
    ctx.set_source_rgb(*steel)
    ctx.move_to(b0[0] + nx * 9.0, b0[1] + ny * 9.0)
    ctx.line_to(tip[0] + nx * 8.0, tip[1] + ny * 8.0)
    ctx.curve_to(tip[0] + d[0] * 6.0, tip[1] + d[1] * 6.0, tip[0] + d[0] * 6.0, tip[1] + d[1] * 6.0, tip[0] - nx * 8.0, tip[1] - ny * 8.0)
    ctx.line_to(b0[0] - nx * 9.0, b0[1] - ny * 9.0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.4)
    ctx.set_line_width(1.2)
    ctx.move_to(b0[0] + nx * 5.0, b0[1] + ny * 5.0)
    ctx.line_to(tip[0] + nx * 4.0, tip[1] + ny * 4.0)
    ctx.stroke()
    if glow > 0.01:
        radial(ctx, tip, 40.0, (130, 210, 255), 0.6 * glow)
    return tip


def dig_pose(x, ct):
    return mp(DIG, ct, x, loop=DIG_LOOP)


def walk_pose(xw, t, speed_rate=1.15, mirror=False):
    return mp(WALK, t, xw, loop=(0.3, 1.5), rate=speed_rate, mirror=mirror)


def ge_state(t):
    """returns (pose, expression, flip, held, show)"""
    if t < T_FIND:
        return dig_pose(GE_X, t + 0.3), "determined", False, "shovel", True
    if t < T_FIND + 0.7:                                                  # stops dead, stares at the glint
        return mp(IDLE, 0.9 + (t - T_FIND) * 0.5, GE_X), "shocked", False, None, True
    if t < T_LEAVE:                                                       # the gem goes up, joy
        p = mp(JOY, 0.9 + ((t - (T_FIND + 0.7)) * 1.0) % 1.6, GE_X)
        return p, "laugh", False, "idol_up", True
    if t < 5.4:                                                           # walks off to the left with the gem
        xw = lerp(GE_X, -260.0, prog(t, T_LEAVE, 5.4))
        return walk_pose(xw, t, mirror=True), "happy", False, "idol", True
    if t < 25.6:
        return None, "", False, None, False
    if t < 27.4:                                                          # comes back, slowly
        xw = lerp(-210.0, -30.0, prog(t, 25.6, 27.4))
        return walk_pose(xw, t, 0.8), "happy", False, "idol", True
    p = mp(IDLE, 1.0 + (t - 27.4) * 0.4, -30.0)
    return p, ("shocked" if t < 28.4 else "sad"), False, ("idol" if t < 27.9 else None), True


def ny_state(t):
    """returns (pose, expression, held, bulk, extra)"""
    sc = scene_of(t)
    if sc in ("dig1", "dig2"):
        if t < 10.9:
            p = dig_pose(NY_X, dig_clock(t) + 0.4)
            ex = "determined" if t < 9.0 else "worried"
            return p, ex, "shovel", 1.0, None
        k = clamp((t - 10.9) / 1.3)
        p = mp(SQUAT, lerp(32.2, 33.15, ease_in_out_sine(k)), NY_X)
        return p, ("sleep" if k > 0.8 else "sad"), None, 1.0, None
    if sc == "curl":
        p = mp(CURL, 2.0 + (t - T_TRAIN) * 1.3, 0.0, loop=(2.0, 7.0))
        return p, "determined", "dumbbells", 1.04, None
    if sc == "squat":
        p = mp(SQUAT, 31.9 + ((t - 14.2) * 1.7) % 2.5, 0.0)
        return p, "angry", "slab", 1.06, None
    if sc == "push":
        tt = 0.6 + (t - 15.8) * 1.5
        x = -60.0 + 8.0 * (t - 15.8) * 5.0
        p = mp(PUSH, tt, x)
        return p, "determined", "block", 1.06, None
    if sc == "forge":
        p = mp(HAMMER, 1.5 + ((t - 17.4) * 1.3) % 4.5, -20.0)
        return p, "determined", "hammer", 1.06, 0.0
    if t < T_BOOM:
        rate = 1.6 if t < 21.0 else 2.0
        ct = 19.8 + rate * (t - 19.0) * 1.0
        return dig_pose(NY_X, ct), ("determined" if t < 22.0 else "angry"), "shovel", 1.10, None
    if t < T_BOOM + 1.2:
        return mp(JOY, 1.1 + (t - T_BOOM) * 0.8, NY_X), "shocked", None, 1.10, None
    return mp(IDLE, 1.0 + (t - T_BOOM - 1.2) * 0.4, NY_X), ("happy" if t > 24.4 else "shocked"), None, 1.10, None


# ----------------------------------------------------------------------------------------------------------- impacts
def _scoop_times():
    ev = []
    prev = None
    for f in range(int(T_BOOM * 100)):
        t = f / 100.0
        if t < T_S2 or 10.9 > t >= T_S2:
            ct = dig_clock(t) + 0.4
            who = "ny"
        elif T_YEAR <= t < T_BOOM:
            ct = 19.8 + (1.6 if t < 21.0 else 2.0) * (t - 19.0)
            who = "ny"
        else:
            continue
        ph = (ct - 0.6) % 2.5
        if prev is not None and prev < 0.62 <= ph:
            ev.append(t)
        prev = ph
    return ev


_SC = []


def impacts(t):
    if not _SC:
        _SC.extend(_scoop_times())
    return list(_SC)


def ge_scoops():
    out = []
    prev = None
    for f in range(int(T_FIND * 100)):
        t = f / 100.0
        ph = ((t + 0.3) + 0.0 - 0.6) % 2.5
        if prev is not None and prev < 0.62 <= ph:
            out.append(t)
        prev = ph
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
def rock(ctx, x0, x1, y0, y1, seed, base=(0.26, 0.20, 0.17)):
    """a mass of rough rock, blocky and faceted"""
    ctx.save()
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.clip()
    ctx.set_source_rgb(*base)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()
    for r in range(int((y1 - y0) / 34) + 1):
        y = y0 + r * 34.0
        x = x0 - 40.0 + 30.0 * hn(seed + r)
        k = 0
        while x < x1:
            w_ = 40.0 + 46.0 * hn(seed * 7 + r * 13 + k)
            sh_ = 0.78 + 0.5 * hn(seed * 3 + r * 5 + k + 2)
            ctx.set_source_rgba(base[0] * sh_, base[1] * sh_, base[2] * sh_, 0.95)
            ctx.move_to(x + 2, y + 2 + 4 * hn(r + k))
            ctx.line_to(x + w_ - 3, y + 3)
            ctx.line_to(x + w_ - 2 - 4 * hn(k), y + 31)
            ctx.line_to(x + 3, y + 32 - 3 * hn(r))
            ctx.close_path()
            ctx.fill()
            x += w_
            k += 1
    ctx.restore()


def mine_bg(ctx, t, tone=0.0):
    g = cairo.LinearGradient(0, -520, 0, 40)
    g.add_color_stop_rgb(0, 0.05, 0.04, 0.07)
    g.add_color_stop_rgb(1, 0.22, 0.14, 0.11)
    ctx.set_source(g)
    ctx.rectangle(-900, -900, 1800, 940)
    ctx.fill()
    rock(ctx, -900, 900, -700, 0, 3, base=(0.20, 0.15, 0.14))
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.35)
    ctx.rectangle(-900, -700, 1800, 700)
    ctx.fill()
    # timber frame
    ctx.set_source_rgb(0.34, 0.22, 0.12)
    for x in (-215, 205):
        ctx.rectangle(x - 9, -330, 18, 330)
        ctx.fill()
    ctx.rectangle(-300, -272, 640, 16)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ctx.rectangle(-300, -256, 640, 5)
    ctx.fill()
    # lanterns (they flicker, and dim for a moment each time a day goes by)
    for lx, ph in ((6.0, 0.0), (-210.0, 1.7), (230.0, 3.1)):
        fl = (0.85 + 0.15 * math.sin(t * 9.0 + ph) * math.sin(t * 5.3 + ph)) * (1.0 - 0.45 * tone)
        ctx.set_source_rgb(0.20, 0.15, 0.10)
        ctx.set_line_width(2)
        ctx.move_to(lx, -420)
        ctx.line_to(lx, -236)
        ctx.stroke()
        ctx.set_source_rgb(0.30, 0.22, 0.12)
        ea.rrect(ctx, lx - 11, -238, 22, 30, 4)
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.78, 0.35, 0.95 * fl)
        ea.rrect(ctx, lx - 8, -235, 16, 24, 3)
        ctx.fill()
        radial(ctx, (lx, -222), 320.0, (255, 170, 70), 0.36 * fl)
    # floor
    ctx.set_source_rgb(0.12, 0.09, 0.08)
    ctx.rectangle(-900, 0, 1800, 400)
    ctx.fill()
    for i in range(46):
        x = -400.0 + 800.0 * hn(i + 3)
        ctx.set_source_rgba(0.30, 0.24, 0.20, 0.9)
        ctx.move_to(x, 0)
        ctx.line_to(x + 6, -6 - 7 * hn(i))
        ctx.line_to(x + 14, -3)
        ctx.line_to(x + 16, 2)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(0.45, 0.33, 0.22, 0.4)
    ctx.set_line_width(2)
    ctx.move_to(-900, 4)
    ctx.line_to(900, 4)
    ctx.stroke()
    for i in range(30):                                                       # dust in the lantern light
        u = (t * (0.03 + 0.05 * hn(i)) + hn(i + 50)) % 1.0
        ctx.set_source_rgba(1.0, 0.85, 0.55, 0.38 * (1.0 - u))
        ctx.arc(-260.0 + 560.0 * hn(i + 20) + 8.0 * math.sin(t + i), -300.0 + 300.0 * u, 0.7 + hn(i + 70), 0, 2 * math.pi)
        ctx.fill()


def ground(ctx, t, tone=0.0):
    pass


def ruin_arch(ctx, x, h=210.0, a=1.0, tone=0.0):
    pass


def sky(ctx, t, tone=0.0):
    mine_bg(ctx, t, tone)


def crack_paths(cx_, cy_):
    return [((cx_, cy_), [(-30, -26), (-24, -70), (-44, -120), (-30, -180)]),
            ((cx_, cy_), [(26, 22), (14, 60), (44, 96)]),
            ((cx_ + 6, cy_ - 30.0), [(30, -40), (70, -70), (122, -66), (170, -110)]),
            ((cx_ + 4, cy_ + 20.0), [(40, 14), (90, 6), (140, 34)]),
            ((cx_ + 30, cy_ - 50.0), [(24, -50), (64, -80), (112, -130), (140, -180)]),
            ((cx_ + 40, cy_ + 6.0), [(20, -46), (60, -40), (96, -90), (130, -146)])]


def vein_glow(ctx, t, paths, lv, col_=(0.55, 0.88, 1.0)):
    for ci, (start, pts) in enumerate(paths):
        a = clamp((lv - ci * 0.12) / 0.3)
        if a <= 0.0:
            continue
        n = max(1, int(math.ceil(len(pts) * a)))
        path = [start] + [(start[0] + dx, start[1] + dy) for dx, dy in pts[:n]]
        for width, al in ((8.0, 0.20 * lv), (3.2, 0.6 * lv), (1.3, 0.95 * lv)):
            ctx.set_source_rgba(lerp(col_[0], 1.0, 1.0 - al), lerp(col_[1], 1.0, 1.0 - al), lerp(col_[2], 1.0, 1.0 - al * 0.2), al * (0.85 + 0.15 * math.sin(t * 4.0 + ci)))
            ctx.set_line_width(width)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.move_to(*path[0])
            for pt in path[1:]:
                ctx.line_to(*pt)
            ctx.stroke()


def pillar(ctx, t):
    pass


def ge_hole(ctx, t):
    """GOOD ENOUGH's spot on the wall: a blue glint, then a chip of gem breaks out"""
    gx, gy = GE_X + 70.0, -52.0
    if t < T_FIND + 1.2:
        k = smoothstep((t - 0.8) / 1.2)
        radial(ctx, (gx, gy), 36.0 + 20.0 * k, (120, 215, 255), 0.25 + 0.3 * k)
        ctx.set_source_rgba(0.6, 0.9, 1.0, 0.5 + 0.5 * k)
        ctx.move_to(gx - 2, gy - 8)
        ctx.line_to(gx + 9, gy + 4)
        ctx.line_to(gx, gy + 12)
        ctx.close_path()
        ctx.fill()
    if T_FIND - 0.5 < t < T_FIND + 0.5:
        k = smoothstep((t - (T_FIND - 0.5)) / 0.4) * (1.0 - smoothstep((t - (T_FIND + 0.2)) / 0.3))
        radial(ctx, (gx, gy), 80.0, (170, 225, 255), 0.5 * k)
    if t > T_FIND + 0.3:
        ctx.set_source_rgba(0.04, 0.03, 0.03, 0.9)                          # the little hole it left
        ctx.save()
        ctx.translate(gx, gy)
        ctx.scale(1.0, 0.8)
        ctx.arc(0, 0, 9.0, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()


def dune(ctx, t):
    """the wall (one continuous rock face) with NOT YET's crater: it widens with the days and blue light leaks from the cracks around it"""
    if t >= T_BOOM:
        return
    lv = crack_level(t)
    rock(ctx, -150, 760, -600, 0, 5, base=(0.32, 0.25, 0.20))
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.rectangle(-150, -600, 910, 600)
    ctx.fill()
    ge_hole(ctx, t)
    r = 8.0 + 130.0 * (0.30 * clamp(t / T_S2) * 0.25 + smoothstep((t - 5.4) / 6.0) * 0.45 + smoothstep((t - 19.0) / 3.5) * 0.55)
    cx_, cy_ = NY_X + 74.0, -64.0
    ctx.save()
    ctx.translate(cx_, cy_)
    ctx.scale(0.8, 1.0)
    gg = cairo.RadialGradient(0, 0, 0, 0, 0, r)
    gg.add_color_stop_rgba(0, 0.02, 0.03, 0.05, 1.0)
    gg.add_color_stop_rgba(0.8, 0.08, 0.07, 0.08, 1.0)
    gg.add_color_stop_rgba(1, 0.2, 0.15, 0.12, 0.0)
    ctx.set_source(gg)
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    if lv > 0.05:
        radial(ctx, (cx_ + 10, cy_), r * 2.2 + 50.0, (110, 200, 255), 0.45 * lv)
    vein_glow(ctx, t, crack_paths(cx_, cy_), lv)
    if 20.5 < t < T_BOOM:
        u = smoothstep((t - 20.5) / 1.6)
        for i in range(28):
            v = (t * (1.0 + hn(i)) + hn(i + 20)) % 1.0
            ctx.set_source_rgba(0.60, 0.50, 0.42, 0.85 * u * (1 - v))
            ctx.arc(NY_X + 20.0 + 120.0 * hn(i + 5), -300.0 + 300.0 * v, 1.4 + 1.4 * hn(i), 0, 2 * math.pi)
            ctx.fill()


def mound(ctx, t, found):
    pass


def crystal_prism(ctx, x, y, ang, w, h, tone, a=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    k = 0.5 + 0.5 * tone
    tip = h
    # left facet, right facet, the point
    ctx.set_source_rgba(0.20 * k + 0.10, 0.50 * k + 0.15, 0.95 * k, a)
    ctx.move_to(-w / 2, 0)
    ctx.line_to(-w / 2, -h * 0.78)
    ctx.line_to(0, -tip)
    ctx.line_to(0, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.35 * k + 0.15, 0.78 * k + 0.12, 1.0, a)
    ctx.move_to(0, 0)
    ctx.line_to(0, -tip)
    ctx.line_to(w / 2, -h * 0.78)
    ctx.line_to(w / 2, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.35 * a)
    ctx.move_to(-w / 2 + 3, -4)
    ctx.line_to(-w / 2 + 3, -h * 0.74)
    ctx.line_to(-w * 0.2, -h * 0.74)
    ctx.line_to(-w * 0.2, -4)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.2, 0.4, 0.9 * a)
    ctx.set_line_width(1.8)
    ctx.move_to(-w / 2, 0)
    ctx.line_to(-w / 2, -h * 0.78)
    ctx.line_to(0, -tip)
    ctx.line_to(w / 2, -h * 0.78)
    ctx.line_to(w / 2, 0)
    ctx.stroke()
    ctx.restore()


NOTCH = (34.0, -104.0)


def temple(ctx, t):
    """what the wall was hiding: a huge crystal cluster. one corner is missing a chip (the little gem GOOD ENOUGH took)"""
    if t < T_BOOM:
        return
    u = smoothstep((t - T_BOOM) / 1.0)
    radial(ctx, (300.0, -240.0), 820.0, (110, 200, 255), 0.55 * u)
    for k in range(18):                                                         # light rays
        a = -math.pi + k * math.pi / 17
        ctx.set_source_rgba(0.7, 0.9, 1.0, 0.09 * u)
        ctx.move_to(300, -140)
        ctx.arc(300, -140, 760, a, a + 0.07)
        ctx.close_path()
        ctx.fill()
    specs = [(124, 0, -0.10, 124, 330), (300, 0, 0.0, 150, 560), (180, 0, -0.30, 100, 380), (410, 0, 0.28, 110, 410), (90, 0, -0.55, 80, 280), (500, 0, 0.55, 90, 300),
             (245, 0, -0.14, 80, 470), (350, 0, 0.12, 76, 500), (40, 0, -0.78, 60, 200), (560, 0, 0.8, 70, 230)]
    for i, (x, y, ang, w, h) in enumerate(specs):
        crystal_prism(ctx, x, y, ang, w, h, 0.4 + 0.6 * hn(i + 4), 0.95)
    # the notch: a missing chip at the lower left corner
    fit = smoothstep((t - 28.3) / 0.35) if t > 28.3 else 0.0
    ctx.save()
    ctx.translate(NOTCH[0], NOTCH[1])
    ctx.set_source_rgba(0.04, 0.10, 0.22, 1.0 - fit)
    ctx.move_to(0, -26)
    ctx.line_to(11, -15)
    ctx.line_to(7, 0)
    ctx.line_to(-7, 0)
    ctx.line_to(-11, -15)
    ctx.close_path()
    ctx.fill()
    if t > 27.0:
        k = (0.5 + 0.5 * math.sin(t * 8.0)) * (1.0 - fit)
        radial(ctx, (0, -12), 50.0, (255, 255, 255), 0.55 * k * smoothstep((t - 27.0) / 0.5))
    ctx.restore()
    for i in range(34):
        a = 0.5 + 0.5 * math.sin(t * 5 + i * 2.1)
        ctx.set_source_rgba(1, 1, 1, a * u)
        sx_, sy_ = -40 + 640 * hn(i + 3), -540 + 520 * hn(i + 9)
        ctx.set_line_width(1.6)
        ctx.move_to(sx_ - 6, sy_)
        ctx.line_to(sx_ + 6, sy_)
        ctx.move_to(sx_, sy_ - 6)
        ctx.line_to(sx_, sy_ + 6)
        ctx.stroke()
    # debris and treasure dust at the base
    for i in range(30):
        x = -10.0 + 640.0 * hn(i + 7)
        ctx.set_source_rgba(0.40, 0.32, 0.26, 1.0)
        ctx.arc(x, -3.0 - 8.0 * hn(i + 2), 4.0 + 5.0 * hn(i), 0, 2 * math.pi)
        ctx.fill()


def signpost(ctx, t):
    """the counter: a wooden sign in the sand that shows the day"""
    x = -54.0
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
def boom_fx(ctx, t):
    if T_BOOM + 0.3 <= t < T_BOOM + 1.6:
        w2 = t - (T_BOOM + 0.3)
        e2 = 1.0 - w2 / 1.3
        for i in range(26):
            ang = -math.pi * (0.05 + 0.9 * hn(i + 90))
            sp = 60.0 + 260.0 * hn(i + 117)
            ctx.save()
            ctx.translate(20.0 + math.cos(ang) * sp * w2 * 0.8, -150.0 + math.sin(ang) * sp * w2 + 380.0 * w2 * w2)
            ctx.rotate(w2 * 5.0 * (hn(i + 3) - 0.5) * 4)
            ctx.set_source_rgba(0.34, 0.26, 0.20, clamp(e2 * 1.6))
            ctx.rectangle(-8 - 5 * hn(i), -6 - 4 * hn(i + 4), 16 + 10 * hn(i), 12 + 8 * hn(i + 4))
            ctx.fill()
            ctx.restore()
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
        ctx.set_source_rgba(0.40, 0.31, 0.25, clamp(e * 1.5))
        ctx.rectangle(-7 - 6 * hn(i + 8), -5 - 5 * hn(i + 9), 14 + 12 * hn(i + 8), 10 + 10 * hn(i + 9))
        ctx.fill()
        ctx.restore()
    for i in range(10):
        ctx.set_source_rgba(0.55, 0.50, 0.46, 0.35 * e)
        ctx.arc(WALL_X + 40.0 + 120.0 * w * (0.4 + hn(i)), -80.0 - 60.0 * hn(i + 4) * w, 30.0 + 70.0 * w, 0, 2 * math.pi)
        ctx.fill()
    if w < 0.18:
        radial(ctx, (WALL_X + 30.0, -100.0), 700.0, (200, 235, 255), 0.95 * (1 - w / 0.18))


# ----------------------------------------------------------------------------------------------------------- training props
def draw_dumbbells(ctx, p, t):
    for h in (p["hN"], p["hF"]):
        ctx.set_source_rgb(0.25, 0.24, 0.26)
        ctx.set_line_width(3.0)
        ctx.move_to(h[0] - 10, h[1])
        ctx.line_to(h[0] + 10, h[1])
        ctx.stroke()
        for sx in (-11, 11):
            ctx.set_source_rgb(0.52, 0.47, 0.42)
            ea.rrect(ctx, h[0] + sx - 7, h[1] - 10, 14, 20, 3)
            ctx.fill()
            ctx.set_source_rgb(0.15, 0.13, 0.12)
            ctx.set_line_width(1.2)
            ea.rrect(ctx, h[0] + sx - 7, h[1] - 10, 14, 20, 3)
            ctx.stroke()


def draw_slab_on_shoulders(ctx, p):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 52, p["pelvis"][1] - math.cos(p["lean"]) * 52)
    ctx.save()
    ctx.translate(sh[0] - 4.0, sh[1] - 12.0)
    ctx.set_source_rgb(0.52, 0.47, 0.42)
    ea.rrect(ctx, -52, -10, 104, 18, 4)
    ctx.fill()
    ctx.set_source_rgb(0.15, 0.13, 0.12)
    ctx.set_line_width(1.6)
    ea.rrect(ctx, -52, -10, 104, 18, 4)
    ctx.stroke()
    ctx.restore()


def draw_push_block(ctx, p, t):
    h = p["hN"]
    x = h[0] + 20.0
    ctx.set_source_rgb(0.56, 0.50, 0.43)
    ea.rrect(ctx, x, -62.0, 74, 62, 4)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.4)
    ctx.set_line_width(1.8)
    ea.rrect(ctx, x, -62.0, 74, 62, 4)
    ctx.stroke()
    ctx.move_to(x + 10, -42)
    ctx.line_to(x + 40, -30)
    ctx.line_to(x + 60, -50)
    ctx.stroke()
    for i in range(8):                                                      # dust dragged behind the block
        u = (t * 1.4 + hn(i)) % 1.0
        ctx.set_source_rgba(0.9, 0.78, 0.55, 0.45 * (1 - u))
        ctx.arc(x + 74 + 18 * u, -6 - 10 * u, 4 + 8 * u, 0, 2 * math.pi)
        ctx.fill()


def forge_props(ctx, p, t):
    px = p["pelvis"][0]
    ctx.set_source_rgb(0.38, 0.25, 0.16)                                    # the furnace
    ctx.rectangle(px + 80, -190, 120, 190)
    ctx.fill()
    ctx.set_source_rgb(0.10, 0.06, 0.04)
    ea.rrect(ctx, px + 96, -140, 88, 78, 10)
    ctx.fill()
    fl = 0.8 + 0.2 * math.sin(t * 17.0)
    radial(ctx, (px + 140, -100), 170.0, (255, 130, 40), 0.6 * fl)
    ctx.set_source_rgba(1.0, 0.55, 0.15, 0.9)
    ea.rrect(ctx, px + 102, -112, 76, 36, 8)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.85, 0.35, 0.9)
    ea.rrect(ctx, px + 112, -102, 56, 20, 6)
    ctx.fill()
    ctx.set_source_rgb(0.30, 0.28, 0.30)                                    # a stone anvil at hammering height
    ea.rrect(ctx, px + 36, -58, 46, 58, 5)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.5, 0.12)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(px + 40, -62)
    ctx.curve_to(px + 52, -74, px + 68, -74, px + 78, -62)
    ctx.stroke()
    radial(ctx, (px + 58, -66), 60.0, (255, 150, 60), 0.7)


def draw_hammer(ctx, p):
    hN, hF = p["hN"], p["hF"]
    dx, dy = hN[0] - hF[0], hN[1] - hF[1]
    d = math.hypot(dx, dy) or 1.0
    ux, uy = dx / d, dy / d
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
        return (12.0, -98.0, 4.6)
    if sc == "dig2":
        k = ease_in_out_sine(prog(t, T_S2, T_S2 + 1.2))
        return (lerp(12.0, 30.0, k), -98.0, 4.6)
    if sc in ("curl", "squat"):
        return (0.0, -100.0, 4.8)
    if sc == "forge":
        return (30.0, -100.0, 5.2)
    if sc == "push":
        p = ny_state(t)[0]
        return (p["pelvis"][0] + 50.0, -100.0, 5.0)
    if t < T_BOOM + 0.2:
        return (30.0, -98.0, 4.6)
    k = ease_in_out_sine(prog(t, T_BOOM + 0.6, T_REVEAL + 1.2))
    return (lerp(30.0, 160.0, k), lerp(-98.0, -215.0, k), lerp(4.6, 1.75, k))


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


CUTS = [T_S2, T_TRAIN, 14.2, 15.8, 17.4, T_YEAR, T_REVEAL]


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
        sy = H / 2 + (-180.0 - cy) * z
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
        tone = 0.0
        if T_S2 <= t < T_TRAIN:
            tone = 0.9 * (0.5 - 0.5 * math.cos((t - T_S2) * 3.2))
        sky(ctx, t, tone)
        ruin_arch(ctx, -180.0, 190.0, 1.0, tone)
        ground(ctx, t, tone)
        temple(ctx, t)
        dune(ctx, t)
        mound(ctx, t, t > T_FIND)
        signpost(ctx, t)
        ge = ge_state(t)
        if ge[4]:
            draw_ge(ctx, ge[0], ge[1], t, ge[2], ge[3])
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, held, bulk, forged=(sc == "dig3"), glow=(0.6 if sc == "dig3" else 0.0))
        hits = impacts(t)
        impact_fx(ctx, t, NY_X + 76.0, -60.0, hits, 3)
        impact_fx(ctx, t, GE_X + 72.0, -48.0, [h for h in ge_scoops()], 9)
        boom_fx(ctx, t)
        if 27.9 <= t < 28.4:
            u = smoothstep((t - 27.9) / 0.5)
            gx, gy = lerp(-8.0, NOTCH[0], u), lerp(-70.0, NOTCH[1] - 14.0, u) - 18.0 * math.sin(math.pi * u)
            draw_idol(ctx, gx, gy + 14.0, 1.0, t)
        if 28.3 <= t < 28.9:
            e = 1.0 - (t - 28.3) / 0.6
            radial(ctx, (NOTCH[0], NOTCH[1] - 12.0), 260.0, (230, 245, 255), 0.9 * e)
    elif sc == "curl":
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, held, bulk)
    elif sc == "squat":
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, held, bulk)
    elif sc == "push":
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        draw_ny(ctx, ny, ex_n, t, held, bulk)
    else:
        training_bg(ctx, t)
        ny, ex_n, held, bulk, extra = ny_state(t)
        forge_props(ctx, ny, t)
        draw_ny(ctx, ny, ex_n, t, held, bulk)
        for i in range(10):                                                   # sparks off the anvil
            u = (t * 2.4 + hn(i)) % 1.0
            ang = -math.pi * (0.15 + 0.7 * hn(i + 31))
            sp = 70.0 + 120.0 * hn(i + 3)
            ctx.set_source_rgba(1.0, 0.75, 0.3, 1 - u)
            ctx.arc(ny["pelvis"][0] + 58 + math.cos(ang) * sp * u * 0.5, -62 + math.sin(ang) * sp * u * 0.6 + 260 * u * u, 1.6, 0, 2 * math.pi)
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
        text(c2, "SAME MINE.", W / 2, 190, 80, CREAM, a, "c", True, "cond", 4.0)
        text(c2, "TWO ANSWERS.", W / 2, 276, 80, GOLD, a, "c", True, "cond", 4.0)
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
