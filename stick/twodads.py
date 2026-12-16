#!/usr/bin/env python3
"""TWO DADS. SAME FAILURES. DIFFERENT SONS. - portrait 1080x1920, ~24 s. Our own idea (the owner's script).

Split screen: the TOP panel is Dad #1 (cold, grey), the BOTTOM panel is Dad #2 (warm, sunny). Same kids, same failures.

0-3   HOOK   both dads beside their sons on the track. "SAME KIDS. SAME FAILURES. / WATCH WHAT EACH DAD DOES."
3-10  RACE   both sons finish last. Dad #1: "YOU'RE A LOSER." and walks away. Dad #2 kneels: "TOMORROW WE TRAIN. TOGETHER."
10-17 TEST   both get a zero. Dad #1 takes the paper and tears it. Dad #2 sits beside him and they open the book together.
17-26 LATER  "10 YEARS LATER". Both hold a rejection letter. Son #1 hides his behind his back. Son #2 sits and writes a new application.
      END    ONE SON LEARNED TO HIDE. / ONE LEARNED TO TRY.

Motion (all CMU): run 09_01, walk 07_01, idle 79_73, sad 79_71, upset 79_74, kneel 23_03, sit 13_04, typing 79_85.

    python3 stick/twodads.py --stills [t ...]   -> stick/twodads/stills.png
    python3 stick/twodads.py stick/twodads.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import needwin as N  # noqa
import plank as PK  # noqa
import stylefig as SF  # noqa
import biz as BZ  # noqa
import closer as C  # noqa
import porchlight as PL  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
from janitor import seg3, poly3  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from orbit3d import shift3  # noqa
from biz import sky, box  # noqa
from porchlight import P3s, run_s, walk_s, loop_s, cam_at, gblob, say_overlay, narr, tint  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "twodads"
FPS = 30
SR = 44100
BOLD = N.BOLD
SPEED = 1.15
HW, HH = W, H // 2

SADC, IDLE, SIT, UPSET, KNEEL, TYPE = "079/79_71", "079/79_73", "013/13_04", "079/79_74", "023/23_03", "079/79_85"
WHITE = (234, 236, 242)
DADS = [dict(body=WHITE, shirt=(122, 52, 60), pants=(38, 42, 58), acc=("glasses",)),          # dad #1: stern, glasses
        dict(body=WHITE, shirt=(46, 104, 152), pants=(42, 48, 66), acc=("mustache",))]       # dad #2: warm, moustache
SONS = [dict(body=WHITE, shirt=(146, 84, 90), pants=(44, 48, 64), acc=("cap",)), dict(body=WHITE, shirt=(84, 142, 188), pants=(44, 50, 70), acc=("cap",))]
MEN = [dict(SONS[0], acc=()), dict(SONS[1], acc=())]                                        # the sons, ten years later
KIDS = [dict(body=WHITE, shirt=c, pants=(60, 62, 80), acc=()) for c in ((150, 130, 70), (100, 140, 96), (130, 100, 150))]
KS = 0.68                           # a boy
LBL = ["DAD #1", "DAD #2"]

# ------------------------------------------------------------------ timeline
DT = 0.0                                  # the film opens straight in the situation: the boys are already wobbling along at second 0
S2D, S3D, S4D = 6.4, 7.0, 10.0
SCENES_T = [0.0, S2D, S2D + S3D]
VDUR = S2D + S3D + S4D
NF = int(round(VDUR / SPEED * FPS))
T_END_TXT = VDUR - 3.4


def cap_fn(col):
    def fn(d, cam, q, hd, hp, R, ps):
        d.chord(((hp[0] - R * 1.05) * K, (hp[1] - R * 1.0) * K, (hp[0] + R * 1.05) * K, (hp[1] + R * 0.6) * K), 180, 360, fill=tint(col, 0.75) + (255,))
        d.chord(((hp[0] - R * 1.05) * K, (hp[1] - R * 1.0) * K, (hp[0] + R * 1.05) * K, (hp[1] + R * 0.6) * K), 180, 360, outline=(18, 18, 24, 255), width=int(2.2 * K))
    return fn


def fig(st, cam, p, hd, spec, expr, k, floor_y=0.0):
    """look B: a clothed cartoon, drawn from the same mocap pose; a soft contact shadow under the feet"""
    q = BZ.full(p, hd)
    if floor_y is not None:
        d = ImageDraw.Draw(st)
        fx = (q["fl"][0] + q["fr"][0]) / 2
        fz = (q["fl"][2] + q["fr"][2]) / 2
        for kk, al in ((1.0, 60), (0.7, 70), (0.42, 80)):
            pts = [cam.pt((fx + math.cos(t) * 70 * k * kk, floor_y + 0.8, fz + math.sin(t) * 34 * k * kk)) for t in np.linspace(0, 2 * math.pi, 22)]
            poly(d, pts, (4, 5, 10, al))
    acc = []
    for a_ in spec.get("acc", ()):
        acc.append(cap_fn(spec["shirt"]) if a_ == "cap" else (SF.glasses if a_ == "glasses" else SF.mustache))
    SF.draw(st, cam, p, hd, spec, "cartoon", expr, k, extras=tuple(acc))
    return {"head": cam.pt(q["head"])}, q


def quad(cam, c3, w, h, rot=0.0):
    """a billboard (always facing the camera) centred on a 3D point: world size w x h"""
    r, u = cam.r, cam.u
    cs, sn = math.cos(rot), math.sin(rot)
    pts = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        a, b = sx * w / 2, sy * h / 2
        a, b = a * cs - b * sn, a * sn + b * cs
        pts.append(cam.pt(np.asarray(c3, float) + r * (-a) + u * b))
    return pts


def paper(st, cam, c3, w=70, h=92, rot=0.0, label="0", col=(214, 40, 48), a=1.0, tear=0.0, kind="test", sub=""):
    d = ImageDraw.Draw(st)
    P = quad(cam, c3, w, h, rot)
    poly(d, P, (248, 246, 240, int(255 * a)), (120, 116, 110, int(255 * a)), 1.6)
    c = cam.pt(c3)
    z = cam.scale_at(c3)
    for j in range(4):                                  # ruled lines
        yy = (j - 1.5) * h * 0.13
        line(d, [(c[0] - w * 0.36 * z, c[1] + yy * z - h * 0.16 * z), (c[0] + w * 0.36 * z, c[1] + yy * z - h * 0.16 * z)], (150, 150, 160, int(180 * a)), 1.4)
    f = font(BOLD, int(clamp(h * 0.62 * z * K, 8, 380)))
    tw = f.getlength(label)
    ImageDraw.Draw(st).text((c[0] * K - tw / 2, (c[1] - h * 0.33 * z) * K), label, font=f, fill=col + (int(255 * a),))
    if sub:
        f2 = font(BOLD, int(clamp(h * 0.15 * z * K, 6, 120)))
        tw2 = f2.getlength(sub)
        ImageDraw.Draw(st).text((c[0] * K - tw2 / 2, (c[1] + h * 0.32 * z) * K), sub, font=f2, fill=col + (int(255 * a),))


# ================================================================ backgrounds: cold and grey above, warm and sunny below
def bg_track(st, cam, w, h, ph, u):
    top, bot = ((8, 12, 28), (44, 58, 98)) if ph == 0 else ((18, 14, 34), (136, 74, 66))
    sky(st, top, bot, stars=(ph == 0))
    d = ImageDraw.Draw(st)
    grass = (22, 44, 40) if ph == 0 else (30, 62, 42)
    trk = (104, 62, 62) if ph == 0 else (150, 78, 56)
    cx = cam.C[0]
    poly3(d, cam, [(cx - 6000, 0, -3000), (cx + 6000, 0, -3000), (cx + 6000, 0, 3000), (cx - 6000, 0, 3000)], grass + (255,))
    poly3(d, cam, [(cx - 6000, 0.3, -160), (cx + 6000, 0.3, -160), (cx + 6000, 0.3, 190), (cx - 6000, 0.3, 190)], trk + (255,))
    for zz in (-90, 15, 120):
        poly3(d, cam, [(cx - 6000, 0.6, zz - 2), (cx + 6000, 0.6, zz - 2), (cx + 6000, 0.6, zz + 2), (cx - 6000, 0.6, zz + 2)], (186, 188, 200, 255))
    # a fence, dark trees, floodlights
    for xx in np.arange(int((cx - 2500) // 120) * 120, cx + 3000, 120):
        seg3(d, cam, np.array([xx, 0, 330]), np.array([xx, 80, 330]), (110, 114, 130, 255), 4)
    seg3(d, cam, np.array([cx - 3000, 70, 330]), np.array([cx + 3000, 70, 330]), (110, 114, 130, 255), 4)
    rg = np.random.default_rng(4)
    for xx in np.arange(int((cx - 2500) // 330) * 330, cx + 3000, 330):
        zz = 700 + rg.uniform(-60, 60)
        seg3(d, cam, np.array([xx, 0, zz]), np.array([xx, 190, zz]), (30, 24, 20, 255), 9)
        c = cam.pt((xx, 260, zz))
        r = 120 * cam.scale_at((xx, 0, zz))
        ell(d, c[0], c[1], r * 0.85, r, ((14, 26, 30) if ph == 0 else (18, 38, 30)) + (255,))
    for xx in np.arange(int((cx - 2500) // 900) * 900, cx + 3000, 900):
        seg3(d, cam, np.array([xx, 0, 420]), np.array([xx, 520, 420]), (60, 64, 84, 255), 8)
        gblob(st, cam, (xx, 540, 420), 420, (200, 214, 255) if ph == 0 else (255, 210, 150), 0.55)
        gblob(st, cam, (xx, 5, 120), 700, (200, 214, 255) if ph == 0 else (255, 210, 150), 0.16, 0.2)
    if ph == 0:
        rg2 = np.random.default_rng(int(u * 18))
        for _ in range(40):                              # drizzle
            x, y, z = cx + rg2.uniform(-900, 900), rg2.uniform(30, 520), rg2.uniform(-300, 300)
            a_, b_ = cam.pt((x, y, z)), cam.pt((x - 12, y - 40, z))
            line(ImageDraw.Draw(st), [a_, b_], (170, 190, 230, 110), 1.4)
    decor_track(st, cam, ph, u)
    # the finish line and tape
    FL = FINISH
    for k_ in range(10):
        for j in range(2):
            poly3(d, cam, [(FL + j * 16, 0.9, -160 + k_ * 35), (FL + j * 16 + 16, 0.9, -160 + k_ * 35), (FL + j * 16 + 16, 0.9, -160 + (k_ + 1) * 35), (FL + j * 16, 0.9, -160 + (k_ + 1) * 35)],
                  ((230, 230, 236) if (k_ + j) % 2 else (24, 24, 30)) + (255,))
    for zz in (-175, 205):
        seg3(d, cam, np.array([FL + 8, 0, zz]), np.array([FL + 8, 230, zz]), (150, 154, 170, 255), 8)
    poly3(d, cam, [(FL - 4, 205, -190), (FL + 20, 205, -190), (FL + 20, 245, 220), (FL - 4, 245, 220)], (20, 24, 40, 255))
    c = cam.pt((FL + 10, 225, 15))
    z = cam.scale_at((FL + 10, 225, 15))
    if cam.depth((FL + 10, 225, 15)) > 60:
        PW.spaced(d, c[0] * K, (c[1] - 16 * z) * K, "FINISH", font(BOLD, int(clamp(34 * z * K, 8, 220))), (230, 236, 250, 255), 5)


FINISH = 1500.0


def bg_room(st, cam, w, h, ph, u, kind="school"):
    wall, floor = ((36, 42, 60), (30, 30, 40)) if ph == 0 else ((86, 62, 46), (84, 56, 36))
    sky(st, wall, tint(wall, 0.85), stars=False)
    d = ImageDraw.Draw(st)
    poly3(d, cam, [(-1200, 0, 380), (1200, 0, 380), (1200, 700, 380), (-1200, 700, 380)], wall + (255,))
    poly3(d, cam, [(-1200, 0, -900), (1200, 0, -900), (1200, 0, 380), (-1200, 0, 380)], floor + (255,))
    for zz in np.arange(-880, 380, 90):
        seg3(d, cam, np.array([-1200, 0.4, zz]), np.array([1200, 0.4, zz]), tint(floor, 0.7) + (255,), 2)
    # a window onto the night: rain and the odd flash of lightning above, a warm dusk below
    wx0, wx1, wy0, wy1 = 360, 640, 190, 470
    flash = 0.0
    if ph == 0:
        ft = u % 4.6
        flash = max(0.0, 1 - abs(ft - 1.0) / 0.12) * 0.6
    sc = (int(24 + 120 * flash), int(30 + 120 * flash), int(50 + 120 * flash)) if ph == 0 else (60, 44, 70)
    poly3(d, cam, [(wx0, wy0, 378), (wx1, wy0, 378), (wx1, wy1, 378), (wx0, wy1, 378)], sc + (255,))
    for xx in (wx0, (wx0 + wx1) / 2, wx1):
        seg3(d, cam, np.array([xx, wy0, 377]), np.array([xx, wy1, 377]), tint(wall, 0.5) + (255,), 6)
    seg3(d, cam, np.array([wx0, (wy0 + wy1) / 2, 377]), np.array([wx1, (wy0 + wy1) / 2, 377]), tint(wall, 0.5) + (255,), 6)
    if ph == 0:
        rg = np.random.default_rng(int(u * 14))
        for _ in range(26):                              # rain on the glass
            x, y = rg.uniform(wx0, wx1), rg.uniform(wy0, wy1)
            seg3(d, cam, np.array([x, y, 376]), np.array([x - 4, y - 24, 376]), (150, 170, 210, 180), 1.6)
        gblob(st, cam, (60, 470, 100), 520, (120, 140, 210), 0.12 + 0.3 * flash)
    else:
        gblob(st, cam, (500, 300, 360), 360, (255, 170, 100), 0.18)
    if kind == 'flat':
        decor_flat(st, cam, ph, u)
    else:
        decor_study(st, cam, ph, u)
    # the lamp: cold and thin above, a warm pool of light below
    if ph == 1:
        gblob(st, cam, (170, 260, 60), 620, (255, 190, 110), 0.55)
        gblob(st, cam, (170, 110, 60), 420, (255, 200, 130), 0.3, 0.6)
    else:
        gblob(st, cam, (170, 260, 60), 420, (160, 176, 230), 0.22)



# ================================================================ set dressing: every place has features, not just a colour
def wrect(d, cam, x0, x1, y0, y1, col, z=376.0, a=255):
    poly3(d, cam, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], col + (a,))


def wframe(d, cam, x0, x1, y0, y1, inner, frame=(60, 44, 32), t=6.0, z=376.0):
    wrect(d, cam, x0 - t, x1 + t, y0 - t, y1 + t, frame, z + 0.4)
    wrect(d, cam, x0, x1, y0, y1, inner, z)


def wtext(st, cam, x, y, txt, size, col, z=375.0):
    c = cam.pt((x, y, z))
    zz = cam.scale_at((x, y, z))
    f = font(BOLD, int(clamp(size * zz * K, 6, 200)))
    tw = f.getlength(txt)
    ImageDraw.Draw(st).text((c[0] * K - tw / 2, (c[1] - size * 0.5 * zz) * K), txt, font=f, fill=col + (255,))


def plant(d, cam, x, z, y0=0.0, s_=1.0, col=(46, 120, 66)):
    box(d, cam, x - 22 * s_, x + 22 * s_, y0, y0 + 36 * s_, z - 22 * s_, z + 22 * s_, (120, 74, 52))
    rg = np.random.default_rng(abs(int(x * 7 + z)))
    for j in range(7):
        a = rg.uniform(-1.1, 1.1)
        c = cam.pt((x + math.sin(a) * 36 * s_, y0 + 36 * s_ + 40 * s_ + rg.uniform(0, 36) * s_, z + rg.uniform(-10, 10)))
        r = 20 * s_ * cam.scale_at((x, y0 + 60, z))
        ell(d, c[0], c[1], r * 0.7, r * 1.2, tint(col, rg.uniform(0.7, 1.15)) + (255,))


def clock_wall(d, cam, x, y, r, u, col=(236, 232, 220)):
    c = cam.pt((x, y, 375.0))
    zz = cam.scale_at((x, y, 375.0))
    ell(d, c[0], c[1], (r + 4) * zz, (r + 4) * zz, (40, 32, 28, 255))
    ell(d, c[0], c[1], r * zz, r * zz, col + (255,))
    for j in range(12):
        a = j * math.pi / 6
        line(d, [(c[0] + math.cos(a) * r * 0.82 * zz, c[1] + math.sin(a) * r * 0.82 * zz), (c[0] + math.cos(a) * r * 0.94 * zz, c[1] + math.sin(a) * r * 0.94 * zz)], (50, 44, 40, 255), 1.6)
    am, ah = u * 0.5, u * 0.04
    line(d, [(c[0], c[1]), (c[0] + math.sin(am) * r * 0.78 * zz, c[1] - math.cos(am) * r * 0.78 * zz)], (30, 26, 24, 255), 2.0)
    line(d, [(c[0], c[1]), (c[0] + math.sin(ah) * r * 0.5 * zz, c[1] - math.cos(ah) * r * 0.5 * zz)], (30, 26, 24, 255), 3.0)


def bookshelf(d, cam, x0, x1, z0, z1, ph, rows=4, seed=1):
    wood = (64, 46, 34) if ph == 0 else (112, 76, 48)
    h = 60 * rows + 20
    box(d, cam, x0, x1, 0, h, z0, z1, tint(wood, 0.7))
    rg = np.random.default_rng(seed)
    pal = [(120, 60, 60), (60, 90, 140), (150, 130, 70), (70, 120, 90), (110, 80, 130), (170, 100, 60), (80, 110, 120)]
    for r in range(rows):
        y = 12 + r * 60
        box(d, cam, x0 + 4, x1 - 4, y + 44, y + 49, z0 - 1, z1 - 2, wood)
        xx = x0 + 10
        while xx < x1 - 24:
            bw = rg.uniform(9, 17)
            bh = rg.uniform(30, 44)
            col = pal[int(rg.uniform(0, len(pal)))]
            if rg.uniform() < 0.1:
                xx += bw
                continue
            box(d, cam, xx, xx + bw, y + 49 * 0 + 5, y + 5 + bh, z0 - 2, z1 - 6, tint(col, 0.78 if ph == 0 else 1.0))
            xx += bw + 1.5


def trophy(d, cam, x, y, z, ph):
    col = (150, 130, 70) if ph == 0 else (240, 196, 74)
    c = cam.pt((x, y + 14, z))
    zz = cam.scale_at((x, y, z))
    ell(d, c[0], c[1], 9 * zz, 11 * zz, col + (255,))
    box(d, cam, x - 3, x + 3, y, y + 8, z - 3, z + 3, tint(col, 0.8))
    box(d, cam, x - 9, x + 9, y - 6, y, z - 6, z + 6, tint(col, 0.6))


def globe(d, cam, x, y, z):
    c = cam.pt((x, y + 18, z))
    zz = cam.scale_at((x, y, z))
    ell(d, c[0], c[1], 18 * zz, 18 * zz, (60, 110, 170, 255), (30, 30, 40, 255), 2)
    ell(d, c[0] - 5 * zz, c[1] - 3 * zz, 7 * zz, 5 * zz, (80, 150, 90, 255))
    ell(d, c[0] + 6 * zz, c[1] + 5 * zz, 6 * zz, 4 * zz, (80, 150, 90, 255))
    line(d, [(c[0] - 18 * zz, c[1] + 18 * zz), (c[0] + 18 * zz, c[1] + 18 * zz)], (50, 50, 60, 255), 2)


def rug(d, cam, x0, x1, z0, z1, col):
    poly3(d, cam, [(x0, 0.7, z0), (x1, 0.7, z0), (x1, 0.7, z1), (x0, 0.7, z1)], tint(col, 0.55) + (255,))
    poly3(d, cam, [(x0 + 14, 0.9, z0 + 14), (x1 - 14, 0.9, z0 + 14), (x1 - 14, 0.9, z1 - 14), (x0 + 14, 0.9, z1 - 14)], col + (255,))
    for j in range(1, 6):
        zz = z0 + 14 + j * (z1 - z0 - 28) / 6
        seg3(d, cam, np.array([x0 + 18, 1.0, zz]), np.array([x1 - 18, 1.0, zz]), tint(col, 1.25) + (255,), 2)


def bulb_lamp(st, cam, x, y, z, ph):
    d = ImageDraw.Draw(st)
    seg3(d, cam, np.array([x, 700, z]), np.array([x, y + 30, z]), (20, 20, 26, 255), 3)
    c = cam.pt((x, y + 16, z))
    zz = cam.scale_at((x, y, z))
    poly(d, [(c[0] - 6 * zz, c[1] - 14 * zz), (c[0] + 6 * zz, c[1] - 14 * zz), (c[0] + 26 * zz, c[1] + 10 * zz), (c[0] - 26 * zz, c[1] + 10 * zz)], (40, 34, 40, 255) if ph == 0 else (200, 120, 60, 255))
    gblob(st, cam, (x, y - 4, z), 340 if ph else 220, (255, 196, 120) if ph else (170, 186, 236), 0.5 if ph else 0.22)


def decor_study(st, cam, ph, u):
    """the boy's study: shelves, map, clock, curtains, rug, a backpack, a ball. Cold and bare above, warm and lived-in below."""
    d = ImageDraw.Draw(st)
    wall = (36, 42, 60) if ph == 0 else (86, 62, 46)
    # wainscot, a rail and the baseboard
    wrect(d, cam, -1200, 1200, 0, 130, tint(wall, 0.72), 377)
    wrect(d, cam, -1200, 1200, 126, 134, tint(wall, 1.35), 376.5)
    wrect(d, cam, -1200, 1200, 0, 14, tint(wall, 0.5), 376)
    for xx in np.arange(-1200, 1200, 90):                                   # wallpaper stripes
        wrect(d, cam, xx, xx + 28, 134, 700, tint(wall, 1.08), 377.5, 120)
    # curtains round the window
    cur = (60, 40, 74) if ph == 0 else (150, 70, 56)
    for (a_, b_) in ((300, 352), (648, 700)):
        wrect(d, cam, a_, b_, 100, 520, cur, 374)
        for k_ in range(4):
            seg3(d, cam, np.array([a_ + (k_ + 1) * (b_ - a_) / 5, 100, 373]), np.array([a_ + (k_ + 1) * (b_ - a_) / 5, 520, 373]), tint(cur, 0.7) + (255,), 2)
    seg3(d, cam, np.array([280, 520, 372]), np.array([720, 520, 372]), (40, 34, 30, 255), 5)
    # a sill with a plant
    box(d, cam, 350, 650, 176, 190, 350, 380, tint(wall, 0.6))
    plant(d, cam, 580, 352, 190, 0.8)
    # the bookshelf with a globe, a trophy and a framed photo
    bookshelf(d, cam, -560, -330, 300, 372, ph, 4, 3)
    globe(d, cam, -400, 268, 330)
    trophy(d, cam, -500, 268, 330, ph)
    wframe(d, cam, -300, -230, 200, 270, (130, 150, 170) if ph == 0 else (240, 214, 160), (40, 34, 30) if ph == 0 else (150, 100, 52), 5)
    # a world map
    wframe(d, cam, 40, 220, 250, 380, (70, 96, 120) if ph == 0 else (96, 140, 170), (50, 40, 34))
    rg = np.random.default_rng(8)
    for j in range(7):
        x = rg.uniform(55, 205)
        y = rg.uniform(262, 366)
        c = cam.pt((x, y, 375.5))
        zz = cam.scale_at((x, y, 375))
        ell(d, c[0], c[1], rg.uniform(10, 24) * zz, rg.uniform(7, 14) * zz, ((86, 118, 84) if ph == 0 else (110, 170, 100)) + (255,))
    clock_wall(d, cam, 120, 460, 26, u)
    if ph == 0:
        # crumpled paper, a crooked frame, an unlit lamp: nobody cheers here
        wframe(d, cam, 740, 800, 300, 380, (90, 96, 112), (40, 34, 30))
        for j in range(5):
            c = cam.pt((200 + j * 47, 8, -190 + (j % 3) * 70))
            zz = cam.scale_at((200, 8, -100))
            ell(d, c[0], c[1], 9 * zz, 7 * zz, (190, 190, 200, 255), (110, 110, 120, 255), 1.4)
        wtext(st, cam, 770, 410, "F", 34, (170, 70, 76), 375)
    else:
        # the boy's drawings on a string, star stickers, fairy lights, a model rocket
        seg3(d, cam, np.array([380, 470, 376]), np.array([1000, 440, 376]), (60, 44, 32, 255), 2)
        for j in range(5):
            x0 = 410 + j * 110
            wframe(d, cam, x0, x0 + 70, 370 - j * 4, 430 - j * 4, [(250, 244, 220), (250, 220, 200), (220, 236, 250), (240, 250, 220), (250, 236, 210)][j], (240, 240, 240), 2, 376)
            c = cam.pt((x0 + 35, 400 - j * 4, 375.5))
            zz = cam.scale_at((x0, 400, 375))
            ell(d, c[0], c[1], 12 * zz, 12 * zz, [(230, 90, 80), (80, 140, 210), (240, 190, 70), (90, 170, 110), (180, 100, 190)][j] + (255,))
        for j in range(14):
            c = cam.pt((-200 + j * 95, 560 - 24 * math.sin(j * 0.9), 376))
            zz = cam.scale_at((0, 560, 376))
            ell(d, c[0], c[1], 5 * zz, 5 * zz, [(255, 200, 110), (255, 150, 120), (255, 230, 150)][j % 3] + (255,))
            gblob(st, cam, (-200 + j * 95, 560 - 24 * math.sin(j * 0.9), 376), 70, (255, 200, 120), 0.25)
        box(d, cam, -250, -228, 258, 300, 330, 350, (230, 230, 236))
        poly3(d, cam, [(-250, 300, 340), (-228, 300, 340), (-239, 330, 340)], (220, 60, 60, 255))
    # floor: a rug under the desk, a backpack, a ball
    rug(d, cam, 60, 330, -150, 120, (96, 70, 96) if ph == 0 else (170, 90, 60))
    bag = (50, 56, 80) if ph == 0 else (210, 110, 60)
    box(d, cam, -160, -110, 0, 74, -210, -150, bag)
    box(d, cam, -156, -114, 12, 40, -216, -208, tint(bag, 1.3))
    c = cam.pt((-60, 16, -240))
    zz = cam.scale_at((-60, 0, -240))
    ell(d, c[0], c[1], 17 * zz, 17 * zz, (236, 236, 240, 255), (30, 30, 36, 255), 2)
    bulb_lamp(st, cam, 150, 520, 20, ph)


