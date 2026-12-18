#!/usr/bin/env python3
"""DAY 47 - 'Day 1 gets laughed at. Day 47 gets respect.'   35 s, 60 fps, silent.

Same idea and the same beats as the reference (a mocked beginner trains for 47 days and comes back), our own design:
  1  the gym: the beginner fails with an empty bar, the big guy and two girls laugh and film, he presses a huge bar to show off
  2  the beginner's face turns to resolve -> a 5:00 alarm -> a plate of food
  3  a night walk in the rain -> pull-ups in a garage
  4  a notebook, DAY 47, with tally marks -> a montage of squats and deadlifts, the days counting up, the body growing
  5  the transformation, then a golden door with a huge silhouette in it
  6  back in the gym: the same big bar goes overhead like nothing; the laughers freeze; the shaker drops

  python3 ea14.py stills [t ...]  |  python3 ea14.py motion  |  python3 ea14.py render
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
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, INK, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, ease_in_cubic, lerp, hn, radial, col, text, text_w, rrect,
                capsule, disc, ik2, THIGH, SHIN, UPPER, FORE)
from ea3 import post
from ea4 import flat_gait, pw_keys, clamp_reach

DUR = 35.0
NF = int(DUR * FPS)
OUT_NAME = "day47_60fps.mp4"
QA = "qa14"
# scene starts
T_S1, T_FACE, T_BED, T_PLATE, T_RAIN, T_GARAGE, T_BOOK, T_MONT, T_TRANS, T_DOOR, T_FIN = 0.0, 7.5, 8.7, 10.2, 11.0, 13.3, 15.5, 17.5, 22.0, 24.2, 25.5
SKIN_ALPHA = (214, 160, 115)
HOODIE, SHORTS, TANK_BLACK, TANK_RED = (92, 112, 168), (30, 34, 46), (44, 48, 64), (210, 38, 46)
BAR_GREY = (176, 182, 192)
PLATES = [(222, 40, 52), (46, 96, 214), (244, 200, 44)]


# ===================================================================================================== rig helpers
def mk(pel, lean, fL, fR, hN, hF, t=0.0, bulk=1.0, skin=None, slump=0.0, plL=True, plR=True):
    return dict(pelvis=pel, fL=fL, fR=fR, plL=plL, plR=plR, lean=lean, swing=0.0, c=0.0, kind="stand", arms="given", hN=hN, hF=hF, slump=slump,
                breath=math.sin(t * 3.0), bulk=bulk, skin=skin)


def sh_of(pel, lean):
    return (pel[0] + math.sin(lean) * 50.0, pel[1] - math.cos(lean) * 50.0)


def stand(x, t, lean=0.05, bulk=1.0, skin=None, slump=0.0, dy=0.0, pose="hang", wide=0.0):
    pel = (x, -76.0 + dy)
    sh = sh_of(pel, lean)
    if pose == "hang":
        hN, hF = (sh[0] + 4, sh[1] + 52), (sh[0] - 3, sh[1] + 52)
    elif pose == "hip":
        hN, hF = (sh[0] + 20, sh[1] + 36), (sh[0] - 14, sh[1] + 36)
    elif pose == "point":
        hN, hF = (sh[0] + 54, sh[1] + 2), (sh[0] - 14, sh[1] + 36)
    elif pose == "flex":
        hN, hF = (sh[0] + 28, sh[1] - 26), (sh[0] - 22, sh[1] - 28)
    elif pose == "up":
        hN, hF = (sh[0] + 26, sh[1] - 40), (sh[0] + 6, sh[1] - 48)
    else:
        hN, hF = (sh[0] + 4, sh[1] + 52), (sh[0] - 3, sh[1] + 52)
    return mk(pel, lean, (x - 9 - wide, -3.0), (x + 11 + wide, -3.0), hN, hF, t, bulk, skin, slump)


def lift(x, u, t, bulk=1.0, skin=None):
    """a deadlift: u 0 = bar on the floor, 1 = lockout. The hands hang straight below the shoulders, so the bar follows them"""
    lean = lerp(0.95, 0.08, u)
    pel = (x, lerp(-46.0, -76.0, u))
    sh = sh_of(pel, lean)
    hand = (sh[0] + 6, sh[1] + 52)
    return mk(pel, lean, (x - 12, -3.0), (x + 14, -3.0), hand, (hand[0] - 5, hand[1] + 1), t, bulk, skin)


def press(x, u, t, bulk=1.0, skin=None):
    """overhead press: u 0 = bar at the shoulders, 1 = locked out above the head"""
    lean = lerp(0.10, -0.02, u)
    pel = (x, -76.0 + 5.0 * math.sin(u * math.pi))
    sh = sh_of(pel, lean)
    hand = (sh[0] + 8, sh[1] - lerp(8.0, 52.0, u))
    return mk(pel, lean, (x - 10, -3.0), (x + 12, -3.0), hand, (hand[0] - 5, hand[1] + 1), t, bulk, skin)


def squat(x, u, t, bulk=1.0, skin=None):
    """u 0 = the bottom of the squat, 1 = standing; the bar rests across the shoulders"""
    lean = lerp(0.66, 0.10, u)
    pel = (x, lerp(-36.0, -76.0, u))
    sh = sh_of(pel, lean)
    hand = (sh[0] + 12, sh[1] - 8)
    return mk(pel, lean, (x - 20, -3.0), (x + 22, -3.0), hand, (hand[0] - 4, hand[1] + 1), t, bulk, skin)


def pullup(x, u, t, bar_y=-232.0, bulk=1.0, skin=None):
    """u 0 = hanging, 1 = chin over the bar"""
    lean = lerp(0.02, 0.0, u)
    pel = (x, bar_y + lerp(112.0, 78.0, u))
    hand = (x + 6, bar_y)
    fL = (x - 8 + 6 * math.sin(u * 3), pel[1] + lerp(70.0, 56.0, u))
    fR = (x + 10 + 6 * math.sin(u * 3 + 1.0), pel[1] + lerp(70.0, 56.0, u) + 4)
    p = mk(pel, lean, fL, fR, hand, (hand[0] - 7, hand[1]), t, bulk, skin, plL=False, plR=False)
    return p


def blend2(a, b, k):
    k = clamp(k)
    out = dict(b)
    for key in ("pelvis", "fL", "fR", "hN", "hF"):
        out[key] = (lerp(a[key][0], b[key][0], k), lerp(a[key][1], b[key][1], k))
    for key in ("lean", "slump", "bulk"):
        out[key] = lerp(a[key], b[key], k)
    out["plL"] = out["plR"] = k >= 1.0
    return out


def walk(x0, y, s, t, lean=0.12, bulk=1.0, skin=None, SLw=62.0):
    g = flat_gait(x0, y, s, SLw, t, hip=60.0, lift=14.0, lean=lean)
    g["arms"] = "swing"
    g["bulk"] = bulk
    g["skin"] = skin
    return clamp_reach(g, 78.0)


# ===================================================================================================== faces, clothes, props
def face(ctx, head, expr, t=0.0, k=1.0, ink=(20, 18, 26)):
    hx, hy = head
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*col(ink))
    ctx.set_line_width(1.9 * k)
    ex1, ex2, ey = hx + 1.5 * k, hx + 7.5 * k, hy - 1.5 * k
    mx, my = hx + 5.5 * k, hy + 7.0 * k

    def eyes(r=1.6):
        for ex in (ex1, ex2):
            ctx.arc(ex, ey, r * k, 0, 2 * math.pi)
            ctx.fill()
    if expr == "neutral":
        eyes()
        ctx.move_to(mx - 3 * k, my)
        ctx.line_to(mx + 3 * k, my)
        ctx.stroke()
    elif expr == "sad":
        eyes()
        ctx.move_to(ex1 - 3 * k, ey - 3.5 * k)
        ctx.line_to(ex1 + 2.5 * k, ey - 6.5 * k)
        ctx.move_to(ex2 - 2.5 * k, ey - 6.5 * k)
        ctx.line_to(ex2 + 3 * k, ey - 3.5 * k)
        ctx.stroke()
        ctx.arc(mx, my + 4 * k, 3.4 * k, math.radians(210), math.radians(330))
        ctx.stroke()
    elif expr == "angry":
        eyes()
        ctx.move_to(ex1 - 3 * k, ey - 6.5 * k)
        ctx.line_to(ex1 + 3 * k, ey - 3.2 * k)
        ctx.move_to(ex2 - 3 * k, ey - 3.2 * k)
        ctx.line_to(ex2 + 3 * k, ey - 6.5 * k)
        ctx.move_to(mx - 3.5 * k, my + 0.5 * k)
        ctx.line_to(mx + 3.5 * k, my - 0.5 * k)
        ctx.stroke()
    elif expr == "strain":
        for ex, sgn in ((ex1, 1), (ex2, -1)):
            ctx.move_to(ex - 2.5 * k, ey - 2.5 * k)
            ctx.line_to(ex + 1.5 * k * sgn, ey)
            ctx.line_to(ex - 2.5 * k, ey + 2.5 * k)
            ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.rectangle(mx - 4 * k, my - 1.5 * k, 8 * k, 4 * k)
        ctx.fill()
        ctx.set_source_rgba(*col(ink))
        ctx.rectangle(mx - 4 * k, my - 1.5 * k, 8 * k, 4 * k)
        ctx.stroke()
    elif expr == "laugh":
        for ex in (ex1, ex2):
            ctx.arc(ex, ey + 1.5 * k, 2.4 * k, math.radians(200), math.radians(340))
            ctx.stroke()
        ctx.arc(mx, my - 1.5 * k, 4.4 * k, 0, math.pi)
        ctx.close_path()
        ctx.fill()
    elif expr == "smug":
        eyes(1.3)
        ctx.move_to(ex1 - 3 * k, ey - 2.5 * k)
        ctx.line_to(ex1 + 3 * k, ey - 2.5 * k)
        ctx.move_to(ex2 - 3 * k, ey - 2.5 * k)
        ctx.line_to(ex2 + 3 * k, ey - 2.5 * k)
        ctx.move_to(mx - 3 * k, my + 0.5 * k)
        ctx.curve_to(mx - 1 * k, my + 3 * k, mx + 2 * k, my + 2 * k, mx + 4 * k, my - 1 * k)
        ctx.stroke()
    elif expr == "shock":
        for ex in (ex1, ex2):
            ctx.set_source_rgba(1, 1, 1, 1)
            ctx.arc(ex, ey, 3.5 * k, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*col(ink))
            ctx.arc(ex, ey, 3.5 * k, 0, 2 * math.pi)
            ctx.stroke()
            ctx.arc(ex + 0.6 * k, ey, 1.1 * k, 0, 2 * math.pi)
            ctx.fill()
        ctx.move_to(ex1 - 3 * k, ey - 6.5 * k)
        ctx.line_to(ex1 + 2 * k, ey - 7 * k)
        ctx.move_to(ex2 - 2 * k, ey - 7 * k)
        ctx.line_to(ex2 + 3 * k, ey - 6.5 * k)
        ctx.stroke()
        ctx.arc(mx, my + 1 * k, 2.8 * k, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def sweat(ctx, head, t, n=3, k=1.0):
    ctx.save()
    for i in range(n):
        ph = (t * 1.3 + i / n) % 1.0
        ctx.set_source_rgba(0.7, 0.9, 1.0, 0.9 * (1 - ph))
        ctx.arc(head[0] - 6 + 14 * hn(i) - 8 * ph, head[1] - 10 + 30 * ph, 2.0 * k, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def garment(ctx, pose, parts, who, kind, color=None):
    """a torso garment drawn over the figure: hoodie / tank / vest; shorts over the thighs; sleeves for the hoodie"""
    wide = (1.2 if who == "A" else 0.92) * pose.get("bulk", 1.0)
    pel = pose["pelvis"]
    N = parts["N"]
    lean = pose["lean"]
    dirN = (math.sin(lean), -math.cos(lean))
    top = (N[0] - dirN[0] * 6, N[1] - dirN[1] * 6)
    sh = (N[0] - dirN[0] * 5, N[1] - dirN[1] * 5)
    c = color or {"hoodie": HOODIE, "tank_black": TANK_BLACK, "tank_red": TANK_RED}[kind]
    # shorts
    for key in ("fL", "fR"):
        kk, _ = ik2(pel, pose[key], THIGH, SHIN, (1.0, 0.1))
        e = (lerp(pel[0], kk[0], 0.82), lerp(pel[1], kk[1], 0.82))
        capsule(ctx, pel, e, 7.6 * wide + 1.2, 6.4 * wide + 1.0, SHORTS, far=(key == "fL"))
    capsule(ctx, pel, top, 10.5 * wide + 1.5, 9.0 * wide + 1.5, c)
    if kind == "hoodie":
        hN, hF = parts["hands"]
        for hnd, far in ((hF, True), (hN, False)):
            el, hh = ik2(sh, hnd, UPPER, FORE, (-0.4, 1.0))
            capsule(ctx, sh, el, 4.8 * wide + 1.3, 3.9 * wide + 1.2, c, far=far)
            capsule(ctx, el, (lerp(el[0], hh[0], 0.82), lerp(el[1], hh[1], 0.82)), 3.9 * wide + 1.2, 3.7 * wide + 1.0, c, far=far)
        ctx.set_source_rgba(*col(c))                                                  # the hood bunched at the neck
        ctx.arc(N[0] - dirN[0] * 2 - 6, N[1] - dirN[1] * 2 + 2, 7.5 * wide, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35)                                            # the pouch pocket line
        ctx.set_line_width(1.6)
        ctx.arc(pel[0] + 2, pel[1] - 12, 8, math.radians(10), math.radians(170))
        ctx.stroke()
    else:                                                                              # bare, round shoulders and arms that swell
        skin_c = SKIN_ALPHA if who == "E" else (245, 246, 250)
        hN_, hF_ = parts["hands"]
        for hnd, far in ((hF_, True), (hN_, False)):
            el, _h = ik2(sh, hnd, UPPER, FORE, (-0.4, 1.0))
            mid = ((sh[0] + el[0]) / 2, (sh[1] + el[1]) / 2)
            capsule(ctx, sh, el, 6.2 * wide, 5.4 * wide, skin_c, far=far)
            disc(ctx, mid, 5.2 * wide, skin_c, 1.0, 1.8)
            disc(ctx, sh, 6.6 * wide, skin_c, 1.0, 1.8)
        ctx.set_source_rgba(*col(c))
        ctx.arc(top[0], top[1], 1.0, 0, 0.1)
        ctx.fill()
        # a deep tank neckline
        ctx.set_source_rgba(*col(SKIN_ALPHA if who == "E" else (245, 246, 250)))
        ctx.arc(top[0] + dirN[0] * 1.5, top[1] + dirN[1] * 1.5, 5.5 * wide, 0, 2 * math.pi)
        ctx.fill()


def barbell(ctx, hand, R, n_plates, t, far=(30.0, -12.0), plates=PLATES, shake=0.0):
    """a barbell seen at 3/4: a big near plate stack at the hands, a smaller far stack behind, the bar between them"""
    hx, hy = hand[0] + shake * math.sin(t * 60.0), hand[1] + shake * math.cos(t * 55.0)
    f = (hx + far[0], hy + far[1])
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.15, 0.16, 0.2)
    ctx.set_line_width(7.5)
    ctx.move_to(hx - 10, hy + 3)
    ctx.line_to(f[0] + 10, f[1] - 3)
    ctx.stroke()
    ctx.set_source_rgb(*[c / 255 for c in BAR_GREY])
    ctx.set_line_width(4.6)
    ctx.move_to(hx - 10, hy + 3)
    ctx.line_to(f[0] + 10, f[1] - 3)
    ctx.stroke()
    for (px, py, rr, dark) in ((f[0], f[1], R * 0.86, 0.55), (hx, hy, R, 1.0)):
        for i in range(n_plates):
            c = plates[i % len(plates)]
            ox, oy = (-5.0 * i, 1.5 * i) if rr == R else (-4.0 * i, 1.0 * i)
            disc(ctx, (px + ox, py + oy), rr * (1.0 - 0.08 * i), tuple(int(v * dark) for v in c), 1.0, 2.2)
            ctx.set_source_rgba(0, 0, 0, 0.28 * dark)
            ctx.set_line_width(1.8)
            ctx.arc(px + ox, py + oy, rr * (1.0 - 0.08 * i) * 0.66, 0, 2 * math.pi)
            ctx.stroke()
            if i == n_plates - 1:
                ctx.set_source_rgba(1, 1, 1, 0.22 * dark)
                ctx.arc(px + ox, py + oy, rr * (1.0 - 0.08 * i) * 0.88, math.radians(200), math.radians(290))
                ctx.set_line_width(3)
                ctx.stroke()
        disc(ctx, (px + (-5.0 * (n_plates - 1) if rr == R else -4.0 * (n_plates - 1)), py + (1.5 * (n_plates - 1) if rr == R else 1.0 * (n_plates - 1))), rr * 0.16, (150, 156, 166), 1.0, 1.6)


def girl(ctx, x, y, s, t, kind, mood, phone=True):
    """a frontal gym-goer: leggings, a crop top, a hairstyle; she films him or gasps"""
    tops = {"a": (236, 84, 150), "b": (60, 180, 200)}
    hair = {"a": (120, 70, 40), "b": (236, 200, 90)}
    c_top, c_hair = tops[kind], hair[kind]
    bob = (4.5 if mood == "laugh" else 2.0) * s * abs(math.sin(t * (9.0 if mood == "laugh" else 2.0) + (0 if kind == "a" else 1.3)))
    y = y - bob
    skin = (232, 188, 150)
    for dx_ in (-6, 6):
        capsule(ctx, (x + dx_ * s * 0.7, y - 78 * s), (x + dx_ * s, y - 3), 6.5 * s, 5.0 * s, (30, 32, 44))
        capsule(ctx, (x + dx_ * s, y - 3), (x + dx_ * s + 3 * s, y + 1), 5.0 * s, 4.0 * s, (210, 214, 226), outline=1.8)
    capsule(ctx, (x, y - 76 * s), (x, y - 120 * s), 11 * s, 9.5 * s, c_top)
    ctx.set_source_rgba(*col(skin))
    ctx.rectangle(x - 9 * s, y - 100 * s, 18 * s, 6 * s)
    ctx.fill()
    arm_up = mood in ("laugh", "shock")
    for sgn in (-1, 1):
        sh = (x + sgn * 11 * s, y - 116 * s)
        if sgn == 1 and phone:
            hnd = (x + 20 * s, y - 150 * s + 4 * s * math.sin(t * 4))
        elif mood == "shock":
            hnd = (x + sgn * 12 * s, y - 148 * s)
        else:
            hnd = (x + sgn * 20 * s, y - 84 * s)
        capsule(ctx, sh, hnd, 4.4 * s, 3.4 * s, skin)
        disc(ctx, hnd, 4 * s, skin, 1.0, 1.4)
    if phone:
        ph_ = (x + 20 * s, y - 158 * s + 4 * s * math.sin(t * 4))
        ctx.set_source_rgb(0.05, 0.05, 0.08)
        rrect(ctx, ph_[0] - 6 * s, ph_[1] - 9 * s, 12 * s, 18 * s, 2.5 * s)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.5, 0.8, 1.0, 0.85)
        rrect(ctx, ph_[0] - 5 * s, ph_[1] - 8 * s, 10 * s, 14 * s, 2 * s)
        ctx.fill()
        radial(ctx, ph_, 36 * s, (120, 190, 255), 0.35)
        ctx.restore()
    hd = (x, y - 134 * s)
    disc(ctx, (hd[0], hd[1] - 2 * s), 14 * s, c_hair, 1.0, 2.0)
    if kind == "a":
        disc(ctx, (hd[0] + 15 * s, hd[1] + 5 * s + 3 * s * math.sin(t * 3)), 6 * s, c_hair, 1.0, 1.6)
    disc(ctx, hd, 12 * s, skin, 1.0, 2.0)
    ctx.save()
    ctx.translate(hd[0] - 4.0 * s * 1.0, hd[1] + 1.0 * s)
    fk = 0.78 * s
    ink = (40, 24, 20)
    ex1, ex2, ey = 1.0, 9.0, -1.0
    ctx.set_source_rgba(*col(ink))
    ctx.set_line_width(1.6 * fk)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if mood == "laugh":
        for ex in (ex1, ex2):
            ctx.arc(ex * fk, (ey + 1) * fk, 2.4 * fk, math.radians(200), math.radians(340))
            ctx.stroke()
        ctx.arc(5 * fk, 5 * fk, 4.6 * fk, 0, math.pi)
        ctx.close_path()
        ctx.fill()
    else:
        for ex in (ex1, ex2):
            ctx.set_source_rgba(1, 1, 1, 1)
            ctx.arc(ex * fk, ey * fk, 3.2 * fk, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*col(ink))
            ctx.arc(ex * fk, ey * fk, 3.2 * fk, 0, 2 * math.pi)
            ctx.stroke()
            ctx.arc(ex * fk, ey * fk, 1.1 * fk, 0, 2 * math.pi)
            ctx.fill()
        ctx.arc(5 * fk, 6 * fk, 2.6 * fk, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()
    if mood == "shock":
        text(ctx, "!", x - 6 * s, y - 188 * s, 34 * s, (255, 235, 120), 1.0, face="cond", stroke=True)


def draw_man(ctx, pose, who, t, expr, outfit, mirror_x=None, bar=None, extra=None, sweat_n=0):
    """one rig character with a face and clothes. mirror_x: draw him facing left around that x. bar: (R, n_plates, shake) at his hands"""
    ctx.save()
    if mirror_x is not None:
        ctx.transform(cairo.Matrix(xx=-1, yx=0, xy=0, yy=1, x0=2 * mirror_x, y0=0))
    who_ = who
    if bar is not None:
        ctx.save()
        R, n, shk = bar
        barbell(ctx, pose["hN"], R, n, t, shake=shk)
        ctx.restore()
    parts = ea.draw_char(ctx, pose, who_, t)
    if outfit:
        garment(ctx, pose, parts, who_, outfit)
    face(ctx, parts["head"], expr, t)
    if sweat_n:
        sweat(ctx, parts["head"], t, sweat_n)
    if bar is not None:                                                                # the near plate in FRONT of the hands
        R, n, shk = bar
        ctx.save()
        barbell_front(ctx, pose["hN"], R, n, t, shk)
        ctx.restore()
    if extra:
        extra(ctx, parts)
    ctx.restore()
    return parts


def barbell_front(ctx, hand, R, n, t, shake=0.0):
    hx, hy = hand[0] + shake * math.sin(t * 60.0), hand[1] + shake * math.cos(t * 55.0)
    for i in range(n):
        c = PLATES[i % len(PLATES)]
        disc(ctx, (hx - 5.0 * i, hy + 1.5 * i), R * (1.0 - 0.08 * i), c, 1.0, 2.2)
        ctx.set_source_rgba(0, 0, 0, 0.28)
        ctx.set_line_width(1.8)
        ctx.arc(hx - 5.0 * i, hy + 1.5 * i, R * (1.0 - 0.08 * i) * 0.66, 0, 2 * math.pi)
        ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.24)
    ctx.arc(hx - 5.0 * (n - 1), hy + 1.5 * (n - 1), R * (1.0 - 0.08 * (n - 1)) * 0.88, math.radians(200), math.radians(290))
    ctx.set_line_width(3)
    ctx.stroke()
    disc(ctx, (hx - 5.0 * (n - 1), hy + 1.5 * (n - 1)), R * 0.15, (150, 156, 166), 1.0, 1.6)


# ===================================================================================================== worlds
def begin(ctx, cam):
    cx, cy, z = cam
    ctx.save()
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


def gym_bg(ctx, t, cam, blue=0.0, warm=0.0, dim=1.0):
    """the night gym: panelled wall, a skyline window, LED strips, racks, a mirror, a glossy floor. blue/warm: sweeping coloured spots"""
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.030 * dim, 0.055 * dim, 0.085 * dim)
    g.add_color_stop_rgb(0.7, 0.060 * dim, 0.105 * dim, 0.150 * dim)
    g.add_color_stop_rgb(1, 0.030 * dim, 0.050 * dim, 0.075 * dim)
    ctx.set_source(g)
    ctx.paint()
    begin(ctx, cam)
    xl, xr = cx - W / (2 * z) - 80, cx + W / (2 * z) + 80
    ctx.set_source_rgba(0.5, 0.8, 0.9, 0.05)                                          # wall panels
    ctx.set_line_width(2)
    for xx in range(int(xl // 140) * 140, int(xr) + 140, 140):
        ctx.move_to(xx, -900)
        ctx.line_to(xx, 0)
        ctx.stroke()
    # the window with a skyline
    for wx in (-95.0, 250.0):
        ctx.set_source_rgb(0.02, 0.04, 0.08)
        ctx.rectangle(wx, -520, 190, 360)
        ctx.fill()
        for q in range(70):
            qx = wx + 8 + (hn(q + int(wx)) * 172)
            qy = -512 + hn(q + 50 + int(wx)) * 340
            ctx.set_source_rgba(1.0, 0.82 - 0.2 * hn(q), 0.45, 0.35 + 0.5 * hn(q + 9))
            ctx.rectangle(qx, qy, 5, 7)
            ctx.fill()
        ctx.set_source_rgba(0.6, 0.85, 0.95, 0.25)
        ctx.set_line_width(3)
        ctx.rectangle(wx, -520, 190, 360)
        ctx.stroke()
    # LED strips and their glow on the wall
    for lx in (-260.0, 40.0, 340.0):
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        ctx.set_source_rgba(0.5, 1.0, 0.95, 0.9)
        ctx.rectangle(lx - 90, -760, 180, 6)
        ctx.fill()
        gr = cairo.LinearGradient(0, -756, 0, 0)
        gr.add_color_stop_rgba(0, 0.4, 0.9, 0.9, 0.16 * dim)
        gr.add_color_stop_rgba(1, 0.4, 0.9, 0.9, 0.0)
        ctx.set_source(gr)
        ctx.move_to(lx - 90, -756)
        ctx.line_to(lx + 90, -756)
        ctx.line_to(lx + 200, 0)
        ctx.line_to(lx - 200, 0)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    # a dumbbell rack, kettlebells, a mirror
    ctx.set_source_rgb(0.04, 0.06, 0.09)
    ctx.rectangle(-700, -110, 760, 8)
    ctx.rectangle(-700, -60, 760, 8)
    ctx.fill()
    for i in range(14):
        c = (0.10 + 0.04 * (i % 3), 0.12, 0.17)
        ctx.set_source_rgb(*c)
        ctx.arc(-690 + i * 54, -122, 11 + (i % 4) * 2, 0, 2 * math.pi)
        ctx.fill()
        ctx.arc(-690 + i * 54, -72, 11 + (i % 3) * 2, 0, 2 * math.pi)
        ctx.fill()
    for i, kx in enumerate((190.0, 225.0, 260.0)):
        ctx.set_source_rgb(0.10, 0.12, 0.17)
        ctx.arc(kx, -22, 17, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_line_width(5)
        ctx.arc(kx, -42, 9, math.pi, 2 * math.pi)
        ctx.stroke()
    # the floor: a glossy rubber with a reflection of the light
    gf = cairo.LinearGradient(0, 0, 0, 500)
    gf.add_color_stop_rgb(0, 0.10 * dim, 0.14 * dim, 0.20 * dim)
    gf.add_color_stop_rgb(1, 0.02 * dim, 0.03 * dim, 0.05 * dim)
    ctx.set_source(gf)
    ctx.rectangle(xl, 0, xr - xl, 1400)
    ctx.fill()
    ctx.set_source_rgba(0.6, 0.9, 1.0, 0.35)
    ctx.set_line_width(2.4)
    ctx.move_to(xl, 0)
    ctx.line_to(xr, 0)
    ctx.stroke()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (-30, 6), 520, (110, 220, 230), 0.10 * dim)
    if blue > 0:
        radial(ctx, (-380, -260), 700, (60, 110, 255), 0.30 * blue)
    if warm > 0:
        radial(ctx, (380, -260), 700, (255, 150, 60), 0.34 * warm)
    ctx.restore()
    ctx.restore()


def contact_shadow(ctx, x, y, w=60, a=0.5):
    ctx.save()
    ctx.translate(x, y + 1)
    ctx.scale(1.0, 0.22)
    radial(ctx, (0, 0), w, (0, 0, 0), a, op=cairo.OPERATOR_OVER)
    ctx.restore()


# ===================================================================================================== scene 1: the gym, mocked
def bulk_hero(t):
    if t < 11.0:
        return 0.78
    if t < 22.0:
        return lerp(0.78, 1.42, smoothstep((t - 11.0) / 11.0))
    if t < 23.0:
        return lerp(1.42, 1.95, smoothstep((t - 22.7) / 0.35))
    return 1.95


LAUGH_T = 1.5                                                                          # people laugh only AFTER the lift fails


def alpha_script(tl):
    """the big guy: laugh and point, clean and press the huge bar, flex. returns (pose, bar, expr)"""
    X = 20.0
    BK = 2.0
    if tl < LAUGH_T:
        return stand(X, tl, -0.02, BK, SKIN_ALPHA, pose="hip", wide=4.0), None, "smug"
    if tl < 2.3:
        e = smoothstep((tl - LAUGH_T) / 0.2)
        return stand(X + 2.5 * e * math.sin(tl * 13.0), tl, -0.04, BK, SKIN_ALPHA, pose="point", wide=4.0, dy=-5.0 * e * abs(math.sin(tl * 8.0))), None, "laugh"
    if tl < 3.5:
        u = smoothstep((tl - 2.3) / 1.2)
        return lift(X, u, tl, BK, SKIN_ALPHA), (40.0, 3, 0.0), "strain"
    if tl < 4.5:
        a = lift(X, 1.0, tl, BK, SKIN_ALPHA)
        b = press(X, smoothstep((tl - 3.5) / 0.7), tl, BK, SKIN_ALPHA)
        return blend2(a, b, smoothstep((tl - 3.5) / 0.4)), (40.0, 3, 0.0), "strain"
    if tl < 5.3:
        return press(X, 1.0, tl, BK, SKIN_ALPHA), (40.0, 3, 1.2), "strain"
    if tl < 6.0:
        u = 1.0 - smoothstep((tl - 5.3) / 0.7)
        return press(X, u, tl, BK, SKIN_ALPHA), (40.0, 3, 0.0), "smug"
    return stand(X, tl, -0.06, BK, SKIN_ALPHA, pose="flex", wide=6.0, dy=3 * math.sin(tl * 4)), None, "smug"


def beginner_script(tl, X=-185.0):
    B = bulk_hero(tl)
    if tl < 2.7:
        keys = [(0.0, 0.0), (0.25, 0.08), (0.9, 0.40), (1.3, 0.38), (1.55, 0.0), (1.95, 0.0), (2.2, 0.30), (2.6, 0.0)]
        u = pw_keys(keys, tl)
        return lift(X, u, tl, B), (24.0, 1, 0.0 if u < 0.2 else 1.5), "strain" if u > 0.15 else "sad"
    k = smoothstep((tl - 2.7) / 0.5)
    a = lift(X, 0.0, tl, B)
    b = stand(X, tl, 0.10, B, None, slump=0.4)
    return blend2(a, b, k), ((24.0, 1, 0.0) if k < 1.0 else None), "sad"


def ha_pops(ctx, tl, XA, G1):
    """HA HA HA bursts over the laughers (only after the beginner's lift fails)"""
    for i, (hx, hy, ph) in enumerate(((XA - 20, -236.0, 0.0), (G1 - 44, -200.0, 0.45), (G1 + 26, -186.0, 0.8))):
        u = ((tl * 2.2 + ph) % 1.0)
        a = min(1.0, u * 6.0) * (1.0 - smoothstep((u - 0.7) / 0.3))
        sz = 24.0 * (1.0 + 0.35 * math.exp(-u * 8.0))
        ctx.save()
        ctx.translate(hx, hy - 18.0 * u)
        ctx.rotate((-0.12, 0.1, -0.08)[i])
        text(ctx, "HA HA HA" if i % 2 == 0 else "HA HA", 0, 0, sz, (255, 226, 120), a, "c", True, "cond", 1.0)
        ctx.restore()


def scene1(ctx, tl):
    z = 2.05 + 0.12 * tl / 7.5
    cam = (-20.0, -190.0, z)
    gym_bg(ctx, tl, cam)
    begin(ctx, cam)
    contact_shadow(ctx, -185, 0)
    contact_shadow(ctx, 20, 0, 70)
    # the empty bar is left on the floor by the beginner at the end
    pb, barb, eb = beginner_script(tl)
    draw_man(ctx, pb, "A", tl, eb, "hoodie", bar=barb, sweat_n=3 if tl < 2.7 else 2)
    if tl >= 2.7:
        ctx.save()
        barbell(ctx, (-148, -22), 22.0, 1, tl)
        barbell_front(ctx, (-148, -22), 22.0, 1, tl)
        ctx.restore()
    pa, bara, ea_ = alpha_script(tl)
    if 2.0 < tl < 6.3 and bara is None:
        pass
    mir = 20.0
    if tl < 2.3 or tl >= 6.0:
        draw_man(ctx, pa, "E", tl, ea_, "tank_red", mirror_x=mir)
    else:
        draw_man(ctx, pa, "E", tl, ea_, "tank_red", mirror_x=mir, bar=bara)
    # the girls, who film and laugh
    gx = 120.0 if tl < 5.8 else 100.0 + 14 * smoothstep((tl - 5.8) / 0.6)
    contact_shadow(ctx, gx, 0, 40)
    contact_shadow(ctx, gx + 60, 0, 40)
    girl(ctx, gx, 0, 1.0, tl, "a", "laugh" if tl >= LAUGH_T + 0.1 else "watch")
    girl(ctx, gx + 60, 0, 0.98, tl, "b", "laugh" if tl >= LAUGH_T + 0.25 else "watch")
    if LAUGH_T < tl < 3.2:
        ha_pops(ctx, tl - LAUGH_T + 0.25, 20.0, gx)
    if 3.3 < tl < 3.9 or 5.9 < tl < 6.1:                                               # the plates hit the floor / the camera flash
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (gx + 16, -150), 160, (255, 255, 255), 0.5 * (1 - abs(tl - 3.6) / 0.3) if tl < 4 else 0.5)
        ctx.restore()
    ctx.restore()


