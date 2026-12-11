#!/usr/bin/env python3
"""9-5 JOB vs BUSINESS WITH YOUR BRO - seven fast scenes, all in 3D, one look, the twist in the last 2 s.

Glossy capsule figures (like the plank reel) with eyes, a mouth and brows; YOU wears a gold tie, BRO a blue one; the
9-5 crowd is the same figure in grey with briefcases. Every scene: a warm key light, floor shadows, a vignette.

1 FORK    100+ people walk to the bright 9-5 JOB road; YOU and BRO take the dark BUSINESS road and drop the briefcases.
2 BENCH   broke on a bench under a street lamp, one pizza slice between them. BANK $12.
3 FENCE   the 9-5 crowd behind a fence laughs and points: LOSERS!
4 DOORS   BANK / INVESTOR / CORP: NO. NO. the third door knocks him back. REJECTED 0 -> 47.
5 RAIN    MOM: COME BACK. GET A JOB. He falls. BRO comes back: I GOT YOU. He gets up.
6 RUN     they run and leap the walls NO MONEY / DOUBT / FEAR into the dawn. DAY 1 -> 1000.
7 TOWER   the camera rises up a glass tower: YOU & BRO INC. The same crowd walks in to work.
THEY LAUGHED AT US. / NOW THEY WORK FOR US.

Motion (all CMU): walk 07_01, sit 13_04, laugh 79_70 / 14_18 / 13_14, point 18_11, knocked back 90_18, sad 79_71,
fall on face 90_16, get up 140_01, run 09_01, running leap 49_04, joy 79_69, idle 79_73.

    python3 stick/biz.py --stills [t ...]   -> stick/biz/stills.png   (t = video seconds)
    python3 stick/biz.py stick/job-vs-business.mp4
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
import plank as PK  # noqa  (capsule + sphere renderer)
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "biz"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "9-5 Job vs Business With Your Bro: Who Wins? 🚀 #shorts"

WALK, WALK_A, WALK_P, STRIDE = "007/07_01", 0.3, 1.2, 216.0
RUN, RUN_A, RUN_P, RSTRIDE = "009/09_01", 0.30, 0.742, 430.0
SIT = "013/13_04"
LAUGHS = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)]
POINT, KOF, SAD, DIVE, GETUP, JOY, IDLE = "018/18_11", "090/90_18", "079/79_71", "090/90_16", "140/140_01", "079/79_69", "079/79_73"
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05
YOU_TIE, BRO_TIE = (236, 176, 40), (50, 140, 230)
WHITE, GREY = (226, 228, 234), (150, 152, 160)
RED = (235, 70, 60)

SC_ = [("fork", 0.0, 3.4), ("bench", 3.4, 6.8), ("fence", 6.8, 10.2), ("doors", 10.2, 13.6), ("rain", 13.6, 17.6),
       ("run", 17.6, 21.8), ("tower", 21.8, 24.8)]
STORY_END = SC_[-1][2]
END_T = 22.75


def scene_of(s):
    for nm, a, b in SC_:
        if s < b:
            return nm, s - a, b - a
    nm, a, b = SC_[-1]
    return nm, s - a, b - a


def blendp(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return blend3(a, b, k)


# ---------------------------------------------------------------- poses (3D, y up)
def P3(name, t, x, z, hd):
    return pose3(name, t, (x, z), hd, S)


def walk3(dist, x, z, hd):
    return P3(WALK, WALK_A + ((dist / STRIDE) % 1.0) * WALK_P, x, z, hd)


def run3(dist, x, z, hd=0.0):
    return P3(RUN, RUN_A + ((dist / RSTRIDE) % 1.0) * RUN_P, x, z, hd)


def loop3(name, a, b, tt, x, z, hd, O=0.25):
    T = b - a
    L = T - O
    tau = tt % L
    p = P3(name, a + tau, x, z, hd)
    if tau < O:
        p = blend3(P3(name, a + L + tau, x, z, hd), p, smooth(tau / O))
    return p


# ---------------------------------------------------------------- the figure (capsules, eyes, mouth, tie)
def fwd_of(hd):
    return np.array([math.cos(hd), 0.0, math.sin(hd)])


def full(p, hd):
    """add shoulders and toes for the capsule renderer"""
    f = fwd_of(hd)
    lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
    q = dict(p)
    q["sl"] = p["neck"] + lat * -PK.HALF_SH + np.array([0, -4, 0])
    q["sr"] = p["neck"] + lat * PK.HALF_SH + np.array([0, -4, 0])
    for s in "lr":
        q["t" + s] = p["f" + s] + f * 16 + np.array([0, -5, 0])
    return q


def face_bits(d, cam, p, hd, expr, R3):
    f = fwd_of(hd)
    lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
    h = p["head"]
    sc = cam.scale_at(h)
    eyes = []
    for side in (-1, 1):
        n = f * math.cos(0.42) + lat * side * math.sin(0.42) + np.array([0, 0.12, 0])
        n = n / np.linalg.norm(n)
        pt = h + n * R3 * 0.98
        tc = cam.C - pt
        vis = float(np.dot(n, tc / np.linalg.norm(tc)))
        eyes.append((cam.pt(pt), vis, n))
    r = R3 * sc
    hx0 = cam.pt(h)[0]
    for (ex, ey), vis, n in eyes:
        if vis <= 0.08:
            continue
        if expr in ("happy", "laugh"):
            d.arc(((ex - 0.18 * r) * K, (ey - 0.12 * r) * K, (ex + 0.18 * r) * K, (ey + 0.2 * r) * K), 200, 340, fill=(14, 14, 16, 255), width=max(2, int(0.08 * r * K)))
        elif expr == "closed":       # eyes shut
            line(d, [(ex - 0.16 * r, ey + 0.02 * r), (ex + 0.16 * r, ey + 0.02 * r)], (14, 14, 16, 255), max(1.5, 0.07 * r))
        else:
            ell(d, ex, ey, 0.16 * r * (0.45 + 0.55 * vis), 0.2 * r, (14, 14, 16, 255))
            ell(d, ex - 0.05 * r, ey - 0.07 * r, 0.05 * r, 0.05 * r, (230, 230, 235, 255))
        if expr in ("determined", "angry", "sad", "cry"):
            inner = 1 if expr in ("determined", "angry") else -1
            side = 1 if (ex - hx0) > 0 else -1
            a = (ex - 0.2 * r, ey - 0.34 * r - side * inner * 0.06 * r)
            b = (ex + 0.2 * r, ey - 0.34 * r + side * inner * 0.06 * r)
            line(d, [a, b], (20, 20, 24, 255), max(1.5, 0.07 * r))
        if expr == "cry":
            ell(d, ex + 0.05 * r, ey + 0.38 * r, 0.07 * r, 0.11 * r, (120, 180, 255, 255))
    mp = h + f * R3 * 0.9 + np.array([0, -0.42 * R3, 0])
    tc = cam.C - mp
    vis = float(np.dot(f, tc / np.linalg.norm(tc)))
    if vis > 0.1:
        mx, my = cam.pt(mp)
        w = 0.28 * r * (0.5 + 0.5 * vis)
        col = (20, 20, 24, 255)
        wd = max(2, int(0.08 * r * K))
        if expr in ("happy", "laugh"):
            d.chord(((mx - w) * K, (my - 0.25 * r) * K, (mx + w) * K, (my + 0.22 * r) * K), 0, 180, fill=col)
        elif expr in ("sad", "cry", "tired"):
            d.arc(((mx - w) * K, (my - 0.02 * r) * K, (mx + w) * K, (my + 0.3 * r) * K), 200, 340, fill=col, width=wd)
        elif expr == "shocked":
            ell(d, mx, my, 0.1 * r, 0.14 * r, col)
        else:
            line(d, [(mx - w * 0.7, my), (mx + w * 0.7, my)], col, max(1.5, 0.07 * r))


def figure3(st, cam, p, hd, base=WHITE, tie=None, expr="neutral", label=None, shadow=True, eyes=True):
    q = full(p, hd)
    if shadow:
        PK.floor_shadow(st, cam, q, 0.5)
    d = ImageDraw.Draw(st)
    items = [(cam.depth((q[a] + q[b]) / 2), "bone", a, b, r) for a, b, r in PK.BONES]
    items.append((cam.depth(q["head"]) + 4, "head", None, None, 30))
    items.append((cam.depth(q["neck"]) - 2, "tie", None, None, 0))
    items.sort(key=lambda t: -t[0])
    out_col = (24, 24, 30)
    R3 = 30 * S
    hp = cam.pt(q["head"])
    for dep, kind, a, b, r in items:
        if kind == "head":
            PK.sphere(d, hp, R3 * cam.scale_at(q["head"]), base, out_col, [], eye=False)
            if eyes:
                face_bits(d, cam, q, hd, expr, R3)
        elif kind == "tie":
            if tie is None:
                continue
            f = fwd_of(hd)
            n0 = q["neck"] + f * 13 + np.array([0, -6, 0])
            n1 = q["neck"] + (q["hip"] - q["neck"]) * 0.5 + f * 13
            tc = cam.C - n0
            if float(np.dot(f, tc / np.linalg.norm(tc))) > 0.0:
                a_, b_ = cam.pt(n0), cam.pt(n1)
                z = cam.scale_at(n0)
                poly(d, [(a_[0] - 6 * z, a_[1]), (a_[0] + 6 * z, a_[1]), (b_[0] + 9 * z, b_[1]), (b_[0], b_[1] + 12 * z), (b_[0] - 9 * z, b_[1])], tie + (255,))
        else:
            sc = cam.scale_at((q[a] + q[b]) / 2)
            PK.capsule(d, cam.pt(q[a]), cam.pt(q[b]), r * S * sc, base, out_col)
    if label:
        hx, hy = hp
        z = cam.scale_at(q["head"])
        PW.spaced(d, hx * K, (hy - 64 * z - 30) * K, label, font(BOLD, max(10, int(30 * K))), (255, 255, 255, 235), 3 * K)
    return cam.pose(q), q


def briefcase3(d, cam, pos, z):
    x, y = cam.pt(pos)
    rrect(d, (x - 20 * z, y, x + 20 * z, y + 28 * z), 4 * z, (128, 82, 48, 255), outline=(50, 30, 16, 255), w=2.5 * z)
    line(d, [(x - 7 * z, y), (x - 7 * z, y - 6 * z), (x + 7 * z, y - 6 * z), (x + 7 * z, y)], (50, 30, 16, 255), 3 * z)


# ---------------------------------------------------------------- the world (shared look)
def sky(st, top, bot, stars=True, seed=1):
    h8, w8 = H * K // 8, W * K // 8
    k = np.linspace(0, 1, h8)[:, None, None]
    a = np.array(top, np.float32) * (1 - k) + np.array(bot, np.float32) * k
    st.alpha_composite(Image.fromarray(np.broadcast_to(a, (h8, w8, 3)).astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    if stars:
        d = ImageDraw.Draw(st)
        rng = np.random.default_rng(seed)
        for _ in range(110):
            ell(d, rng.uniform(0, W), rng.uniform(0, 1000), 1.4, 1.4, (220, 230, 255, int(rng.uniform(50, 190))))


def ground(d, cam, col, x0=-6000, x1=8000, z0=-4000, z1=6000):
    poly(d, [cam.pt((x0, 0, z0)), cam.pt((x1, 0, z0)), cam.pt((x1, 0, z1)), cam.pt((x0, 0, z1))], col + (255,))


def tiles(d, cam, col, x0, x1, z0, z1, step=200):
    for x in np.arange(x0, x1 + 1, step):
        line(d, [cam.pt((x, 0, z0)), cam.pt((x, 0, z1))], col + (255,), 2)
    for z in np.arange(z0, z1 + 1, step):
        line(d, [cam.pt((x0, 0, z)), cam.pt((x1, 0, z))], col + (255,), 2)


def pool(st, cam, x, z, r, col, a):
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    pts = [cam.pt((x + r * math.cos(t), 0, z + r * 0.8 * math.sin(t))) for t in np.linspace(0, 2 * math.pi, 36)]
    gd.polygon([(px * q, py * q) for px, py in pts], col + (int(255 * a),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * q)).resize(st.size, Image.BILINEAR))


def beam(st, cam, top, x, z, r, col, a):
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    t = cam.pt(top)
    l_, r_ = cam.pt((x - r, 0, z)), cam.pt((x + r, 0, z))
    gd.polygon([((t[0] - 20) * q, t[1] * q), ((t[0] + 20) * q, t[1] * q), (r_[0] * q, r_[1] * q), (l_[0] * q, l_[1] * q)], col + (int(255 * a),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(26 * q)).resize(st.size, Image.BILINEAR))


def box(d, cam, x0, x1, y0, y1, z0, z1, col, top=True):
    P = lambda x, y, z: cam.pt((x, y, z))   # noqa
    sh = lambda k: tuple(int(min(255, v * k)) for v in col) + (255,)   # noqa
    if cam.C[2] < z0:
        poly(d, [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)], sh(0.9))
    else:
        poly(d, [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], sh(0.9))
    if cam.C[0] < x0:
        poly(d, [P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1), P(x0, y1, z0)], sh(0.65))
    elif cam.C[0] > x1:
        poly(d, [P(x1, y0, z0), P(x1, y0, z1), P(x1, y1, z1), P(x1, y1, z0)], sh(0.65))
    if top and cam.C[1] > y1:
        poly(d, [P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], sh(1.15))


def skyline(d, cam, z=2600, seed=3, col=(26, 28, 46), lit=0.45, x0=-3000, x1=3600):
    rng = np.random.default_rng(seed)
    x = x0
    while x < x1:
        w = rng.uniform(220, 380)
        h = rng.uniform(600, 1700)
        box(d, cam, x, x + w, 0, h, z, z + 200, col, top=False)
        for wy in np.arange(80, h - 60, 110):
            for wx in np.arange(x + 30, x + w - 40, 70):
                if rng.uniform() < lit:
                    a, b = cam.pt((wx, wy, z - 1)), cam.pt((wx + 34, wy + 50, z - 1))
                    rrect(d, (a[0], b[1], b[0], a[1]), 1, (240, 200, 120, 255))
        x += w + rng.uniform(20, 120)


def label_board(d, cam, x, y, z, txt, col=(20, 20, 26), tcol=(255, 255, 255), h=70, size=44):
    a = cam.pt((x, y, z))
    z_ = cam.scale_at((x, y, z))
    f = font(BOLD, max(8, int(size * K * z_)))
    tw = f.getlength(txt) / K
    rrect(d, (a[0] - tw / 2 - 16 * z_, a[1] - h * z_, a[0] + tw / 2 + 16 * z_, a[1]), 8 * z_, col + (255,), outline=(255, 255, 255, 140), w=2)
    d.text(((a[0] - tw / 2) * K, (a[1] - h * z_ * 0.9) * K), txt, font=f, fill=tcol + (255,))


# ---------------------------------------------------------------- 1 FORK
def road_path(kind):
    pts = [(-1600 + 100 * i, 0.0) for i in range(17)]
    sgn = 1 if kind == "job" else -1
    for i in range(1, 25):
        u = i / 24
        pts.append((100 * i * 1.0, sgn * 1000 * u ** 0.85))
    return np.array(pts)


PATHS = {k: road_path(k) for k in ("job", "biz")}
_CUM = {k: np.concatenate([[0], np.cumsum(np.hypot(*np.diff(v, axis=0).T))]) for k, v in PATHS.items()}


def along(kind, dist):
    P_, c = PATHS[kind], _CUM[kind]
    dist = clamp(dist, 0, c[-1] - 1)
    i = max(0, min(int(np.searchsorted(c, dist) - 1), len(P_) - 2))
    u = (dist - c[i]) / (c[i + 1] - c[i])
    x, z = P_[i] + (P_[i + 1] - P_[i]) * u
    dx, dz = P_[i + 1] - P_[i]
    return x, z, math.atan2(dz, dx)


def road_poly(d, cam, kind, col, edge, width=150):
    P_ = PATHS[kind]
    left, right = [], []
    for i in range(len(P_)):
        a = P_[max(0, i - 1)]
        b = P_[min(len(P_) - 1, i + 1)]
        tx, tz = b - a
        n = math.hypot(tx, tz) or 1
        nx, nz = -tz / n, tx / n
        left.append(cam.pt((P_[i][0] + nx * width, 0, P_[i][1] + nz * width)))
        right.append(cam.pt((P_[i][0] - nx * width, 0, P_[i][1] - nz * width)))
    poly(d, left + right[::-1], col + (255,))
    line(d, left, edge + (255,), 3)
    line(d, right, edge + (255,), 3)


_rc = np.random.default_rng(5)
CROWD = [(_rc.uniform(0, 2400), _rc.uniform(-115, 115), _rc.uniform(0, 1)) for _ in range(120)]
V3 = 170.0
HERO_D0 = 1450.0


def scene_fork(st, u, s):
    hd_d = HERO_D0 + V3 * u
    hx, hz, _ = along("biz", hd_d)
    k = smooth(clamp(u / 3.2))
    cam = PCam((lerp(500, hx + 40, k), lerp(60, 130, k), lerp(-150, hz, k)), math.pi / 2 - 0.35 * k, lerp(0.95, 0.3, k), lerp(3000, 820, k), 1500, W, H, 0.52)
    sky(st, (6, 7, 14), (24, 22, 30))
    d = ImageDraw.Draw(st)
    ground(d, cam, (20, 18, 22))
    road_poly(d, cam, "biz", (34, 30, 36), (90, 80, 90))
    road_poly(d, cam, "job", (120, 96, 60), (255, 210, 140))
    for dd in np.arange(1500, 3800, 230):
        x, z, _ = along("job", dd)
        pool(st, cam, x, z, 200, (255, 200, 120), 0.35)
    d = ImageDraw.Draw(st)
    x, z, _ = along("job", 1900)
    line(d, [cam.pt((x + 60, 0, z + 240)), cam.pt((x + 60, 230, z + 240))], (90, 80, 70, 255), 6 * cam.scale_at((x, 0, z)))
    label_board(d, cam, x + 60, 300, z + 240, "9-5 JOB", (150, 110, 50))
    x, z, _ = along("biz", 1900)
    line(d, [cam.pt((x + 60, 0, z - 240)), cam.pt((x + 60, 230, z - 240))], (90, 80, 70, 255), 6 * cam.scale_at((x, 0, z)))
    label_board(d, cam, x + 60, 300, z - 240, "BUSINESS", (40, 40, 52), (190, 190, 200))
    people = []
    for d0, lat, ph in CROWD:
        dist = (d0 + V3 * u) % 2400 + 900
        if abs(dist - hd_d) < 160:
            continue
        x, z, hd = along("job", dist)
        x += -math.sin(hd) * lat
        z += math.cos(hd) * lat
        people.append((cam.depth((x, 0, z)), x, z, hd, dist + ph * 216))
    for i in range(2):
        x, z, hd = along("biz", hd_d)
        lat = -48 if i == 0 else 48
        x += -math.sin(hd) * lat
        z += math.cos(hd) * lat
        people.append((cam.depth((x, 0, z)), x, z, hd, ("YOU", "BRO")[i]))
    people.sort(key=lambda q: -q[0])
    for dep, x, z, hd, tag in people:
        if dep < 500:
            continue
        if isinstance(tag, str):
            i = 0 if tag == "YOU" else 1
            p = walk3(hd_d + i * 100, x, z, hd)
            sp, q = figure3(st, cam, p, hd, WHITE, (YOU_TIE, BRO_TIE)[i], "determined", tag)
            drop = 2.0 + 0.2 * i
            dd_ = ImageDraw.Draw(st)
            if u < drop:
                briefcase3(dd_, cam, q["hr"], cam.scale_at(q["hr"]) * 0.9)
            else:
                v = clamp((u - drop) / 0.3)
                x0, z0, _ = along("biz", HERO_D0 + V3 * drop)
                lat = -48 if i == 0 else 48
                pos = (x0 - math.sin(hd) * lat + 20, 70 * (1 - v * v) + 28, z0 + math.cos(hd) * lat)
                briefcase3(dd_, cam, pos, cam.scale_at(pos) * 0.9)
        else:
            p = walk3(tag, x, z, hd)
            g = int(150 + 50 * (1 - min(1, dep / 4500)))
            sp, q = figure3(st, cam, p, hd, (g, g, g + 6), None, "neutral", None, shadow=False, eyes=dep < 1800)
            briefcase3(ImageDraw.Draw(st), cam, q["hr"], cam.scale_at(q["hr"]) * 0.9)
    return {"label": "EVERYONE CHOSE SAFE." if u > 1.0 else None, "la": smooth(prog(u, 1.0, 1.3))}


# ---------------------------------------------------------------- 2 BENCH
def scene_bench(st, u, s):
    cam = PCam((150, 150, 0), 0.32 - 0.08 * u, 0.12, 860 - 30 * u, 1500, W, H, 0.55)
    sky(st, (4, 6, 14), (20, 24, 44))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 2200, 7, (22, 24, 40), 0.35)
    ground(d, cam, (30, 30, 38))
    tiles(d, cam, (40, 40, 50), -1200, 1600, -800, 1400, 160)
    beam(st, cam, (520, 700, 80), 160, 20, 420, (255, 220, 150), 0.10)
    pool(st, cam, 160, 20, 380, (255, 214, 150), 0.42)
    d = ImageDraw.Draw(st)
    line(d, [cam.pt((520, 0, 80)), cam.pt((520, 700, 80))], (60, 62, 76, 255), 10 * cam.scale_at((520, 0, 80)))
    ell(d, *cam.pt((520, 704, 80)), 16, 12, (255, 236, 180, 255))
    sits = []
    for i in range(2):
        tt = 4.6 + (u * 0.6 + i * 0.9) % 2.8
        sits.append(P3(SIT, tt, -10 + i * 330, 0, -math.pi / 2))
    seat = min(p["hip"][1] for p in sits) - 12
    box(d, cam, -120, 440, seat - 26, seat, -60, 60, (100, 74, 56))
    for xx in (-90, 410):
        box(d, cam, xx - 10, xx + 10, 0, seat - 26, -40, 40, (60, 46, 38))
    box(d, cam, 100, 220, seat, seat + 16, -45, 45, (230, 220, 200))
    a, b, c = cam.pt((130, seat + 18, -20)), cam.pt((190, seat + 18, -20)), cam.pt((160, seat + 18, 30))
    poly(d, [a, b, c], (240, 190, 80, 255))
    for i, p in enumerate(sits):
        p = shift3(p, 0, seat + 6 - p["hip"][1], 0)
        sp, q = figure3(st, cam, p, -math.pi / 2, WHITE, (YOU_TIE, BRO_TIE)[i], "sad" if i == 0 else "tired", ("YOU", "BRO")[i])
        if i == 1:
            R.bubble(st, s, SC_[1][1] + 1.0, SC_[1][1] + 2.8, "WE SPLIT IT.", sp["head"][0] + 30, sp["head"][1] - 150, 46)
    return {"label": "BROKE.", "la": smooth(prog(u, 0.2, 0.4)), "counter": ("BANK", "$12"), "ccol": RED}


# ---------------------------------------------------------------- 3 FENCE
def scene_fence(st, u, s):
    hxs = [-60 + 160 * u, -260 + 160 * u]
    cam = PCam((hxs[0] + 60, 170, 60), 0.28, 0.1, 1000, 1500, W, H, 0.55)
    sky(st, (6, 8, 18), (26, 30, 52))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 2400, 11, (26, 28, 48), 0.55)
    ground(d, cam, (36, 38, 46))
    pool(st, cam, hxs[0] + 100, -120, 520, (255, 214, 150), 0.25)
    pool(st, cam, 700, 380, 700, (200, 210, 255), 0.18)
    crowd = []
    for i in range(8):
        x = -40 + i * 110 + 160 * u * 0.6
        nm, a, b = LAUGHS[i % 3]
        if i % 3 == 1:
            p = loop3(POINT, 2.0, 2.85, u * 0.8 + i * 0.3, x, 360 + (i % 2) * 60, -math.pi / 2)
        else:
            p = P3(nm, a + (u * 1.1 + i * 0.4) % (b - a), x, 360 + (i % 2) * 60, -math.pi / 2)
        crowd.append((cam.depth(p["hip"]), p))
    for _, p in sorted(crowd, key=lambda q: -q[0]):
        figure3(st, cam, p, -math.pi / 2, GREY, (60, 70, 120), "laugh", None)
    d = ImageDraw.Draw(st)
    zf = 220
    for x in np.arange(-900, 1900, 60):
        line(d, [cam.pt((x, 20, zf)), cam.pt((x + 240, 360, zf))], (180, 186, 200, 150), 2)
        line(d, [cam.pt((x + 240, 20, zf)), cam.pt((x, 360, zf))], (180, 186, 200, 150), 2)
    for x in np.arange(-900, 1900, 300):
        line(d, [cam.pt((x, 0, zf)), cam.pt((x, 380, zf))], (120, 126, 140, 255), 7 * cam.scale_at((x, 0, zf)))
    line(d, [cam.pt((-900, 380, zf)), cam.pt((1900, 380, zf))], (140, 146, 160, 255), 5)
    st2 = Image.new("RGBA", st.size, (0, 0, 0, 0))
    R.bubble(st2, s, SC_[2][1] + 0.3, SC_[2][1] + 1.9, "LOSERS!", 640, 700, 56)
    R.bubble(st2, s, SC_[2][1] + 1.4, SC_[2][1] + 3.2, "GET A REAL JOB!", 820, 820, 42)
    for i in range(2):
        p = walk3(hxs[i] + i * 110, hxs[i], -110 + i * 30, 0.0)
        figure3(st, cam, p, 0.0, WHITE, (YOU_TIE, BRO_TIE)[i], "sad" if i == 0 else "determined", ("YOU", "BRO")[i])
    st.alpha_composite(st2)
    return {"label": "THEY LAUGHED.", "la": smooth(prog(u, 0.2, 0.4))}


# ---------------------------------------------------------------- 4 DOORS
DOORS = [(0, "BANK"), (330, "INVESTOR"), (660, "CORP")]
D_T = [0.5, 1.5, 2.45]
ZW = 240.0


def you_x(u):
    return float(np.interp(u, [0.0, 0.35, 1.0, 1.35, 2.0, 2.3], [-260, -40, -40, 290, 290, 620]))


def scene_doors(st, u, s):
    cam = PCam((lerp(80, 560, smooth(clamp(u / 2.6))), 200, 0), 0.0, 0.06, 1080, 1500, W, H, 0.56)
    sky(st, (8, 10, 18), (20, 22, 34), stars=False)
    d = ImageDraw.Draw(st)
    ground(d, cam, (54, 56, 66))
    tiles(d, cam, (66, 68, 80), -1400, 1800, -800, ZW, 180)
    box(d, cam, -1400, 2000, 0, 1400, ZW, ZW + 40, (50, 58, 80), top=False)
    for x in np.arange(-1400, 2001, 200):
        line(d, [cam.pt((x, 0, ZW - 1)), cam.pt((x, 1400, ZW - 1))], (78, 90, 118, 255), 5)
    for y in np.arange(0, 1401, 260):
        line(d, [cam.pt((-1400, y, ZW - 1)), cam.pt((2000, y, ZW - 1))], (78, 90, 118, 255), 3)
    for x, lab in DOORS:
        pool(st, cam, x, ZW - 140, 220, (190, 210, 255), 0.22)
    d = ImageDraw.Draw(st)
    for k, (x, lab) in enumerate(DOORS):
        t = D_T[k]
        label_board(d, cam, x, 560, ZW - 2, lab, (16, 16, 22), (255, 255, 255), 64, 40)
        poly(d, [cam.pt((x - 100, 0, ZW - 2)), cam.pt((x + 100, 0, ZW - 2)), cam.pt((x + 100, 430, ZW - 2)), cam.pt((x - 100, 430, ZW - 2))], (14, 14, 18, 255))
        op = smooth(prog(u, t - 0.25, t - 0.05)) * (1 - smooth(prog(u, t + 0.25, t + 0.35)))
        if k == 2:
            op = smooth(prog(u, t - 0.2, t - 0.06)) * (1 - smooth(prog(u, t + 0.02, t + 0.1)))
        ang = op * 1.25
        hx_ = x - 100
        ex, ez = hx_ + 200 * math.cos(ang), ZW - 2 - 200 * math.sin(ang)
        poly(d, [cam.pt((hx_, 0, ZW - 2)), cam.pt((ex, 0, ez)), cam.pt((ex, 430, ez)), cam.pt((hx_, 430, ZW - 2))], (160, 178, 210, 255))
        kn = cam.pt((hx_ + 170 * math.cos(ang), 210, ZW - 2 - 170 * math.sin(ang)))
        ell(d, kn[0], kn[1], 6, 6, (230, 200, 120, 255))
    pb = P3(IDLE, 1.0 + u * 0.7, -480, -60, 0.2)
    figure3(st, cam, pb, 0.2, WHITE, BRO_TIE, "nervous", "BRO")
    x = you_x(u)
    t3 = D_T[2]
    moving = any(a <= u < b for a, b in ((0.0, 0.35), (1.0, 1.35), (2.0, 2.3)))
    if u < t3 - 0.05:
        hd = 0.0 if moving else math.pi / 2 * 0.6
        p = walk3(x, x, 40, 0.0) if moving else P3(IDLE, 1.0 + u, x, 40, hd)
        expr = "determined" if u < 1.6 else "nervous"
    else:
        v = clamp((u - t3 + 0.05) / 0.8)
        p = P3(KOF, lerp(0.7, 1.45, v), x, 40 - 220 * smooth(v), math.pi / 2)
        if v > 0.55:
            p = to_floor(p, smooth((v - 0.55) / 0.45))
        hd = math.pi / 2
        expr = "shocked"
    figure3(st, cam, p, hd, WHITE, YOU_TIE, expr, "YOU")
    d = ImageDraw.Draw(st)
    if u > t3:
        v = clamp((u - t3) / 0.9)
        rng = np.random.default_rng(4)
        for j in range(12):
            a = rng.uniform(0, 2 * math.pi)
            r_ = rng.uniform(80, 360) * v
            pos = (x + math.cos(a) * r_, max(4, 240 + 300 * v - 500 * v * v + rng.uniform(0, 80)), 40 - 120 * v + math.sin(a) * 100 * v)
            px, py = cam.pt(pos)
            z = cam.scale_at(pos)
            rot = rng.uniform(0, 3) + v * 5
            cs, sn = math.cos(rot), math.sin(rot)
            poly(d, [(px + cs * dx - sn * dy, py + sn * dx + cs * dy) for dx, dy in ((-16 * z, -22 * z), (16 * z, -22 * z), (16 * z, 22 * z), (-16 * z, 22 * z))],
                 (245, 245, 240, 255))
    st2 = Image.new("RGBA", st.size, (0, 0, 0, 0))
    for k, (xd, _) in enumerate(DOORS):
        a = cam.pt((xd, 470, ZW - 40))
        R.bubble(st2, s, SC_[3][1] + D_T[k] - 0.1, SC_[3][1] + D_T[k] + 0.55, "NO.", a[0] + 30, a[1] - 40, 64)
    st.alpha_composite(st2)
    n = int(np.interp(u, [0, D_T[0], D_T[1], t3, 3.4], [0, 1, 12, 47, 47]))
    return {"label": "47 NO'S.", "la": smooth(prog(u, 2.5, 2.7)), "counter": ("REJECTED", str(n)), "ccol": RED,
            "pop": max([max(0.0, 1 - abs(u - t) / 0.2) for t in D_T])}


# ---------------------------------------------------------------- 5 RAIN
R_FALL, R_LIE, R_BRO0, R_BRO1, R_UP0, R_UP1 = 0.9, 1.5, 1.0, 2.1, 2.3, 3.7


def scene_rain(st, u, s):
    cam = PCam((-130, 140, 0), -0.04 + 0.03 * u, 0.12, 760, 1500, W, H, 0.58)
    sky(st, (3, 4, 10), (14, 18, 30), stars=False)
    d = ImageDraw.Draw(st)
    skyline(d, cam, 2000, 17, (16, 18, 30), 0.2)
    ground(d, cam, (22, 24, 32))
    rng = np.random.default_rng(9)
    for _ in range(60):
        x, z = rng.uniform(-900, 900), rng.uniform(-600, 900)
        a = cam.pt((x, 0, z))
        L = rng.uniform(20, 70) * cam.scale_at((x, 0, z))
        line(d, [(a[0] - L, a[1]), (a[0] + L, a[1])], (120, 140, 190, 90), 2)
    pool(st, cam, 0, 0, 320, (150, 170, 230), 0.25)
    x, z = 0.0, 0.0
    hdY = -math.pi / 2 + 0.25
    hdG = hdY
    # he gives up: sits down on the kerb, head in his hand (13_04), then stands back up (13_04 too)
    seat = min(P3(SIT, t, x, z, hdY)["hip"][1] for t in (4.6, 5.6, 6.6)) - 12
    box(d, cam, -260, 260, 0, seat, 40, 150, (54, 56, 66))
    line(d, [cam.pt((-260, seat, 40)), cam.pt((260, seat, 40))], (110, 116, 140, 255), 3)
    def on_kerb(p, k):
        return shift3(p, 0, (seat + 6 - p["hip"][1]) * k, 0) if k > 0 else p
    if u < R_FALL:
        p = P3(SAD, 0.5 + u * 0.9, x, z, hdY)
        expr = "sad"
    elif u < R_LIE + 0.3:            # sits down
        v = (u - R_FALL) / (R_LIE + 0.3 - R_FALL)
        q = P3(SIT, lerp(1.9, 4.4, smooth(v)), x, z, hdY)
        p = blendp(P3(SAD, 0.5 + R_FALL * 0.9, x, z, hdY), on_kerb(q, smooth(clamp((v - 0.6) / 0.4))), smooth(clamp(v * 3)))
        expr = "cry"
    elif u < R_UP0:                   # head in his hand, in the rain
        p = on_kerb(P3(SIT, 4.6 + (u - R_LIE) * 0.8, x, z, hdY), 1.0)
        expr = "cry"
    else:                             # BRO is here: he stands up
        v = clamp((u - R_UP0) / (R_UP1 - R_UP0))
        q = P3(SIT, lerp(8.0, 9.6, smooth(v)), x, z, hdY)
        p = on_kerb(q, 1 - smooth(clamp(v / 0.5)))
        expr = "determined" if v > 0.4 else "sad"
    if u >= R_BRO0:
        bx = float(np.interp(u, [R_BRO0, R_BRO1], [-900, -260]))
        pb = walk3(bx, bx, 0.0, 0.0) if u < R_BRO1 else blendp(walk3(-260, -260, 0.0, 0.0), P3(POINT, 2.4, -260, 0.0, 0.0), smooth(prog(u, R_BRO1, R_BRO1 + 0.3)))
        sp, _ = figure3(st, cam, pb, 0.0, WHITE, BRO_TIE, "determined", "BRO")
        R.bubble(st, s, SC_[4][1] + R_BRO1, SC_[4][1] + R_UP1, "I GOT YOU.", sp["head"][0] + 40, sp["head"][1] - 140, 56)
    figure3(st, cam, p, hdY, WHITE, YOU_TIE, expr, "YOU")
    d = ImageDraw.Draw(st)
    if u < R_LIE + 0.3:
        a = smooth(prog(u, 0.05, 0.25)) * (1 - smooth(prog(u, R_LIE, R_LIE + 0.3)))
        bx_, by_ = 540, 560
        rrect(d, (bx_ - 330, by_, bx_ + 330, by_ + 210), 30, (245, 245, 250, int(240 * a)))
        ell(d, bx_ - 250, by_ + 70, 44, 44, (90, 200, 120, int(255 * a)))
        d.text(((bx_ - 280) * K, (by_ + 50) * K), "MOM", font=font(BOLD, 28 * K), fill=(255, 255, 255, int(255 * a)))
        d.text(((bx_ - 180) * K, (by_ + 30) * K), "COME BACK.", font=font(BOLD, 56 * K), fill=(20, 20, 26, int(255 * a)))
        d.text(((bx_ - 180) * K, (by_ + 108) * K), "GET A JOB.", font=font(BOLD, 56 * K), fill=(20, 20, 26, int(255 * a)))
    rng = np.random.default_rng(int(s * 40))
    for _ in range(280):
        rx, ry = rng.uniform(-100, W), rng.uniform(0, H)
        line(d, [(rx, ry), (rx + 14, ry + 56)], (170, 190, 230, 110), 2)
    flash = max(0.0, 1 - abs(u - 0.85) / 0.12)
    if flash > 0:
        st.alpha_composite(Image.new("RGBA", st.size, (220, 230, 255, int(150 * flash))))
    return {"label": "HE ALMOST QUIT." if u < R_BRO1 else None, "la": smooth(prog(u, 0.9, 1.1)) * (1 - smooth(prog(u, R_BRO1 - 0.2, R_BRO1)))}


# ---------------------------------------------------------------- 6 RUN
RV = 620.0
OBST = [(0.75, "NO MONEY"), (1.95, "DOUBT"), (3.15, "FEAR")]
TCr, TAr, TLr = 0.16, 0.5, 0.2


def leap3(v, x, z):
    if v < TCr:
        return P3(JUMP, lerp(J_C0, J_C1, v / TCr), x, z, 0.0)
    if v < TCr + TAr:
        k = (v - TCr) / TAr
        return shift3(P3(JUMP, lerp(J_C1, J_A1, k), x, z, 0.0), 0, 190 * 4 * k * (1 - k), 0)
    return P3(JUMP, lerp(J_A1, J_L1, clamp((v - TCr - TAr) / TLr)), x, z, 0.0)


def scene_run(st, u, s):
    dawn = smooth(clamp(u / 4.0))
    hx = RV * u
    cam = PCam((hx - 20, 190, 0), -0.22, 0.07, 1000, 1500, W, H, 0.57)
    top = tuple(int(lerp(a, b, dawn)) for a, b in zip((8, 10, 24), (40, 36, 90)))
    bot = tuple(int(lerp(a, b, dawn)) for a, b in zip((26, 30, 56), (255, 160, 90)))
    sky(st, top, bot, stars=dawn < 0.6)
    sx, sy = cam.pt((hx + 4000, lerp(-600, 1400, dawn), 9000))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    gd.ellipse(((sx - 420) * q, (sy - 420) * q, (sx + 420) * q, (sy + 420) * q), (255, 200, 120, int(170 * dawn)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    ell(d, sx, sy, 80, 80, (255, 236, 190, int(255 * dawn)))
    skyline(d, cam, 3200, 23, tuple(int(lerp(a, b, dawn)) for a, b in zip((24, 26, 46), (70, 46, 76))), 0.35 * (1 - dawn), x0=hx - 4000, x1=hx + 5000)
    ground(d, cam, tuple(int(lerp(a, b, dawn)) for a, b in zip((30, 30, 38), (70, 52, 60))), hx - 4000, hx + 5000)
    for zz in (-200, 200):
        line(d, [cam.pt((hx - 3000, 0, zz)), cam.pt((hx + 4000, 0, zz))], (200, 170, 150, 255), 3)
    for xx in np.arange((hx // 200) * 200 - 2000, hx + 3000, 200):
        line(d, [cam.pt((xx, 0, -200)), cam.pt((xx, 0, 200))], (60, 50, 56, 255), 2)
    pool(st, cam, hx, 0, 420, (255, 214, 150), 0.25 + 0.2 * dawn)
    d = ImageDraw.Draw(st)
    for t0, lab in OBST:
        wx = RV * (t0 + TCr + TAr / 2) + 60
        box(d, cam, wx - 34, wx + 34, 0, 190, -170, 170, (180, 62, 50))
        label_board(d, cam, wx, 150, -172, lab, (200, 40, 36), (255, 255, 255), 84, 58)
    for i in range(2):
        z = -40 + i * 90
        x = hx - (0 if i == 0 else 200)
        p = run3(x + i * 150, x, z)
        for t0, _ in OBST:
            v = u - (t0 + (0.0 if i == 0 else 200 / RV))
            L = TCr + TAr + TLr
            if 0 <= v < L:
                p = blendp(run3(x + i * 150, x, z), leap3(v, x, z), smooth(clamp(v / 0.08)) * (1 - smooth(clamp((v - L + 0.08) / 0.08))))
        figure3(st, cam, p, 0.0, WHITE, (YOU_TIE, BRO_TIE)[i], "determined", ("YOU", "BRO")[i])
    day = int(np.interp(u, [0, 4.2], [1, 1000]))
    return {"label": "THEY KEPT GOING.", "la": smooth(prog(u, 0.2, 0.4)), "counter": ("DAY", f"{day:,}"), "ccol": GOLD if day > 900 else (246, 246, 250)}


# ---------------------------------------------------------------- 7 TOWER
TW_X, TW_Z, TW_W, TW_D, TW_H = 0.0, 900.0, 900.0, 500.0, 4200.0


def scene_tower(st, u, s):
    k = smooth(clamp(u / 2.0))
    cam = PCam((lerp(-330, 0, k), lerp(230, 2300, k), lerp(TW_Z - 700, TW_Z, k)), 0.05, lerp(0.02, -0.1, k), lerp(820, 4600, k), 1500, W, H, 0.62)
    sky(st, (40, 40, 100), (255, 170, 100), stars=False)
    sx, sy = cam.pt((1800, 1200, 9000))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    gd.ellipse(((sx - 450) * q, (sy - 450) * q, (sx + 450) * q, (sy + 450) * q), (255, 210, 130, 160))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    ground(d, cam, (52, 46, 58))
    for bx in (-2400, -1500, 1500, 2300):
        box(d, cam, bx - 300, bx + 300, 0, 1400 + abs(bx) * 0.3, TW_Z + 600, TW_Z + 900, (60, 56, 80))
    x0, x1, z0, z1 = TW_X - TW_W / 2, TW_X + TW_W / 2, TW_Z, TW_Z + TW_D
    box(d, cam, x0, x1, 0, TW_H, z0, z1, (70, 96, 140))
    for y in np.arange(120, TW_H - 300, 150):
        for x in np.arange(x0 + 50, x1 - 50, 100):
            a = cam.pt((x, y, z0 - 1))
            b = cam.pt((x + 70, y + 110, z0 - 1))
            rrect(d, (a[0], b[1], b[0], a[1]), 2, (150, 190, 230, 255) if (int(x + y) // 50) % 3 else (255, 220, 150, 255))
    a = cam.pt((x0 + 40, TW_H - 40, z0 - 2))
    b = cam.pt((x1 - 40, TW_H - 260, z0 - 2))
    rrect(d, (a[0], a[1], b[0], b[1]), 10, (20, 20, 26, 255), outline=GOLD + (255,), w=4)
    sz = max(8, int((b[1] - a[1]) * 0.5 * K))
    f = font(BOLD, sz)
    tw = f.getlength("YOU & BRO INC.") + 4 * K * 13
    if tw > 0.86 * (b[0] - a[0]) * K:
        sz = max(8, int(sz * 0.86 * (b[0] - a[0]) * K / tw))
        f = font(BOLD, sz)
    PW.spaced(d, (a[0] + b[0]) / 2 * K, (a[1] + b[1]) / 2 * K - sz * 0.62, "YOU & BRO INC.", f, GOLD + (255,), 4 * K)
    poly(d, [cam.pt((-140, 0, z0 - 1)), cam.pt((140, 0, z0 - 1)), cam.pt((140, 320, z0 - 1)), cam.pt((-140, 320, z0 - 1))], (255, 230, 170, 255))
    pool(st, cam, 0, z0 - 200, 500, (255, 220, 160), 0.35)
    people = []
    for j in range(40):
        lane = (j % 6 - 2.5) * 70
        dist = (j * 97 + 180 * u) % 1300
        x, z = lane * (1 - dist / 1400), z0 - 1300 + dist
        people.append((cam.depth((x, 0, z)), x, z, dist, None))
    for i in range(2):
        p = P3(JOY, 0.9 + (u + i * 0.6) % 1.6, -420 + i * 150, z0 - 700, -math.pi / 2 + 0.3)
        people.append((cam.depth(p["hip"]), 0, 0, 0, (i, p)))
    people.sort(key=lambda q: -q[0])
    for dep, x, z, dist, hero in people:
        if dep < 400:
            continue
        if hero is None:
            p = walk3(dist + x, x, z, math.pi / 2)
            sp, q = figure3(st, cam, p, math.pi / 2, GREY, None, "neutral", None, shadow=False, eyes=False)
            briefcase3(ImageDraw.Draw(st), cam, q["hr"], cam.scale_at(q["hr"]) * 0.9)
        else:
            i, p = hero
            figure3(st, cam, p, -math.pi / 2 + 0.3, WHITE, (YOU_TIE, BRO_TIE)[i], "happy", ("YOU", "BRO")[i])
    return {"label": None}


# ---------------------------------------------------------------- frame
SCENES = {"fork": scene_fork, "bench": scene_bench, "fence": scene_fence, "doors": scene_doors, "rain": scene_rain,
          "run": scene_run, "tower": scene_tower}
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.32 + 0.78 * np.exp(-(((_xx - 540) / 700) ** 2 + ((_yy - 1050) / 1050) ** 2)))[..., None]


def frame_story(s):
    s = min(s, STORY_END - 0.01)
    nm, u, dur = scene_of(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    info = SCENES[nm](st, u, s) or {}
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    d = ImageDraw.Draw(im)
    lab = info.get("label")
    if lab and s < END_T:
        la = info.get("la", 1.0)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(sh), W / 2, 214, lab, font(BOLD, 72), (0, 0, 0, int(200 * la)), 4)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        PW.spaced(d, W / 2, 210, lab, font(BOLD, 72), (255, 255, 255, int(255 * la)), 4)
    cnt = info.get("counter")
    if cnt:
        pop = 1 + 0.25 * info.get("pop", 0.0)
        PW.spaced(d, W / 2, 320, cnt[0], font(SEMI, 30), (210, 214, 230, 255), 8)
        PW.spaced(d, W / 2, 358, cnt[1], font(BOLD, int(104 * pop)), info.get("ccol", (246, 246, 250)) + (255,), 4)
    if s >= END_T:
        k1 = smooth(prog(s, END_T, END_T + 0.25))
        k2 = smooth(prog(s, END_T + 0.6, END_T + 0.85))
        text(im, W / 2, 230, "THEY LAUGHED AT US.", 70, a=k1)
        text(im, W / 2, 330, "NOW THEY WORK FOR US.", 68, col=GOLD, a=k2)
    for _, t0, _ in SC_[1:]:
        if abs(s - t0) < 0.1:
            im = whip(im, 1 - abs(s - t0) / 0.1)
    return im


VDUR = STORY_END / SPEED
NF = int(round(VDUR * FPS))


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "The Escalation.mp3", 290.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.75, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), V(at), g, 0.0)
    for i in range(2):
        burst(2.0 + 0.2 * i + 0.3, 0.2, 100, 2500, 0.5, 3 + i)
    for k, t in enumerate(D_T):
        burst(SC_[3][1] + t + (0.3 if k < 2 else 0.05), 0.3, 60, 1800, 0.8, 10 + k)
        mix_in(out, tone(70, 0.3, (1, 2), a=0.002, d=0.2), V(SC_[3][1] + t + 0.1), 0.5, 0.0)
    burst(SC_[4][1] + 0.85, 1.5, 30, 600, 0.9, 20)
    mix_in(out, noise(4.0, 21, lo=1500, hi=9000)[:int(4.0 * SR)] * 0.25, V(SC_[4][1]), 0.6, 0.0)
    burst(SC_[4][1] + R_LIE, 0.4, 40, 900, 0.8, 22)
    for t0, _ in OBST:
        burst(SC_[5][1] + t0 + TCr, 0.4, 300, 3000, 0.35, int(t0 * 10) + 30)
        burst(SC_[5][1] + t0 + TCr + TAr, 0.25, 60, 2000, 0.5, int(t0 * 10) + 40)
    mix_in(out, tone(392, 2.0, (1, 0.5, 0.3), a=0.01, d=1.5) * 0.35, V(END_T), 0.5, 0.0)
    mix_in(out, tone(523, 2.0, (1, 0.5), a=0.01, d=1.5) * 0.3, V(END_T + 0.6), 0.5, 0.0)
    for _, t0, _ in SC_[1:]:
        w_ = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, V(t0) - 0.2, 0.15, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.7, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.4, 2.6, 3.9, 5.5, 7.4, 9.0, 10.6, 11.6, 12.6, 13.2, 14.0, 15.0,
                                                   16.3, 17.3, 18.6, 20.2, 21.9, 22.6, 24.4]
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
