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


def clouds(d, n, seed, col, y0, y1, w, a=70, rx=(60, 140), ry=(12, 26)):
    rg = np.random.default_rng(seed)
    for _ in range(n):
        x, y = rg.uniform(0, w), rg.uniform(y0, y1)
        for _ in range(5):
            ell(d, x + rg.uniform(-120, 120), y + rg.uniform(-14, 14), rg.uniform(*rx), rg.uniform(*ry), col + (a,))


def bricks(d, cam, x0, x1, y0, y1, z, col, bw=44.0, bh=16.0):
    for j, yy in enumerate(np.arange(y0, y1, bh)):
        seg3(d, cam, np.array([x0, yy, z - 0.3]), np.array([x1, yy, z - 0.3]), tint(col, 0.72) + (255,), 1.6)
        off = (j % 2) * bw / 2
        for xx in np.arange(x0 + off, x1, bw):
            seg3(d, cam, np.array([xx, yy, z - 0.3]), np.array([xx, yy + bh, z - 0.3]), tint(col, 0.78) + (255,), 1.4)


def tree3(d, cam, x, z, h, seed=1, col=(46, 104, 62)):
    rg = np.random.default_rng(seed)
    seg3(d, cam, np.array([x, 0, z]), np.array([x, h * 0.6, z]), (64, 44, 34, 255), 16)
    for _ in range(9):
        p = np.array([x + rg.uniform(-70, 70), h * 0.7 + rg.uniform(-30, 70), z + rg.uniform(-20, 20)])
        c = cam.pt(p)
        zz = cam.scale_at(p)
        r_ = rg.uniform(44, 78) * zz
        ell(d, c[0], c[1], r_, r_ * 0.86, tint(col, rg.uniform(0.7, 1.15)) + (255,))
    c = cam.pt((x - 20, h * 0.95, z - 20))
    ell(d, c[0], c[1], 40 * cam.scale_at((x, h, z)), 28 * cam.scale_at((x, h, z)), (150, 210, 130, 70))


def lamp3(st, d, cam, x, z, h=300.0, col=(255, 226, 160)):
    seg3(d, cam, np.array([x, 0, z]), np.array([x, h, z]), (46, 50, 66, 255), 7)
    seg3(d, cam, np.array([x, h, z]), np.array([x + 44, h + 6, z]), (46, 50, 66, 255), 6)
    gblob(st, cam, (x + 44, h, z), 420, col, 0.55)
    gblob(st, cam, (x + 44, 6, z - 40), 520, col, 0.2, 0.22)


def win(st, d, cam, x, y, w_, h_, z, lit=True, curtain=True, seed=0):
    T.wrect(d, cam, x - w_ / 2 - 8, x + w_ / 2 + 8, y - 8, y + h_ + 8, (226, 218, 204), z + 0.4)
    T.wrect(d, cam, x - w_ / 2, x + w_ / 2, y, y + h_, (250, 206, 128) if lit else (40, 54, 92), z)
    if lit:
        gblob(st, cam, (x, y + h_ / 2, z - 30), 160, (255, 208, 140), 0.25)
    if curtain:
        T.wrect(d, cam, x - w_ / 2, x - w_ / 2 + w_ * 0.22, y, y + h_, (186, 84, 78), z - 0.2)
        T.wrect(d, cam, x + w_ / 2 - w_ * 0.22, x + w_ / 2, y, y + h_, (186, 84, 78), z - 0.2)
    seg3(d, cam, np.array([x, y, z - 0.5]), np.array([x, y + h_, z - 0.5]), (226, 218, 204, 255), 3)
    seg3(d, cam, np.array([x - w_ / 2, y + h_ / 2, z - 0.5]), np.array([x + w_ / 2, y + h_ / 2, z - 0.5]), (226, 218, 204, 255), 3)
    T.wrect(d, cam, x - w_ / 2 - 12, x + w_ / 2 + 12, y - 14, y - 6, (160, 150, 140), z - 1.0)


def bench3(d, cam, x, z, col=(120, 84, 58)):
    box(d, cam, x - 60, x + 60, 34, 42, z - 16, z + 16, col)
    box(d, cam, x - 60, x + 60, 42, 84, z + 14, z + 18, col)
    for sx in (-52, 52):
        box(d, cam, x + sx - 4, x + sx + 4, 0, 34, z - 14, z + 14, (46, 50, 66))


def vignette(im, a=120):
    pass


