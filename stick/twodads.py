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
S1D, S2D, S3D, S4D = 3.0, 7.0, 7.0, 10.0
SCENES_T = [0.0, S1D, S1D + S2D, S1D + S2D + S3D]
VDUR = S1D + S2D + S3D + S4D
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
    # a shelf with books
    box(d, cam, -520, -200, 250, 258, 320, 372, tint(wall, 0.6))
    for j, cc in enumerate(((120, 60, 60), (60, 90, 140), (150, 130, 70), (70, 120, 90), (110, 80, 130))):
        box(d, cam, -500 + j * 52, -470 + j * 52, 258, 258 + 56 + 10 * (j % 3), 330, 362, tint(cc, 0.8))
    # the lamp: cold and thin above, a warm pool of light below
    if ph == 1:
        gblob(st, cam, (170, 260, 60), 620, (255, 190, 110), 0.55)
        gblob(st, cam, (170, 110, 60), 420, (255, 200, 130), 0.3, 0.6)
    else:
        gblob(st, cam, (170, 260, 60), 420, (160, 176, 230), 0.22)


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


# ================================================================ 2  THE RACE: both sons finish last
def s2_draw(st, w, h, u, ph):
    # the boy: 430 u/s, over the line at 3.5 s, then a slowing stagger and a stop
    xs = 430.0 * u if u < 3.5 else FINISH + 80.0 * (1 - math.exp(-(u - 3.5) * 2.4))
    k = smooth(prog(u, 3.3, 4.8))
    cam = cam_at((lerp(xs + 200, FINISH + 60, k), 115, 50), -0.34, 0.06, lerp(760, 780, k), w, h, 0.55)
    bg_track(st, cam, w, h, ph, u)
    ex = {}
    # the other kids are long gone: they cross the line first and keep running out of the picture
    for j, spec in enumerate(KIDS):
        xk = 600.0 * u + 220 + 120 * j
        if abs(xk - cam.C[0]) < 3000:
            p = run_s(xk, xk, -105 + 95 * j, 0.0, KS * 1.02)
            fig(st, cam, p, 0.0, spec, "happy" if xk > FINISH else "determined", KS * 1.02)
    # the boy
    if u < 3.5:
        pb = run_s(xs, xs, 15, 0.0, KS)
        exb = "tired" if u > 2.4 else "determined"
    else:
        pb = loop_s(SADC, 1.0, 3.2, u, xs, 15, 0.0, KS)
        exb = "sad"
    bsp, _ = fig(st, cam, pb, 0.0, SONS[ph], exb, KS)
    ex["bsp"] = bsp
    # the dad, at the side of the track
    dx, dz = FINISH + 90, 250.0
    face = -math.pi / 2
    if ph == 0:
        if u < 4.4:
            pd = loop_s(IDLE, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "neutral"
        elif u < 5.7:
            pd = loop_s(UPSET, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "angry"
        else:                                           # he turns his back and walks away
            t = u - 5.7
            hd = face + math.pi * smooth(prog(t, 0, 0.5))
            dz = 250.0 + 190.0 * max(0.0, t - 0.4)
            pd = walk_s(dz, dx, dz, hd, 1.0) if t > 0.4 else loop_s(UPSET, 0.3, 2.5, u, dx, dz, hd, 1.0)
            exd = "angry"
    else:
        if u < 4.3:
            pd = loop_s(IDLE, 0.3, 2.5, u, dx, dz, face, 1.0)
            hd, exd = face, "neutral"
        elif u < 5.3:                                   # he walks to his son
            t = smooth((u - 4.3) / 1.0)
            dz = lerp(250.0, 90.0, t)
            dx = lerp(FINISH + 90, FINISH + 70, t)
            hd = face
            pd = walk_s(250.0 - dz + 4.0 * u, dx, dz, hd, 1.0)
            exd = "neutral"
        else:                                           # and kneels beside him
            kn = smooth(prog(u, 5.3, 5.8))
            dz, dx = 90.0, FINISH + 70
            hd = face
            pd = N.blendp_(loop_s(IDLE, 0.3, 2.5, u, dx, dz, hd, 1.0), P3s(KNEEL, 2.4, dx, dz, hd, 1.0), kn)
            exd = "happy" if u > 5.8 else "neutral"
    dsp, _ = fig(st, cam, pd, hd, DADS[ph], exd, 1.0)
    ex["dsp"] = dsp
    return ex


def s2(s):
    im, exs = panel_pair(s2_draw, s)
    tags(im, s)
    say_pair(im, exs, s, 0, 4.6, 6.2, "YOU'RE A LOSER.", "dsp", 0, -150, 44)
    say_pair(im, exs, s, 1, 5.7, 7.0, "TOMORROW WE TRAIN. TOGETHER.", "dsp", -40, -150, 36)
    if s < 0.25:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.25))))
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
        bg_room(st, cam, w, h, ph, u)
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
        bg_room(st, cam, w, h, ph, u)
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
SCENES = [(s1, S1D), (s2, S2D), (s3, S3D), (s4, S4D)]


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
    put(out, track("Sad Trio.mp3", 0.0, T[3] + 0.5), 0.0, 0.8, fin=0.4, fout=0.8)
    put(out, track("Eternal Hope.mp3", 20.0, VDUR - T[3] + 0.4), T[3] - 0.2, 0.9, fin=0.8, fout=1.6)
    # the race: running feet, a finish
    for k in range(10):
        burst(T[1] + 0.3 + 0.33 * k, 0.07, 200, 1500, 0.22, 20 + k)
    burst(T[1] + 3.5, 0.4, 300, 6000, 0.35, 41)
    # the paper tearing (top dad), the page turning (bottom dad)
    burst(T[2] + 2.6, 0.35, 1500, 9000, 0.9, 52)
    burst(T[2] + 3.0, 0.3, 2000, 8000, 0.3, 53)
    # typing
    for k in range(40):
        burst(T[3] + 3.4 + 0.11 * k, 0.03, 1800, 7000, 0.18, 70 + k % 11)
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
