#!/usr/bin/env python3
"""THE JANITOR - long-form (landscape 1920x1080, ~2:30). Glossy capsule figures (biz.figure3), 3D cameras.

HOOK   0:00  a fighter face down on the canvas, the ref's count 7.. 8.., muffled crowd, his heartbeat. His eye opens.
             Freeze on 8. VHS rewind. "5 YEARS EARLIER... HE WAS MOPPING THIS FLOOR." Same canvas, daylight, a mop.
CH 1   0:06  the gym by day: he mops the ring (14_13). The CHAMPION (gold belt) walks over the wet floor, throws his towel
             on him; his crew laughs (79_70, 14_18). "KEEP CLEANING." -> THE CHAMPION HAD NO IDEA WHO HE'D FIGHT.
(next chapters: the nights on the heavy bag, NIGHTS 1 -> 1,825; the owner; the fight, ROUND 1 -> 5, the 7.. 8.. again)

    python3 stick/janitor.py --stills [t ...]   -> stick/janitor/stills.png   (t = video seconds)
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

os.environ.setdefault("TP_WIDE", "1")      # long-form: landscape
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import race as R  # noqa
import hq  # noqa
import brand  # noqa
import plank as PK  # noqa
import biz as BZ  # noqa
from biz import figure3, box, pool, beam, sky, ground, tiles, P3, walk3, loop3, blendp, WHITE, GREY  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa


def clip_poly(pts, cam, near=8.0):
    ds = [cam.depth(p) for p in pts]
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        da, db = ds[i], ds[(i + 1) % n]
        if da >= near:
            out.append(a)
        if (da >= near) != (db >= near):
            k = (near - da) / (db - da)
            out.append(np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * k)
    return [cam.pt(p) for p in out]


def seg3(d, cam, a, b, col, w):
    da, db = cam.depth(a), cam.depth(b)
    if da < 8 and db < 8:
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    if da < 8:
        a = a + (b - a) * (8 - da) / (db - da)
    if db < 8:
        b = b + (a - b) * (8 - db) / (da - db)
    line(d, [cam.pt(a), cam.pt(b)], col, max(0.8, w * cam.scale_at((a + b) / 2)))

FPS, SR = 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "janitor"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"

MOP, MOP_A, MOP_B = "014/14_13", 6.0, 11.5
BOX, KOF, DIVE, GETUP, SIT, JOY, IDLE = "013/13_17", "090/90_18", "090/90_16", "140/140_01", "013/13_04", "079/79_69", "079/79_73"
WALK, POINT = "007/07_01", "018/18_11"
LAUGHS = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4)]
RING_Y = 60.0
JAN = (226, 228, 234)
CHAMP = (190, 192, 200)
RED_G, BLK_G = (210, 40, 40), (40, 40, 46)
RED = (235, 70, 60)

# ---------------------------------------------------------------- timeline (story seconds)
HOOK_8 = 2.0          # the "8"
EYE = 2.75            # his eye opens
FREEZE = 3.05
REW1 = 4.1            # end of the rewind
CH1 = 6.4             # the gym by day (pull back)
CH_IN = 9.5           # the champion walks in
TOWEL = 13.6          # the towel lands
LINE1 = 19.6          # THE CHAMPION HAD NO IDEA WHO HE'D FIGHT.
CH1_END = 24.0


def up(p, y=RING_Y):
    return shift3(p, 0, y, 0)


def lying(x, z, hd):
    return to_floor(P3(DIVE, 3.95, x, z, hd), 1.0)


# ---------------------------------------------------------------- props
def cap(st, cam, q, col):
    """a janitor's cap on the sphere head"""
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    a = cam.pt(h + np.array([0, 14, 0]))
    r = 30 * S * z
    d.chord(((a[0] - r * 1.02) * K, (a[1] - r * 0.95) * K, (a[0] + r * 1.02) * K, (a[1] + r * 0.6) * K), 180, 360, fill=col + (255,))