# ===================================================================================================== scene 2: face, alarm, plate
def scene_face(ctx, tl):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.10, 0.11, 0.14)
    g.add_color_stop_rgb(1, 0.03, 0.035, 0.05)
    ctx.set_source(g)
    ctx.paint()
    z = 1.0 + 0.10 * tl / 1.2
    ctx.save()
    ctx.translate(W / 2, 800)
    ctx.scale(z, z)
    ctx.translate(-W / 2, -800)
    ctx.set_source_rgb(*[c / 255 for c in HOODIE])                                     # the shoulders and the hood
    ctx.new_path()
    ctx.move_to(60, 1920)
    ctx.curve_to(80, 1420, 300, 1230, W / 2, 1230)
    ctx.curve_to(780, 1230, 1000, 1420, 1020, 1920)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.set_line_width(6)
    ctx.stroke()
    ctx.set_source_rgb(0.12, 0.13, 0.18)
    ctx.arc(W / 2, 880, 400, 0, 2 * math.pi)
    ctx.fill()
    hx, hy, R = W / 2, 840, 330
    gh = cairo.RadialGradient(hx - 90, hy - 110, 30, hx, hy, R)
    gh.add_color_stop_rgb(0, 1.0, 1.0, 1.0)
    gh.add_color_stop_rgb(0.8, 0.94, 0.95, 0.98)
    gh.add_color_stop_rgb(1, 0.60, 0.62, 0.70)
    ctx.set_source(gh)
    ctx.arc(hx, hy, R, 0, 2 * math.pi)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.03, 0.03, 0.06, 1)
    ctx.set_line_width(12)
    ctx.stroke()
    k = smoothstep(tl / 0.7)                                                           # the sadness turns into resolve
    ink = (24, 20, 30)
    ctx.set_source_rgba(*col(ink))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(26)
    for sgn in (-1, 1):
        ex = hx + sgn * 120
        ctx.arc(ex, hy - 20, 30, 0, 2 * math.pi)
        ctx.fill()
        a_in = lerp(-34.0, 46.0, k)                                                    # inner end of the brow: up (sad) -> down (angry)
        ctx.move_to(ex - sgn * 80, hy - 110 - lerp(-24, 28, k) * 0)
        ctx.line_to(ex + sgn * 70 * -1 + sgn * 0, hy - 90 + a_in * (-1 if sgn == -1 else -1) * 0)
        ctx.stroke()
    ctx.set_line_width(30)
    for sgn in (-1, 1):                                                                # brows, drawn explicitly
        ex = hx + sgn * 120
        outer = (ex + sgn * 78, hy - 120 + lerp(10, -22, k))
        inner = (ex - sgn * 78, hy - 120 + lerp(-40, 40, k))
        ctx.move_to(*outer)
        ctx.line_to(*inner)
        ctx.stroke()
    ctx.set_line_width(26)
    ctx.move_to(hx - 90, hy + 190)
    ctx.curve_to(hx - 30, hy + 190 + lerp(40, -4, k), hx + 30, hy + 190 + lerp(40, -4, k), hx + 90, hy + 190)
    ctx.stroke()
    if k > 0.8:
        radial(ctx, (hx + 120, hy - 26), 90, (255, 255, 255), 0.5 * (0.5 + 0.5 * math.sin(tl * 12)))
    ctx.restore()
    radial(ctx, (W / 2, 840), 900, (255, 255, 255), 0.0)


