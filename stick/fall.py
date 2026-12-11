#!/usr/bin/env python3
"""SAME FALL, TWO CHOICES - a boxer is knocked down (3D ring, the count 1.. 2.. 3..), then the screen splits.
TOP  "HE STAYED DOWN.": the count reaches 10 - OUT. Years on a couch in a dark room, the mess grows.
BOTTOM "HE GOT UP.": up at 9. Heavy bag, runs at dawn, knocked down in sparring - up again, the big fight, the belt.
Last 2 s: YEAR 10. Top: on the couch he watches the fight on TV - the champion is the other him.
SAME FALL. / ONLY ONE GOT UP.

Motion (all CMU): boxing 13_17 (guard 0.5-1.7, combo 0.5-4.0, power 17.0-17.6), knocked back 90_18, fall on face 90_16,
get up 140_01, sit 13_04, sad walk 79_71, run 09_01, joy 79_69.

    python3 stick/fall.py --stills [t ...]   -> stick/fall/stills.png   (t = video seconds)
    python3 stick/fall.py stick/same-fall.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import race as R  # noqa
import hq  # noqa
import brand  # noqa
import plank as PK  # noqa
from biz import figure3, box, pool, beam, sky, ground, tiles, label_board, P3, run3, loop3, blendp, WHITE, GREY  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "fall"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "Same Fall, Two Choices: Stay Down or Get Up? 🥊 #shorts"

BOX = "013/13_17"
KOF, DIVE, GETUP, SIT, SAD, JOY = "090/90_18", "090/90_16", "140/140_01", "013/13_04", "079/79_71", "079/79_69"
RED_G, BLK_G = (210, 40, 40), (40, 40, 46)
RED = (235, 70, 60)
RING_Y = 60.0

T_SPLIT = 3.2
END_T = 21.2
STORY_END = 23.2
B_SCENES = [("ring_up", 3.2, 6.4), ("gym", 6.4, 10.0), ("run", 10.0, 13.2), ("spar", 13.2, 16.4), ("fight", 16.4, 19.6), ("champ", 19.6, 23.2)]
A_SCENES = [("ring_down", 3.2, 6.4), ("couch", 6.4, 23.2)]
YEARS = [(3.2, 1), (6.4, 1), (10.0, 3), (13.2, 5), (16.4, 7), (19.6, 10), (99, 10)]


def year_at(s):
    ks = np.array(YEARS, float)
    return int(round(float(np.interp(s, ks[:, 0], ks[:, 1]))))


def which(scenes, s):
    for nm, a, b in scenes:
        if s < b:
            return nm, s - a
    nm, a, b = scenes[-1]
    return nm, s - a


def up(p, y=RING_Y):
    return shift3(p, 0, y, 0)


def gloves(st, cam, q, col):
    d = ImageDraw.Draw(st)
    for h in ("hl", "hr"):
        PK.sphere(d, cam.pt(q[h]), 16 * S * cam.scale_at(q[h]), col, (24, 24, 30), [], eye=False)


def boxer(st, cam, p, hd, base, gcol, expr, label=None, belt=False):
    sp, q = figure3(st, cam, p, hd, base, None, expr, label)
    if belt:
        d = ImageDraw.Draw(st)
        a = cam.pt(q["hip"] + np.array([0, 18, 0]))
        z = cam.scale_at(q["hip"])
        rrect(d, (a[0] - 34 * z, a[1] - 10 * z, a[0] + 34 * z, a[1] + 10 * z), 6 * z, GOLD + (255,), outline=(120, 90, 20, 255), w=2)
        ell(d, a[0], a[1], 13 * z, 13 * z, (255, 230, 140, 255))
    if gcol:
        gloves(st, cam, q, gcol)
    return sp, q


# ---------------------------------------------------------------- the ring + arena
_rc = np.random.default_rng(7)
CROWD = [(r * math.cos(a), 30 + (r - 900) * 0.5, r * math.sin(a), _rc.uniform(0.4, 0.9)) for r in (950, 1080, 1210, 1340) for a in np.linspace(0, 2 * math.pi, 46, endpoint=False)]


def arena(st, cam, s, lit=1.0, cheer=0.0, gold=0.0):
    sky(st, (6, 6, 10), (14, 14, 22), stars=False)
    d = ImageDraw.Draw(st)
    ground(d, cam, (18, 18, 24))
    heads = sorted(CROWD, key=lambda c: -cam.depth((c[0], c[1], c[2])))
    for x, y, z, k in heads:
        if cam.depth((x, y, z)) < 200:
            continue
        hop = 12 * abs(math.sin(s * 9 + x)) * cheer
        a = cam.pt((x, y + 60 + hop, z))
        r = 24 * cam.scale_at((x, y, z))
        g = int(40 + 50 * k * lit)
        d.pieslice(((a[0] - r * 1.3) * K, (a[1] + r * 0.6) * K, (a[0] + r * 1.3) * K, (a[1] + r * 2.8) * K), 180, 360, fill=(g, g, g + 6, 255))
        ell(d, a[0], a[1], r, r, (g + 10, g + 10, g + 14, 255))
        if k > 0.86 and cheer > 0 and int(s * 6 + x) % 3 == 0:
            ell(d, a[0], a[1] - 6, 3, 3, (255, 250, 230, 255))       # phone flashes
    # the ring
    box(d, cam, -460, 460, 0, RING_Y, -460, 460, (36, 40, 70))
    poly(d, [cam.pt((-430, RING_Y + 1, -430)), cam.pt((430, RING_Y + 1, -430)), cam.pt((430, RING_Y + 1, 430)), cam.pt((-430, RING_Y + 1, 430))], (170, 170, 180, 255))
    col = tuple(int(lerp(a, b, gold)) for a, b in zip((240, 240, 250), (255, 210, 120)))
    pool(st, cam, 0, 0, 520, col, 0.28 * lit)
    beam(st, cam, (0, 2600, 0), 0, 0, 460, col, 0.08 * lit)
    d = ImageDraw.Draw(st)
    for cx, cz in ((-440, -440), (440, -440), (440, 440), (-440, 440)):
        line(d, [cam.pt((cx, RING_Y, cz)), cam.pt((cx, RING_Y + 260, cz))], (200, 200, 210, 255), 9 * cam.scale_at((cx, 0, cz)))
    corners = [(-440, -440), (440, -440), (440, 440), (-440, 440)]
    for h, rc in ((120, (200, 40, 40)), (190, (240, 240, 245)), (250, (40, 70, 200))):
        for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
            line(d, [cam.pt((ax, RING_Y + h, az)), cam.pt((bx, RING_Y + h, bz))], rc + (255,), 4 * cam.scale_at((ax, 0, az)))


def count_text(im, s, t0, n0, n1, step, y, out_at=None):
    """the referee's count, big in the middle"""
    if s < t0:
        return
    k = int((s - t0) / step)
    n = n0 + k
    if out_at is not None and s >= out_at:
        txt, col = "OUT", RED
        pop = 1 + 0.3 * max(0.0, 1 - (s - out_at) / 0.25)
    else:
        if n > n1:
            return
        txt, col = str(n), (255, 255, 255)
        pop = 1 + 0.35 * max(0.0, 1 - ((s - t0) % step) / 0.2)
    d = ImageDraw.Draw(im)
    PW.spaced(d, W / 2, y - 80 * pop, txt, font(BOLD, int(170 * pop)), col + (255,), 4)