def mop(st, cam, q, hd, wet=True):
    """the mop: from his hands down to a head on the floor in front of him"""
    d = ImageDraw.Draw(st)
    hand = (q["hl"] + q["hr"]) / 2
    f = np.array([math.cos(hd), 0, math.sin(hd)])
    foot = np.array([hand[0], q["fl"][1] - 6, hand[2]]) + f * 70
    a, b = cam.pt(hand + (hand - foot) * 0.25), cam.pt(foot)
    z = cam.scale_at(foot)
    line(d, [a, b], (170, 130, 80, 255), 6 * z)
    for k in range(9):
        o = (k - 4) * 6
        lat = np.array([-f[2], 0, f[0]]) * o
        line(d, [cam.pt(foot + lat * 0.4 + np.array([0, 8, 0])), cam.pt(foot + lat + f * 14)], (230, 230, 220, 255), 4 * z)
    return foot


def bucket(d, cam, x, z, y0=0):
    box(d, cam, x - 40, x + 40, y0, y0 + 70, z - 40, z + 40, (230, 190, 40))
    poly(d, [cam.pt((x - 34, y0 + 71, z - 34)), cam.pt((x + 34, y0 + 71, z - 34)), cam.pt((x + 34, y0 + 71, z + 34)), cam.pt((x - 34, y0 + 71, z + 34))], (90, 120, 150, 255))


def belt(st, cam, q):
    d = ImageDraw.Draw(st)
    a = cam.pt(q["hip"] + np.array([0, 18, 0]))
    z = cam.scale_at(q["hip"])
    rrect(d, (a[0] - 36 * z, a[1] - 11 * z, a[0] + 36 * z, a[1] + 11 * z), 6 * z, GOLD + (255,), outline=(120, 90, 20, 255), w=2)
    ell(d, a[0], a[1], 14 * z, 14 * z, (255, 230, 140, 255))


def gloves(st, cam, q, col):
    d = ImageDraw.Draw(st)
    for hnd in ("hl", "hr"):
        PK.sphere(d, cam.pt(q[hnd]), 16 * S * cam.scale_at(q[hnd]), col, (24, 24, 30), [], eye=False)


def poly3(d, cam, pts, col):
    q = clip_poly([np.asarray(p, float) for p in pts], cam)
    if len(q) >= 3:
        poly(d, q, col)


