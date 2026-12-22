#!/usr/bin/env python3
"""THE SEAT MARKED DAD (ea31) - a father who is always late, and the photo that shows he was always there.
Our design of the reference idea (same beats, same order): three ~12 s chapters with black fades, faceless figures, real CMU mocap (ea_mocap),
dark obsidian base with amber / cyan / crimson accents, handle at the top, ring-clock indicator top-right.  36 s, 60 fps, 1080x1920, silent.

  python3 ea31.py stills [t ...]  |  python3 ea31.py render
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
from ea import (W, H, FPS, HERE, CREAM, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp, hn, radial, text, text_w)
from ea3 import post, old_lines
import ea_mocap as MC
import ea30 as E3

DUR = 36.0
NF = int(DUR * FPS)
OUT_NAME = "seat_dad_60fps.mp4"
QA = "qa31"
PARTS = "parts31"

AMBER = (255, 176, 60)
GOLD = (244, 196, 62)
CYAN = (90, 190, 248)
RED = (239, 68, 68)
MUSTARD = (228, 172, 58)
CAP = (150, 104, 30)
TEEN = (96, 150, 226)
KIDW = (84, 134, 232)
PANTS = (46, 52, 70)
NAVY = (20, 34, 78)

# scene table: (name, t0, t1)
SCENES = [("stageA", 0.0, 4.0), ("stageB", 4.0, 5.6), ("hall", 5.6, 12.0), ("ware", 12.0, 15.4), ("run", 15.4, 19.4), ("fence", 19.4, 20.9),
          ("cake", 20.9, 22.3), ("room", 22.3, 24.0), ("bus", 24.0, 27.3), ("empty", 27.3, 30.2), ("photo", 30.2, 33.4), ("final", 33.4, 36.0)]


def scene_at(t):
    for n, a, b in SCENES:
        if t < b:
            return n, a, b
    return SCENES[-1]


# ------------------------------------------------------------------------------------------------------------------ mocap helpers
_LOOPS = {}


def find_loop(name, lo, hi, lmin=0.5, lmax=1.4):
    key = (name, lo, hi)
    if key not in _LOOPS:
        def vec(t):
            p = MC.mocap_pose(name, t, 0, 0)
            pe = np.array(p["pelvis"])
            return np.array([*(np.array(p["fL"]) - pe), *(np.array(p["fR"]) - pe), *(np.array(p["hN"]) - pe), *(np.array(p["hF"]) - pe)])
        best = (1e9, lo, lmin)
        for a in np.arange(lo, hi - lmin, 0.05):
            va = vec(a)
            for L in np.arange(lmin, min(lmax, hi - a), 0.05):
                e = np.linalg.norm(va - vec(a + L))
                if e < best[0]:
                    best = (e, a, L)
        _LOOPS[key] = (round(best[1], 2), round(best[1] + best[2], 2))
    return _LOOPS[key]


RUN = ("09_01", (0.04, 0.78))
WALK = ("07_01", (0.88, 1.96))


def carry_loop():
    return ("69_69", find_loop("69_69", 3.7, 6.6, 0.8, 1.3))


def loco(clip, x, stride_k=1.0):
    name, (a, b) = clip
    st = MC.stride_px(name, a, b) * stride_k
    ph = (x / st) % 1.0
    return MC.mocap_pose(name, ph * (b - a), x, 0.0, loop=(a, b), lock=True)


def pose(name, tc, x, floor=0.0, loop=None, rate=1.0):
    return MC.mocap_pose(name, tc, x, floor, loop=loop, lock=True, rate=rate)


def blend(a, b, k):
    return E3.blendp(a, b, k)


# ------------------------------------------------------------------------------------------------------------------ characters (faceless)
def head_xy(p):
    return E3.head_xy(p)


def crown(ctx, p, tilt=0.0):
    N, up, fw, head = head_xy(p)
    ctx.save()
    ctx.translate(head[0] + up[0] * 12, head[1] + up[1] * 12)
    ctx.rotate(math.atan2(fw[1], fw[0]) + tilt)
    ctx.move_to(-13, 0)
    ctx.line_to(-13, -14)
    ctx.line_to(-6, -6)
    ctx.line_to(0, -17)
    ctx.line_to(6, -6)
    ctx.line_to(13, -14)
    ctx.line_to(13, 0)
    ctx.close_path()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.fill_preserve()
    ctx.set_source_rgb(0.28, 0.2, 0.04)
    ctx.set_line_width(2.2)
    ctx.stroke()
    ctx.restore()


def cape(ctx, p, col_=(44, 92, 190), sway=0.0):
    N, up, fw, head = head_xy(p)
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
    ctx.move_to(sh[0] - 3, sh[1] + 2)
    ctx.curve_to(sh[0] - 30 - 8 * sway, sh[1] + 30, sh[0] - 36 - 10 * sway, sh[1] + 70, sh[0] - 28 - 6 * sway, sh[1] + 96)
    ctx.line_to(sh[0] + 4, sh[1] + 90)
    ctx.curve_to(sh[0] + 8, sh[1] + 50, sh[0] + 6, sh[1] + 24, sh[0] + 4, sh[1] + 2)
    ctx.close_path()
    ctx.set_source_rgb(*[c / 255 for c in col_])
    ctx.fill_preserve()
    ctx.set_source_rgb(0.04, 0.06, 0.14)
    ctx.set_line_width(2.4)
    ctx.stroke()


def gown(ctx, p):
    sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
    pel = p["pelvis"]
    ctx.move_to(sh[0] - 15, sh[1] + 2)
    ctx.line_to(sh[0] + 15, sh[1] + 2)
    ctx.line_to(pel[0] + 30, pel[1] + 52)
    ctx.curve_to(pel[0] + 8, pel[1] + 60, pel[0] - 12, pel[1] + 60, pel[0] - 30, pel[1] + 52)
    ctx.close_path()
    ctx.set_source_rgb(*[c / 255 for c in NAVY])
    ctx.fill_preserve()
    ctx.set_source_rgb(0.03, 0.04, 0.1)
    ctx.set_line_width(2.6)
    ctx.stroke()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])                              # stole
    ctx.set_line_width(5)
    ctx.move_to(sh[0] - 6, sh[1] + 2)
    ctx.line_to(pel[0] - 8, pel[1] + 54)
    ctx.move_to(sh[0] + 6, sh[1] + 2)
    ctx.line_to(pel[0] + 8, pel[1] + 54)
    ctx.stroke()


def grad_cap(ctx, p, tilt=0.0):
    N, up, fw, head = head_xy(p)
    ctx.save()
    ctx.translate(head[0] + up[0] * 13, head[1] + up[1] * 13)
    ctx.rotate(math.atan2(fw[1], fw[0]) + tilt)
    ctx.move_to(-24, 0)
    ctx.line_to(0, -9)
    ctx.line_to(24, 0)
    ctx.line_to(0, 8)
    ctx.close_path()
    ctx.set_source_rgb(0.04, 0.05, 0.12)
    ctx.fill()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.set_line_width(2.4)
    ctx.move_to(0, 0)
    ctx.line_to(18, 8)
    ctx.line_to(18, 22)
    ctx.stroke()
    ctx.restore()


def flat_cap(ctx, p, col_=CAP):
    E3.helmet(ctx, p, col_)


def flyer_sheet(ctx, x, y, s=1.0, rot=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s, s)
    ctx.rectangle(-17, -2, 34, 44)
    ctx.set_source_rgb(0.97, 0.97, 0.94)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.1, 0.1, 0.2)
    ctx.set_line_width(2)
    ctx.stroke()
    ctx.move_to(-8, 14)
    ctx.line_to(-8, 5)
    ctx.line_to(-4, 10)
    ctx.line_to(0, 3)
    ctx.line_to(4, 10)
    ctx.line_to(8, 5)
    ctx.line_to(8, 14)
    ctx.close_path()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.fill()
    text(ctx, "SCHOOL PLAY", 0, 24, 6.5, (30, 40, 90), 1, "c", False, "cond")
    text(ctx, "7 PM", 0, 37, 12, RED, 1, "c", False, "cond")
    ctx.restore()


def box(ctx, x, y, w, h, flyer=False, a=1.0):
    ctx.rectangle(x - w / 2, y - h, w, h)
    ctx.set_source_rgba(0.62, 0.44, 0.24, a)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.10, 0.06, 0.03, a)
    ctx.set_line_width(2.6)
    ctx.stroke()
    ctx.set_source_rgba(0.80, 0.66, 0.42, a)
    ctx.rectangle(x - 5, y - h, 10, h)
    ctx.fill()
    if flyer:
        flyer_sheet(ctx, x, y - h * 0.95, 1.3)


def pants_on(ctx, p, who):
    pel = p["pelvis"]
    wide = 1.2 if who == "A" else 0.92
    for key, ak, kk, far in (("fL", "fL", "kL", True), ("fR", "fR", "kR", False)):
        k_, a_ = ea.ik2(pel, p[ak], ea.THIGH, ea.SHIN, (1.0, 0.1))
        if kk in p:
            k_, a_ = p[kk], p[ak]
        ea.limb(ctx, [pel, k_, a_], [7.6 * wide, 5.6 * wide, 4.0], PANTS, far=far)


def person(ctx, p, who, t, skin, scale=1.0, flip=False, deco=None, floor=0.0, pre=None, alpha=1.0, pants=True):
    ax = p["pelvis"][0]
    ctx.save()
    ctx.translate(ax, floor)
    ctx.scale(-scale if flip else scale, scale)
    ctx.translate(-ax, -floor)
    if alpha < 0.999:
        ctx.push_group()
    if pre:
        pre(ctx, p)
    ea.draw_char(ctx, dict(p, skin=skin), who, t)
    if pants:
        pants_on(ctx, p, who)
    if deco:
        deco(ctx, p)
    if alpha < 0.999:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)
    ctx.restore()


def dad(ctx, p, t, deco=None, flip=False, scale=1.0, floor=0.0, alpha=1.0):
    def d(c, pp):
        flat_cap(c, pp)
        if deco:
            deco(c, pp)
    person(ctx, p, "E", t, MUSTARD, scale, flip, d, floor, alpha=alpha)


# ------------------------------------------------------------------------------------------------------------------ cameras
def cam(ctx, cx, cy, z, dy=0.0):
    ctx.translate(W / 2, H * 0.56 + dy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def vgrad(ctx, x0, y0, x1, y1, top, bot):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0, *[c / 255 for c in top])
    g.add_color_stop_rgb(1, *[c / 255 for c in bot])
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.set_source(g)
    ctx.fill()


def cone(ctx, x, ytop, ybot, wtop, wbot, col_=(255, 244, 214), a=0.22):
    g = cairo.LinearGradient(0, ytop, 0, ybot)
    g.add_color_stop_rgba(0, col_[0] / 255, col_[1] / 255, col_[2] / 255, a)
    g.add_color_stop_rgba(1, col_[0] / 255, col_[1] / 255, col_[2] / 255, a * 0.25)
    ctx.set_source(g)
    ctx.move_to(x - wtop / 2, ytop)
    ctx.line_to(x + wtop / 2, ytop)
    ctx.line_to(x + wbot / 2, ybot)
    ctx.line_to(x - wbot / 2, ybot)
    ctx.close_path()
    ctx.fill()


def floor_glow(ctx, x, y, rx, ry, col_, a):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(1, ry / rx)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, rx)
    g.add_color_stop_rgba(0, col_[0] / 255, col_[1] / 255, col_[2] / 255, a)
    g.add_color_stop_rgba(1, col_[0] / 255, col_[1] / 255, col_[2] / 255, 0)
    ctx.set_source(g)
    ctx.arc(0, 0, rx, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def shadow(ctx, x, y, w=40, a=0.5):
    floor_glow(ctx, x, y, w, 9, (0, 0, 0), a)


# ------------------------------------------------------------------------------------------------------------------ the school play (also reused inside the window and the photo)
def seated(ctx, x, y, s, who_col, flip=False, phone=False, t=0.0, i=0):
    """a seated audience silhouette (side view, faces left)"""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(-s if not flip else s, s)
    ctx.arc(0, -78, 13, 0, 2 * math.pi)
    ctx.move_to(-16, -60)
    ctx.curve_to(-20, -40, -18, -20, -14, -4)
    ctx.line_to(26, -4)
    ctx.line_to(26, -42)
    ctx.curve_to(18, -64, 6, -66, -16, -60)
    ctx.set_source_rgb(*[c / 255 for c in who_col])
    ctx.fill()
    ctx.restore()
    if phone:
        a = 0.6 + 0.4 * math.sin(t * 5 + i)
        ctx.set_source_rgba(0.7, 0.85, 1.0, 0.8 * a)
        ctx.rectangle(x + (24 if flip else -34) * s, y - 70 * s, 7 * s, 11 * s)
        ctx.fill()
        radial(ctx, (x + (27 if flip else -30) * s, y - 64 * s), 24 * s, (180, 220, 255), 0.35 * a)


def dad_chair(ctx, x, y, s, fall=0.0, t=0.0):
    """the front-row chair with the DAD sign. fall 0..1: the sign tips and drops to the floor"""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgb(0.62, 0.50, 0.38)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-30, -70)
    ctx.line_to(-30, 0)
    ctx.move_to(30, -40)
    ctx.line_to(30, 0)
    ctx.move_to(-30, -42)
    ctx.line_to(34, -42)
    ctx.stroke()
    ctx.rectangle(-34, -118, 56, 54)
    ctx.set_source_rgb(0.72, 0.58, 0.42)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.12, 0.08, 0.05)
    ctx.set_line_width(3)
    ctx.stroke()
    if fall < 1.0:
        ctx.save()
        k = fall
        ctx.translate(-6 + 70 * k * k, -92 + 150 * k * k)
        ctx.rotate(0.6 * k)
        sign(ctx)
        ctx.restore()
    else:
        ctx.save()
        ctx.translate(76, -9)
        ctx.rotate(0.35)
        sign(ctx)
        ctx.restore()
    ctx.restore()


def sign(ctx):
    ea.rrect(ctx, -25, -14, 50, 28, 5)
    ctx.set_source_rgb(0.96, 0.96, 0.94)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.1, 0.2, 0.6)
    ctx.set_line_width(3)
    ctx.stroke()
    text(ctx, "DAD", 0, 9, 24, (30, 70, 190), 1.0, "c", False, "cond", 1.0)


def stage_scene(ctx, t, kid_mode="wave", with_chair=True, fall=0.0, spot=1.0):
    """world: stage floor y=0 (x < 200), crowd rows behind"""
    vgrad(ctx, -1400, -1200, 1400, 200, (6, 8, 18), (18, 22, 40))
    # back wall: windows
    for i in range(-3, 4):
        ctx.set_source_rgb(0.10, 0.14, 0.28)
        ctx.rectangle(i * 190 - 30, -540, 60, 90)
        ctx.fill()
        ctx.set_source_rgba(0.5, 0.7, 1.0, 0.18)
        ctx.rectangle(i * 190 - 30, -540, 60, 90)
        ctx.fill()
    # the father outside the high window (barely there: he only shows in the photo)
    ctx.set_source_rgba(1.0, 0.92, 0.72, 0.95)
    ctx.rectangle(190 - 30, -540, 60, 90)
    ctx.fill()
    ctx.set_source_rgb(0.42, 0.26, 0.04)
    ctx.arc(190, -512, 8, 0, 2 * math.pi)
    ctx.fill()
    ctx.rectangle(190 - 11, -506, 22, 4)
    ctx.fill()
    ctx.set_line_width(8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(190, -504)
    ctx.line_to(190, -470)
    ctx.move_to(190, -498)
    ctx.line_to(176, -482)
    ctx.move_to(190, -498)
    ctx.line_to(204, -482)
    ctx.stroke()
    # crowd rows (far to near)
    for r in range(6, -1, -1):
        s = 0.34 + 0.09 * (6 - r)
        y = -34 - 4 * r - (6 - r) * 0
        yy = -150 + (6 - r) * 22 - 40
        shade = 0.09 + 0.03 * (6 - r)
        for k in range(-14, 15):
            x = k * 66 * s * 1.5 + (hn(k + r * 9) - 0.5) * 14
            if abs(x) > 900:
                continue
            col_ = (int(255 * shade * 0.7), int(255 * shade * 0.85), int(255 * shade * 1.5))
            seated(ctx, x, yy + 90 * s, s * 1.15, col_, flip=(k % 2 == 0), phone=(hn(k + r * 31) > 0.82), t=t, i=k + r)
    if with_chair:
        dad_chair(ctx, 300.0, -46.0, 0.62, fall, t)
    # stage floor
    vgrad(ctx, -1400, 0, 1400, 500, (40, 30, 26), (14, 10, 12))
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.set_line_width(2)
    for i in range(-14, 15):
        ctx.move_to(i * 110, 0)
        ctx.line_to(i * 110 * 1.6, 400)
    ctx.stroke()
    ctx.set_source_rgba(*rgb((255, 214, 150), 0.55))
    ctx.set_line_width(4)
    ctx.move_to(-1400, 0)
    ctx.line_to(1400, 0)
    ctx.stroke()
    # curtains
    for sx, sg in ((-1, -1), (1, 1)):
        g = cairo.LinearGradient(sx * 260, 0, sx * 560, 0)
        g.add_color_stop_rgb(0, 0.42, 0.04, 0.06)
        g.add_color_stop_rgb(1, 0.18, 0.02, 0.04)
        ctx.set_source(g)
        ctx.move_to(sx * 330, -900)
        ctx.line_to(sx * 1400, -900)
        ctx.line_to(sx * 1400, 60)
        ctx.line_to(sx * 360, 60)
        ctx.close_path()
        ctx.fill()
        for j in range(5):
            ctx.set_source_rgba(0, 0, 0, 0.28)
            ctx.set_line_width(5)
            ctx.move_to(sx * (380 + j * 50), -900)
            ctx.line_to(sx * (370 + j * 60), 60)
            ctx.stroke()
    # spotlights
    for i, sx in enumerate((-260, -40, 190)):
        cone(ctx, sx, -900, 0, 40, 300, (255, 244, 214), 0.20 * spot)
    floor_glow(ctx, -60, 8, 360, 70, (255, 236, 190), 0.55 * spot)
    # sparkles in the air
    for i in range(36):
        ph = (t * 0.2 + hn(i + 7)) % 1.0
        ctx.set_source_rgba(1, 0.95, 0.8, 0.45 * math.sin(math.pi * ph))
        ctx.arc(-500 + hn(i) * 1000, -700 + hn(i + 5) * 600, 2.2, 0, 2 * math.pi)
        ctx.fill()


def kid_pose(t, mode):
    if mode == "wave":
        return pose("13_26", 0.5 + (t % 1.5), -120.0, 0.0)
    if mode == "sad":
        k = 3.2 + prog(t, 0.0, 1.2) * 0.8
        return pose("79_71", k, -120.0, 0.0)
    return pose("79_73", t, -120.0, 0.0, loop=(1.0, 3.0))


KID_S = 0.68


def kid_draw(ctx, p, t, sad=0.0):
    def d(c, pp):
        crown(c, pp, 0.0 + 0.5 * sad)
    person(ctx, p, "A", t, KIDW, KID_S, False, d, 0.0, pre=lambda c, pp: cape(c, pp, sway=math.sin(t * 3)))
    shadow(ctx, p["pelvis"][0] - 20, 6, 40, 0.5)


def scene_stageA(ctx, t):
    u = t
    k_ = ease_in_out_sine(prog(u, 1.7, 3.3))
    cx = lerp(75, 300, k_)
    cy = lerp(-200, -70, k_)
    z = lerp(2.0, 5.4, k_)
    ctx.save()
    cam(ctx, cx, cy, z)
    fall = prog(u, 3.1, 3.9)
    stage_scene(ctx, t, fall=fall)
    kid_draw(ctx, kid_pose(t, "wave"), t)
    ctx.restore()


def scene_stageB(ctx, t, u):
    z = lerp(3.5, 4.0, prog(u, 0.0, 1.6))
    ctx.save()
    cam(ctx, -60, -100, z)
    stage_scene(ctx, t, fall=1.0, spot=1.0 - 0.3 * prog(u, 0, 1.6))
    kid_draw(ctx, kid_pose(u, "sad"), t, sad=smoothstep(u / 1.0))
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ the hallway
def room_bg(ctx, t, door_open, door_closed, lamp=1.0):
    vgrad(ctx, -900, -900, 900, 0, (46, 30, 22), (70, 46, 30))
    for i in range(-10, 12):                                                   # wall panelling
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.rectangle(i * 76, -900, 4, 900)
        ctx.fill()
    ctx.rectangle(-900, -130, 1800, 130)                                       # wainscot
    ctx.set_source_rgb(0.30, 0.20, 0.14)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.3)
    for i in range(-10, 12):
        ea.rrect(ctx, i * 120 - 40, -112, 80, 92, 4)
        ctx.stroke()
    ctx.set_source_rgb(0.18, 0.11, 0.08)
    ctx.rectangle(-900, -138, 1800, 10)
    ctx.fill()
    vgrad(ctx, -900, 0, 900, 260, (30, 18, 14), (14, 8, 8))                    # floor
    # rug
    ctx.save()
    ctx.translate(-20, 38)
    ctx.scale(1, 0.22)
    ctx.arc(0, 0, 300, 0, 2 * math.pi)
    ctx.set_source_rgb(0.42, 0.14, 0.10)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.7, 0.4, 0.2)
    ctx.set_line_width(8)
    ctx.stroke()
    ctx.restore()
    # shelf with the crown and a trophy
    ctx.set_source_rgb(0.18, 0.11, 0.07)
    ctx.rectangle(-290, -330, 170, 10)
    ctx.fill()
    # pictures
    for px, py, w_, h_ in ((-40, -420, 58, 74), (50, -400, 52, 44)):
        ctx.rectangle(px - w_ / 2, py - h_ / 2, w_, h_)
        ctx.set_source_rgb(0.9, 0.84, 0.7)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.1, 0.06, 0.04)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.set_source_rgba(*rgb(CYAN, 0.8))
        ctx.rectangle(px - w_ / 4, py - h_ / 5, w_ / 6, h_ / 3)
        ctx.fill()
        ctx.set_source_rgba(*rgb(AMBER, 0.8))
        ctx.rectangle(px, py, w_ / 6, -h_ / 4)
        ctx.fill()
    # clock
    ctx.set_source_rgb(0.9, 0.86, 0.76)
    ctx.arc(190, -430, 26, 0, 2 * math.pi)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.1, 0.06, 0.04)
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.set_line_width(3)
    ctx.move_to(190, -430)
    ctx.line_to(190 + 14 * math.sin(t * 0.3), -430 - 14 * math.cos(t * 0.3))
    ctx.move_to(190, -430)
    ctx.line_to(190 + 8, -430 - 8)
    ctx.stroke()
    # the door
    dx = 215.0
    ctx.rectangle(dx - 64, -380, 128, 380)
    ctx.set_source_rgb(0.03, 0.03, 0.05)
    ctx.fill()
    if door_open > 0:
        g = cairo.LinearGradient(dx - 64, 0, dx + 64, 0)
        g.add_color_stop_rgba(0, 0.4, 0.5, 0.8, 0.10 * door_open)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source(g)
        ctx.rectangle(dx - 64, -380, 128, 380)
        ctx.fill()
    ctx.set_source_rgb(0.12, 0.07, 0.05)
    ctx.set_line_width(10)
    ctx.rectangle(dx - 64, -380, 128, 380)
    ctx.stroke()
    # lamp + cone
    ctx.set_source_rgb(0.9, 0.88, 0.8)
    ctx.move_to(-50, -560)
    ctx.line_to(40, -560)
    ctx.line_to(60, -520)
    ctx.line_to(-70, -520)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.1, 0.08, 0.06)
    ctx.rectangle(-4, -900, 8, 340)
    ctx.fill()
    cone(ctx, -5, -520, 20, 140, 700, (255, 214, 140), 0.26 * lamp)
    floor_glow(ctx, -20, 20, 420, 60, (255, 200, 120), 0.35 * lamp)
    # door leaf (closed: slides in front of the opening and shows KEEP OUT)
    if door_closed > 0:
        k = door_closed
        ctx.save()
        ctx.rectangle(dx - 64, -380, 128 * k, 380)
        ctx.set_source_rgb(0.40, 0.25, 0.14)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.1, 0.06, 0.04)
        ctx.set_line_width(5)
        ctx.stroke()
        if k > 0.95:
            ea.rrect(ctx, dx - 30, -270, 60, 44, 4)
            ctx.set_source_rgb(0.2, 0.3, 0.6)
            ctx.fill()
            text(ctx, "KEEP OUT", dx, -242, 14, CREAM, 1.0, "c", False, "cond", 1.0)
        ctx.restore()


def crown_prop(ctx, x, y, rot=0.0, s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s, s)
    ctx.move_to(-18, 0)
    ctx.line_to(-18, -20)
    ctx.line_to(-9, -9)
    ctx.line_to(0, -24)
    ctx.line_to(9, -9)
    ctx.line_to(18, -20)
    ctx.line_to(18, 0)
    ctx.close_path()
    ctx.set_source_rgb(*[c / 255 for c in GOLD])
    ctx.fill_preserve()
    ctx.set_source_rgb(0.3, 0.2, 0.04)
    ctx.set_line_width(2.4)
    ctx.stroke()
    ctx.restore()


def scene_hall(ctx, t, u):
    exit_t, door_t, close_t = 3.2, 3.9, 4.5
    zoomk = ease_in_out_sine(prog(u, 4.6, 6.2))
    cx = lerp(40, -40, zoomk)
    cy = lerp(-170, -140, zoomk)
    z = lerp(2.5, 3.2, zoomk)
    ctx.save()
    cam(ctx, cx, cy, z)
    dopen = smoothstep(prog(u, exit_t, door_t)) * (1.0 - smoothstep(prog(u, close_t - 0.2, close_t + 0.2)))
    dclosed = smoothstep(prog(u, close_t - 0.1, close_t + 0.3))
    room_bg(ctx, t, dopen, dclosed)
    # the crown on the shelf, knocked off when the door slams
    if u < close_t:
        crown_prop(ctx, -210, -334, 0.0)
    else:
        w = u - close_t
        yy = min(0.0, -334 + 900 * w * w) + (0 if w < 0.6 else 4 * math.sin(w * 30) * math.exp(-(w - 0.6) * 6) * 0)
        crown_prop(ctx, -210 + 40 * min(w, 0.6), yy - 10 if yy >= 0 else yy, 0.0 + 2.2 * min(w, 0.6))
    # dad
    xd, xs = -130.0, 40.0
    if u < 4.6:
        dp = pose("18_10", 0.2 + u * 0.9, xd, 0.0)
        dp = dict(dp)
    else:
        a = pose("18_10", 0.2 + 4.6 * 0.9, xd, 0.0)
        b = pose("79_71", 3.3 + prog(u, 4.6, 6.3) * 1.0, xd, 0.0)
        dp = blend(a, b, smoothstep(prog(u, 4.6, 5.2)))
    shadow(ctx, xd, 6, 46, 0.5)
    dad(ctx, dp, t)
    # son: argues, then leaves through the door
    if u < exit_t:
        sp = pose("19_10", 0.2 + u * 0.9, xs, 0.0)
        shadow(ctx, xs, 6, 46, 0.5)
        person(ctx, sp, "A", t, TEEN, 1.0, True)
    elif u < door_t + 0.2:
        k = u - exit_t
        xx = xs + (215 - xs) * clamp(k / 0.8) ** 1.0
        tn = turn_to_walk(k)
        wp = loco(WALK, xx - xs + 700, 1.0)
        wp = {kk: (v if not (isinstance(v, tuple) and len(v) == 2) else (v[0] - 700 + xs + (xx - xs - (xx - xs)), v[1])) for kk, v in wp.items()}
        wp = pose_at(WALK, xx)
        sp = pose("19_10", 0.2 + exit_t * 0.9, xs, 0.0)
        sp = shift_x(sp, xx - xs)
        sp = blend(sp, wp, smoothstep(prog(k, 0.0, 0.25)))
        shadow(ctx, xx, 6, 46, 0.5)
        flipk = 1.0 - smoothstep(prog(k, 0.0, 0.2))
        person(ctx, sp, "A", t, TEEN, 1.0, flipk > 0.5)
    ctx.restore()


def turn_to_walk(k):
    return k


def pose_at(clip, x):
    return loco(clip, x, 1.0)


def shift_x(p, dx):
    q = dict(p)
    for k in ("pelvis", "fL", "fR", "hN", "hF", "kL", "kR", "eN", "eF"):
        if k in q:
            q[k] = (q[k][0] + dx, q[k][1])
    return q


# ------------------------------------------------------------------------------------------------------------------ warehouse
def scene_ware(ctx, t, u):
    xd = lerp(-420.0, 170.0, ease_in_out_sine(prog(u, 0.0, 2.2)))
    if u > 2.3:
        xd = 170.0 + 700.0 * (u - 2.3) ** 1.5 * 1.1
    cx = xd * 0.6 + 40
    ctx.save()
    cam(ctx, cx, -170, 2.6 + 0.2 * prog(u, 0, 3.0))
    vgrad(ctx, -1500, -900, 2600, 0, (22, 14, 10), (46, 30, 20))
    # shelves
    for sx in range(-1500, 2600, 520):
        for lv in range(4):
            yy = -90 - lv * 130
            ctx.set_source_rgb(0.30, 0.16, 0.08)
            ctx.rectangle(sx, yy, 500, 8)
            ctx.fill()
            for k in range(7):
                bx = sx + 40 + k * 68
                bh = 52 + 12 * hn(k + lv * 7 + sx)
                ctx.rectangle(bx - 28, yy - bh, 56, bh)
                ctx.set_source_rgb(0.46 + 0.06 * hn(k + lv), 0.32, 0.18)
                ctx.fill_preserve()
                ctx.set_source_rgba(0, 0, 0, 0.7)
                ctx.set_line_width(2.4)
                ctx.stroke()
        ctx.set_source_rgb(0.2, 0.1, 0.06)
        ctx.rectangle(sx - 5, -600, 10, 610)
        ctx.fill()
    vgrad(ctx, -1500, 0, 2600, 300, (34, 22, 14), (10, 6, 6))
    # lights
    for lx in (-200, 350, 900):
        cone(ctx, lx, -700, 0, 60, 380, (255, 200, 120), 0.16)
        ctx.set_source_rgb(0.9, 0.8, 0.6)
        ctx.rectangle(lx - 40, -706, 80, 8)
        ctx.fill()
    # big wall clock
    ccx, ccy = -150.0, -330.0
    ctx.arc(ccx, ccy, 54, 0, 2 * math.pi)
    ctx.set_source_rgb(0.95, 0.92, 0.84)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.08, 0.05, 0.04)
    ctx.set_line_width(7)
    ctx.stroke()
    ang = 2 * math.pi * ((35 + 4.0 * u) / 60.0)
    ctx.set_line_width(5)
    ctx.move_to(ccx, ccy)
    ctx.line_to(ccx + 40 * math.sin(ang), ccy - 40 * math.cos(ang))
    ctx.move_to(ccx, ccy)
    ctx.line_to(ccx + 24 * math.sin(2 * math.pi * 6.58 / 12), ccy - 24 * math.cos(2 * math.pi * 6.58 / 12))
    ctx.stroke()
    # co-workers (dark silhouettes) carrying boxes the other way
    for i, (x0, sp_) in enumerate(((900.0, -150.0), (1100.0, -140.0))):
        xx = x0 + sp_ * u
        cw = loco(carry_loop(), -xx * 1.0 + 3000.0)
        cw = shift_x(cw, xx - cw["pelvis"][0])
        person(ctx, cw, "E", t, (52, 44, 40), 1.0, True, lambda c, pp: box(c, pp["hN"][0] + 22, pp["hN"][1] + 18, 50, 40))
    # the stack with the flyer
    sx = 200.0
    box(ctx, sx, 0, 78, 62, True)
    box(ctx, sx, -62, 78, 56, False)
    shadow(ctx, sx, 5, 60, 0.5)
    # dad
    if u < 2.3:
        dp = loco(carry_loop(), xd)
        def carry(c, pp):
            box(c, pp["hN"][0] + 30, pp["hN"][1] + 4, 56, 44)
        shadow(ctx, xd, 6, 46, 0.5)
        dad(ctx, dp, t, deco=carry)
    else:
        a = loco(carry_loop(), 170.0)
        run = loco(RUN, xd)
        k = smoothstep(prog(u, 2.3, 2.6))
        dp = blend(pose("79_73", t, xd, 0.0, loop=(1.0, 3.0)), run, 1.0) if k > 0.9 else blend(shift_x(a, xd - 170.0), run, k)
        shadow(ctx, xd, 6, 46, 0.5)
        dad(ctx, dp, t)
        if u < 2.6:
            box(ctx, 170 + 10 * (u - 2.3), -4 + 0 * u, 56, 44)
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ rainy street, school window
SCHOOL_X = 2330.0


def city_bg(ctx, t, cx, cy, rain_a=1.0, tone=0.0):
    vgrad(ctx, cx - 900, -1400, cx + 900, 0, (8, 12, 24), (22, 28, 44))
    par = 0.55
    ctx.save()
    ctx.translate(cx * (1 - par), 0)
    for i in range(-3, 40):
        bx = i * 300
        bh = 500 + 260 * hn(i + 3)
        ctx.set_source_rgb(0.06, 0.08, 0.14)
        ctx.rectangle(bx, -bh, 260, bh)
        ctx.fill()
        for r in range(int(bh // 70)):
            for k in range(3):
                if hn(i * 13 + r * 5 + k) > 0.45:
                    ctx.set_source_rgba(1.0, 0.82, 0.5, 0.45)
                    ctx.rectangle(bx + 28 + k * 76, -bh + 30 + r * 70, 38, 38)
                    ctx.fill()
    ctx.restore()
    # street
    vgrad(ctx, cx - 900, 0, cx + 900, 400, (18, 22, 34), (8, 10, 16))
    ctx.set_source_rgba(0.9, 0.9, 1.0, 0.10)
    ctx.set_line_width(5)
    ctx.move_to(cx - 900, 14)
    ctx.line_to(cx + 900, 14)
    ctx.stroke()
    for lx in range(-200, 4200, 520):
        ctx.set_source_rgb(0.06, 0.07, 0.1)
        ctx.rectangle(lx - 4, -420, 8, 420)
        ctx.fill()
        cone(ctx, lx, -420, 0, 30, 300, (255, 220, 160), 0.25)
        radial(ctx, (lx, -420), 90, (255, 220, 150), 0.55)
        floor_glow(ctx, lx, 12, 240, 36, (255, 220, 160), 0.18)


def rain(ctx, t, a=1.0, w=W, h=H):
    ctx.set_line_width(2.4)
    for i in range(240):
        x = (hn(i) * w + t * -260) % (w + 200) - 100
        y = (hn(i + 50) * h + t * 1900 * (0.7 + 0.5 * hn(i + 9))) % (h + 200) - 100
        ctx.set_source_rgba(0.75, 0.85, 1.0, 0.30 * a * (0.5 + hn(i + 3)))
        ctx.move_to(x, y)
        ctx.line_to(x - 12, y + 56)
        ctx.stroke()


def reflect(ctx, drawfn, y0=14.0, a=0.18):
    ctx.save()
    ctx.translate(0, y0 * 2)
    ctx.scale(1, -1)
    ctx.push_group()
    drawfn()
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)
    ctx.restore()


def window_pane(ctx, x, y, w, h, t, content=None):
    """the lit school window (x,y = centre bottom of the frame)"""
    ctx.save()
    ctx.rectangle(x - w / 2, y - h, w, h)
    ctx.clip()
    vgrad(ctx, x - w / 2, y - h, x + w / 2, y, (240, 214, 160), (170, 120, 70))
    if content:
        ctx.save()
        ctx.translate(x, y - h * 0.36)
        ctx.scale(0.34, 0.34)
        content()
        ctx.restore()
    ctx.restore()
    ctx.set_source_rgb(0.06, 0.04, 0.04)
    ctx.set_line_width(9)
    ctx.rectangle(x - w / 2, y - h, w, h)
    ctx.stroke()
    ctx.set_line_width(7)
    ctx.move_to(x, y - h)
    ctx.line_to(x, y)
    ctx.move_to(x - w / 2, y - h * 0.55)
    ctx.line_to(x + w / 2, y - h * 0.55)
    ctx.stroke()
    ctx.set_source_rgba(0.8, 0.9, 1.0, 0.10)
    ctx.move_to(x - w / 2 + 12, y - h + 12)
    ctx.line_to(x - w / 6, y - h + 12)
    ctx.line_to(x - w / 2 + 12, y - h * 0.3)
    ctx.close_path()
    ctx.fill()


def school_wall(ctx, t, u):
    ctx.rectangle(SCHOOL_X, -900, 900, 920)
    vgrad(ctx, SCHOOL_X, -900, SCHOOL_X + 900, 20, (46, 24, 22), (28, 14, 14))
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.set_line_width(2)
    for r in range(0, 18):
        ctx.move_to(SCHOOL_X, -900 + r * 52)
        ctx.line_to(SCHOOL_X + 900, -900 + r * 52)
        for k in range(10):
            ctx.move_to(SCHOOL_X + k * 90 + (45 if r % 2 else 0), -900 + r * 52)
            ctx.line_to(SCHOOL_X + k * 90 + (45 if r % 2 else 0), -900 + (r + 1) * 52)
    ctx.stroke()
    ctx.set_source_rgb(0.08, 0.05, 0.05)
    ctx.rectangle(SCHOOL_X, 0, 900, 30)
    ctx.fill()
    # notice
    ea.rrect(ctx, SCHOOL_X + 80, -470, 220, 74, 6)
    ctx.set_source_rgb(0.95, 0.94, 0.9)
    ctx.fill()
    text(ctx, "DOORS CLOSED", SCHOOL_X + 190, -440, 28, RED, 1, "c", False, "cond", 1.0)
    text(ctx, "THE SHOW HAS STARTED", SCHOOL_X + 190, -414, 15, (40, 40, 60), 1, "c", False, "cond", 1.0)

    def stage_content():
        ctx.save()
        stage_scene(ctx, t, fall=0.0)
        kid_draw(ctx, kid_pose(t, "wave"), t)
        ctx.restore()
    window_pane(ctx, SCHOOL_X + 190, -40, 240, 340, t, stage_content)
    radial(ctx, (SCHOOL_X + 190, -220), 320, (255, 214, 150), 0.20)


def run_x(u):
    if u < 2.8:
        return -200.0 + (SCHOOL_X - 40 + 200) * prog(u, 0.0, 2.8) ** 0.9
    return SCHOOL_X - 8.0


def scene_run(ctx, t, u):
    xd = run_x(u)
    cxx = min(xd + 130, SCHOOL_X - 40 + 40) if u < 2.9 else lerp(SCHOOL_X + 60, SCHOOL_X + 100, prog(u, 2.9, 4.0))
    z = 2.6 if u < 2.9 else lerp(2.6, 2.5, ease_in_out_sine(prog(u, 2.9, 4.0)))
    ctx.save()
    cam(ctx, cxx, -170 if u < 2.9 else -190, z)
    city_bg(ctx, t, cxx, -170)
    school_wall(ctx, t, u)

    def drawd():
        if u < 2.8:
            dp = loco(RUN, xd)
        elif u < 3.4:
            run = loco(RUN, SCHOOL_X - 8.0)
            dp = blend(run, pose("79_73", t, SCHOOL_X - 8.0, 0.0, loop=(1.0, 3.0)), smoothstep(prog(u, 2.8, 3.3)))
        else:
            dp = pose("79_69", 0.9 + prog(u, 3.4, 4.0) * 1.2, SCHOOL_X - 8.0, 0.0)
        if 3.0 <= u < 3.4:
            dp = dict(dp, arms="given", hN=(SCHOOL_X + 34, -170), hF=(SCHOOL_X + 28, -148))
        dad(ctx, dp, t)
    reflect(ctx, drawd)
    shadow(ctx, xd, 8, 50, 0.5)
    drawd()
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ montage
def scene_fence(ctx, t, u):
    ctx.save()
    cam(ctx, 40, -170, 2.9)
    vgrad(ctx, -900, -1200, 900, 0, (14, 22, 52), (60, 80, 120))
    # snowy field, goal, kid with ball
    vgrad(ctx, -900, 0, 900, 400, (190, 200, 220), (120, 130, 160))
    ctx.set_source_rgb(0.9, 0.9, 0.95)
    ctx.set_line_width(5)
    ctx.rectangle(-300, -110, 80, 110)
    ctx.stroke()
    kp = pose("10_01", 3.0 + (u % 1.4) * 1.4, -110.0, 0.0)
    person(ctx, kp, "A", t, KIDW, 0.75, False, lambda c, pp: crown(c, pp), 0.0)
    xb = -90 + 200 * ((u % 1.4) / 1.4)
    ctx.arc(xb, -12 - 40 * abs(math.sin((u % 1.4) * 4)) * 0.3, 8, 0, 2 * math.pi)
    ctx.set_source_rgb(1, 1, 1)
    ctx.fill()
    # snow
    for i in range(120):
        ph = (t * 0.35 + hn(i)) % 1.0
        ctx.set_source_rgba(1, 1, 1, 0.7)
        ctx.arc(-500 + hn(i + 3) * 1100 + 30 * math.sin(t + i), -700 + ph * 800, 2.4, 0, 2 * math.pi)
        ctx.fill()
    # lamp
    cone(ctx, 330, -520, 0, 40, 420, (255, 236, 190), 0.25)
    # dad in front of the fence, arms up
    dp = pose("79_69", 0.9 + prog(u, 0.2, 1.5) * 1.3, 120.0, 0.0)
    shadow(ctx, 120, 6, 46, 0.4)
    dad(ctx, dp, t)
    # the chain-link fence over everything
    ctx.set_source_rgba(0.75, 0.82, 0.95, 0.30)
    ctx.set_line_width(2.0)
    for k in range(-30, 30):
        ctx.move_to(-900 + k * 44, -700)
        ctx.line_to(-900 + k * 44 + 880, 120)
        ctx.move_to(900 - k * 44, -700)
        ctx.line_to(900 - k * 44 - 880, 120)
    ctx.stroke()
    ctx.set_source_rgb(0.3, 0.34, 0.42)
    ctx.set_line_width(9)
    ctx.move_to(-900, -690)
    ctx.line_to(900, -690)
    ctx.move_to(300, -700)
    ctx.line_to(300, 40)
    ctx.move_to(-300, -700)
    ctx.line_to(-300, 40)
    ctx.stroke()
    ctx.restore()


def scene_cake(ctx, t, u):
    ctx.save()
    cam(ctx, 40, -190, 2.6)
    ctx.rectangle(-900, -1000, 1800, 1100)
    vgrad(ctx, -900, -1000, 900, 100, (42, 22, 20), (24, 12, 12))
    ctx.set_source_rgba(0, 0, 0, 0.3)
    for r in range(22):
        ctx.move_to(-900, -1000 + r * 52)
        ctx.line_to(900, -1000 + r * 52)
    ctx.stroke()
    # lit window with the family inside
    wx, wy, ww, wh = -40.0, -100.0, 420.0, 330.0
    ctx.rectangle(wx - ww / 2, wy - wh, ww, wh)
    ctx.save()
    ctx.clip()
    vgrad(ctx, wx - ww / 2, wy - wh, wx + ww / 2, wy, (255, 224, 170), (214, 150, 90))
    # table + cake + mum + kid
    ctx.set_source_rgb(0.5, 0.3, 0.16)
    ctx.rectangle(wx - ww / 2, wy - 60, ww, 60)
    ctx.fill()
    ctx.rectangle(wx - 40, wy - 96, 80, 36)
    ctx.set_source_rgb(0.95, 0.9, 0.85)
    ctx.fill()
    for k in (-24, -8, 8, 24):
        ctx.set_source_rgb(0.9, 0.3, 0.3)
        ctx.rectangle(wx + k - 2, wy - 120, 4, 24)
        ctx.fill()
        fl = 0.6 + 0.4 * math.sin(t * 12 + k)
        ctx.set_source_rgba(1, 0.8, 0.3, fl)
        ctx.arc(wx + k, wy - 126, 5, 0, 2 * math.pi)
        ctx.fill()
    kp = pose("79_73", t, wx - 120, wy - 20, loop=(1.0, 3.0))
    person(ctx, kp, "A", t, KIDW, 0.5, False, lambda c, pp: crown(c, pp), wy - 20)
    mp = pose("79_73", t + 0.6, wx + 130, wy - 20, loop=(1.0, 3.0))
    person(ctx, mp, "E", t, (186, 96, 120), 0.52, True, None, wy - 20)
    ctx.restore()
    ctx.set_source_rgb(0.05, 0.03, 0.03)
    ctx.set_line_width(10)
    ctx.rectangle(wx - ww / 2, wy - wh, ww, wh)
    ctx.stroke()
    ctx.move_to(wx, wy - wh)
    ctx.line_to(wx, wy)
    ctx.stroke()
    radial(ctx, (wx, wy - 160), 380, (255, 200, 130), 0.18)
    vgrad(ctx, -900, 100, 900, 500, (18, 14, 20), (8, 6, 10))
    # dad outside in the dark, gift in hand
    def gift(c, pp):
        x, y = pp["hN"]
        c.rectangle(x - 16, y - 8, 34, 30)
        c.set_source_rgb(*[v / 255 for v in CYAN])
        c.fill_preserve()
        c.set_source_rgb(0.04, 0.1, 0.2)
        c.set_line_width(2.4)
        c.stroke()
        c.set_source_rgb(*[v / 255 for v in GOLD])
        c.rectangle(x - 3, y - 8, 6, 30)
        c.fill()
    dp = pose("79_73", t, 190.0, 0.0, loop=(1.0, 3.0))
    dp = dict(dp, arms="given", hN=(dp["pelvis"][0] + 36, dp["pelvis"][1] + 6), hF=(dp["pelvis"][0] + 30, dp["pelvis"][1] + 2))
    dad(ctx, dp, t, deco=gift)
    ctx.restore()


def scene_room(ctx, t, u):
    ctx.save()
    cam(ctx, 40, -180, 3.0)
    vgrad(ctx, -900, -1000, 900, 0, (10, 16, 38), (24, 34, 66))
    # moon window
    ctx.save()
    ctx.translate(200, -420)
    ctx.rectangle(-90, -110, 180, 220)
    ctx.set_source_rgb(0.16, 0.24, 0.5)
    ctx.fill()
    ctx.set_source_rgba(0.7, 0.85, 1.0, 0.35)
    ctx.move_to(-90, 110)
    ctx.line_to(-20, -110)
    ctx.line_to(40, -110)
    ctx.line_to(-30, 110)
    ctx.fill()
    ctx.set_source_rgb(0.05, 0.07, 0.15)
    ctx.set_line_width(8)
    ctx.rectangle(-90, -110, 180, 220)
    ctx.stroke()
    ctx.move_to(0, -110)
    ctx.line_to(0, 110)
    ctx.stroke()
    ctx.restore()
    cone(ctx, 40, -900, 0, 40, 600, (150, 190, 255), 0.0)
    vgrad(ctx, -900, 0, 900, 260, (14, 20, 44), (6, 8, 18))
    # bed
    ctx.rectangle(-260, -70, 260, 70)
    ctx.set_source_rgb(0.18, 0.26, 0.5)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.04, 0.05, 0.12)
    ctx.set_line_width(4)
    ctx.stroke()
    # little desk with the kid's old shoes and a lamp
    ctx.rectangle(130, -150, 130, 150)
    ctx.set_source_rgb(0.10, 0.12, 0.26)
    ctx.fill()
    radial(ctx, (190, -190), 220, (255, 200, 120), 0.45)
    ctx.set_source_rgb(0.9, 0.7, 0.3)
    ctx.arc(190, -176, 14, math.pi, 2 * math.pi)
    ctx.fill()
    # dad sits on the bed edge wrapping a small gift
    dp = pose("13_04", 2.2, -60.0, 0.0)
    def wrap(c, pp):
        x, y = pp["pelvis"][0] + 46, pp["pelvis"][1] + 16
        c.rectangle(x - 18, y - 14, 38, 30)
        c.set_source_rgb(*[v / 255 for v in CYAN])
        c.fill_preserve()
        c.set_source_rgb(0.04, 0.1, 0.2)
        c.set_line_width(2.4)
        c.stroke()
        c.set_source_rgb(*[v / 255 for v in GOLD])
        c.set_line_width(5)
        c.move_to(x, y - 14)
        c.line_to(x, y + 16)
        c.move_to(x - 18, y + 1)
        c.line_to(x + 20, y + 1)
        c.stroke()
    shadow(ctx, -60, 8, 50, 0.4)
    dad(ctx, dp, t, deco=wrap)
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ last bus + graduation street
def bus(ctx, x, y, t, moving=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rectangle(0, -150, 460, 150)
    g = cairo.LinearGradient(0, -150, 0, 0)
    g.add_color_stop_rgb(0, 0.28, 0.20, 0.46)
    g.add_color_stop_rgb(1, 0.14, 0.10, 0.28)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(0.03, 0.02, 0.07)
    ctx.set_line_width(5)
    ctx.stroke()
    for k in range(7):
        ctx.rectangle(24 + k * 60, -124, 44, 50)
        ctx.set_source_rgb(1.0, 0.82, 0.5)
        ctx.fill()
        ctx.set_source_rgb(0.2, 0.12, 0.1)
        ctx.arc(46 + k * 60, -92, 11, 0, 2 * math.pi)
        ctx.fill()
    ea.rrect(ctx, 330, -176, 110, 28, 6)
    ctx.set_source_rgb(0.06, 0.05, 0.08)
    ctx.fill()
    text(ctx, "LAST BUS", 385, -154, 20, AMBER, 1, "c", False, "cond", 2.0)
    for wx in (90, 370):
        ctx.arc(wx, 0, 30, 0, 2 * math.pi)
        ctx.set_source_rgb(0.04, 0.04, 0.06)
        ctx.fill()
        ctx.set_source_rgb(0.4, 0.4, 0.46)
        ctx.arc(wx, 0, 12, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(*[c / 255 for c in RED])
    ctx.rectangle(-4, -70, 8, 24)
    ctx.fill()
    radial(ctx, (-4, -58), 120, RED, 0.5)
    ctx.restore()


def bus_x(u):
    return 600.0 + 1400.0 * ease_in_cubic(prog(u, 0.8, 2.6))


def grad_building(ctx, x, t, lit):
    ctx.rectangle(x, -540, 640, 560)
    vgrad(ctx, x, -540, x + 640, 20, (34, 34, 52), (18, 18, 30))
    for r in range(4):
        for k in range(5):
            ctx.set_source_rgba(1.0, 0.86, 0.55, 0.35 + 0.5 * lit)
            ctx.rectangle(x + 44 + k * 116, -480 + r * 120, 66, 80)
            ctx.fill()
    ea.rrect(ctx, x + 180, -230, 280, 50, 6)
    ctx.set_source_rgb(0.12, 0.2, 0.46)
    ctx.fill()
    text(ctx, "GRADUATION", x + 320, -194, 34, CREAM, 1, "c", False, "cond", 3.0)
    ctx.rectangle(x + 250, -170, 140, 170)
    ctx.set_source_rgba(1.0, 0.96, 0.82, 0.9)
    ctx.fill()
    radial(ctx, (x + 320, -90), 420, (255, 240, 200), 0.55 * lit)


def scene_bus(ctx, t, u):
    xd = lerp(-60.0, 470.0, ease_in_out_sine(prog(u, 0.0, 1.3)))
    stopped = prog(u, 1.3, 1.6) * (1.0 - prog(u, 2.3, 2.6))
    if u >= 2.3:
        xd = 470.0 + 1200.0 * (prog(u, 2.3, 3.3)) ** 1.1
    cxx = lerp(330.0, 620.0, prog(u, 0.0, 1.6)) if u < 2.3 else 620.0 + (xd - 470.0) * 0.8
    ctx.save()
    cam(ctx, cxx, -170, 2.5)
    city_bg(ctx, t, cxx, -170)
    # bus stop
    ctx.set_source_rgb(0.5, 0.5, 0.56)
    ctx.rectangle(560, -280, 6, 280)
    ctx.fill()
    ea.rrect(ctx, 530, -330, 70, 44, 5)
    ctx.set_source_rgb(0.1, 0.22, 0.52)
    ctx.fill()
    text(ctx, "BUS", 565, -300, 26, CREAM, 1, "c", False, "cond", 2.0)
    grad_building(ctx, 1500.0, t, smoothstep(prog(u, 2.4, 3.3)))
    bus(ctx, bus_x(u), 0.0, t)
    if u > 0.8:
        for i in range(8):
            ph = ((u - 0.8) * 1.4 + i / 8.0) % 1.0
            ctx.set_source_rgba(0.6, 0.6, 0.7, 0.22 * (1 - ph))
            ctx.arc(bus_x(u) - 20 - 160 * ph, -26 - 20 * ph, 14 + 40 * ph, 0, 2 * math.pi)
            ctx.fill()

    def drawd():
        if u < 1.3:
            dp = loco(RUN, xd)
        elif u < 2.3:
            run = loco(RUN, 470.0)
            tired = pose("79_71", 3.2 + (u - 1.3) * 0.8, 470.0, 0.0)
            dp = blend(run, tired, smoothstep(prog(u, 1.3, 1.7)))
            dp = blend(dp, pose("79_73", t, 470.0, 0.0, loop=(1.0, 3.0)), smoothstep(prog(u, 1.8, 2.3)))
        else:
            dp = blend(pose("79_73", t, 470.0, 0.0, loop=(1.0, 3.0)), loco(RUN, xd), smoothstep(prog(u, 2.3, 2.55)))
            dp = shift_x(dp, xd - 470.0) if u < 2.55 else dp

        def fl(c, pp):
            x, y = pp["hN"]
            flyer_sheet(c, x, y, 0.8)
        dad(ctx, dp, t, deco=fl)
    reflect(ctx, drawd)
    shadow(ctx, xd, 8, 50, 0.5)
    drawd()
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ the empty graduation hall
def hall_bg(ctx, t, spot=1.0, zoom_banner=True):
    vgrad(ctx, -1800, -1400, 1800, 0, (8, 12, 28), (22, 30, 56))
    # banner
    ea.rrect(ctx, -330, -980, 660, 90, 8)
    ctx.set_source_rgb(0.16, 0.24, 0.52)
    ctx.fill()
    text(ctx, "GRADUATION", 0, -914, 64, CREAM, 0.95, "c", False, "cond", 5.0)
    for i in range(-5, 6):
        if abs(i) < 2 and False:
            continue
        ctx.set_source_rgb(0.12, 0.18, 0.40)
        ctx.rectangle(i * 250 - 40, -760, 80, 120)
        ctx.fill()
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.18)
        ctx.rectangle(i * 250 - 40, -760, 80, 120)
        ctx.fill()
    vgrad(ctx, -1800, -40, 1800, 400, (20, 26, 48), (8, 10, 22))
    # chair rows in perspective (far -> near)
    for r in range(13, -1, -1):
        s = 0.16 + 0.07 * (13 - r) ** 0.95 * 0.55
        yy = -60 - 12 * r + (13 - r) * 0
        yy = -30 - 20 * r * 1.15
        s = 0.95 * (0.84 ** r)
        yy = -(1 - 0.84 ** r) * 520 - 40 * s - 24
        n = int(1900 / (150 * s)) + 1
        for k in range(-n, n + 1):
            x = k * 150 * s
            if abs(x) < 60 * s and r < 2:
                continue
            ctx.save()
            ctx.translate(x, yy)
            ctx.scale(s, s)
            ctx.rectangle(-44, -110, 88, 54)
            ctx.set_source_rgb(0.15 + 0.02 * (13 - r) / 13, 0.18 + 0.02 * (13 - r) / 13, 0.30)
            ctx.fill_preserve()
            ctx.set_source_rgba(0, 0, 0, 0.55)
            ctx.set_line_width(3)
            ctx.stroke()
            ctx.rectangle(-44, -50, 88, 14)
            ctx.set_source_rgb(0.12, 0.14, 0.26)
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.5)
            ctx.rectangle(-38, -36, 8, 36)
            ctx.rectangle(30, -36, 8, 36)
            ctx.fill()
            ctx.restore()
    cone(ctx, 0, -1100, 0, 120, 520, (255, 244, 220), 0.30 * spot)
    floor_glow(ctx, 0, 6, 330, 64, (255, 244, 214), 0.65 * spot)
    for i in range(30):
        ph = (t * 0.15 + hn(i)) % 1.0
        ctx.set_source_rgba(1, 0.95, 0.75, 0.5 * math.sin(math.pi * ph))
        ctx.arc(-300 + hn(i + 3) * 600, -900 + ph * 700 * 0.5 + hn(i) * 300, 2.2, 0, 2 * math.pi)
        ctx.fill()


def tall_chair(ctx, x, sign_fall=0.0):
    """the DAD chair, seat at y=-88"""
    ctx.save()
    ctx.translate(x, 0)
    ctx.set_source_rgb(0.62, 0.50, 0.38)
    ctx.set_line_width(8)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-36, -88)
    ctx.line_to(-36, 0)
    ctx.move_to(32, -88)
    ctx.line_to(32, 0)
    ctx.stroke()
    ctx.rectangle(-42, -92, 82, 12)
    ctx.set_source_rgb(0.72, 0.58, 0.42)
    ctx.fill()
    ctx.set_source_rgb(0.62, 0.50, 0.38)
    ctx.set_line_width(8)
    ctx.move_to(-38, -92)
    ctx.line_to(-38, -200)
    ctx.stroke()
    ctx.save()
    ctx.translate(-78, -150)
    ctx.rotate(-0.12)
    ctx.scale(0.95, 0.95)
    sign(ctx)
    ctx.restore()
    ctx.restore()


def scene_empty(ctx, t, u):
    xd = lerp(-380.0, -20.0, ease_in_out_sine(prog(u, 0.0, 1.7)))
    cxx = lerp(-200.0, 0.0, ease_in_out_sine(prog(u, 0.0, 2.6)))
    z = lerp(2.0, 3.0, ease_in_out_sine(prog(u, 0.0, 2.9)))
    ctx.save()
    cam(ctx, cxx, -180, z)
    hall_bg(ctx, t)
    tall_chair(ctx, 0.0)
    shadow(ctx, 0, 8, 50, 0.4)

    def fl(c, pp):
        x, y = pp["hN"]
        if u < 1.6:
            flyer_sheet(c, x, y, 0.8)
    if u < 1.7:
        dp = loco(WALK, xd)
        dp = blend(dp, pose("79_71", 3.0, xd, 0.0), smoothstep(prog(u, 1.4, 1.7)))
        dad(ctx, dp, t, deco=fl)
    else:
        k = u - 1.7
        dp = pose("22_03", min(k, 6.0), 0.0, 0.0)
        a = loco(WALK, -20.0)
        dp = blend(shift_x(a, 20.0), dp, smoothstep(prog(k, 0.0, 0.25)))
        dad(ctx, dp, t)
        if k < 1.2:
            xx = 14 + 20 * k
            ctx.save()
            ctx.translate(-40 + 20 * k, -4 - 34 * (1 - k / 1.2) ** 2 + 60 * 0)
            ctx.rotate(0.4 * k)
            flyer_sheet(ctx, 0, 0, 0.8)
            ctx.restore()
        else:
            flyer_sheet(ctx, -30, -22, 0.8, 1.2)
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ the photo
def polaroid(ctx, u, t):
    """the photo (school play, DAD! circled in blue marker) and the zoom into the circle"""
    k_in = ease_out_cubic(prog(u, 0.0, 0.7))
    zoom = ease_in_out_sine(prog(u, 1.4, 2.5))
    sc = lerp(1.0, 7.0, zoom)
    ctx.save()
    ctx.translate(W / 2, H * 0.52 + (1 - k_in) * 900)
    ctx.rotate(-0.04 * (1 - zoom))
    ctx.scale(sc, sc)
    pw, ph = 780, 940
    base_y = -ph / 2 + 36 + (ph - 190) * 0.62
    cxw, cyw = 190 * 0.75, base_y - 495 * 0.75                                    # the circled window in card coords
    ctx.translate(-cxw * zoom, -cyw * zoom)
    ctx.rectangle(-pw / 2 + 12, -ph / 2 + 16, pw, ph)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    ctx.rectangle(-pw / 2, -ph / 2, pw, ph)
    ctx.set_source_rgb(0.97, 0.96, 0.92)
    ctx.fill()
    ctx.save()
    ctx.rectangle(-pw / 2 + 36, -ph / 2 + 36, pw - 72, ph - 190)
    ctx.clip()
    ctx.translate(0, -ph / 2 + 36 + (ph - 190) * 0.62)
    ctx.scale(0.75, 0.75)
    stage_scene(ctx, t, fall=0.0)
    kid_draw(ctx, kid_pose(t, "wave"), t)
    # the window high on the back wall with a tiny figure in it
    ctx.restore()
    wxc, wyc = cxw, cyw
    text(ctx, "school play  7 pm", 0, ph / 2 - 44, 38, (60, 70, 110), 1, "c", False, "cond", 2.0)
    # the son's gown sleeves hold the photo
    for sx_ in (-1, 1):
        ctx.save()
        ctx.translate(sx_ * (pw / 2 - 8), ph / 2 - 30)
        ctx.rotate(sx_ * -0.5)
        ctx.rectangle(-26, 0, 52, 480)
        ctx.set_source_rgb(*[c / 255 for c in NAVY])
        ctx.fill_preserve()
        ctx.set_source_rgb(0.03, 0.04, 0.1)
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.set_source_rgb(*[c / 255 for c in GOLD])
        ctx.rectangle(-26, 120, 52, 10)
        ctx.fill()
        ctx.arc(0, -4, 30, 0, 2 * math.pi)
        ctx.set_source_rgb(*[c / 255 for c in KIDW])
        ctx.fill_preserve()
        ctx.set_source_rgb(0.03, 0.04, 0.1)
        ctx.stroke()
        ctx.restore()
    # blue marker circle drawn in
    kd = prog(u, 0.7, 1.4)
    ctx.set_source_rgb(0.14, 0.32, 0.88)
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    n = int(80 * kd)
    ctx.set_line_width(7 / max(1.0, sc * 0.35))
    for i in range(n + 1):
        a = i / 80.0 * 2 * math.pi * 1.1 - 0.5
        rr = 44 + 3 * math.sin(a * 2) + a * 1.2
        px, py = wxc + math.cos(a) * rr * 0.9, wyc + math.sin(a) * rr * 1.1
        if i == 0:
            ctx.move_to(px, py)
        else:
            ctx.line_to(px, py)
    ctx.stroke()
    if kd > 0.8:
        text(ctx, "DAD!", wxc + 46, wyc - 40, 22, (36, 80, 220), smoothstep((kd - 0.8) * 5), "c", False, "cond", 2.0)
    ctx.restore()


def window_closeup(ctx, t, u):
    """inside the circle: the father at the school window in the rain"""
    vgrad(ctx, 0, 0, W, H, (62, 42, 30), (24, 16, 14))
    wx, wy, ww, wh = W / 2, H * 0.62, 620, 760
    ctx.rectangle(wx - ww / 2, wy - wh, ww, wh)
    vgrad(ctx, wx - ww / 2, wy - wh, wx + ww / 2, wy, (255, 230, 180), (200, 140, 80))
    ctx.set_source_rgb(0.05, 0.03, 0.03)
    ctx.set_line_width(16)
    ctx.rectangle(wx - ww / 2, wy - wh, ww, wh)
    ctx.stroke()
    ctx.set_line_width(12)
    ctx.move_to(wx, wy - wh)
    ctx.line_to(wx, wy)
    ctx.move_to(wx - ww / 2, wy - wh * 0.55)
    ctx.line_to(wx + ww / 2, wy - wh * 0.55)
    ctx.stroke()
    # father seen from inside: rain-wet, hands on the glass, face hidden
    ctx.save()
    ctx.translate(wx, wy - 40)
    ctx.scale(2.6, 2.6)
    dp = pose("79_73", t, 0.0, 0.0, loop=(1.0, 3.0))
    dad(ctx, dp, t)
    ctx.restore()
    ctx.save()
    ctx.rectangle(wx - ww / 2, wy - wh, ww, wh)
    ctx.clip()
    rain(ctx, t, 1.0)
    ctx.restore()
    # blue marker ring
    ctx.set_source_rgb(0.14, 0.32, 0.88)
    ctx.set_line_width(14)
    for j in range(2):
        for i in range(0, 121):
            a = i / 120.0 * 2 * math.pi
            rr = 560 + 20 * j + 8 * math.sin(a * 3 + j)
            px, py = wx + math.cos(a) * rr * 0.62, wy - wh / 2 + math.sin(a) * rr * 0.78
            ctx.line_to(px, py) if i else ctx.move_to(px, py)
        ctx.stroke()


def scene_photo(ctx, t, u):
    # u 0..3.2: hall holds (0..0.8), polaroid, zoom, window close-up
    if u < 0.7:
        scene_hall_embrace(ctx, t, 0.0)
    elif u < 2.0 + 0.9:
        scene_hall_embrace(ctx, t, 0.0, dim=0.55 * smoothstep(prog(u, 0.7, 1.2)))
        polaroid(ctx, u - 0.7, t)
    else:
        window_closeup(ctx, t, u - 2.9)


def hug_poses(t, k):
    """standing embrace: two mocap idle bodies leaning in, arms wrapped around each other's backs"""
    xa, xb = -38.0, 40.0
    a = pose("79_73", t, xa, 0.0, loop=(1.0, 3.0))
    b = pose("79_73", t + 0.7, xb, 0.0, loop=(1.0, 3.0))
    lean = 0.20 * smoothstep(k)
    a = dict(a, lean=lean + 0.02 * math.sin(t * 2.2))
    b = dict(b, lean=lean + 0.02 * math.sin(t * 2.2 + 1))
    sha = (a["pelvis"][0] + math.sin(a["lean"]) * 50, a["pelvis"][1] - math.cos(a["lean"]) * 50)
    shb = (b["pelvis"][0] + math.sin(b["lean"]) * 50, b["pelvis"][1] - math.cos(b["lean"]) * 50)
    a.update(arms="given", hN=(shb[0] + 10, shb[1] + 14), hF=(shb[0] + 14, shb[1] + 34))
    b.update(arms="given", hN=(sha[0] - 10, sha[1] + 14), hF=(sha[0] - 14, sha[1] + 34))
    return a, b