def scene_bed(ctx, tl):
    cam = (30.0, -150.0, 2.0)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.05, 0.07, 0.14)
    g.add_color_stop_rgb(1, 0.03, 0.04, 0.08)
    ctx.set_source(g)
    ctx.paint()
    begin(ctx, cam)
    # the rainy window
    ctx.set_source_rgb(0.04, 0.07, 0.16)
    ctx.rectangle(-60, -520, 330, 300)
    ctx.fill()
    for q in range(46):
        ctx.set_source_rgba(1.0, 0.82, 0.5, 0.5)
        ctx.rectangle(-52 + hn(q) * 314, -512 + hn(q + 30) * 284, 5, 6)
        ctx.fill()
    ctx.set_source_rgba(0.7, 0.9, 1.0, 0.6)
    ctx.set_line_width(2)
    for q in range(26):
        ph = (tl * 2.4 + hn(q)) % 1.0
        x = -50 + hn(q + 5) * 310
        ctx.move_to(x, -515 + ph * 290)
        ctx.line_to(x - 5, -495 + ph * 290)
        ctx.stroke()
    ctx.set_source_rgba(0.05, 0.05, 0.08, 1.0)
    ctx.set_line_width(7)
    ctx.rectangle(-60, -520, 330, 300)
    ctx.move_to(105, -520)
    ctx.line_to(105, -220)
    ctx.move_to(-60, -370)
    ctx.line_to(270, -370)
    ctx.stroke()
    # floor, bed, nightstand
    ctx.set_source_rgb(0.10, 0.07, 0.07)
    ctx.rectangle(-700, 0, 1600, 700)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.14, 0.2)
    ctx.rectangle(-460, -76, 560, 66)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.06, 0.1)
    ctx.rectangle(-460, -10, 22, 12)
    ctx.rectangle(80, -10, 22, 12)
    ctx.fill()
    ctx.set_source_rgb(0.10, 0.07, 0.07)
    ctx.rectangle(150, -170, 150, 170)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.12, 0.10)
    ctx.rectangle(150, -170, 150, 14)
    ctx.fill()
    # the lamp and its warm pool, the alarm clock
    ring = tl < 0.55
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (255, -230), 260, (255, 190, 110), 0.35)
    ctx.restore()
    ctx.set_source_rgb(0.7, 0.55, 0.3)
    ctx.move_to(240, -172)
    ctx.line_to(272, -172)
    ctx.line_to(262, -250)
    ctx.line_to(250, -250)
    ctx.close_path()
    ctx.fill()
    sh_ = 3 * math.sin(tl * 90) if ring else 0.0
    cx_, cy_ = 190 + sh_, -196
    ctx.set_source_rgb(0.06, 0.06, 0.08)
    rrect(ctx, cx_ - 40, cy_ - 24, 80, 46, 8)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.18, 0.12, 1.0)
    text(ctx, "5:00", cx_, cy_ + 8, 34, (255, 60, 40), 1.0, face="mono", stroke=False, track=2)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (cx_, cy_), 100 if ring else 60, (255, 40, 30), (0.55 if ring and int(tl * 14) % 2 == 0 else 0.25))
    ctx.restore()
    # the beginner sits up in bed and slaps the alarm
    B = 0.78
    pel = (-130.0, -86.0)
    lean = 0.12 + (0.12 if tl < 0.55 else 0.0)
    sh = sh_of(pel, lean)
    hit = smoothstep((tl - 0.55) / 0.2) * (1.0 - smoothstep((tl - 0.85) / 0.25))
    hN = (lerp(sh[0] + 6, cx_ - 24, hit), lerp(sh[1] + 52, cy_ + 4, hit))
    p = mk(pel, lean, (-90.0, -92.0), (-70.0, -90.0), hN, (sh[0] - 8, sh[1] + 40), tl, B)
    parts = ea.draw_char(ctx, p, "A", tl)
    garment(ctx, p, parts, "A", "hoodie")
    face(ctx, parts["head"], "neutral" if tl < 0.55 else "angry", tl)
    # the blanket over his legs
    ctx.set_source_rgb(0.12, 0.17, 0.34)
    ctx.move_to(-110, -94)
    ctx.curve_to(-60, -122, 20, -110, 100, -76)
    ctx.line_to(100, -10)
    ctx.line_to(-110, -10)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    ctx.set_line_width(3)
    ctx.move_to(-110, -94)
    ctx.curve_to(-60, -122, 20, -110, 100, -76)
    ctx.stroke()
    ctx.restore()