# ================================================================ 1  SCHOOL
def s1(st, w, h, u):
    cam = cam_at((135 + 12 * u, 120, 0), -0.3 + 0.04 * u, 0.04, 800, w, h, 0.62)
    d = ImageDraw.Draw(st)
    sky(st, (70, 62, 96), (236, 150, 100), stars=False)
    clouds(d, 5, 3, (255, 214, 190), 40, 520, w, 60)
    cx = 120.0
    # the ground: an asphalt yard, a sidewalk along the wall, painted games
    A.floor_quad(d, cam, (70, 72, 86), -900, 1100, -460, 330)
    A.floor_quad(d, cam, (150, 148, 156), -900, 1100, 240, 330)
    seg3(d, cam, np.array([-900, 1.0, 240]), np.array([1100, 1.0, 240]), (210, 206, 200, 255), 4)
    for xx in np.arange(-900, 1100, 110):
        seg3(d, cam, np.array([xx, 0.4, 240]), np.array([xx, 0.4, 330]), (128, 126, 136, 255), 2)
    for j in range(5):                                                                 # hopscotch
        for i_ in range(2 if j in (1, 3) else 1):
            x0_ = 300 + i_ * 44 - (22 if j in (1, 3) else 0)
            poly3(d, cam, [(x0_, 0.6, -30 + j * 40), (x0_ + 40, 0.6, -30 + j * 40), (x0_ + 40, 0.6, 6 + j * 40), (x0_, 0.6, 6 + j * 40)], (236, 206, 110, 190))
    for r_ in (140, 120):                                                              # the free-throw arc
        pts = [(-120 + math.cos(a) * r_, 0.5, 80 + math.sin(a) * r_) for a in np.linspace(-1.2, 1.2, 24)]
        for a, b in zip(pts, pts[1:]):
            seg3(d, cam, np.array(a), np.array(b), (236, 236, 236, 170), 3)
    # the school wall: brick, windows with curtains, a glass door, steps, a sign, a clock
    wall = (168, 92, 70)
    poly3(d, cam, [(-900, 0, 330), (1100, 0, 330), (1100, 520, 330), (-900, 520, 330)], wall + (255,))
    bricks(d, cam, cx - 560, cx + 560, 0, 520, 330, wall)
    poly3(d, cam, [(-900, 520, 330), (1100, 520, 330), (1100, 548, 332), (-900, 548, 332)], (214, 206, 196, 255))      # the cornice
    for xx in (-190, 20, 250, 440):
        for yy in (70, 290):
            win(st, d, cam, xx, yy, 96, 140, 329, lit=True, curtain=(xx != 20), seed=xx)
    T.wframe(d, cam, 100, 220, 0, 190, (60, 150, 140), (236, 228, 214), 8, 329.5)                       # the door
    seg3(d, cam, np.array([160, 0, 328.5]), np.array([160, 190, 328.5]), (236, 228, 214, 255), 5)
    T.wrect(d, cam, 100, 220, 120, 130, (236, 228, 214), 328.0)
    box(d, cam, 80, 240, 0, 12, 250, 330, (180, 176, 184))
    box(d, cam, 92, 228, 12, 24, 270, 330, (190, 186, 194))
    T.wrect(d, cam, 60, 260, 226, 266, (240, 236, 224), 329.0)
    T.wtext(st, cam, 160, 246, "SKYVIEW SCHOOL", 24, (40, 52, 84), 328.5)
    T.clock_wall(d, cam, 160, 420, 40, u * 1.2)
    T.wframe(d, cam, -310, -230, 200, 300, (236, 226, 190), (120, 90, 60), 5, 328.8)                    # a poster of a plane
    paper_plane(d, cam, (-270, 250, 328.0), 0.1, 1.2)
    # the yard: a tree, lamp posts, a bench, a bike rack, a flag pole
    tree3(d, cam, 520, 270, 230, 4)
    tree3(d, cam, -300, 280, 210, 9, (56, 118, 70))
    lamp3(st, d, cam, 380, 230, 290)
    lamp3(st, d, cam, -140, 230, 290)
    bench3(d, cam, 20, 210)
    for j in range(5):
        seg3(d, cam, np.array([440 + j * 16, 0, 190]), np.array([440 + j * 16, 26, 190]), (150, 156, 170, 255), 4)
    seg3(d, cam, np.array([440, 26, 190]), np.array([504, 26, 190]), (150, 156, 170, 255), 4)
    seg3(d, cam, np.array([-60, 0, 280]), np.array([-60, 330, 280]), (200, 204, 214, 255), 5)
    bb(d, cam, (-30, 316, 280), [(-30, 10), (30, 10), (30, -14), (-30, -14)], (206, 56, 60, 255), (120, 20, 24, 255), 1.4)
    gblob(st, cam, (140, 220, 120), 900, (255, 190, 130), 0.2, 0.8)
    for j in range(8):                                                                  # dropped leaves and paper
        p = (-100 + (j * 133) % 700, 1.0, -120 + (j * 71) % 160)
        bb(d, cam, p, [(-7, -3), (7, -3), (7, 3), (-7, 3)], [(200, 140, 70, 255), (180, 90, 60, 255)][j % 2])
    ex = {}
    # the paper plane: thrown at 0.4 s, lands at x = 190, then a boy stamps on it
    fly = prog(u, 0.4, 1.35)
    px = lerp(10.0, 190.0, fly)
    py = 100 + 70 * math.sin(math.pi * min(fly, 1.0)) - 96 * fly * fly
    if u < 1.9:
        paper_plane(d, cam, (px, max(8.0, py), -10), -0.25 + 0.5 * fly, 1.3)
    else:
        paper_plane(d, cam, (190, 6, -10), 0.0, 1.3, crumpled=smooth(prog(u, 1.9, 2.1)))
    for i, (bx, ph_) in enumerate(((255, 0.0), (350, 0.6))):
        p = stand(u + ph_, bx, 20, math.pi, 0.95)
        la = smooth(prog(u, 1.0 + 0.3 * i, 1.4 + 0.3 * i))
        sh = math.sin(u * 20 + i * 2) * 5 * la
        p = {j: v + np.array([0.0, sh if j in ("head", "neck") else 0.0, 0.0]) for j, v in p.items()}
        if i == 0:
            stamp = smooth(prog(u, 1.7, 1.95)) * (1 - smooth(prog(u, 2.1, 2.4)))
            p = B.limb_ik(p, 0.95, {"r": (-90 * la * (1 - stamp), 50 * la, 0)}, {"l": (-70 * stamp, 40 * stamp, 0)})
        else:
            p = B.limb_ik(p, 0.95, {"r": (-80 * la, 40 * la, 0)}, {})
        sp, q = fig(st, cam, p, math.pi + 1.0, OTHERS[i + 1], "laugh" if la > 0.3 else "smug", 0.95, floor_y=0.0)
        ex["b%d" % i] = sp
    throw = smooth(prog(u, 0.2, 0.42))
    k = 0.8
    if u < 2.5:
        hx = -20.0
        p = stand(u, hx, -10, 0.0, k)
        arm = (60 * math.sin(math.pi * clamp((u - 0.2) / 0.4)), 30 + 80 * math.sin(math.pi * clamp((u - 0.2) / 0.4)), 0) if u < 0.7 else (0, 0, 0)
        p = B.limb_ik(p, k, {"r": arm}, {})
        sad = smooth(prog(u, 1.6, 2.2))
        if sad > 0.01:
            p = N.blendp_(p, loop_s(SADC, 0.3, 3.0, u, hx, -10, 0.0, k), sad)
    else:
        t = u - 2.5
        hx = lerp(-20.0, 150.0, smooth(clamp(t / 1.5)))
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
    cam = cam_at((90, 190, 0), -0.3 + 0.07 * u, 0.05, 780, w, h, 0.6)
    d = ImageDraw.Draw(st)
    sky(st, (40, 34, 66), (120, 80, 96), stars=False)
    A.floor_quad(d, cam, (80, 82, 98), -1000, 1000, -400, 420)
    for xx in range(-1000, 1000, 160):                                                        # floor panels, yellow lines
        seg3(d, cam, np.array([xx, 0.3, -400]), np.array([xx, 0.3, 420]), (100, 102, 120, 255), 2)
    poly3(d, cam, [(-1000, 0.5, 120), (1000, 0.5, 120), (1000, 0.5, 134), (-1000, 0.5, 134)], (236, 196, 70, 255))
    # the hangar: ribbed metal, big sliding door open to the sunset, roof trusses, hanging lamps
    wall = (86, 80, 112)
    poly3(d, cam, [(-1000, 0, 420), (1000, 0, 420), (1000, 1100, 420), (-1000, 1100, 420)], wall + (255,))
    for xx in np.arange(-700, 800, 34):
        seg3(d, cam, np.array([xx, 0, 419]), np.array([xx, 1100, 419]), tint(wall, 0.84) + (255,), 3)
    for xx in (-600, -200, 200, 600):                                                         # roof trusses
        seg3(d, cam, np.array([xx, 700, 400]), np.array([xx + 200, 900, 400]), (60, 56, 80, 255), 6)
        seg3(d, cam, np.array([xx + 200, 900, 400]), np.array([xx + 400, 700, 400]), (60, 56, 80, 255), 6)
    for xx in (-400, 0, 400):
        T.wframe(d, cam, xx - 70, xx + 70, 640, 760, (236, 170, 110), (60, 56, 80), 6, 417.0)
    for yy in (180, 360, 540, 720, 900, 1080):
        seg3(d, cam, np.array([-1000, yy, 418]), np.array([1000, yy, 418]), tint(wall, 0.7) + (255,), 6)
    T.wrect(d, cam, -430, -60, 0, 340, (236, 156, 96), 418.0)                                 # the open door: sunset outside
    T.wrect(d, cam, -430, -60, 220, 340, (130, 90, 130), 417.8)
    for j in range(8):
        T.wrect(d, cam, -420 + j * 46, -390 + j * 46, 0, 10, (255, 236, 160), 417.6)          # runway lights
    seg3(d, cam, np.array([-430, 0, 417]), np.array([-430, 340, 417]), (150, 146, 170, 255), 8)
    seg3(d, cam, np.array([-60, 0, 417]), np.array([-60, 340, 417]), (150, 146, 170, 255), 8)
    gblob(st, cam, (-240, 140, 380), 700, (255, 176, 110), 0.3)
    T.wtext(st, cam, 300, 470, "HANGAR 2", 40, (240, 226, 200), 417.0)
    for lx in (-300, 60, 420, 780):
        seg3(d, cam, np.array([lx, 520, 380]), np.array([lx, 580, 380]), (60, 60, 76, 255), 3)
        poly3(d, cam, [(lx - 40, 500, 380), (lx + 40, 500, 380), (lx + 20, 520, 380), (lx - 20, 520, 380)], (70, 72, 90, 255))
        gblob(st, cam, (lx, 500, 380), 460, (255, 226, 170), 0.35)
        gblob(st, cam, (lx, 6, 300), 700, (255, 226, 170), 0.12, 0.22)
    # tools: a pegboard, a red toolbox, a stack of tires, oil drums, a ladder
    T.wrect(d, cam, 340, 620, 150, 330, (120, 96, 70), 416.0)
    for j in range(7):
        T.wrect(d, cam, 360 + j * 36, 376 + j * 36, 180 + (j % 3) * 28, 300, [(200, 200, 210, ), (220, 70, 60), (90, 140, 200)][j % 3], 415.5)
    box(d, cam, 360, 470, 0, 70, 340, 400, (190, 50, 50))
    box(d, cam, 360, 470, 70, 80, 340, 400, (150, 36, 36))
    for j in range(3):
        c = cam.pt((600, 18 + j * 34, 300))
        zz = cam.scale_at((600, 18, 300))
        ell(d, c[0], c[1], 44 * zz, 20 * zz, (24, 24, 30, 255), (70, 70, 84, 255), 2.0)
    for dx in (700, 760):
        box(d, cam, dx - 24, dx + 24, 0, 80, 330, 378, (60, 110, 170))
        seg3(d, cam, np.array([dx - 24, 40, 330]), np.array([dx + 24, 40, 330]), (40, 80, 130, 255), 3)
    for sx in (-80, -40):
        seg3(d, cam, np.array([sx, 0, 360]), np.array([sx + 20, 220, 400]), (200, 170, 90, 255), 5)
    ex = {}
    # the plane, bigger, with landing gear and lights
    px, py, pz = 120.0, 124.0, 230.0
    prop_plane(d, cam, (px, py, pz), 1.1, 1.0, prop_t=u)
    for wx, wy, r_ in ((70, 40, 22), (170, 40, 22), (-60, 30, 12)):
        c = cam.pt((px + wx - 120, 12 + wy * 0.0 + r_ * 0.7, pz - 2))
        zz = cam.scale_at((px, 20, pz))
        seg3(d, cam, np.array([px + wx - 120, 12 + r_ * 1.6, pz - 2]), np.array([px + wx - 120, 70, pz - 2]), (80, 84, 100, 255), 5)
        ell(d, c[0], c[1], r_ * zz * 1.0, r_ * zz * 1.0, (26, 26, 34, 255), (120, 124, 140, 255), 2.0)
    for tx_, tz_ in ((-200, -120), (260, -150)):                                          # foreground: tires and a cone
        for j in range(3):
            c = cam.pt((tx_, 14 + j * 28, tz_))
            zz = cam.scale_at((tx_, 14, tz_))
            ell(d, c[0], c[1], 40 * zz, 18 * zz, (24, 24, 30, 255), (72, 72, 86, 255), 2.0)
    poly3(d, cam, [(380, 0, -130), (410, 0, -130), (400, 48, -124), (390, 48, -124)], (240, 120, 40, 255))
    gblob(st, cam, (px + 150, py + 20, pz - 20), 220, (255, 226, 170), 0.22)
    # the bucket, the hose, suds
    box(d, cam, 20, 76, 0, 52, -50, 6, (60, 130, 200))
    box(d, cam, 18, 78, 52, 58, -52, 8, (40, 90, 150))
    for a_ in np.linspace(0, 1, 18):
        seg3(d, cam, np.array([-130 + a_ * 160, 8 + 12 * math.sin(a_ * 6), -90 + 30 * a_]), np.array([-130 + (a_ + 0.06) * 160, 8 + 12 * math.sin((a_ + 0.06) * 6), -90 + 30 * (a_ + 0.06)]), (60, 140, 90, 255), 6)
    k = 0.85
    p = loop_s(MOP, 0.5, 3.4, u, 0, 60, math.pi / 2 - 0.4, k)
    sp, q = fig(st, cam, p, -math.pi / 2 + 0.7, HERO, "tired", k, floor_y=0.0)
    hat(st, cam, q, k, "red", 0.0)
    ex["h"] = sp
    for j in range(16):                                                                # soap suds on the belly
        a = (u * 1.5 + j * 0.13) % 1.0
        c = cam.pt((40 + (j * 53) % 250, py - 12 + 22 * math.sin(j + u * 3), pz - 10))
        ell(d, c[0], c[1], 12 + 9 * a, 12 + 9 * a, (255, 255, 255, int(200 * (1 - a))), (190, 210, 235, 120), 1.2)
    # the man who stops his car: a black car with its lights on, and a man laughing
    box(d, cam, 560, 900, 26, 84, -60, 80, (14, 14, 20))
    box(d, cam, 620, 800, 84, 128, -50, 70, (28, 32, 48))
    gblob(st, cam, (560, 58, 10), 260, (255, 240, 200), 0.55)
    for wx in (600, 860):
        c = cam.pt((wx, 26, -62))
        zz = cam.scale_at((wx, 26, -62))
        ell(d, c[0], c[1], 28 * zz, 28 * zz, (8, 8, 12, 255), (120, 124, 140, 255), 3.0)
    pm = stand(u, 480, -90, math.pi + 0.3, 0.9)
    pm = B.limb_ik(pm, 0.9, {"r": (-60, 70, 0)}, {})
    spm, _ = fig(st, cam, pm, math.pi + 1.2, OTHERS[3], "laugh" if u > 1.0 else "smug", 0.9, floor_y=0.0)
    ex["m"] = spm
    return ex


