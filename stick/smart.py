#!/usr/bin/env python3
"""HARD WORK vs SMART WORK - five short lessons, one picture each (LESSON n/5).

1 DIG ONE HOLE.     HARD digs five shallow holes; SMART digs one deep shaft and hits the gold vein under everyone.
2 ONE CHOP A DAY.   HARD chops frantically on DAY 1 and quits; SMART chops once a day (DAY 1 -> 365), the giant falls.
3 "LUCKY."          a crowd points at SMART on the top. Jump cuts: the ladder from the bottom of a pit, DAY 1 -> 1000.
4 FAIL FAST.        HARD is frozen at the start (ATTEMPT 0); SMART trips on a hurdle, gets up, clears the next one.
5 TAKE THE LEAP.    SMART runs and leaps the chasm into the sunrise; pull-out: HARD still digging small holes.
WORK HARD. / WORK SMART.

Motion (all CMU): dig 79_04, chop 79_01, point 18_11, ladder 14_33, scared 79_73, sad 79_71, run 09_01, walk 07_01,
trip 104_13 + fall 90_16, get up 140_01, hurdle 127_25, running leap 49_04, joy 79_69.

    python3 stick/smart.py --stills [t ...]   -> stick/smart/stills.png   (t = VIDEO seconds)
    python3 stick/smart.py stick/smart-work.mp4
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
import brand  # noqa
import race as R  # noqa
import money_chars as MC  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, outfit, S, GOLD  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
SPEED = 1.12
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "smart"
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"
TITLE = "Hard Work vs Smart Work: 5 Lessons in 25 Seconds 🧠 #shorts"

RED = (214, 62, 54)
GOLDC = (236, 190, 80)
WHITE = (246, 246, 250)

DIG, DIG_A, DIG_B = "079/79_04", 1.4, 2.75
CHOP, CH_A, CH_B, CH_HIT = "079/79_01", 2.25, 3.2, 3.0
POINT = "018/18_11"
LADDER, LAD_A, LAD_B = "014/14_33", 2.1, 5.2
SCARED, SAD, JOY = "079/79_73", "079/79_71", "079/79_69"
WALK, WALK_A, WALK_P, WALK_STRIDE = "007/07_01", 0.3, 1.2, 216.0
RUN, RUN_A, RUN_P, RUN_STRIDE = "009/09_01", 0.30, 0.742, 430.0
TRIP, DIVE, GETUP = "104/104_13", "090/90_16", "140/140_01"
HURD, HU_A, HU_B = "127/127_25", 0.5, 1.15
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05
RUNV = RUN_STRIDE / RUN_P          # run speed, world units / s
LOW = 107.0

# scenes (story seconds)
SC = [("dig", 0.0, 5.4), ("chop", 5.4, 10.6), ("luck", 10.6, 15.8), ("fail", 15.8, 21.2), ("leap", 21.2, 27.0)]
DUR_S = SC[-1][2]
VDUR = DUR_S / SPEED
NF = int(round(VDUR * FPS))
END_U = 3.55                       # in the leap scene: the ending lines start


def scene_of(s):
    for i, (nm, a, b) in enumerate(SC):
        if s < b or i == len(SC) - 1:
            return i, nm, s - a


# ---------------------------------------------------------------- pose helpers
def P(name, t, sx, sy, sc, f=1):
    return clip(name).pts(t, floor=sy, scale=sc, x_lock=sx, facing=f)


def blendp(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return {j: (lerp(a[j][0], b[j][0], k), lerp(a[j][1], b[j][1], k)) for j in a}


def norm_hip(p, hx, hy):
    dx, dy = hx - p["hip"][0], hy - p["hip"][1]
    return {j: (x + dx, y + dy) for j, (x, y) in p.items()}


def loopP(name, a, b, tt, sx, sy, sc, f=1, O=0.15):
    """play a..b in a loop (tt = seconds of playback) with a crossfaded seam"""
    T = b - a
    L = T - O
    tau = tt % L
    p = P(name, a + tau, sx, sy, sc, f)
    if tau < O:
        p = blendp(P(name, a + L + tau, sx, sy, sc, f), p, smooth(tau / O))
    return p


def walk_pose(dist, sx, sy, sc, f=1):
    return P(WALK, WALK_A + ((dist / WALK_STRIDE) % 1.0) * WALK_P, sx, sy, sc, f)


def run_pose(dist, sx, sy, sc, f=1):
    return P(RUN, RUN_A + ((dist / RUN_STRIDE) % 1.0) * RUN_P, sx, sy, sc, f)


def ladder_pose(ph, hx, hy, sc, f=1):
    T = LAD_B - LAD_A
    O = 0.18 * T
    tau = (ph % 1.0) * (T - O)

    def at(tt):
        return norm_hip(clip(LADDER).pts(LAD_A + tt, floor=0, scale=sc, x_lock=hx, facing=f), hx, hy)
    p = at(tau)
    if tau < O:
        p = blendp(at(T - O + tau), p, smooth(tau / O))
    return p


def to_screen(x, y, c):
    cx, cy, z = c
    return 540 + (x - cx) * z, 1000 + (y - cy) * z


def ease_cam(s, keys):
    if s <= keys[0][0]:
        return keys[0][1]
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if s < b:
            k = smooth((s - a) / (b - a))
            if va[2] != vb[2]:
                z = math.exp(lerp(math.log(va[2]), math.log(vb[2]), k))
            else:
                z = va[2]
            return (lerp(va[0], vb[0], k), lerp(va[1], vb[1], k), z)
    return keys[-1][1]


# the axe/shovel direction: forearm (elbow -> hand) of the grip hand
def grip(p):
    hx = (p["hl"][0] + p["hr"][0]) / 2
    hy = (p["hl"][1] + p["hr"][1]) / 2
    ex, ey = p["el"]
    dx, dy = p["hl"][0] - ex, p["hl"][1] - ey
    n = math.hypot(dx, dy) or 1
    return (hx, hy), (dx / n, dy / n)


def strike_offset():
    """where the axe head is at the moment of impact, relative to the feet (world units at z = 1)"""
    p = P(CHOP, CH_HIT, 0, 0, S)
    (hx, hy), (dx, dy) = grip(p)
    return hx + dx * 80 * S, hy + dy * 80 * S


def shovel_tip_off():
    p = P(DIG, 1.6, 0, 0, S)
    hx, hy = p["hl"]
    ex, ey = p["el"]
    dx, dy = hx - ex, hy - ey
    n = math.hypot(dx, dy)
    return hx + dx / n * 100 * S


AXE_DX, AXE_DY = strike_offset()
TIP_DX = shovel_tip_off()


# ---------------------------------------------------------------- drawing a character
def face_z(st, p, expr, f, t, z):
    if abs(z - 1) < 0.06:
        face(ImageDraw.Draw(st), p, expr, f, t)
        return
    Rr = 60
    lay = Image.new("RGBA", (2 * Rr * K, 2 * Rr * K), (0, 0, 0, 0))
    face(ImageDraw.Draw(lay), {"head": (Rr, Rr), "neck": (Rr, Rr + 40)}, expr, f, t)
    n = max(2, int(2 * Rr * K * z))
    lay = lay.resize((n, n), Image.LANCZOS)
    hx, hy = p["head"]
    st.paste(lay, (int((hx - Rr * z) * K), int((hy - Rr * z) * K)), lay)


def char(st, p, sc, col, expr, f, t, alpha=1.0):
    if max(x for x, _ in p.values()) < -80 or min(x for x, _ in p.values()) > W + 80:
        return
    figure(st, p, sc, light=(0.4, -0.9), alpha=alpha)
    MC.S = sc
    outfit(ImageDraw.Draw(st), p, col, f, legs=False)
    MC.S = S
    face_z(st, p, expr, f, t, sc / S)


def tag(d, p, label, col, a, z=1.0):
    if a <= 0.02:
        return
    hx, hy = p["head"]
    PW.spaced(d, hx * K, (hy - 78 * z) * K, label, font(BOLD, int(34 * K * max(0.7, z))), col + (int(255 * a),), 3 * K)


def glow(st, x, y, r, col, a):
    if a <= 0.01:
        return
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for rr, al in ((r, 0.35), (r * 0.6, 0.6), (r * 0.3, 1.0)):
        gd.ellipse(((x - rr) * q, (y - rr) * q, (x + rr) * q, (y + rr) * q), col + (int(255 * a * al),))
    g = g.filter(ImageFilter.GaussianBlur(r * q * 0.35)).resize(st.size, Image.BILINEAR)
    st.alpha_composite(g)


# ---------------------------------------------------------------- skies
_BG = {}


def sky(st, key):
    if key not in _BG:
        pal = {"night": ((6, 8, 18), (22, 28, 52)), "forest": ((5, 10, 14), (18, 34, 40)),
               "luck": ((8, 8, 20), (34, 30, 60)), "track": ((6, 8, 16), (24, 26, 40)),
               "dawn": ((20, 18, 52), (250, 150, 90))}[key]
        h8, w8 = H * K // 8, W * K // 8
        k = np.linspace(0, 1, h8)[:, None, None] ** (1.6 if key == "dawn" else 1.0)
        a = np.array(pal[0], np.float32) * (1 - k) + np.array(pal[1], np.float32) * k
        a = np.broadcast_to(a, (h8, w8, 3))
        im = Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize((W * K, H * K), Image.BILINEAR)
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(len(key))
        for _ in range(140 if key != "dawn" else 50):
            x, y = rng.uniform(0, W), rng.uniform(0, H * 0.62)
            r = rng.uniform(0.8, 2.2)
            ell(d, x, y, r, r, (230, 235, 255, int(rng.uniform(60, 200) * (1 - y / (H * 0.7)))))
        if key in ("night", "forest", "luck"):
            g = Image.new("RGBA", im.size, (0, 0, 0, 0))
            mx, my = 820, 470
            ImageDraw.Draw(g).ellipse(((mx - 150) * K, (my - 150) * K, (mx + 150) * K, (my + 150) * K), (190, 205, 255, 60))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
            ell(ImageDraw.Draw(im), mx, my, 50, 50, (236, 240, 252, 255))
        _BG[key] = im
    st.alpha_composite(_BG[key])


def hills(d, c, base, amp, col, par, seed):
    cx, cy, z = c
    rng = np.random.default_rng(seed)
    hs = rng.uniform(0.2, 1.0, 40)
    off = cx * par
    pts = []
    for i in range(-2, 14):
        x = i * 110 - (off % 110)
        pts.append((x, base - amp * hs[(i + int(off // 110)) % 40] - cy * par * 0.4))
    pts += [(W + 300, H + 300), (-300, H + 300)]
    poly(d, pts, col + (255,))


def ground_band(d, c, x0, x1, y, col, rim=(120, 130, 170), depth=3000):
    a = to_screen(x0, y, c)
    b = to_screen(x1, y + depth, c)
    poly(d, [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], col + (255,))
    line(d, [(a[0], a[1]), (b[0], a[1])], rim + (255,), 4)


def chips(d, x, y, u, seed, col, n=10, spread=1.0, z=1.0, up=1.0):
    """debris burst from (x, y) screen, u = 0..1"""
    if not 0 <= u < 1:
        return
    rng = np.random.default_rng(seed)
    for _ in range(n):
        a = rng.uniform(math.pi * 1.05, math.pi * 1.95) if up > 0 else rng.uniform(0, 2 * math.pi)
        v = rng.uniform(120, 340) * spread * z
        px = x + math.cos(a) * v * u
        py = y + math.sin(a) * v * u * up + 500 * z * u * u
        r = rng.uniform(3, 8) * z * (1 - 0.5 * u)
        ell(d, px, py, r, r, col + (int(255 * (1 - u)),))


# ================================================================ LESSON 1: DIG ONE HOLE
D_SX = 260.0                      # SMART stands here (his shaft goes down under him)
D_PIT = (D_SX - 85, D_SX + TIP_DX + 70)
D_GOLD = 340.0                    # the gold vein, under everyone
D_RATE_S, D_RATE_H = 1.25, 2.0
H_X0, H_STEP, H_N = -440.0, 75.0, 5
H_DIG, H_WALK, H_U0 = (DIG_B - DIG_A) / D_RATE_H, 0.22, 0.1
D_HIT = 4.15                      # he reaches the gold


def dig_depth(u):
    return D_GOLD * smooth(clamp((u - 0.25) / (D_HIT - 0.25))) ** 0.9


def hard_dig_state(u):
    """(mode, x, hole index, k)"""
    per = H_DIG + H_WALK
    if u < H_U0:
        return "dig", H_X0, 0, 0.0
    i = int((u - H_U0) / per)
    if i >= H_N:
        return "sad", H_X0 + (H_N - 1) * H_STEP, H_N - 1, u - (H_U0 + H_N * per - H_WALK)
    r = (u - H_U0) - i * per
    if r < H_DIG or i == H_N - 1:
        return "dig", H_X0 + i * H_STEP, i, min(1.0, r / H_DIG)
    return "walk", H_X0 + i * H_STEP + H_STEP * (r - H_DIG) / H_WALK, i, (r - H_DIG) / H_WALK


def hard_hole_depth(i, u):
    m, x, j, k = hard_dig_state(u)
    if i < j or (i == j and m in ("walk", "sad")):
        return 26.0
    if i == j:
        return 26.0 * k
    return 0.0


def cam_dig(u):
    return ease_cam(u, [(0.0, (-20, 40, 1.05)), (3.6, (60, 150, 0.98)), (4.6, (170, 230, 1.12)), (5.4, (180, 240, 1.16))])


def shovel(d, p, z):
    (hx, hy), _ = grip(p)
    gx, gy = p["hl"]
    ex, ey = p["el"]
    dx, dy = gx - ex, gy - ey
    n = math.hypot(dx, dy) or 1
    dx, dy = dx / n, dy / n
    a = (gx - dx * 60 * S * z, gy - dy * 60 * S * z)
    tip = (gx + dx * 100 * S * z, gy + dy * 100 * S * z)
    line(d, [a, tip], (150, 108, 62, 255), 7 * z)
    nx, ny = -dy, dx
    bw, bl = 17 * z, 34 * z
    bx, by = tip[0] - dx * bl * 0.3, tip[1] - dy * bl * 0.3
    poly(d, [(bx + nx * bw, by + ny * bw), (bx + dx * bl + nx * bw * 0.6, by + dy * bl + ny * bw * 0.6),
             (bx + dx * bl * 1.15, by + dy * bl * 1.15),
             (bx + dx * bl - nx * bw * 0.6, by + dy * bl - ny * bw * 0.6), (bx - nx * bw, by - ny * bw)], (170, 178, 196, 255))
    return tip


def scene_dig(st, u, s):
    c = cam_dig(u)
    z = c[2]
    sky(st, "night")
    d = ImageDraw.Draw(st)
    hills(d, c, 980, 230, (20, 26, 48), 0.1, 3)
    hills(d, c, 1060, 170, (28, 36, 62), 0.2, 5)
    # soil cross-section (layers) + the gold vein
    for j, (y0, col) in enumerate(((0, (58, 40, 30)), (90, (48, 33, 26)), (200, (40, 28, 23)), (300, (33, 24, 21)), (430, (26, 20, 18)))):
        a = to_screen(-1500, y0, c)
        b = to_screen(1500, 3000, c)
        poly(d, [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], col + (255,))
    rng = np.random.default_rng(11)
    for _ in range(70):     # stones
        x, y = rng.uniform(-900, 1100), rng.uniform(30, 700)
        sx, sy = to_screen(x, y, c)
        r = rng.uniform(5, 14) * z
        ell(d, sx, sy, r * 1.4, r, (70, 56, 48, 255))
    hit = smooth(prog(u, D_HIT, D_HIT + 0.3))
    for k in range(48):     # gold nuggets
        x = -900 + k * 45 + rng.uniform(-15, 15)
        y = D_GOLD + 30 + rng.uniform(-14, 20)
        sx, sy = to_screen(x, y, c)
        r = rng.uniform(9, 18) * z
        near = 1 - clamp(abs(x - (D_SX + 60)) / 380)
        br = 0.45 + 0.55 * hit * near
        poly(d, [(sx - r, sy), (sx - r * 0.3, sy - r * 0.8), (sx + r * 0.8, sy - r * 0.5), (sx + r, sy + r * 0.3),
                 (sx, sy + r * 0.7)], tuple(int(v * br) for v in GOLDC) + (255,))
    # the ground surface
    gl = to_screen(-1500, 0, c)
    gr = to_screen(1500, 0, c)
    line(d, [gl, gr], (110, 90, 70, 255), 5 * z)
    # HARD's shallow holes
    for i in range(H_N):
        dep = hard_hole_depth(i, u)
        if dep <= 0:
            continue
        hx = H_X0 + i * H_STEP + TIP_DX
        a = to_screen(hx - 30, 0, c)
        b = to_screen(hx + 30, dep * 2, c)
        d.pieslice((a[0] * K, (a[1] - (b[1] - a[1]) / 2) * K, b[0] * K, b[1] * K), 0, 180, fill=(14, 10, 10, 255))
        pa = to_screen(hx + 34, 0, c)   # tiny dirt pile
        ell(d, pa[0] + 8 * z, pa[1], 16 * z, 8 * z * dep / 26, (78, 56, 40, 255))
    # SMART's shaft
    D = dig_depth(u)
    a = to_screen(D_PIT[0], 0, c)
    b = to_screen(D_PIT[1], D + 6, c)
    poly(d, [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], (14, 10, 10, 255))
    line(d, [(a[0], a[1]), (a[0], b[1]), (b[0], b[1]), (b[0], a[1])], (90, 70, 55, 255), 3 * z)
    pile = clamp(D / D_GOLD)
    px0 = to_screen(D_PIT[1] + 10, 0, c)
    px1 = to_screen(D_PIT[1] + 260, 0, c)
    ph = 110 * pile * z
    poly(d, [(px0[0], px0[1]), (lerp(px0[0], px1[0], 0.35), px0[1] - ph), (lerp(px0[0], px1[0], 0.6), px0[1] - ph * 0.8),
             (px1[0], px1[1])], (78, 56, 40, 255))
    # gold light when he hits it
    if hit > 0:
        gx, gy = to_screen(D_SX + 60, D_GOLD + 20, c)
        glow(st, gx, gy, 420 * z, (255, 200, 90), hit * (0.8 + 0.2 * math.sin(s * 9)))
        d = ImageDraw.Draw(st)
    # SMART
    sc = S * z
    sx, sy = to_screen(D_SX, D, c)
    if u < D_HIT + 0.25:
        p = loopP(DIG, DIG_A, DIG_B, u * D_RATE_S, sx, sy, sc)
        tip = shovel(d, p, z)
        ph_ = (u * D_RATE_S) % (DIG_B - DIG_A - 0.15)
        for kk in range(int(u * D_RATE_S / (DIG_B - DIG_A - 0.15)) + 1):     # dirt thrown out
            t0 = (kk * (DIG_B - DIG_A - 0.15) + 0.72) / D_RATE_S
            if t0 <= u < t0 + 0.55 and t0 < D_HIT:
                v = (u - t0) / 0.55
                ax, ay = to_screen(D_SX + TIP_DX, dig_depth(t0), c)
                bx, by = to_screen(D_PIT[1] + 120, -20, c)
                for q in range(6):
                    w_ = v + q * 0.03
                    ell(d, lerp(ax, bx, w_) + q * 6 * z, lerp(ay, by, w_) - 260 * z * 4 * w_ * (1 - w_) * (1 + 0.6 * (D / D_GOLD)),
                        7 * z, 6 * z, (92, 66, 46, 255))
        expr = "determined"
        if D_HIT <= u:
            p = blendp(p, P(JOY, 0.9, sx, sy, sc), smooth(prog(u, D_HIT, D_HIT + 0.25)))
    else:
        p = P(JOY, 0.9 + (u - D_HIT - 0.25) % 1.6, sx, sy, sc)
        expr = "happy"
    if u >= D_HIT:
        expr = "happy"
    char(st, p, sc, GOLDC, expr, 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "SMART", GOLDC, smooth(prog(u, 0.5, 0.8)) * (1 - smooth(prog(u, 3.2, 3.5))), z)
    # HARD
    m, x, i, k = hard_dig_state(u)
    sx, sy = to_screen(x, 0, c)
    if m == "dig":
        p = loopP(DIG, DIG_A, DIG_B, k * (DIG_B - DIG_A - 0.15), sx, sy, sc)
        if k > 0.88 and i < H_N - 1:
            p = blendp(p, walk_pose(0, sx, sy, sc), smooth((k - 0.88) / 0.12))
        if i == H_N - 1 and k >= 1:
            p = blendp(p, P(SAD, 0.5, sx, sy, sc), 1.0)
        shovel(d, p, z)
        expr = "nervous"
    elif m == "walk":
        p = walk_pose(k * H_STEP * z * 2, sx, sy, sc)
        if k > 0.7:
            p = blendp(p, P(DIG, DIG_A, sx, sy, sc), smooth((k - 0.7) / 0.3))
        shovel(d, p, z)
        expr = "nervous"
    else:
        a_ = loopP(DIG, DIG_A, DIG_B, (DIG_B - DIG_A - 0.15), sx, sy, sc)
        p = blendp(a_, P(SAD, 0.5 + min(k, 1.9), sx, sy, sc), smooth(clamp(k / 0.3)))
        expr = "tired"
    char(st, p, sc, RED, expr, 1, s)
    tag(ImageDraw.Draw(st), p, "HARD", (255, 110, 96), smooth(prog(u, 0.5, 0.8)) * (1 - smooth(prog(u, 3.2, 3.5))), z)
    if D_HIT <= u < D_HIT + 1.0:     # sparkles
        v = (u - D_HIT) / 1.0
        gx, gy = to_screen(D_SX + 60, D_GOLD, c)
        chips(ImageDraw.Draw(st), gx, gy, v, 5, (255, 220, 120), n=26, spread=1.3, z=z)
    return {"lesson": 1, "label": "DIG ONE HOLE.", "la": smooth(prog(u, 0.9, 1.1)),
            "sub": ("DEPTH", f"{int(D / 3.4)} m") if u > 1.0 else None, "subcol": GOLDC if u >= D_HIT else WHITE,
            "pop": max(0.0, 1 - abs(u - D_HIT - 0.1) / 0.3)}


# ================================================================ LESSON 2: ONE CHOP A DAY
C_SX = 150.0
C_TX0 = C_SX + AXE_DX - 4            # trunk left edge (the axe lands here)
C_TW, C_TH = 170.0, 640.0
C_NH = -AXE_DY                       # notch height
CHOPS = [0.25, 1.25, 2.15, 2.85, 3.4, 3.85, 4.2]
DAYS = [1, 2, 50, 120, 240, 330, 365]
C_FALL = 4.2 + 0.5 * 0.79 + 0.12
CH_X = -440.0
CH_TX0 = CH_X + AXE_DX - 4
H_CHOPS = [0.1, 0.55, 1.0, 1.45]


def chop_len(k):
    gap = (CHOPS[k + 1] - CHOPS[k]) if k + 1 < len(CHOPS) else 0.6
    return min(CH_B - CH_A, gap - 0.05)


def chop_hits():
    return [CHOPS[k] + chop_len(k) * (CH_HIT - CH_A) / (CH_B - CH_A) for k in range(len(CHOPS))]


C_HITS = chop_hits()
H_HITS = [t + 0.42 * (CH_HIT - CH_A) / (CH_B - CH_A) for t in H_CHOPS]


def chop_pose(u, sched, lens, sx, sy, sc, f=1):
    k = max([i for i, t in enumerate(sched) if t <= u], default=-1)
    if k < 0:
        return P(CHOP, CH_A, sx, sy, sc, f)
    L = lens[k]
    r = (u - sched[k]) / L
    p = P(CHOP, lerp(CH_A, CH_B, clamp(r)), sx, sy, sc, f)
    if k + 1 < len(sched):        # blend back up into the next swing
        nxt = sched[k + 1]
        if u > nxt - 0.12:
            p = blendp(p, P(CHOP, CH_A, sx, sy, sc, f), smooth((u - (nxt - 0.12)) / 0.12))
        elif r > 1:
            p = blendp(p, P(CHOP, CH_A, sx, sy, sc, f), 0.25 * smooth(clamp((r - 1) * 2)))
    return p


def axe(d, p, z):
    (gx, gy), (dx, dy) = grip(p)
    a = (gx - dx * 30 * S * z, gy - dy * 30 * S * z)
    hd = (gx + dx * 80 * S * z, gy + dy * 80 * S * z)
    line(d, [a, hd], (150, 108, 62, 255), 7 * z)
    nx, ny = -dy, dx
    poly(d, [(hd[0] + nx * 4 * z, hd[1] + ny * 4 * z), (hd[0] + nx * 30 * z + dx * 16 * z, hd[1] + ny * 30 * z + dy * 16 * z),
             (hd[0] + nx * 30 * z - dx * 16 * z, hd[1] + ny * 30 * z - dy * 16 * z),
             (hd[0] - nx * 8 * z, hd[1] - ny * 8 * z)], (190, 198, 214, 255))


def tree(d, c, x0, w, h, nh, notch, ang, scale=1.0, hinge_right=True):
    """trunk with a notch (depth `notch` from the left) at height nh; the part above rotates `ang` (rad) about the hinge"""
    z = c[2]
    hx, hy = x0 + w, -nh
    ca, sa = math.cos(ang), math.sin(ang)

    def R_(x, y):
        dx, dy = x - hx, y - hy
        return to_screen(hx + dx * ca - dy * sa, hy + dx * sa + dy * ca, c)

    bark, dark = (88, 64, 46), (60, 44, 32)
    nd = min(notch, w - 12)
    nw = 0.18 * nd + 6
    # stump (below the notch)
    poly(d, [to_screen(x0, 0, c), to_screen(x0, -nh + nw, c), to_screen(x0 + nd, -nh, c), to_screen(x0 + w, -nh, c), to_screen(x0 + w, 0, c)], bark + (255,))
    for rx in (-30, w + 30):   # roots
        poly(d, [to_screen(x0 + (0 if rx < 0 else w), -40, c), to_screen(x0 + rx, 4, c), to_screen(x0 + w / 2, 4, c)], dark + (255,))
    # the upper part
    up = [R_(x0, -nh - nw), R_(x0 + nd, -nh), R_(x0 + w, -nh), R_(x0 + w - 6, -h), R_(x0 + 6, -h)]
    poly(d, up, bark + (255,))
    for j in range(5):
        xx = x0 + w * (0.2 + 0.15 * j)
        line(d, [R_(xx, -nh - 20 - j * 13), R_(xx + 4, -h + 30)], dark + (255,), 3 * z)
    rng = np.random.default_rng(int(w))
    for k in range(9):   # canopy: low-poly blobs
        cx_ = x0 + w / 2 + rng.uniform(-1, 1) * w * 1.5 * scale
        cy_ = -h - rng.uniform(0, 260) * scale
        r = rng.uniform(110, 170) * scale
        g = int(rng.uniform(40, 62))
        pts = [R_(cx_ + r * math.cos(a), cy_ + r * 0.8 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
        poly(d, pts, (18, g, 38, 255))


def cam_chop(u):
    return ease_cam(u, [(0.0, (-70, -250, 0.84)), (2.5, (-60, -250, 0.86)), (3.3, (230, -280, 1.0)),
                        (C_FALL, (240, -280, 1.02)), (C_FALL + 0.5, (420, -260, 0.7)), (5.2, (430, -260, 0.7))])


def scene_chop(st, u, s):
    c = cam_chop(u)
    # shake on the hits and the fall
    sh = 0.0
    for at, amp in [(t, 7) for t in C_HITS] + [(C_FALL + 0.75, 26)]:
        if at <= u < at + 0.3:
            sh = amp * (1 - (u - at) / 0.3)
    c = (c[0] + sh * math.sin(u * 90) / c[2], c[1] + sh * math.cos(u * 77) / c[2], c[2])
    z = c[2]
    sky(st, "forest")
    d = ImageDraw.Draw(st)
    hills(d, c, 900, 260, (12, 26, 30), 0.1, 7)
    for k in range(14):     # background pines
        x = -1400 + k * 230 - c[0] * 0.35
        bx, by = 540 + (x - c[0] * 0.0) * z * 0.6, 1000 + (0 - c[1]) * z - 10
        hh = (260 + 90 * ((k * 7) % 3)) * z
        poly(d, [(bx - 70 * z, by), (bx, by - hh), (bx + 70 * z, by)], (14, 36, 36, 255))
    ground_band(d, c, -2000, 2500, 0, (20, 30, 24), rim=(60, 90, 70))
    # HARD's tree: a few scratches
    hn = sum(1 for t in H_HITS if t <= u) * 6
    tree(d, c, CH_TX0, 90, 520, C_NH, hn, 0.0, 0.7)
    # SMART's giant
    nk = sum(1 for t in C_HITS if t <= u)
    notch = (C_TW - 14) * (nk / len(CHOPS)) ** 0.85
    ang = 0.0
    if u > C_FALL:
        v = clamp((u - C_FALL) / 0.85)
        ang = (math.pi / 2 - 0.08) * v * v
    tree(d, c, C_TX0, C_TW, C_TH, C_NH, notch, ang, 1.0)
    d = ImageDraw.Draw(st)
    for t in C_HITS:   # wood chips
        if t <= u < t + 0.5:
            ax, ay = to_screen(C_TX0 + 6, -C_NH, c)
            chips(d, ax, ay, (u - t) / 0.5, int(t * 100), (226, 190, 140), n=12, spread=0.8, z=z)
    for t in H_HITS:
        if t <= u < t + 0.4:
            ax, ay = to_screen(CH_TX0 + 6, -C_NH, c)
            chips(d, ax, ay, (u - t) / 0.4, int(t * 100) + 3, (226, 190, 140), n=5, spread=0.5, z=z)
    if C_FALL + 0.75 <= u < C_FALL + 1.6:    # the crash: dust
        v = (u - C_FALL - 0.75) / 0.85
        bx, by = to_screen(C_TX0 + C_TW + 350, 0, c)
        rng = np.random.default_rng(3)
        for _ in range(34):
            a = rng.uniform(math.pi, 2 * math.pi)
            r = rng.uniform(60, 420) * v * z
            rr = rng.uniform(16, 40) * z * (0.6 + v)
            ell(d, bx + math.cos(a) * r * 1.6, by + math.sin(a) * r * 0.35, rr, rr * 0.7, (120, 110, 100, int(150 * (1 - v))))
    sc = S * z
    # SMART
    sx, sy = to_screen(C_SX, 0, c)
    lens = [chop_len(k) for k in range(len(CHOPS))]
    p = chop_pose(u, CHOPS, lens, sx, sy, sc)
    expr = "determined"
    if u > C_FALL + 0.3:
        p = blendp(p, P(JOY, 0.9 + max(0.0, u - C_FALL - 0.55) % 1.6, sx, sy, sc), smooth(prog(u, C_FALL + 0.3, C_FALL + 0.55)))
        expr = "happy"
    else:
        axe(d, p, z)
    char(st, p, sc, GOLDC, expr, 1, s)
    # HARD: frantic on DAY 1, then quits and walks away
    hx = CH_X
    if u < 1.9:
        sx, sy = to_screen(hx, 0, c)
        p = chop_pose(u, H_CHOPS, [0.42] * 4, sx, sy, sc)
        axe(ImageDraw.Draw(st), p, z)
        expr = "angry"
    elif u < 2.8:
        sx, sy = to_screen(hx, 0, c)
        p = blendp(chop_pose(1.87, H_CHOPS, [0.42] * 4, sx, sy, sc), P(SAD, 0.5 + (u - 1.9) * 1.4, sx, sy, sc), smooth(prog(u, 1.9, 2.1)))
        expr = "tired"
    else:
        hx = CH_X - 180 * (u - 2.8)
        sx, sy = to_screen(hx, 0, c)
        p = blendp(P(SAD, 0.5 + 0.9 * 1.4, sx, sy, sc), walk_pose((u - 2.8) * 180 * z, sx, sy, sc, -1), smooth(prog(u, 2.8, 3.0)))
        expr = "tired"
    char(st, p, sc, RED, expr, -1 if u > 2.8 else 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "HARD", (255, 110, 96), smooth(prog(u, 0.3, 0.6)) * (1 - smooth(prog(u, 1.8, 2.0))), z)
    hh = p["head"]
    R.bubble(st, u, 2.0, 2.9, "I QUIT.", hh[0], hh[1] - 60 * z, size=40)
    # the DAY counter rolls between the hits
    k = max([i for i, t in enumerate(C_HITS) if t <= u], default=-1)
    if k < 0:
        day = 1
    elif k + 1 < len(C_HITS):
        day = int(lerp(DAYS[k], DAYS[k + 1], smooth(clamp((u - C_HITS[k]) / (C_HITS[k + 1] - C_HITS[k])))))
    else:
        day = DAYS[-1]
    pop = max([max(0.0, 1 - abs(u - t - 0.05) / 0.18) for t in C_HITS])
    return {"lesson": 2, "label": "ONE CHOP A DAY.", "la": smooth(prog(u, 0.2, 0.4)),
            "sub": ("DAY", str(day)), "subcol": GOLDC if day >= 365 else WHITE, "pop": pop * 0.5}


# ================================================================ LESSON 3: "LUCKY."
L_TOP = -1100.0
L_PL0, L_PL1 = 250.0, 950.0          # plateau
L_PIT1, L_PFLOOR = 1260.0, 450.0
L_HIPX = L_PL1 + 96.0                # on the ladder (facing -1, hands on the rails)
L_LADX = L_PL1 + 22.0
L_SEGS = [(1.6, 2.5, 330.0, 1, 80), (2.5, 3.4, -400.0, 420, 560), (3.4, 4.3, -960.0, 930, 1000)]
L_CLIMB = 220.0                      # units per s on the ladder (time-lapse feel)
L_OUT0, L_OUT1 = 4.3, 4.65
CROWD = [(-170.0, (110, 120, 160)), (-40.0, (160, 112, 124)), (90.0, (118, 148, 112))]


def luck_hip(u):
    for t0, t1, y0, d0, d1 in L_SEGS:
        if t0 <= u < t1 or (t1 == L_SEGS[-1][1] and u >= t1):
            return y0 - L_CLIMB * (min(u, t1) - t0), lerp(d0, d1, clamp((u - t0) / (t1 - t0)))
    return L_SEGS[0][2], 1


def cam_luck(u):
    if u < 1.6:
        return ease_cam(u, [(0.0, (170, -560, 0.8)), (1.6, (190, -580, 0.84))])
    if u < 4.45:
        hy, _ = luck_hip(u)
        return (L_HIPX - 90, hy - 40, 1.0)
    hy, _ = luck_hip(4.3)
    return ease_cam(u, [(4.45, (L_HIPX - 120, hy - 40, 1.0)), (5.2, (420, -330, 0.39))])


def day_y(day):
    return L_PFLOOR - 120 - (day - 1) / 999 * (L_PFLOOR - 120 - L_TOP - 40)


def scene_luck(st, u, s):
    c = cam_luck(u)
    z = c[2]
    sky(st, "luck")
    d = ImageDraw.Draw(st)
    hills(d, c, 1000, 240, (24, 22, 46), 0.08, 9)
    ground_band(d, c, -2500, L_PL0, 0, (22, 22, 34), rim=(90, 90, 130))
    ground_band(d, c, L_PIT1, 3500, 0, (22, 22, 34), rim=(90, 90, 130))
    ground_band(d, c, L_PL1, L_PIT1, L_PFLOOR, (14, 14, 22), rim=(70, 70, 100))
    # the plateau (rock) + the pit walls
    poly(d, [to_screen(L_PL0, 0, c), to_screen(L_PL0 + 30, L_TOP, c), to_screen(L_PL1, L_TOP, c), to_screen(L_PL1, L_PFLOOR + 50, c),
             to_screen(L_PL0, L_PFLOOR + 50, c)], (40, 38, 58, 255))
    poly(d, [to_screen(L_PIT1, 0, c), to_screen(L_PIT1, L_PFLOOR + 50, c), to_screen(L_PIT1 + 600, L_PFLOOR + 50, c), to_screen(L_PIT1 + 600, 0, c)], (30, 30, 44, 255))
    rng = np.random.default_rng(21)
    for _ in range(40):   # rock facets
        x, y = rng.uniform(L_PL0 + 40, L_PL1 - 10), rng.uniform(L_TOP + 30, L_PFLOOR)
        a = to_screen(x, y, c)
        r = rng.uniform(30, 70) * z
        poly(d, [(a[0], a[1] - r), (a[0] + r, a[1]), (a[0], a[1] + r * 0.6), (a[0] - r * 0.7, a[1])], (48, 46, 70, 255))
    line(d, [to_screen(L_PL0 + 30, L_TOP, c), to_screen(L_PL1, L_TOP, c)], (130, 130, 170, 255), 4 * z)
    # the ladder + DAY marks painted on the wall
    lx = L_LADX
    for rx in (lx - 14, lx + 14):
        line(d, [to_screen(rx, L_PFLOOR, c), to_screen(rx, L_TOP - 30, c)], (170, 130, 80, 255), 6 * z)
    y = L_PFLOOR - 20
    while y > L_TOP - 10:
        line(d, [to_screen(lx - 14, y, c), to_screen(lx + 14, y, c)], (170, 130, 80, 255), 5 * z)
        y -= 34
    f_ = font(BOLD, max(8, int(30 * K * z)))
    for day in (1, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000):
        a = to_screen(L_PL1 - 30, day_y(day), c)
        al = 200 if day < 1000 else 255
        col = (200, 200, 220, al) if day < 1000 else GOLDC + (255,)
        txt = f"DAY {day}"
        d.text((a[0] * K - f_.getlength(txt), a[1] * K - 15 * K * z), txt, font=f_, fill=col)
        line(d, [to_screen(L_PL1 - 22, day_y(day), c), to_screen(L_PL1, day_y(day), c)], col, 3 * z)
    sc = S * z
    # SMART
    if u < 1.6 or u >= L_OUT1:
        tx = L_PL1 - 110 if u >= L_OUT1 else 600
        sx, sy = to_screen(tx, L_TOP, c)
        glow(st, sx, sy - 120 * z, 260 * z, (255, 205, 100), 0.55)
        p = P(JOY, 0.9 + (u % 1.6), sx, sy, sc)
        if u >= L_OUT1:
            hy, _ = luck_hip(4.3)
            p = blendp(norm_hip(ladder_pose(4.3 * L_CLIMB / 93, 0, 0, sc, -1), *to_screen(L_HIPX - 140, hy - 30, c)), p,
                       smooth(prog(u, L_OUT1, L_OUT1 + 0.2)))
        char(st, p, sc, GOLDC, "happy", 1, s)
    elif u < L_OUT0:
        hy, _ = luck_hip(u)
        ph = (u - 1.6) * L_CLIMB / 93
        for g in (3, 2, 1):     # fast-forward ghosts
            gu = u - g * 0.035
            if gu < [t0 for t0, *_ in L_SEGS if t0 <= u][-1]:
                continue
            ghy, _ = luck_hip(gu)
            gp = ladder_pose((gu - 1.6) * L_CLIMB / 93, *to_screen(L_HIPX, ghy, c), sc, -1)
            figure(st, gp, sc, light=(0.4, -0.9), alpha=0.18 * (4 - g))
        p = ladder_pose(ph, *to_screen(L_HIPX, hy, c), sc, -1)
        char(st, p, sc, GOLDC, "determined", -1, s)
    else:
        hy, _ = luck_hip(4.3)
        v = smooth(prog(u, L_OUT0, L_OUT1))
        a = ladder_pose((4.3 - 1.6) * L_CLIMB / 93, *to_screen(L_HIPX, hy, c), sc, -1)
        b = norm_hip(a, *to_screen(lerp(L_HIPX, L_HIPX - 140, v), lerp(hy, hy - 30, v), c))
        char(st, b, sc, GOLDC, "determined", -1, s)
    # the crowd (pointing up at him)
    d = ImageDraw.Draw(st)
    for i, (x, col) in enumerate(CROWD):
        sx, sy = to_screen(x, 0, c)
        p = loopP(POINT, 2.0, 2.85, u * 0.7 + i * 0.27, sx, sy, sc)
        char(st, p, sc, col, "smug", 1, s)
    for i, (x, col) in enumerate(CROWD):
        sx, sy = to_screen(x, 0, c)
        words = ["LUCKY.", "SO LUCKY!", "LUCKY GUY."][i]
        R.bubble(st, u, [0.3, 0.8, 1.2][i], [0.8, 1.2, 1.6][i], words, sx + 20 * z, sy - 340 * z, size=48)
        if u > 4.7:
            R.bubble(st, u, 4.75 + 0.15 * i, 5.25, "LUCKY.", sx + 10 * z, sy - (330 + 90 * i) * z, size=30)
    if 1.6 <= u < L_OUT0:
        _, day = luck_hip(u)
        sub = ("DAY", str(int(day)))
    elif u >= L_OUT0:
        sub = ("DAY", "1000")
    else:
        sub = None
    lab = '"LUCKY."' if u < 1.6 else ("THEY DIDN'T SEE THIS." if u < 4.6 else "1000 DAYS.")
    return {"lesson": 3, "label": lab, "la": smooth(prog(u, 0.2, 0.4)) if u < 1.6 else 1.0,
            "sub": sub, "subcol": GOLDC if u >= L_OUT0 else WHITE, "pop": 0.0,
            "ff": 1.6 <= u < L_OUT0}


# ================================================================ LESSON 4: FAIL FAST
F_U0 = 0.1
F_TRIP, F_DIVE, F_LIE, F_UP0, F_UP1 = 0.95, 1.42, 1.85, 2.05, 3.3
F_HUR1 = RUNV * (F_TRIP - F_U0) + 62          # the hurdle he trips on
F_XDIVE = RUNV * (F_TRIP - F_U0) + 150
F_XLIE = F_XDIVE + 60
F_HOP = F_UP1 + 0.45                           # hurdle 2 takeoff
F_XHOP = F_XLIE + RUNV * (F_HOP - F_UP1)
F_HOPLEN = HU_B - HU_A
F_HUR2 = F_XHOP + RUNV * F_HOPLEN * 0.5
F_CUT = 4.7
F_HARD = -170.0


def fail_x(u):
    if u < F_U0:
        return 0.0
    if u < F_TRIP:
        return RUNV * (u - F_U0)
    if u < F_DIVE:
        v = (u - F_TRIP) / (F_DIVE - F_TRIP)
        return lerp(RUNV * (F_TRIP - F_U0), F_XDIVE, 1 - (1 - v) ** 2)
    if u < F_LIE:
        return lerp(F_XDIVE, F_XLIE, smooth((u - F_DIVE) / (F_LIE - F_DIVE)))
    if u < F_UP1:
        return F_XLIE
    return F_XLIE + RUNV * (u - F_UP1)


def fail_pose(u, c, sc):
    x = fail_x(u)
    sx, sy = to_screen(x, 0, c)
    z = c[2]
    runp = run_pose(x * z, sx, sy, sc)
    if u < F_U0:
        return P(RUN, RUN_A, sx, sy, sc)
    if u < F_TRIP - 0.05:
        return runp
    if u < F_UP0 - 0.1:
        v = clamp((u - (F_TRIP - 0.05)) / (F_DIVE - F_TRIP + 0.05))
        p = blendp(runp, P(TRIP, lerp(0.62, 1.18, v), sx, sy, sc), smooth(prog(u, F_TRIP - 0.05, F_TRIP + 0.08)))
        if u >= F_DIVE - 0.08:
            v2 = clamp((u - F_DIVE) / (F_LIE - F_DIVE))
            p = blendp(p, P(DIVE, lerp(3.3, 3.95, v2), sx, sy, sc, -1), smooth(prog(u, F_DIVE - 0.08, F_DIVE + 0.08)))
    else:
        v = clamp((u - F_UP0) / (F_UP1 - F_UP0))
        p = P(GETUP, lerp(1.7, 4.6, v), sx, sy, sc, -1)
        prev = P(DIVE, 3.95, sx, sy, sc, -1)
        p = blendp(prev, p, smooth(prog(u, F_UP0 - 0.1, F_UP0 + 0.15)))
        if u >= F_UP1 - 0.12:
            p = blendp(p, runp, smooth(prog(u, F_UP1 - 0.12, F_UP1 + 0.12)))
        if u >= F_HOP - 0.06:
            v = clamp((u - F_HOP) / F_HOPLEN)
            hp = P(HURD, lerp(HU_A, HU_B, v), sx, sy, sc)
            p = blendp(p, hp, smooth(prog(u, F_HOP - 0.06, F_HOP + 0.06)))
            if u >= F_HOP + F_HOPLEN - 0.08:
                p = blendp(p, runp, smooth(prog(u, F_HOP + F_HOPLEN - 0.08, F_HOP + F_HOPLEN + 0.08)))
    if F_DIVE <= u < F_UP1:      # the dive was captured onto a mat: put the body on the track
        low = max(y for _, y in p.values()) + 9 * sc / S
        k = smooth(prog(u, F_DIVE, F_LIE)) * (1 - smooth(prog(u, F_UP1 - 0.4, F_UP1)))
        p = {j: (x_, y_ + (sy - low) * k) for j, (x_, y_) in p.items()}
    return p


def cam_fail(u):
    if u >= F_CUT:
        return ease_cam(u, [(F_CUT, (F_HARD + 30, -170, 1.25)), (5.4, (F_HARD + 30, -160, 1.32))])
    fx = fail_x(u)
    k = smooth(prog(u, 0.2, 0.9))
    return (lerp(60, fx + 140, k), -240, lerp(0.8, 0.9, k))


def hurdle(d, c, x, ang=0.0, hit=0.0):
    z = c[2]
    hh = 92.0
    cs, sn = math.cos(ang), math.sin(ang)

    def T(px, py):   # rotate about the foot (x, 0)
        return to_screen(x + px * cs - py * sn, px * sn + py * cs, c)
    line(d, [T(0, 0), T(0, -hh)], (220, 220, 230, 255), 6 * z)
    line(d, [T(-18, 0), T(18, 0)], (220, 220, 230, 255), 6 * z)
    a, b = T(-6, -hh - 12), T(6, -hh + 12)
    for j in range(3):
        col = (230, 60, 60, 255) if j % 2 == 0 else (245, 245, 245, 255)
        q0, q1 = T(-6, -hh - 12 + j * 8), T(6, -hh - 12 + (j + 1) * 8)
        poly(d, [q0, (q1[0], q0[1]), q1, (q0[0], q1[1])], col)


def scene_fail(st, u, s):
    c = cam_fail(u)
    z = c[2]
    sky(st, "track")
    d = ImageDraw.Draw(st)
    for k in range(6):     # floodlights + stands
        x = -600 + k * 520 - c[0] * 0.3
        bx = 540 + (x - 0) * 0.5
        by = 1000 + (-520 - c[1]) * z * 0.6
        glow(st, bx, by, 140, (230, 235, 255), 0.35)
        d = ImageDraw.Draw(st)
        line(d, [(bx, by), (bx, by + 320)], (40, 42, 60, 255), 6)
        ell(d, bx, by, 18, 10, (240, 244, 255, 255))
    hills(d, c, 1020, 120, (22, 24, 38), 0.25, 12)
    ground_band(d, c, -2000, 4000, 0, (150, 58, 46), rim=(220, 120, 100))
    for j, y in enumerate((14, 60, 140)):
        line(d, [to_screen(-2000, y, c), to_screen(4000, y, c)], (235, 235, 240, 160), 3 * z)
    line(d, [to_screen(-30, 0, c), to_screen(-30, 200, c)], (245, 245, 250, 255), 7 * z)      # start line
    # hurdles
    ang1 = (math.pi / 2 - 0.1) * smooth(prog(u, F_TRIP, F_TRIP + 0.35))
    hurdle(d, c, F_HUR1, ang1)
    hurdle(d, c, F_HUR2)
    hurdle(d, c, F_HUR2 + 700)
    sc = S * z
    # HARD frozen at the start
    sx, sy = to_screen(F_HARD, 0, c)
    p = loopP(SCARED, 1.0, 6.0, u * 0.9 + 0.6, sx, sy, sc)
    char(st, p, sc, RED, "nervous" if u < F_CUT else "sad", 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "HARD", (255, 110, 96), smooth(prog(u, 0.1, 0.3)) * (1 - smooth(prog(u, 1.0, 1.2))), z)
    # SMART
    p = fail_pose(u, c, sc)
    lying = F_DIVE <= u < F_UP1
    char(st, p, sc, GOLDC, "shocked" if F_TRIP <= u < F_LIE else ("determined" if u < F_HOP + 0.8 else "happy"), -1 if lying else 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "SMART", GOLDC, smooth(prog(u, 0.1, 0.3)) * (1 - smooth(prog(u, 0.8, 1.0))), z)
    if F_LIE <= u < F_LIE + 0.5:
        bx, by = to_screen(F_XLIE + 40, 0, c)
        chips(d, bx, by, (u - F_LIE) / 0.5, 8, (210, 120, 100), n=14, spread=0.8, z=z)
    if F_LIE + 0.05 <= u < F_UP1:      # a FAIL stamp where he fell
        k = hq.pop(u, F_LIE + 0.05, 0.25)
        sx, sy = to_screen(F_XLIE + 30, -230, c)
        f_ = font(BOLD, max(4, int(84 * K * k * z)))
        PW.spaced(d, sx * K, sy * K, "FAIL", f_, (240, 70, 60, 255), 6 * K)
    if u < F_UP1:
        sub = ("ATTEMPT", "1")
    elif u < F_HOP + F_HOPLEN * 0.6:
        sub = ("ATTEMPT", "2")
    else:
        sub = ("ATTEMPT 2", "CLEARED")
    col = GOLDC if sub[1] == "CLEARED" else WHITE
    lab, la = "FAIL FAST.", smooth(prog(u, 0.3, 0.5))
    if u >= F_CUT:
        sub, col = ("ATTEMPT", "0"), (255, 110, 96)
        lab = "FEAR NEVER STARTS."
    pop = max(max(0.0, 1 - abs(u - F_UP1) / 0.2), max(0.0, 1 - abs(u - F_HOP - F_HOPLEN * 0.6) / 0.2))
    return {"lesson": 4, "label": lab, "la": la, "sub": sub, "subcol": col, "pop": pop * 0.6}


# ================================================================ LESSON 5: TAKE THE LEAP
E_GAP0, E_GAP1 = 0.0, 760.0
E_RUN0 = -720.0
E_TO = (E_GAP0 - 30) - E_RUN0
E_T0 = E_TO / RUNV                  # takeoff (crouch) starts
E_TC, E_TA, E_TL = 0.2, 1.0, 0.22
E_X1 = E_GAP1 + 110
E_APEX = 230.0
E_LAND = E_T0 + E_TC + E_TA
E_HX = -840.0


def leap_pose(u, c, sc):
    J = clip(JUMP)
    x0 = E_GAP0 - 30
    if u < E_T0:
        x = E_RUN0 + RUNV * u
        sx, sy = to_screen(x, 0, c)
        return run_pose(x * c[2], sx, sy, sc), (x, 0)
    v = u - E_T0
    if v < E_TC:
        sx, sy = to_screen(x0, 0, c)
        p = J.pts(lerp(J_C0, J_C1, v / E_TC), floor=sy, scale=sc, x_lock=sx)
        p = blendp(run_pose(x0 * c[2], sx, sy, sc), p, smooth(v / 0.1))
        return p, (x0, 0)
    if v < E_TC + E_TA:
        k = (v - E_TC) / E_TA
        wx = lerp(x0, E_X1, k)
        wy = -4 * E_APEX * k * (1 - k)
        sx, sy = to_screen(wx, wy, c)
        return J.pts(lerp(J_C1, J_A1, k), floor=sy, scale=sc, x_lock=sx), (wx, wy)
    sx, sy = to_screen(E_X1, 0, c)
    w_ = v - E_TC - E_TA
    if w_ < E_TL:
        return J.pts(lerp(J_A1, J_L1, w_ / E_TL), floor=sy, scale=sc, x_lock=sx), (E_X1, 0)
    a = J.pts(J_L1, floor=sy, scale=sc, x_lock=sx)
    return blendp(a, P(JOY, 0.9 + (w_ - E_TL) % 1.6, sx, sy, sc), smooth(clamp((w_ - E_TL) / 0.25))), (E_X1, 0)


def cam_leap(u):
    if u < E_T0:
        x = E_RUN0 + RUNV * u
        return (x + 170, -250, 0.86)
    keys = [(E_T0, (E_GAP0 - 30 + 170, -250, 0.86)), (E_T0 + E_TC + E_TA * 0.5, (380, -330, 0.62)), (E_LAND + 0.1, (E_X1 - 60, -250, 0.84)),
            (END_U, (E_X1 - 40, -250, 0.9)), (END_U + 1.4, (30, -260, 0.46)), (5.8, (30, -260, 0.45))]
    return ease_cam(u, keys)


def scene_leap(st, u, s):
    c = cam_leap(u)
    sh = 0.0
    if E_LAND <= u < E_LAND + 0.4:
        sh = 20 * (1 - (u - E_LAND) / 0.4)
    c = (c[0] + sh * math.sin(u * 90) / c[2], c[1] + sh * math.cos(u * 77) / c[2], c[2])
    z = c[2]
    sky(st, "dawn")
    sun = smooth(prog(u, 1.0, END_U + 1.0))
    sx, sy = to_screen(E_GAP1 + 900, -300 - 400 * sun, c)
    sx = 540 + (sx - 540) * 0.35
    glow(st, sx, sy, 520, (255, 190, 110), 0.5 + 0.5 * sun)
    d = ImageDraw.Draw(st)
    ell(d, sx, sy, 80, 80, (255, 236, 190, 255))
    hills(d, c, 1080, 220, (70, 46, 74), 0.1, 14)
    hills(d, c, 1140, 150, (52, 34, 58), 0.2, 15)
    # the two cliffs + the chasm
    for x0, x1 in ((-3500, E_GAP0), (E_GAP1, 3500)):
        a = to_screen(x0, 0, c)
        b = to_screen(x1, 4000, c)
        poly(d, [(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], (26, 18, 30, 255))
        line(d, [(a[0], a[1]), (b[0], a[1])], (200, 140, 120, 255), 4)
    g0, g1 = to_screen(E_GAP0, 0, c), to_screen(E_GAP1, 4000, c)
    for i in range(10):
        ya, yb = lerp(g0[1], g1[1], i / 10), lerp(g0[1], g1[1], (i + 1) / 10)
        v = 1 - i / 10
        poly(d, [(g0[0], ya), (g1[0], ya), (g1[0], yb), (g0[0], yb)], (int(10 + 30 * v), int(8 + 14 * v), int(16 + 30 * v), 255))
    line(d, [to_screen(E_GAP0, 0, c), to_screen(E_GAP0 + 40, 900, c)], (60, 40, 60, 255), 8 * z)
    line(d, [to_screen(E_GAP1, 0, c), to_screen(E_GAP1 - 50, 900, c)], (60, 40, 60, 255), 8 * z)
    sc = S * z
    # HARD, far behind, still digging small holes
    hx, hy = to_screen(E_HX, 0, c)
    for i in range(6):
        a = to_screen(E_HX + TIP_DX - 60 - i * 70, 0, c)
        d.pieslice(((a[0] - 24 * z) * K, (a[1] - 16 * z) * K, (a[0] + 24 * z) * K, (a[1] + 16 * z) * K), 0, 180, fill=(10, 8, 12, 255))
    p = loopP(DIG, DIG_A, DIG_B, u * 2.0, hx, hy, sc)
    shovel(d, p, z)
    char(st, p, sc, RED, "nervous", 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "HARD", (255, 110, 96), smooth(prog(u, END_U + 1.0, END_U + 1.4)), max(z, 0.7))
    # SMART
    p, (wx, wy) = leap_pose(u, c, sc)
    air = smooth(prog(u, E_T0 + E_TC - 0.05, E_T0 + E_TC + 0.1)) * (1 - smooth(prog(u, E_LAND, E_LAND + 0.4)))
    if air > 0 or u > E_LAND:
        gx, gy = p["hip"]
        glow(st, gx, gy - 30 * z, 300 * z, (255, 205, 100), max(air, 0.6 * smooth(prog(u, E_LAND, E_LAND + 0.5))))
        d = ImageDraw.Draw(st)
    if air > 0.2:   # speed trail
        for g in range(1, 5):
            gp, _ = leap_pose(u - g * 0.05, c, sc)
            figure(st, gp, sc, light=(0.4, -0.9), body=(255, 214, 120), alpha=0.16 * (5 - g) * air)
    char(st, p, sc, GOLDC, "determined" if u < E_LAND + 0.2 else "happy", 1, s)
    d = ImageDraw.Draw(st)
    tag(d, p, "SMART", GOLDC, smooth(prog(u, END_U + 1.0, END_U + 1.4)), max(z, 0.7))
    if E_LAND <= u < E_LAND + 0.55:   # landing shockwave
        v = (u - E_LAND) / 0.55
        lx, ly = to_screen(E_X1, 0, c)
        r = (60 + 320 * v) * z
        d.ellipse(((lx - r) * K, (ly - r * 0.22) * K, (lx + r) * K, (ly + r * 0.22) * K), outline=(255, 220, 150, int(255 * (1 - v))), width=int(6 * K * z))
        chips(d, lx, ly, v, 17, (220, 170, 130), n=16, spread=1.0, z=z)
    return {"lesson": 5, "label": "TAKE THE LEAP.", "la": smooth(prog(u, 0.25, 0.45)) * (1 - smooth(prog(u, END_U - 0.3, END_U))),
            "sub": None, "pop": 0.0, "hud": u < END_U, "slowmo": E_T0 + E_TC <= u < E_LAND}


SCENES = {"dig": scene_dig, "chop": scene_chop, "luck": scene_luck, "fail": scene_fail, "leap": scene_leap}


# ---------------------------------------------------------------- the frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.45 + 0.65 * np.exp(-(((_xx - 540) / 760) ** 2 + ((_yy - 1000) / 1150) ** 2)))[..., None]
CUTS = [b for _, _, b in SC[:-1]] + [SC[2][1] + 1.6, SC[2][1] + 2.5, SC[2][1] + 3.4, SC[3][1] + F_CUT]


def hud(im, info, s, u):
    d = ImageDraw.Draw(im)
    if not info.get("hud", True):
        return
    n = info["lesson"]
    a = smooth(prog(s, 0.5, 0.8))
    if a > 0.01:
        d.rounded_rectangle((W / 2 - 150, 84, W / 2 + 150, 148), 30, fill=(8, 8, 14, int(215 * a)), outline=(255, 255, 255, int(70 * a)), width=2)
        PW.spaced(d, W / 2, 96, f"LESSON {n}/5", font(BOLD, 40), (255, 255, 255, int(255 * a)), 5)
        for i in range(5):     # progress dots
            x = W / 2 - 48 + i * 24
            col = GOLDC + (int(255 * a),) if i < n else (90, 90, 110, int(255 * a))
            d.ellipse((x - 6, 162, x + 6, 174), fill=col)
    la = info.get("la", 1.0)
    if la > 0.01:
        lab = info["label"]
        size = 74 if len(lab) <= 16 else 60
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(sh), W / 2, 206, lab, font(BOLD, size), (0, 0, 0, int(200 * la)), 4)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        PW.spaced(d, W / 2, 202, lab, font(BOLD, size), (255, 255, 255, int(255 * la)), 4)
    sub = info.get("sub")
    if sub:
        lab, val = sub
        pop = 1 + 0.25 * info.get("pop", 0.0)
        PW.spaced(d, W / 2, 300, lab, font(SEMI, 28), (210, 214, 230, 255), 8)
        PW.spaced(d, W / 2, 336, val, font(BOLD, int(96 * pop)), info.get("subcol", WHITE) + (255,), 4)
    if info.get("ff"):
        PW.spaced(d, W - 120, 1700, "▶▶", font(BOLD, 64), (255, 255, 255, 200 if int(s * 4) % 2 == 0 else 90), 0)
    if info.get("slowmo"):
        PW.spaced(d, W / 2, 1700, "SLOW MOTION", font(SEMI, 30), (255, 230, 170, 180), 10)


def frame_story(s):
    i, nm, u = scene_of(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    info = SCENES[nm](st, u, s)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    hud(im, info, s, u)
    if nm == "leap" and u >= END_U:      # the two-line ending
        v = u - END_U
        text(im, W / 2, 230, "WORK HARD.", 104, a=smooth(prog(v, 0.15, 0.45)))
        text(im, W / 2, 360, "WORK SMART.", 104, col=GOLD, a=smooth(prog(v, 0.9, 1.2)))
    # flashes on the big hits
    for at, amt in ((SC[0][1] + D_HIT, 110), (SC[1][1] + C_FALL + 0.75, 90), (SC[4][1] + E_LAND, 120)):
        if at <= s < at + 0.2:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(amt * (1 - (s - at) / 0.2)))))
    for cs in CUTS:
        if abs(s - cs) < 0.12:
            im = whip(im, 1 - abs(s - cs) / 0.12)
        if 0 <= s - cs < 0.06:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 60)))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    acc = None
    for k in range(2):
        f = frame((i + k / 3) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "Hitman.mp3", 52.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.85, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def thud(at, g=0.8, f=55):
        mix_in(out, tone(f, 0.5, (1, 2), a=0.002, d=0.35), at, g, 0.0)
    # 1: scoops, gold
    per = (DIG_B - DIG_A - 0.15) / D_RATE_S
    t = 0.2
    while t < D_HIT:
        burst(V(t), 0.18, 300, 3000, 0.25, int(t * 100))
        t += per
    for i in range(H_N):
        burst(V(H_U0 + i * (H_DIG + H_WALK) + 0.2), 0.12, 400, 3500, 0.15, 70 + i)
    mix_in(out, tone(1320, 1.2, (1, 2, 3), a=0.004, d=0.8) * 0.35, V(D_HIT), 0.5, 0.0)
    mix_in(out, tone(1980, 1.0, (1, 2), a=0.004, d=0.6) * 0.25, V(D_HIT + 0.08), 0.4, 0.0)
    thud(V(D_HIT), 0.7, 70)
    # 2: chops, the crash
    for t in C_HITS:
        burst(V(SC[1][1] + t), 0.14, 150, 2500, 0.7, int(t * 100) + 9)
        thud(V(SC[1][1] + t), 0.5, 90)
    for t in H_HITS:
        burst(V(SC[1][1] + t), 0.1, 300, 3000, 0.3, int(t * 100) + 19)
    creak = tone(140, 0.8, (1, 1.5, 2.2), a=0.05, d=0.6, sweep=90)
    mix_in(out, creak * 0.4, V(SC[1][1] + C_FALL), 0.4, 0.0)
    burst(V(SC[1][1] + C_FALL + 0.75), 0.9, 40, 1500, 1.0, 31)
    thud(V(SC[1][1] + C_FALL + 0.75), 1.0, 45)
    # 3: jump cuts (tape whoosh)
    for t in (1.6, 2.5, 3.4):
        burst(V(SC[2][1] + t), 0.2, 2000, 9000, 0.3, int(t * 10) + 40)
    # 4: the fall, the clear
    burst(V(SC[3][1] + F_TRIP), 0.25, 200, 3000, 0.5, 51)
    burst(V(SC[3][1] + F_LIE), 0.4, 40, 900, 0.9, 52)
    thud(V(SC[3][1] + F_LIE), 0.8, 50)
    mix_in(out, tone(880, 0.6, (1, 2), a=0.003, d=0.4) * 0.3, V(SC[3][1] + F_HOP + F_HOPLEN * 0.6), 0.4, 0.0)
    # 5: the leap, the landing
    wh = noise(1.2, 61, lo=300, hi=3000)[:int(1.2 * SR)] * np.sin(np.linspace(0, math.pi, int(1.2 * SR)))
    mix_in(out, wh, V(SC[4][1] + E_T0 + E_TC), 0.35, 0.0)
    burst(V(SC[4][1] + E_LAND), 0.7, 40, 1400, 1.0, 62)
    thud(V(SC[4][1] + E_LAND), 1.0, 42)
    for cs in CUTS:   # whoosh on the cuts
        w_ = noise(0.25, int(cs * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, V(cs) - 0.2, 0.18, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.3, 2.0, 4.1, 5.5, 7.0, 9.0, 10.3, 12.0, 13.5, 14.5,
                                                   15.3, 16.5, 17.8, 18.8, 19.9, 21.0, 22.0, 23.0, 23.7, 24.0]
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
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "22",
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
