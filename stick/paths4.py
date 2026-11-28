#!/usr/bin/env python3
"""WHO MAKES IT? - Lazy / Overthinker / Doer, together on one screen, in 4 situations:
THE WALL (jump to the ledge), THE ROCK (dig), THE RACE (fall), THE STAIRS. DAY counter 1 -> 1000.
All motion is CMU motion capture.

    python3 stick/paths4.py --stills [t ...]   -> stick/paths4/stills.png
    python3 stick/paths4.py stick/who-makes-it.mp4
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
import hq  # noqa
import gold4 as G  # noqa
from compare import ell, line, rrect, poly, figure, place, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, outfit, S, GOLD  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import whip  # noqa
from track import RUN, RUN_A, RUN_P, STRIDE, TRIP, DIVE, GETUP  # noqa

FPS, SR = 30, 44100
WHO = ["LAZY", "OVERTHINKER", "DOER"]
COL = {"LAZY": (120, 128, 140), "OVERTHINKER": (70, 130, 200), "DOER": None}
TCOL = {"LAZY": (200, 204, 214), "OVERTHINKER": (150, 190, 240), "DOER": (246, 200, 90)}
SCARF = (214, 44, 44)
JUMP, CLIMB, WALK, UPSET, HAPPY = "014/14_07", "013/13_35", "007/07_01", "079/79_74", "079/79_69"
GROUND = {"head": (-6, -142), "neck": (-8, -102), "el": (18, -62), "hl": (36, -84), "er": (12, -56),
          "hr": (30, -80), "kl": (42, -34), "fl": (84, -2), "kr": (38, -30), "fr": (80, 0)}
SAD_SIT = {"head": (20, -112), "neck": (6, -96), "el": (40, -70), "hl": (36, -104), "er": (34, -66),
           "hr": (28, -102), "kl": (46, -40), "fl": (60, 0), "kr": (40, -38), "fr": (52, 2)}

SCENES = [("THE WALL", 5.2, 120), ("THE ROCK", 6.0, 365), ("THE RACE", 5.6, 640), ("THE STAIRS", 5.0, 1000)]
T0 = []
_t = 0.0
for _n, _d, _ in SCENES:
    T0.append(_t)
    _t += _d
T_END = _t
DUR = T_END + 2.8
NF = int(round(DUR * FPS))
TOP, BH, GAP = 330, 520, 10


def band_y(j):
    return TOP + j * (BH + GAP)


# ---------------------------------------------------------------- people
def draw_person(st, p, who, sc, expr, t, tool=None, facing=None):
    figure(st, p, sc, light=(0.4, -0.9))
    dd = ImageDraw.Draw(st)
    f_ = facing or (1 if p["head"][0] >= p["neck"][0] else -1)
    if COL[who]:
        outfit(dd, p, COL[who], f_, legs=False)
    face(dd, p, expr, f_, t)
    z = sc / S
    hx, hy = p["head"]
    if who == "LAZY":
        line(dd, [(hx - 20 * z, hy - 30 * z), (hx + 22 * z, hy - 34 * z)], (90, 96, 108, 255), 10 * z)
    if who == "DOER":
        nx, ny = p["neck"]
        ell(dd, nx, ny + 2, 21 * z, 11 * z, SCARF + (255,))
        poly(dd, [(nx, ny), (nx - f_ * 44 * z, ny + 26 * z), (nx - f_ * 30 * z, ny + 40 * z)], SCARF + (255,))
    if tool == "phone":
        q = p["hr"]
        rrect(dd, (q[0] - 8 * z, q[1] - 26 * z, q[0] + 10 * z, q[1] + 4 * z), 3, (20, 20, 26, 255))
        rrect(dd, (q[0] - 5 * z, q[1] - 22 * z, q[0] + 7 * z, q[1]), 2, (140, 190, 255, 255))


def sky(d, w, h, horizon):
    d.rectangle((0, 0, w * K, h * K), (8, 11, 24, 255))
    rng = np.random.default_rng(5)
    for _ in range(int(40 * w / 1080)):
        ell(d, rng.uniform(0, w), rng.uniform(0, horizon * 0.8), 1.6, 1.6, (200, 210, 240, 140))


def glow(st, x, y, r, col, a):
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((x - r) * K, (y - r * 0.6) * K, (x + r) * K, (y + r * 0.6) * K), col + (a,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(r * K * 0.3)))


# ---------------------------------------------------------------- 1. THE WALL
WALL_X, WALL_H = 330, 380          # wall face (world), height in S-units; the jump's hands reach ~335
J_A, J_B, J_PEAK = 12.95, 13.95, 13.5


def wall_plan(who):
    if who == "LAZY":
        return 2, 1.8
    if who == "OVERTHINKER":
        return 4, 3.6
    return 5, 4.4                  # jumps, the moment he grabs it


def wall_band(st, who, s, w, h):
    d = ImageDraw.Draw(st)
    z = 0.62
    cx = 330
    def X(x):
        return w / 2 + (x - cx) * z
    floor = h * 0.9
    sc = S * z
    sky(d, w, h, floor)
    d.rectangle((0, floor * K, w * K, h * K), (30, 26, 30, 255))
    top = floor - WALL_H * sc
    d.rectangle((X(WALL_X) * K, top * K, w * K, floor * K), (70, 62, 66, 255))
    for r in range(8):
        yy = top + r * 48 * sc
        for c in range(6):
            xx = X(WALL_X) + c * 90 * sc + (45 * sc if r % 2 else 0)
            rrect(d, (xx + 3, yy + 3, xx + 86 * sc, yy + 44 * sc), 3, (82, 72, 76, 255))
    d.rectangle((X(WALL_X) * K, top * K, w * K, (top + 10 * sc) * K), (120, 110, 112, 255))
    njump, t_end = wall_plan(who)
    hx = X(WALL_X - 120)
    expr, tool = "determined", None
    if s < t_end:
        ph = (s % 0.9) / 0.9
        p = clip(JUMP).pts(J_A + (J_B - J_A) * ph, x0=0, floor=floor, scale=sc, x_lock=hx)
        if who == "LAZY":
            expr = "tired"
    elif who == "LAZY":
        k = smooth(clamp((s - t_end) / 0.4))
        p = blend(clip(JUMP).pts(J_B, x0=0, floor=floor, scale=sc, x_lock=hx), place(GROUND, (hx - 70 * z, floor - 4 * sc), 1, sc), k)
        expr, tool = "tired", ("phone" if k > 0.6 else None)
    elif who == "OVERTHINKER":
        v = s - t_end
        if v < 0.7:
            p = clip(UPSET).pts(2.2 + v * 1.4, x0=0, floor=floor, scale=sc, x_lock=hx)
        else:
            p = clip(WALK).pts(0.3 + ((v - 0.7) * 1.1) % 1.2, x0=0, floor=floor, scale=sc, x_lock=hx - (v - 0.7) * 160 * z, facing=-1)
        expr = "sad"
    else:
        v = s - t_end
        pk = clip(JUMP).pts(J_PEAK, x0=0, floor=floor, scale=sc, x_lock=hx)
        hand = min(pk["hl"][1], pk["hr"][1])
        if v < 0.35:          # hands lock on the ledge, he pulls himself up
            k = smooth(v / 0.35)
            p = {j: (x + (X(WALL_X + 60) - hx) * k, y + (top - hand) - 1.0 * (WALL_H * sc - 30) * k * 0.0) for j, (x, y) in pk.items()}
            up = (top - (floor - 0)) * k
            p = {j: (x, y + up * 0.0) for j, (x, y) in p.items()}
            p = {j: (x, y - (WALL_H * sc * 0.75) * k) for j, (x, y) in p.items()}
        else:
            p = clip(HAPPY).pts(0.9 + (v - 0.35) % 1.6, x0=0, floor=top + 2, scale=sc, x_lock=X(WALL_X + 80))
            expr = "happy"
            glow(st, X(WALL_X + 80), top, 300, (255, 210, 120), 60)
    if who == "DOER" and s >= t_end - 0.05 and s < t_end + 0.35:
        expr = "determined"
    draw_person(st, p, who, sc, expr, s, tool)
    return p


# ---------------------------------------------------------------- 2. THE ROCK (gold4 tunnels)
ROCK_U = {"LAZY": (0.4, 0.66), "OVERTHINKER": (2.2, 0.70), "DOER": (2.2, 1.2)}


def rock_band(st, who, s, w, h):
    d = ImageDraw.Draw(st)
    u0, r = ROCK_U[who]
    u = min(u0 + s * r, G.SEG[[n for n, _ in G.SEG].index(who)][1] - 0.01)
    z0, cx, cy = G.follow_cam(who, u)
    cam = (z0 * 0.58, cx, -170)
    G.earth(d, cam, (w, h), surface=False)
    return G.tunnel(st, d, who, u, cam, (w, h))


def rock_u(who, s):
    u0, r = ROCK_U[who]
    return u0 + s * r


# ---------------------------------------------------------------- 3. THE RACE
V = 640.0                          # run speed (world px / s)
RACE = {   # trip time, (get-up start, run again) or None
    "LAZY": None, "OVERTHINKER": (1.9, None), "DOER": (1.5, (2.3, 3.2))}
FINISH = 2350


def race_x(who, s):
    if who == "LAZY":     # runs, slows to a walk, stops
        a = min(s, 1.4) * V
        v = clamp(s - 1.4, 0, 1.4)
        return a + V * (v - v * v / 2.8)
    trip, up = RACE[who]
    x = min(s, trip) * V + V * 0.35 * smooth(clamp((s - trip) / 0.6)) * 0.6
    if up and s > up[1]:
        x += (s - up[1]) * V * 1.08
    return x


def race_pose(who, s, hx, floor, sc):
    dist = race_x(who, s)
    runp = clip(RUN).pts(RUN_A + ((dist / STRIDE) % 1.0) * RUN_P, x0=0, floor=floor, scale=sc, x_lock=hx)
    if who == "LAZY":
        if s < 1.4:
            return runp, "tired"
        if s < 2.8:
            wk = clip(WALK).pts(0.3 + ((s - 1.4) * 1.1) % 1.2, x0=0, floor=floor, scale=sc, x_lock=hx)
            return blend(runp, wk, smooth(clamp((s - 1.4) / 0.3))), "tired"
        k = smooth(clamp((s - 2.8) / 0.4))
        return blend(clip(WALK).pts(0.3, x0=0, floor=floor, scale=sc, x_lock=hx),
                     place(GROUND, (hx - 70 * sc / S, floor - 4 * sc), 1, sc), k), "tired"
    trip, up = RACE[who]
    if s < trip - 0.05:
        return runp, "determined"
    T1 = trip + 0.5
    u = clamp((s - (trip - 0.05)) / 0.55)
    p = blend(runp, clip(TRIP).pts(lerp(0.62, 1.18, u), x0=0, floor=floor, scale=sc, x_lock=hx), smooth(clamp((s - trip + 0.05) / 0.13)))
    if s >= T1 - 0.08:
        u2 = clamp((s - T1) / 0.4)
        dv = clip(DIVE).pts(lerp(3.3, 3.95, u2), x0=0, floor=floor, scale=sc, x_lock=hx, facing=-1)
        p = blend(p, dv, smooth(clamp((s - T1 + 0.08) / 0.16)))
    if s > trip + 0.3:    # body on the track
        low = max(y for _, y in p.values()) + 9 * sc / S
        k = smooth(clamp((s - trip - 0.3) / 0.3))
        if up:
            k *= 1 - smooth(clamp((s - up[0] - 0.2) / 0.3))
        p = {j: (x, y + (floor - low) * k) for j, (x, y) in p.items()}
    expr = "sad" if who == "OVERTHINKER" else "determined"
    if up and s >= up[0] - 0.1:
        uu = clamp((s - up[0]) / (up[1] - up[0]))
        gp = clip(GETUP).pts(lerp(1.7, 4.6, uu), x0=0, floor=floor, scale=sc, x_lock=hx, facing=-1)
        p = blend(p, gp, smooth(clamp((s - up[0] + 0.1) / 0.25)))
        if s >= up[1] - 0.1:
            p = blend(p, runp, smooth(clamp((s - up[1] + 0.1) / 0.25)))
        fx = race_x(who, s)
        if fx > FINISH + 60:
            hp = clip(HAPPY).pts(0.9 + (s % 1.6), x0=0, floor=floor, scale=sc, x_lock=hx)
            p = blend(p, hp, smooth(clamp((fx - FINISH - 60) / 300)))
            expr = "happy"
    return p, expr


def race_band(st, who, s, w, h):
    d = ImageDraw.Draw(st)
    z = 0.85
    hxw = race_x(who, s)
    cx = hxw + 140
    def X(x):
        return w / 2 + (x - cx) * z
    floor = h * 0.8
    sc = S * z
    sky(d, w, h, floor - 120)
    d.rectangle((0, (floor - 120) * K, w * K, (floor - 30) * K), (16, 18, 30, 255))    # stands
    rng = np.random.default_rng(2)
    for x in range(-400, 3600, 26):
        if -50 < X(x) < w + 50:
            sh = int(rng.uniform(26, 44))
            ell(d, X(x), floor - 90 + (x % 3) * 18, 8, 9, (sh, sh, sh + 8, 255))
    d.rectangle((0, (floor - 30) * K, w * K, h * K), (120, 46, 40, 255))
    line(d, [(0, floor + 26), (w, floor + 26)], (230, 220, 210, 160), 2)
    line(d, [(0, floor - 28), (w, floor - 28)], (230, 220, 210, 160), 2)
    for m in range(0, 3600, 300):
        if -20 < X(m) < w + 20:
            line(d, [(X(m), floor - 28), (X(m) - 20, floor + 26)], (230, 220, 210, 90), 2)
    if who == "DOER":
        fx = X(FINISH)
        if -40 < fx < w + 40:
            for k in range(8):
                rrect(d, (fx - 6, floor - 30 + k * 7, fx + 6, floor - 23 + k * 7), 1, ((255, 255, 255) if k % 2 else (20, 20, 20)) + (255,))
            if race_x(who, s) < FINISH:
                line(d, [(fx, floor - 150), (fx, floor - 70)], (255, 255, 255, 230), 3)
    hx = X(hxw)
    p, expr = race_pose(who, s, hx, floor, sc)
    tool = "phone" if (who == "LAZY" and s > 3.1) else None
    draw_person(st, p, who, sc, expr, s, tool)
    return p


# ---------------------------------------------------------------- 4. THE STAIRS
C_A, C_B = 2.1, 4.2                # one loop = 3 steps
STEP_H = 25.7                      # per step, in S-units/S (pixels at scale 1)
TREAD = 44
NSTEP = 9
LOOP = 1.25                        # seconds per 3 steps on screen


def climb_pose(n_loops, floor, sc, base_x):
    """pose after n_loops (float) of 3-step climbing, starting on the floor"""
    i = int(n_loops)
    ph = n_loops - i
    p = clip(CLIMB).pts(C_A + (C_B - C_A) * ph, x0=0, floor=floor, scale=sc, x_lock=0)
    p = {j: (x, y - i * 3 * STEP_H * sc) for j, (x, y) in p.items()}
    rise = (floor - max(p["fl"][1], p["fr"][1])) / (STEP_H * sc)
    dx = base_x + rise * TREAD * sc / S * S
    return {j: (x + dx, y) for j, (x, y) in p.items()}, rise


def stairs_band(st, who, s, w, h):
    d = ImageDraw.Draw(st)
    z = 0.78
    sc = S * z
    floor0 = h * 0.92
    x0 = w * 0.26
    sky(d, w, h, h)
    d.rectangle((0, floor0 * K, w * K, h * K), (30, 26, 30, 255))
    stepx = TREAD * sc
    stepy = STEP_H * sc
    for k in range(NSTEP):
        x = x0 + 40 * sc + k * stepx
        y = floor0 - (k + 1) * stepy
        d.rectangle((x * K, y * K, (x0 + 40 * sc + NSTEP * stepx + 200) * K, (y + stepy) * K + 1), (86, 78, 84, 255))
        line(d, [(x, y), (x + stepx, y)], (130, 120, 124, 255), 3)
    topx = x0 + 40 * sc + NSTEP * stepx
    topy = floor0 - NSTEP * stepy
    glow(st, topx + 60, topy - 60, 260, (255, 214, 120), 70 if who == "DOER" else 30)
    d = ImageDraw.Draw(st)
    line(d, [(topx + 120, topy), (topx + 120, topy - 120)], (200, 200, 210, 255), 3)
    poly(d, [(topx + 120, topy - 120), (topx + 175, topy - 106), (topx + 120, topy - 92)], (255, 200, 60, 255))
    expr, tool = "determined", None
    if who == "LAZY":
        n = min(s / LOOP, 0.34)
        p, _ = climb_pose(n, floor0, sc, x0)
        if s > 0.55:
            k = smooth(clamp((s - 0.55) / 0.4))
            hx = p["hip"][0]
            p = blend(p, place(GROUND, (hx - 40 * z, floor0 - stepy - 4 * sc), 1, sc), k)
            tool = "phone" if k > 0.6 else None
        expr = "tired"
    elif who == "OVERTHINKER":
        n = min(s / LOOP, 4 / 3)
        p, _ = climb_pose(n, floor0, sc, x0)
        if s > 4 / 3 * LOOP + 0.5:
            k = smooth(clamp((s - 4 / 3 * LOOP - 0.5) / 0.4))
            hx = p["hip"][0]
            p = blend(p, place(SAD_SIT, (hx - 10 * z, floor0 - 4 * stepy - 4 * sc), 1, sc), k)
            expr = "sad"
    else:
        n = min(s / LOOP * 1.0, 3.0)
        p, _ = climb_pose(n, floor0, sc, x0)
        if n >= 3.0:
            v = s - 3 * LOOP
            k = smooth(clamp(v / 0.3))
            hp = clip(HAPPY).pts(0.9 + v % 1.6, x0=0, floor=topy, scale=sc, x_lock=p["hip"][0] + 30 * k)
            p = blend(p, hp, k)
            expr = "happy"
    draw_person(st, p, who, sc, expr, s, tool)
    return p


BANDS = [wall_band, rock_band, race_band, stairs_band]


def scene_at(t):
    i = max(j for j in range(4) if T0[j] <= t) if t < T_END else 3
    return i, t - T0[i]


def day_at(t):
    if t >= T_END:
        return 1000
    i, s = scene_at(t)
    a = 1 if i == 0 else SCENES[i - 1][2]
    return int(lerp(a, SCENES[i][2], clamp(s / SCENES[i][1])))


def render_scene(i, s, img, labels=True):
    for j, who in enumerate(WHO):
        st = Image.new("RGBA", (W * K, BH * K), (0, 0, 0, 255))
        p = BANDS[i](st, who, s, W, BH)
        pn = st.resize((W, BH), Image.LANCZOS)
        img.alpha_composite(pn, (0, band_y(j)))
        dd = ImageDraw.Draw(img)
        if labels:
            PW.spaced(dd, 130, band_y(j) + 18, who, font("Inter-SemiBold.otf", 30), TCOL[who] + (255,), 5)
        yield who, p


BUB = {   # scene: who -> (from, to, text)
    0: {"LAZY": (2.2, 3.8, "TOO HIGH."), "OVERTHINKER": (3.7, 4.6, "IT'S IMPOSSIBLE.")},
    1: {"LAZY": (3.0, 4.6, "TOO HARD."), "OVERTHINKER": (3.6, 4.8, "WHAT IF IT WON'T BREAK?")},
    2: {"LAZY": (3.2, 4.6, "WHY RUN?"), "OVERTHINKER": (2.6, 4.0, "I KNEW IT.")},
    3: {"LAZY": (1.2, 2.6, "LATER."), "OVERTHINKER": (2.4, 3.8, "TOO FAR.")},
}


def frame(t):
    img = Image.new("RGBA", (W, H), (4, 5, 10, 255))
    dd = ImageDraw.Draw(img)
    if t < T_END:
        i, s = scene_at(t)
        heads = {}
        for who, p in render_scene(i, s, img):
            heads[who] = p["head"]
        import race as R
        for j, who in enumerate(WHO):
            b = BUB[i].get(who)
            if b:
                R.bubble(img, s, b[0], b[1], b[2], 220, (band_y(j) + 170) / 2, size=30)
        dd = ImageDraw.Draw(img)
        PW.spaced(dd, W / 2, 40, SCENES[i][0], font("InterDisplay-Bold.otf", 70), (246, 246, 250, 255), 8)
        PW.spaced(dd, W / 2, 150, "DAY", font("Inter-SemiBold.otf", 28), (190, 196, 214, 255), 6)
        PW.spaced(dd, W / 2, 186, str(day_at(t)), font("InterDisplay-Bold.otf", 100), GOLD + (255,), 2)
        if i == 0 and s < 1.2:
            a = 1 - smooth(clamp((s - 0.8) / 0.4))
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            od.rectangle((0, 0, W, 320), (4, 5, 10, int(255 * a)))
            img.alpha_composite(ov)
            text(img, W / 2, 140, "WHO MAKES IT?", 92, a=a)
        for j in range(1, 4):
            if abs(t - T0[j]) < 0.12:
                img = whip(img, 1 - abs(t - T0[j]) / 0.12)
        if i == 1 and 0 <= rock_u("DOER", s) - G.chops_done("DOER", 99)[1][-1] < 0.25:
            img.alpha_composite(Image.new("RGBA", img.size, (255, 220, 140, 90)))
        return np.asarray(img.convert("RGB"))
    # the end: all four, the doer on top in each
    v = t - T_END
    tw, th = 540, 760
    for i in range(4):
        tile = end_tile(i)
        img.alpha_composite(tile.resize((tw, th), Image.LANCZOS), ((i % 2) * tw, 390 + (i // 2) * (th + 10)))
    dd = ImageDraw.Draw(img)
    for i in range(4):
        PW.spaced(dd, (i % 2) * tw + tw / 2, 400 + (i // 2) * (th + 10), SCENES[i][0], font("Inter-SemiBold.otf", 26), (246, 246, 250, 255), 5)
    text(img, W / 2, 130, "SAME START.", 92, a=smooth(prog(v, 0.5, 0.8)))
    text(img, W / 2, 250, "DIFFERENT END.", 92, col=GOLD, a=smooth(prog(v, 1.0, 1.3)))
    if v < 0.12:
        img = whip(img, 1 - v / 0.12)
    return np.asarray(img.convert("RGB"))


_TILE = {}


def end_tile(i):
    if i not in _TILE:
        im = Image.new("RGBA", (W, 3 * BH + 2 * GAP + TOP), (4, 5, 10, 255))
        for _ in render_scene(i, SCENES[i][1] - 0.02, im, labels=False):
            pass
        _TILE[i] = im.crop((0, TOP, W, im.size[1]))
    return _TILE[i]


def render(i):
    return frame(i / FPS).tobytes()


MUSIC, HIT = "Rynos Theme.mp3", 53.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    start = HIT - (T_END + 0.1)
    put(out, track(MUSIC, start, DUR), 0.0, 1.4, fin=0.02, fout=1.0)
    thud = lambda at, g: mix_in(out, tone(70, 0.25, (1, 0.5), a=0.002, d=0.12), at, g, 0.0)   # noqa
    # wall jumps (landings)
    for who in WHO:
        nj, te = wall_plan(who)
        for k in range(int(te / 0.9) + 1):
            if k * 0.9 + 0.75 < te:
                thud(k * 0.9 + 0.75, 0.15)
    mix_in(out, tone(880, 0.6, (1, 2), a=0.002, d=0.5), wall_plan("DOER")[1] + 0.35, 0.08, 0.0)
    # rock
    for who in ["OVERTHINKER", "DOER"]:
        u0, r = ROCK_U[who]
        for kind, a, d in G.PLAN[who]:
            if kind == "chop":
                uu = a + d * (G.CHOP_HIT - G.CHOP_A) / (G.CHOP_B - G.CHOP_A)
                at = T0[1] + (uu - u0) / r
                if T0[1] <= at < T0[2]:
                    mix_in(out, tone(1900, 0.4, (1, 0.5, 0.3), a=0.001, d=0.14), at, 0.08, 0.0)
    g = T0[1] + (G.chops_done("DOER", 99)[1][-1] - ROCK_U["DOER"][0]) / ROCK_U["DOER"][1]
    mix_in(out, noise(0.8, 4, lo=60, hi=3000)[:int(0.8 * SR)] * env(int(0.8 * SR), 0.002, 0.5), g, 0.4, 0.0)
    for k, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.5, (1, 2), a=0.002, d=0.4), g + 0.1 + k * 0.07, 0.06, 0.0)
    # race falls
    for who in ["OVERTHINKER", "DOER"]:
        thud(T0[2] + RACE[who][0] + 0.75, 0.3)
    for j in range(1, 4):
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), T0[j] - 0.15, 0.12, 0.0)
    mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), T_END - 0.15, 0.12, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "paths4"), exist_ok=True)
    if "--stills" in sys.argv:
        if "--big" in sys.argv:
            t = float(sys.argv[-1])
            Image.fromarray(frame(t)).resize((540, 960)).save(os.path.join(here, "paths4", "big.png"))
            return
        ts = [float(a) for a in sys.argv[2:]] or [0.3, 2.6, 4.9, 6.5, 9.0, 10.7, 12.0, 13.6, 15.6, 16.9, 18.6, 21.6, 23.5]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (220 * cols, 391 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((220, 391), Image.LANCZOS), ((j % cols) * 220, (j // cols) * 391))
        p = os.path.join(here, "paths4", "stills.png")
        sheet.save(p)
        print(p, round(DUR, 1), T0)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out],
                         stdin=subprocess.PIPE)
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