# ================================================================ 4  SIMULATOR
def s4(st, w, h, u):
    cam = cam_at((10, 150, 0), 0.55 - 0.1 * u, 0.07, 800, w, h, 0.58)
    d = ImageDraw.Draw(st)
    sky(st, (6, 8, 18), (14, 18, 36), stars=False)
    bad = u < 1.2
    # the room: hazard-striped floor, a rack of equipment, ceiling lights
    A.floor_quad(d, cam, (24, 28, 44), -700, 700, -400, 360)
    for xx in range(-700, 700, 90):
        seg3(d, cam, np.array([xx, 0.3, -400]), np.array([xx, 0.3, 360]), (34, 40, 62, 255), 2)
    for j in range(14):
        poly3(d, cam, [(-300 + j * 46, 0.6, -150), (-270 + j * 46, 0.6, -150), (-246 + j * 46, 0.6, -128), (-276 + j * 46, 0.6, -128)], (236, 196, 60, 255) if j % 2 == 0 else (26, 28, 40, 255))
    poly3(d, cam, [(-700, 0, 360), (700, 0, 360), (700, 700, 360), (-700, 700, 360)], (18, 24, 46, 255))
    for xx in (-520, -430, -340):                                                           # equipment racks with blinking LEDs
        box(d, cam, xx - 36, xx + 36, 0, 280, 300, 350, (30, 34, 54))
        for j in range(10):
            c = cam.pt((xx - 24 + (j % 2) * 28, 30 + j * 24, 299))
            ell(d, c[0], c[1], 3, 3, [(60, 230, 120, 255), (60, 140, 255, 255), (255, 90, 80, 255)][(j + int(u * 4) + int(xx)) % 3])
    for lx in (-240, 0, 240):
        gblob(st, cam, (lx, 640, 120), 360, (170, 200, 255), 0.3)
        gblob(st, cam, (lx, 4, 40), 520, (120, 160, 255), 0.12, 0.22)
    # a big wrap-around screen with the horizon, the instruments drawn over it
    ws = [(200, 120, -200), (200, 120, 200), (200, 440, 200), (200, 440, -200)]
    poly3(d, cam, ws, (110, 170, 230, 255) if not bad else (70, 96, 150, 255))
    tilt = (0.8 * smooth(prog(u, 0.2, 1.15))) if bad else 0.0
    hy = 250 + (40 * math.sin(u * 3) if bad else 0)
    poly3(d, cam, [(201, hy - 150 * (1 + tilt), -200), (201, hy - 150 * (1 - tilt), 200), (201, 120, 200), (201, 120, -200)], (56, 128, 66, 255))
    for j in range(6):
        seg3(d, cam, np.array([202, hy + 40 - j * 26, -50]), np.array([202, hy + 40 - j * 26 + 3 * tilt * 40, 50]), (230, 255, 230, 120), 2)
    c = cam.pt((202, 300, 0))
    zz = cam.scale_at((202, 300, 0))
    ell(d, c[0], c[1], 22 * zz, 22 * zz, (0, 0, 0, 0), (120, 255, 150, 220), 2.4)
    for sg in (-1, 1):
        seg3(d, cam, np.array([202, 120, sg * 200]), np.array([202, 440, sg * 200]), (60, 66, 96, 255), 8)
    # the pod: platform on hydraulic legs, the dash, the seat, the yoke
    box(d, cam, -90, 200, 30, 44, -150, 150, (48, 54, 80))
    for sx, sz in ((-70, -120), (-70, 120), (170, -120), (170, 120)):
        seg3(d, cam, np.array([sx, 0, sz]), np.array([sx, 30, sz]), (150, 156, 176, 255), 12)
        seg3(d, cam, np.array([sx, 0, sz]), np.array([sx, 14, sz]), (90, 96, 118, 255), 16)
    box(d, cam, 120, 196, 74, 150, -150, 150, (40, 46, 72))
    box(d, cam, 120, 196, 150, 158, -150, 150, (28, 32, 52))
    for j, zz2 in enumerate((-110, -40, 40, 110)):
        poly3(d, cam, [(119, 90, zz2 - 26), (119, 90, zz2 + 26), (119, 138, zz2 + 26), (119, 138, zz2 - 26)], [(40, 130, 220, 255), (50, 200, 130, 255), (230, 170, 60, 255), (40, 130, 220, 255)][j])
        gblob(st, cam, (118, 114, zz2), 120, [(40, 130, 220), (50, 200, 130), (230, 170, 60), (40, 130, 220)][j], 0.3)
    T.chair(d, cam, -10, 0, (110, 70, 50), 74)
    box(d, cam, 70, 80, 90, 134, -10, 10, (30, 30, 40))
    seg3(d, cam, np.array([74, 134, -30]), np.array([74, 134, 30]), (30, 30, 40, 255), 8)
    ex = {}
    k = 0.9
    ps = loop_s(SITC, 4.6, 7.4, u, -10, 0, 0.0, k)
    low = min(ps["fl"][1], ps["fr"][1])
    ps = shift3(ps, 0.0, -low + 44.0, 0.0)
    ps = B.limb_ik(ps, k, {"l": (55, 20, 0), "r": (55, 20, 0)}, {})
    if bad:
        ps = {j: v + np.array([0.0, 0.0, 0.0]) for j, v in ps.items()}
    sp, q = fig(st, cam, ps, -0.5, HERO, "nervous" if bad else "determined", k)
    hat(st, cam, q, k, "red", 1.0)
    ex["h"] = sp
    pi_ = stand(u, -130, -70, 0.0, 0.9)
    pi_ = B.limb_ik(pi_, 0.9, {"r": (40, 40, 0)}, {})
    spi, qi = fig(st, cam, pi_, -0.4, OTHERS[1], "shocked" if 1.2 < u < 1.9 else "neutral", 0.9, floor_y=0.0)
    box(d, cam, qi["hr"][0] - 8, qi["hr"][0] + 8, qi["hr"][1] - 12, qi["hr"][1] + 12, qi["hr"][2] - 3, qi["hr"][2] + 3, (210, 200, 170))
    if 1.15 <= u < 2.1:
        gblob(st, cam, (60, 300, 0), 900, (255, 40, 40), 0.5 * (1.0 - smooth(prog(u, 1.6, 2.1))))
    return ex


