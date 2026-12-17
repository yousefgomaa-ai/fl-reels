#!/usr/bin/env python3
"""TOLD HE'D NEVER FLY, HE BECAME CAPTAIN - portrait 1080x1920, ~24 s. Same idea and beats as the owner's reference, our own design.

Full screen, one hero (red cap) who grows up, a 3D camera that is always moving, a FLIGHT HOURS counter.

1 SCHOOL     "HE WANTED TO FLY." He throws a paper plane. Two boys: "YOU? A PILOT? NEVER." / "HA HA HA". One stamps on it. He crawls to it.
2 STUDY      night at the desk, flight manuals, a plane in the window.
3 HANGAR     "PAYING FOR FLIGHT LESSONS." He washes a plane. A man: "STILL WASHING PLANES?"
4 SIMULATOR  CRASH. He tries again.
5 HOURS      FLIGHT HOURS 1 -> 1,500 and a small plane taking off into the sunset.
6 CAPTAIN    the ceremony: the captain's hat, confetti.
7 YEARS LATER the terminal, holding his son's hand.
8 STORM      lightning, the cockpit, a landing in the rain.
9 GATE 12    "DAD, CAN I BE A PILOT?"
END HE NEVER ARGUED. / HE JUST TOOK OFF.

Motion (all CMU): idle 79_73, sit 13_04, typing 79_85, mopping 14_13, crawl pose from the get-up clip 140_01, walk 07_01, joy 79_69, kneel 23_03.

    python3 stick/pilot.py --stills [t ...]   -> stick/pilot/stills.png
    python3 stick/pilot.py stick/pilot.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import astro as A  # noqa
import borrowed as B  # noqa
import twodads as T  # noqa
import needwin as N  # noqa
import closer as C  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
from janitor import seg3, poly3  # noqa
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, write_wav  # noqa
from money_chars import GOLD  # noqa
from money import put, track  # noqa
from orbit3d import shift3  # noqa
from biz import sky, box  # noqa
from porchlight import P3s, run_s, walk_s, loop_s, cam_at, gblob, say_overlay, tint  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "pilot"
FPS, SR, SPEED = 30, 44100, 1.15
BOLD = N.BOLD
IDLE, SITC, TYPEC, SADC, JOY, MOP, KNEEL = "079/79_73", "013/13_04", "079/79_85", "079/79_71", "079/79_69", "014/14_13", "023/23_03"

DUR = [4.2, 2.4, 3.0, 3.2, 3.2, 2.6, 2.6, 3.4, 3.2]
STARTS = [sum(DUR[:i]) for i in range(len(DUR))]
VDUR = sum(DUR)
NF = int(round(VDUR / SPEED * FPS))
T_END_TXT = VDUR - 3.0

HERO = dict(body=(236, 238, 244))
OTHERS = [dict(body=(124 + 8 * i, 130 + 6 * i, 152 + 4 * i)) for i in range(6)]


def fig(st, cam, p, hd, spec, expr, k, floor_y=None):
    return B.fig(st, cam, p, hd, spec, expr, k, floor_y)


def stand(t, x, z, hd, k):
    return loop_s(IDLE, 0.3, 2.5, t, x, z, hd, k)


def bb(d, cam, c3, pts, col, outline=None, ow=1.6, flip=1.0):
    """a billboard polygon: pts are (x right, y up) offsets in world units around c3"""
    P = [cam.pt(np.asarray(c3, float) + cam.r * (-x * flip) + cam.u * y) for x, y in pts]
    poly(d, P, col, outline, ow)


def hat(st, cam, q, k, kind, face=0.0):
    """a red cap or the captain's hat on the head (drawn after the figure)"""
    d = ImageDraw.Draw(st)
    c = cam.pt(q["head"])
    R = 31.0 * T.S * k * cam.scale_at(q["head"])
    if kind == "red":
        pts = [(c[0] + math.cos(t_) * R * 1.05, c[1] - math.sin(t_) * R * 1.0 - R * 0.08) for t_ in np.linspace(0, math.pi, 18)]
        poly(d, pts, (206, 46, 52, 255), (80, 14, 18, 255), 2.0)
        vx = face if abs(face) > 0.2 else 0.0
        vis = [(c[0] + vx * R * 0.9, c[1] - R * 0.12), (c[0] + vx * R * 2.0, c[1] - R * 0.02), (c[0] + vx * R * 2.0, c[1] + R * 0.14), (c[0] + vx * R * 0.9, c[1] + R * 0.1)]
        if vx:
            poly(d, vis, (160, 30, 38, 255), (80, 14, 18, 255), 1.6)
    else:
        top = [(c[0] - R * 1.2, c[1] - R * 0.78), (c[0] + R * 1.2, c[1] - R * 0.78), (c[0] + R * 1.0, c[1] - R * 1.5), (c[0] - R * 1.0, c[1] - R * 1.5)]
        poly(d, top, (244, 246, 250, 255), (30, 34, 50, 255), 2.0)
        band = [(c[0] - R * 1.2, c[1] - R * 0.78), (c[0] + R * 1.2, c[1] - R * 0.78), (c[0] + R * 1.2, c[1] - R * 0.5), (c[0] - R * 1.2, c[1] - R * 0.5)]
        poly(d, band, (24, 28, 44, 255), (10, 12, 20, 255), 1.6)
        ell(d, c[0], c[1] - R * 0.64, R * 0.2, R * 0.16, (240, 196, 80, 255))


def floor_quad(d, cam, col, x0, x1, z0, z1, y=0.0):
    poly3(d, cam, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y1 if False else y, z1)], col + (255,))


# ---------------------------------------------------------------- props
def paper_plane(d, cam, c3, ang, s_=1.0, crumpled=0.0):
    pts = [(34, 0), (-26, 14), (-14, 0), (-26, -8)]
    cs, sn = math.cos(ang), math.sin(ang)
    P = [(x * cs - y * sn, x * sn + y * cs) for x, y in pts]
    P = [(x * s_ * (1 - 0.45 * crumpled), y * s_ * (1 - 0.3 * crumpled)) for x, y in P]
    bb(d, cam, c3, P, (248, 248, 252, 255), (120, 126, 150, 255), 1.4)
    bb(d, cam, c3, [(34 * s_ * cs, 34 * s_ * sn), (-14 * s_ * cs, -14 * s_ * sn), (-26 * s_ * cs + 8 * sn, -26 * s_ * sn - 8 * cs)], (210, 216, 232, 255))