def scene_hall_embrace(ctx, t, k, dim=0.0, final=0.0):
    ctx.save()
    z = lerp(2.6, 3.0, 0.0)
    cam(ctx, 40, -150, z)
    hall_bg(ctx, t)
    tall_chair(ctx, 0.0)
    shadow(ctx, 0, 8, 60, 0.4)
    sp = pose("23_03", 4.8 + k * 0.6, 112.0, 0.0)
    ap = pose("22_03", 5.8 + k * 0.5, 0.0, 0.0)
    dad(ctx, ap, t)
    person(ctx, sp, "A", t, TEEN, 1.0, True, lambda c, pp: (gown(c, pp), grad_cap(c, pp)))
    ctx.restore()
    if dim > 0:
        ctx.set_source_rgba(0, 0, 0, dim)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()


# ------------------------------------------------------------------------------------------------------------------ the reunion + pull back
def scene_final(ctx, t, u):
    k = u / 2.6
    zoom = ease_in_out_sine(prog(u, 0.9, 2.6))
    z = lerp(3.0, 0.78, zoom)
    ctx.save()
    cam(ctx, lerp(40, 0, zoom), lerp(-150, -330, zoom), z)
    hall_bg(ctx, t, spot=1.0 + 0.3 * zoom)
    tall_chair(ctx, 0.0)
    shadow(ctx, 0, 8, 60, 0.4)
    # the son comforts / embraces: kneeling clip finishing, then standing beside him with a hand on his shoulder
    ha, hb = hug_poses(t, prog(u, 0.2, 1.2))
    sit = pose("22_03", 6.2, 0.0, 0.0)
    ap = blend(sit, ha, smoothstep(prog(u, 0.0, 0.7)))
    sp0 = pose("23_03", 6.0, 100.0, 0.0)
    sp = blend(sp0, hb, smoothstep(prog(u, 0.0, 0.7)))
    dad(ctx, ap, t)
    person(ctx, sp, "A", t, TEEN, 1.0, True, lambda c, pp: (gown(c, pp), grad_cap(c, pp)))
    # his cap slips off and lands on the floor
    w = max(0.0, u - 0.7)
    capy = min(-6.0, -150 + 700 * w * w)
    if u > 0.7:
        ctx.save()
        ctx.translate(-80 - 20 * min(w, 0.5), capy)
        ctx.rotate(1.2 * min(w, 0.6))
        ctx.rectangle(-20, -9, 40, 12)
        ctx.set_source_rgb(*[c / 255 for c in CAP])
        ctx.fill()
        ctx.restore()
    ctx.restore()


