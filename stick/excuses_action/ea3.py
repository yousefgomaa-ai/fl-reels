#!/usr/bin/env python3
"""EXCUSES vs ACTION - THREE CHALLENGES (stairs / river / weight), 12 s each, 36 s, 60 fps, silent.
Built on ea.py (rig, IK, cel-shaded stickmen, stairs challenge). Channel handle @Two_PathsStories at the TOP.

  python3 ea3.py stills [t ...]     QA stills -> qa/
  python3 ea3.py motion             QA motion report
  python3 ea3.py render             12 parts in parallel -> excuses_action_60fps.mp4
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
from ea import (W, H, FPS, HERE, WHITE, GOLD, RED, GREY, CREAM, SAND, INK, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp,
                hn, ik2, draw_char, radial, col, text, text_w, rrect, light_cone, disc, HIP_H)

CH = 12.0
CH_LENS = [12.0, 12.0, 12.0]                 # chapter lengths (ea4 shortens the first two)
HDR_OLD = None                                # [(line 1, line 2), ...] per chapter: the old-system serif header (cream line, gold line) instead of the marker words
END_CARD = None                               # (line 1, line 2): the old-system black end card (cream line, gold line) replaces the win text
END_GOLD = (232, 190, 86)
HDR_APPEAR = 0.7                              # when the chapter header shows up, after the top is reached


def ch_starts():
    return [0.0, CH_LENS[0], CH_LENS[0] + CH_LENS[1], CH_LENS[0] + CH_LENS[1] + CH_LENS[2]]


def chapter_of(t):
    st = ch_starts()
    idx = 0 if t < st[1] else (1 if t < st[2] else 2)
    return idx, t - st[idx]
DUR = 36.0
NF = int(DUR * FPS)
WATERMARK = ea.WATERMARK
NAME_E, NAME_A = "EXCUSES", "ACTION"          # overridden by the other videos
WIN_WORDS = ("ACTION", "WINS")
OUT_NAME = "excuses_action_60fps.mp4"


# ================================================================== shared pieces
def cam_from(keys, targets, t):
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    pa, pb = targets(a[1], t), targets(b[1], t)
    cx, cy = lerp(pa[0] + a[4], pb[0] + b[4], k), lerp(pa[1] + a[5], pb[1] + b[5], k)
    z = math.exp(lerp(math.log(a[2]), math.log(b[2]), k))
    if a[1] != b[1] and a[1] in ("A", "E") and b[1] in ("A", "E"):
        z *= 1.0 - 0.80 * math.sin(math.pi * k)
    rot = math.radians(lerp(a[3], b[3], k))
    cx += 3.0 / z * math.sin(t * 1.3) + 2.0 / z * math.sin(t * 2.9)
    cy += 3.0 / z * math.sin(t * 1.7 + 1.0)
    return cx, cy, z, rot


def shake_of(t, events):
    sx = sy = 0.0
    for te, amp in events:
        if t >= te:
            e = amp * math.exp(-(t - te) * 6.0)
            sx += e * math.sin((t - te) * 41.0 + te)
            sy += e * math.cos((t - te) * 37.0 + te * 2)
    return sx, sy


def with_shake(c, t, events):
    sx, sy = shake_of(t, events)
    return (c[0], c[1], c[2], c[3], sx, sy)


def begin_world(ctx, cam):
    cx, cy, z, rot, sx, sy = cam
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.rotate(rot)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


def dim_lanes(ctx, cam, pa_x, pe_x, rectE, rectA, fin=1.0):
    """automatic lane focus: the lane the camera is moving away from dims"""
    ex, ax = pe_x, pa_x
    wa = smoothstep(clamp((cam[0] - ex) / (ax - ex))) if ax != ex else 0.5
    for (r, d) in ((rectE, 0.5 * wa * fin), (rectA, 0.5 * (1 - wa) * fin)):
        if d > 0.01:
            ctx.set_source_rgba(0.02, 0.02, 0.04, d)
            ctx.rectangle(*r)
            ctx.fill()


def particles_generic(ctx, t, who, pel, head, fat, aura_v, t_top):
    if who != "A":
        return
    if fat > 0.2:
        for i in range(14):
            age = (t - (i * 0.37 + hn(i) * 0.2)) % 2.6
            if age < 0.9:
                px = head[0] + (hn(i + 3) - 0.5) * 18 - age * 22
                py = head[1] - 6 + age * 20 + 0.5 * 420 * age * age
                ctx.set_source_rgba(0.75, 0.88, 1.0, 0.8 * (1 - age / 0.9) * fat)
                ctx.arc(px, py, 2.4, 0, 2 * math.pi)
                ctx.fill()
    if aura_v > 0.25:
        for i in range(34):
            ph = (t * (0.5 + 0.5 * hn(i)) + hn(i + 20)) % 1.0
            px = pel[0] + (hn(i + 40) - 0.5) * 170 + 24 * math.sin(t * 4 + i)
            py = pel[1] + 70 - ph * 300
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(1.0, 0.25 + 0.3 * (1 - ph), 0.1, (1 - ph) * aura_v)
            ctx.arc(px, py, 2.2 + 2 * hn(i + 7), 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
    if t >= t_top:
        age = t - t_top
        for i in range(60):
            ang = hn(i) * 2 * math.pi
            v = 120 + 380 * hn(i + 80)
            px = pel[0] + math.cos(ang) * v * age * 0.9
            py = pel[1] - 40 + math.sin(ang) * v * age * 0.9 + 0.5 * 600 * age * age
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(0.62, 1.0, 0.82, max(0.0, 1 - age / 1.6))
            ctx.arc(px, py, 3.0, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()


def aura_draw(ctx, pel, a):
    if a > 0.02:
        radial(ctx, (pel[0], pel[1] - 30), 140 + 260 * a, (255, 40, 30), 0.55 * a)
        radial(ctx, (pel[0], pel[1] - 30), 70 + 100 * a, (255, 120, 60), 0.35 * a)


# ================================================================== challenge 2: RIVER
RS = 110.0
NHOP = 9                              # hops from the start platform (stone 0) to the far bank (stone 9)
YA, YE = 0.0, -330.0                  # lane floors: ACTION in front, EXCUSES behind
R_SLOW_AT, R_SLOW_K = 8.4, 0.35
R_TOP = R_SLOW_AT + (8.95 - R_SLOW_AT) / R_SLOW_K


def r_tau(t):
    return t if t < R_SLOW_AT else R_SLOW_AT + R_SLOW_K * (t - R_SLOW_AT)


R_KEYS = [(0.0, 0.0), (8.4, 8.0), (8.95, 9.0)]


def r_s(t):
    x = r_tau(t)
    for (t0, s0), (t1, s1) in zip(R_KEYS, R_KEYS[1:]):
        if x <= t1:
            return lerp(s0, s1, (x - t0) / (t1 - t0))
    return float(NHOP)


def r_fat(t):
    return smoothstep((t - 2.0) / 5.0)


def r_aura(t):
    a = 0.6 * smoothstep((t - 2.5) / 6.0)
    return lerp(a, 1.0, smoothstep((t - R_TOP) / 0.8)) if t >= R_TOP else a


def stand_pose(x, y, lean, arms, breath, kind="stand", slump=0.0):
    return dict(pelvis=(x, y - 76.0), fL=(x - 7, y - 3), fR=(x + 10, y - 3), plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind=kind,
                arms=arms, slump=slump, breath=breath)


def hop_pose(y, s, t):
    n = int(math.floor(s))
    c = s - n
    xa, xb = n * RS, (n + 1) * RS
    stand_h = 72.0
    if c < 0.30:
        k = c / 0.30
        crouch = 12 * (1 - smoothstep(k / 0.5)) + 15 * smoothstep((k - 0.6) / 0.4)
        pel = (xa, y - stand_h + crouch)
        return dict(pelvis=pel, fL=(xa - 7, y - 3), fR=(xa + 10, y - 3), plL=True, plR=True, lean=math.radians(14 + 6 * smoothstep((k - 0.5) / 0.5)),
                    swing=0.0, c=c, kind="climb", arms="swing" if k < 0.6 else "hang", slump=0.0, breath=math.sin(t * 6))
    cp = (c - 0.30) / 0.70
    x = lerp(xa, xb, cp)
    apex = 66.0
    yy = y - stand_h + lerp(15.0, 12.0, cp) - 4 * apex * cp * (1 - cp)
    cu = min(cp / 0.9, 1.0)                                         # the feet arrive first and the body settles after
    lift = 36.0 * math.sin(math.pi * cu)
    fx0 = lerp(xa, xb, smoothstep(cu))
    fL = (fx0 - 7 + 6 * math.sin(math.pi * cu), y - 3 - lift)
    fR = (fx0 + 10 + 10 * math.sin(math.pi * cu), y - 3 - lift * 0.8)
    land = cu >= 1.0
    return dict(pelvis=(x, yy), fL=fL, fR=fR, plL=land, plR=land, lean=math.radians(22 - 12 * cp), swing=0.0, c=c, kind="climb", arms="jump",
                slump=0.0, breath=math.sin(t * 6))


def rig_A_river(t):
    s = r_s(t)
    fat = r_fat(t)
    if t >= R_TOP:
        x = NHOP * RS
        k = smoothstep((t - R_TOP) / 0.5)
        g = stand_pose(x, YA, math.radians(-4), "victory", math.sin(t * 6))
        end = hop_pose(YA, NHOP - 0.0001, t)
        kb = smoothstep((t - R_TOP) / 0.35)
        py = lerp(end["pelvis"][1], YA - 82, kb) - 6 * abs(math.sin((t - R_TOP) * 7)) * k
        g["pelvis"] = (x, py)
        g["lean"] = lerp(end["lean"], g["lean"], kb)
        return g
    g = hop_pose(YA, min(s, NHOP - 0.0001), t)
    tr = fat * 1.4
    g["pelvis"] = (g["pelvis"][0] + tr * math.sin(t * 53.0), g["pelvis"][1] + tr * math.sin(t * 61.0) * 0.8)
    g["lean"] += math.radians(10 * fat)
    return g


R_E_PLAN = [(0.0, 3.0, "stand"), (3.0, 5.2, "shrug"), (5.2, 5.8, "tosit"), (5.8, 99.0, "sit")]


def rig_E_river(t):
    br = math.sin(t * 2.2)
    xe = -34.0
    for t0, t1, kind in R_E_PLAN:
        if t0 <= t < t1:
            k = prog(t, t0, t1)
            break
    if kind == "stand":
        return stand_pose(xe, YE, math.radians(8), "hang", br)
    if kind == "shrug":
        return stand_pose(xe, YE, math.radians(2), "shrug", br)
    slump = smoothstep((t - 7.0) / 3.0)
    sit = dict(pelvis=(xe + 6, YE - 12), fL=(xe + 38, YE + 38), fR=(xe + 46, YE + 44), plL=False, plR=False, lean=math.radians(22 + 40 * slump),
               swing=0.0, c=0.0, kind="sit", arms="knees", slump=slump, breath=br)
    if kind == "sit":
        return sit
    base = stand_pose(xe, YE, math.radians(2), "hang", br)
    kk = smoothstep(k)
    out = dict(sit)
    for key in ("pelvis", "fL", "fR"):
        out[key] = (lerp(base[key][0], sit[key][0], kk), lerp(base[key][1], sit[key][1], kk))
    out["lean"] = lerp(base["lean"], sit["lean"], kk)
    out["arms"] = "knees" if kk > 0.5 else "hang"
    out["plL"] = out["plR"] = False
    return out


R_SURR = lambda t: smoothstep((t - 5.2) / 2.4)
R_BUB = [("E", 0.3, 2.3, ["TOO", "COLD"], 1), ("A", 2.4, 3.6, ["JUST", "JUMP"], 1), ("E", 3.2, 4.9, ["NOT", "YET"], 1), ("A", 5.2, 6.4, ["ONE", "MORE"], 1),
         ("E", 6.0, 7.8, ["MAYBE", "TOMORROW"], 1)]
R_CAM = [(0.0, "A", 2.7, 0, 70, -45), (0.9, "A", 2.6, 0, 70, -45), (1.5, "E", 3.0, 0, 50, -40), (2.5, "E", 3.0, 0, 50, -40), (3.3, "A", 2.5, 0, 70, -45),
         (4.9, "A", 2.6, 0, 70, -45), (5.6, "E", 3.1, -4, 40, -40), (7.8, "E", 3.4, -6, 40, -40), (8.5, "A", 2.7, 0, 70, -45),
         (R_TOP - 0.6, "A", 3.2, 0, 60, -50), (R_TOP + 0.3, "A", 3.3, 0, 20, -60), (R_TOP + 1.3, "wide", 0.55, 0, 0, 0), (12.0, "wide", 0.50, 0, 0, 0)]


def r_target(name, t):
    if name == "wide":
        return (NHOP * RS / 2 + 40, -200.0)
    return (rig_A_river(t) if name == "A" else rig_E_river(t))["pelvis"]


def cam_river(t):
    return with_shake(cam_from(R_CAM, r_target, t), t, [(7.6, 10.0), (R_TOP, 16.0)])


T_LAND = []


def _land_times():
    out, q = [], 0.0
    for i in range(NHOP + 2):
        while r_s(q) < i + 1 and q < 40:
            q += 0.01
        out.append(q)
    return out


T_LAND = _land_times()


def sky_river(ctx, t, cam):
    ea.sky_and_city(ctx, t, (cam[0], 0.0, cam[2], cam[3], 0, 0))


def draw_river(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_river(t), rig_A_river(t)
    top, bot = YE - 120, 800
    g = cairo.LinearGradient(0, top, 0, bot)
    g.add_color_stop_rgb(0, 0.04, 0.07, 0.13)
    g.add_color_stop_rgb(1, 0.01, 0.02, 0.05)
    ctx.set_source(g)
    ctx.rectangle(-1500, top, 4200, bot - top)
    ctx.fill()
    # city lights and the moon laid on the water, rippling
    for i in range(70):
        x = -400 + hn(i) * 1700
        y = top + 30 + hn(i + 5) * 380
        w = 6 + 20 * hn(i + 9)
        ctx.set_source_rgba(1.0, 0.8, 0.45, 0.10 + 0.10 * hn(i + 3))
        ctx.rectangle(x + 6 * math.sin(t * 1.3 + i), y, w, 2)
        ctx.fill()
    for i in range(36):
        y = top + 12 + i * 22 + 4 * math.sin(t * 0.9 + i)
        ctx.set_source_rgba(0.5, 0.6, 0.9, 0.05 + 0.04 * (i % 3))
        ctx.rectangle(-1000, y, 3200, 1.6)
        ctx.fill()
    # banks
    for (x0, x1) in ((-1500, 30.0), (NHOP * RS - 36, 2600)):
        for yy, lane in ((YE, "E"), (YA, "A")):
            pass
        gg = cairo.LinearGradient(0, YE - 30, 0, 800)
        gg.add_color_stop_rgb(0, 0.20, 0.21, 0.30)
        gg.add_color_stop_rgb(1, 0.06, 0.06, 0.10)
        ctx.set_source(gg)
        ctx.rectangle(x0, YE - 14, x1 - x0, 1200)
        ctx.fill()
        ctx.set_source_rgba(0.62, 0.66, 0.82, 0.55)
        ctx.set_line_width(3)
        for yy in (YE - 14, YA - 12):
            ctx.move_to(x0, yy)
            ctx.line_to(x1, yy)
            ctx.stroke()
    # the stepping stones, one row per lane; ACTION's stones light up once stepped on
    for lane, y in (("E", YE), ("A", YA)):
        for i in range(1, NHOP):
            x = i * RS
            glow = 0.0
            if lane == "A" and t > T_LAND[i - 1]:
                age = t - T_LAND[i - 1]
                glow = 0.40 + 0.60 * math.exp(-age * 2.2)
            ctx.save()
            ctx.translate(x, y + 6)
            gs = cairo.LinearGradient(0, -12, 0, 14)
            gs.add_color_stop_rgb(0, 0.34, 0.37, 0.50)
            gs.add_color_stop_rgb(1, 0.10, 0.11, 0.17)
            ctx.set_source(gs)
            ctx.scale(1.0, 0.30)
            ctx.arc(0, 0, 40, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
            if glow > 0.01:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                ctx.translate(x, y + 2)
                ctx.scale(1.0, 0.30)
                gg = cairo.RadialGradient(0, 0, 0, 0, 0, 52)
                gg.add_color_stop_rgba(0, *col(GOLD, 0.5 * glow))
                gg.add_color_stop_rgba(1, *col(GOLD, 0.0))
                ctx.set_source(gg)
                ctx.arc(0, 0, 52, 0, 2 * math.pi)
                ctx.fill()
                ctx.restore()
            # splash rings where ACTION landed
            if lane == "A" and 0 <= t - T_LAND[i - 1] < 0.8:
                age = t - T_LAND[i - 1]
                ctx.save()
                ctx.translate(x, y + 10)
                ctx.scale(1.0, 0.25)
                ctx.set_source_rgba(0.8, 0.9, 1.0, 0.7 * (1 - age / 0.8))
                ctx.set_line_width(3)
                ctx.arc(0, 0, 30 + 90 * age, 0, 2 * math.pi)
                ctx.stroke()
                ctx.restore()
    # EXCUSES' lane
    light_cone(ctx, "E", rE, 1.0 if t < 4.6 else 0.0 if t > 7.8 else lerp(1.0, 0.2, prog(t, 4.6, 7.8)) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 31) * math.sin(t * 17))))
    pe = draw_char(ctx, rE, "E", t, tint=R_SURR(t))
    # the far-bank beacon
    bx = NHOP * RS + 140
    radial(ctx, (bx, YA - 40), 300, GOLD, 0.30 + 0.35 * smoothstep(t / 9))
    light_cone(ctx, "A", rA, 1.0)
    a = r_aura(t)
    aura_draw(ctx, rA["pelvis"], a)
    pa = draw_char(ctx, rA, "A", t)
    particles_generic(ctx, t, "A", rA["pelvis"], pa["head"], r_fat(t), a, R_TOP)
    # rain
    for i in range(80):
        ph = (t * 1.6 * (0.8 + 0.4 * hn(i)) + hn(i + 4)) % 1.0
        x = cam[0] - 420 + hn(i + 8) * 900 - ph * 80
        y = cam[1] - 600 + ph * 1200
        ctx.set_source_rgba(0.7, 0.8, 1.0, 0.22 * smoothstep((t - 3.0) / 3.0))
        ctx.set_line_width(1.6)
        ctx.move_to(x, y)
        ctx.line_to(x - 10, y + 36)
        ctx.stroke()
    cxE, cxA = -34.0, NHOP * RS / 2
    dim_lanes(ctx, cam, rA["pelvis"][0] if False else 600.0, -34.0, (-1500, YE - 200, 4200, 330), (-1500, YA - 190, 4200, 330), 1 - smoothstep(prog(t, R_TOP + 0.3, R_TOP + 1.3)))
    ctx.restore()
    return pe, pa


# ================================================================== challenge 3: WEIGHT
XE, XA = -420.0, 420.0
W_REPS = [(0.0, 1.30, 40), (1.30, 2.55, 60), (2.55, 3.85, 80), (3.85, 5.30, 100), (5.30, 7.00, 140), (7.00, 9.9, 180)]   # (start, end, kg)
W_SLOW_AT = 7.0
W_TOP = 9.9
W_DROP = 10.05


def w_phase(t):
    for i, (t0, t1, kg) in enumerate(W_REPS):
        if t0 <= t < t1:
            return i, (t - t0) / (t1 - t0), kg
    return len(W_REPS) - 1, 1.0, W_REPS[-1][2]


def w_depth(p, heavy):
    if p < 0.22:
        return smoothstep(p / 0.22)
    if p < 0.32:
        return 1.0
    if p < 0.86:
        x = (p - 0.32) / 0.54
        return 1.0 - (x ** (1.0 + 0.6 * heavy)) * (3 - 2 * x) if False else 1.0 - ease_in_out_sine(x)
    return 0.0


def lift_pose(x0, y, d, tremor, t, hold_bar=True):
    """deadlift: feet planted, hips hinge, arms straight down: the bar is the hands"""
    py = y - lerp(78.0, 56.0, d)
    lean = math.radians(lerp(8.0, 62.0, d))
    px = x0 - 14.0 * d
    N = (px + math.sin(lean) * 55, py - math.cos(lean) * 55)
    dirN = (math.sin(lean), -math.cos(lean))
    sh = (N[0] - dirN[0] * 5, N[1] - dirN[1] * 5)
    reach = (ea.UPPER + ea.FORE) * 0.985
    hN, hF = (sh[0] + 3, sh[1] + reach), (sh[0] - 1, sh[1] + reach)
    tx, ty = tremor * math.sin(t * 57.0), tremor * math.sin(t * 43.0)
    return dict(pelvis=(px + tx, py + ty), fL=(x0 - 12, y - 3), fR=(x0 + 8, y - 3), plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind="lift",
                arms="given", hN=hN, hF=hF, slump=0.0, breath=math.sin(t * 6))


def rig_A_weight(t):
    if t >= W_TOP:
        k = smoothstep((t - W_TOP) / 0.4)
        base = lift_pose(XA, 0.0, 0.0, 0.0, t)
        base["arms"] = "victory" if k > 0.3 else "given"
        base["pelvis"] = (base["pelvis"][0], base["pelvis"][1] - 4 * abs(math.sin((t - W_TOP) * 7)) * k)
        base["lean"] = math.radians(-4 * k + 8 * (1 - k))
        return base
    i, p, kg = w_phase(t)
    heavy = i / (len(W_REPS) - 1)
    if i == len(W_REPS) - 1:                                        # the last, heaviest lift: slow motion
        p = clamp((t - W_SLOW_AT) / (W_TOP - W_SLOW_AT))
    d = w_depth(p, heavy)
    return lift_pose(XA, 0.0, d, 0.4 + 2.2 * heavy * (1 - d) * 0.6 + 1.2 * heavy, t)


def rig_E_weight(t):
    br = math.sin(t * 2.2)
    if t < 0.5:
        d = 0.0
        d = smoothstep(t / 0.5) * 0.0
    if t < 0.9:
        return lift_pose(XE, 0.0, smoothstep(t / 0.9), 0.0, t)
    if t < 2.7:                                                     # he grips the bar and strains; it never leaves the floor
        return lift_pose(XE, 0.0, 0.97 - 0.02 * abs(math.sin(t * 5.0)), 1.2 + 1.4 * smoothstep((t - 0.9) / 1.0), t)
    if t < 3.4:
        return lift_pose(XE, 0.0, 0.97 * (1 - smoothstep((t - 2.7) / 0.7)), 0.0, t)
    slump = smoothstep((t - 5.0) / 3.0)
    sit = dict(pelvis=(XE - 150, -10), fL=(XE - 118, -3), fR=(XE - 104, -3), plL=True, plR=True, lean=math.radians(24 + 44 * slump), swing=0.0, c=0.0,
               kind="sit", arms="knees", slump=slump, breath=br)
    if t >= 4.0:
        return sit
    base = lift_pose(XE, 0.0, 0.0, 0.0, t)
    kk = smoothstep((t - 3.4) / 0.6)
    out = dict(sit)
    for key in ("pelvis", "fL", "fR"):
        out[key] = (lerp(base[key][0], sit[key][0], kk), lerp(base[key][1], sit[key][1], kk))
    out["lean"] = lerp(base["lean"], sit["lean"], kk)
    out["arms"] = "knees" if kk > 0.5 else "hang"
    out["plL"] = out["plR"] = False
    return out


def barbell(ctx, hand, plates, tint, floor_y, fixed_x=None):
    """the bar sits in the hands (so it can never float away); plates are stacked on both ends"""
    bx, by = (fixed_x if fixed_x is not None else hand[0]), hand[1]
    ctx.set_source_rgba(0.62, 0.64, 0.72, 1)
    ctx.set_line_width(6)
    ctx.move_to(bx - 120 - 8 * plates, by)
    ctx.line_to(bx + 120 + 8 * plates, by)
    ctx.stroke()
    for sg in (-1, 1):
        for k in range(plates):
            x = bx + sg * (62 + 8.5 * k)
            h = 54 - 1.5 * k
            c = shade2(tint, 1.0 - 0.05 * k)
            rrect(ctx, x - 4, by - h / 2, 8, h, 3)
            ctx.set_source_rgb(*[v / 255 for v in c])
            ctx.fill_preserve()
            ctx.set_source_rgba(0, 0, 0, 0.7)
            ctx.set_line_width(1.6)
            ctx.stroke()


def shade2(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def plates_for(kg):
    return max(1, (kg - 20) // 20)


R_BUB_W = [("E", 0.2, 2.4, ["NO", "MOOD"], 1), ("A", 2.3, 3.6, ["ADD", "MORE"], 1), ("E", 2.7, 4.3, ["TOO", "HEAVY"], 1), ("A", 5.6, 6.9, ["ONE", "MORE"], 1),
           ("E", 5.0, 6.8, ["MAYBE", "TOMORROW"], 1)]
W_CAM = [(0.0, "A", 2.7, 0, 0, -50), (0.9, "A", 2.7, 0, 0, -50), (1.6, "E", 3.0, 0, 0, -45), (4.2, "E", 3.0, 0, 0, -45), (5.0, "A", 2.7, 0, 0, -50),
         (6.6, "A", 2.9, 0, 0, -50), (7.2, "E", 3.1, -4, 0, -45), (8.0, "E", 3.1, -5, 0, -45), (8.6, "A", 3.0, 0, 0, -55), (W_TOP - 0.4, "A", 3.4, 0, 0, -60),
         (W_TOP + 0.5, "A", 3.4, 0, 0, -65), (W_TOP + 1.3, "wide", 0.95, 0, 0, 0), (12.0, "wide", 0.90, 0, 0, 0)]


def w_target(name, t):
    if name == "wide":
        return (0.0, -150.0)
    return (rig_A_weight(t) if name == "A" else rig_E_weight(t))["pelvis"]


def cam_weight(t):
    return with_shake(cam_from(W_CAM, w_target, t), t, [(W_DROP, 20.0)])


def w_aura(t):
    a = 0.6 * smoothstep((t - 2.0) / 7.0)
    return lerp(a, 1.0, smoothstep((t - W_TOP) / 0.8)) if t >= W_TOP else a


def sky_weight(ctx, t, cam):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.02, 0.02, 0.04)
    g.add_color_stop_rgb(1, 0.07, 0.06, 0.10)
    ctx.set_source(g)
    ctx.paint()


def draw_weight(ctx, t, cam):
    begin_world(ctx, cam)
    rE, rA = rig_E_weight(t), rig_A_weight(t)
    # the gym: back wall with two night windows, ceiling strips, a floor with a mat
    gw = cairo.LinearGradient(0, -900, 0, 0)
    gw.add_color_stop_rgb(0, 0.05, 0.05, 0.09)
    gw.add_color_stop_rgb(1, 0.09, 0.09, 0.14)
    ctx.set_source(gw)
    ctx.rectangle(-1400, -900, 2800, 900)
    ctx.fill()
    for wx in (-760, 120):
        gwin = cairo.LinearGradient(0, -700, 0, -260)
        gwin.add_color_stop_rgb(0, 0.05, 0.07, 0.16)
        gwin.add_color_stop_rgb(1, 0.25, 0.16, 0.20)
        ctx.set_source(gwin)
        ctx.rectangle(wx, -700, 640, 440)
        ctx.fill()
        for j in range(60):
            ctx.set_source_rgba(1, 0.82, 0.45, 0.35 + 0.3 * hn(j + wx))
            ctx.rectangle(wx + 10 + hn(j + 1 + wx) * 610, -520 + hn(j + 7 + wx) * 250, 6, 9)
            ctx.fill()
        ctx.set_source_rgb(0.02, 0.02, 0.04)
        ctx.set_line_width(10)
        ctx.rectangle(wx, -700, 640, 440)
        ctx.stroke()
        ctx.move_to(wx + 320, -700)
        ctx.line_to(wx + 320, -260)
        ctx.stroke()
    for i in range(8):                                              # ceiling strip lights
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.55, 0.65, 1.0, 0.45)
        ctx.rectangle(-1100 + i * 300, -860, 140, 6)
        ctx.fill()
        ctx.restore()
    gf = cairo.LinearGradient(0, 0, 0, 500)
    gf.add_color_stop_rgb(0, 0.14, 0.14, 0.20)
    gf.add_color_stop_rgb(1, 0.04, 0.04, 0.07)
    ctx.set_source(gf)
    ctx.rectangle(-1400, 0, 2800, 900)
    ctx.fill()
    ctx.set_source_rgba(0.62, 0.66, 0.82, 0.5)
    ctx.set_line_width(3)
    ctx.move_to(-1400, 0)
    ctx.line_to(1400, 0)
    ctx.stroke()
    for xc in (XE, XA):                                             # a lifting mat under each lifter
        ctx.set_source_rgba(0.10, 0.10, 0.15, 0.95)
        ctx.rectangle(xc - 210, 0, 420, 60)
        ctx.fill()
    # decor: plate racks at the back
    for rx in (-1000, 1000):
        ctx.set_source_rgb(0.12, 0.12, 0.18)
        ctx.rectangle(rx - 70, -300, 140, 300)
        ctx.fill()
        for j in range(5):
            ctx.set_source_rgb(0.20, 0.21, 0.28)
            ctx.arc(rx, -250 + j * 55, 24, 0, 2 * math.pi)
            ctx.fill()
    # lane E: his bar stays on the floor
    i_, p_, kgA = w_phase(t)
    light_cone(ctx, "E", rE, 1.0 if t < 4.8 else 0.0 if t > 7.6 else lerp(1.0, 0.2, prog(t, 4.8, 7.6)) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(t * 31) * math.sin(t * 17))))
    barbell(ctx, (XE + 8, -26), 1, (96, 98, 112), 0.0, fixed_x=XE + 8) if t >= 3.2 or rE["kind"] != "lift" else None
    pe = draw_char(ctx, rE, "E", t, tint=smoothstep((t - 5.0) / 2.4))
    if rE["kind"] == "lift":
        h = rE["hN"]
        barbell(ctx, h, 1, (96, 98, 112), 0.0)
    # lane A
    light_cone(ctx, "A", rA, 1.0)
    a = w_aura(t)
    aura_draw(ctx, rA["pelvis"], a)
    kg = kgA if t < W_TOP else W_REPS[-1][2]
    pl = plates_for(kg)
    if t < W_DROP:
        hand = rA["hN"] if rA["arms"] == "given" else (XA + 8, -26)
        barbell(ctx, hand, pl, (255, 200, 60), 0.0)
    else:                                                           # the bar is dropped: a thud, dust, shake
        age = t - W_DROP
        by = lerp(-80.0, -26.0, ease_in_cubic(clamp(age / 0.16))) - 8 * max(0.0, math.sin(clamp(age - 0.16, 0, 0.3) * 10)) * (age > 0.16)
        barbell(ctx, (XA + 8, by), pl, (255, 200, 60), 0.0, fixed_x=XA + 8)
        if age < 0.9:
            for j in range(10):
                ctx.set_source_rgba(0.7, 0.7, 0.8, 0.30 * (1 - age / 0.9))
                ctx.arc(XA + 8 + (j - 4.5) * 40 * (0.3 + age), -6 - 20 * age * (1 + hn(j)), 10 + 26 * age, 0, 2 * math.pi)
                ctx.fill()
    pa = draw_char(ctx, rA, "A", t)
    fat = smoothstep((t - 1.0) / 5.0)
    particles_generic(ctx, t, "A", rA["pelvis"], pa["head"], fat, a, W_TOP)
    dim_lanes(ctx, cam, XA, XE, (XE - 600, -950, 1200, 1100), (XA - 600, -950, 1200, 1100), 1 - smoothstep(prog(t, W_TOP + 0.3, W_TOP + 1.3)))
    ctx.restore()
    return pe, pa


# ================================================================== orchestrator
class Chal:
    def __init__(self, name, cam, sky, world, bubbles, counter, post_k, t_top, header, grade=None):
        self.grade = grade
        self.name, self.cam, self.sky, self.world, self.bubbles, self.counter, self.post_k, self.t_top, self.header = name, cam, sky, world, bubbles, counter, post_k, t_top, header


def stairs_counter(u):
    return ("DAY", str(ea.day_of(u)))


def river_counter(u):
    n = int(min(NHOP, math.floor(r_s(u) + 1e-6)))
    return ("STONE", f"{n}/{NHOP}")


def weight_counter(u):
    i, p, kg = w_phase(min(u, W_TOP - 1e-3))
    if u >= W_TOP:
        kg = W_REPS[-1][2]
    return ("KG", str(kg))


def stairs_world(ctx, t, cam):
    return ea.draw_world(ctx, t, cam)


CHS = [
    Chal("stairs", ea.camera, ea.sky_and_city, stairs_world, ea.BUBBLES, stairs_counter, lambda u: 0.6 + 0.5 * ea.aura(u), ea.T_TOP,
         (["ONE", "STEP", "EVERY", "DAY"], 3)),
    Chal("river", cam_river, sky_river, draw_river, R_BUB, river_counter, lambda u: 0.6 + 0.5 * r_aura(u), R_TOP,
         (["DON'T", "WAIT", "FOR", "CALM"], 3)),
    Chal("weight", cam_weight, sky_weight, draw_weight, R_BUB_W, weight_counter, lambda u: 0.6 + 0.5 * w_aura(u), W_TOP,
         (["ADD", "WEIGHT.", "KEEP", "LIFTING."], 3)),
]

_VIG = None


def vignette():
    global _VIG
    if _VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
        _VIG = np.clip(1.05 - 0.55 * d ** 2, 0.35, 1.0)[..., None]
    return _VIG


def post(bgra, k, grade=None, t=0.0):
    rgb = bgra[..., :3].astype(np.float32)                         # note: B, G, R order
    small = cv2.resize(rgb, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = np.clip(small - 170.0, 0, None)
    b = cv2.GaussianBlur(b, (0, 0), 7)
    big = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
    out = (rgb + big * k) * vignette()
    if grade:                                                      # per-challenge colour grade: tint the lights, flood the shadows with a hue
        tint, shadow = grade
        out = out * np.array(tint[::-1], np.float32) + np.array(shadow[::-1], np.float32) * (1.0 - np.clip(out / 255.0, 0, 1)) ** 2
    rng = np.random.default_rng(int(round(t * 60)))
    out = out + rng.normal(0.0, 2.0, (H, W, 1)).astype(np.float32)   # film grain
    return np.clip(out, 0, 255).astype(np.uint8)


def marker_words(ctx, words, red, cx, y, size, k, face="serif"):
    """words in cream italic serif; the one that matters sits on a coral highlighter strip"""
    ws = [text_w(ctx, w_, size, face) for w_ in words]
    gap = size * 0.30
    tot = sum(ws) + gap * (len(words) - 1) + 56
    if tot > 940:                                                    # never wider than the safe area
        size = size * 940.0 / tot
        ws = [text_w(ctx, w_, size, face) for w_ in words]
        gap = size * 0.30
    tot = sum(ws) + gap * (len(words) - 1)
    x = cx - tot / 2
    for i, w_ in enumerate(words):
        if i == red:
            ctx.save()
            ctx.translate(x + ws[i] / 2, y - size * 0.30)
            ctx.rotate(math.radians(-1.6))
            ctx.set_source_rgba(*col(RED, 0.95 * k))
            rrect(ctx, -ws[i] / 2 - 14, -size * 0.62, ws[i] + 28, size * 0.92, 8)
            ctx.fill()
            ctx.restore()
        text(ctx, w_, x, y, size, CREAM if i != red else (255, 255, 255), k, anchor="l", face=face)
        x += ws[i] + gap


def old_lines(ctx, l1, l2, k1, k2):
    shade = cairo.LinearGradient(0, 300, 0, 640)
    shade.add_color_stop_rgba(0, 0, 0, 0, 0.0)
    shade.add_color_stop_rgba(0.35, 0, 0, 0, 0.55 * max(k1, k2))
    shade.add_color_stop_rgba(1, 0, 0, 0, 0.0)
    ctx.set_source(shade)
    ctx.rectangle(0, 300, W, 340)
    ctx.fill()
    for line, y, colr, kk in ((l1, 420, CREAM, k1), (l2, 512, END_GOLD, k2)):
        size = 74.0
        w_ = text_w(ctx, line, size, "serif")
        if w_ > 960:
            size *= 960.0 / w_
        text(ctx, line, W / 2, y + 12 * (1 - kk), size, colr, kk, face="serif", stroke=False)


def ui(ctx, ch, u, cam, pe, pa, idx):
    lab, val = ch.counter(u)
    a = smoothstep(prog(u, 0.2, 0.7))
    done = u >= ch.t_top
    ctx.set_source_rgba(*col(GOLD, a))                              # HUD (top left): a mint bar, a tracked mono label, a big mono number
    ctx.rectangle(60, 140, 7, 112)
    ctx.fill()
    text(ctx, lab, 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(ctx, val, 84, 242, 84, CREAM if done else GOLD, a, anchor="l", face="mono", stroke=True)
    for who, nm, c in (("E", NAME_E, SAND), ("A", NAME_A, GOLD)):
        if 0.2 < u < ch.t_top + 0.2 and not any(b[0] == who and b[1] <= u <= b[2] for b in ch.bubbles):
            head = (pe if who == "E" else pa)["head"]
            p = ea.w2s((head[0], head[1] - 52), cam)
            if 40 < p[0] < W - 40 and 120 < p[1] < H - 160:
                kk = 0.95 * smoothstep(prog(u, 0.2, 0.7))
                w_ = text_w(ctx, nm, 30, "mono", 6)
                ctx.set_source_rgba(*col(c, kk))
                ctx.arc(p[0] - w_ / 2 - 16, p[1] - 10, 7, 0, 2 * math.pi)
                ctx.fill()
                text(ctx, nm, p[0] + 8, p[1], 30, CREAM, kk, face="mono", track=6)
    for b in ch.bubbles:
        ea.bubble(ctx, *b, u, cam, pe, pa)
    if u > ch.t_top + HDR_APPEAR:
        Lc = CH_LENS[idx]
        k = ease_out_cubic(prog(u, ch.t_top + HDR_APPEAR, ch.t_top + HDR_APPEAR + 0.5)) * ((1 - smoothstep(prog(u, Lc - 0.45, Lc - 0.1))) if idx < 2 else 1.0)
        if idx < 2 and HDR_OLD is not None:
            fo = 1.0 - smoothstep(prog(u, Lc - 0.45, Lc - 0.1))
            old_lines(ctx, HDR_OLD[idx][0], HDR_OLD[idx][1], ease_out_cubic(prog(u, ch.t_top + HDR_APPEAR, ch.t_top + HDR_APPEAR + 0.4)) * fo,
                      ease_out_cubic(prog(u, ch.t_top + HDR_APPEAR + 0.25, ch.t_top + HDR_APPEAR + 0.65)) * fo)
        elif idx < 2:
            marker_words(ctx, ch.header[0], ch.header[1], W / 2, 400, 74, k)
        elif END_CARD is None:
            marker_words(ctx, list(WIN_WORDS), 1, W / 2, 420, 132, k)
            if u > ch.t_top + 1.4:
                text(ctx, "FOLLOW FOR MORE", W / 2, 520, 38, CREAM, smoothstep(prog(u, ch.t_top + 1.4, ch.t_top + 1.9)), face="mono", track=10)
    text(ctx, WATERMARK, W / 2, 74, 30, CREAM, 0.80, stroke=True, face="mono", track=5)       # the channel handle: TOP of the screen


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    idx, u = chapter_of(t)
    ch = CHS[idx]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = ch.cam(u)
    ch.sky(ctx, u, cam)
    pe, pa = ch.world(ctx, u, cam)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, ch.post_k(u), ch.grade, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    if u >= ch.t_top:
        fl = max(0.0, 1 - (u - ch.t_top) * 6) * 0.45
        if fl > 0.01:
            c2.set_source_rgba(1.0, 0.85, 0.4, min(0.8, fl))
            c2.paint()
    ui(c2, ch, u, cam, pe, pa, idx)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = 1.0                                                          # 0.5 s fade to black between challenges, 0.4 s at the very end
    for te in ch_starts()[1:3]:
        if te - 0.5 < t <= te:
            k = min(k, (te - t) / 0.5)
        if te <= t < te + 0.5:
            k = min(k, (t - te) / 0.5)
    k = min(k, (DUR - t) / 0.4 + 0.0)
    if END_CARD is not None and idx == 2 and u >= ch.t_top + 0.2:
        # the old-system two serif lines (cream, then gold) sit over the last scene: no extra running time
        bg = np.ascontiguousarray(np.dstack([res, np.full((H, W), 255, np.uint8)]))
        s3 = cairo.ImageSurface.create_for_data(bg, cairo.FORMAT_ARGB32, W, H, W * 4)
        c3 = cairo.Context(s3)
        c3.set_antialias(cairo.ANTIALIAS_BEST)
        k0 = ease_out_cubic(prog(u, ch.t_top + 0.2, ch.t_top + 0.8))
        shade = cairo.LinearGradient(0, 300, 0, 640)
        shade.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        shade.add_color_stop_rgba(0.35, 0, 0, 0, 0.55 * k0)
        shade.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        c3.set_source(shade)
        c3.rectangle(0, 300, W, 340)
        c3.fill()
        for j, (line, y, colr) in enumerate(((END_CARD[0], 420, CREAM), (END_CARD[1], 512, END_GOLD))):
            kk = ease_out_cubic(prog(u, ch.t_top + 0.3 + 0.7 * j, ch.t_top + 0.9 + 0.7 * j))
            size = 74.0
            w_ = text_w(c3, line, size, "serif")
            if w_ > 960:
                size *= 960.0 / w_
            text(c3, line, W / 2, y + 12 * (1 - kk), size, colr, kk, face="serif", stroke=False)
        s3.flush()
        res = np.ndarray((H, W, 4), np.uint8, s3.get_data())[..., :3].copy()
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ------------------------------------------------------------------ jobs
def part_path(i):
    return os.path.join(HERE, "parts", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    out = []
    for name, fnA, fnE, t0, t1 in (("stairs", ea.rig_A, ea.rig_E, 0.0, 12.0), ("river", rig_A_river, rig_E_river, 0.0, 12.0), ("weight", rig_A_weight, rig_E_weight, 0.0, 12.0)):
        for who, fn in (("ACTION", fnA), ("EXCUSES", fnE)):
            prev, slip, jumps = None, 0.0, []
            for f in range(int(t0 * FPS), int(t1 * FPS)):
                t = f / FPS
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
            out.append(f"{name:7s} {who:8s} planted-foot drift max {slip:.2f}px/frame | pelvis jumps >14px/frame: {jumps[:8]}")
    mx = 0.0
    pc = None
    for f in range(NF):
        t = f / FPS
        idx, u_ = chapter_of(t)
        c = CHS[idx].cam(u_)
        if pc and idx == chapter_of(t - 1 / FPS)[0]:
            mx = max(mx, abs(c[0] - pc[0]) * c[2], abs(c[1] - pc[1]) * c[2])
        pc = c
    out.append(f"camera: max per-frame pan {mx:.1f}px")
    s = "\n".join(out)
    print(s)
    os.makedirs(os.path.join(HERE, "qa"), exist_ok=True)
    open(os.path.join(HERE, "qa", "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 1.8, 5.0, 8.0, 10.4, 11.8, 12.4, 14.0, 17.0, 19.5, 21.0, 22.3, 24.4, 26.5, 29.0, 31.5, 33.5, 35.5]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_ = 360, 640
        cols = 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
        cv2.imwrite(os.path.join(HERE, "qa", "contact_sheet.png"), sheet)
        for t, fr in zip(ts, frs):
            cv2.imwrite(os.path.join(HERE, "qa", f"qa_t{t:05.1f}.png"), fr)
        print("qa/contact_sheet.png")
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
