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
SPEED = 1.0
WALK, SWEEP, RUN, TRIP, DIVE, GETUP, SAD, IDLE = ("007/07_01", "013/13_23", T.RUN, T.TRIP, T.DIVE, T.GETUP, "079/79_71",
                                                 "079/79_73")
DADC, KIDP, KIDT = (70, 78, 96), (70, 130, 210), (230, 130, 50)
# scenes (full screen, one family at a time): (who, age, scale, length)
SC = [("P", "AGE 6", 0.6, 3.2), ("T", "AGE 6", 0.6, 3.6), ("P", "AGE 18", 1.0, 4.0), ("T", "AGE 18", 1.0, 3.4),
      ("P", "", 1.0, 2.6), ("T", "", 1.0, 2.8)]
C0 = []
_t = 0.0
for _c in SC:
    C0.append(_t)
    _t += _c[3]
DUR = _t
NF = int(round(DUR / SPEED * FPS))
VW = 150.0                           # walking speed (world px / s)
SIGN = 430.0                         # the "18" sign: the dad stops here
Z0 = 0.0


def chap(t):
    i = max(j for j in range(len(SC)) if C0[j] <= t) if t < DUR else len(SC) - 1
    return i, t - C0[i]


# ---------------------------------------------------------------- poses
def walk(x, z, sc, u, speed=1.0):
    return pose3(WALK, 0.3 + (u * 1.1 * speed) % 1.2, (x, z), 0.0, sc)


def sweeping(x, z, sc, u):
    """legs walking, upper body sweeping (bent, arms low and forward)"""
    legs = walk(x, z, sc, u, 0.75)
    arms = pose3(SWEEP, 2.5 + (u * 0.9) % 6.0, (x, z), math.pi, sc)   # the capture faces -x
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


def run(x, z, sc):
    return pose3(RUN, T.RUN_A + ((x / (T.STRIDE * sc / S)) % 1.0) * T.RUN_P, (x, z), 0.0, sc)