# ------------------------------------------------------------------------------------------------------------------ overlays
def captions(c2, t):
    spec = [(1.0, 3.3, [("DAD SAID HE'D COME.", False)]),
            (4.3, 5.5, [("HE'S LATE AGAIN.", False)]),
            (8.2, 10.2, [("YOU'RE ", False), ("NEVER", True), (" THERE.", False)]),
            (13.0, 15.0, [("I PROMISED HIM.", False)]),
            (18.0, 19.4, [("THAT'S MY BOY.", False)]),
            (24.9, 26.8, [("NOT TODAY.", False)]),
            (28.2, 30.0, [("I'M LATE AGAIN.", False)]),
            (31.8, 33.0, [("YOU WERE ALWAYS THERE.", False)])]
    for a, b, parts in spec:
        if a <= t < b:
            al = smoothstep((t - a) / 0.25) * (1.0 - smoothstep((t - b + 0.3) / 0.3))
            size = 78
            tw = sum(text_w(c2, s, size, "cond", 3.0) for s, _ in parts)
            if tw > 960:
                size *= 960.0 / tw
                tw = sum(text_w(c2, s, size, "cond", 3.0) for s, _ in parts)
            x = W / 2 - tw / 2
            for s, red in parts:
                w_ = text_w(c2, s, size, "cond", 3.0)
                text(c2, s, x + w_ / 2, 320 + 8 * (1 - al), size, RED if red else CREAM, al, "c", True, "cond", 3.0)
                x += w_


