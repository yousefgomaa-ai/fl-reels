#!/usr/bin/env python3
"""TWO DADS. ONE ROAD. A night road full of rocks, two lanes, one perspective camera that walks with them.
Far lane: the dad sweeps every rock out of his son's way (CMU 13_23 sweeping on a walk 07_01) - FALLS 0.
Near lane: the dad lets his son fall (trip 104_13 + 90_16, get up 140_01) and waits - FALLS 1 -> 37.
AGE 5 -> 10 -> 18 (the boys grow). At the "18" sign the dads stop; the boys go on alone over the rocks:
the swept boy falls for the first time and stays down; the other falls, gets up in a second and runs (09_01).
YOU CAN'T CLEAR HIS WHOLE ROAD. / TEACH HIM TO GET UP.

    python3 stick/dads.py --stills [t ...]   -> stick/dads/stills.png
    python3 stick/dads.py stick/two-dads.mp4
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
import track as T  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.1
WALK, SWEEP, RUN, TRIP, DIVE, GETUP, SAD, IDLE = ("007/07_01", "013/13_23", T.RUN, T.TRIP, T.DIVE, T.GETUP, "079/79_71",
                                                 "079/79_73")
ZP, ZT = 230.0, -230.0               # far lane (protect), near lane (teach)
DADC, KIDP, KIDT = (70, 78, 96), (70, 130, 210), (230, 130, 50)
CH = [("AGE 5", 4.6, 0.55, (0, 3)), ("AGE 10", 4.4, 0.75, (14, 19)), ("AGE 18", 9.6, 1.0, (37, 37))]
C0 = []
_t = 0.0
for _c in CH:
    C0.append(_t)
    _t += _c[1]
DUR = _t
NF = int(round(DUR / SPEED * FPS))
VW = 150.0                           # walking speed (world px / s)
TRIPS = {0: 1.0, 1: 0.9}             # near-lane boy trips at this chapter time (chapters 0, 1)
DOWN = {0: 1.7, 1: 0.9}              # how long he lies there before he gets up
SIGN = 520.0                         # AGE 18: the dads stop here
T_DADSTOP = SIGN / VW                # chapter time when they reach it
FALL_P, FALL_T = T_DADSTOP + 1.6, T_DADSTOP + 1.25


def chap(t):
    i = max(j for j in range(len(CH)) if C0[j] <= t) if t < DUR else len(CH) - 1
    return i, t - C0[i]


# ---------------------------------------------------------------- poses
def walk(x, z, sc, u, speed=1.0):
    return pose3(WALK, 0.3 + (u * 1.1 * speed) % 1.2, (x, z), 0.0, sc)


def sweeping(x, z, sc, u):
    """legs walking, upper body sweeping (bent, arms low and forward)"""
    legs = walk(x, z, sc, u, 0.75)
    arms = pose3(SWEEP, 2.5 + (u * 0.9) % 6.0, (x, z), 0.0, sc)
    p = dict(legs)
    d = legs["hip"] - arms["hip"]
    for j in ("neck", "head", "el", "hl", "er", "hr"):
        p[j] = arms[j] + d
    return p


def trip_pose(u, x, z, sc):
    q = pose3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), (x, z), math.pi, sc)
    if u >= 0.42:
        dv = pose3(DIVE, lerp(3.3, 3.95, clamp((u - 0.5) / 0.45)), (x, z), 0.0, sc)
        q = blend3(q, dv, smooth(clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


def getup(u, dur, x, z, sc):
    g = pose3(GETUP, lerp(1.7, 4.6, clamp(u / dur)), (x, z), 0.0, sc)
    return blend3(trip_pose(1.0, x, z, sc), g, smooth(clamp(u / 0.2)))


def near_lane(i, u):
    """(dad pose, dad x, kid pose, kid x, kid expression) for the near lane"""
    ks = S * CH[i][2]
    ds = S * 1.05
    if i < 2:
        t0 = TRIPS[i]
        dn = DOWN[i]
        up = 0.9 if i == 0 else 0.6
        xk_trip = VW * t0
        if u < t0:
            xk = VW * u
            kp, ke = walk(xk, ZT, ks, u), "happy"
        elif u < t0 + dn:
            xk = xk_trip
            kp, ke = trip_pose(u - t0, xk, ZT, ks), ("shocked" if u - t0 < 0.5 else "cry")
        elif u < t0 + dn + up:
            xk = xk_trip
            kp, ke = getup(u - t0 - dn, up, xk, ZT, ks), "determined"
        else:
            v = u - t0 - dn - up
            xk = xk_trip + VW * 1.35 * v       # jogs to catch up
            kp, ke = blend3(getup(up, up, xk, ZT, ks), pose3(RUN, T.RUN_A + ((xk / (T.STRIDE * CH[i][2])) % 1.0) * T.RUN_P,
                                                                (xk, ZT), 0.0, ks), smooth(clamp(v / 0.2))), "determined"
        # the dad: walks, stops and waits while his son is down, then walks on
        dx_stop = VW * (t0 + 0.2) + 120
        if u < t0 + 0.2:
            xd = VW * u + 120
            dp = walk(xd, ZT + 70, ds, u)
        elif u < t0 + dn + up:
            xd = dx_stop
            dp = pose3(IDLE, 0.4 + (u - t0) * 0.3, (xd, ZT + 70), math.pi, ds)       # turned back, watching him
        else:
            v = u - t0 - dn - up
            xd = dx_stop + VW * v
            dp = walk(xd, ZT + 70, ds, u)
        return dp, xd, kp, xk, ke, "neutral" if u < t0 + dn + up else "happy"
    # AGE 18
    xd = min(VW * u + 120, SIGN + 60)
    dp = walk(xd, ZT + 70, ds, u) if VW * u + 120 < SIGN + 60 else pose3(IDLE, 0.4 + u * 0.3, (SIGN + 60, ZT + 70), 0.0, ds)
    if u < FALL_T:
        xk = VW * 1.2 * u
        kp, ke = pose3(RUN, T.RUN_A + ((xk / T.STRIDE) % 1.0) * T.RUN_P, (xk, ZT), 0.0, ks) if u > T_DADSTOP else walk(xk, ZT, ks, u), "determined"
        if u <= T_DADSTOP:
            xk = VW * u
            kp = walk(xk, ZT, ks, u)
    else:
        xk0 = VW * T_DADSTOP + VW * 1.2 * (FALL_T - T_DADSTOP)
        v = u - FALL_T
        if v < 0.75:
            xk, kp, ke = xk0, trip_pose(v, xk0, ZT, ks), "shocked"
        elif v < 1.35:
            xk, kp, ke = xk0, getup(v - 0.75, 0.6, xk0, ZT, ks), "determined"
        else:
            w = v - 1.35
            xk = xk0 + 420 * w
            kp = blend3(getup(0.6, 0.6, xk0, ZT, ks), pose3(RUN, T.RUN_A + ((xk / T.STRIDE) % 1.0) * T.RUN_P, (xk, ZT), 0.0, ks),
                        smooth(clamp(w / 0.2)))
            ke = "happy"
    return dp, xd, kp, xk, ke, "happy" if u > FALL_T + 1.3 else "neutral"


def far_lane(i, u):
    ks = S * CH[i][2]
    ds = S * 1.05
    if i < 2:
        xd = VW * u + 130
        dp = sweeping(xd, ZP, ds, u)
        xk = VW * u
        kp = walk(xk, ZP, ks, u)
        return dp, xd, kp, xk, "happy", "determined"
    xd = min(VW * u + 130, SIGN + 70)
    dp = sweeping(xd, ZP, ds, u) if VW * u + 130 < SIGN + 70 else pose3(SWEEP, 13.0 + u * 0.3, (SIGN + 70, ZP), 0.0, ds)
    if u < FALL_P:
        xk = VW * u if u < T_DADSTOP else VW * T_DADSTOP + VW * 0.8 * (u - T_DADSTOP)
        kp = walk(xk, ZP, ks, u)
        ke = "happy" if u < T_DADSTOP else "nervous"
        return dp, xd, kp, xk, ke, "determined"
    xk = VW * T_DADSTOP + VW * 0.8 * (FALL_P - T_DADSTOP)
    v = u - FALL_P
    kp = trip_pose(min(v, 1.0), xk, ZP, ks)
    if v > 1.6:        # tries to lift himself... and gives up
        k = 0.5 * math.sin(math.pi * clamp((v - 1.6) / 1.4))
        kp = blend3(kp, getup(0.25, 1.0, xk, ZP, ks), k)
    return dp, xd, kp, xk, ("shocked" if v < 0.6 else "cry"), ("shocked" if v > 0.4 else "determined")


# ---------------------------------------------------------------- the rocks
def rocks(i):
    rng = np.random.default_rng(10 + i)
    out = []
    for lane, z in (("P", ZP), ("T", ZT)):
        for k in range(26):
            x = -300 + k * 90 + rng.uniform(-30, 30)
            out.append((lane, x, z + rng.uniform(-40, 40), rng.uniform(10, 22), int(rng.uniform(0, 1e6))))
    if i < 2:      # the rock he trips on
        out.append(("T", VW * TRIPS[i] + 35, ZT, 26, 7))
    else:
        out.append(("T", VW * T_DADSTOP + VW * 1.2 * (FALL_T - T_DADSTOP) + 35, ZT, 30, 7))
        out.append(("P", VW * T_DADSTOP + VW * 0.8 * (FALL_P - T_DADSTOP) + 35, ZP, 30, 8))
    return out


ROCKS = [rocks(i) for i in range(3)]


def draw_rock(d, cam, x, y, z, r, seed):
    rng = np.random.default_rng(seed)
    pts = []
    for a in np.linspace(0, math.pi, 9):
        rr = r * rng.uniform(0.75, 1.1)
        pts.append(cam.pt((x + rr * math.cos(a) * 1.3, y + rr * math.sin(a) * 0.9, z)))
    pts.append(cam.pt((x - r * 1.3, y, z)))
    poly(d, pts, (96, 100, 112, 255))
    hx, hy = cam.pt((x - r * 0.3, y + r * 0.6, z))
    sz = cam.scale_at((x, y, z))
    ell(d, hx, hy, r * 0.35 * sz, r * 0.18 * sz, (150, 156, 170, 255))


# ---------------------------------------------------------------- the world
def ground(st, cam, t):
    d = ImageDraw.Draw(st)
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    k = np.linspace(0, 1, a.shape[0])[:, None, None]
    a[:] = np.array([6, 10, 26]) * (1 - k) + np.array([34, 44, 74]) * k
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(4)
    for _ in range(140):
        ell(d, rng.uniform(0, W), rng.uniform(0, 900), 1.4, 1.4, (220, 228, 255, int(rng.uniform(60, 210))))
    mx, my = 820 - cam.yaw * 300, 300
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    pass
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
    d = ImageDraw.Draw(st)
    P = cam.pt
    # far hills (three layers)
    for j, (zz, col, amp) in enumerate(((5200, (20, 28, 50), 380), (3600, (26, 36, 62), 260), (2400, (32, 44, 72), 160))):
        pts = [P((x, amp * (0.6 + 0.4 * math.sin(x / (700 + j * 300) + j)), zz)) for x in range(-4000, 7000, 200)]
        pts += [P((7000, -50, zz)), P((-4000, -50, zz))]
        poly(d, pts, col + (255,))
    # the field and the dirt road
    poly(d, [P((-4000, 0, 2400)), P((7000, 0, 2400)), P((7000, 0, -1500)), P((-4000, 0, -1500))], (24, 34, 40, 255))
    poly(d, [P((-4000, 0, 380)), P((7000, 0, 380)), P((7000, 0, -380)), P((-4000, 0, -380))], (88, 74, 60, 255))
    line(d, [P((-4000, 0, 0)), P((7000, 0, 0))], (70, 58, 48, 255), 3)
    for zz in (-380, 380):
        line(d, [P((-4000, 0, zz)), P((7000, 0, zz))], (60, 50, 42, 255), 4)
    for j in range(160):     # grass tufts along the road
        x = -2000 + j * 60 + rng.uniform(-20, 20)
        zz = rng.choice([-1, 1]) * rng.uniform(400, 900)
        a_, b_ = P((x, 0, zz)), P((x + 6, 26, zz))
        line(d, [a_, b_], (46, 70, 52, 255), 3)


def broom(d, cam, p, sc):
    a, b = p["hl"], p["hr"]
    up, lo = (a, b) if a[1] < b[1] else (b, a)
    dx, dy = lo[0] - up[0], lo[1] - up[1]
    L = math.hypot(dx, dy) or 1.0
    dx, dy = dx / L, dy / L
    z = sc / S
    end = (lo[0] + dx * 70 * z, lo[1] + dy * 70 * z)
    line(d, [(up[0] - dx * 20 * z, up[1] - dy * 20 * z), end], (170, 120, 70, 255), 6 * z)
    nx, ny = -dy, dx
    poly(d, [(end[0] - nx * 10 * z, end[1] - ny * 10 * z), (end[0] + nx * 10 * z, end[1] + ny * 10 * z),
             (end[0] + nx * 22 * z + dx * 34 * z, end[1] + ny * 22 * z + dy * 34 * z),
             (end[0] - nx * 22 * z + dx * 34 * z, end[1] - ny * 22 * z + dy * 34 * z)], (200, 160, 80, 255))


def person(st, cam, p, col, expr, dad=False):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"]) * (math.dist(p["neck"], p["hip"]) / (104 * S) if True else 1)
    figure(st, sp, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    outfit(d, sp, col, f, legs=False)
    face(d, sp, expr, f, 0.0)
    z = sc / S
    if dad:
        hx, hy = sp["head"]
        line(d, [(hx + f * 4 * z - 9 * z, hy + 13 * z), (hx + f * 4 * z + 11 * z, hy + 13 * z)], (40, 34, 30, 255), 5 * z)
    return sp, sc


def frame_story(t, freeze_text=False):
    i, u = chap(t)
    dpN, xdN, kpN, xkN, keN, deN = near_lane(i, u)
    dpF, xdF, kpF, xkF, keF, deF = far_lane(i, u)
    cx = (xkN + xkF + xdN + xdF) / 4 + 40
    if i == 2:     # after the sign the camera stays with the boys
        cx = lerp(cx, (xkN + xkF) / 2 + 60, smooth(clamp((u - T_DADSTOP + 0.6) / 1.0)))
    if i == 2 and u > FALL_P - 0.3:
        cx = lerp(cx, xkF + 120, smooth(clamp((u - FALL_P + 0.3) / 0.8)))
    yaw = 0.18 + 0.05 * math.sin(t * 0.4)
    cam = PCam((cx, 40, 0.0), yaw, 0.72, 1050, 1500, W, H, 0.62)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    ground(st, cam, t)
    d = ImageDraw.Draw(st)
    # rocks (the far-lane ones ahead of the sweeping dad fly off the road)
    items = []
    for lane, x, z, r, seed in ROCKS[i]:
        y = 0.0
        if lane == "P":
            hit = (x - 130) / VW          # when the dad's broom reaches it
            if i == 2 and x > SIGN + 60:
                hit = 1e9
            if u > hit:
                v = u - hit
                if v > 0.6:
                    continue
                x, y, z = x + 60 * v, 300 * v - 600 * v * v, z + 420 * v
        items.append((cam.depth((x, y, z)), "rock", (x, y, z, r, seed)))
    if i == 2:
        items.append((cam.depth((SIGN + 20, 0, 470)), "sign", None))
    for nm, p, col, e, dad in (("dN", dpN, DADC, deN, True), ("kN", kpN, KIDT, keN, False), ("dF", dpF, DADC, deF, True),
                               ("kF", kpF, KIDP, keF, False)):
        items.append((cam.depth(p["hip"]), nm, (p, col, e, dad)))
    items.sort(key=lambda it: -it[0])
    heads = {}
    for _, kind, data in items:
        d = ImageDraw.Draw(st)
        if kind == "rock":
            draw_rock(d, cam, *data)
        elif kind == "sign":       # a roadside board facing the camera
            bx, by = cam.pt((SIGN + 20, 0, 470))
            tx, ty = cam.pt((SIGN + 20, 260, 470))
            sz = cam.scale_at((SIGN + 20, 260, 470))
            line(d, [(bx, by), (tx, ty)], (120, 100, 80, 255), 8 * sz)
            rrect(d, (tx - 70 * sz, ty - 60 * sz, tx + 70 * sz, ty + 50 * sz), 8, (236, 230, 214, 255))
            PW.spaced(d, tx * K, (ty - 52 * sz) * K, "18", font("InterDisplay-Bold.otf", int(80 * sz * K)), (40, 40, 50, 255), 2 * K)
            line(d, [cam.pt((SIGN + 20, 1, -380)), cam.pt((SIGN + 20, 1, 380))], (236, 230, 214, 255), 5)
        else:
            p, col, e, dad = data
            sp, sc = person(st, cam, p, col, e, dad)
            heads[kind] = (sp, sc)
            if kind == "dF" and not (i == 2 and u > T_DADSTOP + 0.4):
                broom(ImageDraw.Draw(st), cam, sp, sc)
    # thuds: dust puffs where a boy hits the ground
    for when, x, z in ((TRIPS.get(i, -9) + 0.55, VW * TRIPS.get(i, 0), ZT),
                       (FALL_T + 0.55 if i == 2 else -9, xkN, ZT), (FALL_P + 0.55 if i == 2 else -9, xkF, ZP)):
        v = u - when
        if 0 <= v < 0.6:
            for k in range(10):
                a = k * math.pi / 5
                px, py = cam.pt((x + 60 * math.cos(a) * (1 + 3 * v), 10 + 40 * v, z + 40 * math.sin(a) * (1 + 3 * v)))
                r = 14 * cam.scale_at((x, 0, z)) * (1 + 2 * v)
                ell(d, px, py, r, r * 0.6, (150, 130, 110, int(160 * (1 - v / 0.6))))
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    # HUD: the two dads + FALLS counters
    f0, f1 = CH[i][3]
    fallsT = f0 if not (i < 2 and u >= TRIPS[i] + 0.5) else f0 + 1
    if i == 0:
        fallsT = 0 if u < TRIPS[0] + 0.5 else 1
    if i == 1:
        fallsT = 14 if u < TRIPS[1] + 0.5 else 15
    if i == 2:
        fallsT = 37 if u < FALL_T + 0.5 else 38
    fallsP = 1 if (i == 2 and u >= FALL_P + 0.5) else 0
    for row, (lab, sub, n, col) in enumerate((("DAD 1", "CLEARS EVERY ROCK", fallsP, KIDP), ("DAD 2", "LETS HIM FALL", fallsT, KIDT))):
        y = 40 + row * 120
        dd.rounded_rectangle((30, y, W - 30, y + 104), 18, fill=(8, 12, 26, 255))
        dd.rounded_rectangle((44, y + 18, 60, y + 86), 6, fill=col + (255,))
        PW.spaced(dd, 420, y + 12, lab, font("Inter-SemiBold.otf", 26), (200, 206, 224, 255), 5)
        PW.spaced(dd, 420, y + 46, sub, font("InterDisplay-Bold.otf", 40), (246, 246, 250, 255), 2)
        PW.spaced(dd, 880, y + 12, "FALLS", font("Inter-SemiBold.otf", 24), (200, 206, 224, 255), 5)
        PW.spaced(dd, 880, y + 36, str(n), font("InterDisplay-Bold.otf", 60), ((240, 90, 80) if (row == 0 and n) else GOLD) + (255,), 2)
    PW.spaced(dd, W / 2, 300, CH[i][0], font("InterDisplay-Bold.otf", 84), (246, 246, 250, 255), 6)
    if i == 2 and u > T_DADSTOP - 0.2 and not freeze_text:
        a = smooth(prog(u, T_DADSTOP - 0.2, T_DADSTOP + 0.2)) * (1 - smooth(prog(u, FALL_T - 0.3, FALL_T)))
        if a > 0.01:
            text(im, W / 2, 470, "NOW HE WALKS ALONE.", 64, a=a)
    if i == 2 and u > FALL_P + 2.0:
        text(im, W / 2, 440, "YOU CAN'T CLEAR HIS WHOLE ROAD.", 44, a=smooth(prog(u, FALL_P + 2.0, FALL_P + 2.3)))
        text(im, W / 2, 530, "TEACH HIM TO GET UP.", 80, col=GOLD, a=smooth(prog(u, FALL_P + 2.6, FALL_P + 2.9)))
    for j in (1, 2):
        if abs(t - C0[j]) < 0.12:
            im = whip(im, 1 - abs(t - C0[j]) / 0.12)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame_story(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Eternal Hope.mp3", 244.0


def audio():
    vd = DUR / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    payoff = (C0[2] + FALL_P + 2.0) / SPEED
    put(out, track(MUSIC, HIT - payoff, vd), 0.0, 1.2, fin=0.3, fout=1.2)
    for i in range(2):           # sweep swishes
        for k in range(int(CH[i][1] / 0.7)):
            mix_in(out, noise(0.3, 4 + k, lo=800, hi=5000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.08, 0.15),
                   (C0[i] + 0.3 + k * 0.7) / SPEED, 0.05, 0.0)
    thuds = [C0[0] + TRIPS[0] + 0.55, C0[1] + TRIPS[1] + 0.55, C0[2] + FALL_T + 0.55, C0[2] + FALL_P + 0.55]
    for th in thuds:
        mix_in(out, tone(60, 0.4, (1, 0.5), a=0.001, d=0.2), th / SPEED, 0.6, 0.0)
        mix_in(out, noise(0.25, 7, lo=100, hi=1500)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.002, 0.15), th / SPEED, 0.3, 0.0)
    for j in (1, 2):
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), C0[j] / SPEED - 0.15, 0.12, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "dads"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 1.7, 3.2, 5.5, 6.4, 8.5, 10.0, 13.4, 14.3, 15.4, 16.0]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "dads", "stills.png")
        sheet.save(p)
        print(p, "story", round(DUR, 1), "video", round(DUR / SPEED, 1), C0, "dadstop", round(T_DADSTOP, 2))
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