# ================================================================ 5  FLIGHT HOURS
def s5(st, w, h, u):
    fly = prog(u, 1.0, 3.0)
    px = 0.0 + 700.0 * smooth(prog(u, 0.0, 1.5)) + (1500.0 * fly ** 2 if u > 1.0 else 0)
    py = 22.0 + 560.0 * fly ** 2
    cam = cam_at((px + 150, 170 + 0.75 * py, 0), -0.25, 0.0 - 0.1 * fly, 1000, w, h, 0.5)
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
    A.floor_quad(d, cam, (46, 64, 52), cx - 3000, cx + 3200, -60, 1000)
    A.floor_quad(d, cam, (56, 58, 70), cx - 3000, cx + 3200, -50, 140)
    A.floor_quad(d, cam, (26, 30, 40), cx - 3000, cx + 3200, -400, -50)
    for xx in np.arange(int((cx - 3000) // 120) * 120, cx + 3200, 120):
        poly3(d, cam, [(xx, 0.5, 8), (xx + 60, 0.5, 8), (xx + 60, 0.5, 14), (xx, 0.5, 14)], (230, 224, 200, 255))
        gblob(st, cam, (xx, 6, 150), 60, (255, 220, 120), 0.5)
        gblob(st, cam, (xx, 6, -130), 60, (255, 220, 120), 0.5)
    seg3(d, cam, np.array([cx + 900, 0, 400]), np.array([cx + 900, 260, 400]), (70, 66, 86, 255), 14)
    box(d, cam, cx + 860, cx + 940, 260, 320, 380, 420, (90, 86, 110))
    prop_plane(d, cam, (px, py + 50, -20), 1.5, 1.0, tilt=0.5 * smooth(prog(u, 1.2, 2.2)) + 0.1 * math.sin(u * 4) * (u > 1.4), prop_t=u * 2)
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
    poly3(d, cam, [(-900, 0, 400), (900, 0, 400), (900, 560, 400), (-900, 560, 400)], (34, 40, 78, 255))
    for sg in (-1, 1):                                                                           # velvet curtains with folds
        for j in range(9):
            xx = sg * (380 + j * 36)
            poly3(d, cam, [(xx - 18, 0, 380), (xx + 18, 0, 380), (xx + 18, 560, 380), (xx - 18, 560, 380)], tint((150, 28, 48), 0.7 + 0.35 * (j % 2)) + (255,))
    T.wframe(d, cam, -300, 300, 400, 520, (20, 28, 60), (210, 170, 70), 8, 398)
    T.wtext(st, cam, 0, 460, "SKYVIEW AVIATION ACADEMY", 34, (240, 214, 150), 397.0)
    airliner(d, cam, (80, 250, 392), 0.7, 1.0)
    box(d, cam, -420, 420, 0, 36, -60, 120, (70, 58, 50))                                      # the stage
    for xx in (-400, -250, -100, 50, 200, 350):                                                  # velvet rope
        seg3(d, cam, np.array([xx, 36, -80]), np.array([xx, 80, -80]), (210, 170, 70, 255), 5)
    seg3(d, cam, np.array([-400, 76, -80]), np.array([350, 70, -80]), (140, 30, 44, 255), 4)
    for sx in (-260, 0, 260):
        poly3(d, cam, [(sx - 20, 600, 120), (sx + 20, 600, 120), (sx + 120, 40, 40), (sx - 120, 40, 40)], (255, 236, 190, 12))
        gblob(st, cam, (sx, 560, 60), 460, (255, 236, 190), 0.35, 0.7)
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
    sky(st, (6, 8, 20), (20, 26, 50), stars=False)
    A.floor_quad(d, cam, (46, 52, 78), cxr - 1200, cxr + 1200, -400, 460)
    for xx in np.arange(int((cxr - 1200) // 140) * 140, cxr + 1200, 140):
        seg3(d, cam, np.array([xx, 0.3, -400]), np.array([xx, 0.3, 460]), (66, 74, 104, 255), 2)
    poly3(d, cam, [(cxr - 1200, 0, 480), (cxr + 1200, 0, 480), (cxr + 1200, 700, 480), (cxr - 1200, 700, 480)], (20, 26, 52, 255))
    for xx in np.arange(int((cxr - 1200) // 260) * 260, cxr + 1200, 260):                       # tall windows onto the apron at dusk
        for j, (y0_, y1_, cl) in enumerate(((60, 180, (24, 30, 64)), (180, 300, (48, 56, 110)), (300, 420, (120, 84, 120)), (420, 520, (230, 130, 90)))):
            T.wrect(d, cam, xx + 10, xx + 250, y0_, y1_, cl, 478.0)
        seg3(d, cam, np.array([xx + 10, 60, 477]), np.array([xx + 10, 520, 477]), (100, 110, 150, 255), 6)
    for xx in np.arange(int((cxr - 1200) // 90) * 90, cxr + 1200, 90):                         # apron lights
        T.wrect(d, cam, xx, xx + 10, 56, 62, (255, 226, 150), 477.0)
    airliner(d, cam, (cxr - 80, 250, 470), 0.62, 1.0)
    for ex_, ey_ in ((-260, 230), (-120, 232), (60, 236)):
        gblob(st, cam, (cxr + ex_, ey_, 462), 60, (255, 240, 200), 0.4)
    box(d, cam, cxr + 120, cxr + 360, 160, 230, 400, 470, (60, 66, 96))                        # the jet bridge
    gblob(st, cam, (cxr + 240, 190, 390), 380, (255, 214, 140), 0.35)
    T.wframe(d, cam, cxr + 300, cxr + 420, 30, 330, (255, 214, 140), (60, 66, 90), 8, 476)
    T.wtext(st, cam, cxr + 360, 350, "GATE 12", 24, (255, 226, 160), 476.0)
    T.wrect(d, cam, cxr - 340, cxr - 40, 500, 640, (10, 14, 30), 476.0)
    for j, (line_, yy) in enumerate((("21:40 NEW YORK  BOARDING", 610), ("21:55 CHICAGO  ON TIME", 570), ("22:05 DENVER  DELAYED", 530))):
        T.wtext(st, cam, cxr - 190, yy, line_, 17, (255, 200, 90), 475.5)
    for lx in np.arange(int((cxr - 1200) // 200) * 200, cxr + 1200, 200):                         # ceiling lights and their pools
        gblob(st, cam, (lx, 690, 300), 380, (236, 240, 255), 0.28)
        gblob(st, cam, (lx, 4, 140), 560, (210, 226, 255), 0.12, 0.22)
    for xx in np.arange(int((cxr - 1200) // 300) * 300 + 80, cxr + 1200, 300):                  # seats
        for j in range(3):
            box(d, cam, xx + j * 50, xx + j * 50 + 42, 24, 36, 300, 344, (36, 44, 80))
            box(d, cam, xx + j * 50, xx + j * 50 + 42, 36, 82, 338, 344, (36, 44, 80))
        seg3(d, cam, np.array([xx + 20, 0, 322]), np.array([xx + 20, 24, 322]), (80, 86, 110, 255), 5)
    T.plant(d, cam, cxr - 480, 330, 0, 1.5)
    T.plant(d, cam, cxr + 560, 330, 0, 1.5)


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
    paper_plane(d, cam, qc["hr"] + np.array([0.0, 10.0, -6.0]), 0.4, 1.0)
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
            st.alpha_composite(Image.new("RGBA", st.size, (200, 214, 255, 60)))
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
        poly3(d, cam, [(150, 128, -120), (150, 128, 120), (150, 330, 120), (150, 330, -120)], (40, 50, 76, 255) if not flash else (110, 128, 180, 255))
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
        ex["h"] = sp
        if flash:
            st.alpha_composite(Image.new("RGBA", st.size, (210, 224, 255, 50)))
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
    paper_plane(d, cam, qc["hr"] + np.array([0.0, 10.0, -6.0]), 0.4, 1.0)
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
            say_overlay(im, u, 1.0, 2.8, "YOU? A PILOT?", ex["b0"], -60, -110, 40)
            a = smooth(prog(u, 1.7, 1.9)) * (1 - smooth(prog(u, 2.8, 3.0)))
            sp = ex["b0"]
            C.faded(im, a, lambda d: PW.spaced(d, sp["head"][0], sp["head"][1] - 235, "NEVER.", font(BOLD, 56), (236, 56, 60, 255), 4))
        if ex.get("b1"):
            say_overlay(im, u, 1.5, 3.2, "HA HA HA", ex["b1"], 70, -110, 40)
    if i == 2:
        a = smooth(prog(u, 0.1, 0.4))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 190, "PAYING FOR FLIGHT LESSONS.", font(BOLD, 40), (246, 246, 250, 255), 4))
        if ex.get("m"):
            say_overlay(im, u, 1.0, 2.9, "STILL WASHING PLANES?", ex["m"], -20, -110, 40)
    if i == 3:
        if 1.15 <= u < 2.1:
            C.overlay(im, (200, 20, 20, int(70 * (1.0 - smooth(prog(u, 1.6, 2.1))))))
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
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 1420, "HE NEVER ARGUED.", font(BOLD, 60), (214, 222, 240, 255), 5))
        C.faded(im, a2, lambda d: PW.spaced(d, W / 2, 1510, "HE JUST TOOK OFF.", font(BOLD, 66), GOLD + (255,), 5))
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