def scene_plate(ctx, tl):
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgb(0, 0.34, 0.20, 0.10)
    g.add_color_stop_rgb(1, 0.20, 0.11, 0.06)
    ctx.set_source(g)
    ctx.paint()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(4)
    for y in range(0, H, 120):                                                         # wood grain
        ctx.move_to(0, y + 10 * math.sin(y))
        ctx.line_to(W, y - 14 * math.cos(y))
        ctx.stroke()
    z = 1.0 + 0.10 * tl / 0.8
    ctx.save()
    ctx.translate(W / 2, 960)
    ctx.scale(z, z)
    disc(ctx, (0, 0), 360, (70, 100, 170), 1.0, 8)
    disc(ctx, (0, 0), 290, (96, 128, 196), 1.0, 0)
    ctx.set_source_rgba(1, 1, 1, 0.20)
    ctx.set_line_width(9)
    ctx.arc(0, 0, 330, math.radians(200), math.radians(260))
    ctx.stroke()
    # steak
    ctx.save()
    ctx.translate(-90, -40)
    ctx.rotate(-0.25)
    ctx.set_source_rgb(0.66, 0.30, 0.16)
    rrect(ctx, -140, -90, 280, 180, 70)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.14, 0.05, 0.02, 1)
    ctx.set_line_width(7)
    ctx.stroke()
    ctx.set_source_rgba(0.25, 0.08, 0.04, 0.9)
    ctx.set_line_width(10)
    for i in range(5):
        ctx.move_to(-110 + i * 50, -70)
        ctx.line_to(-60 + i * 50, 70)
        ctx.stroke()
    ctx.restore()
    # rice, eggs, broccoli
    disc(ctx, (150, -70), 80, (250, 250, 246), 1.0, 6)
    for (ex, ey) in ((-90, 150), (20, 170)):
        disc(ctx, (ex, ey), 62, (252, 252, 248), 1.0, 5)
        disc(ctx, (ex + 6, ey), 28, (255, 190, 30), 1.0, 3)
    for (bx, by) in ((160, 120), (206, 150), (140, 176), (200, 90)):
        disc(ctx, (bx, by), 30, (60, 160, 70), 1.0, 4)
        disc(ctx, (bx - 8, by - 8), 14, (90, 200, 100), 1.0, 0)
    for i in range(4):                                                                  # steam
        ph = (tl * 1.2 + i * 0.27) % 1.0
        ctx.set_source_rgba(1, 1, 1, 0.35 * (1 - ph))
        ctx.set_line_width(9)
        ctx.move_to(-110 + i * 70, -140 - ph * 70)
        ctx.curve_to(-120 + i * 70, -170 - ph * 70, -90 + i * 70, -190 - ph * 70, -100 + i * 70, -220 - ph * 70)
        ctx.stroke()
    ctx.restore()
    # a shaker, a fork and a knife in the corners
    disc(ctx, (880, 480), 120, (50, 120, 230), 1.0, 8)
    disc(ctx, (880, 480), 82, (80, 160, 255), 1.0, 0)
    ctx.set_source_rgb(0.8, 0.82, 0.86)
    ctx.rectangle(120, 420, 34, 440)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ctx.set_line_width(3)
    ctx.rectangle(120, 420, 34, 440)
    ctx.stroke()


