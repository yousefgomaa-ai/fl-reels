#!/usr/bin/env python3
"""90 DAYS v2 - From Failing to Top of the Class.  ~2:20, landscape 16:9, no names.
Nine different places (corridor, desk, bedroom, park, library, a dream void, exam hall, corridor again), faces on the hero, and fast cuts.
One student failed the final twice and has 90 days left.  Four obstacles, each with a clear fix:
  THE PHONE -> lock it in a box, give the key to someone else
  THE FRIENDS -> "not now", study with someone serious
  THE WALL -> break it into bricks, teach each brick to a rubber duck
  THE NIGHT BEFORE -> sleep instead of cramming
Exam day: 94 %.  A new student fails alone - the box slides over to him.

  python3 ea20.py stills [t ...]  |  python3 ea20.py render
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
import ea19 as B
from ea import clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w
from ea3 import stand_pose
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys
from ea19 import (W, H, FPS, FLOOR, DESK_TOP, CREAM, GOLD, dc, draw_small, seat_pose, head_in_hands, lying_bed, lying, walker, standing, glasses, phone, badges, key, bubble,
                  cam_apply, use_cam, post2, desk_props, tint, room)

T_END_TXT = 129.6
DESK_TOP = FLOOR - 66.0                      # a lower desk: the forearm rests on it and the torso leans over the page
B.DESK_TOP = DESK_TOP
DUR = 133.0
NF = int(DUR * FPS)
HERE = ea.HERE
OUT_NAME = "ninety_days_v2_silent.mp4"
QA = "qa20"
PARTS = "parts20"

T_CORR, T_HOME, T_PHONE, T_PARK, T_LIB, T_VOID, T_NIGHT, T_EXAM, T_HALL = 0.0, 6.5, 11.0, 33.0, 45.0, 56.0, 84.0, 106.0, 123.0
SUBS = [
    (0.8, 2.6, "TWICE."), (2.9, 5.6, "HE FAILED THE FINAL TWICE."), (7.2, 9.2, "90 DAYS LEFT."), (9.4, 10.8, "ONE CHANCE."),
    (11.6, 14.2, "OBSTACLE 1: THE PHONE."), (18.2, 20.6, "IT FIGHTS BACK."), (24.2, 26.6, "LOCK IT AWAY."), (28.4, 32.4, "GIVE THE KEY TO SOMEONE ELSE."),
    (33.4, 36.2, "OBSTACLE 2: THE FRIENDS."), (37.6, 39.6, "NOT NOW."), (40.2, 44.4, "FIND SOMEONE SERIOUS."), (45.4, 48.6, "STUDY TOGETHER."),
    (56.4, 59.0, "OBSTACLE 3: THE WALL."), (62.2, 64.6, "STOP FIGHTING IT."), (64.9, 68.0, "BREAK IT INTO BRICKS."), (68.4, 73.2, "TEACH EACH BRICK OUT LOUD."), (78.0, 82.0, "BRICK BY BRICK."),
    (84.4, 87.2, "OBSTACLE 4: THE NIGHT BEFORE."), (89.4, 92.0, "CRAMMING WON'T SAVE YOU."), (95.0, 98.0, "SLEEP."),
    (106.4, 109.0, "EXAM DAY."), (116.0, 119.0, "FIRST ONE OUT."),
    (123.4, 125.6, "SOMEONE ELSE IS FAILING."), (126.4, 129.0, "NOW IT'S THEIR TURN."),
]


def day_of(t):
    keys = [(0.0, 0), (T_PHONE, 1), (T_PARK, 15), (T_LIB, 16), (T_VOID, 40), (T_NIGHT, 65), (T_EXAM - 1.0, 89), (T_EXAM + 2.0, 90), (DUR, 90)]
    return int(round(pw_keys(keys, t)))


B.SUBS = SUBS
B.day_of = day_of

# ----------------------------------------------------------------------------------------------------------- faces: the soul
def face(ctx, p, expr, t, who="A"):
    pel, lean = p["pelvis"], p["lean"]
    N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
    up = (math.sin(lean), -math.cos(lean))
    fw = (math.cos(lean), math.sin(lean))
    head = (N[0] + up[0] * 21, N[1] + up[1] * 21)

    def P(f, u):
        return (head[0] + fw[0] * f + up[0] * u, head[1] + fw[1] * f + up[1] * u)
    ink = (28, 24, 34)
    blink = 0.0 if (t % 3.4) > 0.13 else 1.0
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(ink[0] / 255, ink[1] / 255, ink[2] / 255)
    e1, e2 = P(3.5, 2.0), P(10.5, 2.0)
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
        r = 3.6 if expr == "shocked" else 2.6
        for e in (e1, e2):
            ctx.arc(e[0], e[1], r, 0, 2 * math.pi)
            ctx.fill()
    ctx.set_line_width(2.2)                                                           # brows
    if expr in ("sad", "worried"):
        for e, s_ in ((e1, 1), (e2, -1)):
            b0, b1 = (e[0] - 4 * s_, e[1] - 4 + 3 * s_), (e[0] + 4 * s_, e[1] - 7 - 3 * s_)
        ctx.move_to(*P(1.0, 7.0))
        ctx.line_to(*P(6.0, 9.0))
        ctx.move_to(*P(8.0, 9.0))
        ctx.line_to(*P(13.0, 7.0))
        ctx.stroke()
    elif expr in ("determined", "angry"):
        ctx.move_to(*P(1.0, 8.5))
        ctx.line_to(*P(6.0, 5.5))
        ctx.move_to(*P(8.0, 5.5))
        ctx.line_to(*P(13.0, 8.5))
        ctx.stroke()
    elif expr == "shocked":
        ctx.move_to(*P(1.0, 9.0))
        ctx.line_to(*P(6.0, 9.5))
        ctx.move_to(*P(8.0, 9.5))
        ctx.line_to(*P(13.0, 9.0))
        ctx.stroke()
    m = P(7.0, -6.0)                                                                  # mouth
    if expr in ("happy",):
        ctx.arc(m[0], m[1] + 1, 4.0, 0.2, math.pi - 0.2)
        ctx.stroke()
    elif expr == "laugh":
        ctx.arc(m[0], m[1], 5.0, 0, math.pi)
        ctx.close_path()
        ctx.fill()
    elif expr in ("sad", "worried"):
        ctx.arc(m[0], m[1] + 4, 3.8, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()
    elif expr == "shocked":
        ctx.arc(m[0], m[1], 3.4, 0, 2 * math.pi)
        ctx.fill()
    elif expr in ("determined", "angry"):
        ctx.move_to(m[0] - 4, m[1])
        ctx.line_to(m[0] + 4, m[1])
        ctx.stroke()
    elif expr == "sleep":
        ctx.arc(m[0], m[1], 2.2, 0, 2 * math.pi)
        ctx.stroke()
    else:
        ctx.move_to(m[0] - 3, m[1])
        ctx.line_to(m[0] + 3, m[1])
        ctx.stroke()
    ctx.restore()


def wk(x, t, lean=0.08, hip=71.0):
    return B.walker(x, t, hip=hip, lean=lean, off=0.0)


def hero(ctx, p, t, expr="neutral"):
    dc(ctx, p, "A", t)
    face(ctx, p, expr, t)


def other(ctx, p, t, skin, expr="neutral"):
    dc(ctx, p, "E", t, skin=skin)
    face(ctx, p, expr, t, "E")


# ----------------------------------------------------------------------------------------------------------- backdrops
def corridor(ctx, t, board=None):
    g = cairo.LinearGradient(0, 0, 0, FLOOR)
    g.add_color_stop_rgb(0, 0.70, 0.80, 0.86)
    g.add_color_stop_rgb(1, 0.82, 0.88, 0.90)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, FLOOR)
    ctx.fill()
    for i in range(0, W, 120):                                                         # ceiling lights
        ctx.set_source_rgba(1, 1, 0.92, 0.9)
        ctx.rectangle(i + 20, 0, 80, 18)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (i + 60, 30), 120, (255, 245, 210), 0.12)
        ctx.restore()
    cols = [(0.20, 0.52, 0.62), (0.26, 0.46, 0.72), (0.22, 0.58, 0.55)]
    for i in range(0, W + 120, 110):                                                   # lockers
        c = cols[(i // 110) % 3]
        ctx.set_source_rgb(*c)
        ctx.rectangle(i, 330, 104, FLOOR - 330)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.2)
        ctx.rectangle(i + 100, 330, 4, FLOOR - 330)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.35)
        for q in range(5):
            ctx.rectangle(i + 22, 360 + q * 12, 58, 4)
            ctx.fill()
        ctx.set_source_rgb(0.95, 0.9, 0.7)
        ctx.arc(i + 84, 520, 5, 0, 2 * math.pi)
        ctx.fill()
    gf = cairo.LinearGradient(0, FLOOR, 0, H)
    gf.add_color_stop_rgb(0, 0.80, 0.76, 0.68)
    gf.add_color_stop_rgb(1, 0.52, 0.48, 0.42)
    ctx.set_source(gf)
    ctx.rectangle(0, FLOOR, W, H - FLOOR)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.18)
    for i in range(0, W, 160):
        ctx.rectangle(i, FLOOR, 4, H - FLOOR)
        ctx.fill()


def park(ctx, t, sun=0.6):
    g = cairo.LinearGradient(0, 0, 0, FLOOR)
    g.add_color_stop_rgb(0, 0.46, 0.72, 0.94)
    g.add_color_stop_rgb(0.7, 0.98, 0.80, 0.60)
    g.add_color_stop_rgb(1, 1.0, 0.70, 0.45)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, FLOOR)
    ctx.fill()
    ctx.set_source_rgb(1.0, 0.92, 0.65)
    ctx.arc(1500, FLOOR - 220, 90, 0, 2 * math.pi)
    ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (1500, FLOOR - 220), 420, (255, 210, 130), 0.5)
    ctx.restore()
    for k, (hx, hh, cc) in enumerate(((200, 200, (0.45, 0.62, 0.62)), (700, 280, (0.40, 0.58, 0.58)), (1250, 230, (0.43, 0.60, 0.60)), (1800, 300, (0.38, 0.55, 0.56)))):
        ctx.set_source_rgb(*cc)
        ctx.move_to(hx - 420, FLOOR - 40)
        ctx.curve_to(hx - 200, FLOOR - hh - 40, hx + 200, FLOOR - hh - 40, hx + 420, FLOOR - 40)
        ctx.close_path()
        ctx.fill()
    for tx in (140, 520, 1180, 1680):                                                  # trees
        ctx.set_source_rgb(0.40, 0.26, 0.15)
        ctx.rectangle(tx - 14, FLOOR - 220, 28, 220)
        ctx.fill()
        for q, (dx, dy, r) in enumerate(((0, -270, 110), (-70, -220, 80), (70, -220, 80))):
            ctx.set_source_rgb(0.22 + 0.05 * q, 0.55 - 0.04 * q, 0.28)
            ctx.arc(tx + dx, FLOOR + dy, r, 0, 2 * math.pi)
            ctx.fill()
    gg = cairo.LinearGradient(0, FLOOR - 40, 0, H)
    gg.add_color_stop_rgb(0, 0.42, 0.74, 0.34)
    gg.add_color_stop_rgb(1, 0.22, 0.52, 0.26)
    ctx.set_source(gg)
    ctx.rectangle(0, FLOOR - 40, W, H - FLOOR + 40)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.2)                                                  # pitch lines
    ctx.set_line_width(5)
    ctx.move_to(1180, FLOOR)
    ctx.line_to(1100, H)
    ctx.move_to(1180, FLOOR)
    ctx.line_to(1900, FLOOR)
    ctx.stroke()
    ctx.set_source_rgb(0.95, 0.95, 0.95)                                               # the goal
    ctx.set_line_width(8)
    ctx.move_to(1780, FLOOR)
    ctx.line_to(1780, FLOOR - 170)
    ctx.line_to(1900, FLOOR - 170)
    ctx.line_to(1900, FLOOR)
    ctx.stroke()
    ctx.set_source_rgb(0.50, 0.32, 0.18)                                               # the bench
    ctx.rectangle(690, FLOOR - 52, 300, 16)
    ctx.rectangle(690, FLOOR - 140, 300, 14)
    ctx.rectangle(700, FLOOR - 140, 12, 88)
    ctx.rectangle(968, FLOOR - 140, 12, 88)
    ctx.rectangle(710, FLOOR - 36, 12, 36)
    ctx.rectangle(960, FLOOR - 36, 12, 36)
    ctx.fill()


def library(ctx, t, tod=0.0):
    g = cairo.LinearGradient(0, 0, 0, FLOOR)
    g.add_color_stop_rgb(0, 0.24, 0.17, 0.12)
    g.add_color_stop_rgb(1, 0.36, 0.24, 0.15)
    ctx.set_source(g)
    ctx.rectangle(0, 0, W, FLOOR)
    ctx.fill()
    for sx in range(-40, W, 360):                                                      # shelves
        ctx.set_source_rgb(0.20, 0.12, 0.07)
        ctx.rectangle(sx, 60, 320, FLOOR - 60)
        ctx.fill()
        for r in range(5):
            ctx.set_source_rgb(0.12, 0.07, 0.04)
            ctx.rectangle(sx + 8, 120 + r * 130, 304, 8)
            ctx.fill()
            bx = sx + 12.0
            for i in range(11):
                bw = 18 + 14 * hn(i + r * 11 + sx)
                bh = 80 + 36 * hn(i * 3 + r + sx)
                c = [(0.80, 0.28, 0.26), (0.95, 0.74, 0.28), (0.28, 0.60, 0.72), (0.45, 0.70, 0.46), (0.75, 0.50, 0.30), (0.55, 0.40, 0.75)][(i + r) % 6]
                ctx.set_source_rgb(*c)
                ctx.rectangle(bx, 120 + r * 130 - bh + 6, bw, bh)
                ctx.fill()
                bx += bw + 3
                if bx > sx + 300:
                    break
    sky = [(0.60, 0.80, 0.98), (1.0, 0.62, 0.38), (0.08, 0.10, 0.30)][int(tod) % 3]
    ctx.set_source_rgb(*sky)                                                           # a tall arch window with a light shaft
    ctx.move_to(780, 460)
    ctx.line_to(780, 200)
    ctx.curve_to(780, 90, 1140, 90, 1140, 200)
    ctx.line_to(1140, 460)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 0.94, 0.8, 0.16)
    ctx.move_to(780, 460)
    ctx.line_to(1140, 460)
    ctx.line_to(1500, FLOOR)
    ctx.line_to(420, FLOOR)
    ctx.close_path()
    ctx.fill()
    gf = cairo.LinearGradient(0, FLOOR, 0, H)
    gf.add_color_stop_rgb(0, 0.40, 0.26, 0.15)
    gf.add_color_stop_rgb(1, 0.20, 0.12, 0.07)
    ctx.set_source(gf)
    ctx.rectangle(0, FLOOR, W, H - FLOOR)
    ctx.fill()
    ctx.set_source_rgb(0.68, 0.44, 0.22)                                               # the long table
    ctx.rectangle(560, DESK_TOP, 1000, 16)
    ctx.fill()
    ctx.set_source_rgb(0.48, 0.30, 0.15)
    ctx.rectangle(580, DESK_TOP + 16, 22, FLOOR - DESK_TOP - 16)
    ctx.rectangle(1500, DESK_TOP + 16, 22, FLOOR - DESK_TOP - 16)
    ctx.rectangle(560, DESK_TOP + 16, 1000, 30)
    ctx.fill()
    for lx in (900, 1300):                                                             # green banker lamps
        ctx.set_source_rgb(0.12, 0.40, 0.26)
        ctx.move_to(lx - 40, DESK_TOP - 70)
        ctx.line_to(lx + 40, DESK_TOP - 70)
        ctx.line_to(lx + 22, DESK_TOP - 100)
        ctx.line_to(lx - 22, DESK_TOP - 100)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgb(0.2, 0.2, 0.2)
        ctx.rectangle(lx - 3, DESK_TOP - 70, 6, 70)
        ctx.fill()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (lx, DESK_TOP - 40), 240, (255, 225, 140), 0.22)
        ctx.restore()
    for i in range(30):                                                                # dust motes in the light
        u = (t * 0.1 + hn(i)) % 1.0
        ctx.set_source_rgba(1, 0.95, 0.8, 0.5)
        ctx.arc(780 + 500 * hn(i + 5) + 30 * math.sin(t + i), 200 + 600 * u, 2.2, 0, 2 * math.pi)
        ctx.fill()


def void(ctx, t):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.05, 0.04, 0.16)
    g.add_color_stop_rgb(0.7, 0.16, 0.09, 0.30)
    g.add_color_stop_rgb(1, 0.24, 0.12, 0.38)
    ctx.set_source(g)
    ctx.paint()
    for i in range(90):
        ctx.set_source_rgba(1, 1, 1, 0.25 + 0.5 * hn(i + 3))
        ctx.arc(W * hn(i), 520 * hn(i + 50), 1.0 + 1.6 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (1000, FLOOR - 40), 900, (140, 80, 255), 0.22)
    ctx.restore()
    gf = cairo.LinearGradient(0, FLOOR, 0, H)
    gf.add_color_stop_rgb(0, 0.22, 0.14, 0.40)
    gf.add_color_stop_rgb(1, 0.08, 0.05, 0.18)
    ctx.set_source(gf)
    ctx.rectangle(0, FLOOR, W, H - FLOOR)
    ctx.fill()
    ctx.set_source_rgba(0.75, 0.55, 1.0, 0.8)
    ctx.set_line_width(3)
    ctx.move_to(0, FLOOR)
    ctx.line_to(W, FLOOR)
    ctx.stroke()
    ctx.set_source_rgba(0.75, 0.55, 1.0, 0.25)                                         # a glowing grid on the floor
    for i in range(-10, 30):
        ctx.move_to(W / 2 + (i - 10) * 70, FLOOR)
        ctx.line_to(W / 2 + (i - 10) * 330, H)
    for j in range(1, 5):
        ctx.move_to(0, FLOOR + j * j * 16)
        ctx.line_to(W, FLOOR + j * j * 16)
    ctx.stroke()
    for i in range(24):                                                                # floating motes
        u = (t * 0.05 + hn(i)) % 1.0
        ctx.set_source_rgba(0.9, 0.8, 1.0, 0.5)
        ctx.arc(W * hn(i + 7) + 20 * math.sin(t * 0.8 + i), FLOOR - 560 * u, 2.4, 0, 2 * math.pi)
        ctx.fill()


# ----------------------------------------------------------------------------------------------------------- props
def notebook(ctx, x, t, writing=True, t0=0.0, lines=6, pen_x=None):
    """an open notebook on the desk; the ink lines grow as the pen moves"""
    y = DESK_TOP
    ctx.set_source_rgb(0.97, 0.95, 0.88)
    ctx.move_to(x - 70, y)
    ctx.line_to(x + 70, y)
    ctx.line_to(x + 80, y - 14)
    ctx.line_to(x - 60, y - 14)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.80, 0.35, 0.30)
    ctx.rectangle(x - 74, y - 4, 150, 6)
    ctx.fill()
    ctx.set_source_rgba(0.15, 0.18, 0.40, 0.85)
    ctx.set_line_width(1.6)
    n = (t - t0) * 1.0
    for k in range(lines):
        f = clamp(n - k)
        if f <= 0:
            break
        yy = y - 3 - 2.0 * k
        ctx.move_to(x - 52 + 3 * k, yy)
        for s in range(int(14 * f) + 1):
            ctx.line_to(x - 52 + 3 * k + s * 7 + 2.0, yy - 1.0 * (s % 2))
        ctx.stroke()


def writing_pose(x, t, t0=0.0, lean=0.55):
    """seated and bent over the page: the pen hand sweeps slowly along a line with tiny jitters, lifts, and returns; the other hand holds the page"""
    n = (t - t0) * 1.0
    f = n - math.floor(n)
    sweep = 36.0
    base = x + 62.0
    if f < 0.82:
        hx = base + sweep * (f / 0.82) + 1.2 * math.sin(t * 31.0)
        lift = 0.0
    else:
        u = (f - 0.82) / 0.18
        hx = base + sweep - sweep * u
        lift = 10.0 * math.sin(math.pi * u)
    hy = DESK_TOP - 20.0 - lift + 1.2 * math.sin(t * 27.0)
    p = seat_pose(x, t, lean=lean, hand=(hx, hy), hands2=(x + 52.0, DESK_TOP - 8.0))
    return p, (hx, hy)


def draw_pen(ctx, h, ang=0.62):
    """the pen is held pointing down-forward; the nib touches the page"""
    ctx.save()
    ctx.translate(h[0], h[1])
    ctx.rotate(ang)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.08, 0.08, 0.30)
    ctx.set_line_width(4.6)
    ctx.move_to(-18, 0)
    ctx.line_to(20, 0)
    ctx.stroke()
    ctx.set_source_rgb(0.95, 0.75, 0.2)
    ctx.set_line_width(3.2)
    ctx.move_to(20, 0)
    ctx.line_to(26, 0)
    ctx.stroke()
    ctx.restore()


def box2(ctx, x, y, lid=0.0, lock=False, shake=0.0):
    """lid: 0 = wide open (rotated back), 1 = closed.  the back half is drawn first, the front plank after the phone"""
    ctx.save()
    ctx.translate(x + shake * 3 * math.sin(ctx_t[0] * 55), y)
    ctx.set_source_rgb(0.40, 0.25, 0.12)
    ctx.rectangle(-72, -86, 144, 86)
    ctx.fill()
    ctx.restore()


ctx_t = [0.0]


def box_front(ctx, x, y, lid=0.0, lock=False, shake=0.0):
    ctx.save()
    ctx.translate(x + shake * 3 * math.sin(ctx_t[0] * 55), y)
    ctx.set_source_rgb(0.58, 0.38, 0.19)
    ctx.rectangle(-72, -62, 144, 62)
    ctx.fill()
    ctx.set_source_rgb(0.38, 0.24, 0.12)
    ctx.rectangle(-72, -62, 144, 7)
    ctx.rectangle(-72, -8, 144, 8)
    ctx.rectangle(-10, -62, 20, 62)
    ctx.fill()
    ctx.save()                                                                          # the lid hinged at the back
    ctx.translate(72, -62)
    ctx.rotate(-(1.0 - lid) * 1.9)
    ctx.set_source_rgb(0.64, 0.43, 0.22)
    ctx.rectangle(-144, -24, 144, 24)
    ctx.fill()
    ctx.set_source_rgb(0.38, 0.24, 0.12)
    ctx.rectangle(-144, -24, 144, 5)
    ctx.fill()
    ctx.restore()
    if lock:
        ctx.set_source_rgb(0.96, 0.76, 0.26)
        ea.rrect(ctx, -15, -72, 30, 26, 4)
        ctx.fill()
        ctx.set_line_width(5)
        ctx.arc(0, -76, 11, math.pi, 2 * math.pi)
        ctx.stroke()
    ctx.restore()


def checklist_tick(ctx, x, y, t0, t):
    u = smoothstep((t - t0) / 0.25)
    if u <= 0:
        return
    ctx.set_source_rgba(0.3, 0.9, 0.5, u)
    ctx.set_line_width(14)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x - 36, y)
    ctx.line_to(x - 10, y + 28 * u)
    ctx.line_to(x + 40, y - 36 * u)
    ctx.stroke()


def pose_hold(p, hand, ox=0.0):
    q = dict(p)
    q["arms"] = "given"
    return q


# ----------------------------------------------------------------------------------------------------------- scene 1: the results board (0-6.5)
def scene_corr(ctx, tl):
    use_cam(ctx, tl, [(0.0, 1130, 560, 2.0, 1130, 540, 2.3), (2.4, 1000, 640, 2.6, 1000, 640, 2.8), (3.6, 1100, 650, 2.2, 1500, 650, 2.2)])
    corridor(ctx, tl)
    # the notice board with the results sheet and the stamps
    ctx.set_source_rgb(0.68, 0.50, 0.30)
    ctx.rectangle(1090, 150, 520, 400)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.97, 0.92)
    ctx.rectangle(1130, 180, 440, 340)
    ctx.fill()
    text(ctx, "FINAL EXAM RESULTS", 1350, 228, 34, (60, 60, 80), 1.0, "c", False, "cond", 2.0)
    for r in range(6):
        ctx.set_source_rgba(0.25, 0.25, 0.4, 0.5)
        ctx.rectangle(1160, 262 + r * 36, 120, 6)
        ctx.rectangle(1480, 262 + r * 36, 60, 6)
        ctx.fill()
    for i, (ts, ang, yy) in enumerate(((0.35, -0.16, 340.0), (2.0, 0.14, 430.0))):
        k = clamp((tl - ts) / 0.12)
        if k > 0:
            sc = lerp(2.6, 1.0, k * k)
            ctx.save()
            ctx.translate(1350, yy)
            ctx.rotate(ang)
            ctx.scale(sc, sc)
            ctx.set_source_rgba(0.85, 0.10, 0.12, 0.95 * min(1.0, k * 1.5))
            ctx.set_line_width(8)
            ea.rrect(ctx, -100, -36, 200, 72, 8)
            ctx.stroke()
            text(ctx, "FAIL", 0, 22, 66, (216, 26, 30), min(1.0, k * 1.5), "c", False, "cond", 5.0)
            ctx.restore()
        u = tl - ts
        if 0 <= u < 0.35:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (1350, yy), 260 * (0.3 + u * 2.5), (255, 220, 160), 0.7 * (1 - u / 0.35))
            ctx.restore()
    # the grey classmates laugh AFTER the second stamp
    for i in range(3):
        x = (400.0 - 170.0 * i + 210.0 * (tl - 2.2)) if tl > 2.2 else -300.0
        q = wk(x, tl)
        dc(ctx, q, "E", tl, flat=(120, 126, 142))
        if tl > 2.8 and -50 < x < 1900:
            bubble(ctx, x + 10, FLOOR - 250, "HA HA", 2.8 + 0.2 * i, 6.0, tl, tail=(0.0, 36.0), size=28)
    # our student: shocked at the first stamp, crushed at the second, then walks off
    if tl < 3.6:
        sad = smoothstep((tl - 1.8) / 1.2)
        p = standing(930.0, tl, lean=lerp(0.02, 0.30, sad), arms="hang")
        hero(ctx, p, tl, "shocked" if tl < 1.4 else "sad")
    else:
        x = 930.0 + 150.0 * (tl - 3.6)
        p = wk(x, tl, lean=0.14, hip=68.0)
        hero(ctx, p, tl, "sad")


# ----------------------------------------------------------------------------------------------------------- scene 2: home, the calendar, one chance (6.5-11)
def scene_home(ctx, tl):
    use_cam(ctx, tl, [(6.5, 1050, 640, 2.6, 1050, 640, 2.9), (7.8, 800, 330, 3.1, 800, 330, 3.6), (9.2, 1000, 650, 2.6, 1000, 650, 3.0)])
    room(ctx, tl, "night", dark=1.0, lamp=True)
    desk_props(ctx, tl, books=2)
    if tl < 9.2:
        hero(ctx, head_in_hands(930.0, tl), tl, "sad")
        ctx.save()                                                                      # the scholarship letter
        ctx.translate(1180, DESK_TOP - 8)
        ctx.rotate(-0.05)
        ctx.set_source_rgb(0.98, 0.97, 0.92)
        ctx.rectangle(-110, -150, 220, 150)
        ctx.fill()
        text(ctx, "LAST CHANCE", 0, -96, 30, (200, 40, 40), 1.0, "c", False, "cond", 3.0)
        text(ctx, "90 DAYS", 0, -40, 54, (40, 40, 60), 1.0, "c", False, "cond")
        ctx.restore()
    else:
        k = smoothstep((tl - 9.2) / 0.6)
        st = standing(960.0, tl, lean=0.08, arms="victory")
        p = blend_pose(head_in_hands(930.0, tl), st, k, planted=(k > 0.97))
        hero(ctx, st if k > 0.97 else p, tl, "determined")
    if tl > 7.6:                                                                        # the calendar flips to 90
        u = smoothstep((tl - 7.6) / 0.5)
        ctx.save()
        ctx.translate(800, 300)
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


# ----------------------------------------------------------------------------------------------------------- scene 3: the phone (11-33)
def scene_phone(ctx, tl):
    use_cam(ctx, tl, [(11.0, 1060, 700, 3.4, 1100, 700, 3.7), (12.6, 1060, 690, 4.6, 1070, 690, 4.9),                       # the notebook, the pen
                      (14.0, 1360, 600, 3.8, 1360, 580, 4.2),                                                              # the phone starts buzzing
                      (15.4, 1020, 640, 3.6, 1020, 640, 3.9), (16.6, 1360, 600, 3.0, 1360, 600, 3.4), (17.6, 1150, 650, 2.9, 1150, 650, 3.1),
                      (19.0, 1020, 620, 4.2, 1020, 620, 4.6), (20.2, 1150, 660, 2.8, 1000, 660, 2.8), (21.6, 880, 680, 3.0, 700, 680, 3.0),   # the carry
                      (23.0, 460, 700, 2.8, 430, 700, 2.9), (24.6, 400, 680, 2.8, 400, 680, 2.9),                          # the box: drop, lid, lock
                      (25.8, 380, 700, 3.4, 380, 700, 3.6), (27.2, 330, 660, 2.9, 300, 660, 2.9), (29.6, 230, 700, 4.0, 250, 700, 4.2), (31.2, 330, 660, 2.7, 330, 660, 2.5)])
    ctx_t[0] = tl
    room(ctx, tl, "day" if tl < 24 else "dusk", lamp=True)
    desk_props(ctx, tl, books=int(2 + 4 * prog(tl, 12, 30)))
    BOXX = 330.0
    # --- 11-14.8: he writes properly; 14-20: the phone buzzes, grows, grabs his hand
    if tl < 20.6:
        rage = smoothstep((tl - 14.0) / 4.5)
        grab = smoothstep((tl - 16.6) / 0.6) * (1.0 - smoothstep((tl - 19.6) / 0.5))
        p, pen = writing_pose(930.0, tl, t0=11.0, lean=0.30 - 0.18 * smoothstep((tl - 14.4) / 0.6))
        if grab > 0:
            hh = (lerp(pen[0], 1170.0, 0.55 * grab), lerp(pen[1], DESK_TOP - 36.0, 0.55 * grab))
            p = seat_pose(930.0, tl, lean=lerp(0.10, 0.0, grab), hand=hh)
            p["lean"] = lerp(0.10, -0.12, grab) + 0.05 * math.sin(tl * 22.0) * grab
        notebook(ctx, 1020.0, tl, t0=11.0, lines=6)
        expr = "neutral" if tl < 14.0 else ("worried" if tl < 16.6 else "angry")
        hero(ctx, p, tl, expr)
        if tl < 16.6:
            draw_pen(ctx, pen)
        ps = 1.0 + 0.35 * rage
        phone(ctx, 1360, DESK_TOP - 112, ps, tl, rage=rage, shake=0.3 + 1.6 * rage)
        if tl > 14.0:
            badges(ctx, 1360, DESK_TOP - 150, tl, amp=0.5 + 1.1 * rage)
        if grab > 0:                                                                     # the cable-tentacle drags his hand toward the phone
            ctx.set_source_rgb(0.12, 0.12, 0.18)
            ctx.set_line_width(9)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(1330, DESK_TOP - 80)
            ctx.curve_to(1300, DESK_TOP - 20, 1240, DESK_TOP + 10, p["hN"][0] + 6, p["hN"][1])
            ctx.stroke()
            bubble(ctx, 1090.0, DESK_TOP - 250.0, "JUST ONE VIDEO...", 16.8, 19.8, tl, tail=(90.0, 40.0), size=30)
    else:
        # --- 20.6-24.4: he stands, TURNS to face the box (it is on his left), and carries the phone there in both hands, walking forward (mirrored)
        xw = lerp(930.0, BOXX + 118.0, smoothstep(clamp((tl - 21.05) / 3.3)))
        if tl < 21.05:
            k = smoothstep((tl - 20.6) / 0.35)
            p = blend_pose(seat_pose(930.0, tl, lean=0.0), standing(930.0, tl, lean=0.0, arms="hang"), k)
            f = 1.0 if tl < 20.8 else math.cos(math.pi * smoothstep((tl - 20.8) / 0.25))
            ctx.save()
            ctx.translate(930.0, 0.0)
            ctx.scale(f, 1.0)
            ctx.translate(-930.0, 0.0)
            hero(ctx, p, tl, "angry")
            ctx.restore()
            phone(ctx, 1360, DESK_TOP - 112, 1.35, tl, rage=1.0, shake=2.0)
            badges(ctx, 1360, DESK_TOP - 150, tl, amp=1.2)
        else:
            xd = -xw
            p = wk(xd, tl, lean=-0.06, hip=68.0)
            sh = (p["pelvis"][0] + math.sin(p["lean"]) * 50, p["pelvis"][1] - math.cos(p["lean"]) * 50)
            P_ = (sh[0] + 32.0, sh[1] + 6.0)
            p = dict(p)
            p["arms"] = "given"
            p["hN"] = (P_[0] - 8.0, P_[1] + 18.0)
            p["hF"] = (P_[0] + 12.0, P_[1] + 4.0)
            if tl < 24.4:
                ctx.save()
                ctx.scale(-1.0, 1.0)
                hero(ctx, p, tl, "angry")
                ctx.restore()
                phone(ctx, -(P_[0] + 6), P_[1] - 6, 0.50, tl, rage=1.0, shake=2.5)
                badges(ctx, -(P_[0] + 6), P_[1] - 40, tl, n=4, spread=90.0)
    # --- 24.4-27: he lifts it over the open box, lets go; it drops in; he slams the lid; the padlock clicks
    if tl >= 24.4:
        xd = -(BOXX + 118.0)
        p = standing(xd, tl, lean=0.10, arms="given")
        sh = (p["pelvis"][0] + math.sin(0.10) * 50, p["pelvis"][1] - math.cos(0.10) * 50)
        t_drop, t_lid = 25.2, 25.9
        if tl < t_drop:
            P_ = (BOXX + 40.0, FLOOR - 190.0 + 20.0 * math.sin(tl * 40))
            p["hN"] = (-(P_[0] + 26.0), P_[1] + 14.0)
            p["hF"] = (-(P_[0] + 40.0), P_[1] - 4.0)
        elif tl < t_lid:
            p["hN"] = (-(BOXX + 70.0), FLOOR - 170.0 + 40.0 * smoothstep((tl - t_drop) / 0.4))
            p["hF"] = (-(BOXX + 84.0), FLOOR - 160.0)
        elif tl < 28.2:
            k = smoothstep((tl - t_lid) / 0.25)
            p["hN"] = (-(BOXX + lerp(80.0, 50.0, k)), FLOOR - lerp(130.0, 90.0, k))
            p["hF"] = (-(BOXX + lerp(94.0, 70.0, k)), FLOOR - lerp(120.0, 86.0, k))
        elif tl < 30.2:                                                                  # he tosses the key to his sister (the hand points at her)
            k = smoothstep((tl - 28.2) / 0.4)
            p["hN"] = (sh[0] + lerp(10.0, 52.0, k), sh[1] + lerp(40.0, 4.0, k))
            p["hF"] = (sh[0] + 8.0, sh[1] + 30.0)
        else:
            p["hN"] = (sh[0] + 6.0, sh[1] + 48.0)
            p["hF"] = (sh[0] + 2.0, sh[1] + 50.0)
        # the box (back), the phone, then the front plank so the phone sinks INTO the box
        box2(ctx, BOXX, FLOOR, 0.0)
        if tl < t_lid:
            if tl < t_drop:
                py = FLOOR - 190.0 + 20.0 * math.sin(tl * 40)
            else:
                q = clamp((tl - t_drop) / 0.5)
                py = lerp(FLOOR - 190.0, FLOOR - 40.0, q * q)
            ctx.save()
            ctx.rectangle(0, 0, W, FLOOR - 60.0 if tl >= t_drop + 0.2 else H)
            ctx.clip()
            phone(ctx, BOXX + 20, py, 0.50 * (1 - 0.25 * clamp((tl - t_drop) / 0.5)), tl, rage=1.0, shake=2.0 if tl > t_drop + 0.4 else 2.5)
            ctx.restore()
        lid = smoothstep((tl - t_lid) / 0.25)
        box_front(ctx, BOXX, FLOOR, lid=lid, lock=(tl > t_lid + 0.35), shake=(1.0 if tl > t_lid + 0.3 and tl < 27.4 else 0.0))
        if tl < t_lid:
            pass
        if t_lid <= tl < t_lid + 0.3:                                                    # the slam
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (BOXX, FLOOR - 40), 190 * ((tl - t_lid) / 0.3 + 0.3), (255, 230, 170), 0.7)
            ctx.restore()
        if tl > t_lid + 0.35:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            u2 = tl - t_lid - 0.35
            radial(ctx, (BOXX, FLOOR - 76), 100 * max(0.0, 1.0 - u2 / 0.5), (255, 220, 120), 0.9)
            ctx.restore()
        ctx.save()
        ctx.scale(-1.0, 1.0)
        hero(ctx, p, tl, "determined" if tl < t_lid + 0.4 else "happy")
        ctx.restore()
    # --- 27.2-33: the sister waits at the door; he gives her the key; she hides it; a tick
    if tl > 26.6:
        s = standing(150.0, tl, arms="swing")
        s["arms"] = "given"
        pk = smoothstep((tl - 29.0) / 1.0)
        s["hN"] = (150.0 + 36.0 + 24 * pk, FLOOR - 118.0)
        s["hF"] = (150.0 + 30.0, FLOOR - 108.0)
        if tl > 31.2:
            s["hN"] = (150.0 + 40.0, FLOOR - 190.0)
            s["hF"] = (150.0 + 30.0, FLOOR - 120.0)
        draw_small(ctx, s, "E", tl, 0.74, 150.0, FLOOR, skin=(250, 214, 200))
        face_s = dict(s)
        if 28.6 < tl < 31.0:
            q = smoothstep((tl - 28.6) / 1.6)
            key(ctx, lerp(BOXX + 80, 190.0, q), lerp(FLOOR - 100, FLOOR - 104, q) - 90.0 * math.sin(math.pi * q), 1.0, ang=q * 6.0)
        elif 31.0 <= tl < 32.0:
            key(ctx, 190.0, FLOOR - 104, 1.0 - (tl - 31.0), 0.4)
        # a piggy bank on the shelf: the key goes in
        ctx.set_source_rgb(0.95, 0.55, 0.65)
        ctx.arc(300.0, FLOOR - 250.0, 26, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.1, 0.1, 0.1)
        ctx.rectangle(292, FLOOR - 278, 16, 4)
        ctx.fill()
    checklist_tick(ctx, 1000.0, 330.0, 31.6, tl) if tl > 31.6 else None
    if tl > 31.6:
        u = smoothstep((tl - 31.6) / 0.3)
        text(ctx, "OBSTACLE 1", 1000.0, 260.0, 48, (255, 255, 255), u, "c", True, "cond", 4.0)


# ----------------------------------------------------------------------------------------------------------- scene 4: the park (33-45)
def scene_park(ctx, tl):
    use_cam(ctx, tl, [(33.0, 900, 640, 2.0, 900, 640, 2.2), (35.0, 1450, 640, 2.0, 1380, 640, 2.0), (36.6, 960, 660, 3.2, 960, 660, 3.5), (37.8, 960, 680, 3.6, 960, 680, 4.0),
                      (39.0, 1300, 640, 2.2, 1100, 640, 2.2), (40.4, 800, 640, 2.4, 1000, 640, 2.4), (42.4, 900, 660, 3.2, 900, 660, 3.5), (44.0, 920, 650, 2.6, 920, 650, 2.4)])
    park(ctx, tl)
    # the friends play football; the ball rolls to him; they wave him over
    bx = 1500.0 - 520.0 * smoothstep((tl - 35.2) / 1.6) if tl < 39.0 else 980.0 + 0.0
    by = FLOOR - 16.0 - 100.0 * abs(math.sin(tl * 4.0)) * (1 - smoothstep((tl - 35.2) / 1.6))
    if tl > 38.2:
        k = smoothstep((tl - 38.2) / 0.5)
        bx, by = lerp(980.0, 1500.0, smoothstep((tl - 38.2) / 0.8)) if tl < 39.2 else 1500.0, FLOOR - 16.0 - 160.0 * math.sin(math.pi * clamp((tl - 38.2) / 1.0))
    for i, tcol in enumerate(B.FRIEND_TINTS):
        fx = 1380.0 + 120.0 * i + 30.0 * math.sin(tl * 2.0 + i)
        if tl < 39.5:
            q = wk(fx, tl)
            if 35.4 < tl < 38.4:
                q = standing(fx, tl, arms="victory")
        else:
            q = standing(fx, tl, arms="swing")
        other(ctx, q, tl, tcol, "happy" if tl > 35.2 else "neutral")
    ctx.set_source_rgb(0.98, 0.98, 0.98)
    ctx.arc(bx, by, 17, 0, 2 * math.pi)
    ctx.fill()
    ctx.set_source_rgb(0.1, 0.1, 0.1)
    ctx.arc(bx, by, 17, 0, 2 * math.pi)
    ctx.stroke()
    for q in range(3):
        ctx.arc(bx + 7 * math.cos(q * 2.1 + tl * 6), by + 7 * math.sin(q * 2.1 + tl * 6), 3.5, 0, 2 * math.pi)
        ctx.fill()
    bubble(ctx, 1460.0, FLOOR - 330.0, "COME PLAY!", 36.0, 38.4, tl, tail=(-30.0, 36.0), size=34)
    # our student on the bench, book on his lap
    if tl < 38.6:
        p = seat_pose(790.0, tl, lean=0.24, hand=(850.0, FLOOR - 82.0), hands2=(824.0, FLOOR - 78.0))
        look = smoothstep((tl - 36.0) / 0.8)
        p["lean"] = lerp(0.24, 0.02, look)
        p["hN"] = (850.0, FLOOR - 82.0)
        hero(ctx, p, tl, "worried" if tl > 36.4 else "neutral")
        if tl < 38.6:
            ctx.set_source_rgb(0.25, 0.45, 0.75)                                          # the book on his knees
            ctx.save()
            ctx.translate(850.0, FLOOR - 80.0)
            ctx.rotate(-0.25)
            ctx.rectangle(-30, -8, 60, 12)
            ctx.fill()
            ctx.restore()
        if 37.4 < tl < 38.6:
            ctx.save()
            ctx.translate(870.0, FLOOR - 360.0)
            text(ctx, "NOT NOW", 0, 0, 52, (255, 255, 255), smoothstep((tl - 37.4) / 0.2), "c", True, "cond", 3.0)
            ctx.restore()
    else:
        p = seat_pose(790.0, tl, lean=0.26, hand=(850.0, FLOOR - 82.0), hands2=(824.0, FLOOR - 78.0))
        hero(ctx, p, tl, "determined" if tl < 41.0 else "happy")
        ctx.set_source_rgb(0.25, 0.45, 0.75)
        ctx.save()
        ctx.translate(850.0, FLOOR - 80.0)
        ctx.rotate(-0.25)
        ctx.rectangle(-30, -8, 60, 12)
        ctx.fill()
        ctx.restore()
    # the classmate arrives: glasses, a stack of books, a gold star on her shirt - and a clear invitation
    if tl > 39.8:
        u = clamp((tl - 39.8) / 2.4)
        x = lerp(380.0, 880.0, u) if tl < 42.2 else 880.0
        if tl < 42.2:
            q = wk(x, tl)
        else:
            q = seat_pose(880.0, tl, lean=0.18, hand=(940.0, FLOOR - 84.0), hands2=(920.0, FLOOR - 80.0))
        other(ctx, q, tl, (250, 214, 200), "happy" if tl > 42.4 else "neutral")
        glasses(ctx, q)
        B.pony(ctx, q)
        pel, lean = q["pelvis"], q["lean"]
        N = (pel[0] + math.sin(lean) * 55, pel[1] - math.cos(lean) * 55)
        sc = (N[0] - math.sin(lean) * 10 + math.cos(lean) * 6, N[1] + math.cos(lean) * 20)
        ctx.set_source_rgb(1.0, 0.82, 0.2)                                                # the gold star badge
        for k in range(5):
            a1 = -math.pi / 2 + k * 2 * math.pi / 5
            a2 = a1 + math.pi / 5
            ctx.line_to(sc[0] + 9 * math.cos(a1), sc[1] + 9 * math.sin(a1))
            ctx.line_to(sc[0] + 4 * math.cos(a2), sc[1] + 4 * math.sin(a2))
        ctx.close_path()
        ctx.fill()
        if tl < 42.2:
            ctx.set_source_rgb(0.9, 0.35, 0.3)                                            # books in her arms
            ctx.rectangle(x + 30, q["pelvis"][1] - 70, 46, 12)
            ctx.fill()
            ctx.set_source_rgb(0.3, 0.6, 0.8)
            ctx.rectangle(x + 32, q["pelvis"][1] - 82, 42, 12)
            ctx.fill()
        bubble(ctx, 880.0, FLOOR - 330.0, "STUDY TOGETHER?", 42.4, 43.9, tl, tail=(0.0, 36.0), size=32)
        bubble(ctx, 780.0, FLOOR - 310.0, "YES!", 43.5, 44.9, tl, tail=(0.0, 36.0), size=36)


# ----------------------------------------------------------------------------------------------------------- scene 5: the library montage (45-56)
def scene_lib(ctx, tl):
    shots = [(45.0, 1010, 700, 4.2, 1030, 700, 4.5), (46.4, 1400, 640, 3.0, 1400, 640, 3.3), (47.6, 1030, 560, 2.6, 1030, 560, 2.9), (48.8, 1150, 700, 3.8, 1150, 700, 4.1),
             (50.0, 1000, 660, 3.0, 1100, 660, 3.0), (51.2, 1000, 660, 2.8, 1000, 660, 3.0), (52.4, 1150, 640, 3.2, 1150, 640, 3.5), (53.6, 1100, 640, 2.8, 1100, 640, 3.1),
             (54.8, 1100, 650, 2.6, 1100, 650, 2.4)]
    use_cam(ctx, tl, shots)
    ctx_t[0] = tl
    tod = int((tl - 45.0) / 1.3)
    library(ctx, tl, tod=tod)
    desk_props(ctx, tl, books=6 + int((tl - 45) * 0.6), chair_x=930.0)
    # both write; flashcards fly between them; the pages of the calendar fall; they cheer at the end
    for who, x, expr in (("hero", 930.0, "determined"), ("her", 1190.0, "happy")):
        if tl < 54.6:
            p, pen = writing_pose(x, tl, t0=45.0 + (0.4 if who == "her" else 0.0), lean=0.28)
        else:
            p, pen = standing(x + 20.0, tl, arms="victory"), None
        if who == "hero":
            hero(ctx, p, tl, expr)
        else:
            other(ctx, p, tl, (250, 214, 200), expr)
            glasses(ctx, p)
            B.pony(ctx, p)
        if pen is not None:
            draw_pen(ctx, pen)
    notebook(ctx, 1020.0, tl, t0=45.0, lines=6)
    notebook(ctx, 1280.0, tl, t0=45.4, lines=6)
    for i in range(10):
        u = ((tl * 3.4 + i / 10) % 1.0)
        if 46.2 <= tl < 51.4:
            x = lerp(1250.0, 980.0, u) if i % 2 else lerp(980.0, 1250.0, u)
            y = DESK_TOP - 150.0 - 140.0 * math.sin(math.pi * u)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(u * 6.0 * (1 if i % 2 else -1))
            ctx.set_source_rgb(0.99, 0.97, 0.86)
            ctx.rectangle(-24, -16, 48, 32)
            ctx.fill()
            ctx.set_source_rgba(0.2, 0.2, 0.35, 0.7)
            ctx.rectangle(-18, -8, 24, 3)
            ctx.rectangle(-18, 0, 32, 3)
            ctx.fill()
            ctx.restore()
    if 50.0 <= tl < 53.8:                                                                   # the days tear off, fast
        for i in range(8):
            u = ((tl - 50.0) * 3.5 + i * 0.5) % 3.5 / 3.5
            ctx.save()
            ctx.translate(1000 + 14 * i, 220 + 460 * u * u)
            ctx.rotate(0.6 * u * (1 if i % 2 else -1))
            ctx.set_source_rgba(0.98, 0.97, 0.92, 1.0 - u)
            ctx.rectangle(-60, -75, 120, 150)
            ctx.fill()
            ctx.restore()
        text(ctx, str(day_of(tl)), 1050, 330, 100, (255, 255, 255), 0.9, "c", True, "cond")


# ----------------------------------------------------------------------------------------------------------- scene 6: the wall in the void (56-84)
WALL_X0, WALL_COLS, WALL_ROWS = 1100.0, 6, 6
BW, BH = 133.0, 130.0
TOPICS = ["ALGEBRA", "FORCES", "LIMITS", "ENERGY", "VECTORS", "WAVES", "LOGS", "CELLS", "ATOMS", "GRAPHS", "MOLES", "TRIG", "ORBITS", "PROOFS", "RATES", "LAWS", "ACIDS", "STATS"]
T_CRACK, T_BURST, T_TEACH0, T_CLIMB = 62.0, 63.6, 66.0, 76.8
STAIR_X0, STAIR_W, STAIR_H, N_STEPS = 1420.0, 50.0, 30.0, 9


def stair_y(x):
    k = int((x - STAIR_X0) // STAIR_W)
    if x < STAIR_X0:
        return FLOOR
    return FLOOR - STAIR_H * min(N_STEPS, k + 1)


def brick_pos(i):
    r, c = divmod(i, WALL_COLS)
    start = (WALL_X0 + c * BW + BW / 2, 40.0 + r * BH + BH / 2)
    step = min(N_STEPS - 1, i // 4)
    end = (STAIR_X0 + step * STAIR_W + STAIR_W / 2, FLOOR - STAIR_H * step - 14.0 * (i % 4) - 7.0)
    return start, end


def scene_void(ctx, tl):
    use_cam(ctx, tl, [(56.0, 1000, 540, 1.0, 1000, 540, 1.15), (58.6, 1060, 640, 2.6, 1060, 640, 2.9), (60.4, 1400, 400, 1.8, 1400, 400, 2.1), (61.6, 1060, 660, 2.8, 1060, 660, 3.0),
                      (62.6, 1400, 480, 1.4, 1400, 480, 1.8), (64.0, 1400, 540, 1.2, 1400, 580, 1.5), (65.8, 1200, 640, 2.2, 1200, 640, 2.4),
                      (67.8, 1420, 660, 3.6, 1420, 660, 3.8), (69.6, 1150, 660, 2.8, 1150, 660, 3.0), (71.2, 1300, 640, 2.2, 1300, 640, 2.4), (72.8, 1180, 640, 3.0, 1180, 640, 3.2),
                      (74.4, 1450, 640, 2.0, 1450, 640, 2.2), (76.4, 1560, 600, 1.7, 1700, 520, 1.9), (80.4, 1780, 440, 2.6, 1780, 440, 2.9)])
    void(ctx, tl)
    # a small desk with the rubber duck, on a platform
    ctx.set_source_rgb(0.72, 0.48, 0.26)
    ctx.rectangle(980, DESK_TOP, 560, 16)
    ctx.fill()
    ctx.set_source_rgb(0.52, 0.33, 0.17)
    ctx.rectangle(996, DESK_TOP + 16, 26, FLOOR - DESK_TOP - 16)
    ctx.rectangle(1500, DESK_TOP + 16, 26, FLOOR - DESK_TOP - 16)
    ctx.fill()
    ctx.set_source_rgb(0.26, 0.17, 0.10)
    ctx.rectangle(868, FLOOR - 46, 120, 10)
    ctx.rectangle(918, FLOOR - 36, 10, 36)
    ctx.fill()
    n = WALL_COLS * WALL_ROWS
    burst = tl - T_BURST
    for i in range(n):
        start, end = brick_pos(i)
        t_in = T_TEACH0 + (T_CLIMB - 1.0 - T_TEACH0) * i / n
        if tl < T_BURST:
            x, y = start
            jitter = 3.0 * math.sin(tl * 40 + i) * smoothstep((tl - T_CRACK) / 1.0)
            if 58.6 < tl < 62.0:
                jitter += 2.0 * math.sin(tl * 25 + i)
            ctx.set_source_rgb(0.20 + 0.06 * hn(i), 0.15 + 0.04 * hn(i + 3), 0.28 + 0.06 * hn(i + 7))
            ea.rrect(ctx, x - BW / 2 + 2 + jitter, y - BH / 2 + 2, BW - 4, BH - 4, 6)
            ctx.fill()
            text(ctx, TOPICS[i % len(TOPICS)], x + jitter, y + 8, 24, (200, 190, 215), 0.6, "c", False, "cond", 2.0)
            if tl < 62.0:
                text(ctx, ["∑", "∫", "π", "√", "Δ", "λ", "x²", "d/dx"][(i * 3) % 8], x - 30 + jitter + 14 * math.sin(tl * 2 + i), y - 28 + 8 * math.cos(tl * 3 + i), 28, (255, 120, 150), 0.7,
                     "c", False, "cond")
        else:
            x0, y0 = start
            vx = (hn(i + 3) + 0.1) * 260.0
            vy = -300.0 * hn(i + 9)
            fall = min(burst, 1.4)
            gx = clamp(x0 + vx * fall * 0.6, WALL_X0 - 80.0, 1900.0)
            gy = min(y0 + vy * fall + 0.5 * 1500.0 * fall * fall, FLOOR - 40.0 + 8.0 * hn(i))
            if tl < t_in:
                x, y, green = gx, gy, 0.0
            elif tl < t_in + 0.22:
                u = (tl - t_in) / 0.22
                x, y, green = lerp(gx, 1180.0, u), lerp(gy, DESK_TOP - 150.0, u) - 80.0 * math.sin(math.pi * u), 0.0
            elif tl < t_in + 0.42:
                x, y, green = 1180.0, DESK_TOP - 150.0, smoothstep((tl - t_in - 0.22) / 0.15)
            elif tl < t_in + 0.72:
                u = (tl - t_in - 0.42) / 0.30
                x, y, green = lerp(1180.0, end[0], u), lerp(DESK_TOP - 150.0, end[1], u) - 140.0 * math.sin(math.pi * u), 1.0
            else:
                x, y, green = end[0], end[1], 1.0
            ctx.set_source_rgb(lerp(0.20, 0.28, green), lerp(0.15, 0.78, green), lerp(0.28, 0.45, green))
            w_, h_ = BW - 4, BH - 4
            if tl >= t_in + 0.22:
                k = smoothstep((tl - t_in - 0.22) / 0.3)
                w_, h_ = lerp(BW - 4, STAIR_W - 2, k), lerp(BH - 4, 15.0, k)
            ea.rrect(ctx, x - w_ / 2, y - h_ / 2, w_, h_, 5)
            ctx.fill()
            if t_in + 0.22 <= tl < t_in + 0.55:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (x, y), 70, (120, 255, 160), 0.6)
                ctx.restore()
    if T_BURST <= tl < T_BURST + 0.6:
        u = tl - T_BURST
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (1500, 380), 700 * (0.3 + u), (255, 230, 190), 0.8 * (1.0 - u / 0.6))
        ctx.restore()
    if T_CRACK <= tl < T_BURST:
        u = (tl - T_CRACK) / (T_BURST - T_CRACK)
        ctx.set_source_rgba(1.0, 0.85, 0.4, 0.95)
        ctx.set_line_width(5)
        for q in range(5):
            ctx.move_to(1500 + 20 * q, 420)
            ctx.line_to(1500 + 360 * (hn(q) - 0.5) * u * 2, 420 + 400 * (hn(q + 5) - 0.5) * u * 2)
            ctx.stroke()
    if tl > T_CLIMB - 2.0:
        a_ = smoothstep((tl - (T_CLIMB - 2.0)) / 1.5)
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (1880, FLOOR - STAIR_H * N_STEPS - 90), 360, (255, 230, 160), 0.8 * a_)
        ctx.restore()
        ctx.set_source_rgba(1.0, 0.96, 0.8, a_)
        ctx.rectangle(1850, FLOOR - STAIR_H * N_STEPS - 170, 70, 170)
        ctx.fill()
    # the listener: his little sister sits across from him; she nods at every brick and cheers when it turns green
    if tl > 64.4:
        nod = 0.05 * math.sin(tl * 7.0) if tl < T_CLIMB else 0.0
        pose = seat_pose(1420.0, tl, lean=0.10 + nod, hand=(1420.0 + 60.0, FLOOR - 90.0), hands2=(1420.0 + 50.0, FLOOR - 86.0))
        pose = dict(pose)
        cheer = T_CLIMB - 1.0 < tl
        if cheer:
            pose["arms"] = "victory"
        ctx.save()
        ctx.translate(1420.0, 0.0)
        ctx.scale(-1.0, 1.0)
        ctx.translate(-1420.0, 0.0)
        draw_small(ctx, pose, "E", tl, 0.80, 1420.0, FLOOR, skin=(250, 214, 200))
        ctx.restore()
        ctx.set_source_rgb(0.26, 0.17, 0.10)                                              # her stool
        ctx.rectangle(1380.0, FLOOR - 36.0, 80.0, 8.0)
        ctx.rectangle(1414.0, FLOOR - 28.0, 8.0, 28.0)
        ctx.fill()
    # the student
    expr = "neutral"
    if tl < 58.6:
        p = standing(700.0, tl, lean=0.05, arms="hang")
        expr = "worried"
    elif tl < 62.0:
        cyc = (tl - 58.6) % 1.7
        if cyc < 1.0:
            x = 1010.0
            p = standing(x, tl, lean=0.45 + 0.06 * math.sin(tl * 9.0), arms="given")
            p["fL"] = (x - 40.0, FLOOR - 3.0)
            p["fR"] = (x + 14.0, FLOOR - 3.0)
            p["pelvis"] = (x, FLOOR - 60.0)
            p["hN"] = (WALL_X0 - 10.0, FLOOR - 180.0)
            p["hF"] = (WALL_X0 - 10.0, FLOOR - 150.0)
            expr = "angry"
        else:
            u = (cyc - 1.0) / 0.7
            x = lerp(1010.0, 800.0, 1.0 - (1.0 - clamp(u * 1.6)) ** 2)
            p = lying(x, tl, FLOOR) if u < 0.65 else standing(x, tl, lean=0.2, arms="hang")
            expr = "shocked"
    elif tl < T_TEACH0:
        p = standing(900.0, tl, lean=0.05, arms="victory" if tl > 63.8 else "hang")
        expr = "shocked" if tl < 63.8 else "happy"
    elif tl < T_CLIMB:
        p = seat_pose(930.0, tl, lean=0.12, hand=(1190.0 + 50.0 * math.sin(tl * 4.0), DESK_TOP - 90.0 + 26.0 * math.sin(tl * 7.0)))
        p["hF"] = (1090.0, DESK_TOP - 50.0 + 12 * math.sin(tl * 5.0))
        expr = "laugh" if int(tl * 2) % 3 == 0 else "determined"
    else:
        x = lerp(1300.0, 1880.0, smoothstep((tl - T_CLIMB) / 4.6))
        SL = 56.0
        p = flat_gait(0.0, FLOOR, x / SL, SL, tl, hip=62.0, lift=22.0, lean=0.18, ysw=lambda xx: stair_y(xx) - FLOOR)
        p["arms"] = "swing"
        p = clamp_reach(p, 78.0)
        expr = "happy"
    hero(ctx, p, tl, expr)


# ----------------------------------------------------------------------------------------------------------- scene 7: the night before (84-106)
def scene_night(ctx, tl):
    use_cam(ctx, tl, [(84.0, 1000, 650, 2.6, 1000, 650, 2.8), (85.6, 760, 470, 3.6, 760, 470, 4.0), (87.0, 960, 640, 4.2, 960, 640, 4.7), (88.6, 1100, 640, 2.4, 1100, 600, 2.4),
                      (90.4, 1150, 660, 3.2, 1150, 660, 3.0), (91.8, 700, 650, 2.6, 1000, 650, 2.6), (93.2, 1130, 650, 2.8, 1130, 650, 3.0),
                      (94.4, 560, 650, 2.8, 560, 650, 2.8), (96.6, 1430, 320, 2.4, 1430, 320, 2.7), (98.6, 560, 640, 2.8, 560, 640, 3.0), (100.0, 800, 660, 3.2, 800, 660, 3.5),
                      (101.4, 640, 650, 2.6, 680, 650, 2.6)])
    morning = smoothstep((tl - 98.0) / 2.5)
    desk_phase = tl < 94.4
    room(ctx, tl, "night" if tl < 98.5 else "dusk", dark=1.0 - morning, lamp=(tl < 93.0))
    desk_props(ctx, tl, books=10)
    if desk_phase:
        p = head_in_hands(930.0, tl)
        p["lean"] = 0.5 + 0.12 * math.sin(tl * 13.0) * (1 if tl < 93 else 0)
        expr = "worried"
        if 87.0 <= tl < 89.4:
            sh_ = (p["pelvis"][0] + math.sin(0.5) * 50, p["pelvis"][1] - math.cos(0.5) * 50)
            hd_ = (sh_[0] + math.sin(0.5) * 21, sh_[1] - math.cos(0.5) * 21)
            p["hN"] = (hd_[0] + 10 + 5 * math.sin(tl * 20), hd_[1] - 16)
            p["hF"] = (hd_[0] - 6 + 5 * math.sin(tl * 22), hd_[1] - 18)
            expr = "shocked"
        if tl >= 91.0:
            p = seat_pose(930.0, tl, lean=0.7, hand=(1030.0, DESK_TOP + 2.0), hands2=(1000.0, DESK_TOP + 2.0))
            expr = "sleep"
        hero(ctx, p, tl, expr)
        cxk, cyk = 760.0, 470.0
        ctx.set_source_rgb(0.97, 0.96, 0.90)
        ctx.arc(cxk, cyk, 64, 0, 2 * math.pi)
        ctx.fill()
        ctx.set_line_width(5)
        ctx.set_source_rgb(0.1, 0.1, 0.12)
        ctx.arc(cxk, cyk, 64, 0, 2 * math.pi)
        ctx.stroke()
        ang = -math.pi / 2 + 2 * math.pi * (3.0 + (tl - 84.0) / 10.0) / 12.0
        ctx.set_line_width(7)
        ctx.move_to(cxk, cyk)
        ctx.line_to(cxk + 34 * math.cos(ang), cyk + 34 * math.sin(ang))
        ctx.stroke()
        ctx.set_line_width(4)
        ctx.move_to(cxk, cyk)
        ctx.line_to(cxk + 52 * math.cos(ang * 12), cyk + 52 * math.sin(ang * 12))
        ctx.stroke()
        for i in range(10):
            u = tl - 88.6 - 0.1 * i
            if 0 < u < 1.5:
                x = 1100.0 + 330.0 * u * (1 if i % 2 else -0.6) * (hn(i) + 0.5)
                y = DESK_TOP - 30.0 - 520.0 * u + 800.0 * u * u
                ctx.save()
                ctx.translate(x, y)
                ctx.rotate(u * 7.0 * (1 if i % 2 else -1))
                ctx.set_source_rgb(*[(0.82, 0.30, 0.28), (0.95, 0.74, 0.28), (0.30, 0.62, 0.74), (0.45, 0.70, 0.46)][i % 4])
                ctx.rectangle(-30, -10, 60, 20)
                ctx.fill()
                ctx.restore()
        if tl > 90.4:
            for i in range(min(6, int((tl - 90.4) * 3.0) + 1)):
                cx_ = 1060.0 + 46.0 * (i % 3)
                cy_ = DESK_TOP - 16.0 * (i // 3)
                ctx.set_source_rgb(0.97, 0.95, 0.90)
                ctx.rectangle(cx_ - 14, cy_ - 30, 28, 30)
                ctx.fill()
                ctx.set_source_rgb(0.34, 0.20, 0.10)
                ctx.rectangle(cx_ - 14, cy_ - 30, 28, 8)
                ctx.fill()
        if tl > 91.2:                                                                    # the little sister comes in and switches the lamp off
            q = clamp((tl - 91.2) / 1.8)
            sx = lerp(700.0, 1060.0, q)
            sp = wk(sx, tl)
            draw_small(ctx, sp, "E", tl, 0.74, sx, FLOOR, skin=(250, 214, 200))
            if tl > 93.0:
                tint(ctx, smoothstep((tl - 93.0) / 0.5) * 0.45)
    else:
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
        expr = "sleep"
        if tl >= 101.4:
            k = smoothstep((tl - 101.4) / 0.7)
            st = standing(700.0, tl, lean=0.0, arms="victory")
            p = blend_pose(p, st, k, planted=(k > 0.97))
            if k > 0.97:
                p = st
            expr = "happy"
        hero(ctx, p, tl, expr)
        if tl < 101.4:
            ctx.set_source_rgb(0.30, 0.42, 0.75)
            ctx.move_to(bx - 190, FLOOR - 70)
            ctx.curve_to(bx - 150, FLOOR - 140, bx + 80, FLOOR - 140, bx + 100, FLOOR - 70)
            ctx.close_path()
            ctx.fill()
        if tl >= 100.0:
            ar = 1.0 if tl < 101.6 else 0.0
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
        if tl < 101.4:
            for i in range(3):
                u = ((tl * 0.5 + i / 3) % 1.0)
                text(ctx, "Z", bx + 170 + 30 * i + 20 * u, FLOOR - 170 - 120 * u, 30 + 12 * i, (230, 240, 255), 1.0 - u, "c", False, "cond")
        tint(ctx, 0.30 * (1.0 - morning))


# ----------------------------------------------------------------------------------------------------------- scene 8: exam day (106-124)
def hall(ctx, tl):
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
    for i in range(3):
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
    ctx.set_source_rgb(0.97, 0.96, 0.90)
    ctx.arc(960, 90, 54, 0, 2 * math.pi)
    ctx.fill()
    ang = -math.pi / 2 + (tl - 108.0) / 12.0 * math.pi * 1.6
    ctx.set_source_rgb(0.1, 0.1, 0.12)
    ctx.set_line_width(5)
    ctx.move_to(960, 90)
    ctx.line_to(960 + 40 * math.cos(ang), 90 + 40 * math.sin(ang))
    ctx.stroke()


def scene_exam(ctx, tl):
    use_cam(ctx, tl, [(106.0, 1000, 640, 1.5, 1000, 640, 1.7), (108.4, 960, 170, 3.2, 960, 170, 3.6), (110.0, 520, 680, 3.4, 520, 680, 3.8), (111.8, 1010, 700, 4.2, 1010, 700, 4.7),
                      (113.8, 1300, 660, 2.3, 1300, 660, 2.3), (115.6, 1010, 640, 3.8, 1010, 640, 4.2), (117.0, 1000, 640, 2.4, 1000, 640, 2.4), (118.2, 1060, 650, 2.4, 1260, 650, 2.3),
                      (121.0, 1380, 420, 2.5, 1380, 420, 2.8), (122.6, 1300, 640, 2.4, 1300, 640, 2.2)])
    hall(ctx, tl)
    for i in range(6):
        x = 260 + 250 * i
        is_hero = (i == 3)
        pan = 0.5 + 0.5 * math.sin(tl * 6.0 + i * 1.7)
        if is_hero:
            if tl < 117.4:
                p = seat_pose(x, tl, lean=0.28)
                if tl > 112.0:
                    p, _ = writing_pose(x, tl, t0=106.0)
            else:
                k = smoothstep((tl - 117.4) / 0.8)
                p = blend_pose(seat_pose(x, tl, lean=0.28), standing(x + 20.0, tl, arms="swing"), k)
        else:
            p = seat_pose(x, tl, lean=0.35 + 0.1 * pan, hand=(x + 86.0 + 14 * math.sin(tl * 13.0 + i), DESK_TOP - 6.0 + 8 * math.sin(tl * 17.0 + i)))
            if (i + int(tl)) % 3 == 0 and tl < 114:
                p = head_in_hands(x, tl)
        if not is_hero and tl < 116.0:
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
        if not (is_hero and tl >= 118.2):
            notebook(ctx, x + 100.0, tl, t0=106.0 + 0.2 * i, lines=6)
        if is_hero and tl >= 118.2:
            continue
        if is_hero:
            hero(ctx, p, tl, "determined" if tl < 115.4 else "happy")
        else:
            other(ctx, p, tl, [(206, 210, 220), (200, 190, 215), (215, 205, 195)][i % 3], "worried" if tl < 116 else "shocked")
    if tl >= 118.2:
        x = lerp(1000.0, 1260.0, smoothstep((tl - 118.2) / 3.2))
        p = wk(x, tl) if tl < 121.6 else standing(1260.0, tl, lean=0.0, arms="victory")
        hero(ctx, p, tl, "happy")
    if tl > 121.0:
        u = smoothstep((tl - 121.0) / 0.6)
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
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (0, 10), 220, (255, 220, 120), 0.35 * u)
        ctx.restore()
        text(ctx, "A+", 0, 70, 230, (255, 226, 130), u, "c", False, "cond")
        text(ctx, "TOP OF THE CLASS", 0, 118, 34, (110, 230, 150), u, "c", False, "cond", 5.0)
        ctx.restore()


# ----------------------------------------------------------------------------------------------------------- scene 9: the twist (124-140)
def scene_hall2(ctx, tl):
    use_cam(ctx, tl, [(123.0, 420, 660, 2.4, 780, 660, 2.4), (125.4, 1350, 700, 3.8, 1350, 700, 4.2), (126.4, 900, 700, 3.4, 920, 700, 3.7), (128.2, 1100, 700, 2.6, 1180, 700, 2.4),
                      (130.0, 1120, 660, 2.2, 1120, 660, 2.0)])
    corridor(ctx, tl)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (1000, 520), 900, (255, 170, 90), 0.12)
    ctx.restore()
    q = dict(pelvis=(1340.0, FLOOR - 40.0), fL=(1310.0, FLOOR - 3), fR=(1332.0, FLOOR - 3), plL=True, plR=True, lean=0.5, swing=0.0, c=0.0, kind="sit", arms="knees",
             slump=0.8, breath=math.sin(tl * 3))
    other(ctx, q, tl, (206, 210, 220), "sad")
    ctx.save()
    ctx.translate(1368, FLOOR - 52)
    ctx.rotate(-0.1)
    ctx.set_source_rgb(0.98, 0.97, 0.92)
    ctx.rectangle(-30, -40, 60, 80)
    ctx.fill()
    text(ctx, "FAIL", 0, 10, 22, (216, 26, 30), 1.0, "c", False, "cond", 2.0)
    ctx.restore()
    x = pw_keys([(123.0, 380.0), (125.2, 760.0), (127.6, 760.0), (131.0, 1250.0)], tl)
    if tl < 125.2:
        p = wk(x, tl)
        expr = "neutral"
    elif tl < 127.6:
        p = standing(760.0, tl, arms="given", lean=0.12)
        push = smoothstep((tl - 126.0) / 1.0)
        p["hN"] = (760.0 + 36.0 + 28 * push, FLOOR - 60.0)
        p["hF"] = (760.0 + 26.0 + 20 * push, FLOOR - 52.0)
        expr = "determined"
    else:
        p = wk(x, tl)
        expr = "happy"
    hero(ctx, p, tl, expr)
    bx = pw_keys([(123.0, 830.0), (126.4, 830.0), (127.6, 1190.0), (133.0, 1190.0)], tl)
    ctx_t[0] = tl
    box2(ctx, bx, FLOOR, 1.0)
    box_front(ctx, bx, FLOOR, lid=1.0, lock=True)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (bx, FLOOR - 40), 90 + 15 * math.sin(tl * 30), (255, 90, 110), 0.12 + 0.1 * math.sin(tl * 25))
    ctx.restore()


SCENES = [(T_CORR, T_HOME, scene_corr), (T_HOME, T_PHONE, scene_home), (T_PHONE, T_PARK, scene_phone), (T_PARK, T_LIB, scene_park), (T_LIB, T_VOID, scene_lib),
          (T_VOID, T_NIGHT, scene_void), (T_NIGHT, T_EXAM, scene_night), (T_EXAM, T_HALL, scene_exam), (T_HALL, DUR, scene_hall2)]


# ----------------------------------------------------------------------------------------------------------- HUD, subtitles, frame
def hud(c2, t):
    d = day_of(t)
    a = smoothstep(prog(t, T_PHONE, T_PHONE + 0.6)) if t >= T_PHONE else 0.0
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
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    for t0, t1, fn in SCENES:
        if t0 <= t < t1 or (t >= DUR - 1e-6 and t1 == DUR):
            ctx.save()
            fn(ctx, t)
            ctx.restore()
            d = min(t - t0, t1 - t)
            if d < 0.10:
                ctx.identity_matrix()
                ctx.set_source_rgba(0, 0, 0, 0.9 * (1.0 - d / 0.10))
                ctx.rectangle(0, 0, W, H)
                ctx.fill()
            break
    for tc in B.CUTS:
        d_ = t - tc
        if 0 <= d_ < 0.05 and tc > 0.5:
            ctx.identity_matrix()
            ctx.set_source_rgba(0, 0, 0, 0.5 * (1.0 - d_ / 0.05))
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
    if t > T_END_TXT:
        sh_ = cairo.LinearGradient(0, 200, 0, 520)
        kk = ease_out_cubic(prog(t, T_END_TXT, T_END_TXT + 0.6))
        sh_.add_color_stop_rgba(0, 0, 0, 0, 0.0)
        sh_.add_color_stop_rgba(0.4, 0.02, 0.01, 0.0, 0.65 * kk)
        sh_.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        c2.set_source(sh_)
        c2.rectangle(0, 200, W, 320)
        c2.fill()
        for line, y, colr, kk2 in (("HE DIDN'T GET SMARTER.", 340, CREAM, ease_out_cubic(prog(t, T_END_TXT, T_END_TXT + 0.5))), ("HE GOT CONSISTENT.", 430, GOLD, ease_out_cubic(prog(t, T_END_TXT + 0.5, T_END_TXT + 1.0)))):
            text(c2, line, W / 2, y + 12 * (1 - kk2), 78, colr, kk2, face="serif", stroke=False)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.6)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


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
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 2.4, 4.5, 8.0, 12.0, 15.0, 18.5, 22.0, 25.5, 30.0, 34.0, 37.0, 41.0, 43.5, 47.0, 51.0, 58.0, 70.0, 80.0, 86.0, 96.0, 107.0, 114.0, 129.0]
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