def ground3(d, cam, col, x0=-6000, x1=6000, z0=-6000, z1=6000):
    poly3(d, cam, [(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], col + (255,))


def ring(st, cam, lit=1.0, night=True, wet=0.0):
    d = ImageDraw.Draw(st)
    side = (36, 40, 70)
    for a_, b_ in (((-480, -480), (480, -480)), ((480, -480), (480, 480)), ((480, 480), (-480, 480)), ((-480, 480), (-480, -480))):
        poly3(d, cam, [(a_[0], 0, a_[1]), (b_[0], 0, b_[1]), (b_[0], RING_Y, b_[1]), (a_[0], RING_Y, a_[1])], side + (255,))
    canvas = (150, 150, 160) if night else (196, 196, 204)
    poly3(d, cam, [(-470, RING_Y + 1, -470), (470, RING_Y + 1, -470), (470, RING_Y + 1, 470), (-470, RING_Y + 1, 470)], canvas + (255,))
    pts = [np.array([170 * math.cos(t), RING_Y + 2, 170 * math.sin(t)]) for t in np.linspace(0, 2 * math.pi, 41)]
    for a_, b_ in zip(pts, pts[1:]):
        seg3(d, cam, a_, b_, (120, 30, 30, 170), 6)
    if wet > 0:      # wet shine on the canvas
        rng = np.random.default_rng(5)
        for _ in range(40):
            x, z = rng.uniform(-420, 420), rng.uniform(-420, 420)
            if cam.depth((x, RING_Y, z)) < 60:
                continue
            a = cam.pt((x, RING_Y + 2, z))
            L = rng.uniform(20, 70) * cam.scale_at((x, RING_Y, z))
            line(d, [(a[0] - L, a[1]), (a[0] + L, a[1])], (240, 245, 255, int(120 * wet)), 2)
    corners = [(-460, -460), (460, -460), (460, 460), (-460, 460)]
    # apron name on the two sides that face the camera
    for (ax, az), (bx, bz) in (((-480, -481), (480, -481)), ((-481, 480), (-481, -480)), ((481, -480), (481, 480)), ((480, 481), (-480, 481))):
        mid = np.array([(ax + bx) / 2, RING_Y * 0.5, (az + bz) / 2])
        n = np.array([np.sign(mid[0]) if abs(mid[0]) > 400 else 0, 0, np.sign(mid[2]) if abs(mid[2]) > 400 else 0])
        if cam.depth(mid) > 120 and float(np.dot(cam.C - mid, n)) > 0:
            c = cam.pt(mid)
            z = cam.scale_at(mid)
            f = font(BOLD, max(8, min(300, int(44 * K * z))))
            PW.spaced(d, c[0] * K, (c[1] - 22 * z) * K, "IRON  GYM", f, (230, 200, 120, 230), 8 * K)
    for i, (cx, cz) in enumerate(corners):
        seg3(d, cam, np.array([cx, RING_Y, cz]), np.array([cx, RING_Y + 270, cz]), (190, 190, 200, 255), 10)
        pad = (200, 40, 40) if i % 2 == 0 else (40, 70, 200)
        if cam.depth((cx, RING_Y + 180, cz)) > 60:
            PK.capsule(d, cam.pt((cx, RING_Y + 110, cz)), cam.pt((cx, RING_Y + 262, cz)), 16 * cam.scale_at((cx, RING_Y + 180, cz)), pad, (20, 20, 26))
    for hgt, rc in ((110, (200, 40, 40)), (180, (240, 240, 245)), (250, (40, 70, 200))):
        for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
            prev = None
            for k in range(9):
                u = k / 8
                pt = np.array([lerp(ax, bx, u), RING_Y + hgt - 16 * 4 * u * (1 - u), lerp(az, bz, u)])
                if prev is not None:
                    seg3(d, cam, prev, pt, rc + (255,), 4.5)
                prev = pt


def truss(st, cam, col=(250, 246, 235), a=1.0):
    """the square light rig over the ring, four lamps, beams down"""
    d = ImageDraw.Draw(st)
    y = 1150
    sq = [(-520, -520), (520, -520), (520, 520), (-520, 520)]
    for (ax, az), (bx, bz) in zip(sq, sq[1:] + sq[:1]):
        seg3(d, cam, np.array([ax, y, az]), np.array([bx, y, bz]), (40, 40, 46, 255), 10)
    for x, z in ((-300, -300), (300, -300), (300, 300), (-300, 300)):
        if cam.depth((x, y, z)) < 80:
            continue
        beam(st, cam, (x, y, z), x * 0.4, z * 0.4, 260, col, 0.05 * a)
        c = cam.pt((x, y - 10, z))
        r = 22 * cam.scale_at((x, y, z))
        ell(ImageDraw.Draw(st), c[0], c[1], r, r * 0.6, col + (int(255 * a),))


def haze(st, col=(200, 200, 220), a=0.12):
    g = Image.new("RGBA", (W // 8, H // 8), (0, 0, 0, 0))
    arr = np.zeros((H // 8, W // 8, 4), np.uint8)
    yy = np.linspace(0, 1, H // 8)[:, None]
    arr[..., :3] = col
    arr[..., 3] = (255 * a * np.exp(-((yy - 0.35) / 0.3) ** 2)).astype(np.uint8)
    st.alpha_composite(Image.fromarray(arr, "RGBA").resize(st.size, Image.BILINEAR))


def dust(st, cam, s, box_, n=60, col=(255, 236, 200)):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(11)
    (x0, x1), (y0, y1), (z0, z1) = box_
    for _ in range(n):
        x = rng.uniform(x0, x1) + 30 * math.sin(s * 0.4 + rng.uniform(0, 6))
        y = y0 + (rng.uniform(0, 1) * (y1 - y0) + s * 20) % (y1 - y0)
        z = rng.uniform(z0, z1)
        if cam.depth((x, y, z)) < 100:
            continue
        a = cam.pt((x, y, z))
        r = 2.2 * cam.scale_at((x, y, z)) + 0.6
        ell(d, a[0], a[1], r, r, col + (int(rng.uniform(60, 170)),))


def bokeh(st, s, col=(255, 230, 190), n=70, seed=3, a=0.5):
    """the crowd far away: blurred lights"""
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    rng = np.random.default_rng(seed)
    q = K / 4
    for _ in range(n):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.55)
        r = rng.uniform(10, 40)
        fl = 0.6 + 0.4 * math.sin(s * rng.uniform(2, 6) + rng.uniform(0, 6))
        gd.ellipse(((x - r) * q, (y - r) * q, (x + r) * q, (y + r) * q), col + (int(255 * a * fl * rng.uniform(0.3, 1)),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * q)).resize(st.size, Image.BILINEAR))


# ---------------------------------------------------------------- HOOK
HX, HZ = 0.0, 0.0
HHD = 0.0            # he fell toward +x (head at +x)


def hook_scene(st, s):
    """night, the fight: face down, the count"""
    hp = lying(HX, HZ, HHD)
    head = up(hp)["head"]
    cam = PCam((head[0] - 40, RING_Y + 50, head[2]), -math.pi / 2 - 0.35 + 0.04 * s, 0.05, 520 - 40 * s, 1500, W, H, 0.6)
    sky(st, (4, 4, 8), (14, 12, 18), stars=False)
    bokeh(st, s)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (10, 10, 14))
    truss(st, cam)
    ring(st, cam)
    pool(st, cam, HX, HZ, 420, (240, 240, 250), 0.3)
    haze(st, (210, 200, 220), 0.10)
    d = ImageDraw.Draw(st)
    # sweat / blood drops on the canvas
    rng = np.random.default_rng(2)
    for _ in range(16):
        x, z = head[0] + rng.uniform(-40, 160), head[2] + rng.uniform(-90, 90)
        a = cam.pt((x, RING_Y + 2, z))
        r = rng.uniform(3, 8) * cam.scale_at((x, RING_Y, z))
        ell(d, a[0], a[1], r * 1.6, r * 0.7, ((150, 20, 20) if rng.uniform() < 0.4 else (200, 210, 230)) + (220,))
    # the referee: stands over him, counting (the counting arm)
    rp = up(loop3(POINT, 2.0, 2.85, s * 0.8, head[0] + 160, head[2] - 150, math.pi * 0.85))
    figure3(st, cam, rp, math.pi * 0.85, (60, 60, 66), None, "angry")
    expr = "closed" if s < EYE else "determined"
    sp, q = figure3(st, cam, up(hp), HHD, JAN, None, expr)
    gloves(st, cam, q, RED_G)


def vhs(im, k, s):
    """a VHS rewind look: tearing lines, colour split, scanlines, noise"""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w, _ = a.shape
    rng = np.random.default_rng(int(s * 60))
    out = a.copy()
    sh = int(18 * k)
    out[:, :, 0] = np.roll(a[:, :, 0], sh, axis=1)
    out[:, :, 2] = np.roll(a[:, :, 2], -sh, axis=1)
    for _ in range(int(10 * k)):
        y = int(rng.uniform(0, h - 40))
        hh = int(rng.uniform(6, 40))
        out[y:y + hh] = np.roll(out[y:y + hh], int(rng.uniform(-120, 120) * k), axis=1)
    out[::3] *= 1 - 0.35 * k
    out += rng.normal(0, 18 * k, out.shape)
    out = out * (1 - 0.25 * k) + np.array([20, 10, 40]) * 0.25 * k
    im2 = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im2)
    if int(s * 4) % 2 == 0:
        PW.spaced(d, 160, 80, "◀◀ REWIND", font(BOLD, 48), (255, 255, 255, int(230 * k)), 4)
    return im2


# ---------------------------------------------------------------- CH 1: the gym by day
JX, JZ = -60.0, 40.0           # the janitor in the ring


def gym_bg(st, cam, s):
    sky(st, (30, 24, 22), (60, 46, 38), stars=False)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (70, 54, 42))
    for x in np.arange(-2400, 2401, 120):     # wooden planks
        seg3(d, cam, np.array([x, 0.5, -1600]), np.array([x, 0.5, 1690]), (58, 44, 34, 255), 2)
    poly3(d, cam, [(-2600, 0, 1700), (2600, 0, 1700), (2600, 1600, 1700), (-2600, 1600, 1700)], (96, 62, 48, 255))     # brick wall
    for y in np.arange(40, 1600, 60):
        seg3(d, cam, np.array([-2600, y, 1698]), np.array([2600, y, 1698]), (78, 50, 40, 255), 2)
    wins = (-1500, -500, 500, 1500)
    for wx in wins:           # tall windows, low sun
        q = clip_poly([np.array(p, float) for p in ((wx - 250, 420, 1697), (wx + 250, 420, 1697), (wx + 250, 1260, 1697), (wx - 250, 1260, 1697))], cam)
        if len(q) >= 3:
            poly(d, q, (255, 214, 150, 255))
        seg3(d, cam, np.array([wx, 420, 1696]), np.array([wx, 1260, 1696]), (60, 44, 36, 255), 7)
        seg3(d, cam, np.array([wx - 250, 840, 1696]), np.array([wx + 250, 840, 1696]), (60, 44, 36, 255), 7)
    for wx in wins:           # god rays across the floor
        g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        qq = K / 4
        src = [cam.pt((wx - 250, 1260, 1697)), cam.pt((wx + 250, 1260, 1697)), cam.pt((wx + 250, 420, 1697)), cam.pt((wx - 250, 420, 1697))]
        dst = [cam.pt((wx - 700, 0, -300)), cam.pt((wx - 200, 0, -300))]
        gd.polygon([(p[0] * qq, p[1] * qq) for p in (src[0], src[1], dst[1], dst[0])], (255, 210, 140, 34))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * qq)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    for px, txt in ((-1000, "FIGHT NIGHT"), (1000, "NO PAIN NO GAIN")):     # posters
        q = clip_poly([np.array(p, float) for p in ((px - 140, 600, 1696), (px + 140, 600, 1696), (px + 140, 980, 1696), (px - 140, 980, 1696))], cam)
        if len(q) >= 3:
            poly(d, q, (30, 26, 28, 255))
            c = cam.pt((px, 900, 1695))
            z = cam.scale_at((px, 900, 1695))
            PW.spaced(d, c[0] * K, (c[1] - 10 * z) * K, txt, font(BOLD, max(6, min(200, int(30 * K * z)))), (230, 60, 50, 255), 3 * K)
    label = cam.pt((0, 1420, 1696))
    z = cam.scale_at((0, 1420, 1696))
    PW.spaced(d, label[0] * K, (label[1] - 40 * z) * K, "IRON GYM", font(BOLD, max(8, min(400, int(120 * K * z)))), (40, 28, 22, 255), 10 * K)