def decor_flat(st, cam, ph, u):
    """a flat ten years later: a city view, a sofa, shelves, frames. Bare and dim above, lived in and warm below."""
    d = ImageDraw.Draw(st)
    wall = (36, 42, 60) if ph == 0 else (86, 62, 46)
    wrect(d, cam, -1200, 1200, 0, 16, tint(wall, 0.5), 376)
    # a big window onto the city
    wx0, wx1, wy0, wy1 = 300, 760, 120, 520
    ft = u % 4.6
    flash = max(0.0, 1 - abs(ft - 1.0) / 0.12) * 0.6 if ph == 0 else 0.0
    sk = (int(14 + 110 * flash), int(18 + 110 * flash), int(36 + 120 * flash)) if ph == 0 else (90, 56, 80)
    wrect(d, cam, wx0 - 8, wx1 + 8, wy0 - 8, wy1 + 8, (30, 26, 28), 376.6)
    wrect(d, cam, wx0, wx1, wy0, wy1, sk, 376.2)
    if ph == 1:
        wrect(d, cam, wx0, wx1, wy0, wy0 + 120, (216, 120, 80), 376.1)
    rg = np.random.default_rng(12)
    xx = wx0
    while xx < wx1 - 10:
        bw, bh = rg.uniform(30, 64), rg.uniform(70, 250)
        wrect(d, cam, xx, min(wx1, xx + bw), wy0, wy0 + bh, (16, 18, 34) if ph == 0 else (40, 26, 44), 375.9)
        for _ in range(int(bh / 24)):
            wx_, wy_ = xx + rg.uniform(6, bw - 12), wy0 + rg.uniform(8, bh - 14)
            if rg.uniform() < 0.5 and wx_ < wx1 - 6:
                wrect(d, cam, wx_, wx_ + 7, wy_, wy_ + 9, (255, 214, 120), 375.8)
        xx += bw + rg.uniform(2, 8)
    seg3(d, cam, np.array([(wx0 + wx1) / 2, wy0, 375.7]), np.array([(wx0 + wx1) / 2, wy1, 375.7]), (30, 26, 28, 255), 6)
    if ph == 0:
        for _ in range(30):
            x, y = rg.uniform(wx0, wx1), rg.uniform(wy0, wy1)
            seg3(d, cam, np.array([x, y, 375.6]), np.array([x - 4, y - 22, 375.6]), (150, 170, 210, 170), 1.6)
        gblob(st, cam, (530, 320, 330), 520, (120, 140, 210), 0.1 + 0.3 * flash)
    else:
        gblob(st, cam, (530, 320, 340), 520, (255, 150, 90), 0.3)
    # shelves with books and a plant, a floor lamp, a sofa on the far side
    bookshelf(d, cam, -560, -340, 300, 372, ph, 3, 5)
    plant(d, cam, -230, 330, 0, 1.2)
    box(d, cam, -190, -184, 0, 250, 340, 346, (40, 40, 48))
    c = cam.pt((-187, 270, 343))
    zz = cam.scale_at((-187, 270, 343))
    poly(d, [(c[0] - 10 * zz, c[1] - 14 * zz), (c[0] + 10 * zz, c[1] - 14 * zz), (c[0] + 30 * zz, c[1] + 16 * zz), (c[0] - 30 * zz, c[1] + 16 * zz)], ((70, 66, 84) if ph == 0 else (230, 160, 90)) + (255,))
    gblob(st, cam, (-187, 250, 343), 380, (170, 186, 236) if ph == 0 else (255, 196, 120), 0.18 if ph == 0 else 0.5)
    sofa = (50, 56, 76) if ph == 0 else (150, 82, 66)
    box(d, cam, -120, 150, 0, 50, 230, 340, tint(sofa, 0.8))
    box(d, cam, -120, 150, 50, 104, 318, 340, sofa)
    for xx in (-100, 40):
        box(d, cam, xx, xx + 90, 50, 70, 236, 316, tint(sofa, 1.15))
    if ph == 0:
        # frames gone, only pale rectangles; unopened mail and cups; a clock stopped late
        for (a_, b_) in ((-120, -50), (-20, 40)):
            wrect(d, cam, a_, b_, 250, 320, tint(wall, 1.12), 376.8, 160)
        clock_wall(d, cam, 90, 400, 22, 0.0)
        for j in range(4):
            wrect(d, cam, 0 + j * 12, 36 + j * 12, 10, 12, (200, 200, 206), 0, 0)
        box(d, cam, 130, 160, 0, 6, -150, -110, (210, 210, 216))
        box(d, cam, 175, 190, 0, 14, -140, -126, (240, 240, 244))
    else:
        # certificates, a photo of dad and son at the finish line, a calendar, a stack of applications, a mug
        for (a_, b_, c_) in ((-120, -50, (236, 226, 196)), (-20, 40, (236, 226, 196))):
            wframe(d, cam, a_, b_, 250, 320, c_, (120, 80, 44), 5, 376)
        wframe(d, cam, 80, 150, 250, 320, (70, 110, 150), (240, 214, 150), 5, 376)
        wtext(st, cam, 115, 285, "TRY", 22, (250, 250, 255), 375.5)
        clock_wall(d, cam, 190, 420, 22, u * 1.0)
        box(d, cam, 120, 146, 0, 10, -160, -120, (230, 230, 236))
        trophy(d, cam, -300, 262, 330, 1)
    rug(d, cam, -40, 300, -150, 120, (90, 64, 92) if ph == 0 else (176, 98, 62))
    bulb_lamp(st, cam, 150, 540, 20, ph)


