#!/usr/bin/env python3
"""9-5 JOB vs BUSINESS WITH YOUR BRO - seven fast scenes, a counter in each, the twist in the last 2 s.

1 FORK (3D)   100 people walk to the bright 9-5 JOB road; YOU and BRO turn onto the dark BUSINESS road, drop the briefcases.
2 BENCH       broke on a bench, one pizza slice between them. BANK $12.
3 FENCE       the 9-5 crowd behind a fence laughs and points: LOSERS!
4 DOORS       BANK / INVESTOR / CORP: NO. NO. the third door knocks him back. REJECTED 1 -> 47.
5 RAIN        MOM: COME BACK. GET A JOB. He falls. BRO comes back: I GOT YOU. He gets up.
6 RUN         they run and leap over NO MONEY / DOUBT / FEAR into the dawn. DAY 1 -> 1000.
7 TOWER (3D)  the camera rises up a glass tower: YOU & BRO INC. The same crowd walks in to work.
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
import money_chars as MC  # noqa
import carry as C  # noqa  (draw_char, loopP, blendp, walk)
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "biz"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "9-5 Job vs Business With Your Bro: Who Wins? 🚀 #shorts"

WALK, WALK_A, WALK_P, STRIDE = "007/07_01", 0.3, 1.2, 216.0
RUN, RUN_A, RUN_P, RSTRIDE = "009/09_01", 0.30, 0.742, 430.0
SIT, LAUGHS, POINT = "013/13_04", [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)], "018/18_11"
KOF, SAD, DIVE, GETUP, JOY, IDLE = "090/90_18", "079/79_71", "090/90_16", "140/140_01", "079/79_69", "079/79_73"
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05
YOU_COL, BRO_COL, WORK_COL = (232, 170, 50), (60, 170, 190), (120, 124, 140)
RED = (235, 70, 60)

SC_ = [("fork", 0.0, 3.4), ("bench", 3.4, 6.8), ("fence", 6.8, 10.2), ("doors", 10.2, 13.6), ("rain", 13.6, 17.6),
       ("run", 17.6, 21.8), ("tower", 21.8, 24.8)]
STORY_END = SC_[-1][2]
END_T = 22.75            # the two lines (last ~2 s)


def scene_of(s):
    for nm, a, b in SC_:
        if s < b:
            return nm, s - a, b - a
    nm, a, b = SC_[-1]
    return nm, s - a, b - a


# ---------------------------------------------------------------- 2D helpers
FL = 1500                 # floor y of the 2D scenes
SC2 = S * 1.55


def P2(name, t, x, fl=FL, sc=SC2, f=1):
    return clip(name).pts(t, floor=fl, scale=sc, x_lock=x, facing=f)


def walk2(dist, x, fl=FL, sc=SC2, f=1):
    stride = STRIDE * sc / S
    return clip(WALK).pts(WALK_A + ((dist / stride) % 1.0) * WALK_P, floor=fl, scale=sc, x_lock=x, facing=f)


def run2(dist, x, fl=FL, sc=SC2):
    stride = RSTRIDE * sc / S
    return clip(RUN).pts(RUN_A + ((dist / stride) % 1.0) * RUN_P, floor=fl, scale=sc, x_lock=x)


def to_floor2(p, fl, sc):
    low = max(y for _, y in p.values()) + 9 * sc / S
    return {j: (x, y + fl - low) for j, (x, y) in p.items()}


def person(st, p, sc, col, expr, f, s, label=None, tie=None):
    C.draw_char(st, p, sc, col, expr, f, s, label or "")
    if tie:
        d = ImageDraw.Draw(st)
        nx, ny = p["neck"]
        z = sc / S
        poly(d, [(nx - 4 * z, ny + 2 * z), (nx + 4 * z, ny + 2 * z), (nx + 5 * z, ny + 38 * z), (nx, ny + 46 * z), (nx - 5 * z, ny + 38 * z)], tie + (255,))


def briefcase(d, hand, z, a=255):
    x, y = hand
    rrect(d, (x - 20 * z, y + 2 * z, x + 20 * z, y + 30 * z), 4 * z, (128, 82, 48, a), outline=(60, 36, 20, a), w=2.5 * z)
    line(d, [(x - 7 * z, y + 2 * z), (x - 7 * z, y - 4 * z), (x + 7 * z, y - 4 * z), (x + 7 * z, y + 2 * z)], (60, 36, 20, a), 3 * z)


def sky2(st, top, bot, stars=True, seed=1):
    h8, w8 = H * K // 8, W * K // 8
    k = np.linspace(0, 1, h8)[:, None, None]
    a = np.array(top, np.float32) * (1 - k) + np.array(bot, np.float32) * k
    st.alpha_composite(Image.fromarray(np.broadcast_to(a, (h8, w8, 3)).astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    if stars:
        rng = np.random.default_rng(seed)
        for _ in range(90):
            x, y = rng.uniform(0, W), rng.uniform(0, 900)
            ell(d, x, y, 1.4, 1.4, (220, 230, 255, int(rng.uniform(60, 190))))


def city(d, scroll=0.0, col=(26, 28, 48), seed=3, base=FL - 60, lit=0.5):
    off = scroll * 0.35
    for k in range(-1, 10):
        idx = k + int(off // 180)
        rr = np.random.default_rng(idx % 89 + seed)
        x = k * 180 - (off % 180)
        hgt = rr.uniform(380, 900)
        wid = rr.uniform(130, 175)
        poly(d, [(x, base), (x, base - hgt), (x + wid, base - hgt), (x + wid, base)], col + (255,))
        for wy in range(int(hgt // 70) - 1):
            for wx in range(3):
                if rr.uniform() < lit:
                    bx, by = x + 18 + wx * (wid - 40) / 3, base - hgt + 30 + wy * 70
                    rrect(d, (bx, by, bx + 18, by + 26), 2, (240, 200, 120, 255))


def ground2(d, col=(34, 34, 44), rim=(120, 122, 150), scroll=0.0):
    poly(d, [(0, FL), (W, FL), (W, H), (0, H)], col + (255,))
    line(d, [(0, FL), (W, FL)], rim + (255,), 4)
    for k in range(-1, 14):
        x = k * 130 - (scroll % 130)
        line(d, [(x, FL + 4), (x - 60, H)], tuple(int(v * 1.25) for v in col) + (255,), 3)


# ---------------------------------------------------------------- 3D helpers
def stick3(d, cam, p, col, a=255):
    sc = cam.scale_at(p["hip"])
    w = 18 * S * sc
    pts = cam.pose(p)
    bones = (("neck", "hip"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"))
    hx, hy = pts["head"]
    for b0, b1 in bones:
        line(d, [pts[b0], pts[b1]], (20, 20, 26, a), w + 3)
    ell(d, hx, hy, 22 * S * sc + 1.5, 22 * S * sc + 1.5, (20, 20, 26, a))
    for b0, b1 in bones:
        line(d, [pts[b0], pts[b1]], col + (a,), w)
    ell(d, hx, hy, 22 * S * sc, 22 * S * sc, col + (a,))
    return pts, sc


def hero3(st, cam, p, col, expr, s, label):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    C.draw_char(st, sp, sc, col, expr, cam.facing(0.0), s, label)
    return sp, sc


# ---------------------------------------------------------------- 1 FORK (3D)
def road_path(kind):
    """polyline (x, z): the trunk, then the JOB branch (+z) or the BUSINESS branch (-z)"""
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
    i = int(np.searchsorted(c, dist) - 1)
    i = max(0, min(i, len(P_) - 2))
    u = (dist - c[i]) / (c[i + 1] - c[i])
    x, z = P_[i] + (P_[i + 1] - P_[i]) * u
    dx, dz = P_[i + 1] - P_[i]
    return x, z, math.atan2(dz, dx)


_rc = np.random.default_rng(5)
CROWD = [(_rc.uniform(0, 2600), _rc.uniform(-115, 115), _rc.uniform(0, 1)) for _ in range(120)]
V3 = 170.0
HERO_D0 = 1450.0          # they reach the fork (dist 1600) at about 0.9 s


def walk3(dist, x, z, heading, sc=S):
    return pose3(WALK, WALK_A + ((dist / STRIDE) % 1.0) * WALK_P, (x, z), heading, sc)


def road_poly(d, cam, kind, col, width=150):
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
    line(d, left, (200, 170, 110, 255), 3)
    line(d, right, (200, 170, 110, 255), 3)


def sign3(d, cam, x, z, txt, col, lit):
    a = cam.pt((x, 0, z))
    b = cam.pt((x, 260, z))
    line(d, [a, b], (90, 80, 70, 255), 6 * cam.scale_at((x, 0, z)))
    f = font(BOLD, max(8, int(46 * K * cam.scale_at((x, 260, z)))))
    tw = f.getlength(txt) / K
    hh = 58 * cam.scale_at((x, 260, z))
    rrect(d, (b[0] - tw / 2 - 18, b[1] - hh, b[0] + tw / 2 + 18, b[1]), 10, col + (255,), outline=(255, 255, 255, 200 if lit else 90), w=3)
    d.text(((b[0] - tw / 2) * K, (b[1] - hh * 0.92) * K), txt, font=f, fill=(255, 255, 255, 255) if lit else (180, 180, 190, 255))


def scene_fork(st, u, s):
    tgt_d = HERO_D0 + V3 * u
    hx, hz, _ = along("biz", tgt_d)
    k = smooth(clamp(u / 3.2))
    cam = PCam((lerp(500, hx + 60, k), 60, lerp(-150, hz, k)), math.pi / 2 - 0.3 * k, lerp(0.95, 0.4, k), lerp(3000, 1050, k), 1500, W, H, 0.5)
    sky2(st, (6, 8, 18), (22, 28, 48))
    d = ImageDraw.Draw(st)
    poly(d, [cam.pt((-4000, 0, -4000)), cam.pt((6000, 0, -4000)), cam.pt((6000, 0, 4000)), cam.pt((-4000, 0, 4000))], (24, 22, 26, 255))
    # the JOB road is bright, the BUSINESS road is dark
    road_poly(d, cam, "biz", (40, 36, 40))
    road_poly(d, cam, "job", (110, 92, 64))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for dd in np.arange(1500, 3800, 260):
        x, z, _ = along("job", dd)
        a = cam.pt((x, 0, z))
        r = 160 * cam.scale_at((x, 0, z))
        gd.ellipse(((a[0] - r) * q, (a[1] - r * 0.5) * q, (a[0] + r) * q, (a[1] + r * 0.5) * q), (255, 200, 120, 80))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    x, z, _ = along("job", 1900)
    sign3(d, cam, x + 60, z + 240, "9-5 JOB", (150, 110, 50), True)
    x, z, _ = along("biz", 1900)
    sign3(d, cam, x + 60, z - 240, "BUSINESS", (40, 40, 52), False)
    # the crowd (cheap figures, far first)
    people = []
    for d0, lat, ph in CROWD:
        dist = (d0 + V3 * u) % 2400 + 900
        if abs(dist - (HERO_D0 + V3 * u)) < 160:
            continue
        x, z, hd = along("job", dist)
        x += -math.sin(hd) * lat
        z += math.cos(hd) * lat
        people.append((cam.depth((x, 0, z)), x, z, hd, dist + ph * 216))
    people.sort(key=lambda q: -q[0])
    for dep, x, z, hd, ph in people:
        if dep < 950:
            continue
        p = walk3(ph, x, z, hd)
        g_ = int(150 + 60 * (1 - min(1, dep / 4000)))
        pts, sc = stick3(d, cam, p, (g_, g_, g_ + 6))
        briefcase(d, pts["hr"], sc * 0.9)
    # YOU and BRO: take the BUSINESS road, drop the briefcases
    out = []
    for i, (nm, col) in enumerate((("YOU", YOU_COL), ("BRO", BRO_COL))):
        dist = HERO_D0 + V3 * u
        x, z, hd = along("biz", dist)
        lat = -50 if i == 0 else 50
        x += -math.sin(hd) * lat
        z += math.cos(hd) * lat
        p = walk3(dist + i * 100, x, z, hd)
        sp, sc = hero3(st, cam, p, col, "determined", s, nm)
        drop = 2.0 + 0.2 * i
        dd = ImageDraw.Draw(st)
        if u < drop:
            briefcase(dd, sp["hr"], sc / S * 0.9)
        else:      # it falls and stays on the road
            v = clamp((u - drop) / 0.3)
            x0, z0, _ = along("biz", HERO_D0 + V3 * drop)
            bp = cam.pt((x0 - math.sin(hd) * lat, 70 * (1 - v * v), z0 + math.cos(hd) * lat))
            briefcase(dd, (bp[0], bp[1] - 30 * cam.scale_at((x0, 0, z0))), cam.scale_at((x0, 0, z0)) * 0.9)
        out.append(sp)
    return {"label": "EVERYONE CHOSE SAFE." if u > 1.0 else None, "la": smooth(prog(u, 1.0, 1.3))}


# ---------------------------------------------------------------- 2 BENCH
def scene_bench(st, u, s):
    sky2(st, (5, 7, 18), (22, 26, 48))
    d = ImageDraw.Draw(st)
    city(d, 0, (24, 26, 44), 7, lit=0.35)
    ground2(d)
    # a street lamp
    line(d, [(900, FL), (900, FL - 720)], (60, 62, 76, 255), 10)
    ell(d, 900, FL - 726, 20, 14, (255, 236, 180, 255))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    gd.polygon([(880 * q, (FL - 720) * q), (920 * q, (FL - 720) * q), (1120 * q, FL * q), (300 * q, FL * q)], (255, 220, 150, 40))
    gd.ellipse((700 * q, (FL - 830) * q, 1100 * q, (FL - 620) * q), (255, 220, 150, 70))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(24 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    seat_y = FL - 150
    rrect(d, (170, seat_y, 900, seat_y + 30), 8, (90, 70, 56, 255))
    for x in (210, 860):
        line(d, [(x, seat_y + 30), (x, FL)], (60, 50, 44, 255), 12)
    # pizza box with one slice
    rrect(d, (470, seat_y - 14, 590, seat_y), 4, (230, 220, 200, 255))
    poly(d, [(500, seat_y - 16), (560, seat_y - 16), (530, seat_y - 46)], (240, 190, 80, 255))
    ell(d, 522, seat_y - 26, 5, 4, (200, 60, 40, 255))
    ell(d, 538, seat_y - 22, 5, 4, (200, 60, 40, 255))
    for i, (nm, col, x) in enumerate((("YOU", YOU_COL, 330.0), ("BRO", BRO_COL, 720.0))):
        tt = 4.6 + (u * 0.7 + i * 0.9) % 2.8
        p = P2(SIT, tt, x, fl=FL)
        # put the hips on the bench
        dy = seat_y + 6 - p["hip"][1]
        p = {j: (px, py + dy) for j, (px, py) in p.items()}
        person(st, p, SC2, col, "sad" if i == 0 else "tired", 1 if i == 0 else -1, s, nm)
        if i == 1:
            R.bubble(st, s, SC_[1][1] + 1.2, SC_[1][1] + 2.8, "WE SPLIT IT.", p["head"][0] + 20, p["head"][1] - 120, 44)
    return {"label": "BROKE.", "la": smooth(prog(u, 0.2, 0.4)), "counter": ("BANK", "$12"), "ccol": RED}


# ---------------------------------------------------------------- 3 FENCE
def scene_fence(st, u, s):
    scroll = 160 * u
    sky2(st, (8, 10, 24), (30, 34, 58))
    d = ImageDraw.Draw(st)
    city(d, scroll * 0.5, (28, 30, 52), 11, lit=0.6)
    ground2(d, scroll=scroll)
    # the crowd behind the fence (right half, a little further back)
    bfl, bsc = FL - 120, SC2 * 0.72
    for i in range(6):
        x = 610 + i * 86
        nm, a, b = LAUGHS[i % 3]
        if i % 3 == 1:
            p = C.loopP(POINT, 2.0, 2.85, u * 0.8 + i * 0.3, x, bfl, bsc, -1)
        else:
            p = clip(nm).pts(a + (u * 1.1 + i * 0.4) % (b - a), floor=bfl, scale=bsc, x_lock=x, facing=-1)
        person(st, p, bsc, WORK_COL, "laugh", -1, s, None, tie=(40, 60, 120))
    d = ImageDraw.Draw(st)
    for x in np.arange(-60, W + 60, 46):   # chain-link fence
        xx = x - scroll % 46
        line(d, [(xx, FL - 560), (xx + 230, FL - 100)], (170, 176, 190, 150), 2)
        line(d, [(xx + 230, FL - 560), (xx, FL - 100)], (170, 176, 190, 150), 2)
    for x in np.arange(-200, W + 200, 300):
        xx = x - scroll % 300
        line(d, [(xx, FL - 580), (xx, FL - 90)], (120, 126, 140, 255), 7)
    line(d, [(0, FL - 570), (W, FL - 570)], (140, 146, 160, 255), 5)
    st2 = Image.new("RGBA", st.size, (0, 0, 0, 0))
    R.bubble(st2, s, SC_[2][1] + 0.3, SC_[2][1] + 1.9, "LOSERS!", 700, FL - 700, 52)
    R.bubble(st2, s, SC_[2][1] + 1.4, SC_[2][1] + 3.2, "GET A REAL JOB!", 900, FL - 620, 40)
    # YOU + BRO walk past, in front
    for i, (nm, col, x) in enumerate((("YOU", YOU_COL, 170.0), ("BRO", BRO_COL, 390.0))):
        p = walk2(scroll + i * 120, x)
        person(st, p, SC2, col, "sad" if i == 0 else "determined", 1, s, nm)
    st.alpha_composite(st2)
    return {"label": "THEY LAUGHED.", "la": smooth(prog(u, 0.2, 0.4))}


# ---------------------------------------------------------------- 4 DOORS
DOORS = [(300, "BANK"), (560, "INVESTOR"), (820, "CORP")]
D_T = [(0.0, 0.5), (1.0, 1.5), (2.05, 2.45)]       # (arrive, NO) per door


def you_x_doors(u):
    xs = [150, DOORS[0][0] - 120, DOORS[1][0] - 120, DOORS[2][0] - 120]
    ts = [0.0, D_T[0][0] + 0.5, D_T[1][0] + 0.5, D_T[2][0] + 0.4]
    return float(np.interp(u, ts, xs))


def scene_doors(st, u, s):
    sky2(st, (10, 12, 22), (22, 24, 34), stars=False)
    d = ImageDraw.Draw(st)
    poly(d, [(0, 300), (W, 300), (W, FL), (0, FL)], (52, 58, 78, 255))      # the glass office wall
    for x in range(0, W, 180):
        line(d, [(x, 300), (x, FL)], (80, 90, 116, 255), 6)
    for y in range(300, FL, 220):
        line(d, [(0, y), (W, y)], (80, 90, 116, 255), 4)
    ground2(d, (60, 62, 72), (150, 154, 170))
    hits = []
    for k, (x, lab) in enumerate(DOORS):
        t0, tno = D_T[k]
        rrect(d, (x - 110, FL - 520, x + 110, FL - 450), 6, (20, 20, 26, 255))
        PW.spaced(d, x * K, (FL - 506) * K, lab, font(BOLD, int(40 * K)), (255, 255, 255, 255), 4 * K)
        poly(d, [(x - 95, FL - 440), (x + 95, FL - 440), (x + 95, FL), (x - 95, FL)], (12, 12, 16, 255))
        op = smooth(prog(u, tno - 0.25, tno - 0.05)) * (1 - smooth(prog(u, tno + 0.25, tno + 0.35)))
        if k == 2:
            op = smooth(prog(u, tno - 0.2, tno - 0.05)) * (1 - smooth(prog(u, tno + 0.05, tno + 0.12)))
        w_ = 190 * (1 - 0.8 * op)
        poly(d, [(x - 95, FL - 440), (x - 95 + w_, FL - 440 - 14 * op), (x - 95 + w_, FL + 10 * op), (x - 95, FL)], (150, 170, 200, 255))
        ell(d, x - 95 + w_ - 18, FL - 220, 7, 7, (230, 200, 120, 255))
        hits.append((x, tno))
    st2 = Image.new("RGBA", st.size, (0, 0, 0, 0))
    for x, tno in hits:
        R.bubble(st2, s, SC_[3][1] + tno - 0.1, SC_[3][1] + tno + 0.55, "NO.", x + 30, FL - 600, 60)
    # BRO waits at the left
    pb = clip(IDLE).pts(1.0 + u * 0.7, floor=FL, scale=SC2 * 0.95, x_lock=110)
    person(st, pb, SC2 * 0.95, BRO_COL, "nervous", 1, s, "BRO")
    # YOU: walks door to door; the third one knocks him back
    x = you_x_doors(u)
    t3 = D_T[2][1]
    if u < t3:
        moving = any(a + 0.0 <= u < a + 0.5 for a, _ in [(0.0, 0), (D_T[0][1] + 0.05, 0), (D_T[1][1] + 0.05, 0)])
        p = walk2(x * 1.0, x) if moving else clip(IDLE).pts(1.0 + u, floor=FL, scale=SC2, x_lock=x)
        expr = "determined" if u < 1.6 else "nervous"
    else:
        v = clamp((u - t3) / 0.75)
        p = P2(KOF, lerp(0.7, 1.45, v), x - 200 * smooth(v), f=1)
        p = to_floor2(p, FL, SC2) if v > 0.6 else p
        expr = "shocked"
    person(st, p, SC2, YOU_COL, expr, 1, s, "YOU")
    d = ImageDraw.Draw(st)
    if u > t3:      # his papers fly
        v = clamp((u - t3) / 0.9)
        rng = np.random.default_rng(4)
        for j in range(10):
            a = rng.uniform(-2.6, -0.5)
            r_ = rng.uniform(120, 420) * v
            px, py = x - 40 + math.cos(a) * r_, FL - 260 + math.sin(a) * r_ + 300 * v * v
            rot = rng.uniform(0, 3) + v * 4
            cs, sn = math.cos(rot), math.sin(rot)
            pts = [(px + cs * dx - sn * dy, py + sn * dx + cs * dy) for dx, dy in ((-18, -24), (18, -24), (18, 24), (-18, 24))]
            poly(d, pts, (245, 245, 240, 255))
    st.alpha_composite(st2)
    n = int(np.interp(u, [0, D_T[0][1], D_T[1][1], t3, 3.4], [0, 1, 12, 47, 47]))
    return {"label": "47 NO'S.", "la": smooth(prog(u, 2.5, 2.7)), "counter": ("REJECTED", str(n)), "ccol": RED,
            "pop": max([max(0.0, 1 - abs(u - t) / 0.2) for _, t in D_T])}


# ---------------------------------------------------------------- 5 RAIN
R_FALL, R_LIE, R_BRO0, R_BRO1, R_UP0, R_UP1 = 0.9, 1.5, 1.0, 2.1, 2.3, 3.7


def scene_rain(st, u, s):
    sky2(st, (4, 6, 12), (16, 20, 32), stars=False)
    d = ImageDraw.Draw(st)
    city(d, 0, (18, 20, 34), 17, lit=0.25)
    ground2(d, (24, 26, 34), (90, 96, 120))
    flash = max(0.0, 1 - abs(u - 0.85) / 0.12)
    x = 620.0
    if u < R_FALL:
        p = P2(SAD, 0.5 + u * 0.9, x)
        expr = "sad"
    elif u < R_LIE:
        v = (u - R_FALL) / (R_LIE - R_FALL)
        p = blendp(P2(SAD, 0.5 + R_FALL * 0.9, x), to_floor2(P2(DIVE, lerp(3.3, 3.95, v), x, f=-1), FL, SC2), smooth(clamp(v * 2)))
        expr = "cry"
    elif u < R_UP0:
        p = to_floor2(P2(DIVE, 3.95, x, f=-1), FL, SC2)
        expr = "cry"
    else:
        v = clamp((u - R_UP0) / (R_UP1 - R_UP0))
        p = blendp(to_floor2(P2(DIVE, 3.95, x, f=-1), FL, SC2), P2(GETUP, lerp(1.7, 4.6, v), x, f=-1), smooth(clamp(v * 4)))
        expr = "determined" if v > 0.5 else "sad"
    # BRO comes back
    if u < R_BRO0:
        bx = -200
        pb = None
    else:
        bx = float(np.interp(u, [R_BRO0, R_BRO1], [-160, 330]))
        pb = walk2(bx * 1.0, bx) if u < R_BRO1 else blendp(walk2(330, 330), P2(POINT, 2.4, 330), smooth(prog(u, R_BRO1, R_BRO1 + 0.3)))
    if pb is not None:
        person(st, pb, SC2, BRO_COL, "determined", 1, s, "BRO")
        R.bubble(st, s, SC_[4][1] + R_BRO1, SC_[4][1] + R_UP1, "I GOT YOU.", pb["head"][0] + 40, pb["head"][1] - 120, 54)
    person(st, p, SC2, YOU_COL, expr, 1, s, "YOU")
    d = ImageDraw.Draw(st)
    # the phone message (MOM)
    if u < R_LIE + 0.3:
        a = smooth(prog(u, 0.05, 0.25)) * (1 - smooth(prog(u, R_LIE, R_LIE + 0.3)))
        bx_, by_ = 560, 620
        rrect(d, (bx_ - 300, by_, bx_ + 300, by_ + 190), 28, (245, 245, 250, int(240 * a)))
        ell(d, bx_ - 230, by_ + 60, 36, 36, (90, 200, 120, int(255 * a)))
        d.text(((bx_ - 252) * K, (by_ + 36) * K), "MOM", font=font(BOLD, 26 * K), fill=(255, 255, 255, int(255 * a)))
        d.text(((bx_ - 170) * K, (by_ + 28) * K), "COME BACK.", font=font(BOLD, 44 * K), fill=(20, 20, 26, int(255 * a)))
        d.text(((bx_ - 170) * K, (by_ + 92) * K), "GET A JOB.", font=font(BOLD, 44 * K), fill=(20, 20, 26, int(255 * a)))
    # rain
    rng = np.random.default_rng(int(s * 40))
    for _ in range(260):
        rx, ry = rng.uniform(-100, W), rng.uniform(0, H)
        line(d, [(rx, ry), (rx + 14, ry + 54)], (170, 190, 230, 120), 2)
    if flash > 0:
        st.alpha_composite(Image.new("RGBA", st.size, (220, 230, 255, int(150 * flash))))
    return {"label": "HE ALMOST QUIT." if u < R_BRO1 else None, "la": smooth(prog(u, 0.9, 1.1)) * (1 - smooth(prog(u, R_BRO1 - 0.2, R_BRO1)))}


def blendp(a, b, k):
    return C.blendp(a, b, k)


# ---------------------------------------------------------------- 6 RUN
RV = 640.0
OBST = [(0.75, "NO MONEY"), (1.95, "DOUBT"), (3.15, "FEAR")]
TCr, TAr, TLr = 0.16, 0.45, 0.2


def leap_pose2(v, x, sc=SC2):
    J = clip(JUMP)
    if v < TCr:
        return J.pts(lerp(J_C0, J_C1, v / TCr), floor=FL, scale=sc, x_lock=x)
    if v < TCr + TAr:
        k = (v - TCr) / TAr
        return J.pts(lerp(J_C1, J_A1, k), floor=FL - 280 * 4 * k * (1 - k), scale=sc, x_lock=x)
    return J.pts(lerp(J_A1, J_L1, clamp((v - TCr - TAr) / TLr)), floor=FL, scale=sc, x_lock=x)


def scene_run(st, u, s):
    dawn = smooth(clamp(u / 4.0))
    top = tuple(int(lerp(a, b, dawn)) for a, b in zip((8, 10, 24), (40, 36, 90)))
    bot = tuple(int(lerp(a, b, dawn)) for a, b in zip((26, 30, 56), (255, 160, 90)))
    sky2(st, top, bot, stars=dawn < 0.6)
    scroll = RV * u
    d = ImageDraw.Draw(st)
    if dawn > 0.2:
        g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        q = K / 4
        sy = FL - 200 - 500 * dawn
        gd.ellipse((540 * q - 400 * q, sy * q - 400 * q, 540 * q + 400 * q, sy * q + 400 * q), (255, 200, 120, int(150 * dawn)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * q)).resize(st.size, Image.BILINEAR))
        d = ImageDraw.Draw(st)
        ell(d, 540, sy, 90, 90, (255, 236, 190, int(255 * dawn)))
    city(d, scroll * 0.6, tuple(int(lerp(a, b, dawn)) for a, b in zip((24, 26, 46), (60, 40, 70))), 23, lit=0.4 * (1 - dawn))
    ground2(d, (34, 32, 40), (180, 150, 130), scroll)
    xs = {"YOU": 430.0, "BRO": 660.0}
    for t0, lab in OBST:      # walls rush in; both leap them
        wx = xs["YOU"] + 120 + RV * (t0 + TCr + TAr / 2 - u)
        if -200 < wx < W + 200:
            rrect(d, (wx - 40, FL - 190, wx + 40, FL), 6, (170, 60, 50, 255), outline=(90, 20, 20, 255), w=3)
            f = font(BOLD, 30 * K)
            for k, ch in enumerate(lab.replace(" ", "")[:8]):
                pass
            PW.spaced(d, wx * K, (FL - 250) * K, lab, f, (255, 255, 255, 255), 2 * K)
    for i, (nm, col) in enumerate((("YOU", YOU_COL), ("BRO", BRO_COL))):
        x = xs[nm]
        p = run2(scroll + i * 150, x)
        for t0, lab in OBST:
            tt = t0 - (0.0 if i == 0 else -0.12) - (0.0 if i == 0 else 0.0)
            tt = t0 + (0.0 if i == 0 else -0.25)
            v = u - tt
            L = TCr + TAr + TLr
            if 0 <= v < L:
                lp = leap_pose2(v, x)
                p = blendp(run2(scroll + i * 150, x), lp, smooth(clamp(v / 0.08)) * (1 - smooth(clamp((v - L + 0.08) / 0.08))))
        person(st, p, SC2, col, "determined", 1, s, nm)
    day = int(np.interp(u, [0, 4.2], [1, 1000]) ** 1.0)
    return {"label": "THEY KEPT GOING.", "la": smooth(prog(u, 0.2, 0.4)), "counter": ("DAY", f"{day:,}"), "ccol": GOLD if day > 900 else (246, 246, 250)}


# ---------------------------------------------------------------- 7 TOWER (3D)
TW_X, TW_Z, TW_W, TW_D, TW_H = 0.0, 900.0, 900.0, 500.0, 4200.0


def cuboid(d, cam, x0, x1, y0, y1, z0, z1, col):
    P_ = lambda x, y, z: cam.pt((x, y, z))   # noqa
    poly(d, [P_(x0, y0, z0), P_(x1, y0, z0), P_(x1, y1, z0), P_(x0, y1, z0)], col + (255,))
    side = (x0, x0) if cam.C[0] < x0 else (x1, x1)
    poly(d, [P_(side[0], y0, z0), P_(side[0], y0, z1), P_(side[0], y1, z1), P_(side[0], y1, z0)], tuple(int(v * 0.7) for v in col) + (255,))


def scene_tower(st, u, s):
    k = smooth(clamp(u / 2.0))
    cam = PCam((lerp(-330, 0, k), lerp(230, 2300, k), lerp(TW_Z - 700, TW_Z, k)), 0.05, lerp(0.02, -0.1, k), lerp(800, 4600, k), 1500, W, H, 0.62)
    sky2(st, (40, 40, 100), (255, 170, 100), stars=False)
    d = ImageDraw.Draw(st)
    sx, sy = cam.pt((1800, 1200, 9000))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    gd.ellipse(((sx - 450) * q, (sy - 450) * q, (sx + 450) * q, (sy + 450) * q), (255, 210, 130, 160))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    poly(d, [cam.pt((-6000, 0, -3000)), cam.pt((6000, 0, -3000)), cam.pt((6000, 0, 9000)), cam.pt((-6000, 0, 9000))], (50, 44, 56, 255))
    for bx in (-2400, -1500, 1500, 2300):      # neighbours
        cuboid(d, cam, bx - 300, bx + 300, 0, 1400 + abs(bx) * 0.3, TW_Z + 600, TW_Z + 900, (60, 56, 80))
    # the tower
    x0, x1, z0, z1 = TW_X - TW_W / 2, TW_X + TW_W / 2, TW_Z, TW_Z + TW_D
    cuboid(d, cam, x0, x1, 0, TW_H, z0, z1, (70, 96, 140))
    for y in np.arange(120, TW_H - 200, 150):
        for x in np.arange(x0 + 50, x1 - 50, 100):
            a = cam.pt((x, y, z0))
            b = cam.pt((x + 70, y + 110, z0))
            rrect(d, (a[0], b[1], b[0], a[1]), 2, (150, 190, 230, 255) if (int(x + y) // 50) % 3 else (255, 220, 150, 255))
    # the sign on top
    a = cam.pt((x0 + 40, TW_H - 40, z0 - 2))
    b = cam.pt((x1 - 40, TW_H - 260, z0 - 2))
    rrect(d, (a[0], a[1], b[0], b[1]), 10, (20, 20, 26, 255), outline=GOLD + (255,), w=4)
    f = font(BOLD, max(8, int((b[1] - a[1]) * 0.45 * K)))
    PW.spaced(d, (a[0] + b[0]) / 2 * K, (a[1] + (b[1] - a[1]) * 0.25) * K, "YOU & BRO INC.", f, GOLD + (255,), 4 * K)
    # the entrance + the crowd walking in to work
    poly(d, [cam.pt((-140, 0, z0 - 1)), cam.pt((140, 0, z0 - 1)), cam.pt((140, 320, z0 - 1)), cam.pt((-140, 320, z0 - 1))], (255, 230, 170, 255))
    people = []
    for j in range(46):
        lane = (j % 6 - 2.5) * 70
        dist = (j * 97 + 180 * u) % 1300
        x, z = lane * (1 - dist / 1400), z0 - 1300 + dist
        people.append((cam.depth((x, 0, z)), x, z, dist))
    people.sort(key=lambda q: -q[0])
    for dep, x, z, dist in people:
        if dep < 200:
            continue
        p = walk3(dist + x, x, z, math.pi / 2)
        pts, sc = stick3(d, cam, p, (180, 182, 190))
        briefcase(d, pts["hr"], sc * 0.9)
    # YOU + BRO, front left, celebrating
    for i, (nm, col) in enumerate((("YOU", YOU_COL), ("BRO", BRO_COL))):
        p = pose3(JOY, 0.9 + (u * 1.0 + i * 0.6) % 1.6, (-420 + i * 130, z0 - 700), -math.pi / 2 + 0.3, S)
        if cam.depth(p["hip"]) > 250:
            hero3(st, cam, p, col, "happy", s, nm)
    return {"label": None}


# ---------------------------------------------------------------- frame
SCENES = {"fork": scene_fork, "bench": scene_bench, "fence": scene_fence, "doors": scene_doors, "rain": scene_rain,
          "run": scene_run, "tower": scene_tower}
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.45 + 0.65 * np.exp(-(((_xx - 540) / 760) ** 2 + ((_yy - 1050) / 1150) ** 2)))[..., None]


def frame_story(s):
    s = min(s, STORY_END - 0.01)
    nm, u, dur = scene_of(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    info = SCENES[nm](st, u, s) or {}
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.4, thr=180)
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
    acc = None
    for k in range(2):
        f = frame((i + k / 2) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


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
    for i in range(2):     # briefcases hit the road
        burst(2.0 + 0.2 * i + 0.3, 0.2, 100, 2500, 0.5, 3 + i)
    for k, (_, tno) in enumerate(D_T):     # door slams
        burst(SC_[3][1] + tno + (0.3 if k < 2 else 0.08), 0.3, 60, 1800, 0.8, 10 + k)
        mix_in(out, tone(70, 0.3, (1, 2), a=0.002, d=0.2), V(SC_[3][1] + tno + 0.1), 0.5, 0.0)
    burst(SC_[4][1] + 0.85, 1.5, 30, 600, 0.9, 20)      # thunder
    rain = noise(4.0, 21, lo=1500, hi=9000)[:int(4.0 * SR)] * 0.25
    mix_in(out, rain, V(SC_[4][1]), 0.6, 0.0)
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
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.4, 2.6, 3.9, 5.5, 7.4, 9.0, 10.5, 11.3, 12.4, 13.2, 14.0, 15.0,
                                                   16.3, 17.3, 18.6, 20.2, 21.0, 22.6, 24.4]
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
    with Pool(os.cpu_count() or 4) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