def heavy_bag(d, cam, x, z, sw=0.0):
    line(d, [cam.pt((x, 900, z)), cam.pt((x + 30 * sw, 520, z))], (150, 150, 150, 255), 3)
    PK.capsule(d, cam.pt((x + 30 * sw, 500, z)), cam.pt((x + 50 * sw, 200, z)), 62 * cam.scale_at((x, 300, z)), (150, 40, 40), (30, 10, 10))


def champ_pos(s):
    """he walks in from the left across the ring floor, stops by the janitor"""
    x = float(np.interp(s, [CH_IN, CH_IN + 3.6], [-1200, -260]))
    return x, -120.0


def ch1_scene(st, s):
    u = s - CH1
    k = smooth(clamp(u / 3.0))
    if s < CH_IN + 4:
        cam = PCam((lerp(JX + 60, -150, k), lerp(RING_Y + 60, 260, k), lerp(JZ, 0, k)), lerp(-math.pi / 2 - 0.35, -0.25, k),
                   lerp(0.05, 0.14, k), lerp(520, 1500, k), 1500, W, H, 0.58)
    else:
        v = smooth(clamp((s - CH_IN - 4) / 1.6))
        cam = PCam((lerp(-150, -160, v), lerp(260, 230, v), lerp(0, -40, v)), lerp(-0.25, 0.25, v), lerp(0.14, 0.08, v), lerp(1500, 820, v), 1500, W, H, 0.56)
    gym_bg(st, cam, s)
    d = ImageDraw.Draw(st)
    # boxers training on bags at the back
    for i, (bx, bz) in enumerate(((-1300, 1000), (1200, 900), (1600, 300))):
        sw = 0.12 * math.sin(s * 3 + i)
        heavy_bag(d, cam, bx, bz, sw)
        p = loop3(BOX, 0.5, 4.0, s * 1.1 + i * 0.7, bx - 170, bz, 0.0)
        figure3(st, cam, p, 0.0, GREY, None, "determined", eyes=False)
        gloves(st, cam, (BZ.full(p, 0.0)), BLK_G)
        d = ImageDraw.Draw(st)
    truss(st, cam, (255, 230, 190), 0.5)
    ring(st, cam, night=False, wet=0.8)
    pool(st, cam, 0, 0, 600, (255, 220, 170), 0.22)
    dust(st, cam, s, ((-1400, 1400), (100, 1100), (-500, 1500)))
    d = ImageDraw.Draw(st)
    bucket(d, cam, 280, -300, RING_Y)
    # the champion + his crew
    champ = None
    if s >= CH_IN:
        cx, cz = champ_pos(s)
        walking = s < CH_IN + 3.6
        if walking:
            pc = walk3(cx, cx, cz, 0.0)
        elif s < TOWEL + 0.6:
            pc = blendp(walk3(-260, -260, cz, 0.0), P3(POINT, 2.4, -260, cz, 0.0), smooth(prog(s, TOWEL - 0.5, TOWEL - 0.2)))
        else:
            v = clamp((s - TOWEL - 2.6) / 3.0)
            pc = walk3(-260 + 900 * v, -260 + 900 * v, cz - 200 * v, -0.2) if s > TOWEL + 2.6 else P3(IDLE, 1.0 + s * 0.5, -260, cz, 0.3)
        on_ring = cx > -480
        pc = up(pc) if (s > CH_IN + 2.3) else pc
        champ = pc
        for i in range(2):     # the crew, behind him
            ox = cx - 220 - i * 170
            if s < CH_IN + 3.6:
                pp = walk3(ox, ox, cz + 330 + i * 170, 0.0)
            else:
                nm, a, b = LAUGHS[i]
                pp = P3(nm, a + (s - CH_IN) % (b - a), -430 - i * 150, cz + 330 + i * 170, 0.2) if s > TOWEL else walk3(-430 - i * 150, -430 - i * 150, cz + 330 + i * 170, 0.0)
            figure3(st, cam, pp, 0.0, GREY, None, "laugh" if s > TOWEL else "smug", None)
    # the janitor mops (then stands up straight, the towel on his head)
    if s < TOWEL:
        pj = loop3(MOP, MOP_A, MOP_B, s * 0.9, JX, JZ, math.pi * 0.95)
        jhd = math.pi * 0.95
        jexpr = "neutral" if s < CH_IN + 2 else "nervous"
    else:
        pj = blendp(loop3(MOP, MOP_A, MOP_B, TOWEL * 0.9, JX, JZ, math.pi * 0.95), P3(IDLE, 1.0 + (s - TOWEL) * 0.4, JX, JZ, math.pi * 1.1),
                    smooth(prog(s, TOWEL + 0.4, TOWEL + 1.2)))
        jhd = math.pi * 1.1
        jexpr = "sad" if s < TOWEL + 3 else "determined"
    pj = up(pj)
    people = [(cam.depth(pj["hip"]), "j", pj)]
    if champ is not None:
        people.append((cam.depth(champ["hip"]), "c", champ))
    for _, who, p in sorted(people, key=lambda q: -q[0]):
        if who == "j":
            sp, q = figure3(st, cam, p, jhd, JAN, None, jexpr, None)
            cap(st, cam, q, (50, 80, 150))
            if s < TOWEL + 0.8:
                mop(st, cam, q, jhd)
            jq = q
        else:
            sp, q = figure3(st, cam, p, 0.0 if s < TOWEL + 2.6 else -0.2, CHAMP, None, "smug" if s < TOWEL else "laugh", None)
            belt(st, cam, q)
            cq = q
    # the towel: from the champion's hand onto the janitor's head
    if champ is not None and s >= TOWEL - 0.35:
        d = ImageDraw.Draw(st)
        v = smooth(clamp((s - TOWEL + 0.35) / 0.35))
        a_ = cq["hr"]
        b_ = jq["neck"] + np.array([0, 8, 0])
        pos = a_ * (1 - v) + b_ * v + np.array([0, 120 * v * (1 - v), 0])
        if v >= 1:
            pos = jq["neck"] + np.array([0, 8, 0])
        c = cam.pt(pos)
        z = cam.scale_at(pos)
        if v < 1:      # flying: a spinning cloth
            ang = v * 6
            pts = [(c[0] + math.cos(ang + t) * 34 * z, c[1] + math.sin(ang + t) * 12 * z) for t in (0, 1.6, 3.14, 4.7)]
            poly(d, pts, (245, 245, 240, 255))
        else:          # draped over his head
            poly(d, [(c[0] - 36 * z, c[1] - 10 * z), (c[0] + 36 * z, c[1] - 12 * z), (c[0] + 44 * z, c[1] + 40 * z), (c[0] + 22 * z, c[1] + 46 * z),
                     (c[0] + 18 * z, c[1] + 6 * z), (c[0] - 18 * z, c[1] + 6 * z), (c[0] - 24 * z, c[1] + 48 * z), (c[0] - 42 * z, c[1] + 40 * z)], (245, 245, 240, 255))
            line(d, [(c[0] - 40 * z, c[1] + 34 * z), (c[0] - 26 * z, c[1] + 38 * z)], (200, 60, 60, 255), 4 * z)
        if TOWEL <= s < TOWEL + 2.4:
            R.bubble(st, s, TOWEL + 0.05, TOWEL + 2.4, "KEEP CLEANING.", cam.pt(cq["head"])[0] + 40, cam.pt(cq["head"])[1] - 120, 48)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.28 + 0.82 * np.exp(-(((_xx - W / 2) / (W * 0.62)) ** 2 + ((_yy - H * 0.52) / (H * 0.62)) ** 2)))[..., None]