def decor_track(st, cam, ph, u):
    """a stadium: stands with a crowd (thin and quiet above, full and cheering below), banners, a scoreboard, lane numbers, cones, hurdles"""
    d = ImageDraw.Draw(st)
    cx = cam.C[0]
    # the grandstand behind the fence
    x0 = int((cx - 2200) // 100) * 100
    rows = 6
    for r in range(rows):
        zr = 480 + r * 60
        yr = 30 + r * 46
        box(d, cam, cx - 2400, cx + 2800, yr - 6, yr, zr, zr + 56, (46, 50, 66) if ph == 0 else (84, 58, 56))
        rg = np.random.default_rng(100 + r)
        dens = 0.28 if ph == 0 else 0.9
        for xx in np.arange(x0, cx + 2800, 44):
            if rg.uniform() > dens:
                continue
            c = cam.pt((xx + rg.uniform(-8, 8), yr + 24, zr + 30))
            zz = cam.scale_at((xx, yr, zr))
            col = [(70, 70, 92), (92, 70, 80), (60, 84, 100), (96, 90, 70)][int(rg.uniform(0, 4))]
            col = tint(col, 0.8 if ph == 0 else 1.25)
            ell(d, c[0], c[1] + 14 * zz, 11 * zz, 15 * zz, col + (255,))
            ell(d, c[0], c[1], 9 * zz, 9 * zz, tint(col, 1.3) + (255,))
            if ph == 1 and rg.uniform() < 0.35:                         # arms up, cheering
                line(d, [(c[0] + 8 * zz, c[1] + 10 * zz), (c[0] + 16 * zz, c[1] - 12 * zz + 4 * math.sin(u * 8 + xx))], col + (255,), 4 * zz)
    # banners along the fence
    banners = [("CITY CUP", (150, 60, 60)), ("RUN", (60, 100, 160)), ("FINISH FAST", (60, 120, 90)), ("GO!", (170, 130, 50))]
    for j, xx in enumerate(np.arange(int((cx - 2000) // 560) * 560, cx + 2800, 560)):
        nm, col = banners[j % 4]
        wrect(d, cam, xx, xx + 300, 92, 150, tint(col, 0.7 if ph == 0 else 1.0), 332)
        wtext(st, cam, xx + 150, 122, nm, 30, (240, 240, 246), 331)
    # a scoreboard on two posts
    sx = FINISH - 700
    for zz_ in (300, 420):
        seg3(d, cam, np.array([sx, 0, zz_]), np.array([sx, 190, zz_]), (60, 64, 84, 255), 8)
    wrect(d, cam, sx - 40, sx + 160, 150, 260, (14, 16, 26), 380)
    wtext(st, cam, sx + 60, 215, "00:" + ("%02d" % int(u * 10 % 60)), 40, (255, 120, 90) if ph == 0 else (255, 220, 120), 379)
    wtext(st, cam, sx + 60, 175, "HOME  0 - 0", 18, (190, 196, 220), 379)
    # lane numbers painted on the track, cones, a water table, hurdles stacked at the side
    for n_, zz_ in ((1, -90), (2, 15), (3, 120)):
        wtext(st, cam, FINISH - 260, 4, str(n_), 34, (230, 230, 236), zz_ - 6) if False else None
        c = cam.pt((FINISH - 280, 1.0, zz_ + 6))
        zz2 = cam.scale_at((FINISH - 280, 0, zz_))
        ImageDraw.Draw(st).text((c[0] * K - 12 * zz2 * K, c[1] * K - 10 * zz2 * K), str(n_), font=font(BOLD, int(clamp(30 * zz2 * K, 6, 200))), fill=(230, 230, 236, 255))
    for xx in (FINISH - 420, FINISH - 120, FINISH + 200):
        c = cam.pt((xx, 18, 210))
        zz2 = cam.scale_at((xx, 0, 210))
        poly(d, [(c[0] - 12 * zz2, c[1] + 18 * zz2), (c[0] + 12 * zz2, c[1] + 18 * zz2), (c[0], c[1] - 20 * zz2)], (240, 120, 50, 255), (30, 24, 20, 255), 1.6)
    box(d, cam, FINISH + 300, FINISH + 440, 0, 52, 240, 300, (120, 84, 56))
    for j in range(3):
        c = cam.pt((FINISH + 320 + j * 40, 64, 270))
        zz2 = cam.scale_at((FINISH + 320, 60, 270))
        ell(d, c[0], c[1], 8 * zz2, 10 * zz2, (230, 240, 250, 255), (60, 70, 90, 255), 1.4)
    for j in range(3):
        xx = FINISH - 900 + j * 36
        seg3(d, cam, np.array([xx, 0, 260]), np.array([xx, 56, 260]), (200, 200, 214, 255), 3)
        seg3(d, cam, np.array([xx + 22, 0, 260]), np.array([xx + 22, 56, 260]), (200, 200, 214, 255), 3)
        seg3(d, cam, np.array([xx, 56, 260]), np.array([xx + 22, 56, 260]), (230, 230, 240, 255), 4)
    # flags on poles over the stands
    for xx in np.arange(int((cx - 2000) // 700) * 700, cx + 2800, 700):
        seg3(d, cam, np.array([xx, 140, 460]), np.array([xx, 360, 460]), (150, 150, 164, 255), 4)
        P_ = [cam.pt((xx + i * 14, 350 - 6 * math.sin(u * 3 + i * 0.7 + xx), 460)) for i in range(5)] + [cam.pt((xx + i * 14, 320 - 4 * math.sin(u * 3 + i * 0.7 + xx), 460)) for i in range(4, -1, -1)]
        poly(d, P_, ((200, 60, 60) if (xx // 700) % 2 else (60, 120, 200)) + (255,))


# ================================================================ 1  HOOK
def s1_draw(st, w, h, u, ph):
    cam = cam_at((60, 125, -60), -0.16, 0.05, 640, w, h, 0.55)
    bg_track(st, cam, w, h, ph, u)
    hd = -math.pi / 2 + 0.25
    dad = loop_s(IDLE, 0.3, 2.5, u + 0.3 * ph, 0, -60, hd, 1.0)
    fig(st, cam, dad, hd, DADS[ph], "neutral", 1.0)
    son = loop_s(IDLE, 0.3, 2.5, u + 0.6 * ph, 150, -60, hd, KS)
    fig(st, cam, son, hd, SONS[ph], "nervous", KS)
    return {}


def panel_pair(fn, s, **g):
    """draw the two panels (top = dad #1, bottom = dad #2) and stack them"""
    ims, exs = [], []
    for ph in (0, 1):
        im, ex = C.panel(HW, HH, s, lambda st, w, h, ph=ph: fn(st, w, h, s, ph), cool=0.35 if ph == 0 else 0.0, warm=0.0 if ph == 0 else 0.45, **g)
        ims.append(im)
        exs.append(ex)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    out.paste(ims[0], (0, 0))
    out.paste(ims[1], (0, HH))
    return out, exs


def tags(im, s, a=1.0):
    for ph in (0, 1):
        y = 40 if ph == 0 else HH + 40
        col = (214, 222, 240) if ph == 0 else (255, 224, 150)

        def fn(d, y=y, ph=ph, col=col):
            d.rounded_rectangle((26, y, 26 + 250, y + 64), 18, fill=(8, 8, 14, 200))
            PW.spaced(d, 26 + 125, y + 12, LBL[ph], font(BOLD, 36), col + (255,), 5)
        C.faded(im, a, fn)
    C.faded(im, a, lambda d: d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,)))


def s1(s):
    im, _ = panel_pair(s1_draw, s)
    tags(im, s, smooth(prog(s, 0.1, 0.4)))
    a1 = smooth(prog(s, 0.2, 0.5))
    a2 = smooth(prog(s, 1.2, 1.5))

    def fn(d):
        d.rounded_rectangle((60, HH - 128, W - 60, HH + 128), 36, fill=(8, 8, 14, 205))
        PW.spaced(d, W / 2, HH - 96, "SAME KIDS. SAME FAILURES.", font(BOLD, 52), (246, 240, 226, 255), 4)
    C.faded(im, a1, fn)
    C.faded(im, a2, lambda d: PW.spaced(d, W / 2, HH + 12, "WATCH WHAT EACH DAD DOES.", font(BOLD, 56), GOLD + (255,), 4))
    if s < 0.3:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.3))))
    return im


# ================================================================ 2  THE BIKE: both boys fall off
def bg_park(st, cam, w, h, ph, u):
    """a street by a park: lamps, houses with lit windows, a bench, trees, a hydrant, a mailbox, a swing set"""
    top, bot = ((8, 12, 28), (44, 58, 98)) if ph == 0 else ((18, 14, 34), (136, 74, 66))
    sky(st, top, bot, stars=(ph == 0))
    d = ImageDraw.Draw(st)
    cx = cam.C[0]
    grass = (22, 44, 40) if ph == 0 else (34, 64, 44)
    road = (58, 60, 72) if ph == 0 else (84, 74, 78)
    poly3(d, cam, [(cx - 6000, 0, -3000), (cx + 6000, 0, -3000), (cx + 6000, 0, 3000), (cx - 6000, 0, 3000)], grass + (255,))
    poly3(d, cam, [(cx - 6000, 0.3, -180), (cx + 6000, 0.3, -180), (cx + 6000, 0.3, 200), (cx - 6000, 0.3, 200)], road + (255,))
    poly3(d, cam, [(cx - 6000, 0.5, 200), (cx + 6000, 0.5, 200), (cx + 6000, 0.5, 260), (cx - 6000, 0.5, 260)], tint(road, 1.5) + (255,))   # the sidewalk
    for xx in np.arange(int((cx - 3000) // 140) * 140, cx + 3600, 140):               # dashed line
        poly3(d, cam, [(xx, 0.7, 8), (xx + 70, 0.7, 8), (xx + 70, 0.7, 16), (xx, 0.7, 16)], (200, 190, 120, 255))
    for xx in np.arange(int((cx - 3000) // 90) * 90, cx + 3600, 90):                  # kerb stones
        seg3(d, cam, np.array([xx, 1.2, 200]), np.array([xx + 86, 1.2, 200]), (128, 130, 146, 255), 3)
    rg = np.random.default_rng(6)
    # houses across the street with lit windows
    for j, xx in enumerate(np.arange(int((cx - 2600) // 420) * 420, cx + 3400, 420)):
        wd, ht = 340, 220 + (j * 53) % 90
        col = [(70, 66, 84), (84, 70, 70), (60, 74, 84)][j % 3] if ph == 0 else [(150, 100, 84), (160, 120, 90), (120, 100, 120)][j % 3]
        box(d, cam, xx, xx + wd, 0, ht, 560, 700, col)
        box(d, cam, xx - 14, xx + wd + 14, ht, ht + 18, 556, 704, tint(col, 0.55))
        poly3(d, cam, [(xx - 14, ht + 18, 556), (xx + wd / 2, ht + 110, 556), (xx + wd + 14, ht + 18, 556)], tint(col, 0.5) + (255,))
        for wx in (xx + 50, xx + 200):
            lit = rg.uniform() < (0.6 if ph == 1 else 0.45)
            wrect(d, cam, wx, wx + 70, 100, 180, (255, 206, 120) if lit else (24, 28, 44), 556)
            if lit:
                gblob(st, cam, (wx + 35, 140, 556), 120, (255, 200, 120), 0.3)
        wrect(d, cam, xx + 150, xx + 190, 0, 96, tint(col, 0.4), 556)
    # a hedge and a picket fence on the near side of the sidewalk
    for xx in np.arange(int((cx - 3000) // 100) * 100, cx + 3600, 100):
        box(d, cam, xx, xx + 90, 0, 40, 300, 340, (24, 60, 44) if ph == 0 else (40, 92, 56))
        seg3(d, cam, np.array([xx + 20, 0, 290]), np.array([xx + 20, 70, 290]), (180, 182, 196, 255), 5)
    # trees, a bench, a hydrant, a mailbox, a swing set, street lamps
    for xx in np.arange(int((cx - 2600) // 700) * 700 + 330, cx + 3400, 700):
        seg3(d, cam, np.array([xx, 0, 430]), np.array([xx, 200, 430]), (36, 28, 24, 255), 14)
        for _ in range(5):
            c = cam.pt((xx + rg.uniform(-60, 60), 260 + rg.uniform(0, 90), 430))
            r = 90 * cam.scale_at((xx, 220, 430))
            ell(d, c[0], c[1], r * rg.uniform(0.7, 1.0), r * rg.uniform(0.8, 1.1), (tint((18, 36, 34), 1.0) if ph == 0 else (30, 74, 44)) + (255,))
    for xx in np.arange(int((cx - 2600) // 900) * 900 + 120, cx + 3400, 900):
        box(d, cam, xx, xx + 120, 30, 38, 262, 290, (110, 80, 56))
        box(d, cam, xx, xx + 120, 38, 70, 286, 292, (110, 80, 56))
    for xx in np.arange(int((cx - 2600) // 1300) * 1300 + 700, cx + 3400, 1300):
        c = cam.pt((xx, 18, 232))
        zz = cam.scale_at((xx, 0, 232))
        ell(d, c[0], c[1], 9 * zz, 20 * zz, (200, 60, 56, 255), (40, 20, 20, 255), 1.5)
        ell(d, c[0], c[1] - 22 * zz, 12 * zz, 8 * zz, (200, 60, 56, 255))
    for xx in np.arange(int((cx - 2600) // 1500) * 1500 + 1100, cx + 3400, 1500):
        box(d, cam, xx, xx + 40, 0, 60, 236, 250, (40, 66, 120))
        box(d, cam, xx - 6, xx + 46, 60, 86, 232, 254, (60, 90, 150))
    for xx in np.arange(int((cx - 2600) // 1600) * 1600 + 400, cx + 3400, 1600):        # swings
        seg3(d, cam, np.array([xx, 0, 380]), np.array([xx + 70, 170, 380]), (150, 150, 170, 255), 5)
        seg3(d, cam, np.array([xx + 140, 0, 380]), np.array([xx + 70, 170, 380]), (150, 150, 170, 255), 5)
        for k_ in (30, 110):
            sw = 6 * math.sin(u * 1.4 + k_)
            seg3(d, cam, np.array([xx + k_, 170, 380]), np.array([xx + k_ + sw, 60, 380]), (110, 110, 130, 255), 2)
            box(d, cam, xx + k_ - 14 + sw, xx + k_ + 14 + sw, 54, 60, 372, 388, (110, 70, 50))
    for xx in np.arange(int((cx - 2600) // 640) * 640 + 60, cx + 3400, 640):
        seg3(d, cam, np.array([xx, 0, 222]), np.array([xx, 340, 222]), (60, 64, 84, 255), 7)
        seg3(d, cam, np.array([xx, 340, 222]), np.array([xx + 50, 340, 222]), (60, 64, 84, 255), 6)
        gblob(st, cam, (xx + 50, 330, 222), 300, (200, 214, 255) if ph == 0 else (255, 206, 140), 0.55)
        gblob(st, cam, (xx + 50, 6, 100), 600, (200, 214, 255) if ph == 0 else (255, 206, 140), 0.16, 0.18)
    if ph == 0:
        rg2 = np.random.default_rng(int(u * 18))
        for _ in range(46):                                   # drizzle, puddles
            x, y, z = cx + rg2.uniform(-900, 900), rg2.uniform(30, 520), rg2.uniform(-300, 300)
            line(d, [cam.pt((x, y, z)), cam.pt((x - 12, y - 40, z))], (170, 190, 230, 110), 1.4)
        for xx in (cx - 300, cx + 200, cx + 700):
            c = cam.pt((xx, 1, -60))
            zz = cam.scale_at((xx, 0, -60))
            ell(d, c[0], c[1], 60 * zz, 12 * zz, (86, 100, 150, 140))
    else:
        for j in range(18):                                    # fireflies
            x, y, z = cx + (j * 191) % 1400 - 500, 40 + (j * 67) % 200 + 20 * math.sin(u * 2 + j), 330 + (j * 41) % 160
            gblob(st, cam, (x, y, z), 50, (255, 240, 150), 0.5)


def kid_fall(v, x, z, k):
    """a boy comes off: the real trip clip, then the dive onto the road"""
    q = P3s(N.TRIP, lerp(0.62, 1.18, clamp(v / 0.55)), x, z, 0.0, k)
    if v >= 0.42:
        dv = P3s(N.DIVE, lerp(3.3, 3.95, clamp((v - 0.5) / 0.45)), x, z, 0.0, k)
        q = N.blend3(q, dv, smooth(clamp((v - 0.42) / 0.16)))
    if v > 0.3:
        q = N.to_floor(q, smooth(clamp((v - 0.3) / 0.3)))
    return q


def hold_seat(p, bike, k, lat_sign=1.0):
    """the dad running behind the bike with both hands on the saddle (arms solved onto the seat, legs and body from the run clip)"""
    S_ = S * k
    A1, A2 = N.SEG["el"] * S_, N.SEG["hl"] * S_
    seat = bike.pt(N.BK["ST"])
    q = dict(p)
    lat = np.array([0.0, 0.0, 1.0])
    for sg, nm in ((-1, "l"), (1, "r")):
        sh = p["neck"] + lat * sg * PK.HALF_SH * k + np.array([0, -4 * k, 0])
        el, hnd = N.ik3(sh, seat + lat * sg * 5 * k, A1, A2, np.array([0.0, -1.0, 0.3 * sg]))
        q["e" + nm], q["h" + nm] = el, hnd
    return q


BIKE_V = 270.0


def s2_draw(st, w, h, u, ph):
    kb = KS * 1.05
    # the boy: wobbles along, comes off at 2.1 s, lies there, gets up, and rides again (dad #2 running behind him)
    T_FALL = 2.1
    if u < T_FALL:
        bx = 300.0 + BIKE_V * u
    elif u < 4.4:
        bx = 300.0 + BIKE_V * T_FALL + 60.0 * (1 - math.exp(-(u - T_FALL) * 3))
    else:
        bx = 300.0 + BIKE_V * T_FALL + 60.0 + 300.0 * (u - 4.4)
    k = smooth(prog(u, 2.0, 3.4))
    cam = cam_at((bx + lerp(150, 120, k), 105, 40), -0.28, 0.05, lerp(700, 760, k), w, h, 0.55)
    bg_park(st, cam, w, h, ph, u)
    ex = {}
    face = -math.pi / 2
    ride_roll = 0.0
    wob = 0.13 * math.sin(u * 7.0) * (1 + 0.8 * smooth(prog(u, 0.6, T_FALL)))
    # --- bike and boy
    if u < T_FALL or u >= 4.2:
        v = BIKE_V if u < T_FALL else 300.0
        dist = bx - 300.0
        bike = N.Bike(kb, bx, 15.0 + 4 * math.sin(u * 3.2), 0.12 * math.sin(u * 3.5) * (1 if u < T_FALL else 0.0), 0.0, wob if u < T_FALL else 0.03 * math.sin(u * 5), 0.0)
        N.draw_bike(st, cam, bike, -dist / (2 * N.Bike.R * kb), -dist / (N.Bike.R * kb), frame_col=(170, 70, 62), rim_col=(176, 170, 160))
        pb = N.rider_pose(bike, KS, -dist / (2 * N.Bike.R * kb), "ride", 0.95)
        bsp, _ = fig(st, cam, pb, bike.hd, SONS[ph], "nervous" if u < T_FALL else "happy", KS, floor_y=None)
        ex["bsp"] = bsp
    else:
        t = u - T_FALL
        roll = 1.45 * smooth(clamp(t / 0.32))
        right = smooth(prog(u, 3.6, 4.2))
        bikex = bx + 30 * smooth(clamp(t / 0.5))
        bike = N.Bike(kb, bikex, 15.0, 0.0, 0.0, roll * (1 - right), 0.0)
        N.draw_bike(st, cam, bike, 0.5, -bikex / (N.Bike.R * kb), frame_col=(170, 70, 62), rim_col=(176, 170, 160))
        if u < 3.0:
            pb = kid_fall(t, bx, 15.0, KS)
            exb = "shocked" if t < 0.9 else "cry"
        else:
            wgt = smooth(prog(u, 3.0, 4.2))
            g = N.to_floor(P3s(N.GETUP, lerp(1.7, 4.6, wgt), bx, 15.0, 0.0, KS), 1.0)
            pb = N.blendp_(kid_fall(0.95, bx, 15.0, KS), g, smooth(clamp((u - 3.0) / 0.2)))
            exb = "sad" if u < 3.8 else "determined"
        bsp, _ = fig(st, cam, pb, 0.0, SONS[ph], exb if u >= 3.0 else exb, KS, floor_y=0.0)
        ex["bsp"] = bsp
    # --- the dad
    dx, dz = 300.0 + BIKE_V * T_FALL + 150.0, 250.0
    if ph == 0:
        if u < 2.5:
            pd = loop_s(IDLE, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "neutral"
        elif u < 4.4:
            pd = loop_s(UPSET, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "angry"
        else:                                           # he turns his back and walks away
            t = u - 4.4
            hd = face + math.pi * smooth(prog(t, 0, 0.5))
            dz = 250.0 + 190.0 * max(0.0, t - 0.4)
            pd = walk_s(dz, dx, dz, hd, 1.0) if t > 0.4 else loop_s(UPSET, 0.3, 2.5, u, dx, dz, hd, 1.0)
            exd = "angry"
    else:
        if u < 2.5:
            pd = loop_s(IDLE, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "neutral"
        elif u < 3.4:                                   # he runs to his son
            tt = smooth((u - 2.5) / 0.9)
            dz = lerp(250.0, 60.0, tt)
            dx = lerp(dx, bx - 110, tt)
            hd = face
            pd = run_s(dz * 3.0 + 0.0 * u + (u - 2.5) * 220, dx, dz, hd, 1.0)
            exd = "neutral"
        elif u < 4.2:                                   # he waits beside him while he gets up
            dz, dx = 60.0, bx - 110
            hd = face
            pd = N.blendp_(loop_s(IDLE, 0.3, 2.5, u, dx, dz, hd, 1.0), P3s(KNEEL, 2.4, dx, dz, hd, 1.0), smooth(prog(u, 3.4, 3.8)) * (1 - smooth(prog(u, 3.9, 4.2))))
            exd = "happy"
        else:                                           # then runs behind the bike, hands on the saddle
            dx = bx - 120
            dz = 15.0
            hd = 0.0
            dist_d = (u - 4.2) * 300.0
            pd = run_s(dist_d, dx, dz, 0.0, 1.0)
            pd = hold_seat(pd, bike, 1.0)
            exd = "happy"
    dsp, _ = fig(st, cam, pd, hd, DADS[ph], exd, 1.0)
    ex["dsp"] = dsp
    return ex


def s2(s):
    im, exs = panel_pair(lambda st, w, h, s_, ph: s2_draw(st, w, h, s_ + DT, ph), s)
    tags(im, s, smooth(prog(s, 0.0, 0.3)))
    a1 = smooth(prog(s, 0.15, 0.45)) * (1 - smooth(prog(s, 2.9, 3.3)))
    a2 = smooth(prog(s, 0.9, 1.2)) * (1 - smooth(prog(s, 2.9, 3.3)))

    def fn(d):
        d.rounded_rectangle((50, HH - 112, W - 50, HH + 112), 34, fill=(8, 8, 14, 190))
        PW.spaced(d, W / 2, HH - 84, "SAME KIDS. SAME FAILURES.", font(BOLD, 52), (246, 240, 226, 255), 4)
    C.faded(im, a1, fn)
    C.faded(im, a2, lambda d: PW.spaced(d, W / 2, HH + 4, "WATCH WHAT EACH DAD DOES.", font(BOLD, 56), GOLD + (255,), 4))
    say_pair(im, exs, s, 0, 3.3, 5.2, "STOP CRYING. IT'S JUST A BIKE.", "dsp", 0, -150, 36)
    say_pair(im, exs, s, 1, 4.5, 6.2, "I'VE GOT YOU.", "dsp", -40, -150, 44)
    return im


def say_pair(im, exs, s, ph, t0, t1, txt, key, dx, dy, size):
    """a speech bubble over one panel only"""
    sub = im.crop((0, ph * HH, W, ph * HH + HH))
    sp = exs[ph][key]
    say_overlay(sub, s, t0, t1, txt, {"head": (sp["head"][0], sp["head"][1])}, dx, dy, size)
    im.paste(sub, (0, ph * HH))


# ================================================================ 3  THE TEST: both get a zero
def chair(d, cam, x, z, col, seat):
    box(d, cam, x - 34, x + 34, seat - 8, seat, z - 32, z + 32, col)
    box(d, cam, x - 38, x - 30, seat - 8, seat + 96, z - 32, z + 32, tint(col, 0.85))
    for lx, lz in ((-28, -26), (28, -26), (-28, 26), (28, 26)):
        box(d, cam, x + lx - 4, x + lx + 4, 0, seat - 8, z + lz - 4, z + lz + 4, tint(col, 0.55))


def desk(d, cam, x0, x1, z0, z1, top, col):
    box(d, cam, x0, x1, top - 10, top, z0, z1, col)
    for lx, lz in ((x0 + 8, z0 + 8), (x1 - 8, z0 + 8), (x0 + 8, z1 - 8), (x1 - 8, z1 - 8)):
        box(d, cam, lx - 5, lx + 5, 0, top - 10, lz - 5, lz + 5, tint(col, 0.7))


DESK3 = 76.0                              # a school desk, for the boys
SZ = -30.0                                # the boy's row


def s3_draw(st, w, h, u, ph):
    cam = cam_at((90, 118, 0), 0.5, 0.2, 800, w, h, 0.55)
    bg_room(st, cam, w, h, ph, u)
    d = ImageDraw.Draw(st)
    wood = (150, 108, 70) if ph == 1 else (96, 92, 104)
    desk(d, cam, 130, 330, -90, 120, DESK3, wood)
    seat_k = 62.0 * KS * 0.9
    chair(d, cam, 40, SZ, (120, 80, 60) if ph == 1 else (84, 88, 104), seat_k)
    ex = {}
    ps = loop_s(SIT, 4.6, 7.4, u, 40, SZ, 0.0, KS)
    if ph == 0:
        # the dad walks in on the far side of the desk, takes the zero and tears it up
        t = smooth(prog(u, 0.2, 1.7))
        dx = lerp(700.0, 300.0, t)
        hd = math.pi
        if u < 1.7:
            pd = walk_s(700.0 - dx, dx, 40, hd, 1.0)
        else:
            pd = loop_s(UPSET, 0.3, 2.5, u, dx, 40, hd, 1.0)
        exd = "angry" if u > 1.7 else "neutral"
        dsp, _ = fig(st, cam, pd, hd, DADS[0], exd, 1.0) if False else (None, None)
        fig(st, cam, ps, 0.0, SONS[0], "sad", KS)
        dsp, _ = fig(st, cam, pd, hd, DADS[0], exd, 1.0)
        ex["dsp"] = dsp
        # the paper: on the desk, then in his hands, then in two halves falling
        c0 = np.array([200.0, DESK3 + 4, SZ + 10])
        if u < 1.8:
            paper(st, cam, c0, 60, 78, 0.0)
        elif u < 2.6:
            k = smooth(prog(u, 1.8, 2.4))
            hand = (pd["hl"] + pd["hr"]) / 2 + np.array([-20, 10, 0])
            paper(st, cam, c0 * (1 - k) + hand * k, 60, 78, 0.0)
        else:
            tt = u - 2.6
            hand = (pd["hl"] + pd["hr"]) / 2 + np.array([-20, 10, 0])
            for sg in (-1, 1):
                pos = hand + np.array([-sg * 30 * tt, -380 * tt * tt + 90 * tt, sg * 70 * tt])
                pos[1] = max(pos[1], 5)
                paper(st, cam, pos, 28, 70, sg * (0.7 + 4.0 * tt) * (1 if pos[1] > 8 else 0.3), label="")
    else:
        # the dad pulls up a chair beside him and they open the book together
        t = smooth(prog(u, 0.2, 1.8))
        sz = 60.0
        chair(d, cam, 40, sz, (120, 80, 60), 46.0)
        if u < 1.8:
            dxw = lerp(-520.0, 40.0, t)
            pd = walk_s(dxw + 520.0, dxw, sz, 0.0, 1.0)
        else:
            sitp = loop_s(SIT, 4.6, 7.4, u, 40, sz, 0.0, 1.0)
            pd = N.blendp_(walk_s(0.5, 40, sz, 0.0, 1.0), sitp, smooth(prog(u, 1.8, 2.4)))
        dsp, _ = fig(st, cam, pd, 0.0, DADS[1], "neutral" if u < 2.8 else "happy", 1.0)       # he is farther from the camera: first
        fig(st, cam, ps, 0.0, SONS[1], "sad" if u < 2.8 else "happy", KS)
        ex["dsp"] = dsp
        op = smooth(prog(u, 2.6, 3.4))
        bx, bz = 225.0, 10.0
        box(d, cam, bx - 36, bx + 36, DESK3, DESK3 + 8 - 5 * op, bz - 50, bz + 50, (60, 90, 150))
        if op > 0.05:
            for sgn in (-1, 1):
                pts = [cam.pt((bx - 34, DESK3 + 9, bz + sgn * 2)), cam.pt((bx + 34, DESK3 + 9, bz + sgn * 2)), cam.pt((bx + 34, DESK3 + 9 + 18 * (1 - op), bz + sgn * 48 * op)), cam.pt((bx - 34, DESK3 + 9 + 18 * (1 - op), bz + sgn * 48 * op))]
                poly(d, pts, (250, 248, 240, 255), (140, 136, 130, 255), 1.4)
                for jj in range(1, 5):
                    xx = bx - 34 + jj * 14
                    line(d, [cam.pt((xx, DESK3 + 9.5, bz + sgn * 8)), cam.pt((xx, DESK3 + 9.5, bz + sgn * 40 * op))], (170, 170, 190, 255), 1.2)
        if u < 2.6:
            paper(st, cam, np.array([200.0, DESK3 + 4, SZ + 10]), 60, 78, 0.0)
    return ex


def s3(s):
    im, exs = panel_pair(s3_draw, s)
    tags(im, s)
    say_pair(im, exs, s, 0, 1.9, 4.2, "ZERO AGAIN? YOU'RE USELESS.", "dsp", 0, -130, 36)
    say_pair(im, exs, s, 1, 2.4, 4.8, "LET'S LEARN IT TOGETHER.", "dsp", 0, -130, 36)
    if s < 0.25:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.25))))
    return im


# ================================================================ 4  TEN YEARS LATER: one hides, one tries
DESK4 = 108.0


def seated_typing(t, x, z, k=1.0):
    """a seated writer: the legs of the real sit clip with the upper body of the real typing clip, lowered onto the seat"""
    base = loop_s(SIT, 4.6, 7.4, t, x, z, 0.0, k)
    up = loop_s(TYPE, 1.0, 4.0, t, x, z, 0.0, k)
    drop = float(up["hip"][1] - base["hip"][1])
    p = dict(base)
    for key in ("neck", "head", "el", "hl", "er", "hr"):
        p[key] = up[key] - np.array([0.0, drop, 0.0])
    return p


def letter(st, cam, c3, big=True):
    paper(st, cam, c3, 62, 80, 0.1, label="NO", col=(214, 40, 48), sub="REJECTED")


def s4_draw(st, w, h, u, ph):
    ex = {}
    sx, sz = 0.0, 0.0
    if ph == 0:
        cam = cam_at((40, 150, 0), 0.38, 0.1, 800, w, h, 0.55)
        bg_room(st, cam, w, h, ph, u, "flat")
        hd = -math.pi / 2 + 0.55                     # three-quarters toward the camera
        fwd = np.array([math.cos(hd), 0.0, math.sin(hd)])
        hide = smooth(prog(u, 2.4, 3.4))
        p = loop_s(IDLE, 0.3, 2.5, u, sx, sz, hd, 1.0)
        if hide > 0.01:                              # his hands go behind his back with the letter
            p = dict(p)
            lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
            back = p["hip"] - fwd * 26 + np.array([0, -4, 0])
            for s_, sg in (("l", -1), ("r", 1)):
                hn = back + lat * sg * 14
                el = (p["neck"] * 0.35 + hn * 0.65) - fwd * 8 + lat * sg * 8
                p["h" + s_] = p["h" + s_] * (1 - hide) + hn * hide
                p["e" + s_] = p["e" + s_] * (1 - hide) + el * hide
        front = np.array([sx, 118.0, sz]) + fwd * 40
        behind = np.array([sx, 92.0, sz]) - fwd * 46
        c3 = front * (1 - hide) + behind * hide
        if hide < 0.55:
            fig(st, cam, p, hd, MEN[0], "sad", 1.0)
            letter(st, cam, c3)
        else:
            letter(st, cam, c3)                       # behind him: the body covers it
            fig(st, cam, p, hd, MEN[0], "sad", 1.0)
        ex["sp"] = {"head": cam.pt(p["head"])}
    else:
        cam = cam_at((90, 150, 0), -0.95, 0.12, 900, w, h, 0.55)       # across the laptop, so we see his face lit by the screen
        bg_room(st, cam, w, h, ph, u, "flat")
        d = ImageDraw.Draw(st)
        sit_k = smooth(prog(u, 2.6, 3.5))
        wood = (110, 78, 52)
        # he reads it, puts it down, sits and writes a new application
        sit_hd = 0.0
        stand_hd = -math.pi / 2 + 0.55 * 0 + 0.0
        desk(d, cam, 90, 300, -70, 90, DESK4, wood)
        chair(d, cam, 20, sz, (90, 62, 44), 46.0)
        box(d, cam, 120, 200, DESK4, DESK4 + 4, -42, 42, (150, 154, 168))
        scr = [cam.pt((200, DESK4 + 4, -42)), cam.pt((200, DESK4 + 4, 42)), cam.pt((214, DESK4 + 84, 42)), cam.pt((214, DESK4 + 84, -42))]
        poly(d, scr, (14, 18, 28, 255), (130, 134, 150, 255), 2)
        stand = loop_s(IDLE, 0.3, 2.5, u, sx, sz, 0.0, 1.0)
        sitp = seated_typing(u, 20, sz)
        p = N.blendp_(stand, sitp, sit_k)
        gblob(st, cam, (190, DESK4 + 40, 0), 320, (170, 220, 255), 0.55 * sit_k)         # the screen lights his face
        fig(st, cam, p, 0.0, MEN[1], "sad" if u < 3.4 else "determined", 1.0)
        # the application, floating above the laptop: a card whose lines fill in
        if sit_k > 0.3:
            card = np.array([175.0, DESK4 + 150.0, 0.0])
            P_ = quad(cam, card, 120, 86, 0.0)
            poly(d, P_, (232, 240, 252, int(255 * sit_k)), (110, 130, 170, 255), 1.6)
            cc = cam.pt(card)
            zc = cam.scale_at(card)
            f_ = font(BOLD, int(clamp(11 * zc * K, 6, 90)))
            tw = f_.getlength("NEW APPLICATION")
            ImageDraw.Draw(st).text((cc[0] * K - tw / 2, (cc[1] - 34 * zc) * K), "NEW APPLICATION", font=f_, fill=(30, 50, 90, 255))
            nl = int(prog(u, 3.6, 9.0) * 8)
            for j in range(nl):
                yy = -18 + j * 7
                line(d, [(cc[0] - 46 * zc, cc[1] + yy * zc), (cc[0] - 46 * zc + (60 + (j * 23) % 30) * zc, cc[1] + yy * zc)], (90, 110, 160, 255), 1.8)
        if u < 2.6:
            letter(st, cam, np.array([sx + 40, 120.0, sz + 4]))
        else:
            kk = smooth(prog(u, 2.6, 3.3))
            letter(st, cam, np.array([sx + 40, 120.0, sz + 4]) * (1 - kk) + np.array([250.0, DESK4 + 6, 60.0]) * kk)
        ex["sp"] = {"head": cam.pt(p["head"])}
    return ex


def s4(s):
    im, exs = panel_pair(s4_draw, s)
    tags(im, s)
    say_pair(im, exs, s, 0, 3.0, 5.6, "NOBODY CAN SEE THIS.", "sp", 0, -120, 36)
    say_pair(im, exs, s, 1, 3.8, 6.4, "OK. ONE MORE TRY.", "sp", 0, -120, 36)
    a = smooth(prog(s, 1.6, 2.0))
    C.counter(im, W - 180, 120, "ATTEMPTS", "0", a, (214, 222, 240))
    n = 1 + int(prog(s, 4.0, 8.5) * 5)
    C.counter(im, W - 180, HH + 120, "ATTEMPTS", str(n) if s > 3.6 else "1", a, GOLD)
    ca = smooth(prog(s, 0.0, 0.25)) * (1 - smooth(prog(s, 1.0, 1.4)))
    if ca > 0.01:
        C.overlay(im, (6, 6, 12, int(235 * ca)))
        C.faded(im, ca, lambda d: PW.spaced(d, W / 2, HH - 46, "10 YEARS LATER", font(BOLD, 86), (246, 240, 226, 255), 8))
    if s < 0.15:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.15))))
    return im


# ================================================================ timeline, sound, render
SCENES = [(s2, S2D), (s3, S3D), (s4, S4D)]


def frame_im(t):
    for i, ((f, dur), t0) in enumerate(zip(SCENES, SCENES_T)):
        if t < t0 + dur or i == len(SCENES) - 1:
            im = f(t - t0)
            break
    # the ending lines over the last seconds
    if t > T_END_TXT:
        a = smooth(prog(t, T_END_TXT, T_END_TXT + 0.5))
        C.overlay(im, (6, 6, 12, int(150 * a)))
        a1 = a
        a2 = smooth(prog(t, T_END_TXT + 0.9, T_END_TXT + 1.4))
        C.faded(im, a1, lambda d: PW.spaced(d, W / 2, H / 2 - 150, "ONE SON LEARNED TO HIDE.", font(BOLD, 60), (214, 222, 240, 255), 5))
        C.faded(im, a2, lambda d: PW.spaced(d, W / 2, H / 2 - 40, "ONE LEARNED TO TRY.", font(BOLD, 70), GOLD + (255,), 5))
    if t > VDUR - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(t, VDUR - 0.5, VDUR)))))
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
    T = SCENES_T
    put(out, track("Sad Trio.mp3", 0.0, T[2] + 0.5), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Eternal Hope.mp3", 20.0, VDUR - T[2] + 0.4), T[2] - 0.2, 0.9, fin=0.8, fout=1.6)
    # the race: running feet, a finish
    for k in range(10):
        burst(T[0] + 0.1 + 0.33 * k, 0.07, 200, 1500, 0.22, 20 + k)
    burst(T[0] + 2.1, 0.4, 40, 900, 0.9, 41)
    # the paper tearing (top dad), the page turning (bottom dad)
    burst(T[1] + 2.6, 0.35, 1500, 9000, 0.9, 52)
    burst(T[1] + 3.0, 0.3, 2000, 8000, 0.3, 53)
    # typing
    for k in range(40):
        burst(T[2] + 3.4 + 0.11 * k, 0.03, 1800, 7000, 0.18, 70 + k % 11)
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
    print('Credit: Music: "Sad Trio", "Eternal Hope" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