def prop_plane(d, cam, c3, s_=1.0, flip=1.0, tilt=0.0, prop_t=0.0, col=(240, 242, 248), stripe=(206, 56, 56)):
    """a small single-engine plane in profile"""
    cs, sn = math.cos(tilt), math.sin(tilt)

    def R(pts):
        return [((x * cs - y * sn) * s_, (x * sn + y * cs) * s_) for x, y in pts]
    body = [(150, 0), (130, 26), (60, 38), (-60, 30), (-150, 8), (-150, -8), (-60, -26), (60, -34), (130, -22)]
    bb(d, cam, c3, R(body), col, (120, 126, 146, 255), 2.4, flip)
    bb(d, cam, c3, R([(-150, 8), (-210, 70), (-186, 74), (-130, 18)]), stripe, (90, 20, 24, 255), 2.0, flip)         # the tail fin
    bb(d, cam, c3, R([(-170, 4), (-214, 14), (-214, 0), (-160, -2)]), tint(col, 0.9), (120, 126, 146, 255), 1.6, flip)
    bb(d, cam, c3, R([(40, 8), (-30, 8), (-60, -16), (20, -14)]), tint(col, 0.85), (120, 126, 146, 255), 2.0, flip)  # the wing
    bb(d, cam, c3, R([(30, 22), (84, 22), (110, 6), (30, 6)]), (80, 120, 170, 255), (40, 60, 90, 255), 1.6, flip)    # the cockpit glass
    bb(d, cam, c3, R([(-120, 14), (140, 14), (140, 6), (-120, 6)]), stripe, None, 1.0, flip)
    a = prop_t * 40.0
    bb(d, cam, c3, R([(154, 0), (160, 70 * math.cos(a)), (166, 0), (160, -70 * math.cos(a))]), (200, 206, 220, 150), None, 1.0, flip)


def airliner(d, cam, c3, s_=1.0, flip=1.0, tilt=0.0):
    cs, sn = math.cos(tilt), math.sin(tilt)

    def R(pts):
        return [((x * cs - y * sn) * s_, (x * sn + y * cs) * s_) for x, y in pts]
    bb(d, cam, c3, R([(300, 0), (270, 30), (150, 40), (-200, 38), (-300, 10), (-300, -6), (-200, -30), (150, -34), (270, -22)]), (232, 236, 244, 255), (110, 116, 138, 255), 2.4, flip)
    bb(d, cam, c3, R([(-250, 20), (-330, 110), (-290, 112), (-200, 24)]), (40, 70, 140, 255), (20, 30, 70, 255), 2.0, flip)
    bb(d, cam, c3, R([(60, -6), (-80, -6), (-190, -110), (-110, -112)]), (190, 196, 214, 255), (110, 116, 138, 255), 2.0, flip)
    bb(d, cam, c3, R([(-40, -50), (-10, -50), (-10, -66), (-40, -66)]), (150, 156, 176, 255), None, 1.0, flip)
    for i in range(14):
        c = (-180 + i * 26, 20)
        bb(d, cam, c3, R([(c[0] - 4, c[1] - 4), (c[0] + 4, c[1] - 4), (c[0] + 4, c[1] + 4), (c[0] - 4, c[1] + 4)]), (60, 80, 120, 255), None, 1.0, flip)
    bb(d, cam, c3, R([(220, 14), (270, 20), (284, 4), (220, 4)]), (50, 80, 130, 255), None, 1.0, flip)


def label_top(d, txt, y, size=46, col=(246, 246, 250, 255)):
    PW.spaced(d, W / 2, y, txt, font(BOLD, size), col, 4)