# ---------------------------------------------------------------- shared moves
H_HD, O_HD = 0.0, math.pi            # hero faces +x, opponent faces -x
GUARD = (0.5, 1.7)


def guard3(t, x, z, hd):
    return loop3(BOX, GUARD[0], GUARD[1], t, x, z, hd)


def knockdown(u, x, z, hd):
    """hit at u = 0: the head snaps back, then he drops on his face"""
    a = P3(KOF, lerp(0.7, 1.0, clamp(u / 0.3)), x, z, hd)
    if u < 0.25:
        return a
    v = clamp((u - 0.25) / 0.5)
    b = to_floor(P3(DIVE, lerp(3.45, 3.95, v), x, z, hd), smooth(v))
    return blendp(a, b, smooth(clamp((u - 0.25) / 0.15)))


def lying(x, z, hd):
    return to_floor(P3(DIVE, 3.95, x, z, hd), 1.0)


def getting_up(v, x, z, hd):
    return P3(GETUP, lerp(1.7, 4.6, smooth(v)), x, z, hd)


# ---------------------------------------------------------------- scenes
T_HIT = 1.05


def ring_cam(s, orbit=0.0):
    return PCam((0, RING_Y + 130, 0), 0.5 + orbit, 0.22, 1050, 1500, W, H, 0.55)


