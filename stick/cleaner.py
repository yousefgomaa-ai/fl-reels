#!/usr/bin/env python3
"""MY DAD IS A CLEANER. One story, full screen, a camera that follows him.
1 3:07 AM, an empty mall: he mops (CMU 14_13).  2 4:52 AM, a warehouse: he pushes heavy boxes (CMU 81_06).
3 School gate: "YOUR DAD IS A CLEANER?" - HAHAHA (CMU 79_70 / 14_18 / 13_14) - his son looks away (79_71); he keeps
walking (07_01).  4 Memory (cold blue): the kitchen table, counting bills into an envelope FOR HIS SCHOOL (13_04).
5 Graduation: the son at the podium points to the last row (13_27): "THAT'S MY DAD." - the hall stands up (111_09).
SOME HEROES / CARRY A MOP.

    python3 stick/cleaner.py --stills [t ...]   -> stick/cleaner/stills.png
    python3 stick/cleaner.py stick/my-dad-is-a-cleaner.mp4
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
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
MOP, PUSH, WALK, SAD, SIT, UP, POINT, JOY = ("014/14_13", "081/81_06", "007/07_01", "079/79_71", "013/13_04",
                                            "111/111_09", "013/13_27", "079/79_69")
LAUGH = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)]
IDLE = "079/79_73"
UNIFORM, CAP = (64, 86, 116), (40, 56, 84)
SC = S * 1.5
SCENES = [("mall", 4.4), ("warehouse", 3.4), ("gate", 6.4), ("memory", 3.4), ("grad", 7.4)]
T0 = {}
_t = 0.0
for _n, _d in SCENES:
    T0[_n] = _t
    _t += _d
T_END = _t
DUR = T_END + 2.8
NF = int(round(DUR * FPS))
FLOOR_Y = 1580


def cam_xy(c):
    cx, z = c
    return (lambda x: W / 2 + (x - cx) * z), (lambda y: FLOOR_Y + y * z)


# ---------------------------------------------------------------- people
def person(st, p, sc, col, expr, t, f, dad=False, cap=False, gown=False, pack=False, body=None):
    d = ImageDraw.Draw(st)
    z = sc / S
    if pack:
        nx, ny = p["neck"]
        rrect(d, (nx - f * 30 * z - 16 * z, ny + 8 * z, nx - f * 30 * z + 16 * z, ny + 70 * z), 8, (60, 90, 150, 255))
    figure(st, p, sc, light=(0.4, -0.9), **({"body": body} if body else {}))
    d = ImageDraw.Draw(st)
    if col:
        outfit(d, p, col, f, legs=gown)
    face(d, p, expr, f, t)
    hx, hy = p["head"]
    r = 22 * z
    if dad:
        line(d, [(hx + f * 4 * z - 9 * z, hy + 13 * z), (hx + f * 4 * z + 11 * z, hy + 13 * z)], (40, 34, 30, 255), 5 * z)
    if cap:     # work cap with a brim
        d.pieslice(((hx - r * 1.05) * K, (hy - r * 1.15) * K, (hx + r * 1.05) * K, (hy + r * 0.9) * K), 180, 360, fill=CAP + (255,))
        line(d, [(hx, hy - 2 * z), (hx + f * r * 1.7, hy - 2 * z)], CAP + (255,), 6 * z)
    if gown:    # mortarboard
        poly(d, [(hx - r * 1.4, hy - r * 0.9), (hx, hy - r * 1.4), (hx + r * 1.4, hy - r * 0.9), (hx, hy - r * 0.45)], (20, 20, 26, 255))
        line(d, [(hx + r * 0.9, hy - r * 0.9), (hx + r * 1.0, hy - r * 0.1)], GOLD + (255,), 3 * z)


def mop(d, p, floor, z):
    a, b = p["hl"], p["hr"]
    up, lo = (a, b) if a[1] < b[1] else (b, a)
    dx, dy = lo[0] - up[0], lo[1] - up[1]
    if dy < 8:
        dx, dy = 0.3, 1.0
    k = (floor - up[1]) / dy
    end = (up[0] + dx * k, floor - 6 * z)
    line(d, [(up[0] - dx * 0.15, up[1] - dy * 0.15), end], (176, 132, 80, 255), 6 * z)
    rrect(d, (end[0] - 34 * z, floor - 16 * z, end[0] + 34 * z, floor), 5, (210, 214, 220, 255))
    for j in range(7):
        line(d, [(end[0] - 30 * z + j * 10 * z, floor - 4 * z), (end[0] - 34 * z + j * 10 * z, floor + 2 * z)], (190, 194, 200, 255), 3 * z)


def bubble(st, s, a, b, txt, x, y, size=34):
    R.bubble(st, s, a, b, txt, min(W - 220, max(220, x)), y, size=size)


# ---------------------------------------------------------------- 1. the mall, 3 AM
def mall(st, s):
    d = ImageDraw.Draw(st)
    hx_w = 40 * s
    c = (hx_w + 60, 2.0)
    X, Y = cam_xy(c)
    d.rectangle((0, 0, W * K, H * K), (10, 12, 22, 255))
    for k in range(-2, 6):        # closed shops with shutters
        x0 = X(k * 420 - 200)
        rrect(d, (x0, Y(-760), x0 + 380 * 1.5, Y(-40)), 6, (26, 30, 44, 255))
        for j in range(14):
            line(d, [(x0 + 10, Y(-700 + j * 46)), (x0 + 380 * 1.5 - 10, Y(-700 + j * 46))], (40, 46, 62, 255), 3)
        rrect(d, (x0 + 40, Y(-820), x0 + 300, Y(-770)), 4, (30, 34, 50, 255))
    # one light on
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((X(hx_w) - 420) * K, (Y(-900)) * K, (X(hx_w) + 420) * K, (Y(60)) * K), (255, 236, 200, 34))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * K)))
    d = ImageDraw.Draw(st)
    # shiny floor + the wet trail behind the mop
    d.rectangle((0, Y(0) * K, W * K, H * K), (34, 38, 52, 255))
    d.rectangle(((X(-400)) * K, Y(0) * K, (X(hx_w + 80)) * K, (Y(0) + 40) * K), (60, 80, 110, 160))
    # bucket
    bx = X(hx_w - 230)
    rrect(d, (bx - 40, Y(-80), bx + 40, Y(0) - 10), 6, (230, 200, 60, 255))
    ell(d, bx - 30, Y(0) - 6, 8, 8, (30, 30, 30, 255))
    ell(d, bx + 30, Y(0) - 6, 8, 8, (30, 30, 30, 255))
    p = clip(MOP).pts(3.9 + s * 2.0, x0=0, floor=Y(0), scale=S * 2.0, x_lock=X(hx_w))
    person(st, p, S * 2.0, UNIFORM, "tired", s, 1, dad=True, cap=True)
    mop(ImageDraw.Draw(st), p, Y(0), 2.0)
    return p


# ---------------------------------------------------------------- 2. the warehouse
def warehouse(st, s):
    d = ImageDraw.Draw(st)
    ct = 2.3 + s * 1.7
    raw = clip(PUSH).pts(ct, x0=0, floor=0, scale=1)["hip"][0] - clip(PUSH).pts(2.3, x0=0, floor=0, scale=1)["hip"][0]
    hx_w = raw * SC
    c = (hx_w + 140, 1.8)
    X, Y = cam_xy(c)
    d.rectangle((0, 0, W * K, H * K), (14, 14, 18, 255))
    for k in range(-3, 8):      # shelves of boxes
        x0 = X(k * 360 - 300)
        for r in range(4):
            y0 = Y(-200 - r * 200)
            rrect(d, (x0, y0 - 150, x0 + 300 * 1.3 - 20, y0), 4, (90, 66, 44, 255))
            line(d, [(x0, y0 + 4), (x0 + 300 * 1.3 - 20, y0 + 4)], (60, 64, 76, 255), 8)
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).polygon([((X(hx_w) - 40) * K, 0), ((X(hx_w) + 40) * K, 0), ((X(hx_w) + 420) * K, Y(0) * K), ((X(hx_w) - 420) * K, Y(0) * K)],
                              (255, 230, 180, 40))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    d = ImageDraw.Draw(st)
    d.rectangle((0, Y(0) * K, W * K, H * K), (40, 40, 44, 255))
    p = clip(PUSH).pts(ct, x0=0, floor=Y(0), scale=S * 1.8, x_lock=X(hx_w))
    z = 1.8
    fx = max(p["hl"][0], p["hr"][0])
    rrect(d, (fx, Y(-190), fx + 200 * z, Y(0)), 6, (150, 108, 64, 255))
    rrect(d, (fx + 10, Y(-120), fx + 200 * z - 10, Y(-100)), 2, (200, 170, 110, 255))
    rrect(d, (fx + 6, Y(-190) - 150 * z * 0.8, fx + 190 * z, Y(-190)), 6, (140, 100, 60, 255))
    person(st, p, S * 1.8, UNIFORM, "determined", s, 1, dad=True, cap=True)
    return p


# ---------------------------------------------------------------- 3. the school gate
GATE_SON = 200
FRIENDS = [-80, 380, 520]
DAD_STOP = 820


def dad_gate(s, X, Y, sc):
    if s < 1.4:
        x = lerp(1300, DAD_STOP, s / 1.4)
        return clip(WALK).pts(0.3 + (s * 1.1) % 1.2, x0=0, floor=Y(0), scale=sc, x_lock=X(x), facing=-1), "neutral"
    if s < 4.6:
        return clip(IDLE).pts(0.4 + (s - 1.4) * 0.3, x0=0, floor=Y(0), scale=sc, x_lock=X(DAD_STOP), facing=-1), \
            ("neutral" if s < 3.0 else "sad" if s < 3.8 else "happy")
    x = lerp(DAD_STOP, DAD_STOP - 1500, (s - 4.6) / 2.4)
    return clip(WALK).pts(0.3 + (s * 1.1) % 1.2, x0=0, floor=Y(0), scale=sc, x_lock=X(x), facing=-1), "happy"


def gate(st, s):
    d = ImageDraw.Draw(st)
    c = (420 if s < 4.6 else lerp(420, 150, smooth(clamp((s - 4.6) / 1.5))), 1.5)
    X, Y = cam_xy(c)
    for j in range(24):     # sunset
        y0 = j * Y(0) / 24
        col = (int(lerp(40, 240, j / 23)), int(lerp(40, 140, j / 23)), int(lerp(90, 90, j / 23)))
        d.rectangle((0, y0 * K, W * K, (y0 + Y(0) / 24 + 1) * K), col + (255,))
    # school building + gate
    rrect(d, (X(-700), Y(-900), X(1500), Y(-120)), 4, (120, 70, 60, 255))
    for k in range(9):
        for r in range(3):
            rrect(d, (X(-640 + k * 240), Y(-840 + r * 230), X(-540 + k * 240), Y(-700 + r * 230)), 3, (150, 120, 90, 255))
    PW.spaced(d, X(400) * K, Y(-990) * K, "HIGH SCHOOL", font("InterDisplay-Bold.otf", int(40 * c[1] * K)), (240, 230, 210, 255), 6 * K)
    for x in range(-900, 1800, 60):
        line(d, [(X(x), Y(-300)), (X(x), Y(0))], (30, 30, 36, 255), 6)
    line(d, [(X(-900), Y(-290)), (X(1800), Y(-290))], (30, 30, 36, 255), 8)
    d.rectangle((0, Y(0) * K, W * K, H * K), (70, 70, 76, 255))
    sc = S * c[1]
    # friends
    people = []
    for i, fx in enumerate(FRIENDS):
        nm, a, b = LAUGH[i]
        if 4.1 <= s < 6.4:
            ct = a + ((s - 4.1) + i * 0.37) % (b - a)
            p = clip(nm).pts(ct, x0=0, floor=Y(0), scale=sc * 0.92, x_lock=X(fx), facing=1 if fx < GATE_SON else -1)
            ex = "laugh"
        else:
            p = clip(IDLE).pts(0.4 + s * 0.2 + i, x0=0, floor=Y(0), scale=sc * 0.92, x_lock=X(fx), facing=1 if fx < GATE_SON else -1)
            ex = "smug" if s > 2.6 else "neutral"
        person(st, p, sc * 0.92, [(70, 150, 90), (150, 70, 150), (200, 160, 60)][i], ex, s, 1 if fx < GATE_SON else -1, pack=True)
        people.append(p)
    # the son
    if s < 2.0:
        sp = clip(IDLE).pts(0.4 + s * 0.2, x0=0, floor=Y(0), scale=sc * 0.95, x_lock=X(GATE_SON))
        sf, sex = 1, "neutral" if s < 1.4 else "shocked"
    else:
        sp = clip(SAD).pts(0.7 + (s - 2.0) * 0.6, x0=0, floor=Y(0), scale=sc * 0.95, x_lock=X(GATE_SON), facing=-1)
        sf, sex = -1, "sad"
    person(st, sp, sc * 0.95, (236, 236, 240), sex, s, sf, pack=True)
    dp, dex = dad_gate(s, X, Y, sc)
    person(st, dp, sc, UNIFORM, dex, s, -1, dad=True, cap=True)
    bubble(st, s, 2.2, 3.8, "YOUR DAD IS A CLEANER?", people[1]["head"][0], people[1]["head"][1] - 50)
    return people, sp, dp


# ---------------------------------------------------------------- 4. memory: the kitchen table
def memory(st, s):
    d = ImageDraw.Draw(st)
    c = (200, 2.0)
    X, Y = cam_xy(c)
    d.rectangle((0, 0, W * K, H * K), (16, 18, 28, 255))
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((X(250) - 520) * K, (Y(-700)) * K, (X(250) + 520) * K, (Y(80)) * K), (255, 220, 160, 50))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
    d = ImageDraw.Draw(st)
    d.rectangle((0, Y(0) * K, W * K, H * K), (40, 34, 30, 255))
    # table, lamp, bills, envelope
    tx0, tx1, ty = X(150), X(430), Y(-150)
    rrect(d, (tx0, ty, tx1, ty + 18), 4, (120, 84, 54, 255))
    line(d, [(tx0 + 20, ty + 18), (tx0 + 20, Y(0))], (100, 70, 46, 255), 10)
    line(d, [(tx1 - 20, ty + 18), (tx1 - 20, Y(0))], (100, 70, 46, 255), 10)
    line(d, [(X(330), Y(-700)), (X(330), Y(-560))], (60, 60, 66, 255), 3)
    poly(d, [(X(290), Y(-560)), (X(370), Y(-560)), (X(350), Y(-600)), (X(310), Y(-600))], (230, 200, 120, 255))
    n = min(5, int(s * 2.2))
    for k in range(n):
        rrect(d, (tx0 + 60 + k * 6, ty - 8 - k * 3, tx0 + 140 + k * 6, ty - 2 - k * 3), 2, (120, 170, 110, 255))
    rrect(d, (tx1 - 170, ty - 40, tx1 - 30, ty - 2), 3, (236, 226, 200, 255))
    PW.spaced(d, (tx1 - 100) * K, (ty - 34) * K, "FOR HIS SCHOOL", font("Inter-SemiBold.otf", int(14 * c[1] * K)), (60, 50, 40, 255), 2 * K)
    p = clip(SIT).pts(4.2 + s * 0.4, x0=0, floor=Y(0), scale=S * c[1], x_lock=X(95))
    rrect(d, (X(15), p["hip"][1] + 14 * c[1], X(165), Y(0)), 6, (100, 70, 46, 255))
    person(st, p, S * c[1], UNIFORM, "tired", s, 1, dad=True, cap=False)
    return p


# ---------------------------------------------------------------- 5. graduation
STAGE_X = 0
ROWS = [(480, 0.0), (740, 0.15), (1000, 0.3)]      # x of each row, stand-up delay
DAD_ROW = (1260, 0.0)


def grad(st, s):
    d = ImageDraw.Draw(st)
    if s < 2.2:
        c = (STAGE_X + 120, 1.7)
    elif s < 4.8:
        c = (lerp(STAGE_X + 120, DAD_ROW[0] - 100, smooth(clamp((s - 2.2) / 1.3))), lerp(1.7, 1.5, smooth(clamp((s - 2.2) / 1.3))))
    else:
        k = smooth(clamp((s - 4.8) / 1.6))
        c = (lerp(DAD_ROW[0] - 100, 640, k), lerp(1.5, 0.8, k))
    X, Y = cam_xy(c)
    d.rectangle((0, 0, W * K, H * K), (14, 10, 24, 255))
    # curtains + banner
    rrect(d, (X(-500), Y(-1100), X(300), Y(-160)), 4, (110, 20, 40, 255))
    for j in range(8):
        line(d, [(X(-480 + j * 100), Y(-1100)), (X(-480 + j * 100), Y(-160))], (80, 14, 30, 255), 6)
    rrect(d, (X(-420), Y(-1020), X(260), Y(-920)), 6, (30, 24, 40, 255))
    PW.spaced(d, X(-80) * K, Y(-1000) * K, "CLASS OF 2026", font("InterDisplay-Bold.otf", int(48 * c[1] * K)), GOLD + (255,), 6 * K)
    # stage
    rrect(d, (X(-600), Y(-160), X(380), Y(0)), 4, (70, 46, 34, 255))
    d.rectangle((0, Y(0) * K, W * K, H * K), (30, 24, 30, 255))
    sc = S * c[1]
    # spotlight on the son, later on the dad
    lit_dad = smooth(clamp((s - 2.9) / 0.6))
    for lx, a in ((STAGE_X + 60, 1 - 0.5 * lit_dad), (DAD_ROW[0], lit_dad)):
        if a > 0.02:
            g = Image.new("RGBA", st.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).polygon([((X(lx) - 30) * K, 0), ((X(lx) + 30) * K, 0), ((X(lx) + 220 * c[1]) * K, Y(0) * K),
                                       ((X(lx) - 220 * c[1]) * K, Y(0) * K)], (255, 240, 200, int(60 * a)))
            st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * K)))
    d = ImageDraw.Draw(st)
    # podium + the son in his gown
    rrect(d, (X(STAGE_X + 120), Y(-360), X(STAGE_X + 220), Y(-160)), 6, (90, 60, 40, 255))
    son_floor = Y(-160)
    if s < 1.0:
        sp = clip(IDLE).pts(0.4 + s * 0.2, x0=0, floor=son_floor, scale=sc, x_lock=X(STAGE_X))
    else:
        sp = clip(POINT).pts(6.4 + min(s - 1.0, 1.6) * 0.9, x0=0, floor=son_floor, scale=sc, x_lock=X(STAGE_X))
        if s > 4.0:
            sp = blend(sp, clip(JOY).pts(0.9 + (s - 4.0) % 1.6, x0=0, floor=son_floor, scale=sc, x_lock=X(STAGE_X)), smooth(clamp((s - 4.0) / 0.4)))
    person(st, sp, sc, (40, 50, 110), "happy" if s > 3.0 else "neutral", s, 1, gown=True)
    # audience rows (facing the stage, left), then they stand
    out = []
    for r, (rx, delay) in enumerate(ROWS + [DAD_ROW]):
        for k in range(3 if r < 3 else 1):
            x = rx + k * 90 if r < 3 else rx
            dad = r == 3
            t_up = 3.7 + delay + k * 0.1 if not dad else 4.6
            if s < t_up:
                p = clip(UP).pts(0.4 + 0.1 * math.sin(s + k), x0=0, floor=Y(0), scale=sc * 0.9, x_lock=X(x), facing=-1)
            else:
                p = clip(UP).pts(min(4.2, 2.6 + (s - t_up) * 1.6), x0=0, floor=Y(0), scale=sc * 0.9, x_lock=X(x), facing=-1)
            seat = p["hip"][1] if s < t_up else clip(UP).pts(0.4, x0=0, floor=Y(0), scale=sc * 0.9, x_lock=X(x), facing=-1)["hip"][1]
            rrect(d, (X(x) - 10, seat + 10 * c[1], X(x) + 60 * c[1], Y(0)), 4, (60, 40, 50, 255))
            if dad:
                ex = "neutral" if s < 2.9 else ("cry" if s < 4.6 else "happy")
                person(st, p, sc * 0.9, UNIFORM, ex, s, -1, dad=True, cap=True)
            else:
                col = [(90, 110, 150), (150, 90, 90), (90, 140, 110)][(r + k) % 3]
                person(st, p, sc * 0.9, col, "happy" if s > 3.7 else "neutral", s, -1)
            d = ImageDraw.Draw(st)
            out.append(p)
    bubble(st, s, 0.1, 1.0, "I WANT TO THANK ONE MAN.", sp["head"][0], sp["head"][1] - 50, 32)
    bubble(st, s, 1.0, 2.4, "THAT'S MY DAD.", sp["head"][0], sp["head"][1] - 50, 38)
    return out


SCN = {"mall": mall, "warehouse": warehouse, "gate": gate, "memory": memory, "grad": grad}
CLOCK = {"mall": "3:07 AM", "warehouse": "4:52 AM"}


def frame(t):
    img = Image.new("RGBA", (W, H), (4, 5, 10, 255))
    if t >= T_END:
        v = t - T_END
        text(img, W / 2, 820, "SOME HEROES", 104, a=smooth(prog(v, 0.1, 0.4)))
        text(img, W / 2, 960, "CARRY A MOP.", 104, col=GOLD, a=smooth(prog(v, 0.7, 1.0)))
        if v < 0.12:
            img = whip(img, 1 - v / 0.12)
        return np.asarray(img.convert("RGB"))
    name = [n for n, _ in SCENES if T0[n] <= t][-1]
    s = t - T0[name]
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    res = SCN[name](st, s)
    im = st.resize((W, H), Image.LANCZOS)
    if name == "memory":       # cold blue memory
        a = np.asarray(im.convert("RGB"), np.float32)
        g = a.mean(axis=2, keepdims=True)
        a = g * np.array([0.7, 0.85, 1.15]) * 0.9 + 10
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    dd = ImageDraw.Draw(im)
    if name in CLOCK:
        PW.spaced(dd, W / 2, 120, CLOCK[name], font("InterDisplay-Bold.otf", 96), (246, 246, 250, 255), 4)
    if name == "gate" and 4.1 <= s < 6.2:
        people = res[0]
        for i, p in enumerate(people):
            hx, hy = p["head"]
            bob = 10 * math.sin(s * 14 + i * 1.7)
            PW.spaced(dd, hx, hy - 110 + bob, "HAHAHA", font("InterDisplay-Bold.otf", 40), (255, 255, 255, 255), 2)
    if name == "memory":
        text(im, W / 2, 200, "EVERY MONTH.", 80, a=smooth(prog(s, 0.3, 0.6)))
    for n_, _ in SCENES[1:]:
        if abs(t - T0[n_]) < 0.12:
            im = whip(im, 1 - abs(t - T0[n_]) / 0.12)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


MUSIC = "Bittersweet.mp3"


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 1.3, fin=0.05, fout=1.2)
    for j in range(int(SCENES[0][1] / 0.9)):     # mop swishes
        mix_in(out, noise(0.4, 4 + j, lo=300, hi=3000)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.1, 0.2), 0.2 + j * 0.9, 0.06, 0.0)
    g = T0["gate"]
    for j in range(14):                          # laughing (short bursts)
        mix_in(out, noise(0.12, 30 + j, lo=400, hi=2400)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.01, 0.06), g + 4.1 + j * 0.14, 0.12, 0.0)
    gr = T0["grad"]
    rng = np.random.default_rng(1)
    for j in range(260):                         # applause
        at = gr + 3.7 + rng.uniform(0, SCENES[-1][1] - 3.7)
        mix_in(out, noise(0.03, 100 + j, lo=800, hi=6000)[:int(0.03 * SR)] * env(int(0.03 * SR), 0.001, 0.02), at, 0.05, 0.0)
    for n_, _ in SCENES[1:]:
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), T0[n_] - 0.15, 0.1, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "cleaner"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 2.5, 5.6, 8.8, 10.8, 12.6, 14.6, 16.4, 18.2, 20.2, 22.4, 24.6, 26.6]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (240 * cols, 427 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((240, 427), Image.LANCZOS), ((j % cols) * 240, (j // cols) * 427))
        p = os.path.join(here, "cleaner", "stills.png")
        sheet.save(p)
        print(p, round(DUR, 1), T0)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