# ================================================================ 1  SCHOOL
def s1(st, w, h, u):
    cam = cam_at((100 + 14 * u, 110, 0), -0.32 + 0.04 * u, 0.04, 820, w, h, 0.5)
    d = ImageDraw.Draw(st)
    sky(st, (60, 54, 70), (150, 108, 84), stars=False)
    A.floor_quad(d, cam, (96, 92, 98), -800, 1000, -500, 330)
    for xx in range(-800, 1000, 120):
        seg3(d, cam, np.array([xx, 0.3, -500]), np.array([xx, 0.3, 330]), (72, 70, 78, 255), 2)
    # the school: brick, windows, double door, a clock
    wall = (150, 84, 66)
    poly3(d, cam, [(-800, 0, 330), (1000, 0, 330), (1000, 460, 330), (-800, 460, 330)], wall + (255,))
    for yy in range(20, 460, 24):
        seg3(d, cam, np.array([-800, yy, 329]), np.array([1000, yy, 329]), tint(wall, 0.84) + (255,), 2)
    for xx in (-640, -440, -240, 240, 440, 640):
        for yy in (60, 250):
            T.wframe(d, cam, xx - 50, xx + 50, yy, yy + 120, (236, 206, 130), (230, 224, 214), 6, 328)
            seg3(d, cam, np.array([xx, yy, 327]), np.array([xx, yy + 120, 327]), (230, 224, 214, 255), 3)
    T.wframe(d, cam, -80, 100, 0, 170, (36, 120, 112), (230, 224, 214), 8, 328)
    seg3(d, cam, np.array([10, 0, 327]), np.array([10, 170, 327]), (230, 224, 214, 255), 4)
    T.wrect(d, cam, -90, 110, 190, 230, (232, 226, 214), 328.5)
    T.wtext(st, cam, 10, 210, "SKYVIEW SCHOOL", 22, (40, 50, 80), 327.5)
    T.clock_wall(d, cam, 10, 410, 34, u * 1.2)
    T.plant(d, cam, 760, 250, 0, 1.7)
    box(d, cam, 740, 770, 0, 150, 240, 260, (64, 44, 34))                              # a tree
    for j in range(6):
        c = cam.pt((750 + (j % 3 - 1) * 40, 190 + (j // 3) * 40, 250))
        ell(d, c[0], c[1], 70 * cam.scale_at((750, 190, 250)), 56 * cam.scale_at((750, 190, 250)), (46, 100, 60, 255))
    for j in range(4):                                                                 # chalk: hopscotch and a plane
        yy = j * 40
        T.wrect(d, cam, 0, 0, 0, 0, (0, 0, 0), 0)
        poly3(d, cam, [(-300, 0.5, -60 + yy), (-250, 0.5, -60 + yy), (-250, 0.5, -24 + yy), (-300, 0.5, -24 + yy)], (236, 206, 120, 200))
    gblob(st, cam, (80, 200, 100), 900, (255, 200, 130), 0.18, 0.8)
    ex = {}
    # the plane: thrown at 0.4 s, lands at x = 190, then a boy stamps on it
    fly = prog(u, 0.4, 1.35)
    px = lerp(-5.0, 190.0, fly)
    py = 118 + 60 * math.sin(math.pi * min(fly, 1.0)) * 1.0 - 118 * fly * fly * 0.9
    if u < 1.9:
        paper_plane(d, cam, (px, max(8.0, py), -10), -0.25 + 0.5 * fly, 0.9)
    else:
        paper_plane(d, cam, (190, 6, -10), 0.0, 0.9, crumpled=smooth(prog(u, 1.9, 2.1)))
    # the two boys who laugh
    for i, (bx, ph_) in enumerate(((245, 0.0), (335, 0.6))):
        p = stand(u + ph_, bx, 20, math.pi, 0.85)
        la = smooth(prog(u, 1.0 + 0.3 * i, 1.4 + 0.3 * i))
        sh = math.sin(u * 20 + i * 2) * 5 * la
        p = {j: v + np.array([0.0, sh if j in ("head", "neck") else 0.0, 0.0]) for j, v in p.items()}
        if i == 0:
            stamp = smooth(prog(u, 1.7, 1.95)) * (1 - smooth(prog(u, 2.1, 2.4)))
            p = B.limb_ik(p, 0.85, {"r": (-90 * la * (1 - stamp), 50 * la, 0)}, {"l": (-70 * stamp, 40 * stamp, 0)})
        else:
            p = B.limb_ik(p, 0.85, {"r": (-80 * la, 40 * la, 0)}, {})
        sp, q = fig(st, cam, p, math.pi + 1.0, OTHERS[i + 1], "laugh" if la > 0.3 else "smug", 0.85, floor_y=0.0)
        ex["b%d" % i] = sp
    # the boy with the red cap
    throw = smooth(prog(u, 0.2, 0.42))
    k = 0.72
    if u < 2.5:
        hx = -70.0
        p = stand(u, hx, -10, 0.0, k)
        arm = (60 * math.sin(math.pi * clamp((u - 0.2) / 0.4)), 30 + 80 * math.sin(math.pi * clamp((u - 0.2) / 0.4)), 0) if u < 0.7 else (0, 0, 0)
        p = B.limb_ik(p, k, {"r": arm}, {})
        sad = smooth(prog(u, 1.6, 2.2))
        if sad > 0.01:
            p = N.blendp_(p, loop_s(SADC, 0.3, 3.0, u, hx, -10, 0.0, k), sad)
    else:
        t = u - 2.5
        hx = lerp(-70.0, 140.0, smooth(clamp(t / 1.5)))
        p = B.crawl_pose(t, hx, -10, k)
    sp, q = fig(st, cam, p, -0.35, HERO, "happy" if u < 1.2 else "sad", k, floor_y=0.0)
    hat(st, cam, q, k, "red", 1.0)
    ex["h"] = sp
    return ex


# ================================================================ 2  STUDY (night)
def s2(st, w, h, u):
    cam = cam_at((10 * math.sin(u * 0.5), 110, 0), 0.45 - 0.1 * u, 0.14, 760, w, h, 0.56)
    d = ImageDraw.Draw(st)
    sky(st, (14, 12, 22), (40, 28, 30), stars=False)
    A.floor_quad(d, cam, (92, 62, 44), -700, 700, -400, 200)
    poly3(d, cam, [(-700, 0, 200), (700, 0, 200), (700, 460, 200), (-700, 460, 200)], (30, 40, 72, 255))
    T.wframe(d, cam, 230, 470, 150, 350, (14, 20, 52), (86, 66, 48), 8, 198)                # the window with the night sky and a plane's lights
    for j in range(12):
        c = cam.pt((240 + (j * 53) % 220, 160 + (j * 37) % 180, 197))
        ell(d, c[0], c[1], 2, 2, (250, 250, 255, 255))
    la = 230 + (u * 70) % 240
    c = cam.pt((la, 300 + 20 * math.sin(u), 196.5))
    ell(d, c[0], c[1], 5, 5, (255, 70, 70, 255))
    ell(d, c[0] + 14, c[1] + 2, 4, 4, (90, 255, 140, 255))
    T.wframe(d, cam, -300, 160, 170, 360, (232, 226, 210), (90, 70, 50), 6, 198)             # a flight chart
    seg3(d, cam, np.array([-280, 200, 197]), np.array([130, 330, 197]), (206, 56, 56, 255), 3)
    for xx, yy in ((-250, 230), (-100, 270), (40, 300), (110, 320)):
        c = cam.pt((xx, yy, 196.5))
        ell(d, c[0], c[1], 5, 5, (40, 60, 110, 255))
    T.wtext(st, cam, -70, 345, "FLIGHT PLAN", 16, (60, 50, 40), 196.0)
    # a model plane on the shelf
    box(d, cam, -300, -120, 280, 290, 130, 190, (90, 66, 48))
    prop_plane(d, cam, (-210, 312, 160), 0.18, 1.0)
    T.desk(d, cam, -190, 190, -170, -30, 78, A.WOOD)
    for j, cl in enumerate(((70, 100, 160), (160, 70, 70), (70, 130, 90))):                    # manuals
        box(d, cam, 40 + j * 2, 120 - j * 4, 80 + j * 14, 94 + j * 14, -150, -80, cl)
    lamp = np.array([130.0, 78.0, -70.0])
    seg3(d, cam, lamp, lamp + np.array([-10, 70, 0]), (60, 60, 70, 255), 5)
    seg3(d, cam, lamp + np.array([-10, 70, 0]), lamp + np.array([-60, 86, 0]), (60, 60, 70, 255), 5)
    gblob(st, cam, (60, 90, -70), 480, (255, 200, 120), 0.5)
    T.chair(d, cam, 0, -10, (110, 70, 50), 44)
    base = loop_s(SITC, 4.6, 7.4, u, 0, -10, -math.pi / 2, 0.8)
    up = loop_s(TYPEC, 1.0, 4.0, u, 0, -10, -math.pi / 2, 0.8)
    drop = float(up["hip"][1] - base["hip"][1])
    p = dict(base)
    for key in ("neck", "head", "el", "hl", "er", "hr"):
        p[key] = up[key] - np.array([0.0, drop, 0.0])
    low = min(p["fl"][1], p["fr"][1])
    p = shift3(p, 0.0, -low, 0.0)
    sp, q = fig(st, cam, p, -math.pi / 2, HERO, "determined", 0.8)
    hat(st, cam, q, 0.8, "red", 0.0)
    T.desk(d, cam, -190, 190, -170, -150, 78, A.WOOD)
    box(d, cam, -190, 190, 40, 78, -172, -150, tint(A.WOOD, 0.85))
    return {"h": sp}


# ================================================================ 3  HANGAR
def s3(st, w, h, u):
    cam = cam_at((40, 120, 0), -0.3 + 0.08 * u, 0.07, 1000, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (60, 40, 70), (190, 100, 80), stars=False)
    A.floor_quad(d, cam, (70, 70, 84), -900, 900, -400, 400)
    poly3(d, cam, [(-900, 0, 400), (900, 0, 400), (900, 520, 400), (-900, 520, 400)], (90, 78, 104, 255))                   # the hangar wall
    T.wframe(d, cam, -420, -60, 0, 330, (74, 60, 92), (150, 130, 150), 8, 398)
    for yy in range(30, 330, 40):
        seg3(d, cam, np.array([-420, yy, 397]), np.array([-60, yy, 397]), (96, 80, 118, 255), 3)
    T.wtext(st, cam, -240, 380, "HANGAR 2", 30, (232, 214, 190), 397.0)
    for lx in (-300, 260, 620):
        gblob(st, cam, (lx, 440, 200), 500, (255, 220, 160), 0.28, 0.6)
    # a big plane, being washed
    prop_plane(d, cam, (150, 150, 220), 1.15, 1.0, prop_t=u)
    # the bucket, the hose
    box(d, cam, 20, 70, 0, 48, -30, 20, (60, 130, 200))
    for j in range(10):
        c = (30 + (j * 17) % 50, 50 + 30 * ((u * 1.2 + j * 0.1) % 1.0), -10)
        cc = cam.pt(c)
        ell(d, cc[0], cc[1], 8, 8, (240, 248, 255, 200))
    ex = {}
    k = 0.85
    # the mop clip: he scrubs the belly of the plane
    p = loop_s(MOP, 0.5, 3.4, u, 40, 90, math.pi / 2 - 0.4, k)
    sp, q = fig(st, cam, p, -math.pi / 2 + 0.7, HERO, "tired", k, floor_y=0.0)
    hat(st, cam, q, k, "red", 0.0)
    ex["h"] = sp
    for j in range(12):                                                                # soap suds
        a = (u * 1.5 + j * 0.17) % 1.0
        c = cam.pt((70 + (j * 61) % 220, 90 + 40 * math.sin(j + u * 3), 80))
        ell(d, c[0], c[1], 10 + 8 * a, 10 + 8 * a, (255, 255, 255, int(190 * (1 - a))))
    # the man who stops his car: a black car and a man laughing
    box(d, cam, 480, 780, 24, 80, -20, 90, (14, 14, 20))
    box(d, cam, 540, 700, 80, 120, -10, 80, (30, 34, 50))
    gblob(st, cam, (480, 56, 30), 220, (255, 240, 200), 0.5)
    pm = stand(u, 470, -90, math.pi + 0.3, 0.9)
    pm = B.limb_ik(pm, 0.9, {"r": (-60, 70, 0)}, {})
    spm, _ = fig(st, cam, pm, math.pi + 1.2, OTHERS[3], "laugh" if u > 1.0 else "smug", 0.9, floor_y=0.0)
    ex["m"] = spm
    return ex


# ================================================================ 4  SIMULATOR
def s4(st, w, h, u):
    crash = prog(u, 1.15, 1.25)
    cam = cam_at((10, 115, 0), 0.55 - 0.1 * u, 0.1, 720, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (8, 10, 22), (16, 20, 40), stars=False)
    A.floor_quad(d, cam, (26, 30, 46), -500, 500, -300, 300)
    for xx in range(-500, 500, 80):
        seg3(d, cam, np.array([xx, 0.3, -300]), np.array([xx, 0.3, 300]), (34, 40, 60, 255), 2)
    poly3(d, cam, [(-500, 0, 300), (500, 0, 300), (500, 400, 300), (-500, 400, 300)], (22, 28, 50, 255))
    # the cockpit shell: a dash with glowing screens and a windshield with the horizon
    box(d, cam, 100, 190, 40, 120, -130, 130, (44, 50, 72))
    box(d, cam, 100, 190, 120, 128, -130, 130, (30, 34, 52))
    for j, zz in enumerate((-90, -30, 30, 90)):
        poly3(d, cam, [(99, 60, zz - 22), (99, 60, zz + 22), (99, 104, zz + 22), (99, 104, zz - 22)], [(40, 130, 220, 255), (50, 200, 130, 255), (230, 170, 60, 255), (40, 130, 220, 255)][j])
    bad = u < 1.2
    tilt = (0.7 * smooth(prog(u, 0.2, 1.15))) if bad else 0.0
    ws = [(150, 128, -120), (150, 128, 120), (150, 330, 120), (150, 330, -120)]
    poly3(d, cam, ws, (110, 170, 230, 255) if not bad else (80, 110, 170, 255))
    hy = 230 + (60 * math.sin(u * 3) if bad else 0)
    poly3(d, cam, [(151, hy - 130 * (1 + tilt), -120), (151, hy - 130 * (1 - tilt), 120), (151, 128, 120), (151, 128, -120)], (60, 130, 70, 255))
    T.chair(d, cam, -10, 0, (110, 70, 50), 44)
    box(d, cam, 60, 70, 60, 100, -10, 10, (30, 30, 40))                                          # the yoke
    seg3(d, cam, np.array([64, 100, -30]), np.array([64, 100, 30]), (30, 30, 40, 255), 8)
    ex = {}
    k = 0.9
    ps = loop_s(SITC, 4.6, 7.4, u, -10, 0, 0.0, k)
    low = min(ps["fl"][1], ps["fr"][1])
    ps = shift3(ps, 0.0, -low + 0.0, 0.0)
    shake = (6 * math.sin(u * 70) * (smooth(prog(u, 0.9, 1.15)) if bad else 0))
    ps = B.limb_ik(ps, k, {"l": (55, 20, 0), "r": (55, 20, 0)}, {})
    sp, q = fig(st, cam, ps, -0.5, HERO, "nervous" if bad else "determined", k)
    hat(st, cam, q, k, "red", 1.0)
    ex["h"] = sp
    # the instructor behind him with a clipboard
    pi_ = stand(u, -120, -60, 0.0, 0.9)
    pi_ = B.limb_ik(pi_, 0.9, {"r": (40, 40, 0)}, {})
    spi, qi = fig(st, cam, pi_, -0.4, OTHERS[1], "shocked" if 1.2 < u < 1.9 else "neutral", 0.9, floor_y=0.0)
    box(d, cam, qi["hr"][0] - 8, qi["hr"][0] + 8, qi["hr"][1] - 12, qi["hr"][1] + 12, qi["hr"][2] - 3, qi["hr"][2] + 3, (210, 200, 170))
    if 1.15 <= u < 2.05:
        a = 1.0 - smooth(prog(u, 1.6, 2.05))
        C.overlay_dummy = None
    return ex


# ================================================================ 5  FLIGHT HOURS
def s5(st, w, h, u):
    fly = prog(u, 1.0, 3.0)
    px = 0.0 + 700.0 * smooth(prog(u, 0.0, 1.5)) + (1500.0 * fly ** 2 if u > 1.0 else 0)
    py = 22.0 + 560.0 * fly ** 2
    cam = cam_at((px + 150, 150 + 0.7 * py, 0), -0.25, 0.04 - 0.1 * fly, 1300, w, h, 0.52)
    d = ImageDraw.Draw(st)
    sky(st, (90, 56, 110), (255, 170, 90), stars=False)
    cx = cam.C[0]
    for rr, al in ((170, 30), (110, 60), (70, 120)):
        ell(d, 640, 520, rr, rr, (255, 226, 150, al))
    ell(d, 640, 520, 40, 40, (255, 244, 200, 255))
    for k in range(3):                                                                           # hills
        pts = [cam.pt((cx - 3000, -60, 1400 - k * 300))]
        for xx in np.arange(cx - 3000, cx + 3200, 300):
            pts.append(cam.pt((xx, 70 + 90 * math.sin(xx * 0.003 + k) + k * 40, 1400 - k * 300)))
        pts.append(cam.pt((cx + 3200, -60, 1400 - k * 300)))
        poly(d, pts, [(120, 70, 110), (90, 52, 96), (66, 40, 78)][k] + (255,))
    A.floor_quad(d, cam, (46, 64, 52), cx - 3000, cx + 3200, -300, 1000)
    A.floor_quad(d, cam, (56, 58, 70), cx - 3000, cx + 3200, -120, 140)
    for xx in np.arange(int((cx - 3000) // 120) * 120, cx + 3200, 120):
        poly3(d, cam, [(xx, 0.5, 8), (xx + 60, 0.5, 8), (xx + 60, 0.5, 14), (xx, 0.5, 14)], (230, 224, 200, 255))
        gblob(st, cam, (xx, 6, 150), 60, (255, 220, 120), 0.5)
        gblob(st, cam, (xx, 6, -130), 60, (255, 220, 120), 0.5)
    seg3(d, cam, np.array([cx + 900, 0, 400]), np.array([cx + 900, 260, 400]), (70, 66, 86, 255), 14)
    box(d, cam, cx + 860, cx + 940, 260, 320, 380, 420, (90, 86, 110))
    prop_plane(d, cam, (px, py + 34, -20), 1.0, 1.0, tilt=0.5 * smooth(prog(u, 1.2, 2.2)) + 0.1 * math.sin(u * 4) * (u > 1.4), prop_t=u * 2)
    return {}


def hours_at(u):
    ks = [(0.0, 1), (1.0, 120), (1.9, 555), (2.6, 1272), (3.2, 1500)]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if u <= t1:
            return int(lerp(v0, v1, smooth(clamp((u - t0) / (t1 - t0)))))
    return 1500


# ================================================================ 6  CAPTAIN
def s6(st, w, h, u):
    cam = cam_at((0, 150, 0), -0.28 + 0.12 * u, 0.06, 900, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (12, 14, 30), (30, 34, 62), stars=False)
    A.floor_quad(d, cam, (36, 38, 56), -900, 900, -400, 400)
    poly3(d, cam, [(-900, 0, 400), (900, 0, 400), (900, 560, 400), (-900, 560, 400)], (24, 30, 56, 255))
    airliner(d, cam, (80, 330, 395), 0.9, 1.0)                                                  # a big plane painted on the hall's backdrop
    box(d, cam, -420, 420, 0, 36, -60, 120, (70, 58, 50))                                      # the stage
    for xx in (-400, -250, -100, 50, 200, 350):                                                  # velvet rope
        seg3(d, cam, np.array([xx, 36, -80]), np.array([xx, 80, -80]), (210, 170, 70, 255), 5)
    seg3(d, cam, np.array([-400, 76, -80]), np.array([350, 70, -80]), (140, 30, 44, 255), 4)
    for sx in (-260, 260, 460):
        gblob(st, cam, (sx, 500, 60), 480, (255, 236, 190), 0.3, 0.7)
    gblob(st, cam, (0, 120, 20), 900, (255, 230, 180), 0.22, 0.9)
    ex = {}
    app = smooth(prog(u, 0.9, 1.3))
    for i, (xx, face) in enumerate(((-230, 0.5), (-150, 0.4), (170, -0.4), (250, -0.5))):
        p = loop_s(IDLE, 0.3, 2.5, u + i * 0.2, xx, 40, -math.pi / 2, 0.85)
        p = N.blendp_(p, loop_s(JOY, 0.9, 2.5, u + i * 0.18, xx, 40, -math.pi / 2, 0.85), app)
        p = shift3(p, 0.0, 36, 0.0)
        fig(st, cam, p, -math.pi / 2, OTHERS[i], "happy", 0.85)
    # the captain, and the man who gives him the hat
    k = 0.95
    p = stand(u, 0, 30, -math.pi / 2, k)
    p = shift3(p, 0.0, 36, 0.0)
    sp, q = fig(st, cam, p, -math.pi / 2, HERO, "happy", k)
    hat(st, cam, q, k, "red" if u < 1.1 else "captain", 0.0)
    ex["h"] = sp
    po = lerp(-170.0, -60.0, smooth(prog(u, 0.0, 0.9)))
    pp = walk_s(po + 170, po, 30, 0.0, 0.95) if u < 0.9 else stand(u, po, 30, 0.0, 0.95)
    pp = shift3(pp, 0.0, 36, 0.0)
    pp = B.limb_ik(pp, 0.95, {"r": (60 * smooth(prog(u, 0.7, 1.0)), 120 * smooth(prog(u, 0.7, 1.0)), 0)}, {})
    fig(st, cam, pp, -0.4, OTHERS[4], "happy", 0.95)
    for j in range(60):                                                                         # confetti
        a = (u - 1.1) * 1.4 - j * 0.015
        if a > 0:
            rg = np.random.default_rng(j)
            c3 = np.array([rg.uniform(-380, 380), 520 - 480 * (a % 1.4) + 40 * math.sin(j + u * 5), rg.uniform(-60, 120)])
            bb(d, cam, c3, [(-6, -3), (6, -3), (6, 3), (-6, 3)], [(240, 196, 80, 255), (220, 70, 80, 255), (90, 170, 230, 255), (120, 210, 140, 255)][j % 4])
    return ex


# ================================================================ 7  YEARS LATER
def terminal(st, d, cam, cxr, u, night=False):
    sky(st, (10, 14, 28), (24, 34, 62), stars=False)
    A.floor_quad(d, cam, (60, 64, 84), cxr - 1200, cxr + 1200, -400, 460)
    for xx in np.arange(int((cxr - 1200) // 140) * 140, cxr + 1200, 140):
        seg3(d, cam, np.array([xx, 0.3, -400]), np.array([xx, 0.3, 460]), (74, 80, 102, 255), 2)
    poly3(d, cam, [(cxr - 1200, 0, 480), (cxr + 1200, 0, 480), (cxr + 1200, 560, 480), (cxr - 1200, 560, 480)], (28, 36, 66, 255))
    for xx in np.arange(int((cxr - 1200) // 220) * 220, cxr + 1200, 220):                       # the big windows with a plane outside
        T.wframe(d, cam, xx + 10, xx + 210, 120, 440, (30, 44, 84), (70, 80, 110), 6, 478)
    airliner(d, cam, (cxr - 120, 260, 470), 0.55, 1.0)
    gblob(st, cam, (cxr, 500, 200), 900, (210, 226, 255), 0.22, 0.6)
    T.wframe(d, cam, cxr + 300, cxr + 420, 30, 320, (255, 214, 140), (60, 66, 90), 8, 476)
    T.wtext(st, cam, cxr + 360, 345, "GATE 12", 22, (255, 214, 140), 476.0)
    for j, (line_, yy) in enumerate((("21:40 NEW YORK  BOARDING", 400), ("21:55 CHICAGO  ON TIME", 372), ("22:05 DENVER  DELAYED", 344))):
        T.wtext(st, cam, cxr - 280, yy, line_, 15, (255, 214, 140), 476.0)
    for xx in np.arange(int((cxr - 1200) // 360) * 360 + 100, cxr + 1200, 360):                 # benches
        box(d, cam, xx, xx + 120, 24, 34, 300, 350, (40, 46, 70))
        box(d, cam, xx, xx + 120, 34, 70, 342, 350, (40, 46, 70))


def s7(st, w, h, u):
    x = -140.0 + 340.0 * smooth(prog(u, 0.0, 2.6))
    cam = cam_at((x + 60, 105, 0), -0.28, 0.06, 760, w, h, 0.56)
    d = ImageDraw.Draw(st)
    terminal(st, d, cam, x + 120, u)
    k, kc = 0.9, 0.5
    # a tired captain with a child by the hand; the child walks nearer the camera
    pc = walk_s(x * 1.0, x + 46, -50, 0.0, kc)
    spc, qc = fig(st, cam, pc, -0.4, HERO, "happy", kc, floor_y=0.0)
    hat(st, cam, qc, kc, "red", 1.0)
    ph = walk_s(x * 1.0 + 40, x, -10, 0.0, k)
    ph = B.limb_ik(ph, k, {"r": qc["hl"]}, {}, abs_arms=True)
    sph, qh = fig(st, cam, ph, -0.4, HERO, "happy", k, floor_y=0.0)
    hat(st, cam, qh, k, "captain", 1.0)
    return {"h": sph}


# ================================================================ 8  STORM
def s8(st, w, h, u):
    d = ImageDraw.Draw(st)
    flash = 0.0
    for tf, dd in ((0.6, 0.18), (1.5, 0.14), (1.8, 0.1), (2.5, 0.12)):
        if tf <= u < tf + dd:
            flash = 1.0
    ex = {}
    if u < 1.1:                                                                         # outside: the plane in the storm
        cam = cam_at((0, 200, 0), 0.0, 0.0, 1100, w, h, 0.5)
        sky(st, (16, 20, 34), (50, 58, 82), stars=False)
        rg = np.random.default_rng(5)
        for j in range(24):
            c = (rg.uniform(0, w), rg.uniform(0, h))
            ell(d, c[0], c[1], rg.uniform(160, 300), rg.uniform(60, 120), (30, 36, 54, 130))
        if flash:
            d.rectangle((0, 0, w, h), fill=(220, 230, 255, 90))
            pts = [(w * 0.7, 0)]
            for j in range(1, 8):
                pts.append((pts[-1][0] + rg.uniform(-60, 40), pts[-1][1] + h * 0.1))
            for a, b in zip(pts, pts[1:]):
                line(d, [a, b], (250, 250, 255, 255), 6.0)
        airliner(d, cam, (-60 + 80 * u, 220 + 14 * math.sin(u * 6), 0), 1.0, 1.0, tilt=0.06 * math.sin(u * 5))
    elif u < 2.2:                                                                       # inside the cockpit
        cam = cam_at((10, 115, 0), 0.5 - 0.08 * (u - 1.1), 0.08, 640, w, h, 0.54)
        sky(st, (8, 10, 20), (14, 18, 32), stars=False)
        A.floor_quad(d, cam, (22, 26, 40), -400, 400, -300, 300)
        poly3(d, cam, [(-400, 0, 300), (400, 0, 300), (400, 400, 300), (-400, 400, 300)], (20, 26, 44, 255))
        box(d, cam, 100, 190, 40, 120, -130, 130, (44, 50, 72))
        for j, zz in enumerate((-90, -30, 30, 90)):
            poly3(d, cam, [(99, 60, zz - 22), (99, 60, zz + 22), (99, 104, zz + 22), (99, 104, zz - 22)], [(40, 130, 220, 255), (50, 200, 130, 255), (230, 170, 60, 255), (206, 60, 60, 255)][j])
        poly3(d, cam, [(150, 128, -120), (150, 128, 120), (150, 330, 120), (150, 330, -120)], (40, 50, 76, 255) if not flash else (210, 222, 255, 255))
        r3 = np.random.default_rng(int(u * 40) % 9999)
        for _ in range(60):
            a = cam.pt((150, r3.uniform(130, 330), r3.uniform(-120, 120)))
            line(d, [a, (a[0] - 6, a[1] + 40)], (176, 196, 236, 150), 1.6)
        T.chair(d, cam, -10, 0, (110, 70, 50), 44)
        k = 0.9
        ps = loop_s(SITC, 4.6, 7.4, u, -10, 0, 0.0, k)
        low = min(ps["fl"][1], ps["fr"][1])
        ps = shift3(ps, 0.0, -low, 0.0)
        ps = B.limb_ik(ps, k, {"l": (60 + 6 * math.sin(u * 40), 24, 0), "r": (60, 24 + 6 * math.sin(u * 37), 0)}, {})
        sp, q = fig(st, cam, ps, -0.5, HERO, "determined", k)
        hat(st, cam, q, k, "captain", 1.0)
        gblob(st, cam, (-10, 130, 0), 300, (200, 220, 255), 0.4 * flash)
        ex["h"] = sp
        if flash:
            d.rectangle((0, 0, w, h), fill=(230, 236, 255, 70))
    else:                                                                               # landing in the rain
        cam = cam_at((0, 90, 0), -0.1, 0.04, 1000, w, h, 0.56)
        sky(st, (10, 14, 26), (30, 36, 54), stars=False)
        A.floor_quad(d, cam, (24, 28, 42), -2000, 2000, -300, 1400)
        A.floor_quad(d, cam, (44, 48, 66), -2000, 2000, -90, 90)
        for zz in np.arange(-80, 1400, 120):
            gblob(st, cam, (-260, 6, zz), 60, (255, 230, 150), 0.5)
            gblob(st, cam, (260, 6, zz), 60, (255, 230, 150), 0.5)
        for zz in np.arange(40, 1400, 160):
            poly3(d, cam, [(-6, 0.5, zz), (6, 0.5, zz), (6, 0.5, zz + 70), (-6, 0.5, zz + 70)], (230, 224, 200, 255))
        t = (u - 2.2) / 1.2
        z_ = lerp(1500.0, 120.0, smooth(t))
        y_ = max(14.0, lerp(150.0, 14.0, smooth(clamp(t * 1.2))))
        s_ = 600.0 / z_ * 0.9
        bbp = (0.0, y_ * s_ * 0 + 40 * s_, z_)
        airliner(d, cam, (0.0, 40 * s_ * 1.0, z_), 0.5 * s_ * 0.9, 1.0)
        gblob(st, cam, (0, 40, z_ - 20), 360, (255, 244, 210), 0.5)
        if t > 0.85:                                                                    # the spray
            for j in range(20):
                c = cam.pt((-60 + j * 6, 10 + (j % 5) * 6, z_))
                ell(d, c[0], c[1], 30, 14, (200, 210, 230, int(150 * (1 - (t - 0.85) / 0.15))))
    r3 = np.random.default_rng(int(u * 40) % 100000)
    for _ in range(150):
        xr, yr = r3.uniform(0, w), r3.uniform(0, h)
        line(d, [(xr, yr), (xr - 12, yr + 44)], (176, 196, 236, 100), 1.6)
    return ex


# ================================================================ 9  GATE 12
def s9(st, w, h, u):
    cam = cam_at((170, 100, 0), -0.28 + 0.06 * u, 0.05, 620, w, h, 0.55)
    d = ImageDraw.Draw(st)
    terminal(st, d, cam, 200, u)
    gblob(st, cam, (330, 120, 440), 520, (255, 214, 140), 0.5)
    gblob(st, cam, (170, 150, 60), 700, (255, 226, 170), 0.22, 0.8)
    ex = {}
    k, kc = 0.9, 0.5
    kneel = smooth(prog(u, 0.9, 1.4))
    pd = stand(u, 100, -20, 0.0, k)
    pk = P3s(KNEEL, 2.4, 100, -20, 0.0, k)
    pd = N.blendp_(pd, pk, kneel) if kneel > 0.01 else pd
    sph, qh = fig(st, cam, pd, -0.4, HERO, "happy", k, floor_y=0.0)
    hat(st, cam, qh, k, "captain", 1.0)
    pc = stand(u, 235, -20, math.pi, kc)
    spc, qc = fig(st, cam, pc, math.pi + 0.8, HERO, "happy", kc, floor_y=0.0)
    hat(st, cam, qc, kc, "red", -1.0)
    ex["h"] = sph
    ex["c"] = spc
    return ex


SCENES = [s1, s2, s3, s4, s5, s6, s7, s8, s9]


def scene_at(t):
    for i in range(len(SCENES) - 1, -1, -1):
        if t >= STARTS[i]:
            return i, t - STARTS[i]
    return 0, t


def frame_im(t):
    i, u = scene_at(t)
    im, ex = C.panel(W, H, t, lambda st, w, h: SCENES[i](st, w, h, u), cool=0.05 if i in (6, 7, 8) else 0.0, warm=0.1 if i in (0, 4) else 0.0)
    if i == 0 and t < 2.8:
        a = smooth(prog(t, 0.0, 0.4)) * (1 - smooth(prog(t, 2.5, 2.8)))
        C.faded(im, a, lambda d: (PW.spaced(d, W / 2 - 70, 170, "HE WANTED TO", font(BOLD, 62), (246, 246, 250, 255), 5), PW.spaced(d, W / 2 + 300, 170, "FLY.", font(BOLD, 62), GOLD + (255,), 5)))
    if i == 0:
        if ex.get("b0"):
            say_overlay(im, u, 1.0, 2.8, "YOU? A PILOT?", ex["b0"], 0, -110, 40)
            a = smooth(prog(u, 1.7, 1.9)) * (1 - smooth(prog(u, 2.8, 3.0)))
            sp = ex["b0"]
            C.faded(im, a, lambda d: PW.spaced(d, sp["head"][0], sp["head"][1] - 235, "NEVER.", font(BOLD, 56), (236, 56, 60, 255), 4))
        if ex.get("b1"):
            say_overlay(im, u, 1.5, 3.2, "HA HA HA", ex["b1"], 0, -110, 40)
    if i == 2:
        a = smooth(prog(u, 0.1, 0.4))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 190, "PAYING FOR FLIGHT LESSONS.", font(BOLD, 40), (246, 246, 250, 255), 4))
        if ex.get("m"):
            say_overlay(im, u, 1.0, 2.9, "STILL WASHING PLANES?", ex["m"], -20, -110, 40)
    if i == 3:
        if 1.15 <= u < 2.1:
            C.overlay(im, (200, 20, 20, int(120 * (1.0 - smooth(prog(u, 1.6, 2.1))))))
            a = smooth(prog(u, 1.15, 1.25)) * (1 - smooth(prog(u, 1.7, 2.1)))
            C.faded(im, a, lambda d: PW.spaced(d, W / 2, 700, "CRASH", font(BOLD, 150), (236, 56, 60, 255), 6))
    if i == 4:
        C.counter(im, W / 2, 130, "FLIGHT HOURS", f"{hours_at(u):,}", smooth(prog(u, 0.0, 0.3)), GOLD)
    if i == 5:
        a = smooth(prog(u, 1.2, 1.5))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 1500, "CAPTAIN", font(BOLD, 110), GOLD + (255,), 6))
    if i == 6:
        a = smooth(prog(u, 0.1, 0.4)) * (1 - smooth(prog(u, 2.2, 2.6)))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 190, "YEARS LATER...", font(BOLD, 62), (246, 246, 250, 255), 5))
    if i == 8:
        if ex.get("c"):
            say_overlay(im, u, 0.6, 3.1, "DAD, CAN I BE A PILOT?", ex["c"], -20, -150, 42)
    if i == 7 and 0.55 <= u < 0.8:
        pass
    if t > T_END_TXT:
        a = smooth(prog(t, T_END_TXT, T_END_TXT + 0.5))
        C.overlay(im, (6, 6, 12, int(110 * a)))
        a2 = smooth(prog(t, T_END_TXT + 0.9, T_END_TXT + 1.4))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 380, "HE NEVER ARGUED.", font(BOLD, 60), (214, 222, 240, 255), 5))
        C.faded(im, a2, lambda d: PW.spaced(d, W / 2, 470, "HE JUST TOOK OFF.", font(BOLD, 66), GOLD + (255,), 5))
    if t > VDUR - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(t, VDUR - 0.5, VDUR)))))
    if t < 0.1:
        C.overlay(im, (0, 0, 0, int(255 * (1 - t / 0.1))))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_im(t)).convert("RGB"))