def intro(st, s, mode="intro"):
    """the knockdown; mode intro (0-3.2), down (stays), up (gets up) - for s > 3.2"""
    cam = PCam((0, RING_Y + 120, 0), 0.6 - 0.12 * min(s, 6.4), 0.2, lerp(1000, 900, clamp(s / 3)), 1500, W, H, 0.55)
    arena(st, cam, s, cheer=0.4 if s < T_HIT else (1.0 if mode == "down" and s > 5.6 else 0.6))
    hx, ox = -110.0, 120.0
    # opponent
    if s < 0.55:
        po = guard3(s, ox, 0, O_HD)
    elif s < 1.2:
        v = clamp((s - 0.55) / 0.65)
        po = P3(BOX, lerp(17.0, 17.7, v), ox, 0, O_HD)
    elif mode == "down" and s > 5.6:
        po = P3(JOY, 0.9 + (s - 5.6) % 1.6, ox + 60, 0, O_HD)
    else:
        po = blendp(P3(BOX, 17.7, ox, 0, O_HD), guard3(s, ox + 60, 0, O_HD), smooth(prog(s, 1.2, 1.6)))
    # hero
    hd_fall = H_HD + math.pi
    if s < T_HIT:
        ph = guard3(s + 0.3, hx, 0, H_HD)
        e = "determined"
    elif s < T_HIT + 0.8:
        ph = knockdown(s - T_HIT, hx, 0, hd_fall)
        e = "shocked"
    elif mode == "up" and s >= 4.3:
        v = clamp((s - 4.3) / 1.1)
        ph = getting_up(v, hx, 0, hd_fall)
        if s > 5.4:
            ph = blendp(getting_up(1, hx, 0, hd_fall), guard3(s, hx, 0, H_HD), smooth(prog(s, 5.4, 5.8)))
        e = "determined"
    else:
        ph = lying(hx, 0, hd_fall)
        e = "cry" if mode == "down" else "tired"
    hd_draw = H_HD if (s < T_HIT or (mode == "up" and s > 5.6)) else hd_fall
    people = [(cam.depth(po["hip"]), "o", up(po)), (cam.depth(ph["hip"]), "h", up(ph))]
    for _, who, p in sorted(people, key=lambda q: -q[0]):
        if who == "o":
            boxer(st, cam, p, O_HD, GREY, BLK_G, "angry" if mode != "down" or s < 5.6 else "happy")
        else:
            boxer(st, cam, p, hd_draw, WHITE, RED_G, e)
    if T_HIT <= s < T_HIT + 0.35:     # impact flash
        u = (s - T_HIT) / 0.35
        d = ImageDraw.Draw(st)
        c = cam.pt((hx + 30, RING_Y + 250, 0))
        r = (40 + 220 * u)
        d.ellipse(((c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K), outline=(255, 255, 255, int(255 * (1 - u))), width=int(10 * K))


def gym(st, u, s):
    cam = PCam((60, 200, 0), 0.35 + 0.05 * u, 0.12, 820, 1500, W, H, 0.55)
    sky(st, (10, 10, 14), (24, 24, 30), stars=False)
    d = ImageDraw.Draw(st)
    ground(d, cam, (40, 38, 36))
    tiles(d, cam, (52, 50, 46), -1200, 1400, -700, 900, 200)
    box(d, cam, -1500, 1800, 0, 1300, 700, 760, (44, 42, 40), top=False)
    for x in (-700, -300, 700):     # dumbbell racks on the back wall
        box(d, cam, x - 120, x + 120, 0, 90, 600, 690, (70, 70, 76))
    pool(st, cam, 120, 0, 420, (255, 214, 150), 0.32)
    beam(st, cam, (180, 1300, 100), 120, 0, 380, (255, 220, 160), 0.08)
    d = ImageDraw.Draw(st)
    # the heavy bag (swings on the hits)
    sw = 0.0
    for t in np.arange(0.35, 3.6, 0.55):
        if u > t:
            sw += 0.14 * math.exp(-(u - t) * 3) * math.sin((u - t) * 9)
    bx, by = 160 + 60 * sw, 90
    top = (bx - 30 * sw, 640, 0)
    line(d, [cam.pt((bx, 640, 0)), cam.pt((bx + 40 * sw, 470, 0))], (150, 150, 150, 255), 3)
    PK.capsule(d, cam.pt((bx + 40 * sw, 450, 0)), cam.pt((bx + 70 * sw, 160, 0)), 62 * cam.scale_at((bx, 300, 0)), (150, 40, 40), (30, 10, 10))
    p = loop3(BOX, 0.5, 4.0, u * 1.2, -40, 0, H_HD)
    boxer(st, cam, p, H_HD, WHITE, RED_G, "determined")
    return "TRAIN."


def run_scene(st, u, s):
    dawn = smooth(clamp(u / 3.2))
    hx = 640 * u
    cam = PCam((hx - 10, 180, 0), -0.25, 0.08, 820, 1500, W, H, 0.56)
    top = tuple(int(lerp(a, b, dawn)) for a, b in zip((8, 10, 24), (40, 36, 90)))
    bot = tuple(int(lerp(a, b, dawn)) for a, b in zip((26, 30, 56), (255, 160, 90)))
    sky(st, top, bot, stars=dawn < 0.5)
    d = ImageDraw.Draw(st)
    sx, sy = cam.pt((hx + 4000, lerp(-500, 1200, dawn), 9000))
    ell(d, sx, sy, 80, 80, (255, 236, 190, int(255 * dawn)))
    import biz as BZ
    BZ.skyline(d, cam, 3000, 31, tuple(int(lerp(a, b, dawn)) for a, b in zip((24, 26, 46), (70, 46, 76))), 0.3 * (1 - dawn), x0=hx - 4000, x1=hx + 5000)
    ground(d, cam, tuple(int(lerp(a, b, dawn)) for a, b in zip((30, 30, 38), (70, 52, 60))), hx - 4000, hx + 5000)
    for zz in (-200, 200):
        line(d, [cam.pt((hx - 3000, 0, zz)), cam.pt((hx + 4000, 0, zz))], (200, 170, 150, 255), 3)
    pool(st, cam, hx, 0, 400, (255, 214, 150), 0.25 + 0.2 * dawn)
    p = run3(hx, hx, 0, 0.0)
    figure3(st, cam, p, 0.0, WHITE, None, "determined")
    return "RUN."


def spar(st, u, s):
    """knocked down again - and up again, fast"""
    cam = PCam((0, RING_Y + 120, 0), -0.4 + 0.08 * u, 0.2, 900, 1500, W, H, 0.55)
    arena(st, cam, s, lit=0.6)
    hx, ox = -110.0, 120.0
    th = 0.75
    if u < 0.45:
        po = guard3(u, ox, 0, O_HD)
    elif u < 1.1:
        po = P3(BOX, lerp(17.0, 17.7, clamp((u - 0.45) / 0.65)), ox, 0, O_HD)
    else:
        po = blendp(P3(BOX, 17.7, ox, 0, O_HD), guard3(u, ox + 60, 0, O_HD), smooth(prog(u, 1.1, 1.5)))
    hd_fall = H_HD + math.pi
    if u < th:
        ph, hd, e = guard3(u + 0.2, hx, 0, H_HD), H_HD, "determined"
    elif u < th + 0.8:
        ph, hd, e = knockdown(u - th, hx, 0, hd_fall), hd_fall, "shocked"
    elif u < 2.0:
        ph, hd, e = lying(hx, 0, hd_fall), hd_fall, "tired"
    elif u < 2.8:
        ph, hd, e = getting_up((u - 2.0) / 0.8, hx, 0, hd_fall), hd_fall, "determined"
    else:
        ph, hd, e = blendp(getting_up(1, hx, 0, hd_fall), guard3(u, hx, 0, H_HD), smooth(prog(u, 2.8, 3.1))), H_HD, "angry"
    people = [(cam.depth(po["hip"]), "o", up(po)), (cam.depth(ph["hip"]), "h", up(ph))]
    for _, who, p in sorted(people, key=lambda q: -q[0]):
        if who == "o":
            boxer(st, cam, p, O_HD, GREY, BLK_G, "angry")
        else:
            boxer(st, cam, p, hd, WHITE, RED_G, e)
    return "DOWN AGAIN." if u < 2.0 else "UP AGAIN."


def fight(st, u, s):
    """the big night: his power punch, the other one goes down"""
    cam = PCam((0, RING_Y + 120, 0), 0.9 - 0.15 * u, 0.18, 950, 1500, W, H, 0.55)
    arena(st, cam, s, lit=1.2, cheer=1.0)
    hx, ox = -110.0, 120.0
    th = 1.6
    if u < th - 0.55:
        ph = guard3(u, hx, 0, H_HD)
    elif u < th + 0.2:
        ph = P3(BOX, lerp(17.0, 17.7, clamp((u - th + 0.55) / 0.75)), hx, 0, H_HD)
    else:
        ph = blendp(P3(BOX, 17.7, hx, 0, H_HD), guard3(u, hx + 40, 0, H_HD), smooth(prog(u, th + 0.2, th + 0.6)))
    if u < th:
        po, ohd = guard3(u + 0.4, ox, 0, O_HD), O_HD
    elif u < th + 0.8:
        po, ohd = knockdown(u - th, ox, 0, O_HD + math.pi), O_HD + math.pi
    else:
        po, ohd = lying(ox, 0, O_HD + math.pi), O_HD + math.pi
    people = [(cam.depth(po["hip"]), "o", up(po)), (cam.depth(ph["hip"]), "h", up(ph))]
    for _, who, p in sorted(people, key=lambda q: -q[0]):
        if who == "o":
            boxer(st, cam, p, ohd, GREY, BLK_G, "shocked" if u > th else "angry")
        else:
            boxer(st, cam, p, H_HD, WHITE, RED_G, "angry")
    if th <= u < th + 0.35:
        v = (u - th) / 0.35
        d = ImageDraw.Draw(st)
        c = cam.pt((ox - 30, RING_Y + 250, 0))
        r = 40 + 260 * v
        d.ellipse(((c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K), outline=(255, 230, 150, int(255 * (1 - v))), width=int(10 * K))
    return "THE BIG NIGHT."


def champ(st, u, s, small=False):
    cam = PCam((0, RING_Y + 160, 0), -0.25 + 0.06 * u, -0.02, 700, 1500, W, H, 0.56)
    arena(st, cam, s, lit=1.3, cheer=1.0, gold=1.0)
    p = up(P3(JOY, 0.9 + u % 1.6, 0, 0, -math.pi / 2))
    boxer(st, cam, p, -math.pi / 2, WHITE, RED_G, "happy", belt=True)
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 20) % 50)
    for j in range(140):      # confetti
        x = rng.uniform(0, W)
        y = (rng.uniform(-400, H) + (u * rng.uniform(300, 600))) % (H + 200) - 100
        rrect(d, (x, y, x + 12, y + 6), 1, [GOLD, (255, 255, 255), RED][j % 3] + (255,))
    return "CHAMPION."