def scene(i, u):
    """-> (dad pose, kid pose, kid expr, dad expr, falls, rocks_swept_by_x, trip rock x, events)"""
    who, age, k, dur = SC[i]
    ks, ds = S * k, S * 1.05
    z = Z0
    if i == 0:          # he sweeps every rock, his little boy walks behind on a clean road
        xd = VW * u + 140
        return sweeping(xd, z + 80, ds, u), walk(VW * u, z - 20, ks, u), "happy", "determined", 0, xd + 40, None
    if i == 1:          # he lets him fall, waits, the boy gets up on his own
        t0, dn, up = 0.9, 1.0, 0.7
        xt = VW * t0
        if u < t0:
            kp, ke, xk = walk(VW * u, z - 20, ks, u), "happy", VW * u
        elif u < t0 + dn:
            kp, ke, xk = trip_pose(u - t0, xt, z - 20, ks), ("shocked" if u - t0 < 0.5 else "cry"), xt
        elif u < t0 + dn + up:
            kp, ke, xk = getup(u - t0 - dn, up, xt, z - 20, ks), "determined", xt
        else:
            v = u - t0 - dn - up
            xk = xt + VW * v
            kp, ke = blend3(getup(up, up, xt, z - 20, ks), walk(xk, z - 20, ks, v), smooth(clamp(v / 0.2))), "happy"
        if u < t0 + 0.2:
            dp = walk(VW * u + 130, z + 80, ds, u)
        elif u < t0 + dn + up:
            dp = pose3(IDLE, 0.4 + u * 0.3, (VW * (t0 + 0.2) + 130, z + 80), math.pi, ds)      # turned back, watching
        else:
            v = u - t0 - dn - up
            dp = walk(VW * (t0 + 0.2) + 130 + VW * v, z + 80, ds, u)
        return dp, kp, ke, ("neutral" if u < t0 + dn + up else "happy"), (0 if u < t0 + 0.5 else 1), None, xt + 35
    stop = (SIGN - 140) / VW            # the dad reaches the sign
    if i in (2, 3):
        xd = min(VW * u + 140, SIGN)
        if who == "P":
            dp = sweeping(xd, z + 80, ds, u) if u < stop else pose3(SWEEP, 13.0 + u * 0.2, (SIGN, z + 80), math.pi, ds)
        else:
            dp = walk(xd, z + 80, ds, u) if u < stop else pose3(IDLE, 0.4 + u * 0.3, (SIGN, z + 80), 0.0, ds)
        t0 = stop + 1.0                 # he passes the sign and trips
        xt = VW * t0
        if u < t0:
            xk = VW * u
            return dp, walk(xk, z - 20, ks, u), ("happy" if u < stop else "nervous"), "determined", (0 if who == "P" else 37), \
                (xd + 40 if who == "P" and u < stop else (SIGN + 40 if who == "P" else None)), xt + 35
        v = u - t0
        if who == "P":                  # first fall of his life - he stays down
            kp = trip_pose(min(v, 1.0), xt, z - 20, ks)
            if v > 1.3:
                kp = blend3(kp, getup(0.3, 1.0, xt, z - 20, ks), 0.5 * math.sin(math.pi * clamp((v - 1.3) / 1.2)))
            return dp, kp, ("shocked" if v < 0.6 else "cry"), ("shocked" if v > 0.4 else "determined"), (0 if v < 0.5 else 1), SIGN + 40, xt + 35
        if v < 0.75:
            kp, ke = trip_pose(v, xt, z - 20, ks), "shocked"
        elif v < 1.3:
            kp, ke = getup(v - 0.75, 0.55, xt, z - 20, ks), "determined"
        else:
            w = v - 1.3
            xk = xt + 380 * w
            kp, ke = blend3(getup(0.55, 0.55, xt, z - 20, ks), run(xk, z - 20, ks), smooth(clamp(w / 0.2))), "happy"
        return dp, kp, ke, "happy", (37 if v < 0.5 else 38), None, xt + 35
    if i == 4:          # still down; his dad far behind at the sign
        xt = VW * (stop + 1.0)
        kp = trip_pose(1.0, xt, z - 20, ks)
        kp = blend3(kp, getup(0.3, 1.0, xt, z - 20, ks), 0.45 * math.sin(math.pi * clamp(u / 1.6)))
        dp = pose3(SWEEP, 13.0 + u * 0.2, (SIGN, z + 80), math.pi, ds)
        return dp, kp, "cry", "sad", 1, SIGN + 40, xt + 35
    # i == 5: he runs on over the rocks, hopping the big ones
    x0 = VW * (stop + 1.0) + 380 * 1.0
    xk = x0 + 420 * u
    ph = (u % 0.9) / 0.9
    if 0.3 < ph < 0.75:
        q = clamp((ph - 0.3) / 0.45)
        kp = pose3("016/16_05", lerp(1.05, 1.75, q), (xk, z - 20), 0.0, ks)
    else:
        kp = run(xk, z - 20, ks)
    dp = pose3(IDLE, 0.4 + u * 0.3, (SIGN, z + 80), 0.0, ds)
    return dp, kp, "happy", "happy", 38, None, None


# ---------------------------------------------------------------- the rocks
def rocks(i):
    rng = np.random.default_rng(10 + i)
    out = []
    for k in range(40):
        x = -400 + k * 70 + rng.uniform(-25, 25)
        out.append((x, Z0 + rng.uniform(-80, 90), rng.uniform(10, 22), int(rng.uniform(0, 1e6))))
    return out


ROCKS = [rocks(i) for i in range(len(SC))]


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


PH = [(0, 1, 3.8), (2, 3, 4.4), (4, 5, 3.6)]     # split screen: (top scene, bottom scene, length)
P0 = [sum(p[2] for p in PH[:j]) for j in range(len(PH))]
DUR = sum(p[2] for p in PH)
NF = int(round(DUR / SPEED * FPS))
PANEL = 952
CROP = 700