def finish(st, s=0.0):
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    lum = a.mean(axis=2, keepdims=True) / 255
    a = a + (1 - lum) * np.array([-8, 2, 10]) + lum * np.array([10, 2, -10])      # teal shadows, warm highlights
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175).astype(np.float32)
    rng = np.random.default_rng(int(s * 30) % 997)
    a += rng.normal(0, 5, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1)          # film grain
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def name_card(im, s, t0, t1, name, sub):
    """a lower-third name card"""
    if not (t0 <= s < t1):
        return
    a = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    slide = (1 - smooth(prog(s, t0, t0 + 0.4))) * 80
    d = ImageDraw.Draw(im)
    x, y = 120 - slide, H - 250
    d.rectangle((x, y, x + 8, y + 110), fill=GOLD + (int(255 * a),))
    PW.spaced(d, x + 30 + font(BOLD, 64).getlength(name) / 2 + 2 * len(name), y - 4, name, font(BOLD, 64), (255, 255, 255, int(255 * a)), 4)
    PW.spaced(d, x + 30 + font(SEMI, 30).getlength(sub) / 2 + 4 * len(sub), y + 70, sub, font(SEMI, 30), (230, 200, 120, int(255 * a)), 8)


def letterbox(im, k=1.0):
    d = ImageDraw.Draw(im)
    hb = int(70 * k)
    d.rectangle((0, 0, W, hb), fill=(0, 0, 0, 255))
    d.rectangle((0, H - hb, W, H), fill=(0, 0, 0, 255))