# ---------------------------------------------------------------- path 1: the couch
COUCH_X = -100.0


def couch(st, u, s, feed=None):
    reveal = s >= 19.6
    dim = smooth(clamp(u / 13.0))
    if not reveal:
        cam = PCam((COUCH_X + 40, 170, -200), math.pi - 0.75 + 0.04 * u, 0.14, 800 - 10 * u, 1500, W, H, 0.55)
    else:
        v = smooth(clamp((s - 19.6) / 1.6))
        cam = PCam((lerp(COUCH_X, 300, v), lerp(220, 330, v), lerp(-100, 120, v)), 0.45, 0.12, lerp(900, 1250, v), 1500, W, H, 0.5)
    sky(st, (8, 8, 12), (18, 16, 20), stars=False)
    d = ImageDraw.Draw(st)
    ground(d, cam, (int(lerp(46, 26, dim)), int(lerp(40, 24, dim)), int(lerp(38, 26, dim))))
    box(d, cam, -1400, 1600, 0, 1200, -700, -660, (int(lerp(60, 30, dim)), int(lerp(54, 28, dim)), int(lerp(50, 30, dim))), top=False)    # back wall (behind the couch)
    # the lamp (dims with the years) + the TV glow
    lampk = 1 - 0.8 * dim
    pool(st, cam, COUCH_X - 300, -300, 380, (255, 210, 140), 0.3 * lampk)
    tvk = 0.25 + (0.5 if reveal else 0.0)
    pool(st, cam, 400, 200, 500, (140, 170, 255), tvk * 0.6)
    d = ImageDraw.Draw(st)
    line(d, [cam.pt((COUCH_X - 300, 0, -420)), cam.pt((COUCH_X - 300, 420, -420))], (80, 70, 60, 255), 6)
    poly(d, [cam.pt((COUCH_X - 360, 420, -420)), cam.pt((COUCH_X - 240, 420, -420)), cam.pt((COUCH_X - 270, 500, -420)), cam.pt((COUCH_X - 330, 500, -420))],
         (int(255 * (0.4 + 0.6 * lampk)), int(220 * (0.4 + 0.6 * lampk)), int(150 * (0.4 + 0.6 * lampk)), 255))
    # the couch (he faces the TV)
    p = P3(SIT, 4.6 + (u * 0.5) % 2.8, COUCH_X, -220, math.pi / 2 - 0.5)
    seat = min(P3(SIT, t, COUCH_X, -220, 0.0)["hip"][1] for t in (4.6, 5.6, 6.6)) - 12
    box(d, cam, COUCH_X - 260, COUCH_X + 260, 0, seat, -330, -110, (70, 60, 80))
    box(d, cam, COUCH_X - 260, COUCH_X + 260, seat, seat + 190, -360, -290, (60, 52, 70))
    # the mess grows with the years
    rng = np.random.default_rng(3)
    n = int(lerp(1, 26, dim))
    for j in range(26):
        x, z = rng.uniform(-560, 300), rng.uniform(-60, 320)
        if j >= n or abs(x - COUCH_X) < 120 and z < -60:
            continue
        kind = j % 3
        if kind == 0:     # pizza box
            box(d, cam, x - 50, x + 50, 0, 10, z - 50, z + 50, (200, 170, 120))
        elif kind == 1:   # a can
            a = cam.pt((x, 18, z))
            r = 10 * cam.scale_at((x, 0, z))
            rrect(d, (a[0] - r, a[1] - r * 1.8, a[0] + r, a[1] + r), r * 0.4, (190, 60, 50, 255))
        else:
            box(d, cam, x - 26, x + 26, 0, 6, z - 36, z + 36, (230, 230, 225))
    # the boxing gloves he threw away
    for gx in (COUCH_X + 300, COUCH_X + 360):
        PK.sphere(ImageDraw.Draw(st), cam.pt((gx, 16, -60)), 16 * S * cam.scale_at((gx, 16, -60)), (int(lerp(210, 120, dim)), 40, 40), (24, 24, 30), [], eye=False)
    # the TV (faces the couch), its feed at the end is the other path
    tv = [(210, 150, 420), (730, 150, 420), (730, 460, 420), (210, 460, 420)]
    box(d, cam, 190, 750, 0, 140, 400, 470, (30, 30, 34))
    pts = [cam.pt(p) for p in tv]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    poly(d, pts, (12, 12, 16, 255))
    inset = [(lerp(p[0], sum(xs) / 4, 0.06), lerp(p[1], sum(ys) / 4, 0.08)) for p in pts]
    if feed is not None and reveal:
        x0, x1, y0, y1 = min(p[0] for p in inset), max(p[0] for p in inset), min(p[1] for p in inset), max(p[1] for p in inset)
        if x1 - x0 > 20 and y1 - y0 > 20:
            fw, fh = int((x1 - x0) * K), int((y1 - y0) * K)
            f_ = feed.resize((fw, fh), Image.BILINEAR)
            m = Image.new("L", (fw, fh), 0)
            ImageDraw.Draw(m).polygon([((p[0] - x0) * K, (p[1] - y0) * K) for p in inset], 255)
            st.paste(f_, (int(x0 * K), int(y0 * K)), m)
    else:
        poly(ImageDraw.Draw(st), inset, (60, 80, 140, 255))
    d = ImageDraw.Draw(st)
    # him on the couch
    p = shift3(p, 0, seat + 6 - p["hip"][1], 0)
    figure3(st, cam, p, math.pi / 2 - 0.5, (int(lerp(226, 170, dim)),) * 2 + (int(lerp(234, 180, dim)),), None, "sad")
    return "WATCHING." if reveal else "STAYED DOWN."


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.32 + 0.78 * np.exp(-(((_xx - 540) / 700) ** 2 + ((_yy - 1000) / 1000) ** 2)))[..., None]