# ===================================================================================================== scene 3: the rain walk, the garage
def scene_rain(ctx, tl):
    x_h = -520.0 + 235.0 * tl
    cam = (x_h + 120.0, -215.0, 2.3)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.02, 0.03, 0.08)
    g.add_color_stop_rgb(0.65, 0.05, 0.07, 0.15)
    g.add_color_stop_rgb(1, 0.03, 0.04, 0.09)
    ctx.set_source(g)
    ctx.paint()
    cx, cy, z = cam
    ctx.set_source_rgba(1, 1, 0.9, 0.9)                                                 # a pale moon behind the clouds
    ctx.arc(W * 0.78, H * 0.14, 46, 0, 2 * math.pi)
    ctx.fill()
    radial(ctx, (W * 0.78, H * 0.14), 280, (180, 200, 255), 0.22)
    for layer, (par, base, c0, hh) in enumerate(((0.10, 0.62, (10, 16, 32), 480), (0.22, 0.70, (6, 10, 22), 560))):
        off = cx * z * par
        k0 = int(off // 170)
        x = -(off % 170) - 170
        k = 0
        while x < W + 170:
            w_ = 100 + 70 * hn(k0 + k + layer * 9)
            h_ = hh * (0.35 + 0.65 * hn(k0 + k * 3 + layer))
            yb = H * base
            ctx.set_source_rgb(*[v / 255 for v in c0])
            ctx.rectangle(x, yb - h_, w_, h_ + 800)
            ctx.fill()
            for wy in range(int(yb - h_ + 20), int(yb), 30):
                for wx in range(int(x + 12), int(x + w_ - 12), 22):
                    if hn(wx * 5 + wy + layer * 7) > 0.62:
                        ctx.set_source_rgba(1.0, 0.8, 0.45, 0.5)
                        ctx.rectangle(wx, wy, 9, 12)
                        ctx.fill()
            x += w_ + 8
            k += 1
    begin(ctx, cam)
    xl, xr = cx - W / (2 * z) - 60, cx + W / (2 * z) + 60
    gg = cairo.LinearGradient(0, 0, 0, 400)
    gg.add_color_stop_rgb(0, 0.07, 0.09, 0.16)
    gg.add_color_stop_rgb(1, 0.02, 0.03, 0.06)
    ctx.set_source(gg)
    ctx.rectangle(xl, 0, xr - xl, 1400)
    ctx.fill()
    ctx.set_source_rgba(0.7, 0.85, 1.0, 0.25)
    ctx.set_line_width(2)
    ctx.move_to(xl, 0)
    ctx.line_to(xr, 0)
    ctx.stroke()
    # a street lamp and the gym's neon sign
    lamp_x = x_h + 380.0 - ((x_h + 380.0) % 600.0) + 300.0
    for lx in (lamp_x - 600.0, lamp_x, lamp_x + 600.0):
        ctx.set_source_rgb(0.04, 0.05, 0.08)
        ctx.rectangle(lx - 5, -470, 10, 470)
        ctx.rectangle(lx - 5, -470, 70, 8)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (lx + 60, -455), 90, (255, 235, 180), 0.8)
        gr = cairo.LinearGradient(0, -455, 0, 0)
        gr.add_color_stop_rgba(0, 1.0, 0.92, 0.7, 0.20)
        gr.add_color_stop_rgba(1, 1.0, 0.92, 0.7, 0.0)
        ctx.set_source(gr)
        ctx.move_to(lx + 52, -452)
        ctx.line_to(lx + 68, -452)
        ctx.line_to(lx + 200, 0)
        ctx.line_to(lx - 80, 0)
        ctx.close_path()
        ctx.fill()
        ctx.restore()
    sx_ = 560.0
    flick = 0.65 + 0.35 * (math.sin(tl * 17.0) > -0.3)
    ctx.set_source_rgb(0.03, 0.03, 0.06)
    rrect(ctx, sx_ - 120, -420, 240, 110, 14)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (sx_, -365), 300, (255, 60, 150), 0.40 * flick)
    ctx.restore()
    text(ctx, "GYM", sx_, -338, 84, (255, 120, 190), flick, face="cond", stroke=False, track=8)
    ctx.set_source_rgba(1.0, 0.45, 0.75, 0.9 * flick)
    ctx.set_line_width(4)
    rrect(ctx, sx_ - 112, -412, 224, 94, 10)
    ctx.stroke()
    # puddles under the lights, the walker, the rain
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for q in range(8):
        px = xl + ((hn(q) * (xr - xl) + 0) % (xr - xl))
        ctx.set_source_rgba(0.6, 0.8, 1.0, 0.10)
        ctx.save()
        ctx.translate(px, 18 + 20 * hn(q + 3))
        ctx.scale(1, 0.12)
        ctx.arc(0, 0, 90 + 60 * hn(q + 5), 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    ctx.restore()
    s = (x_h + 520.0) / 62.0
    pw = walk(-520.0, 0.0, s, tl, lean=0.14, bulk=0.82)
    contact_shadow(ctx, pw["pelvis"][0], 0, 50)
    ctx.save()
    parts = ea.draw_char(ctx, pw, "A", tl)
    garment(ctx, pw, parts, "A", "hoodie")
    N = parts["N"]
    ctx.set_source_rgba(*col(HOODIE))                                                   # the hood is up, the face is in its shadow
    ctx.arc(parts["head"][0] - 3, parts["head"][1] - 1, 16.5, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgba(0.03, 0.04, 0.08, 0.9)
    ctx.arc(parts["head"][0] + 4, parts["head"][1] + 1, 10.5, math.radians(-70), math.radians(80))
    ctx.fill()
    face(ctx, parts["head"], "angry", tl, 0.85, ink=(250, 245, 240))
    ctx.restore()
    for q in range(46):                                                                 # splashes at his feet
        ph = (tl * 3 + hn(q)) % 1.0
        ctx.set_source_rgba(0.7, 0.85, 1.0, 0.5 * (1 - ph))
        ctx.arc(pw["pelvis"][0] - 200 + hn(q + 2) * 420, 4 - 10 * ph, 2.2, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()
    ctx.set_source_rgba(0.8, 0.92, 1.0, 0.45)
    ctx.set_line_width(2.0)
    for q in range(150):
        ph = (tl * (1.8 + hn(q + 4)) + hn(q)) % 1.0
        x = hn(q + 7) * (W + 300) - 100 - ph * 120
        y = ph * (H + 200) - 100
        ctx.move_to(x, y)
        ctx.line_to(x - 14, y + 44)
        ctx.stroke()


def scene_garage(ctx, tl):
    cam = (0.0, -195.0, 2.05)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.07, 0.07, 0.09)
    g.add_color_stop_rgb(1, 0.03, 0.03, 0.05)
    ctx.set_source(g)
    ctx.paint()
    begin(ctx, cam)
    ctx.set_source_rgba(1, 1, 1, 0.04)                                                  # concrete blocks
    ctx.set_line_width(2)
    for yy in range(-800, 0, 90):
        ctx.move_to(-600, yy)
        ctx.line_to(600, yy)
        ctx.stroke()
        for xx in range(-600 + (yy // 90 % 2) * 90, 600, 180):
            ctx.move_to(xx, yy)
            ctx.line_to(xx, yy + 90)
            ctx.stroke()
    ctx.set_source_rgb(0.04, 0.045, 0.07)                                               # a small window with rain
    ctx.rectangle(190, -560, 200, 190)
    ctx.fill()
    ctx.set_source_rgba(0.7, 0.9, 1.0, 0.6)
    ctx.set_line_width(2)
    for q in range(18):
        ph = (tl * 2.2 + hn(q)) % 1.0
        x = 196 + hn(q + 5) * 188
        ctx.move_to(x, -556 + ph * 180)
        ctx.line_to(x - 4, -540 + ph * 180)
        ctx.stroke()
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    ctx.set_line_width(6)
    ctx.rectangle(190, -560, 200, 190)
    ctx.stroke()
    ctx.set_source_rgb(0.12, 0.12, 0.14)                                                # the floor
    ctx.rectangle(-700, 0, 1400, 600)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.22)
    ctx.set_line_width(2.4)
    ctx.move_to(-700, 0)
    ctx.line_to(700, 0)
    ctx.stroke()
    # the pull-up bar, a stack of plates, a bulb that sways
    bar_y = -232.0
    ctx.set_source_rgb(0.30, 0.32, 0.38)
    for bx in (-150.0, 150.0):
        ctx.rectangle(bx - 7, bar_y, 14, -bar_y)
        ctx.fill()
    ctx.set_source_rgb(0.62, 0.65, 0.72)
    ctx.set_line_width(10)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-156, bar_y)
    ctx.line_to(156, bar_y)
    ctx.stroke()
    for i, (px, c) in enumerate(((-300.0, PLATES[0]), (-300.0, PLATES[1]), (-300.0, PLATES[2]))):
        disc(ctx, (px + 6 * i, -18 - 9 * i), 40 - 3 * i, c, 1.0, 2.5)
    sway = 0.12 * math.sin(tl * 2.0)
    bx0, by0 = 40.0, -760.0
    bx1, by1 = bx0 + 140 * math.sin(sway), by0 + 140 * math.cos(sway)
    ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
    ctx.set_line_width(3)
    ctx.move_to(bx0, by0)
    ctx.line_to(bx1, by1)
    ctx.stroke()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (bx1, by1 + 16), 420, (255, 190, 110), 0.34)
    ctx.restore()
    disc(ctx, (bx1, by1 + 14), 13, (255, 232, 170), 1.0, 2)
    # the pull-ups
    reps = 5
    per = 2.2 / reps
    ph = (tl % per) / per
    u = smoothstep(ph * 2.0) if ph < 0.5 else 1.0 - smoothstep((ph - 0.5) * 2.0)
    B = 0.82
    p = pullup(0.0, u, tl, bar_y, B)
    parts = ea.draw_char(ctx, p, "A", tl)
    garment(ctx, p, parts, "A", "hoodie")
    face(ctx, parts["head"], "strain" if u > 0.4 else "angry", tl)
    sweat(ctx, parts["head"], tl, 4)
    n = min(reps, int(tl / per))
    for i in range(n):                                                                  # tally marks on the wall
        gx = -520 + (i % 5) * 26
        ctx.set_source_rgba(1.0, 0.9, 0.75, 0.9)
        ctx.set_line_width(5)
        ctx.move_to(gx, -470)
        ctx.line_to(gx, -420)
        ctx.stroke()
    ctx.restore()


# ===================================================================================================== scene 4: the notebook, the montage
def scene_book(ctx, tl):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.10, 0.07, 0.05)
    g.add_color_stop_rgb(1, 0.05, 0.035, 0.03)
    ctx.set_source(g)
    ctx.paint()
    z = 1.0 + 0.08 * tl / 2.0
    ctx.save()
    ctx.translate(W / 2, 960)
    ctx.rotate(math.radians(-5))
    ctx.scale(z, z)
    ctx.set_source_rgba(0, 0, 0, 0.5)
    rrect(ctx, -380, -480, 780, 1000, 20)
    ctx.fill()
    ctx.set_source_rgb(0.97, 0.93, 0.80)
    rrect(ctx, -390, -500, 780, 1000, 20)
    ctx.fill()
    ctx.set_source_rgba(0.6, 0.7, 0.9, 0.5)                                             # ruled lines
    ctx.set_line_width(2.4)
    for y in range(-380, 480, 64):
        ctx.move_to(-390, y)
        ctx.line_to(390, y)
        ctx.stroke()
    ctx.set_source_rgba(0.9, 0.3, 0.3, 0.6)
    ctx.move_to(-300, -500)
    ctx.line_to(-300, 500)
    ctx.stroke()
    ctx.set_source_rgb(0.2, 0.2, 0.25)                                                  # the spiral
    for y in range(-440, 480, 70):
        ctx.arc(-392, y, 12, 0, 2 * math.pi)
        ctx.fill()
    text(ctx, "DAY 47", -230, -392, 78, (40, 36, 60), 1.0, anchor="l", face="serif", stroke=False)
    rows = [("PULL-UPS", 5), ("SQUAT", 5), ("DEADLIFT", 5), ("BENCH", 5)]
    done = [1.0, 1.0, smoothstep((tl - 0.1) / 1.4), smoothstep((tl - 1.5) / 0.5)]
    for i, (nm, nn) in enumerate(rows):
        y = -250 + i * 150
        text(ctx, nm, -250, y, 44, (40, 36, 60), 1.0, anchor="l", face="cond", stroke=False, track=3)
        marks = int(round(nn * 4 * done[i]))                                            # 20 strokes: 4 groups of 5
        ctx.set_source_rgba(0.82, 0.12, 0.14, 1.0)
        ctx.set_line_width(7)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for j in range(marks):
            gi, ji = divmod(j, 5)
            gx = -240 + gi * 74
            if ji < 4:
                ctx.move_to(gx + ji * 13, y + 22)
                ctx.line_to(gx + ji * 13, y + 66)
            else:
                ctx.move_to(gx - 4, y + 60)
                ctx.line_to(gx + 56, y + 26)
            ctx.stroke()
        if done[i] > 0.98:
            ctx.set_source_rgba(0.1, 0.62, 0.28, 1.0)
            ctx.set_line_width(11)
            ctx.move_to(250, y + 20)
            ctx.line_to(278, y + 54)
            ctx.line_to(336, y - 14)
            ctx.stroke()
    ctx.restore()
    # the hand with the pencil
    tip_row = clamp((tl - 0.1) / 1.4)
    ax = 120 + 400 * (1 - done[2]) * 0.0
    px = W / 2 - 240 + 74 * (int(done[2] * 20) // 5) + 13 * (int(done[2] * 20) % 5)
    py = 960 - 100 + 70
    hand_tip = (px + 60, py + 80)
    capsule(ctx, (1180, 1500), (hand_tip[0] + 44, hand_tip[1] + 60), 46, 34, (245, 246, 250), outline=5)
    disc(ctx, (hand_tip[0] + 30, hand_tip[1] + 42), 44, (245, 246, 250), 1.0, 5)
    ctx.set_source_rgb(0.95, 0.75, 0.2)
    ctx.set_line_width(16)
    ctx.move_to(hand_tip[0] + 70, hand_tip[1] + 100)
    ctx.line_to(hand_tip[0], hand_tip[1])
    ctx.stroke()
    ctx.set_source_rgb(0.2, 0.2, 0.2)
    ctx.set_line_width(5)
    ctx.move_to(hand_tip[0] + 5, hand_tip[1] + 6)
    ctx.line_to(hand_tip[0], hand_tip[1])
    ctx.stroke()


def rep_u(tl, per):
    ph = (tl % per) / per
    return smoothstep(ph * 2.0) if ph < 0.5 else 1.0 - smoothstep((ph - 0.5) * 2.0)


def scene_montage(ctx, tl):
    """17.5 - 22.0: the bar, squats, deadlifts, the days going by, the body growing"""
    t = T_MONT + tl
    blue = smoothstep((tl - 0.0) / 1.8) * (1 - smoothstep((tl - 2.2) / 1.5))
    warm = smoothstep((tl - 2.0) / 1.5)
    B = bulk_hero(t)
    if tl < 0.45:                                                                       # the grip on the bar, huge
        g = cairo.LinearGradient(0, 0, 0, H)
        g.add_color_stop_rgb(0, 0.02, 0.03, 0.07)
        g.add_color_stop_rgb(1, 0.06, 0.08, 0.13)
        ctx.set_source(g)
        ctx.paint()
        radial(ctx, (W / 2, 800), 800, (80, 130, 255), 0.30)
        ctx.set_source_rgb(0.72, 0.74, 0.8)
        ctx.rectangle(0, 880 + 6 * math.sin(tl * 40), W, 80)
        ctx.fill()
        ctx.set_source_rgba(0.1, 0.1, 0.14, 0.5)
        for xx in range(0, W, 14):
            ctx.move_to(xx, 880)
            ctx.line_to(xx - 6, 960)
            ctx.stroke()
        for hx in (260, 820):
            capsule(ctx, (hx, 220 + 20 * math.sin(tl * 25)), (hx, 850), 92, 78, (245, 246, 250), outline=8)
            disc(ctx, (hx, 900), 100, (245, 246, 250), 1.0, 8)
            ctx.set_source_rgba(0.05, 0.05, 0.1, 0.7)
            ctx.set_line_width(8)
            for fx in (-40, -13, 14, 41):
                ctx.move_to(hx + fx, 880)
                ctx.line_to(hx + fx, 960)
                ctx.stroke()
        return
    cam = (0.0, -190.0, 2.3)
    gym_bg(ctx, t, cam, blue=blue, warm=warm, dim=0.8)
    begin(ctx, cam)
    X = 0.0
    contact_shadow(ctx, X, 0, 70)
    if tl < 2.1:
        u = rep_u(tl - 0.45, 0.55)
        p = squat(X, u, t, B)
        bar = (34.0, 3, 0.0)
        expr = "strain" if u < 0.5 else "angry"
        ex = None
        parts = None

        def extra(ctx_, parts_):
            pass
        pe = draw_squat_bar(ctx, p, t, B, expr, u)
    elif tl < 3.6:
        u = rep_u(tl - 2.1, 0.5)
        p = lift(X, u, t, B)
        draw_man(ctx, p, "A", t, "strain" if u < 0.6 else "angry", "hoodie" if t < 22.7 else "tank_black", bar=(36.0, 3, 0.0), sweat_n=4)
    else:
        p = stand(X, t, 0.04, B, None, pose="hang")
        draw_man(ctx, p, "A", t, "angry", "hoodie")
    ctx.restore()


def draw_squat_bar(ctx, p, t, B, expr, u):
    parts = ea.draw_char(ctx, p, "A", t)
    garment(ctx, p, parts, "A", "hoodie")
    face(ctx, parts["head"], expr, t)
    sweat(ctx, parts["head"], t, 4)
    sh = sh_of(p["pelvis"], p["lean"])
    ctx.save()
    barbell(ctx, (sh[0] + 6, sh[1] - 12), 34.0, 3, t, far=(-34.0, -8.0))
    barbell_front(ctx, (sh[0] + 6, sh[1] - 12), 34.0, 3, t)
    ctx.restore()


def tally_hud(ctx, t, n_days, alpha):
    pass


# ===================================================================================================== scene 5: the change, the golden door
def scene_trans(ctx, tl):
    t = T_TRANS + tl
    cam = (0.0, -190.0, 2.15)
    k_ring = prog(tl, 0.9, 1.6)
    gym_bg(ctx, t, cam, blue=0.5, warm=0.6, dim=0.7)
    begin(ctx, cam)
    B = bulk_hero(t)
    outfit = "hoodie" if tl < 0.95 else "tank_black"
    shake = 5.0 * math.exp(-(tl - 0.95) * 5.0) if tl > 0.95 else 0.0
    ctx.translate(shake * math.sin(tl * 70), shake * math.cos(tl * 60))
    contact_shadow(ctx, 0, 0, 70)
    p = stand(0.0, t, 0.02, B, None, pose="hang" if tl < 1.2 else "flex", wide=3.0 * smoothstep((tl - 1.0) / 0.4))
    parts = draw_man(ctx, p, "A", t, "neutral" if tl < 0.9 else "angry", outfit)
    if 0.95 <= tl < 2.2:                                                                # the shockwave ring and the torn hoodie falling
        hd = parts["N"]
        for i in range(3):
            kk = clamp(k_ring - 0.12 * i)
            if 0 < kk < 1:
                ctx.set_source_rgba(1.0, 0.9, 0.55, 0.9 * (1 - kk))
                ctx.set_line_width(10 * (1 - kk) + 2)
                ctx.arc(hd[0], hd[1] + 24, 20 + 520 * kk, 0, 2 * math.pi)
                ctx.stroke()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (hd[0], hd[1] + 24), 360, (255, 220, 140), 0.7 * (1 - clamp((tl - 0.95) / 0.5)))
        ctx.restore()
        for q in range(18):
            age = tl - 0.95
            vx = (hn(q) - 0.5) * 520
            vy = -120 - 360 * hn(q + 4)
            px_, py_ = hd[0] + vx * age, hd[1] + 20 + vy * age + 0.5 * 1100 * age * age
            ctx.save()
            ctx.translate(px_, py_)
            ctx.rotate(age * (5 + 8 * hn(q + 2)))
            ctx.set_source_rgba(*col(HOODIE, max(0.0, 1.0 - age * 0.8)))
            ctx.rectangle(-9, -6, 18, 12)
            ctx.fill()
            ctx.restore()
    ctx.restore()
    if 0.9 < tl < 1.1:
        ctx.set_source_rgba(1, 1, 1, 0.6 * (1 - abs(tl - 1.0) / 0.1))
        ctx.paint()