def phase(t):
    j = max(k for k in range(len(PH)) if P0[k] <= t) if t < DUR else len(PH) - 1
    return j, t - P0[j]


def frame_story(t):
    j, u = phase(t)
    top = panel(PH[j][0], u, t)
    bot = panel(PH[j][1], u, t)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(top, (0, 0))
    im.paste(bot, (0, H - PANEL))
    dd = ImageDraw.Draw(im)
    dd.rectangle((0, PANEL, W, H - PANEL), fill=(236, 230, 214, 255))
    for k in range(1, len(PH)):
        if abs(t - P0[k]) < 0.1:
            im = whip(im, 1 - abs(t - P0[k]) / 0.1)
    return np.asarray(im.convert("RGB"))


def panel(i, u, t):
    who, age, k, dur = SC[i]
    dp, kp, ke, de, falls, swept, trip_x = scene(i, u)
    cx = (dp["hip"][0] + kp["hip"][0]) / 2 + 30
    if i >= 2:
        cx = lerp(cx, kp["hip"][0] + 60, smooth(clamp((u - 1.3) / 1.0)) if i < 4 else 1.0)
    if i == 4:
        cx = kp["hip"][0] - 60
    yaw = 0.22 + 0.05 * math.sin(t * 0.5)
    cam = PCam((cx, 80, 0.0), yaw, 0.3, 1050, 1500, W, H, 0.62)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    ground(st, cam, t)
    items = []
    for x, z, r, seed in ROCKS[i]:
        y = 0.0
        if trip_x is not None and abs(x - trip_x) < 50:
            continue
        if swept is not None and x < swept and x > -200:
            hit = (x - 180) / VW          # when the broom got there
            v = u - hit
            if v > 0.6 or hit < 0:
                continue
            if v > 0:
                x, y, z = x + 60 * v, 300 * v - 600 * v * v, z - 420 * v
        items.append((cam.depth((x, y, z)), "rock", (x, y, z, r, seed)))
    if trip_x is not None:
        items.append((cam.depth((trip_x, 0, Z0 - 20)), "rock", (trip_x, 0.0, Z0 - 20, 26, 7)))
    if i >= 2:
        items.append((cam.depth((SIGN + 30, 0, 220)), "sign", None))
    items.append((cam.depth(dp["hip"]), "dad", (dp, DADC, de, True)))
    items.append((cam.depth(kp["hip"]), "kid", (kp, KIDP if who == "P" else KIDT, ke, False)))
    items.sort(key=lambda it: -it[0])
    for _, kind, data in items:
        d = ImageDraw.Draw(st)
        if kind == "rock":
            draw_rock(d, cam, *data)
        elif kind == "sign":       # a roadside board facing the camera
            bx, by = cam.pt((SIGN + 30, 0, 220))
            tx, ty = cam.pt((SIGN + 30, 175, 220))
            sz = cam.scale_at((SIGN + 30, 175, 220))
            line(d, [(bx, by), (tx, ty)], (120, 100, 80, 255), 8 * sz)
            rrect(d, (tx - 62 * sz, ty - 56 * sz, tx + 62 * sz, ty + 44 * sz), 8, (236, 230, 214, 255))
            PW.spaced(d, tx * K, (ty - 48 * sz) * K, "18", font("InterDisplay-Bold.otf", int(72 * sz * K)), (40, 40, 50, 255), 2 * K)
        else:
            p, col, e, dad = data
            sp, sc = person(st, cam, p, col, e, dad)
            if dad and who == "P" and swept is not None:
                broom(ImageDraw.Draw(st), cam, sp, sc)
            if dad and who == "P" and swept is None:
                pass
    # dust puff where he hits the ground
    d = ImageDraw.Draw(st)
    if trip_x is not None:
        hit = {1: 0.9, 2: (SIGN - 140) / VW + 1.0, 3: (SIGN - 140) / VW + 1.0}.get(i)
        if hit is not None:
            v = u - hit - 0.55
            if 0 <= v < 0.6:
                for k_ in range(10):
                    a = k_ * math.pi / 5
                    px, py = cam.pt((trip_x - 20 + 60 * math.cos(a) * (1 + 3 * v), 10 + 40 * v, Z0 - 20 + 40 * math.sin(a) * (1 + 3 * v)))
                    r = 14 * cam.scale_at((trip_x, 0, Z0)) * (1 + 2 * v)
                    ell(d, px, py, r, r * 0.6, (150, 130, 110, int(160 * (1 - v / 0.6))))
    im = st.resize((W, H), Image.LANCZOS).crop((0, CROP, W, CROP + PANEL))
    dd = ImageDraw.Draw(im)
    # HUD: which dad + this boy's FALLS
    col = KIDP if who == "P" else KIDT
    dd.rounded_rectangle((24, 20, W - 24, 122), 18, fill=(8, 12, 26, 235))
    dd.rounded_rectangle((40, 36, 56, 106), 6, fill=col + (255,))
    PW.spaced(dd, 400, 28, ("DAD 1" if who == "P" else "DAD 2") + ("   " + age if age else ""), font("Inter-SemiBold.otf", 26),
              (200, 206, 224, 255), 5)
    PW.spaced(dd, 400, 60, "CLEARS EVERY ROCK" if who == "P" else "LETS HIM FALL", font("InterDisplay-Bold.otf", 44),
              (246, 246, 250, 255), 2)
    PW.spaced(dd, 890, 28, "FALLS", font("Inter-SemiBold.otf", 24), (200, 206, 224, 255), 5)
    PW.spaced(dd, 890, 52, str(falls), font("InterDisplay-Bold.otf", 64), ((240, 90, 80) if (who == "P" and falls) else GOLD) + (255,), 2)
    if i == 4:
        text(im, W / 2, 760, "HE NEVER FELL.", 72, a=smooth(prog(u, 0.2, 0.5)))
        text(im, W / 2, 850, "SO HE NEVER LEARNED TO GET UP.", 46, col=(240, 110, 100), a=smooth(prog(u, 0.9, 1.2)))
    if i == 5:
        text(im, W / 2, 760, "HE FELL 38 TIMES.", 72, a=smooth(prog(u, 1.4, 1.7)))
        text(im, W / 2, 850, "SO NOTHING STOPS HIM.", 56, col=GOLD, a=smooth(prog(u, 2.0, 2.3)))
    return im