def finish(st):
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    return Image.fromarray(a).convert("RGBA")


def render_b(s):
    nm, u = which(B_SCENES, s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    if nm == "ring_up":
        intro(st, s, "up")
        lab = "UP AT 9." if s > 4.3 else None
    else:
        lab = {"gym": gym, "run": run_scene, "spar": spar, "fight": fight, "champ": champ}[nm](st, u, s)
    return finish(st), lab


def render_a(s, feed=None):
    nm, u = which(A_SCENES, s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    if nm == "ring_down":
        intro(st, s, "down")
        lab = None
    else:
        lab = couch(st, u, s, feed)
    return finish(st), lab


def panel_label(im, y, txt, col, a=1.0):
    d = ImageDraw.Draw(im)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    PW.spaced(ImageDraw.Draw(sh), W / 2, y + 3, txt, font(BOLD, 52), (0, 0, 0, int(220 * a)), 4)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
    PW.spaced(d, W / 2, y, txt, font(BOLD, 52), col + (int(255 * a),), 4)


def frame_story(s):
    s = min(s, STORY_END - 0.01)
    if s < T_SPLIT:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        intro(st, s, "intro")
        im = finish(st)
        count_text(im, s, 1.9, 1, 3, 0.5, 520)
        if s > 2.9:
            panel_label(im, 300, "ONE FALL.", (255, 255, 255), smooth(prog(s, 2.9, 3.05)))
        return im
    b, lab_b = render_b(s)
    a, lab_a = render_a(s, feed=b.crop((0, 300, W, 1620)) if s >= 19.6 else None)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(a.crop((0, 480, W, 1440)), (0, 0))
    im.paste(b.crop((0, 480, W, 1440)), (0, 960))
    # the referee's count goes on in both
    if s < 6.4:
        top = im.crop((0, 0, W, 960))
        count_text(top, s, 3.2, 4, 10, 0.34, 560, out_at=5.6)
        im.paste(top, (0, 0))
        bot = im.crop((0, 960, W, H))
        if s < 4.9:
            count_text(bot, s, 3.2, 4, 9, 0.34, 560)
        im.paste(bot, (0, 960))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 957, W, 963), fill=(8, 8, 12, 255))
    panel_label(im, 70, "HE STAYED DOWN.", (255, 140, 130))
    panel_label(im, 1000, "HE GOT UP.", GOLD)
    if lab_b and s < END_T:
        PW.spaced(d, W / 2, 1076, lab_b, font(SEMI, 36), (235, 235, 245, 230), 6)
    yr = year_at(s)
    lab = f"YEAR {yr}"
    f = font(BOLD, 38)
    w = f.getlength(lab) + 70
    d.rounded_rectangle((W / 2 - w / 2, 960 - 34, W / 2 + w / 2, 960 + 34), 34, fill=(14, 14, 20, 245), outline=GOLD + (255,), width=3)
    PW.spaced(d, W / 2, 960 - 24, lab, f, (255, 238, 200, 255), 3)
    if s >= END_T:
        k1 = smooth(prog(s, END_T, END_T + 0.25))
        k2 = smooth(prog(s, END_T + 0.6, END_T + 0.85))
        d.rounded_rectangle((60, 990, W - 60, 1200), 28, fill=(8, 8, 12, int(225 * k1)))
        text(im, W / 2, 1006, "SAME FALL.", 76, a=k1)
        text(im, W / 2, 1100, "ONLY ONE GOT UP.", 72, col=GOLD, a=k2)
    if abs(s - T_SPLIT) < 0.12:
        im = whip(im, 1 - abs(s - T_SPLIT) / 0.12)
    return im