def ring_clock(c2, t):
    """indicator: a ring clock top-right; it runs fast through the rushing scenes and freezes on 7:00 at the end"""
    a = smoothstep(prog(t, 0.3, 0.9))
    cx, cy, r = 940.0, 168.0, 44.0
    c2.set_source_rgba(0.03, 0.04, 0.08, 0.6 * a)
    c2.arc(cx, cy, r + 8, 0, 2 * math.pi)
    c2.fill()
    c2.set_source_rgba(*rgb(CREAM, 0.9 * a))
    c2.set_line_width(4)
    c2.arc(cx, cy, r, 0, 2 * math.pi)
    c2.stroke()
    for i in range(12):
        ang = i * math.pi / 6
        c2.set_line_width(3 if i % 3 == 0 else 1.6)
        c2.move_to(cx + (r - 8) * math.sin(ang), cy - (r - 8) * math.cos(ang))
        c2.line_to(cx + (r - 2) * math.sin(ang), cy - (r - 2) * math.cos(ang))
        c2.stroke()
    # minute hand: runs while he is rushing, stands still on the play / the hall
    if t < 12.0:
        mins = 0.0
    elif t < 24.0:
        mins = (t - 12.0) * 3.3
    elif t < 30.0:
        mins = 40.0 + (t - 24.0) * 3.0
    else:
        mins = 58.0 + 2.0 * smoothstep(prog(t, 33.0, 35.0))
    ang_m = 2 * math.pi * mins / 60.0
    ang_h = 2 * math.pi * (6.0 + mins / 60.0) / 12.0
    c2.set_source_rgba(*rgb(AMBER, a))
    c2.set_line_width(5)
    c2.set_line_cap(cairo.LINE_CAP_ROUND)
    c2.move_to(cx, cy)
    c2.line_to(cx + 22 * math.sin(ang_h), cy - 22 * math.cos(ang_h))
    c2.stroke()
    c2.set_source_rgba(*rgb(CREAM, a))
    c2.set_line_width(3.4)
    c2.move_to(cx, cy)
    c2.line_to(cx + 34 * math.sin(ang_m), cy - 34 * math.cos(ang_m))
    c2.stroke()


