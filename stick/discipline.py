#!/usr/bin/env python3
"""DISCIPLINE vs DISTRACTION - portrait 1080x1920, ~25 s. The owner's reference idea, our own design (3D camera, our white
shaded stickman).

1  HOOK     last metres of a stadium race: the rival (01, red headband) hooks the leg of our runner (07, teal scarf), he goes down
            face first, the rival breaks the ribbon in the confetti.
2  ROOM     night. He scrolls the phone while the clock runs 8:09 -> 10:00; a purple DISTRACTION demon chains him to it; he stands,
            strains against the chains, breaks them (explosion). 6:30 alarm, he runs.
3  RUN      one lap of the city through the seasons of the day: DAY 1 -> 365. The party window ("while they're out partying btw"),
            a game controller dropped in his path (hurdle), a swarm of notifications that trips him (he gets up with fire on his
            chest), a flying bed (hurdle).
4  REMATCH  same stadium, same rival, same trick: this time he jumps the leg, takes the ribbon, confetti.
            DISTRACTION WON ONE RACE. / DISCIPLINE WON THE NEXT.

Motion (all CMU): run 09_01, trip 104_13 + dive 90_16, get up 140_01, hurdle 127_25, dance 93_03, sit 13_04, joy 79_69.

    python3 stick/discipline.py --stills [t ...]   -> stick/discipline/stills.png
    python3 stick/discipline.py stick/discipline.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import needwin as N  # noqa  (stadium, trip, impact, figure_c ... )
import closer as C  # noqa
import porchlight as PL  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
import plank as PK  # noqa
from janitor import seg3, poly3  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from orbit3d import to_floor, shift3  # noqa
from biz import sky, box  # noqa
from porchlight import P3s, run_s, loop_s, cam_at, gblob, say_overlay, narr  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "discipline"
FPS = 30
SR = 44100
BOLD = N.BOLD
F = N.F

WHITE = (234, 236, 242)
HERO = dict(body=WHITE, shirt=(244, 190, 52), pants=(46, 54, 92))           # D: gold shirt, navy shorts, white wristbands
RIVAL = dict(body=WHITE, shirt=(98, 54, 162), pants=(34, 28, 58))            # X: purple shirt (the colour of the distraction)
DANCER_A = dict(body=WHITE, shirt=(236, 110, 190), pants=(236, 110, 190))
DANCER_B = dict(body=WHITE, shirt=(150, 120, 236), pants=(110, 90, 190))
HK = 0.95
RUN_V = 520.0
LANE_H, LANE_R = -15.0, 62.0
HURD, DANCE, SIT = "127/127_25", "093/93_03", "013/13_04"


# ================================================================ characters: our white stickman + the reference's accessories
def scarf(st, cam, q, u, hd=0.0, col=(36, 196, 200)):
    d = ImageDraw.Draw(st)
    n0 = q["neck"] + np.array([-4.0, 2.0, 0.0])
    pts, prev = [], n0
    for i in range(1, 8):
        pts.append(n0 + np.array([-13.0 * i * math.cos(hd), 3.5 * i * math.sin(u * 11 - i * 0.8), -13.0 * i * math.sin(hd)]))
    z = cam.scale_at(n0)
    P = [cam.pt(n0)] + [cam.pt(p) for p in pts]
    line(d, P, (14, 90, 96, 255), 9.5 * z + 2)
    line(d, P, col + (255,), 7.0 * z)
    line(d, [(a[0], a[1] - 1.6 * z) for a in P[:5]], (140, 240, 240, 200), 2.0 * z)


def headband(st, cam, q, u):
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    a = cam.pt(h + np.array([0, 10, 0]))
    r = 30 * S * z
    line(d, [(a[0] - r * 0.95, a[1] - r * 0.06), (a[0], a[1] - r * 0.2), (a[0] + r * 0.95, a[1] - r * 0.06)], (160, 20, 34, 255), 9 * z + 2)
    line(d, [(a[0] - r * 0.95, a[1] - r * 0.06), (a[0], a[1] - r * 0.2), (a[0] + r * 0.95, a[1] - r * 0.06)], (236, 54, 66, 255), 6.5 * z)
    tail = [(a[0] - r * 0.92, a[1] - r * 0.08), (a[0] - r * 1.5, a[1] + r * 0.12 + 5 * math.sin(u * 14)), (a[0] - r * 2.1, a[1] - r * 0.1 + 8 * math.sin(u * 14 + 1))]
    line(d, tail, (236, 54, 66, 255), 6 * z)


def wristbands(st, cam, q, col=(250, 250, 252)):
    d = ImageDraw.Draw(st)
    for s_ in "lr":
        a = cam.pt(q["h" + s_] * 0.85 + q["e" + s_] * 0.15)
        z = cam.scale_at(q["h" + s_])
        ell(d, a[0], a[1], 5.5 * z, 5.5 * z, col + (255,))


def number(st, cam, q, txt, col):
    d = ImageDraw.Draw(st)
    c = (q["neck"] + q["hip"]) / 2 + np.array([0, 4, 0])
    z = cam.scale_at(c)
    a = cam.pt(c)
    rrect(d, (a[0] - 13 * z, a[1] - 10 * z, a[0] + 13 * z, a[1] + 10 * z), 3 * z, (250, 250, 252, 255))
    f = font(BOLD, int(clamp(15 * z * K, 6, 120)))
    tw = f.getlength(txt)
    d.text((a[0] * K - tw / 2, a[1] * K - 9 * z * K), txt, font=f, fill=col + (255,))


def flames(st, cam, q, u, a=1.0):
    """fire on his chest: the discipline"""
    if a <= 0.02:
        return
    c = (q["neck"] + q["hip"]) / 2
    z = cam.scale_at(c)
    p = cam.pt(c)
    gblob(st, cam, c, 70, (255, 150, 40), 0.55 * a)
    d = ImageDraw.Draw(st)
    for j in range(6):
        ph = u * 13 + j * 1.9
        bx = p[0] + (j - 2.5) * 6.5 * z
        by = p[1] + 4 * z - abs(j - 2.5) * 1.5 * z
        hgt = (22 + 9 * math.sin(ph)) * z * a * (1.1 - abs(j - 2.5) * 0.12)
        for col, sc in (((255, 120, 30), 1.0), ((255, 205, 70), 0.62), ((255, 245, 190), 0.3)):
            w_ = 7.5 * z * sc
            poly(d, [(bx - w_, by), (bx - w_ * 0.4, by - hgt * sc * 0.6), (bx + 2 * math.sin(ph) * z, by - hgt * sc), (bx + w_ * 0.5, by - hgt * sc * 0.55), (bx + w_, by)], col + (255,))


def fig(st, cam, p, hd, who, expr, u, k=HK, fire=0.0, floor_y=0.0, eyes=True):
    o = HERO if who == "hero" else RIVAL
    sp, q = N.figure_c(st, cam, p, hd, o, expr, k, floor_y=floor_y, eyes=eyes)
    if who == "hero":
        wristbands(st, cam, q)
        number(st, cam, q, "D", (150, 100, 10))
        flames(st, cam, q, u, fire)
    else:
        wristbands(st, cam, q, (200, 160, 255))
        number(st, cam, q, "X", (96, 52, 160))
    return sp, q


def kick_leg(p, k, amt):
    """the rival's near leg thrown out sideways, at the other runner's heels"""
    if amt <= 0.01:
        return p
    S_ = S * k
    L1, L2 = SEG_["kl"] * S_, SEG_["fl"] * S_
    d1 = np.array([0.35, -0.5, -0.8])
    d1 = d1 / np.linalg.norm(d1)
    kn = p["hip"] + d1 * L1
    ft = kn + np.array([0.45, -0.25, -0.85]) / np.linalg.norm([0.45, -0.25, -0.85]) * L2
    q = dict(p)
    q["kl"] = p["kl"] * (1 - amt) + kn * amt
    q["fl"] = p["fl"] * (1 - amt) + ft * amt
    return q


from mocap import SEG as SEG_  # noqa


# ================================================================ the stadium race (hook and rematch)
def ribbon(st, cam, torn, u_t):
    d = ImageDraw.Draw(st)
    if not torn:
        seg3(d, cam, np.array([F, 96, -125]), np.array([F, 96, 240]), (150, 16, 30, 255), 9)
        seg3(d, cam, np.array([F, 96, -125]), np.array([F, 96, 240]), (236, 50, 62, 255), 6)
        return
    for sgn, z0 in ((-1, -125), (1, 240)):         # the two torn halves flutter off the posts
        pts = [np.array([F + 10 * i + 5 * u_t * i, 96 - 6 * i + 5 * math.sin(u_t * 12 + i), z0 + sgn * -8 * i]) for i in range(7)]
        P = [cam.pt(p) for p in pts]
        line(d, P, (236, 50, 62, 255), 6 * cam.scale_at(pts[0]))
    for j in range(2):                              # and a loop carried along by the winner
        pts = [np.array([F + 20 + 30 * i + 260 * u_t, 100 - 5 * i + 10 * math.sin(u_t * 9 + i * 0.7 + j), 60 + (j * 2 - 1) * 14 * i * 0.3]) for i in range(8)]
        line(d, [cam.pt(p) for p in pts], (236, 50, 62, 255), 6 * cam.scale_at(pts[0]))


def stage(st, cam, u, glow=0.0):
    N.stadium(st, cam, u + 3.0, crowd_on=1.0, glare=1.0)
    if glow > 0:
        gblob(st, cam, (F - 600, 300, 400), 1300, (255, 150, 80), 0.22 * glow, 0.2)


# ---------------------------------------------------------------- 1  HOOK
S1D = 3.8
T_TRIP = 1.25
X_TRIP = F - 260.0


def hook_x(u):
    if u < T_TRIP:
        return X_TRIP - RUN_V * (T_TRIP - u)
    return X_TRIP + 70 * (1 - math.exp(-(u - T_TRIP) * 2.6))


def hook_rival_x(u):
    return X_TRIP - 34 + RUN_V * (u - T_TRIP)


T_RCROSS = T_TRIP + 34 / RUN_V + (F - X_TRIP) / RUN_V - 34 / RUN_V      # the rival reaches the ribbon


def s1_draw(st, w, h, u):
    xh, xr = hook_x(u), hook_rival_x(u)
    k = smooth(prog(u, T_TRIP + 0.2, 2.8))
    cam = cam_at((lerp(xh + 90, xh + 150, k), lerp(150, 70, k), -10), lerp(-0.24, -0.1, k), lerp(0.05, 0.1, k), lerp(820, 640, k), w, h, 0.56)
    stage(st, cam, u)
    torn = xr > F
    ribbon(st, cam, torn, max(0.0, (xr - F) / RUN_V))
    # the rival: cuts in behind him, hooks his heel, runs on and breaks the ribbon
    zr = lerp(LANE_R, -4.0, smooth(prog(u, 0.45, 1.05)))
    if u > T_TRIP + 0.2:
        zr = lerp(-4.0, LANE_R * 0.9, smooth(prog(u, T_TRIP + 0.2, T_TRIP + 1.0)))
    pr = run_s(xr, xr, zr, 0.0, HK)
    pr = kick_leg(pr, HK, smooth(prog(u, 0.95, 1.15)) * (1 - smooth(prog(u, T_TRIP + 0.05, T_TRIP + 0.3))))
    fig(st, cam, pr, 0.0, "rival", "angry" if u < T_TRIP + 0.4 else "laugh", u)
    # the hero
    if u < T_TRIP:
        ph = run_s(xh, xh, LANE_H, 0.0, HK)
        ex = "determined"
    else:
        v = u - T_TRIP
        ph = N.trip_fwd(v, xh, LANE_H)
        ex = "shocked" if v < 0.9 else "cry"
    hsp, q = fig(st, cam, ph, 0.0, "hero", ex, u)
    N.impact(st, cam, (X_TRIP - 12, 22, -8), u - (T_TRIP - 0.12))
    if xr > F:
        N.confetti(st, w, h, u, smooth(clamp((xr - F) / 150)))
    return {"hsp": hsp}


def s1(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s1_draw(st, w, h, s), cool=0.5)
    if s < 0.25:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.25))))
    if s > S1D - 0.3:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S1D - 0.3, S1D)))))
    return im, ex


# ================================================================ 2  THE ROOM
S2D = 5.4
ROOM_Z = 330.0


def clock_txt(u):
    if u < 0.55:
        return "8:09"
    if u < 1.3:
        return "9:31"
    if u < 2.0:
        return "9:59"
    if u < 4.2:
        return "10:00"
    return "6:30"


def chain_links(st, cam, a3, b3, u, sag, col=(196, 202, 228)):
    d = ImageDraw.Draw(st)
    L = float(np.linalg.norm(b3 - a3))
    n = max(4, int(L / 15))
    for i in range(n + 1):
        t = i / n
        p = a3 * (1 - t) + b3 * t + np.array([0, -sag * math.sin(math.pi * t) + 3 * math.sin(u * 12 + i), 0])
        c = cam.pt(p)
        z = cam.scale_at(p)
        if i % 2:
            ell(d, c[0], c[1], 5.5 * z, 3.2 * z, (34, 30, 56, 255))
            ell(d, c[0], c[1], 4.4 * z, 2.2 * z, col + (255,))
        else:
            ell(d, c[0], c[1], 3.2 * z, 5.5 * z, (34, 30, 56, 255))
            ell(d, c[0], c[1], 2.2 * z, 4.4 * z, col + (255,))


def demon(st, cam, pos, a, u):
    if a <= 0.02:
        return
    gblob(st, cam, pos, 330, (140, 60, 230), 0.4 * a)
    d = ImageDraw.Draw(st)
    c = cam.pt(pos)
    z = cam.scale_at(pos)
    r = 78 * z
    for j in range(7):                                      # smoke around the head
        ang = j * 0.9 + u * 0.6
        ell(d, c[0] + math.cos(ang) * r * 0.9, c[1] + math.sin(ang) * r * 0.8, r * 0.5, r * 0.5, (38, 14, 70, int(130 * a)))
    ell(d, c[0], c[1], r, r, (30, 12, 58, int(255 * a)))
    for sg in (-1, 1):
        ex_, ey_ = c[0] + sg * r * 0.42, c[1] - r * 0.1
        poly(d, [(ex_ - sg * r * 0.34, ey_ + r * 0.16), (ex_ + sg * r * 0.3, ey_ - r * 0.22), (ex_ + sg * r * 0.34, ey_ - r * 0.02), (ex_ - sg * r * 0.2, ey_ + r * 0.26)], (226, 190, 255, int(255 * a)))


def room(st, cam, u):
    sky(st, (18, 16, 46), (44, 34, 84), stars=False)
    d = ImageDraw.Draw(st)
    dawn = smooth(prog(u, 4.3, 5.2))
    wall = (46, 40, 86)
    poly3(d, cam, [(-1100, 0, ROOM_Z), (1100, 0, ROOM_Z), (1100, 900, ROOM_Z), (-1100, 900, ROOM_Z)], wall + (255,))
    # the window: night city with a moon (turns to dawn when the alarm goes)
    wx0, wx1, wy0, wy1 = -40, 400, 140, 540
    top = (int(lerp(10, 90, dawn)), int(lerp(12, 60, dawn)), int(lerp(36, 130, dawn)))
    bot = (int(lerp(26, 255, dawn)), int(lerp(28, 170, dawn)), int(lerp(70, 110, dawn)))
    poly3(d, cam, [(wx0, wy0, ROOM_Z - 2), (wx1, wy0, ROOM_Z - 2), (wx1, (wy0 + wy1) / 2, ROOM_Z - 2), (wx0, (wy0 + wy1) / 2, ROOM_Z - 2)], bot + (255,))
    poly3(d, cam, [(wx0, (wy0 + wy1) / 2, ROOM_Z - 2), (wx1, (wy0 + wy1) / 2, ROOM_Z - 2), (wx1, wy1, ROOM_Z - 2), (wx0, wy1, ROOM_Z - 2)], top + (255,))
    mc = cam.pt((310, 470, ROOM_Z - 4))
    zz = cam.scale_at((310, 470, ROOM_Z))
    ell(d, mc[0], mc[1], 34 * zz, 34 * zz, (236, 232, 200, 255) if dawn < 0.5 else (255, 230, 170, 255))
    if dawn < 0.5:
        ell(d, mc[0] + 12 * zz, mc[1] - 4 * zz, 30 * zz, 30 * zz, top + (255,))
    rg = np.random.default_rng(5)
    xx = wx0
    while xx < wx1 - 10:
        bw, bh = rg.uniform(34, 70), rg.uniform(70, 190)
        poly3(d, cam, [(xx, wy0, ROOM_Z - 3), (min(wx1, xx + bw), wy0, ROOM_Z - 3), (min(wx1, xx + bw), wy0 + bh, ROOM_Z - 3), (xx, wy0 + bh, ROOM_Z - 3)], (20, 22, 52, 255))
        for _ in range(int(bh / 28)):
            wxx, wyy = xx + rg.uniform(6, bw - 10), wy0 + rg.uniform(10, bh - 12)
            if wxx < wx1 - 6 and rg.uniform() < 0.6:
                poly3(d, cam, [(wxx, wyy, ROOM_Z - 4), (wxx + 7, wyy, ROOM_Z - 4), (wxx + 7, wyy + 9, ROOM_Z - 4), (wxx, wyy + 9, ROOM_Z - 4)], (255, 214, 120, 255))
        xx += bw + rg.uniform(3, 10)
    for xq in (wx0, wx1):
        seg3(d, cam, np.array([xq, wy0, ROOM_Z - 5]), np.array([xq, wy1, ROOM_Z - 5]), (22, 18, 50, 255), 9)
    for a_, b_ in ((wx0 - 90, wx0 - 6), (wx1 + 6, wx1 + 96)):   # curtains
        poly3(d, cam, [(a_, 80, ROOM_Z - 6), (b_, 80, ROOM_Z - 6), (b_, 640, ROOM_Z - 6), (a_, 640, ROOM_Z - 6)], (70, 40, 120, 255))
    # the trophy plaque on the wall, FINISH
    poly3(d, cam, [(-470, 330, ROOM_Z - 4), (-360, 330, ROOM_Z - 4), (-360, 450, ROOM_Z - 4), (-470, 450, ROOM_Z - 4)], (30, 26, 60, 255))
    c = cam.pt((-415, 395, ROOM_Z - 6))
    z = cam.scale_at((-415, 395, ROOM_Z))
    ell(d, c[0], c[1] - 6 * z, 26 * z, 22 * z, (244, 186, 60, 255))
    rrect(d, (c[0] - 7 * z, c[1] + 10 * z, c[0] + 7 * z, c[1] + 34 * z), 2, (244, 186, 60, 255))
    poly3(d, cam, [(-1100, 0, -700), (1100, 0, -700), (1100, 0, ROOM_Z), (-1100, 0, ROOM_Z)], (52, 36, 66, 255))
    for zz2 in np.arange(-680, ROOM_Z, 90):
        seg3(d, cam, np.array([-1100, 0.4, zz2]), np.array([1100, 0.4, zz2]), (34, 22, 48, 255), 2)
    # the bed and the nightstand with the clock
    box(d, cam, -520, -90, 0, 44, 20, 280, (52, 54, 120))
    box(d, cam, -520, -90, 44, 62, 20, 280, (82, 86, 170))
    box(d, cam, -545, -520, 0, 150, 20, 280, (40, 40, 90))
    box(d, cam, -500, -400, 62, 82, 80, 220, (190, 196, 236))
    box(d, cam, 60, 190, 0, 70, 120, 260, (86, 56, 90))
    box(d, cam, 72, 178, 70, 110, 150, 240, (24, 20, 40))
    c = cam.pt((125, 90, 148))
    z = cam.scale_at((125, 90, 148))
    f = font(BOLD, int(clamp(26 * z * K, 8, 120)))
    txt = clock_txt(u)
    tw = f.getlength(txt)
    ImageDraw.Draw(st).text((c[0] * K - tw / 2, c[1] * K - 14 * z * K), txt, font=f, fill=((255, 80, 90, 255) if txt != "6:30" else (255, 190, 90, 255)))
    gblob(st, cam, (125, 90, 150), 150, (255, 60, 80), 0.14)


def icon_phone(st, cam, pos, u, a=1.0):
    gblob(st, cam, pos, 260, (170, 80, 255), 0.55 * a)
    d = ImageDraw.Draw(st)
    c = cam.pt(pos)
    z = cam.scale_at(pos)
    rrect(d, (c[0] - 34 * z, c[1] - 60 * z, c[0] + 34 * z, c[1] + 60 * z), 9 * z, (22, 18, 44, 255), outline=(180, 120, 255, 255), w=3 * z)
    rrect(d, (c[0] - 28 * z, c[1] - 52 * z, c[0] + 28 * z, c[1] + 52 * z), 6 * z, (120, 70, 220, 255))
    poly(d, [(c[0] - 9 * z, c[1] - 12 * z), (c[0] + 12 * z, c[1]), (c[0] - 9 * z, c[1] + 12 * z)], (255, 255, 255, 255))
    for j in range(5):                                          # hearts, chats and play buttons float up off the screen
        t = (u * 0.7 + j * 0.2) % 1.0
        bx, by = c[0] + (j - 2) * 16 * z + 10 * math.sin(u * 3 + j) * z, c[1] - 60 * z - t * 130 * z
        col = [(255, 90, 140), (255, 70, 90), (110, 170, 255), (255, 90, 140), (180, 120, 255)][j]
        ell(d, bx, by, 9 * z, 9 * z, col + (int(255 * (1 - t) * a),))
        ell(d, bx, by, 3.4 * z, 3.4 * z, (255, 255, 255, int(220 * (1 - t) * a)))


PHONE_P = np.array([-330.0, 150.0, 80.0])
DEMON_P = np.array([-470.0, 330.0, 140.0])
HERO_RX = -10.0


def s2_draw(st, w, h, u):
    k = smooth(prog(u, 0, S2D))
    cam = cam_at((lerp(-170, -120, k), 175, 0), lerp(-0.1, -0.04, k), 0.03, lerp(1000, 860, k), w, h, 0.64)
    room(st, cam, u)
    ex = {}
    ph = u
    free = u >= 4.1
    # the phone glows behind-left, the demon appears and chains him
    if not free:
        icon_phone(st, cam, PHONE_P, u, 1.0)
    else:
        icon_phone(st, cam, PHONE_P + np.array([-260 * (u - 4.1), 0, 0]), u, max(0.0, 1 - (u - 4.1) * 2))
    da = smooth(prog(u, 1.7, 2.2)) * (1 - smooth(prog(u, 4.1, 4.4)))
    demon(st, cam, DEMON_P, da, u)
    # the hero: sits on the bed edge facing the phone, then stands, turns and strains forward against the chains
    stand = smooth(prog(u, 2.3, 2.9))
    if u < 2.3:
        p = loop_s(SIT, 4.6, 7.4, u, -60, 70, math.pi, HK)
        hd = math.pi
        x_ = -60
    else:
        pw = P3s(SIT, lerp(8.0, 9.6, smooth(prog(u, 2.3, 2.9))), -60, 70, math.pi, HK)
        hd = math.pi * (1 - smooth(prog(u, 2.8, 3.3)))
        if u < 3.3:
            p = pw
            x_ = -60
        else:
            if u < 4.1:
                x_ = -60 + 30 * math.sin(u * 14) * 0.4 + 50 * smooth(prog(u, 3.3, 4.1))
            else:
                x_ = -10 + 760 * (u - 4.1) ** 1.3
            p = run_s(x_ * 1.0 + (u * 90 if u < 4.1 else 0), x_, 70, 0.0, HK)
            hd = 0.0
    spd, q = fig(st, cam, p, hd, "hero", "sad" if u < 2.3 else "determined", u, floor_y=None if False else 0.0, eyes=True)
    # the chains: from the phone to his back, one more every 0.4 s
    if 2.0 <= u < 4.1:
        n = 1 + int((u - 2.0) / 0.45)
        back = q["neck"] * 0.55 + q["hip"] * 0.45
        for j in range(min(4, n)):
            b3 = back + np.array([-4, 14 * j - 20, 8 * (j - 1.5)])
            a3 = PHONE_P + np.array([0, 10 * j - 20, 8 * (j - 1.5)])
            chain_links(st, cam, a3, b3, u, 14 + 8 * j)
        if u > 2.9:                                             # the demon's grip glows along the chains
            gblob(st, cam, back, 90, (170, 80, 255), 0.5 * smooth(prog(u, 2.9, 3.4)))
    # the burst: a flash, rings, chain links thrown outward
    if 4.0 <= u < 5.0:
        t = (u - 4.0) / 1.0
        c0 = (q["neck"] + q["hip"]) / 2
        gblob(st, cam, c0, 260 * (0.4 + t), (255, 190, 80), 0.9 * (1 - t))
        d = ImageDraw.Draw(st)
        c = cam.pt(c0)
        z = cam.scale_at(c0)
        for rr in (1.0, 1.7):
            R_ = 90 * rr * t * z * 1.6
            line(d, [(c[0] + math.cos(a_) * R_, c[1] + math.sin(a_) * R_) for a_ in np.linspace(0, 2 * math.pi, 40)], (255, 220, 120, int(220 * (1 - t))), 6 * z * (1 - t) + 1)
        rg = np.random.default_rng(9)
        for j in range(22):
            ang = rg.uniform(0, 2 * math.pi)
            sp = rg.uniform(160, 420)
            p3 = c0 + np.array([math.cos(ang) * sp * t, math.sin(ang) * sp * t - 140 * t * t, 0])
            cc = cam.pt(p3)
            ell(d, cc[0], cc[1], 6 * z, 3.4 * z, (210, 216, 240, int(255 * (1 - t))))
    ex["sp"] = spd
    ex["head"] = spd["head"]
    return ex


def s2(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s2_draw(st, w, h, s), cool=0.2)
    a = smooth(prog(s, 0.2, 0.5)) * (1 - smooth(prog(s, 4.9, 5.2)))
    C.counter(im, 190, 120, "SCREEN TIME", "{} H".format(int(round(2 + 6 * smooth(prog(s, 0.2, 2.5))))), a, (255, 120, 140))
    if 2.0 < s < 4.2:
        da = smooth(prog(s, 2.0, 2.3)) * (1 - smooth(prog(s, 3.9, 4.2)))
        C.faded(im, da, lambda d: PW.spaced(d, W / 2, 380, "DISTRACTION", font(BOLD, 52), (222, 170, 255, 255), 10))
    if s > 4.05 and s < 4.3:
        C.overlay(im, (255, 230, 170, int(220 * (1 - abs(s - 4.12) / 0.18))))
    if s < 0.3:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.3))))
    return im, ex


# ================================================================ 3  THE RUN: one year, three temptations
S3D = 11.0
X0 = 200.0
X_PARTY = 1100.0
X_CTRL = 1960.0
X_TRIPN = 2900.0
T_TR = (X_TRIPN - X0) / RUN_V                     # he goes down here
T_LIE = T_TR + 1.2
T_UP = T_LIE + 1.5
X_UP = X_TRIPN + 110
RUN2 = 640.0
X_BED = X_UP + RUN2 * 1.0 + 560
SKY = [(0.0, (70, 56, 128), (255, 156, 100)), (2.6, (92, 150, 222), (226, 234, 250)), (5.4, (62, 50, 112), (255, 124, 92)),
       (7.6, (8, 10, 30), (30, 32, 72)), (11.0, (84, 60, 140), (255, 172, 104))]


def sky_t(u):
    for (t0, a0, b0), (t1, a1, b1) in zip(SKY, SKY[1:]):
        if u <= t1:
            k = smooth(clamp((u - t0) / (t1 - t0)))
            return tuple(int(lerp(a0[i], a1[i], k)) for i in range(3)), tuple(int(lerp(b0[i], b1[i], k)) for i in range(3))
    return SKY[-1][1], SKY[-1][2]


def hero_x3(u):
    if u < T_TR:
        return X0 + RUN_V * u
    if u < T_UP:
        return X_TRIPN + 110 * (1 - math.exp(-(u - T_TR) * 2.4))
    return X_UP + RUN2 * (u - T_UP)


def city(st, cam, u, xc):
    top, bot = sky_t(u)
    sky(st, top, bot, stars=False)
    d = ImageDraw.Draw(st)
    w, h = st.size[0] / K, st.size[1] / K
    night = 1.0 - smooth(clamp((u - 6.4) / 1.2)) * 0 if False else clamp((u - 6.2) / 1.6) * (1 - clamp((u - 9.4) / 1.6))
    # sun / moon
    sc = (w * 0.74, h * 0.28)
    ell(d, sc[0], sc[1], 70, 70, (255, 244, 200, 255) if night < 0.5 else (236, 236, 214, 255))
    # two layers of skyline, parallax with the camera
    for lay, (colk, par, base, amp) in enumerate(((0.55, 0.12, 0.50, 260), (0.4, 0.28, 0.58, 190))):
        rg = np.random.default_rng(11 + lay)
        col = tuple(int(c * colk + 18) for c in bot)
        x = -(xc * par) % 400 - 400
        i = int(xc * par // 400)
        while x < w + 200:
            rg2 = np.random.default_rng(abs(i * 7 + lay * 100))
            bw = rg2.uniform(70, 150)
            bh = rg2.uniform(0.35, 1.0) * amp
            poly(d, [(x, h * base + 230), (x, h * base - bh), (x + bw, h * base - bh), (x + bw, h * base + 230)], tint3(col, 0.55 + 0.45 * (1 - night)) + (255,))
            if night > 0.2 or lay == 0:
                for _ in range(int(bh / 26)):
                    wx, wy = x + rg2.uniform(6, bw - 14), h * base - bh + rg2.uniform(8, bh - 14)
                    if rg2.uniform() < 0.45:
                        poly(d, [(wx, wy), (wx + 8, wy), (wx + 8, wy + 11), (wx, wy + 11)], (255, 220, 130, int(60 + 190 * night)))
            x += bw + rg2.uniform(2, 14)
            i += 1
    # the road and sidewalk
    poly3(d, cam, [(xc - 3000, -0.5, -3200), (xc + 3000, -0.5, -3200), (xc + 3000, -0.5, -250), (xc - 3000, -0.5, -250)], tint3((44, 42, 62), 1.0 - 0.45 * night) + (255,))
    poly3(d, cam, [(xc - 3000, 0, -260), (xc + 3000, 0, -260), (xc + 3000, 0, 260), (xc - 3000, 0, 260)], tint3((60, 58, 78), 1.0 - 0.45 * night) + (255,))
    poly3(d, cam, [(xc - 3000, 0.3, 120), (xc + 3000, 0.3, 120), (xc + 3000, 0.3, 260), (xc - 3000, 0.3, 260)], tint3((96, 92, 116), 1.0 - 0.45 * night) + (255,))
    for xx in np.arange(int((xc - 1500) // 200) * 200, xc + 2400, 200):
        poly3(d, cam, [(xx, 0.5, -3), (xx + 90, 0.5, -3), (xx + 90, 0.5, 3), (xx, 0.5, 3)], (220, 220, 232, 255))
    # street lamps
    for xx in np.arange(int((xc - 1500) // 520) * 520, xc + 2400, 520):
        seg3(d, cam, np.array([xx, 0, 150]), np.array([xx, 300, 150]), (36, 36, 56, 255), 6)
        seg3(d, cam, np.array([xx, 300, 150]), np.array([xx + 50, 300, 150]), (36, 36, 56, 255), 5)
        gblob(st, cam, (xx + 50, 292, 150), 130, (255, 214, 140), 0.25 + 0.5 * night)


def tint3(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def party_wall(st, cam, u):
    d = ImageDraw.Draw(st)
    x0, x1 = X_PARTY - 190, X_PARTY + 190
    poly3(d, cam, [(x0 - 40, 0, 264), (x1 + 40, 0, 264), (x1 + 40, 520, 264), (x0 - 40, 520, 264)], (44, 36, 78, 255))
    poly3(d, cam, [(x0, 90, 262), (x1, 90, 262), (x1, 380, 262), (x0, 380, 262)], (230, 70, 190, 255))
    poly3(d, cam, [(x0 + 10, 100, 261), (x1 - 10, 100, 261), (x1 - 10, 370, 261), (x0 + 10, 370, 261)], (96, 30, 120, 255))
    gblob(st, cam, (X_PARTY, 240, 250), 420, (255, 70, 200), 0.5)
    for j in range(6):                                              # disco beams
        ang = u * 2 + j
        c = cam.pt((X_PARTY + math.cos(ang) * 120, 340 + math.sin(ang * 1.3) * 20, 258))
        ell(ImageDraw.Draw(st), c[0], c[1], 10, 10, (255, 230, 255, 160))
    sps = []
    for xx, who, ph in ((X_PARTY - 70, DANCER_A, 0.0), (X_PARTY + 80, DANCER_B, 0.7)):
        p = loop_s(DANCE, 0.5, 5.0, u + ph, xx, 230, -math.pi / 2, 0.95)
        sp, _ = N.figure_c(st, cam, p, -math.pi / 2, who, "happy", 0.95, floor_y=0.0)
        sps.append(sp)
    return sps


def controller(st, cam, u):
    """a game controller dropped in front of him by the demon, then it lies on the road"""
    if u < 2.3:
        return
    t = clamp((u - 2.3) / 0.7)
    y = lerp(520, 24, t * t)
    p = (X_CTRL, y, -15)
    d = ImageDraw.Draw(st)
    c = cam.pt(p)
    z = cam.scale_at(p)
    gblob(st, cam, p, 90, (170, 90, 255), 0.45)
    ell(d, c[0], c[1], 38 * z, 22 * z, (36, 30, 70, 255))
    ell(d, c[0] - 28 * z, c[1] + 12 * z, 16 * z, 22 * z, (36, 30, 70, 255))
    ell(d, c[0] + 28 * z, c[1] + 12 * z, 16 * z, 22 * z, (36, 30, 70, 255))
    ell(d, c[0], c[1], 30 * z, 16 * z, (120, 90, 230, 255))
    for sg in (-1, 1):
        line(d, [(c[0] + sg * 22 * z - 6 * z, c[1] - 2 * z), (c[0] + sg * 22 * z + 6 * z, c[1] - 2 * z)], (240, 240, 250, 255), 3 * z)
        ell(d, c[0] + sg * 24 * z, c[1] + 2 * z, 3.2 * z, 3.2 * z, (255, 200, 90, 255))


def chat_swarm(st, cam, u, hx):
    """notifications fly in from the right and swamp him"""
    t0, t1 = T_TR - 0.9, T_TR
    if not (t0 <= u < T_TR + 0.7):
        return
    d = ImageDraw.Draw(st)
    for j in range(8):
        k = clamp((u - t0 - j * 0.05) / 0.85)
        x = lerp(hx + 800 + j * 60, hx + 40, k * k)
        y = 100 + 30 * math.sin(j * 1.3) + (1 - k) * 60 * math.sin(j)
        p = (x, y, -15 + (j % 3) * 14)
        c = cam.pt(p)
        z = cam.scale_at(p)
        col = [(255, 90, 140), (110, 170, 255), (255, 90, 140), (180, 120, 255)][j % 4]
        if u > T_TR:
            col = col
        rrect(d, (c[0] - 26 * z, c[1] - 18 * z, c[0] + 26 * z, c[1] + 14 * z), 8 * z, col + (255,))
        poly(d, [(c[0] - 8 * z, c[1] + 12 * z), (c[0] - 16 * z, c[1] + 26 * z), (c[0] + 2 * z, c[1] + 12 * z)], col + (255,))
        ell(d, c[0], c[1] - 3 * z, 5 * z, 5 * z, (255, 255, 255, 255))
        ell(d, c[0] + 11 * z, c[1] - 3 * z, 3 * z, 3 * z, (255, 255, 255, 220))


def bed_flying(st, cam, u):
    d = ImageDraw.Draw(st)
    px = X_BED
    bob = 6 * math.sin(u * 5)
    gblob(st, cam, (px, 50, -15), 150, (150, 100, 255), 0.4)
    box(d, cam, px - 70, px + 70, 14 + bob, 40 + bob, -40, 20, (92, 96, 200))
    box(d, cam, px - 74, px - 62, 14 + bob, 80 + bob, -40, 20, (66, 60, 150))
    box(d, cam, px + 20, px + 60, 40 + bob, 52 + bob, -30, 10, (210, 214, 250))
    c = cam.pt((px, 130 + bob, -15))
    z = cam.scale_at((px, 130, -15))
    dd = ImageDraw.Draw(st)
    ell(dd, c[0], c[1], 24 * z, 24 * z, (250, 244, 210, 255))
    ell(dd, c[0] + 10 * z, c[1] - 3 * z, 21 * z, 21 * z, (66, 50, 130, 255))


def hurdle_pose(x, z, x_start, dur, spd=RUN_V):
    k = clamp((x - x_start) / (spd * dur))
    return P3s(HURD, lerp(0.5, 1.15, k), x, z, 0.0, HK)


def s3_draw(st, w, h, u):
    xh = hero_x3(u)
    lying = T_TR + 0.3 < u < T_LIE + 0.2
    k = smooth(prog(u, T_TR + 0.2, T_TR + 0.9)) * (1 - smooth(prog(u, T_LIE, T_UP)))
    cam = cam_at((xh + lerp(120, 40, k), lerp(150, 60, k), -10), -0.16 - 0.05 * math.sin(u * 0.5), 0.05, lerp(740, 520, k), w, h, 0.56)
    city(st, cam, u, xh)
    ex = {}
    sps = party_wall(st, cam, u)
    ex["dancers"] = sps
    controller(st, cam, u)
    bed_flying(st, cam, u)
    chat_swarm(st, cam, u, xh)
    # the hero
    fire = smooth(prog(u, T_UP - 0.3, T_UP + 0.6))
    if u < T_TR:
        # hurdle the controller
        hs = X_CTRL - 120
        if hs <= xh < hs + RUN_V * 0.65:
            p = hurdle_pose(xh, LANE_H, hs, 0.65)
        else:
            p = run_s(xh, xh, LANE_H, 0.0, HK)
        exh = "determined"
    elif u < T_LIE:
        v = u - T_TR
        p = N.trip_fwd(v, xh, LANE_H)
        exh = "shocked" if v < 0.9 else "cry"
    elif u < T_UP:
        w_ = (u - T_LIE) / (T_UP - T_LIE)
        ghd = math.pi * (1 - smooth(prog(w_, 0.45, 0.95)))      # the clip lies the other way round: start head-forward, turn while rising
        g = to_floor(P3s(N.GETUP, lerp(1.7, 4.6, w_), xh, LANE_H, ghd, 1.0), 1.0)
        p = N.blendp_(N.trip_fwd(1.0, xh, LANE_H), g, smooth(clamp(w_ / 0.15)))
        exh = "determined"
    else:
        hs = X_BED - 130
        if hs <= xh < hs + RUN2 * 0.65:
            p = hurdle_pose(xh, LANE_H, hs, 0.65, RUN2)
        else:
            p = run_s(xh, xh, LANE_H, 0.0, HK)
        exh = "determined"
    sp, q = fig(st, cam, p, 0.0, "hero", exh, u, fire=fire)
    ex["hsp"] = sp
    # the demon watches from the sky, top right, big when something is coming
    return ex


def events(u):
    """what the demon is doing now: (a, label)"""
    a = 0.0
    for t0, t1 in ((2.0, 3.8), (T_TR - 1.2, T_TR + 0.6), (T_UP + 0.5, T_UP + 1.9)):
        a = max(a, smooth(prog(u, t0, t0 + 0.3)) * (1 - smooth(prog(u, t1 - 0.3, t1))))
    return a


def s3(s):
    def draw(st, w, h):
        ex = s3_draw(st, w, h, s)
        # the demon floats top-right, in screen space
        a = events(s)
        if a > 0.02:
            d = ImageDraw.Draw(st)
            c = (w * 0.8, 340 + 12 * math.sin(s * 3))
            r = 96
            for j in range(7):
                ang = j * 0.9 + s * 0.6
                ell(d, c[0] + math.cos(ang) * r * 0.9, c[1] + math.sin(ang) * r * 0.8, r * 0.5, r * 0.5, (38, 14, 70, int(110 * a)))
            ell(d, c[0], c[1], r, r, (30, 12, 58, int(255 * a)))
            for sg in (-1, 1):
                ex_, ey_ = c[0] + sg * r * 0.42, c[1] - r * 0.1
                poly(d, [(ex_ - sg * r * 0.34, ey_ + r * 0.16), (ex_ + sg * r * 0.3, ey_ - r * 0.22), (ex_ + sg * r * 0.34, ey_ - r * 0.02), (ex_ - sg * r * 0.2, ey_ + r * 0.26)], (226, 190, 255, int(255 * a)))
        return ex
    im, ex = C.panel(W, H, s, draw, cool=0.1)
    beaten = (1 if s > T_TR - 0.6 else 0) + (1 if s > T_UP else 0) + (1 if s > X_BED_T + 0.9 else 0)
    day = 1 + int(364 * smooth(prog(s, 0.3, S3D - 0.6)))
    a = smooth(prog(s, 0.1, 0.4))
    C.counter(im, 190, 120, "DAY", str(day), a, (240, 244, 255))
    C.counter(im, W - 190, 120, "BEATEN", "{} / 3".format(beaten), a, GOLD)
    sp = ex["dancers"][0]
    say_overlay(im, s, 1.1, 2.7, "WHILE THEY'RE OUT PARTYING...", sp, 30, -190, 34)
    if s < 0.25:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.25))))
    return im, ex


X_BED_T = T_UP + (X_BED - 130 - X_UP) / RUN2

# ================================================================ 4  THE REMATCH
S4D = 7.2
U_H0, U_H1 = 1.4, 2.05                      # the hurdle window
X_STRT = F - 1130.0


def s4_x(u):
    if u < U_H1:
        return X_STRT + RUN_V * u
    if u < 2.05 + 1.0 and False:
        pass
    xl = X_STRT + RUN_V * U_H1
    if xl + 760 * (u - U_H1) < F:
        return xl + 760 * (u - U_H1)
    t_f = U_H1 + (F - xl) / 760.0
    return F + 280 * (1 - math.exp(-(u - t_f) * 2.6))


T4_FIN = U_H1 + (F - (X_STRT + RUN_V * U_H1)) / 760.0


def s4_rx(u):
    if u < U_H0:
        return X_STRT + RUN_V * u - 34
    return X_STRT + RUN_V * U_H0 - 34 + 330 * (u - U_H0)


def s4_draw(st, w, h, u):
    xh, xr = s4_x(u), s4_rx(u)
    k = smooth(prog(u, T4_FIN, 4.5))
    cam = cam_at((xh + lerp(110, 60, k), lerp(150, 135, k), -10), lerp(-0.22, 0.1, k), 0.05, lerp(820, 600, k), w, h, 0.56)
    N.stadium(st, cam, u + 6.0, crowd_on=1.0, glare=1.0)
    gblob(st, cam, (F - 600, 300, 400), 1300, (255, 150, 80), 0.26, 0.2)
    torn = xh > F
    ribbon(st, cam, torn, max(0.0, u - T4_FIN))
    # the rival tries the same trick; the hero jumps the leg
    zr = lerp(LANE_R, -4.0, smooth(prog(u, 0.7, 1.3)))
    if u > U_H1:
        zr = lerp(-4.0, LANE_R, smooth(prog(u, U_H1, U_H1 + 0.8)))
    pr = run_s(xr, xr, zr, 0.0, HK)
    pr = kick_leg(pr, HK, smooth(prog(u, 1.2, 1.4)) * (1 - smooth(prog(u, 1.95, 2.2))))
    fig(st, cam, pr, 0.0, "rival", "angry" if u < U_H1 else "shocked", u)
    # the hero: runs, jumps the leg, takes the ribbon, arms up
    if U_H0 <= u < U_H1:
        ph = P3s(HURD, lerp(0.5, 1.15, (u - U_H0) / (U_H1 - U_H0)), xh, LANE_H, 0.0, HK)
    elif u < T4_FIN + 0.1:
        ph = run_s(xh, xh, LANE_H, 0.0, HK)
    else:
        j = loop_s(N.JOY, 0.9, 2.5, u, xh, LANE_H, 0.0, HK)
        ph = N.blendp_(run_s(xh, xh, LANE_H, 0.0, HK), j, smooth(prog(u, T4_FIN + 0.2, T4_FIN + 0.7)))
    sp, q = fig(st, cam, ph, 0.0, "hero", "happy" if u > T4_FIN else "determined", u, fire=1.0)
    N.impact(st, cam, (X_STRT + RUN_V * U_H0 + 40, 30, -4), u - (U_H0 + 0.15), 0.3) if False else None
    if u > T4_FIN:
        N.confetti(st, w, h, u, smooth(prog(u, T4_FIN, T4_FIN + 0.3)))
    return {"hsp": sp}


def s4(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s4_draw(st, w, h, s), warm=0.55)
    a = smooth(prog(s, 0.1, 0.4))
    C.counter(im, 190, 120, "DAY", "365", a, (240, 244, 255))
    C.counter(im, W - 190, 120, "RACE", "2", a, GOLD)
    narr(im, s, 4.4, S4D, "DISTRACTION WON ONE RACE.", "DISCIPLINE WON THE NEXT.", 300, 58, 58)
    if s < 0.3:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.3))))
    if s > S4D - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S4D - 0.5, S4D)))))
    return im, ex


# ================================================================ timeline, sound, render
SPEED = 1.1
SCENES = [(s1, S1D), (s2, S2D), (s3, S3D), (s4, S4D)]
SEG_T = []
_t = 0.0
for _f, _d in SCENES:
    SEG_T.append(_t)
    _t += _d
VDUR = _t
NF = int(round(VDUR / SPEED * FPS))


def frame(t):
    for i, ((f, dur), t0) in enumerate(zip(SCENES, SEG_T)):
        if t < t0 + dur or i == len(SCENES) - 1:
            im, _ = f(t - t0)
            return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def bed(a, b, g, lo, hi, seed=1):
        L = b - a
        w = noise(L, seed, lo=lo, hi=hi)[:int(L * SR)]
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.3 * SR), 0, 1)
        mix_in(out, w, a, g, 0.0)
    T = SEG_T
    T1, T2, T3, T4 = T
    put(out, track("Undaunted.mp3", 60.0, T2 - T1 + 0.4), 0.0, 0.7, fin=0.3, fout=0.6)
    put(out, track("Hitman.mp3", 20.0, T3 - T2 + 0.4), T2 - 0.1, 0.8, fin=0.4, fout=0.5)
    put(out, track("Undaunted.mp3", 110.0, T4 - T3 + 0.6), T3 - 0.1, 0.75, fin=0.3, fout=0.4)
    put(out, track("Eternal Hope.mp3", 20.0, VDUR - T4 - T4_FIN + 1.0), T4 + T4_FIN - 0.2, 0.95, fin=0.3, fout=1.4)
    # stadium crowd, hook and rematch
    bed(T1, T2, 0.28, 300, 2500, 2)
    bed(T4, T4 + 5.5, 0.3, 300, 2500, 3)
    burst(T1 + T_TRIP - 0.12, 0.3, 60, 900, 1.0, 11)                  # the hook of the leg
    burst(T1 + T_TRIP + 0.4, 0.35, 40, 700, 0.9, 12)                  # the fall
    bed(T1 + T_TRIP + 0.7, T2, 0.5, 400, 3500, 13)                    # the roar for the winner
    # the room: phone pings, chains, the break, the alarm
    for k in range(6):
        mix_in(out, tone(1320 + 120 * (k % 3), 0.12, (1, 0.5), a=0.003, d=0.09), T2 + 0.4 + 0.45 * k, 0.25, 0.0)
    for k in range(10):
        burst(T2 + 2.0 + 0.2 * k, 0.07, 2500, 9000, 0.3, 30 + k)
    burst(T2 + 4.0, 0.7, 40, 600, 1.0, 21)
    burst(T2 + 4.02, 0.5, 2000, 9000, 0.8, 22)
    for k in range(4):
        mix_in(out, tone(1800, 0.18, (1, 0.5), a=0.004, d=0.12), T2 + 4.35 + 0.25 * k, 0.35, 0.0)
    # footsteps through the run, the controller, the trip, the fire
    for k in range(int(S3D / 0.33)):
        burst(T3 + 0.2 + 0.33 * k, 0.07, 200, 1500, 0.22, 40 + k % 20)
    burst(T3 + T_TR + 0.1, 0.35, 40, 900, 1.0, 23)
    for k in range(4):
        for dt, g in ((0.0, 1.0), (0.22, 0.65)):
            mix_in(out, tone(55, 0.18, (1, 0.5), a=0.003, d=0.15), T3 + T_TR + 0.4 + 0.6 * k + dt, g, 0.0)
    burst(T3 + T_UP, 0.6, 80, 2500, 0.8, 24)
    for k in range(10):
        burst(T4 + 0.3 + RUN_V * 0 + 0.33 * k, 0.07, 200, 1500, 0.2, 60 + k)
    burst(T4 + T4_FIN, 0.5, 300, 6000, 0.8, 25)
    for t0 in T[1:]:
        w2 = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w2, t0 - 0.2, 0.1, 0.0)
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
        print(p, "video", round(VDUR, 1), "s, scenes at", [round(x, 1) for x in SEG_T])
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
    print('Credit: Music: "Undaunted", "Hitman", "Eternal Hope" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