VDUR = STORY_END / SPEED
NF = int(round(VDUR * FPS))


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "Undaunted.mp3", 0.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.7, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), V(at), g, 0.0)

    def thud(at, g=0.8, f=55):
        mix_in(out, tone(f, 0.5, (1, 2), a=0.002, d=0.35), V(at), g, 0.0)
    burst(T_HIT, 0.25, 200, 5000, 1.0, 1)          # the punch
    thud(T_HIT, 0.9, 70)
    burst(T_HIT + 0.75, 0.5, 40, 900, 0.9, 2)      # on the canvas
    thud(T_HIT + 0.75, 0.8, 45)
    for k in range(3):                              # the count: a bell tick
        mix_in(out, tone(1200, 0.25, (1, 2), a=0.002, d=0.15) * 0.4, V(1.9 + k * 0.5), 0.4, 0.0)
    for k in range(7):
        mix_in(out, tone(1200, 0.2, (1, 2), a=0.002, d=0.12) * 0.3, V(3.2 + k * 0.34), 0.3, 0.0)
    mix_in(out, tone(660, 1.2, (1, 2, 3), a=0.002, d=0.9) * 0.4, V(5.6), 0.5, 0.0)    # OUT bell
    crowd = noise(VDUR, 9, lo=200, hi=3000)[:n] * 0.08
    out[:len(crowd)] += crowd[:, None] * np.interp(np.arange(len(crowd)) / SR, [0, 3, 3.2, 16.4, 17.6, 19.6, VDUR], [1, 1, 0.5, 0.6, 1.4, 1.8, 1.8])[:, None]
    for t in np.arange(6.4 + 0.35, 10.0, 0.55 / 1.2):     # heavy bag
        burst(t, 0.12, 80, 1500, 0.4, int(t * 10))
    burst(13.2 + 0.75, 0.25, 200, 5000, 0.8, 5)
    burst(13.2 + 1.5, 0.4, 40, 900, 0.7, 6)
    burst(16.4 + 1.6, 0.3, 200, 6000, 1.0, 7)
    thud(16.4 + 1.6, 1.0, 60)
    mix_in(out, tone(523, 2.0, (1, 0.5, 0.3), a=0.01, d=1.5) * 0.35, V(END_T), 0.5, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.7, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 0.9, 1.3, 2.0, 2.9, 3.6, 4.6, 5.8, 7.5, 9.0, 11.0, 13.8, 14.8, 15.9,
                                                   17.4, 18.2, 19.9, 20.8, 21.8, 23.0]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, 460), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