def render(i):
    return frame_story(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Eternal Hope.mp3", 244.0


def audio():
    vd = DUR / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - P0[2] / SPEED, vd), 0.0, 1.2, fin=0.3, fout=1.2)
    for j in (0, 1):             # sweep swishes (top panel)
        for k in range(int(PH[j][2] / 0.7)):
            mix_in(out, noise(0.3, 4 + k, lo=800, hi=5000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.08, 0.15),
                   (P0[j] + 0.3 + k * 0.7) / SPEED, 0.05, 0.0)
    stop = (SIGN - 140) / VW
    for th in (P0[0] + 0.9 + 0.55, P0[1] + stop + 1.55):
        mix_in(out, tone(60, 0.4, (1, 0.5), a=0.001, d=0.2), th / SPEED, 0.6, 0.0)
        mix_in(out, noise(0.25, 7, lo=100, hi=1500)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.002, 0.15), th / SPEED, 0.3, 0.0)
    for j in range(1, len(PH)):
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), P0[j] / SPEED - 0.15, 0.12, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "dads"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 1.5, 2.6, 4.4, 5.6, 6.6, 7.8, 8.6, 9.6, 10.8, 11.6]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "dads", "stills.png")
        sheet.save(p)
        print(p, "video", round(DUR / SPEED, 1), P0)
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
