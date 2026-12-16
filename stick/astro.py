#!/usr/bin/env python3
"""THE KID THEY LAUGHED AT WALKED ON THE MOON - portrait 1080x1920, ~25 s. Same idea and beats as the owner's reference, our own design.

Full screen, one hero (a boy who grows up through the film), a 3D camera that is always moving, a YEARS counter.

1 CAREER DAY   the boy puts his hand up: "I WANT TO BE AN ASTRONAUT". The class laughs: "YOU'RE DREAMING" / "HAHAHA".
2 NIGHT AFTER NIGHT   he studies at his desk under a lamp, star charts on the wall, the window turning night/day.
3 NO ONE WATCHING     he runs in the rain at night.
4 PUSHING PAST LIMITS a gyroscope trainer: he spins inside rotating rings.
5 ALWAYS LOOKING UP   a telescope on the roof.
6 NUMBERS DON'T LIE   the blackboard fills with equations while he points at them.
7 T-MINUS ZERO        he walks to the rocket; countdown; launch.
8 HOME LOOKS SMALL FROM HERE   the Moon: the lander, the flag, the Earth.
9 BACK HOME           a black car, the same classmates cheering. "WAIT... I KNOW HIM" / "HE ACTUALLY DID IT..."
END THEY LAUGHED AT THE DREAM. / THEY CLAPPED FOR THE LANDING.

Motion (all CMU): idle 79_73, sit 13_04, typing 79_85, sad 79_71, joy 79_69, run 09_01, walk 07_01.

    python3 stick/astro.py --stills [t ...]   -> stick/astro/stills.png
    python3 stick/astro.py stick/astro.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
NAME = "astro"
FPS, SR, SPEED = 30, 44100, 1.15
BOLD = N.BOLD
IDLE, SITC, TYPEC, SADC, JOY = "079/79_73", "013/13_04", "079/79_85", "079/79_71", "079/79_69"

DUR = [3.8, 2.7, 2.7, 2.7, 2.4, 2.8, 3.8, 3.4, 4.0]
STARTS = [sum(DUR[:i]) for i in range(len(DUR))]
VDUR = sum(DUR)
NF = int(round(VDUR / SPEED * FPS))
T_END_TXT = VDUR - 3.4

HERO = dict(body=(236, 238, 244))
KIDS = [dict(body=(120 + 8 * i, 128 + 6 * i, 150 + 4 * i)) for i in range(6)]
WOOD = (120, 84, 58)


def fig(st, cam, p, hd, spec, expr, k, floor_y=None):
    return B.fig(st, cam, p, hd, spec, expr, k, floor_y)


def stand_pose(t, x, z, hd, k):
    return loop_s(IDLE, 0.3, 2.5, t, x, z, hd, k)


def rot_pose(p, c, ang):
    """rotate a pose about the z axis (the x-y plane) around the point c"""
    ca, sa = math.cos(ang), math.sin(ang)
    out = {}
    for j, v in p.items():
        d = v - c
        out[j] = np.array([c[0] + d[0] * ca - d[1] * sa, c[1] + d[0] * sa + d[1] * ca, v[2]])
    return out


def floor_quad(d, cam, col, x0, x1, z0, z1, y=0.0):
    poly3(d, cam, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], col + (255,))


def helmet(st, cam, q, k):
    """a glass helmet and a white backpack (drawn after the figure)"""
    d = ImageDraw.Draw(st)
    h = q["head"]
    c = cam.pt(h)
    z = cam.scale_at(h)
    R = 38.0 * T.S * k * z * 1.2
    ell(d, c[0], c[1], R, R, (170, 210, 255, 30), (225, 235, 250, 200), 2.2)
    ell(d, c[0] - R * 0.35, c[1] - R * 0.4, R * 0.28, R * 0.18, (255, 255, 255, 150))


def backpack(d, cam, q, k, hd):
    n = q["neck"]
    h = q["hip"]
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    mid = (n * 0.6 + h * 0.4) - f * 24 * k
    box(d, cam, mid[0] - 14 * k, mid[0] + 14 * k, mid[1] - 36 * k, mid[1] + 20 * k, mid[2] - 20 * k, mid[2] + 20 * k, (210, 214, 224))


# ================================================================ 1  CAREER DAY
def s1(st, w, h, u):
    cam = cam_at((150 + 24 * u, 105, 0), -0.38 + 0.04 * u, 0.1, 880, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (10, 14, 30), (26, 34, 60), stars=False)
    floor_quad(d, cam, (96, 68, 50), -900, 1000, -500, 330)
    for xx in range(-900, 1000, 90):
        seg3(d, cam, np.array([xx, 0.3, -500]), np.array([xx, 0.3, 330]), (74, 52, 38, 255), 2)
    poly3(d, cam, [(-900, 0, 330), (1000, 0, 330), (1000, 480, 330), (-900, 480, 330)], (38, 54, 86, 255))              # the wall
    poly3(d, cam, [(1000, 0, -500), (1000, 0, 330), (1000, 480, 330), (1000, 480, -500)], (30, 42, 70, 255))
    T.wframe(d, cam, -300, 330, 110, 340, (30, 86, 66), (110, 78, 52), 8, 328)                                              # the blackboard
    T.wtext(st, cam, 15, 262, "CAREER DAY", 76, (240, 240, 232), 326.0)
    seg3(d, cam, np.array([-260, 220, 326]), np.array([280, 220, 326]), (210, 214, 206, 200), 3)
    T.clock_wall(d, cam, 20, 410, 30, u * 3)
    for xx, cl in ((-520, (200, 90, 80)), (-450, (230, 190, 90)), (-380, (90, 150, 210))):                                   # posters: planets
        T.wframe(d, cam, xx - 26, xx + 26, 190, 260, cl, (40, 30, 24), 4, 328)
        c = cam.pt((xx, 225, 327))
        ell(d, c[0], c[1], 16 * cam.scale_at((xx, 225, 327)), 16 * cam.scale_at((xx, 225, 327)), (250, 240, 220, 255))
    T.wframe(d, cam, 560, 700, 150, 330, (24, 40, 80), (70, 60, 50), 8, 328)                                                 # the window: a night sky
    rg = np.random.default_rng(2)
    for _ in range(14):
        c = cam.pt((rg.uniform(570, 690), rg.uniform(160, 320), 327))
        ell(d, c[0], c[1], 2, 2, (240, 240, 255, 255))
    for xx in (-120, 80, 280):                                                                                              # ceiling lights
        gblob(st, cam, (xx, 470, 100), 520, (255, 236, 190), 0.26, 0.5)
    T.plant(d, cam, -640, 240)
    # desks (facing left) and the class
    kids = [(210, 90), (210, -50), (340, 90), (340, -50), (470, 20)]
    for i, (dx, dz) in enumerate(kids):
        T.desk(d, cam, dx - 36, dx + 36, dz - 40, dz + 40, 76, WOOD)
        T.chair(d, cam, dx + 78, dz, (60, 90, 150), 44)
    ex = {}
    hero_x = -90 + 18 * smooth(prog(u, 0, 1.0))
    for i, (dx, dz) in sorted(enumerate(kids), key=lambda a: -a[1][1]):
        p = loop_s(SITC, 4.6, 7.4, u + i * 0.3, dx + 78, dz, math.pi, 0.72)
        low = min(p["fl"][1], p["fr"][1])
        p = shift3(p, 0.0, -low + 0.0, 0.0)
        la = smooth(prog(u, 1.4 + 0.15 * i, 1.8 + 0.15 * i))
        sh = math.sin(u * 22 + i * 1.7) * 5 * la
        p = {j: v + np.array([0.0, sh if j in ("head", "neck", "el", "er") else 0.0, 0.0]) for j, v in p.items()}
        if i in (0, 1, 3):
            p = B.limb_ik(p, 0.72, {"r": (-80 * la, 40 * la, 0)}, {})
        sp, q = fig(st, cam, p, math.pi + 1.15, KIDS[i], "laugh" if la > 0.3 else "neutral", 0.72)
        if i == 0:
            ex["k1"] = sp
        if i == 3:
            ex["k2"] = sp
    # the boy
    hp = smooth(prog(u, 0.1, 0.45)) * (1 - smooth(prog(u, 2.3, 2.9)))
    p = stand_pose(u, hero_x, -10, 0.0, 0.72)
    p = B.limb_ik(p, 0.72, {"r": (6, 96 * hp, 0)}, {})
    sad = smooth(prog(u, 2.2, 2.9))
    if sad > 0.01:
        p = N.blendp_(p, loop_s(SADC, 0.3, 3.0, u, hero_x, -10, 0.0, 0.72), sad)
    sp, q = fig(st, cam, p, -0.3, HERO, "happy" if u < 1.6 else "sad", 0.72, floor_y=0.0)
    ex["h"] = sp
    return ex


# ================================================================ 2  NIGHT AFTER NIGHT
def s2(st, w, h, u):
    cam = cam_at((10 * math.sin(u * 0.5), 110, 0), 0.45 - 0.1 * u, 0.14, 760, w, h, 0.56)
    d = ImageDraw.Draw(st)
    sky(st, (14, 12, 22), (40, 28, 30), stars=False)
    floor_quad(d, cam, (92, 62, 44), -700, 700, -400, 200)
    poly3(d, cam, [(-700, 0, 200), (700, 0, 200), (700, 460, 200), (-700, 460, 200)], (34, 38, 66, 255))
    # the star chart
    T.wframe(d, cam, -250, 200, 150, 400, (14, 20, 48), (90, 70, 50), 6, 198)
    rg = np.random.default_rng(4)
    pts = [(rg.uniform(-230, 180), rg.uniform(170, 380)) for _ in range(16)]
    for a, b in zip(pts, pts[1:]):
        seg3(d, cam, np.array([a[0], a[1], 197]), np.array([b[0], b[1], 197]), (110, 140, 210, 200), 1.6)
    for x, y in pts:
        c = cam.pt((x, y, 196.5))
        z = cam.scale_at((x, y, 196.5))
        ell(d, c[0], c[1], 4 * z, 4 * z, (255, 240, 200, 255))
    T.wtext(st, cam, -20, 160, "ORBITS    DELTA-V    SOLAR SYSTEM", 14, (150, 170, 220), 196.0)
    for j, (x, y, cl) in enumerate(((-300, 380, (236, 190, 120)), (-300, 330, (150, 210, 160)), (-300, 280, (230, 140, 150)), (260, 360, (140, 180, 230)), (260, 300, (236, 200, 120)))):
        T.wrect(d, cam, x - 22, x + 22, y - 22, y + 22, cl, 197.0)
    # the window: night, then dawn, then night
    skyc = [(18, 24, 60), (80, 90, 150), (240, 170, 110), (18, 24, 60)]
    ph_ = (u / DUR[1]) * 3.0
    i0 = min(int(ph_), 2)
    c_ = tuple(int(lerp(skyc[i0][j], skyc[i0 + 1][j], smooth(ph_ - i0))) for j in range(3))
    T.wframe(d, cam, 280, 440, 170, 340, c_, (80, 62, 46), 7, 198)
    # the desk, the lamp, the papers
    T.desk(d, cam, -190, 190, -170, -30, 78, WOOD)
    box(d, cam, -90, 80, 78, 80, -150, -60, (236, 232, 218))
    for j in range(5):
        box(d, cam, -170 + j * 22, -158 + j * 22, 78, 80 + (j % 3) * 4, -110, -80, [(200, 90, 80), (90, 150, 210), (230, 190, 90)][j % 3])
    lamp = np.array([130.0, 78.0, -70.0])
    seg3(d, cam, lamp, lamp + np.array([-10, 70, 0]), (60, 60, 70, 255), 5)
    seg3(d, cam, lamp + np.array([-10, 70, 0]), lamp + np.array([-60, 86, 0]), (60, 60, 70, 255), 5)
    gblob(st, cam, (60, 90, -70), 480, (255, 200, 120), 0.5)
    gblob(st, cam, (-20, 130, -20), 700, (255, 190, 110), 0.16, 0.8)
    T.chair(d, cam, 0, -10, (110, 70, 50), 44)
    ex = {}
    base = loop_s(SITC, 4.6, 7.4, u, 0, -10, -math.pi / 2, 0.8)
    up = loop_s(TYPEC, 1.0, 4.0, u, 0, -10, -math.pi / 2, 0.8)
    drop = float(up["hip"][1] - base["hip"][1])
    p = dict(base)
    for key in ("neck", "head", "el", "hl", "er", "hr"):
        p[key] = up[key] - np.array([0.0, drop, 0.0])
    low = min(p["fl"][1], p["fr"][1])
    p = shift3(p, 0.0, -low + 0.0, 0.0)
    sp, q = fig(st, cam, p, -math.pi / 2, HERO, "determined", 0.8)
    T.desk(d, cam, -190, 190, -170, -150, 78, WOOD)       # the front edge of the desk hides his lap
    box(d, cam, -190, 190, 40, 78, -172, -150, tint(WOOD, 0.85))
    ex["h"] = sp
    return ex


# ================================================================ 3  NO ONE WATCHING
def s3(st, w, h, u):
    x = 330.0 * u
    cam = cam_at((x + 120, 105, 0), -0.28, 0.06, 760, w, h, 0.56)
    d = ImageDraw.Draw(st)
    sky(st, (6, 8, 18), (22, 26, 44), stars=False)
    cx = cam.C[0]
    rg = np.random.default_rng(8)
    for xx in np.arange(int((cx - 1500) // 300) * 300, cx + 2400, 300):                 # the city behind
        r_ = np.random.default_rng(int(abs(xx)) % 999)
        wd, ht = r_.uniform(180, 280), r_.uniform(260, 620)
        box(d, cam, xx, xx + wd, 0, ht, 700, 800, (20, 24, 42), top=False)
        for wy in np.arange(40, ht - 40, 60):
            for wx in np.arange(xx + 20, xx + wd - 30, 46):
                if r_.uniform() < 0.35:
                    T.wrect(d, cam, wx, wx + 24, wy, wy + 30, (236, 196, 110), 699.0)
    floor_quad(d, cam, (30, 34, 52), cx - 1500, cx + 2400, -300, 520)
    floor_quad(d, cam, (44, 48, 70), cx - 1500, cx + 2400, -300, -240)
    for xx in np.arange(int((cx - 1500) // 120) * 120, cx + 2400, 120):
        poly3(d, cam, [(xx, 0.4, 130), (xx + 56, 0.4, 130), (xx + 56, 0.4, 140), (xx, 0.4, 140)], (150, 150, 110, 255))
    for xx in np.arange(int((cx - 1500) // 520) * 520 + 200, cx + 2400, 520):           # street lamps and their pools
        seg3(d, cam, np.array([xx, 0, 300]), np.array([xx, 360, 300]), (50, 54, 72, 255), 8)
        seg3(d, cam, np.array([xx, 360, 300]), np.array([xx - 70, 360, 300]), (50, 54, 72, 255), 7)
        gblob(st, cam, (xx - 70, 350, 300), 380, (255, 220, 150), 0.5)
        gblob(st, cam, (xx - 70, 4, 100), 560, (255, 220, 150), 0.30, 0.22)
    for j in range(8):                                                                    # puddles with a ring
        px = cx - 300 + (j * 331) % 1800
        c = cam.pt((px, 0.6, -80 + (j * 53) % 140))
        zz = cam.scale_at((px, 0, 0))
        ell(d, c[0], c[1], 55 * zz, 9 * zz, (90, 110, 160, 130))
    p = run_s(x, x, 0.0, 0.0, 0.85)
    sp, q = fig(st, cam, p, -0.4, HERO, "determined", 0.85, floor_y=0.0)
    # splashes with every stride and a trail of speed lines
    for f_ in (q["fl"], q["fr"]):
        if f_[1] < 10:
            B.splash(st, cam, f_[0], 0.0, u * 3, 4, 0.5, 2.0)
    for j in range(10):
        yy = 40 + (j * 37) % 200
        a0 = cam.pt((x - 120 - (j * 53) % 160, yy, -60))
        line(d, [a0, (a0[0] - 120, a0[1])], (200, 214, 255, 70), 2.0)
    r3 = np.random.default_rng(int(u * 40) % 100000)
    for _ in range(170):
        xr, yr = r3.uniform(0, w), r3.uniform(0, h)
        line(d, [(xr, yr), (xr - 12, yr + 44)], (176, 196, 236, 110), 1.6)
    return {"h": sp}


# ================================================================ 4  PUSHING PAST LIMITS
def ring(d, cam, c, rad, axis, ang, col, wdt=10):
    """a metal ring of radius rad around c, whose plane contains the axis direction `axis` and turns by ang"""
    pts = []
    for t_ in np.linspace(0, 2 * math.pi, 48):
        if axis == "y":                                   # plane contains the y axis, turns about y
            pts.append(np.array([math.cos(t_) * rad * math.cos(ang), math.sin(t_) * rad, math.cos(t_) * rad * math.sin(ang)]) + c)
        elif axis == "x":
            pts.append(np.array([math.cos(t_) * rad, math.sin(t_) * rad * math.cos(ang), math.sin(t_) * rad * math.sin(ang)]) + c)
        else:
            pts.append(np.array([math.cos(t_) * rad, math.sin(t_) * rad, 0.0]) + c)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        seg3(d, cam, a, b, col + (255,), wdt)
        seg3(d, cam, a + np.array([0, 2, 0]), b + np.array([0, 2, 0]), tint(col, 1.6) + (255,), 2.4)


def s4(st, w, h, u):
    cam = cam_at((0, 190, 0), 0.5 * math.sin(u * 1.1), 0.12 + 0.05 * math.sin(u * 0.7), 800, w, h, 0.52)
    d = ImageDraw.Draw(st)
    sky(st, (6, 8, 20), (16, 22, 44), stars=False)
    floor_quad(d, cam, (22, 26, 40), -900, 900, -500, 700)
    for xx in range(-900, 900, 100):
        seg3(d, cam, np.array([xx, 0.3, -500]), np.array([xx, 0.3, 700]), (34, 40, 60, 255), 2)
    for zz in range(-500, 700, 100):
        seg3(d, cam, np.array([-900, 0.3, zz]), np.array([900, 0.3, zz]), (34, 40, 60, 255), 2)
    box(d, cam, -90, 90, 0, 24, -90, 90, (44, 50, 70))
    box(d, cam, -16, 16, 24, 130, -16, 16, (70, 78, 104))
    for j in range(5):                                                                  # sticky notes + a whiteboard on the wall
        T.wrect(d, cam, -420 + j * 60, -390 + j * 60, 330, 360, [(236, 190, 120), (150, 210, 160), (230, 140, 150), (140, 180, 230), (236, 200, 120)][j], 698.0)
    a = u * 3.0
    c = np.array([0.0, 190.0, 0.0])
    ring(d, cam, c, 215, "z", 0, (74, 90, 130), 12)
    ring(d, cam, c, 175, "y", a * 0.9, (92, 108, 150), 11)
    ring(d, cam, c, 135, "x", a * 1.3 + 1.0, (110, 126, 170), 10)
    gblob(st, cam, (0, 190, 0), 600, (120, 160, 255), 0.18)
    base = stand_pose(u, 0, 0, -math.pi / 2, 0.85)
    base = B.limb_ik(base, 0.85, {"l": (-120, 30, 0), "r": (120, 30, 0)}, {"l": (-45, 0, 0), "r": (45, 0, 0)})
    cen = (base["hip"] + base["neck"]) / 2
    base = shift3(base, -cen[0], 190 - cen[1], -cen[2])
    p = rot_pose(base, np.array([0.0, 190.0, 0.0]), u * 5.2)
    sp, q = fig(st, cam, p, -math.pi / 2, HERO, "determined", 0.85)
    for j in range(8):                                                                  # sweat flying off
        ang = u * 5.2 + j * 0.8
        pos = np.array([math.cos(ang) * (150 + 30 * (j % 3)), 190 + math.sin(ang) * (150 + 30 * (j % 3)), -20.0])
        c2 = cam.pt(pos)
        ell(d, c2[0], c2[1], 4, 4, (200, 230, 255, 210))
    return {"h": sp}


# ================================================================ 5  ALWAYS LOOKING UP
def s5(st, w, h, u):
    cam = cam_at((40, 150 + 40 * smooth(prog(u, 1.0, 2.2)), 0), -0.45 + 0.1 * u, -0.1 * smooth(prog(u, 0.8, 2.0)) + 0.05, 820, w, h, 0.62)
    d = ImageDraw.Draw(st)
    sky(st, (4, 6, 18), (24, 34, 72), stars=False)
    rg = np.random.default_rng(1)
    for j in range(150):                                                                # the sky is full
        c = (rg.uniform(0, w), rg.uniform(0, h * 0.62))
        r_ = rg.uniform(0.8, 2.4)
        ell(d, c[0], c[1], r_, r_, (255, 255, 255, int(rg.uniform(80, 240))))
    ang = -0.9
    for j in range(60):                                                                 # the Milky Way band
        t_ = j / 60
        c = (lerp(0, w, t_), lerp(h * 0.5, h * 0.08, t_) + 80 * math.sin(t_ * 5))
        ell(d, c[0], c[1], 80, 26, (150, 160, 220, 12))
    sh = prog(u, 0.9, 1.5)                                                              # a shooting star
    if 0 < sh < 1:
        a0 = (lerp(800, 300, sh), lerp(120, 360, sh))
        line(d, [a0, (a0[0] + 160, a0[1] - 80)], (255, 255, 255, int(220 * (1 - sh))), 3.5)
    floor_quad(d, cam, (28, 30, 44), -600, 700, -300, 400)                              # the roof
    box(d, cam, -600, 700, 0, 30, 300, 330, (36, 38, 56), top=False)
    box(d, cam, 360, 520, 0, 170, 100, 230, (50, 54, 74))                               # a water tank
    seg3(d, cam, np.array([440, 170, 165]), np.array([440, 230, 165]), (80, 84, 104, 255), 6)
    for xx in (-380, -330):                                                              # a few city lights behind
        gblob(st, cam, (xx, 60, 600), 200, (236, 196, 110), 0.3)
    # the telescope
    apex = np.array([140.0, 118.0, 0.0])
    for fx, fz in ((70, -70), (210, -70), (140, 80)):
        seg3(d, cam, apex, np.array([fx, 0, fz]), (60, 64, 84, 255), 7)
    tube_a = apex + np.array([-60.0, -10.0, 0.0])
    tube_b = apex + np.array([140.0, 200.0, 0.0])
    seg3(d, cam, tube_a, tube_b, (214, 218, 230, 255), 26)
    seg3(d, cam, tube_a, tube_b, (150, 156, 176, 255), 8)
    seg3(d, cam, tube_b - (tube_b - tube_a) * 0.08, tube_b, (60, 64, 84, 255), 30)
    # the boy: bent to the eyepiece, then straight up
    look = smooth(prog(u, 0.9, 1.7))
    p = stand_pose(u, -20, -20, 0.0, 0.9)
    lean = (1 - look)
    p = {j: (v + np.array([34 * lean, -18 * lean, 0.0]) if j in ("head", "neck") else v) for j, v in p.items()}
    p = B.limb_ik(p, 0.9, {"r": (70 * lean + 30 * look, 60 * lean + 140 * look, 0), "l": (40 * lean, 30 * lean + 90 * look, 0)}, {})
    sp, q = fig(st, cam, p, -0.2, HERO, "determined" if look < 0.5 else "happy", 0.9, floor_y=0.0)
    return {"h": sp}


# ================================================================ 6  NUMBERS DON'T LIE
EQ = ["Ve = Vx ln(M0 / Mf)", "v = SQRT( G M / r )", "g = 9.81 m/s2", "orbit: 7.8 km/s", "thrust / weight > 1", "dV = 9.4 km/s"]


CW = 21.0            # chalk advance per character (world units)
XL = -330.0          # where every line starts


def s6(st, w, h, u):
    cam = cam_at((-10, 215, 0), 0.02 + 0.04 * u, 0.04, 1080, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (10, 12, 20), (22, 28, 40), stars=False)
    floor_quad(d, cam, (46, 36, 28), -900, 900, -400, 360)
    poly3(d, cam, [(-900, 0, 360), (900, 0, 360), (900, 520, 360), (-900, 520, 360)], (30, 36, 52, 255))
    T.wframe(d, cam, -380, 420, 60, 440, (26, 82, 62), (110, 78, 52), 10, 358)
    box(d, cam, -380, 420, 52, 60, 340, 356, (110, 78, 52))                       # the chalk tray
    # the chalk writing: every line is revealed letter by letter, and the hand follows the last letter
    hand = None
    for j, s_ in enumerate(EQ):
        a = prog(u, 0.7 + 0.34 * j, 0.7 + 0.34 * j + 0.30)
        n = int(len(s_) * a)
        for i_, ch in enumerate(s_[:n]):
            if ch != " ":
                T.wtext(st, cam, XL + i_ * CW, 395 - j * 54, ch, 38, (238, 242, 234), 357.0)
        if 0 < a < 1:
            hand = np.array([XL + n * CW + 6, 395 - j * 54 + 6 * math.sin(u * 46), 352.0])
    if hand is None:
        hand = np.array([XL + 20 * CW + 10, 395 - 5 * 54 + 4, 352.0]) if u > 2.6 else np.array([XL - 40, 400.0, 352.0])
    gblob(st, cam, (20, 260, 200), 700, (255, 236, 190), 0.22, 0.8)
    # he walks in, turns his face to the board, and writes with one arm sweeping along the line
    wk = smooth(prog(u, 0.0, 0.7))
    hx = lerp(-520.0, hand[0] - 62.0, wk) if u < 0.7 else float(np.clip(hand[0] - 62.0, -380.0, 330.0))
    turn = smooth(prog(u, 0.45, 0.85))
    hd = lerp(0.0, math.pi / 2, turn)
    if u < 0.75:
        p = walk_s(hx + 520, hx, 322, hd, 0.9)
    else:
        p = stand_pose(u, hx, 322, hd, 0.9)
    wr = smooth(prog(u, 0.55, 0.85))
    nm = "l" if hand[0] > hx else "r"
    if wr > 0.01:
        tgt = p["h" + nm] * (1 - wr) + hand * wr
        p = B.limb_ik(p, 0.9, {nm: tgt}, {}, lat=np.array([1.0, 0.0, 0.0]), arm_pole=lambda sg: np.array([0.5 * sg, -0.6, -0.5]), abs_arms=True)
    p = {j: v + (np.array([0.0, 0.0, 0.0])) for j, v in p.items()}
    sp, q = fig(st, cam, p, hd, HERO, "determined", 0.9, floor_y=0.0)
    return {"h": sp}


# ================================================================ 7  T-MINUS ZERO
LAUNCH_T = 2.1


def rocket(d, cam, x, y0, scale=1.0, z=100.0):
    hw, hh = 46 * scale, 470 * scale
    poly3(d, cam, [(x - hw, y0, z), (x + hw, y0, z), (x + hw, y0 + hh * 0.78, z), (x - hw, y0 + hh * 0.78, z)], (236, 238, 244, 255))
    poly3(d, cam, [(x - hw, y0 + hh * 0.78, z), (x + hw, y0 + hh * 0.78, z), (x, y0 + hh, z)], (214, 218, 228, 255))
    poly3(d, cam, [(x + hw * 0.35, y0, z - 0.5), (x + hw, y0, z - 0.5), (x + hw, y0 + hh * 0.78, z - 0.5), (x + hw * 0.35, y0 + hh * 0.78, z - 0.5)], (190, 196, 212, 255))
    for yy in (0.34, 0.62):
        poly3(d, cam, [(x - hw, y0 + hh * yy, z - 0.6), (x + hw, y0 + hh * yy, z - 0.6), (x + hw, y0 + hh * (yy + 0.04), z - 0.6), (x - hw, y0 + hh * (yy + 0.04), z - 0.6)], (206, 56, 56, 255))
    for sg in (-1, 1):
        poly3(d, cam, [(x + sg * hw, y0, z), (x + sg * hw * 2.1, y0 - 10 * scale, z), (x + sg * hw, y0 + 150 * scale, z)], (206, 56, 56, 255))
    c = cam.pt((x, y0 + hh * 0.5, z - 1))
    zz = cam.scale_at((x, y0 + hh * 0.5, z - 1))
    ell(d, c[0], c[1], 14 * zz, 14 * zz, (40, 60, 110, 255), (200, 206, 220, 255), 3.0)


def s7(st, w, h, u):
    lift = max(0.0, u - LAUNCH_T)
    ry = 0.5 * 420 * lift ** 2 * (1 + 0.6 * lift)
    cam = cam_at((120, 230 + 0.85 * ry, 0), -0.3 + 0.12 * u, 0.02 + 0.16 * smooth(lift / 1.5), 1180, w, h, 0.56)
    d = ImageDraw.Draw(st)
    sky(st, (6, 8, 22), (34, 42, 80), stars=True)
    ell(d, 160, 220, 34, 34, (240, 240, 226, 255))
    cx = 120.0
    for xx in np.arange(-1400, 1500, 250):                                              # skyline
        r_ = np.random.default_rng(int(abs(xx)) % 977 + 3)
        wd, ht = r_.uniform(150, 230), r_.uniform(200, 480)
        box(d, cam, xx, xx + wd, 0, ht, 600, 700, (22, 28, 52), top=False)
        for wy in np.arange(30, ht - 30, 50):
            for wx in np.arange(xx + 16, xx + wd - 24, 40):
                if r_.uniform() < 0.4:
                    T.wrect(d, cam, wx, wx + 20, wy, wy + 26, (236, 196, 110), 599.0)
    floor_quad(d, cam, (26, 30, 46), -1400, 1500, -500, 560)
    box(d, cam, 40, 460, 0, 26, 20, 200, (54, 58, 78))
    for sg in (-1, 1):                                                                  # the gantry
        for yy in np.arange(26, 520, 52):
            seg3(d, cam, np.array([360 + sg * 40, yy, 60]), np.array([360 - sg * 40, yy + 52, 60]), (110, 116, 140, 255), 3)
        seg3(d, cam, np.array([360 + sg * 40, 26, 60]), np.array([360 + sg * 40, 520, 60]), (110, 116, 140, 255), 6)
    for bx in (-300, 720):                                                               # searchlight glows
        gblob(st, cam, (bx + 13, 6, 200), 220, (200, 220, 255), 0.4, 0.4)
        gblob(st, cam, (bx + 80 * (1 if bx < 0 else -1), 260, 220), 260, (200, 220, 255), 0.12)
    ex = {}
    # the boy in a suit walks to the rocket and behind it
    xb = lerp(-260.0, 250.0, smooth(prog(u, 0.0, 1.8)))
    zb = lerp(-50.0, 150.0, smooth(prog(u, 1.2, 1.8)))
    p = walk_s(xb + 300, xb, zb, 0.0, 0.85)
    if u > 1.1:
        p = shift3(p, 0.0, 0.0, 0.0)
    if u < 2.0:
        sp, q = fig(st, cam, p, -0.4, HERO, "determined", 0.85, floor_y=0.0)
        backpack(d, cam, q, 0.85, 0.0)
        helmet(st, cam, q, 0.85)
        ex["h"] = sp
    rocket(d, cam, 250, 26 + ry, 1.0, 100.0)
    if lift > 0:                                                                        # flame and smoke
        for j in range(14):
            fl = (lift * 6 + j * 0.31) % 1.0
            c = cam.pt((250 + 8 * math.sin(j * 3 + u * 40), 26 + ry - 30 - 160 * fl, 90))
            z_ = cam.scale_at((250, 26 + ry, 90))
            ell(d, c[0], c[1], (34 - 24 * fl) * z_, (50 - 30 * fl) * z_, (255, int(200 - 140 * fl), int(60 - 40 * fl), int(240 * (1 - fl * 0.6))))
        for j in range(26):
            age = lift - j * 0.07
            if age > 0:
                c = cam.pt((250 + (j % 5 - 2) * 70 * min(age, 1.4) * 1.2, 40 + 10 * (j % 4) + 30 * age, 70 + (j % 3) * 40))
                z_ = cam.scale_at((250, 30, 90))
                r_ = (40 + 120 * min(age, 1.5)) * z_
                ell(d, c[0], c[1], r_, r_ * 0.7, (220, 224, 236, int(150 * max(0.0, 1 - age / 2.6))))
        gblob(st, cam, (250, 40 + ry * 0.0, 80), 1300, (255, 190, 100), 0.45 * min(1.0, lift * 2), 0.5)
    return ex


# ================================================================ 8  HOME LOOKS SMALL FROM HERE
def flag(d, cam, x, z, up):
    top = 150.0 * up
    seg3(d, cam, np.array([x, 0, z]), np.array([x, top, z]), (214, 218, 226, 255), 5)
    if up > 0.8:
        pts = [(x, top, z), (x + 90, top - 6, z), (x + 90, top - 62, z), (x, top - 58, z)]
        poly3(d, cam, pts, (28, 44, 100, 255))
        c = cam.pt((x + 45, top - 32, z - 0.5))
        zz = cam.scale_at((x + 45, top - 32, z))
        star = [(c[0] + math.cos(-math.pi / 2 + j * math.pi / 5) * (r_ * zz), c[1] + math.sin(-math.pi / 2 + j * math.pi / 5) * (r_ * zz)) for j, r_ in enumerate([20, 8] * 5)]
        poly(d, star, (255, 214, 120, 255))


def s8(st, w, h, u):
    cam = cam_at((120, 120, 0), 0.22 - 0.08 * u, 0.08, 920, w, h, 0.58)
    d = ImageDraw.Draw(st)
    sky(st, (0, 0, 4), (6, 8, 16), stars=True)
    ex = {}
    # the Earth, big, with continents and clouds
    ec = (770.0, 380.0)
    for rr, col in ((300, (20, 54, 130)), (292, (30, 84, 170)), (270, (40, 110, 200))):
        ell(d, ec[0], ec[1], rr, rr, col + (255,))
    for bx, by, rw, rh in ((-80, -60, 90, 60), (40, 40, 70, 90), (-140, 70, 60, 40), (90, -120, 50, 40)):
        ell(d, ec[0] + bx, ec[1] + by, rw, rh, (60, 150, 90, 255))
    for bx, by, rw in ((-60, 10, 110), (80, -70, 80), (-30, 140, 90)):
        ell(d, ec[0] + bx, ec[1] + by, rw, 22, (240, 246, 255, 180))
    ell(d, ec[0] - 90, ec[1] - 100, 70, 50, (255, 255, 255, 40))
    floor_quad(d, cam, (118, 120, 132), -1200, 1200, -500, 800)
    rg = np.random.default_rng(3)
    for j in range(26):                                                                  # craters
        cx_ = rg.uniform(-900, 900)
        cz = rg.uniform(-300, 600)
        r_ = rg.uniform(30, 90)
        pts = [cam.pt((cx_ + math.cos(t_) * r_, 0.4, cz + math.sin(t_) * r_ * 0.8)) for t_ in np.linspace(0, 2 * math.pi, 22)]
        poly(d, pts, (88, 90, 102, 255), (140, 142, 154, 255), 2.0)
    for j in range(40):
        c = cam.pt((rg.uniform(-900, 900), 0.4, rg.uniform(-300, 600)))
        ell(d, c[0], c[1], 3, 2, (150, 152, 164, 255))
    # the lander touches down, its thrust fading
    ly = 130.0 * (1 - smooth(prog(u, 0.0, 1.0))) ** 2 * 3
    lx = 380.0
    for sg in (-1, 1):
        seg3(d, cam, np.array([lx + sg * 40, 70 + ly, 160]), np.array([lx + sg * 90, 4 + ly, 160]), (200, 170, 90, 255), 6)
    box(d, cam, lx - 50, lx + 50, 70 + ly, 130 + ly, 120, 200, (214, 176, 90))
    poly3(d, cam, [(lx - 40, 130 + ly, 160), (lx + 40, 130 + ly, 160), (lx + 24, 180 + ly, 160), (lx - 24, 180 + ly, 160)], (236, 238, 244, 255))
    if u < 1.1:
        for j in range(8):
            fl = (u * 9 + j * 0.2) % 1.0
            c = cam.pt((lx + 8 * math.sin(j + u * 30), 60 + ly - 60 * fl, 160))
            ell(d, c[0], c[1], (22 - 12 * fl) * 1.6, (34 - 14 * fl) * 1.6, (255, int(200 - 120 * fl), 80, int(230 * (1 - fl))))
        for j in range(14):
            c = cam.pt((lx + (j - 7) * 40 * min(1.0, u), 8, 140 + (j % 3) * 30))
            ell(d, c[0], c[1], 50, 14, (170, 172, 184, int(120 * (1 - smooth(prog(u, 0.9, 1.4))))))
    # the flag
    flag(d, cam, 50.0, 210.0, smooth(prog(u, 1.4, 2.2)))
    # the astronaut: slow bouncing steps, plants the flag, looks at home, waves
    t = u - 0.9
    if t > 0:
        x = lerp(220.0, 20.0, smooth(clamp(t / 1.6)))
        p = walk_s((220.0 - x) * 0.7 + 10, x, 20, math.pi, 0.85)
        arrive = smooth(prog(u, 2.0, 2.4))
        p = N.blendp_(p, loop_s(JOY, 0.9, 2.5, u, x, 20, math.pi + 0.3, 0.85), arrive)
        p = shift3(p, 0.0, 14 * abs(math.sin(u * 5)) * (1 - arrive), 0.0)
        sp, q = fig(st, cam, p, math.pi + 0.8 - 0.8 * arrive, HERO, "happy" if arrive > 0.5 else "determined", 0.85, floor_y=0.0)
        backpack(d, cam, q, 0.85, math.pi)
        helmet(st, cam, q, 0.85)
        ex["h"] = sp
    return ex


# ================================================================ 9  BACK HOME
def car(d, st, cam, x, z=0.0, a=0.0):
    box(d, cam, x - 210, x + 210, 28, 92, z - 62, z + 62, (14, 14, 20))
    poly3(d, cam, [(x - 90, 92, z - 56), (x + 90, 92, z - 56), (x + 50, 150, z - 56), (x - 50, 150, z - 56)], (18, 20, 28, 255))
    poly3(d, cam, [(x - 80, 98, z - 57), (x + 80, 98, z - 57), (x + 44, 144, z - 57), (x - 44, 144, z - 57)], (60, 78, 110, 255))
    for wx in (-130, 130):
        c = cam.pt((x + wx, 30, z - 64))
        zz = cam.scale_at((x + wx, 30, z - 64))
        ell(d, c[0], c[1], 34 * zz, 34 * zz, (8, 8, 12, 255), (120, 124, 140, 255), 3.0)
        ell(d, c[0], c[1], 16 * zz, 16 * zz, (160, 164, 180, 255))
    gblob(st, cam, (x + 205, 62, z - 40), 260, (255, 240, 200), 0.6)
    poly3(d, cam, [(x + 210, 52, z - 40), (x + 780, 20, z - 160), (x + 780, 20, z + 60), (x + 210, 70, z - 20)], (255, 240, 200, 38))


def s9(st, w, h, u):
    cx = 90.0
    cam = cam_at((cx + 90, 110, 0), -0.3 + 0.1 * u, 0.07, 820, w, h, 0.54)
    d = ImageDraw.Draw(st)
    sky(st, (6, 8, 18), (24, 28, 50), stars=False)
    for xx in np.arange(-1200, 1500, 260):
        r_ = np.random.default_rng(int(abs(xx)) % 977 + 11)
        wd, ht = r_.uniform(160, 240), r_.uniform(240, 560)
        box(d, cam, xx, xx + wd, 0, ht, 560, 660, (22, 26, 48), top=False)
        for wy in np.arange(30, ht - 30, 56):
            for wx in np.arange(xx + 16, xx + wd - 24, 42):
                if r_.uniform() < 0.4:
                    T.wrect(d, cam, wx, wx + 20, wy, wy + 28, (236, 196, 110), 559.0)
    floor_quad(d, cam, (30, 32, 46), -1400, 1500, -400, 440)
    floor_quad(d, cam, (118, 28, 40), -1400, 1500, -60, 60)                            # a red carpet
    seg3(d, cam, np.array([-1400, 30, 140]), np.array([1500, 30, 140]), (200, 168, 80, 255), 4)
    for xx in range(-1200, 1500, 140):
        seg3(d, cam, np.array([xx, 0, 140]), np.array([xx, 40, 140]), (200, 168, 80, 255), 5)
    # the crowd: the same kids, grown up, behind the rope
    ex = {}
    jo = loop_s
    for i in range(9):
        xx = -90 + i * 66 + (i % 2) * 14
        zz = 190 + (i % 2) * 40
        cheer = smooth(prog(u, 1.1, 1.5))
        p = loop_s(IDLE, 0.3, 2.5, u + i * 0.2, xx, zz, -math.pi / 2, 0.95)
        p = N.blendp_(p, loop_s(JOY, 0.9, 2.5, u + i * 0.17, xx, zz, -math.pi / 2, 0.95), cheer)
        sp, q = fig(st, cam, p, -math.pi / 2, KIDS[i % 6], "happy" if cheer > 0.5 else "neutral", 0.95)
        if i == 2:
            ex["c1"] = sp
        if i == 7:
            ex["c2"] = sp
    for j in range(7):                                                                   # camera flashes
        if (u * 7 + j * 1.3) % 2.1 < 0.12 and u > 1.0:
            c = cam.pt((-200 + j * 110, 70 + (j % 3) * 30, 170))
            ell(d, c[0], c[1], 40, 40, (255, 255, 255, 220))
    # the car arrives from the left, stops, and he steps out
    carx = lerp(-900.0, -250.0, smooth(prog(u, 0.0, 1.4)))
    car(d, st, cam, carx, -10.0)
    if u > 1.2:
        s_ = prog(u, 1.2, 3.2)
        x = lerp(-200.0, 260.0, smooth(s_))
        p = walk_s(x + 300, x, -40, 0.0, 0.9) if s_ < 0.97 else stand_pose(u, x, -40, 0.0, 0.9)
        sp, q = fig(st, cam, p, -0.45, HERO, "happy", 0.9, floor_y=0.0)
        ex["h"] = sp
    return ex


SCENES = [s1, s2, s3, s4, s5, s6, s7, s8, s9]
CAPS = [None, "NIGHT AFTER NIGHT.", "NO ONE WATCHING.", "PUSHING PAST LIMITS.", "ALWAYS LOOKING UP.", "NUMBERS DON'T LIE.", "T-MINUS ZERO.", "HOME LOOKS SMALL FROM HERE.", None]
YEARS = [0, 4, 7, 10, 12, 14, 17, 18, 18]
COLS = [None, (255, 214, 140), (170, 196, 255), (150, 180, 255), (200, 210, 255), (210, 230, 210), (255, 200, 130), (220, 230, 255), (255, 214, 140)]


def scene_at(t):
    for i in range(len(SCENES) - 1, -1, -1):
        if t >= STARTS[i]:
            return i, t - STARTS[i]
    return 0, t


def frame_im(t):
    i, u = scene_at(t)
    im, ex = C.panel(W, H, t, lambda st, w, h: SCENES[i](st, w, h, u), cool=0.1 if i in (0, 2, 4, 6, 8) else 0.0, warm=0.15 if i in (1, 5) else 0.0)
    if i >= 1:
        yv = int(round(lerp(YEARS[i - 1], YEARS[i], smooth(u / DUR[i]))))
        C.counter(im, W - 170, 120, "YEARS", str(yv), smooth(prog(u, 0.0, 0.3)), GOLD)
    cap = CAPS[i]
    if cap:
        a = smooth(prog(u, 0.1, 0.45)) * (1 - smooth(prog(u, DUR[i] - 0.25, DUR[i])))

        def fn(d, cap=cap):
            f = font(BOLD, 50)
            PW.spaced(d, W / 2, 1600, cap, f, (246, 246, 250, 255), 5)
        C.faded(im, a, fn)
    if i == 0:
        sp = ex.get("h")
        if sp:
            say_overlay(im, u, 0.35, 2.3, "I WANT TO BE AN ASTRONAUT", sp, 120, -150, 44)
        if ex.get("k1"):
            say_overlay(im, u, 1.6, 3.1, "YOU'RE DREAMING", ex["k1"], -60, -90, 40)
        if ex.get("k2"):
            say_overlay(im, u, 2.0, 3.5, "HAHAHA", ex["k2"], 0, -90, 40)
    if i == 6:
        for n_, t0 in ((3, 0.3), (2, 0.9), (1, 1.5)):
            a = smooth(prog(u, t0, t0 + 0.1)) * (1 - smooth(prog(u, t0 + 0.5, t0 + 0.6)))
            C.faded(im, a, lambda d, n_=n_: PW.spaced(d, W / 2, 360, str(n_), font(BOLD, 260), (255, 226, 160, 255), 6))
    if i == 8:
        if ex.get("c1"):
            say_overlay(im, u, 0.9, 2.4, "WAIT... I KNOW HIM", ex["c1"], 0, -120, 40)
        if ex.get("c2"):
            say_overlay(im, u, 1.7, 3.3, "HE ACTUALLY DID IT...", ex["c2"], 0, -120, 40)
    if t > T_END_TXT:
        a = smooth(prog(t, T_END_TXT, T_END_TXT + 0.5))
        C.overlay(im, (6, 6, 12, int(110 * a)))
        a2 = smooth(prog(t, T_END_TXT + 0.9, T_END_TXT + 1.4))
        C.faded(im, a, lambda d: PW.spaced(d, W / 2, 380, "THEY LAUGHED AT THE DREAM.", font(BOLD, 56), (214, 222, 240, 255), 4))
        C.faded(im, a2, lambda d: PW.spaced(d, W / 2, 470, "THEY CLAPPED FOR THE LANDING.", font(BOLD, 56), GOLD + (255,), 4))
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
    put(out, track("Undaunted.mp3", 0.0, VDUR - 4.0), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Eternal Hope.mp3", 20.0, 6.0), STARTS[8] - 0.4, 0.9, fin=1.0, fout=1.6)
    for k in range(12):                                         # the class laughing
        burst(1.4 + 0.18 * k, 0.12, 400, 2600, 0.12, 20 + k)
    for k in range(60):                                         # pen on paper, rain
        burst(STARTS[1] + 0.1 + 0.05 * k, 0.04, 2500, 8000, 0.06, 40 + k % 9)
    for k in range(90):
        burst(STARTS[2] + 0.03 * k, 0.1, 3000, 9000, 0.05, 90 + k % 7)
    for k in range(10):
        burst(STARTS[2] + 0.2 + 0.27 * k, 0.07, 200, 1500, 0.22, 140 + k)
    burst(STARTS[3], 2.4, 100, 700, 0.18, 151)                  # the gyroscope whirr
    for k in range(5):
        burst(STARTS[6] + 0.3 + 0.6 * k, 0.12, 1800, 2200, 0.3, 160 + k)   # countdown beeps
    burst(STARTS[6] + LAUNCH_T, 1.7, 40, 600, 1.0, 171)         # the engine roar
    burst(STARTS[6] + LAUNCH_T, 0.6, 1000, 6000, 0.5, 172)
    for k in range(16):                                         # the crowd cheers
        burst(STARTS[8] + 1.1 + 0.2 * k, 0.2, 600, 3500, 0.12, 180 + k)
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
    print('Credit: Music: "Undaunted", "Eternal Hope" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
