#!/usr/bin/env python3
"""90 DAYS - From Failing to Top of the Class.  A long (landscape 16:9, ~3 min) story, no names.
One student failed the final twice and has 90 days left.  Four obstacles, each a boss with a clear fix:
  THE PHONE  -> lock it in a box, give the key away
  THE FRIENDS -> "after the exam", study with someone serious
  THE WALL   -> break it into bricks, teach each brick to a rubber duck
  THE NIGHT BEFORE -> sleep instead of cramming
Exam day: 94 %.  Last shot: a new student fails alone - the box slides over to him.

  python3 ea19.py stills [t ...]  |  python3 ea19.py motion  |  python3 ea19.py render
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
from ea import (clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w, capsule, disc)
from ea3 import stand_pose
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys

W, H, FPS = 1920, 1080, 30
DUR = 180.0
NF = int(DUR * FPS)
HERE = ea.HERE
OUT_NAME = "ninety_days_silent.mp4"
QA = "qa19"
PARTS = "parts19"
FLOOR = 820.0
DESK_TOP = FLOOR - 86.0
CREAM = (244, 232, 206)
GOLD = (232, 190, 86)

# ----------------------------------------------------------------------------------------------------------- the timeline
T_HOOK, T_PHONE, T_FRIENDS, T_WALL, T_NIGHT, T_EXAM, T_TWIST = 0.0, 12.0, 42.0, 72.0, 112.0, 142.0, 165.0
SUBS = [
    (1.0, 3.2, "TWICE."), (3.4, 6.2, "TWO FAILED EXAMS."), (6.6, 9.6, "NINETY DAYS LEFT."), (9.8, 11.8, "ONE CHANCE."),
    (14.5, 17.5, "STEP ONE: THE PHONE."), (24.5, 27.5, "IT FIGHTS BACK."), (33.0, 36.0, "LOCK IT AWAY."), (37.5, 40.5, "AND GIVE THE KEY AWAY."),
    (44.5, 47.5, "STEP TWO: THE FRIENDS."), (50.0, 52.5, "\"COME OUT!\""), (54.0, 57.0, "\"AFTER THE EXAM.\""), (62.0, 66.0, "STUDY WITH SOMEONE SERIOUS."),
    (74.5, 77.5, "STEP THREE: THE WALL."), (81.5, 85.0, "DON'T FIGHT THE WALL."), (86.0, 90.5, "BREAK IT INTO BRICKS."), (94.0, 98.0, "TEACH EACH BRICK TO A DUCK."),
    (104.0, 108.5, "ONE BRICK AT A TIME."),
    (114.0, 117.0, "STEP FOUR: THE NIGHT BEFORE."), (121.0, 124.0, "CRAMMING WON'T SAVE YOU."), (130.0, 134.0, "SLEEP."),
    (144.0, 147.0, "EXAM DAY."), (156.0, 160.0, "FIRST ONE OUT."),
    (167.0, 170.5, "SOMEONE ELSE IS FAILING."), (171.5, 174.0, "NOW IT'S THEIR TURN."),
]


def day_of(t):
    keys = [(T_HOOK, 0), (T_PHONE, 1), (T_FRIENDS, 15), (T_WALL, 40), (T_NIGHT, 65), (T_EXAM - 0.5, 89), (T_EXAM + 2.0, 90), (T_TWIST, 90), (DUR, 90)]
    return int(round(pw_keys(keys, t)))


# ----------------------------------------------------------------------------------------------------------- characters
def dc(ctx, pose, who, t, skin=None, flat=None, tint=0.0):
    if skin is not None:
        pose = dict(pose)
        pose["skin"] = skin
    ea.draw_char(ctx, pose, who, t, tint, flat=flat)


def draw_small(ctx, pose, who, t, s, ox, oy, **kw):
    ctx.save()
    ctx.translate(ox, oy)
    ctx.scale(s, s)
    ctx.translate(-ox, -oy)
    dc(ctx, pose, who, t, **kw)
    ctx.restore()


def seat_pose(x, t, lean=0.30, hand=None, floor=FLOOR, hands2=None):
    """seated at a desk (the desk top is DESK_TOP): feet on the floor, torso leaning in, the pen hand drawing small circles"""
    pel = (x, floor - 48.0)
    p = dict(pelvis=pel, fL=(x + 40.0, floor - 3), fR=(x + 54.0, floor - 3), plL=True, plR=True, lean=lean, swing=0.0, c=0.0, kind="climb", arms="given", slump=0.0,
             breath=math.sin(t * 5))
    sh = (x + math.sin(lean) * 50, pel[1] - math.cos(lean) * 50)
    if hand is None:
        hand = (x + 88.0 + 5.0 * math.sin(t * 6.0), DESK_TOP - 6.0 + 2.0 * math.sin(t * 12.0))
    p["hN"] = hand
    p["hF"] = hands2 if hands2 is not None else (x + 56.0, DESK_TOP - 5.0)
    return p


def head_in_hands(x, t):
    p = seat_pose(x, t, lean=0.62)
    sh = (x + math.sin(0.62) * 50, FLOOR - 48.0 - math.cos(0.62) * 50)
    head = (sh[0] + math.sin(0.62) * 21, sh[1] - math.cos(0.62) * 21)
    p["hN"] = (head[0] + 4, head[1] + 12)
    p["hF"] = (head[0] - 8, head[1] + 14)
    return p


def lying_bed(x, y, t):
    """on his back in bed, head to the right"""
    pel = (x, y - 18.0)
    p = dict(pelvis=pel, fL=(x - 72.0, y - 12.0), fR=(x - 66.0, y - 10.0), plL=False, plR=False, lean=math.pi / 2 - 0.02, swing=0.0, c=0.0, kind="stand", arms="given", slump=0.0,
             breath=math.sin(t * 2.0))
    N = (pel[0] + 55.0, pel[1] - 2.0)
    p["hN"] = (N[0] - 14.0, N[1] + 12.0)
    p["hF"] = (N[0] - 32.0, N[1] + 14.0)
    return p


def lying(x, t, floor=FLOOR):
    pel = (x, floor - 17.0)
    p = dict(pelvis=pel, fL=(x - 66.0, floor - 8.0), fR=(x - 60.0, floor - 6.0), plL=False, plR=False, lean=math.pi / 2 - 0.04, swing=0.0, c=0.0, kind="stand", arms="given", slump=0.0,
             breath=math.sin(t * 9))
    N = (pel[0] + 55.0, pel[1] - 4.0)
    p["hN"] = (N[0] + 34.0, N[1] + 8.0)
    p["hF"] = (N[0] + 26.0, N[1] + 16.0)
    return p


def walker(x, t, floor=FLOOR, speed=1.0, hip=62.0, lean=0.12, off=0.0):
    SL = 62.0
    p = flat_gait(off, floor, (x - off) / SL, SL, t, hip=hip, lift=18.0, lean=lean)
    p["arms"] = "swing"
    return clamp_reach(p, 78.0)


def runner(x, t, floor=FLOOR):
    SL = 120.0
    p = flat_gait(0.0, floor, x / SL, SL, t, hip=54.0, lift=34.0, lean=0.42)
    p["arms"] = "swing"
    p["swing"] = p["swing"] * 1.6
    return clamp_reach(p, 79.0)


def standing(x, t, floor=FLOOR, lean=0.05, arms="hang"):
    return stand_pose(x, floor, lean, arms, math.sin(t * 5))


def glasses(ctx, p):
    pel, lean = p["pelvis"], p["lean"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    head = (N[0] + math.sin(lean) * 21, N[1] - math.cos(lean) * 21)
    ctx.set_source_rgba(0.06, 0.06, 0.1, 0.95)
    ctx.set_line_width(2.6)
    for ex in (4.0, 14.0):
        ctx.arc(head[0] + ex, head[1] - 2.0, 6.0, 0, 2 * math.pi)
        ctx.stroke()
    ctx.move_to(head[0] + 10, head[1] - 2)
    ctx.line_to(head[0] + 8, head[1] - 2)
    ctx.stroke()


def pony(ctx, p):
    pel, lean = p["pelvis"], p["lean"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    head = (N[0] + math.sin(lean) * 21, N[1] - math.cos(lean) * 21)
    ctx.set_source_rgb(0.30, 0.16, 0.10)
    ctx.arc(head[0] - 12, head[1] + 4, 7.5, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.9, 0.3, 0.5)
    ctx.arc(head[0] - 8, head[1] - 6, 4.0, 0, 2 * math.pi)
    ctx.fill()


GREY = (118, 124, 138)
FRIEND_TINTS = [(120, 150, 200), (200, 140, 120), (130, 180, 140)]


# ----------------------------------------------------------------------------------------------------------- the room
def tod_of(t):
    """time of day over the days: 0 morning ... 1 night (cycles faster during the montage chapters)"""
    return 0.5 + 0.5 * math.sin(t * 0.55)


def room(ctx, t, window="day", dark=0.0, curtains=0.0, lamp=True):
    g = cairo.LinearGradient(0, 0, 0, FLOOR)
    g.add_color_stop_rgb(0, 0.10, 0.25, 0.31)
    g.add_color_stop_rgb(1, 0.17, 0.36, 0.42)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, FLOOR)
    ctx.fill()
    for xx in range(0, W, 120):                                                         # a soft wallpaper stripe
        ctx.set_source_rgba(1, 1, 1, 0.025)
        ctx.rectangle(xx, 0, 60, FLOOR)
        ctx.fill()
    gf = cairo.LinearGradient(0, FLOOR, 0, H)                                           # floor
    gf.add_color_stop_rgb(0, 0.45, 0.29, 0.17)
    gf.add_color_stop_rgb(1, 0.24, 0.15, 0.09)
    ctx.set_source(gf)
    ctx.rectangle(0, FLOOR, W, H - FLOOR)
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.70, 0.56)
    ctx.rectangle(0, FLOOR - 16, W, 16)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.16)
    ctx.rectangle(0, FLOOR, W, 8)
    ctx.fill()
    # the window (behind the desk, on the right)
    wx, wy, ww, wh = 1230.0, 120.0, 400.0, 360.0
    sky = {"day": ((0.55, 0.80, 0.95), (0.85, 0.93, 0.98)), "night": ((0.05, 0.08, 0.20), (0.16, 0.20, 0.38)), "dusk": ((0.35, 0.28, 0.50), (0.98, 0.62, 0.40))}[window]
    gs = cairo.LinearGradient(0, wy, 0, wy + wh)
    gs.add_color_stop_rgb(0, *sky[0])
    gs.add_color_stop_rgb(1, *sky[1])
    ctx.set_source(gs)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.fill()
    if window == "night":
        for i in range(40):
            ctx.set_source_rgba(1, 1, 1, 0.4 + 0.5 * hn(i + 9))
            ctx.arc(wx + ww * hn(i), wy + wh * 0.8 * hn(i + 30), 1.4, 0, 2 * math.pi)
            ctx.fill()
        ctx.set_source_rgb(0.95, 0.96, 1.0)
        ctx.arc(wx + 320, wy + 80, 28, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgba(0.04, 0.10, 0.14, 0.5)                                          # rooftops outside
    for i in range(6):
        ctx.rectangle(wx + 10 + i * 66, wy + wh - 70 - 50 * hn(i + 2), 56, 140)
        ctx.fill()
    ctx.set_source_rgb(0.86, 0.80, 0.68)                                                # frame
    ctx.set_line_width(14)
    ctx.rectangle(wx, wy, ww, wh)
    ctx.stroke()
    ctx.set_line_width(8)
    ctx.move_to(wx + ww / 2, wy)
    ctx.line_to(wx + ww / 2, wy + wh)
    ctx.move_to(wx, wy + wh / 2)
    ctx.line_to(wx + ww, wy + wh / 2)
    ctx.stroke()
    if curtains > 0:
        cw = (ww / 2 + 10) * curtains
        for side in (0, 1):
            ctx.set_source_rgb(0.72, 0.30, 0.30)
            x0 = wx - 10 if side == 0 else wx + ww + 10 - cw
            ctx.rectangle(x0, wy - 14, cw, wh + 36)
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.18)
            for q in range(1, 5):
                ctx.rectangle(x0 + cw * q / 5, wy - 14, 4, wh + 36)
                ctx.fill()
    # a bookshelf on the left
    ctx.set_source_rgb(0.36, 0.22, 0.12)
    ctx.rectangle(300, 200, 300, FLOOR - 200)
    ctx.fill()
    for r in range(4):
        ctx.set_source_rgb(0.22, 0.13, 0.07)
        ctx.rectangle(308, 214 + r * 150, 284, 8)
        ctx.fill()
        bx = 312.0
        for i in range(9):
            bw = 18 + 14 * hn(i + r * 9)
            bh = 80 + 40 * hn(i * 3 + r)
            c = [(0.82, 0.30, 0.28), (0.95, 0.74, 0.28), (0.30, 0.62, 0.74), (0.45, 0.70, 0.46), (0.82, 0.55, 0.35)][(i + r) % 5]
            ctx.set_source_rgb(*c)
            ctx.rectangle(bx, 214 + r * 150 - bh + 8, bw, bh)
            ctx.fill()
            bx += bw + 3
    # the door (left) and a calendar on the wall
    ctx.set_source_rgb(0.55, 0.36, 0.20)
    ctx.rectangle(40, 160, 200, FLOOR - 160)
    ctx.fill()
    ctx.set_source_rgb(0.40, 0.25, 0.13)
    ctx.rectangle(56, 180, 168, 250)
    ctx.rectangle(56, 460, 168, 330)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.80, 0.30)
    ctx.arc(210, 520, 8, 0, 2 * math.pi)
    ctx.fill()
    # the desk
    ctx.set_source_rgb(0.72, 0.48, 0.26)
    ctx.rectangle(980, DESK_TOP, 560, 16)
    ctx.fill()
    ctx.set_source_rgb(0.52, 0.33, 0.17)
    ctx.rectangle(996, DESK_TOP + 16, 26, FLOOR - DESK_TOP - 16)
    ctx.rectangle(1500, DESK_TOP + 16, 26, FLOOR - DESK_TOP - 16)
    ctx.rectangle(980, DESK_TOP + 16, 560, 40)
    ctx.fill()
    # lamp light pool
    if lamp:
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (1180, DESK_TOP - 160), 460, (255, 205, 120), 0.30 * (0.4 + 0.6 * dark) + 0.10)
        ctx.restore()
        ctx.set_source_rgb(0.18, 0.14, 0.12)                                              # lamp
        ctx.rectangle(1172, DESK_TOP - 138, 8, 138)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.72, 0.25)
        ctx.move_to(1130, DESK_TOP - 128)
        ctx.line_to(1230, DESK_TOP - 128)
        ctx.line_to(1206, DESK_TOP - 168)
        ctx.line_to(1154, DESK_TOP - 168)
        ctx.close_path()
        ctx.fill()


def desk_props(ctx, t, books=0, duck=False, chair_x=930.0):
    for i in range(books):                                                               # a growing stack of books on the desk
        c = [(0.82, 0.30, 0.28), (0.95, 0.74, 0.28), (0.30, 0.62, 0.74), (0.45, 0.70, 0.46)][i % 4]
        ctx.set_source_rgb(*c)
        ctx.rectangle(1380 + 6 * math.sin(i * 2.1), DESK_TOP - 18 * (i + 1), 110, 18)
        ctx.fill()
    if duck:
        x, y = 1300.0, DESK_TOP
        bob = 2.0 * math.sin(t * 3)
        ctx.set_source_rgb(1.0, 0.85, 0.15)
        ctx.arc(x, y - 22 - bob, 24, 0, 2 * math.pi)
        ctx.fill()
        ctx.arc(x + 20, y - 50 - bob, 15, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.5, 0.1)
        ctx.move_to(x + 32, y - 50 - bob)
        ctx.line_to(x + 48, y - 46 - bob)
        ctx.line_to(x + 32, y - 43 - bob)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(0.1, 0.1, 0.1)
        ctx.arc(x + 24, y - 54 - bob, 2.6, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgb(0.26, 0.17, 0.10)                                                  # the chair
    ctx.rectangle(chair_x - 62, FLOOR - 190, 14, 190)
    ctx.rectangle(chair_x - 62, FLOOR - 46, 120, 10)
    ctx.rectangle(chair_x + 40, FLOOR - 36, 10, 36)
    ctx.fill()


def tint(ctx, a, c=(0.05, 0.08, 0.18)):
    ctx.set_source_rgba(c[0], c[1], c[2], a)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()


# ----------------------------------------------------------------------------------------------------------- scene helpers: the phone monster, the box
def phone(ctx, x, y, s, t, rage=0.0, shake=0.0, flip=1.0, eyes=True):
    ctx.save()
    ctx.translate(x + shake * 3 * math.sin(t * 60), y + shake * 2 * math.cos(t * 55))
    ctx.scale(s, s)
    ctx.set_source_rgb(0.08, 0.08, 0.12)
    ea.rrect(ctx, -52, -110, 104, 210, 16)
    ctx.fill()
    g = cairo.LinearGradient(0, -100, 0, 90)
    g.add_color_stop_rgb(0, 0.30 + 0.5 * rage, 0.50 - 0.3 * rage, 0.95 - 0.5 * rage)
    g.add_color_stop_rgb(1, 0.55 + 0.3 * rage, 0.30, 0.90 - 0.4 * rage)
    ctx.set_source(g)
    ea.rrect(ctx, -44, -98, 88, 186, 10)
    ctx.fill()
    if eyes:
        for ex in (-18, 18):
            ctx.set_source_rgb(1, 1, 1)
            ctx.arc(ex, -40, 15, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(0.1, 0.1, 0.15)
            ctx.arc(ex + 4 * flip, -38 + 3 * rage, 6.5, 0, 2 * math.pi)
            ctx.fill()
        ctx.set_source_rgb(0.1, 0.05, 0.1)                                                 # mouth
        ctx.move_to(-22, 6)
        ctx.curve_to(-10, 6 + 22 + 16 * rage, 10, 6 + 22 + 16 * rage, 22, 6)
        ctx.close_path()
        ctx.fill()
        for i in range(2):
            ctx.set_source_rgb(1, 1, 1)
            ctx.rectangle(-14 + i * 18, 4, 8, 8 + 6 * rage)
            ctx.fill()
    ctx.restore()


def badges(ctx, x, y, t, n=5, spread=170.0, amp=1.0):
    """notification bubbles bursting out of the phone"""
    for i in range(n):
        u = ((t * 1.1 + i / n) % 1.0)
        ang = -math.pi / 2 + (i - n / 2) * 0.55
        r = spread * u * amp
        bx, by = x + math.cos(ang) * r, y + math.sin(ang) * r - 20
        a = 1.0 - u
        ctx.set_source_rgba(0.95, 0.25, 0.30, a)
        ctx.arc(bx, by, 17, 0, 2 * math.pi)
        ctx.fill()
        text(ctx, str(1 + (i * 7) % 9), bx, by + 7, 20, (255, 255, 255), a, "c", False, "cond")


def box(ctx, x, y, lid=1.0, lock=True, s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgb(0.55, 0.36, 0.18)
    ctx.rectangle(-70, -80, 140, 80)
    ctx.fill()
    ctx.set_source_rgb(0.38, 0.24, 0.12)
    ctx.rectangle(-70, -80, 140, 8)
    ctx.rectangle(-70, -8, 140, 8)
    ctx.fill()
    ctx.save()
    ctx.translate(70, -80)
    ctx.rotate(-(1.0 - lid) * 1.7)
    ctx.set_source_rgb(0.62, 0.42, 0.22)
    ctx.rectangle(-140, -22, 140, 22)
    ctx.fill()
    ctx.restore()
    if lock and lid > 0.95:
        ctx.set_source_rgb(0.95, 0.74, 0.25)
        ea.rrect(ctx, -14, -92, 28, 24, 4)
        ctx.fill()
        ctx.set_line_width(5)
        ctx.arc(0, -96, 11, math.pi, 2 * math.pi)
        ctx.stroke()
    ctx.restore()


def key(ctx, x, y, a=1.0, ang=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.set_source_rgba(0.98, 0.80, 0.25, a)
    ctx.arc(0, 0, 9, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.98, 0.80, 0.25, a)
    ctx.move_to(8, 0)
    ctx.line_to(38, 0)
    ctx.move_to(30, 0)
    ctx.line_to(30, 9)
    ctx.move_to(37, 0)
    ctx.line_to(37, 7)
    ctx.stroke()
    ctx.restore()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (x, y), 40, (255, 220, 120), 0.4 * a)
    ctx.restore()


def bubble(ctx, x, y, s, t0, t1, t, tail=(0.0, 30.0), size=34):
    u = smoothstep((t - t0) / 0.18) * (1.0 - smoothstep((t - t1 + 0.2) / 0.2))
    if u <= 0.01:
        return
    w = text_w(ctx, s, size, "cond") + 44
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(0.8 + 0.2 * u, 0.8 + 0.2 * u)
    ctx.set_source_rgba(1, 1, 1, 0.96 * u)
    ea.rrect(ctx, -w / 2, -34, w, 56, 24)
    ctx.fill()
    ctx.move_to(tail[0] - 10, 20)
    ctx.line_to(tail[0] + 10, 20)
    ctx.line_to(tail[0], tail[1] + 22)
    ctx.close_path()
    ctx.fill()
    text(ctx, s, 0, 4, size, (25, 25, 35), u, "c", False, "cond")
    ctx.restore()


# ----------------------------------------------------------------------------------------------------------- scenes
def cam_apply(ctx, cx, cy, z):
    if z >= 1.0:
        cx = clamp(cx, W / 2 / z, W - W / 2 / z)
        cy = clamp(cy, H / 2 / z, H - H / 2 / z + 0.0)
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


CUTS = []


def shot_cam(tl, sched):
    """hard-cut camera: sched = [(t0, cx0, cy0, z0, cx1, cy1, z1), ...]; the camera drifts inside each shot (a slow push)"""
    i = 0
    while i + 1 < len(sched) and tl >= sched[i + 1][0]:
        i += 1
    t0, cx0, cy0, z0, cx1, cy1, z1 = sched[i]
    t1 = sched[i + 1][0] if i + 1 < len(sched) else t0 + 4.0
    u = ease_in_out_sine(clamp((tl - t0) / max(0.01, t1 - t0)))
    return lerp(cx0, cx1, u), lerp(cy0, cy1, u), math.exp(lerp(math.log(z0), math.log(z1), u))


def use_cam(ctx, tl, sched):
    for e in sched:
        if e[0] not in CUTS:
            CUTS.append(e[0])
    cam_apply(ctx, *shot_cam(tl, sched))


def scene_hook(ctx, tl):
    """0-12: the exam paper, two FAIL stamps; pull back to the student; the calendar says 90"""
    use_cam(ctx, tl, [(0.0, 1130, 700, 3.0, 1130, 700, 3.4), (2.6, 960, 640, 4.4, 960, 640, 4.9), (4.6, 1130, 640, 2.4, 1130, 560, 2.0), (7.8, 780, 330, 3.0, 780, 330, 3.5),
                      (9.6, 1100, 640, 2.4, 1030, 640, 2.8)])
    room(ctx, tl, "night", dark=1.0, lamp=True)
    desk_props(ctx, tl, books=2)
    p = blend_pose(seat_pose(930.0, tl, lean=0.5, hand=(1010.0, DESK_TOP - 6.0)), head_in_hands(930.0, tl), smoothstep((tl - 4.0) / 1.2)) if tl < 5.5 else head_in_hands(930.0, tl)
    if tl > 9.8:                                                                         # he stands up, fists clenched: one chance
        k = smoothstep((tl - 9.8) / 0.7)
        st = standing(960.0, tl, lean=0.10, arms="victory")
        p = blend_pose(p, st, k, planted=(k > 0.97))
        if k > 0.97:
            p = st
    dc(ctx, p, "A", tl)
    # the paper on the desk, big, with two stamps
    ctx.save()
    ctx.translate(1190, DESK_TOP - 10)
    ctx.rotate(-0.04)
    ctx.set_source_rgb(0.98, 0.97, 0.92)
    ctx.rectangle(-120, -170, 240, 170)
    ctx.fill()
    ctx.set_source_rgba(0.2, 0.2, 0.3, 0.5)
    for i in range(9):
        ctx.rectangle(-100, -152 + i * 16, 140 + 40 * hn(i), 3)
        ctx.fill()
    for i, (ts, ang) in enumerate(((0.35, -0.22), (2.0, 0.18))):
        k = clamp((tl - ts) / 0.12)
        if k > 0:
            sc = lerp(2.4, 1.0, k * k)
            ctx.save()
            ctx.translate(-10 + 40 * i, -80 + 20 * i)
            ctx.rotate(ang)
            ctx.scale(sc, sc)
            ctx.set_source_rgba(0.85, 0.10, 0.12, 0.92 * min(1.0, k * 1.5))
            ctx.set_line_width(7)
            ea.rrect(ctx, -78, -30, 156, 60, 8)
            ctx.stroke()
            text(ctx, "FAIL", 0, 18, 60, (216, 26, 30), min(1.0, k * 1.5), "c", False, "cond", 4.0)
            ctx.restore()
    ctx.restore()
    for ts in (0.35, 2.0):                                                               # the slam: a dust ring and sparks
        u = tl - ts
        if 0 <= u < 0.35:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (1180, DESK_TOP - 60), 220 * (0.3 + u * 2.5), (255, 220, 160), 0.7 * (1 - u / 0.35))
            ctx.restore()
    if tl > 8.3:                                                                          # the calendar flips to 90
        u = smoothstep((tl - 8.3) / 0.5)
        ctx.save()
        ctx.translate(760, 300)
        ctx.scale(1.0, 0.2 + 0.8 * u)
        ctx.set_source_rgb(0.98, 0.97, 0.92)
        ctx.rectangle(-90, -110, 180, 220)
        ctx.fill()
        ctx.set_source_rgb(0.85, 0.2, 0.2)
        ctx.rectangle(-90, -110, 180, 46)
        ctx.fill()
        text(ctx, "DAYS", 0, -72, 30, (255, 245, 230), u, "c", False, "cond", 4.0)
        text(ctx, "90", 0, 60, 120, (30, 30, 40), u, "c", False, "cond")
        ctx.restore()


def scene_phone(ctx, tl):
    """12-42: the phone monster fights him, he locks it in a box and gives the key to his little sister"""
    use_cam(ctx, tl, [(12.0, 1150, 670, 2.8, 1150, 670, 3.0), (14.4, 1040, 690, 4.2, 1060, 690, 4.5), (16.0, 1360, 600, 3.6, 1360, 580, 4.0), (18.4, 1150, 650, 2.8, 1150, 650, 3.0),
                      (21.0, 1000, 650, 4.0, 1000, 650, 4.5), (22.8, 1150, 650, 2.8, 1100, 650, 2.8), (24.5, 1000, 660, 2.8, 700, 660, 2.8), (28.0, 760, 670, 2.8, 520, 670, 2.8),
                      (31.0, 400, 700, 3.4, 380, 700, 3.8), (34.0, 330, 660, 2.8, 330, 660, 3.0), (37.5, 260, 700, 4.0, 290, 700, 4.2), (39.5, 330, 660, 2.6, 360, 660, 2.4)])
    tod = 0.2 + 0.2 * smoothstep(tl / 30.0)
    room(ctx, tl, "day" if tl < 30 else "dusk", lamp=True)
    desk_props(ctx, tl, books=int(2 + 4 * prog(tl, 14, 40)))
    # 14-24: he studies, the phone buzzes at the desk edge and its tentacle pulls at his hand
    if tl < 24.5:
        rage = smoothstep((tl - 15.0) / 6.0)
        h = (1010.0, DESK_TOP - 6.0)
        pull = smoothstep((tl - 18.0) / 1.5) * (1.0 - smoothstep((tl - 24.0) / 0.5))
        hand = (lerp(h[0], 1190.0, pull * 0.5), lerp(h[1], DESK_TOP - 30.0, pull * 0.5))
        p = seat_pose(930.0, tl, lean=lerp(0.30, 0.10, pull), hand=hand)
        dc(ctx, p, "A", tl)
        phone(ctx, 1360, DESK_TOP - 112, 1.0 + 0.25 * rage, tl, rage=rage, shake=0.4 + 1.2 * rage)
        badges(ctx, 1360, DESK_TOP - 150, tl, amp=0.6 + 0.9 * rage)
        if pull > 0:                                                                       # the cable-tentacle reaches for his hand
            ctx.set_source_rgb(0.12, 0.12, 0.18)
            ctx.set_line_width(9)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(1320, DESK_TOP - 80)
            ctx.curve_to(1290, DESK_TOP - 20, 1240, DESK_TOP + 10, hand[0] + 6, hand[1])
            ctx.stroke()
    else:
        # 24.5-33: the fight: he gets up, grabs the monster and carries it, kicking, to the box
        u = clamp((tl - 24.5) / 8.0)
        x = lerp(930.0, 480.0, smoothstep((u - 0.05) / 0.9))
        if tl < 26.0:
            k = smoothstep((tl - 24.5) / 1.5)
            a = seat_pose(930.0, tl, lean=0.2)
            b = walker(900.0, tl, hip=60.0, lean=-0.18, off=0.0)
            p = blend_pose(a, b, k)
        else:
            p = walker(x, tl, hip=58.0, lean=-0.22, off=0.0)
        px = (p["pelvis"][0] + 40.0, p["pelvis"][1] - 54.0)
        p["arms"] = "given"
        p["hN"] = (px[0] + 16, px[1] + 2)
        p["hF"] = (px[0] - 8, px[1] + 10)
        dc(ctx, p, "A", tl)
        if tl < 33.0:
            rage = 1.0
            phone(ctx, px[0] + 20, px[1] - 18, 0.62, tl, rage=rage, shake=2.0)
            badges(ctx, px[0] + 20, px[1] - 40, tl, n=5, spread=110.0)
        # the box waits on the floor, left
        lid = smoothstep((tl - 31.0) / 0.5) if tl < 33.5 else 1.0
        open_ = 1.0 - smoothstep((tl - 32.6) / 0.4)
        box(ctx, 360, FLOOR, lid=(1.0 if tl > 33.3 else 0.0 + 0.0), lock=(tl > 33.6))
        if 32.6 < tl < 33.4:                                                                # the phone is shoved in
            q = (tl - 32.6) / 0.8
            phone(ctx, lerp(px[0] + 20, 360, q), lerp(px[1] - 18, FLOOR - 40, q * q), 0.62 * (1 - 0.35 * q), tl, rage=1.0, shake=1.0)
        if tl > 33.5:                                                                       # the box shakes, the lock clicks
            u2 = tl - 33.5
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (360, FLOOR - 90), 120 * max(0.0, 1.0 - u2 / 0.5), (255, 220, 120), 0.8)
            ctx.restore()
        # the little sister at the door, waiting for the key
        if tl > 34.0:
            s = standing(150.0, tl, arms="swing")
            s["arms"] = "given"
            pk = smoothstep((tl - 36.5) / 1.0)
            s["hN"] = (150.0 + 40.0 + 20 * pk, FLOOR - 120.0)
            s["hF"] = (150.0 + 30.0, FLOOR - 112.0)
            draw_small(ctx, s, "E", tl, 0.72, 150.0, FLOOR, skin=(250, 214, 200))
            if 36.5 < tl < 38.2:                                                            # the key is handed over
                q = smoothstep((tl - 36.5) / 1.4)
                key(ctx, lerp(480, 205, q), lerp(FLOOR - 120, FLOOR - 105, q) - 30 * math.sin(math.pi * q), 1.0, ang=q * 6.0)
            elif tl >= 38.2:
                key(ctx, 190, FLOOR - 94, max(0.0, 1.0 - (tl - 39.0) / 0.5), 0.5)
        if tl > 36.0 and tl < 41.5:
            pass


def scene_friends(ctx, tl):
    """42-72: the friends call him from the street; he closes the curtains; a serious classmate sits down beside him"""
    use_cam(ctx, tl, [(42.0, 1100, 640, 2.5, 1100, 640, 2.7), (44.0, 1010, 700, 4.0, 1030, 700, 4.3), (46.0, 1400, 420, 2.4, 1420, 440, 2.7), (49.5, 980, 620, 3.4, 980, 620, 3.9),
                      (52.4, 1290, 420, 2.8, 1290, 430, 3.1), (55.0, 1050, 650, 2.6, 1050, 650, 2.9), (57.8, 500, 650, 2.5, 1100, 650, 2.5), (61.0, 1090, 650, 2.6, 1090, 650, 2.8),
                      (62.0, 1100, 700, 3.6, 1100, 700, 3.9), (63.4, 1380, 420, 2.6, 1380, 420, 2.9), (64.8, 1380, 640, 3.4, 1380, 600, 3.6), (66.2, 820, 330, 3.0, 820, 330, 3.3),
                      (67.8, 1110, 650, 3.0, 1110, 650, 3.3), (69.4, 1110, 640, 2.8, 1110, 640, 3.1), (71.0, 1100, 650, 2.5, 1100, 650, 2.4)])
    mont = 62.0 <= tl < 72.0
    win = ("day", "dusk", "night")[int(tl / 1.1) % 3] if mont else ("dusk" if tl < 62 else "day")
    room(ctx, tl, win, curtains=smoothstep((tl - 53.0) / 1.0) * (1.0 if not mont else 0.0), lamp=True)
    desk_props(ctx, tl, books=(7 if not mont else 7 + int((tl - 62.0) * 0.9)))
    # the friends outside the window (on the sill, drawn small and grey)
    if tl < 55.5:
        for i, tintc in enumerate(FRIEND_TINTS):
            fx = 1290 + 110 * i
            bob = 8.0 * abs(math.sin(tl * 5.0 + i))
            s = dict(pelvis=(fx, 520.0 - bob), fL=(fx - 8, 570.0 - bob * 0.2), fR=(fx + 10, 570.0 - bob * 0.2), plL=True, plR=True, lean=0.0, swing=0.0, c=0.0, kind="stand",
                     arms="victory", slump=0.0, breath=math.sin(tl * 5))
            draw_small(ctx, s, "E", tl, 0.55, fx, 570.0, skin=tintc)
        bubble(ctx, 1440, 150, "COME OUT!", 49.5, 53.0, tl, tail=(-10.0, 40.0))
    # he looks up from the book, hesitates, then draws the curtains
    if tl < 52.5:
        look = smoothstep((tl - 48.0) / 0.8)
        p = seat_pose(930.0, tl, lean=lerp(0.30, 0.02, look), hand=(1010.0, DESK_TOP - 6.0))
    elif tl < 56.5:
        k = smoothstep((tl - 52.5) / 1.0)
        a = seat_pose(930.0, tl, lean=0.02)
        b = standing(1100.0, tl, arms="given")
        b["hN"] = (1100.0 + 80, 420.0 - 30 * math.sin(tl * 6))
        b["hF"] = (1100.0 + 60, 440.0)
        p = blend_pose(a, b, k)
        if tl > 54.5:
            p["hN"] = (1100.0 + 80, 400.0)
    else:
        p = seat_pose(930.0, tl, lean=0.30)
    dc(ctx, p, "A", tl)
    bubble(ctx, 960, 420, "AFTER THE EXAM.", 54.4, 57.0, tl, tail=(-30.0, 40.0))
    # the serious classmate arrives (glasses, a notebook) and sits beside him
    if tl > 58.0:
        u = smoothstep((tl - 58.0) / 3.0)
        x = lerp(120.0, 1230.0, u)
        if u < 0.98:
            q = walker(x, tl, off=0.0)
        else:
            q = seat_pose(1180.0, tl, lean=0.28, hand=(1262.0, DESK_TOP - 6.0), hands2=(1236.0, DESK_TOP - 5.0))
            q["hN"] = (1262.0 + 4 * math.sin(tl * 5), DESK_TOP - 6.0)
        dc(ctx, q, "E", tl, skin=(150, 205, 250))
        glasses(ctx, q)
    if mont:                                                                             # the study montage: flashcards fly, the calendar flips, they high-five
        for i in range(10):
            u = ((tl * 3.0 + i / 10) % 1.0)
            if 62.0 <= tl < 66.4:
                x = lerp(1250.0, 980.0, u)
                y = DESK_TOP - 120.0 - 150.0 * math.sin(math.pi * u)
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(u * 6.0 * (1 if i % 2 else -1))
                ctx.set_source_rgb(0.99, 0.97, 0.86)
                ctx.rectangle(-22, -15, 44, 30)
                ctx.fill()
                ctx.set_source_rgba(0.2, 0.2, 0.35, 0.7)
                ctx.rectangle(-16, -8, 22, 3)
                ctx.rectangle(-16, 0, 30, 3)
                ctx.fill()
                ctx.restore()
        if 66.0 <= tl < 67.8:                                                            # pages of the calendar fly off
            for i in range(8):
                u = ((tl - 66.0) * 4.0 + i * 0.6) % 4.0 / 4.0
                ctx.save()
                ctx.translate(820 + 14 * i, 300 + 400 * u * u)
                ctx.rotate(0.6 * u * (1 if i % 2 else -1))
                ctx.set_source_rgba(0.98, 0.97, 0.92, 1.0 - u)
                ctx.rectangle(-60, -75, 120, 150)
                ctx.fill()
                ctx.restore()
            text(ctx, str(day_of(tl)), 820, 340, 90, (255, 255, 255), 0.9, "c", True, "cond")
        if tl >= 69.4:
            for who_x, who_a in ((930.0, "A"), (1180.0, "E")):
                pass


WALL_X0 = 1100.0
WALL_COLS, WALL_ROWS = 6, 6
BW, BH = 133.0, 130.0
TOPICS = ["ALGEBRA", "FORCES", "LIMITS", "ENERGY", "VECTORS", "WAVES", "LOGS", "CELLS", "ATOMS", "GRAPHS", "MOLES", "TRIG", "ORBITS", "PROOFS", "RATES", "LAWS", "ACIDS", "STATS"]
T_CRACK, T_BURST, T_TEACH0, T_CLIMB = 83.0, 85.2, 88.0, 106.0
STAIR_X0, STAIR_W, STAIR_H, N_STEPS = 1420.0, 50.0, 30.0, 9


def stair_y(x):
    k = int((x - STAIR_X0) // STAIR_W)
    if x < STAIR_X0:
        return FLOOR
    return FLOOR - STAIR_H * min(N_STEPS, k + 1)


def brick_pos(i):
    """where brick i of the wall starts, and where it ends up on the staircase"""
    r, c = divmod(i, WALL_COLS)
    start = (WALL_X0 + c * BW + BW / 2, 40.0 + r * BH + BH / 2)
    step = min(N_STEPS - 1, i // 4)
    end = (STAIR_X0 + step * STAIR_W + STAIR_W / 2, FLOOR - STAIR_H * (i % 4 + 0.5) * (1.0) / 1.0 if False else FLOOR - STAIR_H * step - 14.0 * (i % 4) - 7.0)
    return start, end


def scene_wall(ctx, tl):
    """72-112: a wall of formulas blocks the room; he pushes, gets thrown back; the wall bursts into bricks; he teaches each brick to a rubber duck and
    the bricks pile up green into a staircase; he climbs it into the light"""
    use_cam(ctx, tl, [(72.0, 1000, 540, 1.0, 1000, 540, 1.12), (74.8, 1060, 620, 2.4, 1060, 620, 2.7), (77.4, 1480, 380, 1.7, 1480, 380, 2.0), (79.4, 1040, 660, 2.6, 1040, 660, 2.9),
                      (81.4, 1300, 460, 1.9, 1300, 460, 2.2), (83.0, 1400, 480, 1.4, 1400, 480, 1.9), (85.0, 1400, 560, 1.2, 1400, 600, 1.5), (87.0, 1250, 640, 2.0, 1250, 640, 2.4),
                      (89.4, 1300, 620, 3.4, 1300, 620, 3.6), (91.4, 1150, 660, 2.8, 1150, 660, 3.0), (93.4, 1500, 640, 2.0, 1500, 640, 2.2), (95.4, 1250, 620, 3.2, 1250, 620, 3.5),
                      (97.4, 1300, 640, 2.2, 1300, 640, 2.4), (99.4, 1400, 640, 2.2, 1450, 640, 2.4), (101.4, 1180, 650, 3.0, 1180, 650, 3.3), (103.4, 1500, 650, 1.9, 1500, 650, 2.1),
                      (106.0, 1560, 600, 1.6, 1700, 520, 1.8)])
    room(ctx, tl, "night", dark=0.8, lamp=True)
    tint(ctx, 0.18)
    desk_props(ctx, tl, books=8, duck=(tl > 87.0))
    # --- the wall (solid until it bursts)
    n = WALL_COLS * WALL_ROWS
    burst = tl - T_BURST
    for i in range(n):
        start, end = brick_pos(i)
        t_in = T_TEACH0 + (T_CLIMB - 1.5 - T_TEACH0) * i / n                         # this brick is taught
        if tl < T_BURST:
            x, y = start
            jitter = 3.0 * math.sin(tl * 40 + i) * smoothstep((tl - T_CRACK) / 1.0)
            if 74.5 < tl < 83.0:
                jitter += 2.0 * math.sin(tl * 25 + i)
            col_ = (0.20 + 0.06 * hn(i), 0.15 + 0.04 * hn(i + 3), 0.19 + 0.06 * hn(i + 7))
            ctx.set_source_rgb(*col_)
            ea.rrect(ctx, x - BW / 2 + 2 + jitter, y - BH / 2 + 2, BW - 4, BH - 4, 6)
            ctx.fill()
            text(ctx, TOPICS[i % len(TOPICS)], x + jitter, y + 8, 24, (200, 190, 215), 0.6, "c", False, "cond", 2.0)
            if tl < 83.0:
                text(ctx, ["∑", "∫", "π", "√", "Δ", "λ", "x²", "d/dx"][(i * 3) % 8], x - 30 + jitter + 14 * math.sin(tl * 2 + i), y - 28 + 8 * math.cos(tl * 3 + i), 28, (255, 120, 150), 0.7, "c", False, "cond")
        else:
            # after the burst: falls to the floor, waits, then flies (arc) to the duck desk, flashes green and flies to the staircase
            x0, y0 = start
            vx = (hn(i + 3) + 0.2) * 300.0
            vy = -300.0 * hn(i + 9)
            fall = min(burst, 1.4)
            gx = clamp(x0 + vx * fall * 0.6, WALL_X0 - 80.0, 1900.0)
            gy = min(y0 + vy * fall + 0.5 * 1500.0 * fall * fall, FLOOR - 40.0 + 8.0 * hn(i))
            if tl < t_in:
                x, y = gx, gy
                green = 0.0
            elif tl < t_in + 0.30:
                u = (tl - t_in) / 0.30
                x, y = lerp(gx, 1300.0, u), lerp(gy, DESK_TOP - 120.0, u) - 80.0 * math.sin(math.pi * u)
                green = 0.0
            elif tl < t_in + 0.55:
                x, y = 1300.0, DESK_TOP - 120.0
                green = smoothstep((tl - t_in - 0.30) / 0.2)
            elif tl < t_in + 0.95:
                u = (tl - t_in - 0.55) / 0.40
                x, y = lerp(1300.0, end[0], u), lerp(DESK_TOP - 120.0, end[1], u) - 140.0 * math.sin(math.pi * u)
                green = 1.0
            else:
                x, y = end
                green = 1.0
            col_ = (lerp(0.20, 0.28, green), lerp(0.15, 0.78, green), lerp(0.19, 0.45, green))
            ctx.set_source_rgb(*col_)
            w_ = BW - 4 if green < 0.5 else STAIR_W - 2
            h_ = BH - 4 if green < 0.5 else 15.0
            if tl >= t_in + 0.30:
                k = smoothstep((tl - t_in - 0.30) / 0.4)
                w_, h_ = lerp(BW - 4, STAIR_W - 2, k), lerp(BH - 4, 15.0, k)
            ea.rrect(ctx, x - w_ / 2, y - h_ / 2, w_, h_, 5)
            ctx.fill()
            if green > 0 and green < 1.0 or (t_in + 0.3 <= tl < t_in + 0.6):
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (x, y), 70, (120, 255, 160), 0.6)
                ctx.restore()
    if T_BURST <= tl < T_BURST + 0.6:                                                    # the burst: light and dust
        u = tl - T_BURST
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (1500, 380), 700 * (0.3 + u), (255, 230, 190), 0.8 * (1.0 - u / 0.6))
        ctx.restore()
    if T_CRACK <= tl < T_BURST:                                                          # glowing cracks run across the wall
        u = (tl - T_CRACK) / (T_BURST - T_CRACK)
        ctx.set_source_rgba(1.0, 0.85, 0.4, 0.95)
        ctx.set_line_width(5)
        for q in range(5):
            ctx.move_to(1500 + 20 * q, 420)
            ctx.line_to(1500 + 360 * (hn(q) - 0.5) * u * 2, 420 + 400 * (hn(q + 5) - 0.5) * u * 2)
            ctx.stroke()
    # the staircase's light: a door at the top
    if tl > T_CLIMB - 2.0:
        a_ = smoothstep((tl - (T_CLIMB - 2.0)) / 1.5)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (1880, FLOOR - STAIR_H * N_STEPS - 90), 360, (255, 230, 160), 0.8 * a_)
        ctx.restore()
        ctx.set_source_rgba(1.0, 0.96, 0.8, a_)
        ctx.rectangle(1850, FLOOR - STAIR_H * N_STEPS - 170, 70, 170)
        ctx.fill()
    # --- the student
    if tl < 74.5:
        p = standing(700.0, tl, lean=0.04, arms="hang")
        p = blend_pose(seat_pose(930.0, tl, lean=0.3), standing(700.0, tl, lean=0.05, arms="hang"), 1.0) if False else p
        x = lerp(930.0, 700.0, smoothstep((tl - 72.0) / 2.0))
        p = standing(x, tl, lean=0.05, arms="hang")
    elif tl < 83.0:                                                                      # pushes the wall, is thrown back, again
        cyc = (tl - 74.5) % 3.2
        if cyc < 2.0:
            x = 1010.0
            lean = 0.45 + 0.06 * math.sin(tl * 9.0)
            p = standing(x, tl, lean=lean, arms="given")
            p["fL"] = (x - 40.0, FLOOR - 3.0)
            p["fR"] = (x + 14.0, FLOOR - 3.0)
            p["pelvis"] = (x, FLOOR - 60.0)
            p["hN"] = (WALL_X0 - 10.0, FLOOR - 180.0)
            p["hF"] = (WALL_X0 - 10.0, FLOOR - 150.0)
        else:
            u = (cyc - 2.0) / 1.2
            x = lerp(1010.0, 780.0, 1.0 - (1.0 - clamp(u * 1.6)) ** 2)
            p = lying(x, tl, FLOOR) if u < 0.65 else standing(x, tl, lean=0.2, arms="hang")
    elif tl < T_TEACH0:
        p = standing(900.0, tl, lean=0.05, arms="victory" if tl > 85.5 else "hang")
    elif tl < T_CLIMB:
        p = seat_pose(930.0, tl, lean=0.12, hand=(1190.0 + 50.0 * math.sin(tl * 4.0), DESK_TOP - 90.0 + 26.0 * math.sin(tl * 7.0)))
        p["hF"] = (1090.0, DESK_TOP - 50.0 + 12 * math.sin(tl * 5.0))
    else:
        x = lerp(1300.0, 1880.0, smoothstep((tl - T_CLIMB) / 5.0))
        SL = 56.0
        p = flat_gait(0.0, FLOOR, x / SL, SL, tl, hip=62.0, lift=22.0, lean=0.18, ysw=lambda xx: stair_y(xx) - FLOOR)
        p["arms"] = "swing"
        p = clamp_reach(p, 78.0)
    dc(ctx, p, "A", tl)


def scene_night(ctx, tl):
    """112-142: panic cramming at 3 AM; the little sister switches the lamp off; he sleeps; sunrise"""
    use_cam(ctx, tl, [(112.0, 1000, 650, 2.6, 1000, 650, 2.8), (114.0, 760, 470, 3.6, 760, 470, 4.0), (116.0, 960, 640, 4.2, 960, 640, 4.7), (118.5, 1100, 640, 2.4, 1100, 600, 2.4),
                      (121.0, 1150, 660, 3.2, 1150, 660, 3.0), (123.4, 960, 620, 4.4, 960, 620, 4.9), (125.0, 700, 650, 2.6, 1000, 650, 2.6), (127.4, 1130, 650, 2.8, 1130, 650, 3.0),
                      (129.0, 560, 650, 2.8, 560, 650, 2.8), (131.8, 1430, 320, 2.4, 1430, 320, 2.7), (134.0, 560, 640, 2.8, 560, 640, 3.0), (136.6, 800, 660, 3.2, 800, 660, 3.5),
                      (138.0, 640, 650, 2.6, 680, 650, 2.6)])
    morning = smoothstep((tl - 133.5) / 3.0)
    room(ctx, tl, "night" if tl < 134.0 else "dusk", dark=1.0 - morning, lamp=(tl < 129.0))
    desk_props(ctx, tl, books=10)
    if tl < 129.0:
        panic = 0.5 + 0.5 * math.sin(tl * 9.0)
        p = head_in_hands(930.0, tl)
        p["lean"] = 0.5 + 0.15 * math.sin(tl * 13.0) * (1 if tl < 128 else 0)
        if 118.0 <= tl < 123.5:                                                          # pulling his hair out
            sh_ = (p["pelvis"][0] + math.sin(0.5) * 50, p["pelvis"][1] - math.cos(0.5) * 50)
            hd_ = (sh_[0] + math.sin(0.5) * 21, sh_[1] - math.cos(0.5) * 21)
            p["hN"] = (hd_[0] + 10 + 5 * math.sin(tl * 20), hd_[1] - 16)
            p["hF"] = (hd_[0] - 6 + 5 * math.sin(tl * 22), hd_[1] - 18)
        if tl >= 123.5:
            p = seat_pose(930.0, tl, lean=0.7, hand=(1030.0, DESK_TOP + 2.0), hands2=(1000.0, DESK_TOP + 2.0))
        dc(ctx, p, "A", tl)
        for i in range(10):                                                              # the books fly off the desk
            u = tl - 118.5 - 0.12 * i
            if 0 < u < 1.6:
                x = 1100.0 + 330.0 * u * (1 if i % 2 else -0.6) * (hn(i) + 0.5)
                y = DESK_TOP - 30.0 - 520.0 * u + 800.0 * u * u
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(u * 7.0 * (1 if i % 2 else -1))
                ctx.set_source_rgb(*[(0.82, 0.30, 0.28), (0.95, 0.74, 0.28), (0.30, 0.62, 0.74), (0.45, 0.70, 0.46)][i % 4])
                ctx.rectangle(-30, -10, 60, 20)
                ctx.fill()
                ctx.restore()
        if tl > 121.0:                                                                   # coffee cups pile up
            for i in range(min(6, int((tl - 121.0) * 2.5) + 1)):
                cx_ = 1060.0 + 46.0 * (i % 3)
                cy_ = DESK_TOP - 16.0 * (i // 3)
                ctx.set_source_rgb(0.97, 0.95, 0.90)
                ctx.rectangle(cx_ - 14, cy_ - 30, 28, 30)
                ctx.fill()
                ctx.set_source_rgb(0.34, 0.20, 0.10)
                ctx.rectangle(cx_ - 14, cy_ - 30, 28, 8)
                ctx.fill()
        # the clock on the wall
        cxk, cyk = 760.0, 470.0
        ctx.set_source_rgb(0.97, 0.96, 0.90)
        ctx.arc(cxk, cyk, 64, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_line_width(5)
        ctx.set_source_rgb(0.1, 0.1, 0.12)
        ctx.arc(cxk, cyk, 64, 0, 2 * math.pi)
        ctx.stroke()
        ang = -math.pi / 2 + 2 * math.pi * (3.0 + (tl - 112.0) / 17.0) / 12.0
        ctx.set_line_width(7)
        ctx.move_to(cxk, cyk)
        ctx.line_to(cxk + 34 * math.cos(ang), cyk + 34 * math.sin(ang))
        ctx.stroke()
        ctx.set_line_width(4)
        ctx.move_to(cxk, cyk)
        ctx.line_to(cxk + 52 * math.cos(ang * 12), cyk + 52 * math.sin(ang * 12))
        ctx.stroke()
        # the sister enters and switches the lamp off
        if tl > 125.0:
            q = smoothstep((tl - 125.0) / 2.0)
            sx = lerp(120.0, 1060.0, q)
            sp = walker(sx, tl, off=0.0)
            draw_small(ctx, sp, "E", tl, 0.72, sx, FLOOR, skin=(250, 214, 200))
            if tl > 127.6:
                tint(ctx, smoothstep((tl - 127.6) / 1.2) * 0.45)
    else:
        # in bed (a simple bed at the left of the room), sunrise through the window
        bx = 560.0
        ctx.set_source_rgb(0.45, 0.30, 0.22)
        ctx.rectangle(bx - 220, FLOOR - 70, 460, 70)
        ctx.fill()
        ctx.set_source_rgb(0.85, 0.85, 0.92)
        ctx.rectangle(bx - 200, FLOOR - 96, 400, 28)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ea.rrect(ctx, bx + 120, FLOOR - 118, 100, 38, 14)
        ctx.fill()
        p = lying_bed(bx - 40.0, FLOOR - 96.0, tl)
        if tl >= 138.0:                                                                      # he jumps up, fists in the air
            k = smoothstep((tl - 138.0) / 0.7)
            st = standing(700.0, tl, lean=0.0, arms="victory")
            p = blend_pose(p, st, k, planted=(k > 0.97))
            if k > 0.97:
                p = st
        dc(ctx, p, "A", tl)
        ctx.set_source_rgb(0.30, 0.42, 0.75)                                               # the blanket
        ctx.move_to(bx - 190, FLOOR - 70)
        ctx.curve_to(bx - 150, FLOOR - 140, bx + 80, FLOOR - 140, bx + 100, FLOOR - 70)
        ctx.close_path()
        ctx.fill()
        if tl >= 136.6:                                                                      # the alarm rings
            ar = 1.0 if tl < 138.4 else 0.0
            ax_, ay_ = 830.0, FLOOR - 110.0
            ctx.save()
            ctx.translate(ax_ + ar * 3.0 * math.sin(tl * 60), ay_)
            ctx.set_source_rgb(0.85, 0.2, 0.2)
            ctx.arc(0, 0, 34, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgb(0.98, 0.97, 0.9)
            ctx.arc(0, 0, 25, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
            if ar:
                for q in range(3):
                    ctx.set_source_rgba(1.0, 0.9, 0.3, 0.8 - 0.25 * q)
                    ctx.set_line_width(5)
                    ctx.arc(ax_, ay_, 46 + 16 * q + 6 * math.sin(tl * 30), -2.4, -0.7)
                    ctx.stroke()
        for i in range(3):                                                                  # zzz
            u = ((tl * 0.5 + i / 3) % 1.0)
            text(ctx, "Z", bx + 170 + 30 * i + 20 * u, FLOOR - 170 - 120 * u, 30 + 12 * i, (230, 240, 255), 1.0 - u, "c", False, "cond")
        tint(ctx, 0.30 * (1.0 - morning))


def scene_exam(ctx, tl):
    """142-165: the exam hall; everyone is panicking except him; he finishes first; the board says 94"""
    use_cam(ctx, tl, [(142.0, 1000, 640, 1.5, 1000, 640, 1.7), (144.4, 960, 170, 3.2, 960, 170, 3.6), (146.0, 520, 680, 3.4, 520, 680, 3.8), (148.2, 1010, 700, 4.2, 1010, 700, 4.7),
                      (150.4, 1300, 660, 2.3, 1300, 660, 2.3), (152.4, 1010, 640, 3.8, 1010, 640, 4.2), (154.4, 1000, 640, 2.4, 1000, 640, 2.4), (156.4, 1060, 650, 2.4, 1260, 650, 2.3),
                      (160.6, 1380, 420, 2.5, 1380, 420, 2.8), (162.6, 1300, 640, 2.4, 1300, 640, 2.2)])
    g = cairo.LinearGradient(0, 0, 0, FLOOR)
    g.add_color_stop_rgb(0, 0.86, 0.90, 0.88)
    g.add_color_stop_rgb(1, 0.74, 0.80, 0.78)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, FLOOR)
    ctx.fill()
    gf = cairo.LinearGradient(0, FLOOR, 0, H)
    gf.add_color_stop_rgb(0, 0.62, 0.50, 0.36)
    gf.add_color_stop_rgb(1, 0.34, 0.26, 0.18)
    ctx.set_source(gf)
    ctx.rectangle(0, FLOOR, W, H - FLOOR)
    ctx.fill()
    for i in range(3):                                                                      # big windows with morning light
        ctx.set_source_rgb(0.78, 0.90, 0.98)
        ctx.rectangle(160 + i * 560, 100, 320, 380)
        ctx.fill()
        ctx.set_source_rgba(1, 0.95, 0.8, 0.16)
        ctx.move_to(160 + i * 560, 480)
        ctx.line_to(480 + i * 560, 480)
        ctx.line_to(620 + i * 560, FLOOR)
        ctx.line_to(60 + i * 560, FLOOR)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.97, 0.96, 0.90)                                                    # the clock
    ctx.arc(960, 90, 54, 0, 2 * math.pi)
    ctx.fill()
    ang = -math.pi / 2 + (tl - 144.0) / 14.0 * math.pi * 1.6
    ctx.set_source_rgb(0.1, 0.1, 0.12)
    ctx.set_line_width(5)
    ctx.move_to(960, 90)
    ctx.line_to(960 + 40 * math.cos(ang), 90 + 40 * math.sin(ang))
    ctx.stroke()
    # rows of desks: panicking classmates (grey) and him, calm, in the middle
    for i in range(6):
        x = 260 + 250 * i
        is_hero = (i == 3)
        pan = 0.5 + 0.5 * math.sin(tl * 6.0 + i * 1.7)
        if is_hero:
            if tl < 156.0:
                p = seat_pose(x, tl, lean=0.28)
            else:
                k = smoothstep((tl - 156.0) / 0.8)
                p = blend_pose(seat_pose(x, tl, lean=0.28), standing(x + 20.0, tl, arms="swing"), k)
        else:
            p = seat_pose(x, tl, lean=0.35 + 0.1 * pan, hand=(x + 86.0 + 14 * math.sin(tl * 13.0 + i), DESK_TOP - 6.0 + 8 * math.sin(tl * 17.0 + i)))
            if (i + int(tl)) % 3 == 0 and tl < 150:
                p = head_in_hands(x, tl)
        if not is_hero and tl < 155.0:                                                   # stress: sweat drops and scribbled spirals over the panicking classmates
            for q in range(3):
                u = ((tl * 1.6 + q / 3 + i * 0.2) % 1.0)
                ctx.set_source_rgba(0.45, 0.75, 1.0, 1.0 - u)
                ctx.arc(x + 20 + 12 * q, DESK_TOP - 170 + 70 * u, 5, 0, 2 * math.pi)
                ctx.fill()
            ctx.set_source_rgba(0.9, 0.3, 0.3, 0.8)
            ctx.set_line_width(3)
            ctx.arc(x + 10, DESK_TOP - 190, 16 + 5 * math.sin(tl * 8 + i), 0, 4.5 + math.sin(tl * 5 + i))
            ctx.stroke()
        ctx.set_source_rgb(0.72, 0.48, 0.26)
        ctx.rectangle(x + 40, DESK_TOP, 170, 14)
        ctx.fill()
        ctx.set_source_rgb(0.52, 0.33, 0.17)
        ctx.rectangle(x + 46, DESK_TOP + 14, 12, FLOOR - DESK_TOP - 14)
        ctx.rectangle(x + 190, DESK_TOP + 14, 12, FLOOR - DESK_TOP - 14)
        ctx.fill()
        if is_hero and tl >= 156.8:
            continue
        if is_hero:
            dc(ctx, p, "A", tl)
        else:
            dc(ctx, p, "E", tl, flat=None, skin=[(206, 210, 220), (200, 190, 215), (215, 205, 195)][i % 3])
    if tl >= 156.8:                                                                          # he walks out first
        x = lerp(1000.0, 1260.0, smoothstep((tl - 156.8) / 4.0))
        p = walker(x, tl, off=0.0) if tl < 161.2 else standing(1260.0, tl, lean=0.0, arms="victory")
        dc(ctx, p, "A", tl)
    if tl > 161.0:                                                                           # the board: 94 %
        u = smoothstep((tl - 161.0) / 0.6)
        ctx.save()
        ctx.translate(1400, 360)
        ctx.scale(0.8 + 0.2 * u, 0.8 + 0.2 * u)
        ctx.set_source_rgb(0.10, 0.22, 0.20)
        ctx.rectangle(-210, -150, 420, 300)
        ctx.fill()
        ctx.set_source_rgb(0.80, 0.70, 0.55)
        ctx.set_line_width(10)
        ctx.rectangle(-210, -150, 420, 300)
        ctx.stroke()
        text(ctx, "94%", 0, 40, 150, (255, 244, 200), u, "c", False, "cond")
        text(ctx, "PASSED", 0, 100, 40, (110, 230, 150), u, "c", False, "cond", 6.0)
        ctx.restore()


def scene_twist(ctx, tl):
    """165-180: a new student sits alone with a failed paper; the box slides over to him"""
    use_cam(ctx, tl, [(165.0, 420, 660, 2.4, 780, 660, 2.4), (168.3, 1350, 700, 3.8, 1350, 700, 4.2), (170.0, 880, 700, 3.4, 900, 700, 3.7), (172.2, 1100, 700, 2.6, 1180, 700, 2.6),
                      (175.0, 1120, 660, 2.2, 1120, 660, 2.0)])
    room(ctx, tl, "dusk", lamp=False)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (1000, 520), 800, (255, 170, 90), 0.18)
    ctx.restore()
    # the new student on the floor against the wall, a FAIL paper in hand
    q = dict(pelvis=(1340.0, FLOOR - 40.0), fL=(1310.0, FLOOR - 3), fR=(1332.0, FLOOR - 3), plL=True, plR=True, lean=0.5, swing=0.0, c=0.0, kind="sit", arms="knees",
             slump=0.8, breath=math.sin(tl * 3))
    dc(ctx, q, "E", tl, skin=(206, 210, 220))
    ctx.save()
    ctx.translate(1368, FLOOR - 52)
    ctx.rotate(-0.1)
    ctx.set_source_rgb(0.98, 0.97, 0.92)
    ctx.rectangle(-30, -40, 60, 80)
    ctx.fill()
    text(ctx, "FAIL", 0, 10, 22, (216, 26, 30), 1.0, "c", False, "cond", 2.0)
    ctx.restore()
    # our student walks in, stops, and slides the box over
    x = pw_keys([(165.0, 140.0), (168.5, 760.0), (173.0, 760.0), (175.0, 1500.0)], tl)
    if tl < 168.5:
        p = walker(x, tl, off=0.0)
    elif tl < 173.0:
        p = standing(760.0, tl, arms="given", lean=0.12)
        push = smoothstep((tl - 170.0) / 1.2)
        p["hN"] = (760.0 + 36.0 + 28 * push, FLOOR - 60.0)
        p["hF"] = (760.0 + 26.0 + 20 * push, FLOOR - 52.0)
    else:
        p = walker(x, tl, off=0.0)
    dc(ctx, p, "A", tl)
    # the box with the phone buzzing inside
    bx = pw_keys([(165.0, 830.0), (170.0, 830.0), (172.8, 1190.0), (180.0, 1190.0)], tl)
    box(ctx, bx, FLOOR, lid=1.0, lock=True)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (bx, FLOOR - 40), 90 + 15 * math.sin(tl * 30), (255, 90, 110), 0.12 + 0.1 * math.sin(tl * 25))
    ctx.restore()


SCENES = [(T_HOOK, T_PHONE, scene_hook), (T_PHONE, T_FRIENDS, scene_phone), (T_FRIENDS, T_WALL, scene_friends), (T_WALL, T_NIGHT, scene_wall), (T_NIGHT, T_EXAM, scene_night),
          (T_EXAM, T_TWIST, scene_exam), (T_TWIST, DUR, scene_twist)]


# ----------------------------------------------------------------------------------------------------------- post, HUD, subtitles
def post2(bgra, k=0.7, t=0.0):
    rgb = bgra[..., :3].astype(np.float32)
    small = cv2.resize(rgb, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = np.clip(small - 170.0, 0, None)
    b = cv2.GaussianBlur(b, (0, 0), 6)
    big = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
    out = rgb + big * 0.55 * k
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    vig = 1.0 - 0.34 * np.clip(d - 0.55, 0, 1) ** 1.4
    out = out * vig[..., None]
    rng = np.random.default_rng(int(t * 30) % 97)
    out = out + rng.normal(0, 2.2, out.shape).astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def hud(c2, t):
    d = day_of(t)
    a = smoothstep(prog(t, 1.0, 1.6)) * (1.0 - smoothstep((t - 12.0 + 0.0) / 0.0001)) if t < 12.0 else smoothstep(prog(t, 12.0, 12.6))
    if t < 12.0:
        a = 0.0
    # bottom-left: DAY n, a hairline progress rule across the very bottom
    text(c2, "DAY", 70, 1000, 26, (232, 190, 86), 0.95 * a, anchor="l", face="cond", track=10, stroke=False)
    text(c2, f"{d}", 70, 1062, 78, (244, 244, 248), a, anchor="l", face="cond", stroke=False)
    w = text_w(c2, f"{d}", 78, "cond")
    text(c2, "OF 90", 70 + w + 14, 1062, 26, (200, 205, 215), 0.8 * a, anchor="l", face="cond", track=6, stroke=False)
    c2.set_source_rgba(1, 1, 1, 0.18 * a)
    c2.rectangle(0, H - 5, W, 5)
    c2.fill()
    c2.set_source_rgba(0.93, 0.75, 0.30, 0.95 * a)
    c2.rectangle(0, H - 5, W * d / 90.0, 5)
    c2.fill()


def subtitle(c2, t):
    for t0, t1, s in SUBS:
        if t0 <= t < t1:
            a = smoothstep((t - t0) / 0.25) * (1.0 - smoothstep((t - t1 + 0.25) / 0.25))
            size = 50.0
            w = text_w(c2, s, size, "cond", 2.0)
            c2.set_source_rgba(0, 0, 0, 0.42 * a)
            ea.rrect(c2, W / 2 - w / 2 - 28, 880, w + 56, 82, 20)
            c2.fill()
            text(c2, s, W / 2, 940, size, (255, 255, 255), a, "c", False, "cond", 2.0)
            return


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    for t0, t1, fn in SCENES:
        if t0 <= t < t1 or (t >= DUR - 1e-6 and t1 == DUR):
            ctx.save()
            fn(ctx, t - t0 if False else t)
            ctx.restore()
            # a short dip to black at each cut
            d = min(t - t0, t1 - t)
            if d < 0.12:
                ctx.set_source_rgba(0, 0, 0, 0.85 * (1.0 - d / 0.12))
                ctx.identity_matrix()
                ctx.rectangle(0, 0, W, H)
                ctx.fill()
            break
    for tc in CUTS:
        d_ = t - tc
        if 0 <= d_ < 0.05 and tc > 0.5:
            ctx.identity_matrix()
            ctx.set_source_rgba(0, 0, 0, 0.55 * (1.0 - d_ / 0.05))
            ctx.rectangle(0, 0, W, H)
            ctx.fill()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post2(arr, 0.7, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    hud(c2, t)
    subtitle(c2, t)
    text(c2, ea.WATERMARK, W / 2, 56, 30, CREAM, 0.80, face="mono", track=5)
    if t > 175.0:                                                                            # the ending, over the last shot
        sh_ = cairo.LinearGradient(0, 200, 0, 520)
        kk = ease_out_cubic(prog(t, 175.0, 175.6))
        sh_.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        sh_.add_color_stop_rgba(0.4, 0.02, 0.01, 0.0, 0.65 * kk)
        sh_.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        c2.set_source(sh_)
        c2.rectangle(0, 200, W, 320)
        c2.fill()
        for line, y, colr, kk2 in (("HE DIDN'T GET SMARTER.", 340, CREAM, ease_out_cubic(prog(t, 175.0, 175.5))), ("HE GOT CONSISTENT.", 430, GOLD, ease_out_cubic(prog(t, 175.5, 176.0)))):
            size = 78.0
            text(c2, line, W / 2, y + 12 * (1 - kk2), size, colr, kk2, face="serif", stroke=False)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.6)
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
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 2.6, 7.0, 11.0, 19.0, 28.0, 33.0, 38.0, 47.0, 54.5, 62.0, 80.0, 88.0, 100.0, 116.0, 126.0, 136.0, 150.0, 158.0, 163.0, 168.0, 176.0]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 480, 270, 4
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, QA, f"qa_t{t:06.1f}.png"), fr)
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