def caption(im, s, t0, t1, l1, l2=None, col2=GOLD, y=760):
    if not (t0 <= s < t1):
        return
    a1 = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    a2 = smooth(prog(s, t0 + 0.8, t0 + 1.1)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((W / 2 - 720, y - 20, W / 2 + 720, y + (190 if l2 else 100)), 40, fill=(0, 0, 0, int(150 * a1)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
    text(im, W / 2, y, l1, 70, a=a1)
    if l2:
        text(im, W / 2, y + 90, l2, 76, col=col2, a=a2)


_FREEZE = {}


def frame_story(s):
    if s < FREEZE:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        hook_scene(st, s)
        im = finish(st, s)
        # the count, big, with the heartbeat
        n = 7 if s < HOOK_8 else 8
        t0 = 0.8 if n == 7 else HOOK_8
        if s >= 0.8:
            pop = 1 + 0.4 * max(0.0, 1 - (s - t0) / 0.25)
            d = ImageDraw.Draw(im)
            PW.spaced(d, W * 0.78, H * 0.3 - 110 * pop, str(n), font(BOLD, int(240 * pop)), (255, 255, 255, 235), 4)
        beat = max(0.0, 1 - ((s * 1.6) % 1.0) / 0.18)
        im.alpha_composite(Image.new("RGBA", im.size, (120, 0, 0, int(45 * beat))))
        letterbox(im)
        return im
    if s < REW1:      # frozen on 8, then the tape rewinds
        if "f" not in _FREEZE:
            _FREEZE["f"] = frame_story(FREEZE - 0.01)
        base = _FREEZE["f"]
        k = smooth(prog(s, FREEZE + 0.15, FREEZE + 0.35))
        im = vhs(base, k, s)
        if s > FREEZE + 0.6:      # fast backwards flashes of the crowd / the ring
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(60 * abs(math.sin(s * 40))))))
        letterbox(im)
        return im
    if s < CH1:       # 5 YEARS EARLIER - the same canvas by day, a mop slides in
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        ch1_scene(st, CH1 + 0.001 if s < CH1 else s)
        im = finish(st, s)
        k = smooth(prog(s, REW1, REW1 + 0.3))
        if k < 1:
            im = vhs(im, 1 - k, s)
        caption(im, s, REW1 + 0.2, CH1 + 0.3, "5 YEARS EARLIER...", "HE WAS MOPPING THIS FLOOR.", col2=(246, 240, 226), y=120)
        letterbox(im)
        return im
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    ch1_scene(st, s)
    im = finish(st, s)
    name_card(im, s, CH1 + 0.6, CH1 + 2.8, "THE JANITOR", "5 YEARS. NO DAYS OFF.")
    name_card(im, s, CH_IN + 0.8, CH_IN + 3.2, "THE CHAMPION", "21 - 0  ·  UNDEFEATED")
    caption(im, s, LINE1, CH1_END, "THE CHAMPION HAD NO IDEA", "WHO HE'D FIGHT.", y=150)
    letterbox(im)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t), y=86).convert("RGB"))


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.0, 2.2, 2.9, 3.4, 4.6, 5.6, 7.5, 9.0, 10.5, 12.2, 13.8, 15.0, 17.0, 20.5, 22.5]
        cols = 4
        cw, ch = 480, 270
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p)
        return


if __name__ == "__main__":
    main()