def fade_of(t):
    k = 1.0
    for c in (12.0, 24.0):
        k = min(k, abs(t - c) / 0.25 if abs(t - c) < 0.25 else 1.0)
    for c in (20.9, 22.3):
        k = min(k, 0.15 + abs(t - c) / 0.18 if abs(t - c) < 0.15 else 1.0)
    return clamp(k)


# ------------------------------------------------------------------------------------------------------------------ frame
def render_frame(t):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    name, a, b = scene_at(t)
    u = t - a
    ctx.rectangle(0, 0, W, H)
    ctx.set_source_rgb(0.02, 0.02, 0.04)
    ctx.fill()
    if name == "stageA":
        scene_stageA(ctx, t)
    elif name == "stageB":
        scene_stageB(ctx, t, u)
    elif name == "hall":
        scene_hall(ctx, t, u)
    elif name == "ware":
        scene_ware(ctx, t, u)
    elif name == "run":
        scene_run(ctx, t, u)
    elif name == "fence":
        scene_fence(ctx, t, u)
    elif name == "cake":
        scene_cake(ctx, t, u)
    elif name == "room":
        scene_room(ctx, t, u)
    elif name == "bus":
        scene_bus(ctx, t, u)
    elif name == "empty":
        scene_empty(ctx, t, u)
    elif name == "photo":
        scene_photo(ctx, t, u)
    else:
        scene_final(ctx, t, u)
    if name in ("run", "bus"):
        rain(ctx, t, 1.0)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.30, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    ring_clock(c2, t)
    captions(c2, t)
    if t > 33.9:
        k1 = ease_out_cubic(prog(t, 33.9, 34.5))
        k2 = ease_out_cubic(prog(t, 34.5, 35.1))
        old_lines(c2, "HE WAS ALWAYS LATE.", "HE WAS ALWAYS THERE.", k1, k2)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4) * min(1.0, t / 0.15 + 0.3) * fade_of(t)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ------------------------------------------------------------------------------------------------------------------ jobs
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
        ts = [float(x) for x in sys.argv[2:]] or [0.6, 2.4, 3.6, 4.8, 6.4, 8.6, 10.4, 11.4, 13.0, 14.6, 16.6, 18.4, 19.9, 21.5, 23.0, 25.0, 26.4, 28.0, 29.6, 31.0, 32.4, 34.6]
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