def scene_door(ctx, tl):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.04, 0.03, 0.04)
    g.add_color_stop_rgb(1, 0.10, 0.06, 0.04)
    ctx.set_source(g)
    ctx.paint()
    cxd, cyd = W / 2, 800
    k = smoothstep(tl / 0.6)
    open_k = smoothstep((tl - 0.3) / 0.8)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for i in range(18):                                                                 # rays
        a = math.radians(i * 20 + 6 * tl * 8)
        gr = cairo.LinearGradient(cxd, cyd, cxd + math.cos(a) * 1500, cyd + math.sin(a) * 1500)
        gr.add_color_stop_rgba(0, 1.0, 0.8, 0.4, 0.40 * open_k)
        gr.add_color_stop_rgba(1, 1.0, 0.8, 0.4, 0.0)
        ctx.set_source(gr)
        ctx.move_to(cxd, cyd)
        ctx.line_to(cxd + math.cos(a - 0.05) * 1500, cyd + math.sin(a - 0.05) * 1500)
        ctx.line_to(cxd + math.cos(a + 0.05) * 1500, cyd + math.sin(a + 0.05) * 1500)
        ctx.close_path()
        ctx.fill()
    ctx.restore()
    dw, dh = 420, 640
    ctx.set_source_rgb(1.0, 0.86, 0.5)                                                 # the glowing doorway
    ctx.rectangle(cxd - dw / 2, cyd - dh / 2, dw, dh)
    ctx.fill()
    gg = cairo.RadialGradient(cxd, cyd, 10, cxd, cyd, 400)
    gg.add_color_stop_rgba(0, 1.0, 1.0, 0.95, 1.0)
    gg.add_color_stop_rgba(1, 1.0, 0.8, 0.4, 0.0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source(gg)
    ctx.arc(cxd, cyd, 520, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    for sgn in (-1, 1):                                                                 # the two door leaves swing outward
        w = dw / 2 * (1.0 - 0.75 * open_k)
        ctx.set_source_rgb(0.45, 0.28, 0.14)
        ctx.new_path()
        ctx.move_to(cxd + sgn * dw / 2, cyd - dh / 2)
        ctx.line_to(cxd + sgn * (dw / 2 - w), cyd - dh / 2 + 40 * open_k)
        ctx.line_to(cxd + sgn * (dw / 2 - w), cyd + dh / 2 - 40 * open_k)
        ctx.line_to(cxd + sgn * dw / 2, cyd + dh / 2)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1.0, 0.85, 0.5, 0.9)
        ctx.set_line_width(4)
        ctx.stroke()
    # the huge silhouette walking out of it, front view
    sc = lerp(0.55, 1.15, smoothstep((tl - 0.55) / 0.75))
    x0, y0 = cxd, cyd + dh / 2 + 10
    ctx.save()
    ctx.translate(x0, y0)
    ctx.scale(sc, sc)
    ctx.set_source_rgba(0.04, 0.03, 0.04, 1.0)
    ctx.move_to(-92, -520)
    ctx.curve_to(-150, -500, -170, -430, -150, -330)
    ctx.line_to(-130, -190)
    ctx.line_to(-60, -190)
    ctx.line_to(-70, 0)
    ctx.line_to(-20, 0)
    ctx.line_to(0, -170)
    ctx.line_to(20, 0)
    ctx.line_to(70, 0)
    ctx.line_to(60, -190)
    ctx.line_to(130, -190)
    ctx.line_to(150, -330)
    ctx.curve_to(170, -430, 150, -500, 92, -520)
    ctx.curve_to(60, -560, 30, -580, 0, -580)
    ctx.curve_to(-30, -580, -60, -560, -92, -520)
    ctx.close_path()
    ctx.fill()
    ctx.arc(0, -630, 52, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.5)
    ctx.save()
    ctx.translate(cxd, y0 + 12)
    ctx.scale(sc, 0.18 * sc)
    ctx.arc(0, 0, 120, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


# ===================================================================================================== scene 6: the gym again
def scene_final(ctx, tl):
    t = T_FIN + tl
    z = 1.95
    cam = (-30.0, -190.0, z)
    gym_bg(ctx, t, cam)
    begin(ctx, cam)
    B = 1.95
    contact_shadow(ctx, 20, 0, 70)
    # the big guy holds his shaker, then is stunned
    Xa = 20.0
    shock = smoothstep((tl - 1.4) / 0.25)
    pa = stand(Xa, tl, lerp(-0.05, -0.18, shock), 2.0, SKIN_ALPHA, pose="flex" if tl < 1.4 else "up", wide=5.0)
    drop_t = 4.6
    holding = tl < drop_t
    if holding:
        sh_ = sh_of(pa["pelvis"], pa["lean"])
        pa["hN"] = (sh_[0] + 26, sh_[1] - 32) if tl < 1.4 else (sh_[0] + 22, sh_[1] - 44)
    expr_a = "smug" if tl < 1.4 else "shock"

    def shaker(ctx_, parts_):
        hnd = parts_["hands"][0]
        if holding:
            sx, sy = hnd[0] + 4, hnd[1] - 16
            vy = 0.0
        else:
            age = tl - drop_t
            sx, sy = hnd[0] + 4, hnd[1] - 16 + 0.5 * 1500 * age * age
            sy = min(sy, -14.0)
        if holding or sy < -14.0:
            ctx_.save()
            ctx_.translate(sx, sy)
            ctx_.rotate(0.0 if holding else (tl - drop_t) * 5)
            ctx_.set_source_rgb(0.2, 0.55, 0.95)
            rrect(ctx_, -9, -18, 18, 36, 5)
            ctx_.fill_preserve()
            ctx_.set_source_rgba(0.02, 0.03, 0.08, 1)
            ctx_.set_line_width(2.4)
            ctx_.stroke()
            ctx_.set_source_rgb(0.95, 0.95, 0.98)
            ctx_.rectangle(-9, -24, 18, 8)
            ctx_.fill()
            ctx_.restore()
    draw_man(ctx, pa, "E", t, expr_a, "tank_red", mirror_x=Xa, extra=shaker)
    if tl >= drop_t + 0.42:                                                             # the splash on the floor
        age = tl - drop_t - 0.42
        ctx.set_source_rgba(0.85, 0.9, 1.0, 0.75 * (1 - clamp(age / 1.2)))
        ctx.save()
        ctx.translate(Xa + 22, 0)
        ctx.scale(1.0, 0.2)
        ctx.arc(0, 0, 30 + 60 * clamp(age / 0.5), 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
        ctx.set_source_rgb(0.2, 0.55, 0.95)
        ctx.save()
        ctx.translate(Xa + 20, -6)
        ctx.rotate(1.35)
        rrect(ctx, -9, -18, 18, 36, 5)
        ctx.fill()
        ctx.restore()
    # the girls gasp
    contact_shadow(ctx, 120, 0, 40)
    contact_shadow(ctx, 180, 0, 40)
    mood = "shock" if tl > 1.5 else "laugh"
    girl(ctx, 120, 0, 1.0, t, "a", mood, phone=tl < 1.7)
    girl(ctx, 180, 0, 0.98, t, "b", mood, phone=tl < 1.7)
    # the hero walks in, grabs the bar and presses it
    ENTER = 1.4
    if tl < ENTER + 0.4:
        x = lerp(-560.0, -185.0, smoothstep(tl / (ENTER + 0.4)))
        s = (x + 560.0) / 62.0
        pw = walk(-560.0, 0.0, s, t, lean=0.04, bulk=B)
        draw_man(ctx, pw, "A", t, "neutral", "tank_black", extra=towel)
        contact_shadow(ctx, pw["pelvis"][0], 0, 70)
    else:
        X = -185.0
        to = tl - (ENTER + 0.4)
        slow = 0.38
        tt = to if to < 0.8 else 0.8 + (to - 0.8) * slow
        base = stand(X, t, 0.05, B, None, pose="hang")
        if tt < 0.8:
            pbar = lift(X, 0.0, t, B)
            p = blend2(base, pbar, smoothstep(tt / 0.8))
            u = 0.0
        else:
            e = tt - 0.8
            if e < 0.7:
                p = lift(X, smoothstep(e / 0.7), t, B)
            elif e < 1.15:
                a_ = lift(X, 1.0, t, B)
                b_ = press(X, smoothstep((e - 0.7) / 0.45), t, B)
                p = blend2(a_, b_, smoothstep((e - 0.7) / 0.2))
            elif e < 1.6:
                p = press(X, 1.0, t, B)
            else:
                p = press(X, 1.0 - smoothstep((e - 1.6) / 0.5), t, B)
        contact_shadow(ctx, X, 0, 80)
        hold_bar = tt >= 0.8
        draw_man(ctx, p, "A", t, "neutral" if tt < 1.7 else "smug", "tank_black", bar=(52.0, 3, 0.0) if True else None, extra=towel)
        if hold_bar and 0.8 + 1.15 < tt < 0.8 + 1.6:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            for i in range(14):
                a = math.radians(-160 + i * 140 / 13)
                gr = cairo.LinearGradient(X, -250, X + math.cos(a) * 700, -250 + math.sin(a) * 700)
                gr.add_color_stop_rgba(0, 1.0, 0.92, 0.6, 0.35)
                gr.add_color_stop_rgba(1, 1.0, 0.92, 0.6, 0.0)
                ctx.set_source(gr)
                ctx.move_to(X, -250)
                ctx.line_to(X + math.cos(a - 0.04) * 700, -250 + math.sin(a - 0.04) * 700)
                ctx.line_to(X + math.cos(a + 0.04) * 700, -250 + math.sin(a + 0.04) * 700)
                ctx.close_path()
                ctx.fill()
            ctx.restore()
    ctx.restore()


def towel(ctx, parts):
    N = parts["N"]
    ctx.set_source_rgb(0.95, 0.95, 0.98)
    ctx.save()
    ctx.translate(N[0] - 2, N[1] + 6)
    ctx.rotate(-0.2)
    rrect(ctx, -9, -4, 18, 46, 4)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.1, 0.8)
    ctx.set_line_width(2)
    rrect(ctx, -9, -4, 18, 46, 4)
    ctx.stroke()
    ctx.restore()


# ===================================================================================================== the frame
SCENES = [(T_S1, T_FACE, scene1), (T_FACE, T_BED, scene_face), (T_BED, T_PLATE, scene_bed), (T_PLATE, T_RAIN, scene_plate), (T_RAIN, T_GARAGE, scene_rain),
          (T_GARAGE, T_BOOK, scene_garage), (T_BOOK, T_MONT, scene_book), (T_MONT, T_TRANS, scene_montage), (T_TRANS, T_DOOR, scene_trans),
          (T_DOOR, T_FIN, scene_door), (T_FIN, DUR, scene_final)]


def day_of(t):
    if t < T_RAIN:
        return 1
    keys = [(T_RAIN, 1.0), (T_BOOK, 14.0), (T_BOOK + 1.0, 47.0), (99.0, 47.0)]
    return int(round(pw_keys(keys, t)))


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    idx = 0
    for i, (a, b, fn) in enumerate(SCENES):
        if a <= t < b:
            idx = i
            break
    a, b, fn = SCENES[idx]
    tl = t - a
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    fn(ctx, tl)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    a_ = smoothstep(prog(t, 0.1, 0.5))
    c2.set_source_rgba(*col(RED, a_))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "DAY", 86, 168, 30, SAND, 0.95 * a_, anchor="l", face="mono", track=7, stroke=False)
    d = day_of(t)
    text(c2, f"{d}", 84, 242, 84, CREAM if d < 47 else (255, 205, 110), a_, anchor="l", face="mono")
    if t > 32.0:
        ea3.old_lines(c2, "DAY 1 GETS LAUGHED AT.", "DAY 47 GETS RESPECT.", ease_out_cubic(prog(t, 32.0, 32.5)), ease_out_cubic(prog(t, 32.9, 33.4)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    dip = min(1.0, (t - a) / 0.06 if idx > 0 else 1.0, (DUR - t) / 0.4)
    return (res * clamp(dip)).astype(np.uint8) if dip < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts14", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts14"), exist_ok=True)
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
        ts = [float(x) for x in sys.argv[2:]] or [0.8, 2.0, 4.0, 6.5, 8.0, 9.2, 10.6, 12.0, 14.4, 16.4, 18.2, 20.2, 21.6, 22.9, 24.8, 26.4, 29.0, 31.0, 33.5, 34.7]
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
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts14", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