def render(i):
    return frame(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)
    put(out, track("Crossing the Chasm.mp3", 0.0, VDUR - 3.0), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Reunited.mp3", 10.0, 6.0), STARTS[8] - 0.4, 0.9, fin=1.0, fout=1.6)
    for k in range(10):
        burst(1.2 + 0.18 * k, 0.12, 400, 2600, 0.12, 20 + k)                                  # the boys laughing
    burst(STARTS[0] + 1.9, 0.2, 80, 600, 0.5, 31)                                              # the stamp
    for k in range(40):
        burst(STARTS[1] + 0.1 + 0.05 * k, 0.04, 2500, 8000, 0.05, 40 + k % 9)
    for k in range(14):
        burst(STARTS[2] + 0.2 + 0.2 * k, 0.12, 1500, 6000, 0.12, 60 + k)                      # scrubbing
    burst(STARTS[3] + 1.15, 0.8, 60, 900, 0.9, 71)                                             # the crash
    burst(STARTS[3] + 1.15, 0.5, 2000, 8000, 0.4, 72)
    burst(STARTS[4], 3.0, 80, 500, 0.25, 73)                                                   # the engine
    for k in range(30):
        burst(STARTS[5] + 1.1 + 0.05 * k, 0.1, 1500, 9000, 0.08, 80 + k % 5)                  # confetti, applause
    for k in range(16):
        burst(STARTS[5] + 0.9 + 0.12 * k, 0.15, 600, 3500, 0.12, 100 + k)
    for tf in (0.6, 1.5, 2.5):
        burst(STARTS[7] + tf, 0.7, 40, 500, 0.8, 120 + int(tf * 10))                           # thunder
    for k in range(80):
        burst(STARTS[7] + 0.04 * k, 0.1, 3000, 9000, 0.05, 140 + k % 7)
    burst(STARTS[7] + 3.1, 0.3, 80, 700, 0.5, 160)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(x * (VDUR - 0.1) / 27, 1) for x in range(28)]
        cols = 7
        cw, ch = 270, 480
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-b:v", "9000k",
                          "-maxrate", "12000k", "-bufsize", "16000k", "-pix_fmt", "yuv420p",
                          "-af", f"atempo={SPEED},loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print('Credit: Music: "Crossing the Chasm", "Reunited" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
