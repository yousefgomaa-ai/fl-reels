#!/usr/bin/env python3
"""HE DUG FOR THE DREAM. SHE HELD THE WEIGHT. - a night mountain cut open like a stage, a mine shaft going down.

WIFE catches a giant boulder (BILLS) rolling down the slope toward the shaft and holds it. Under her, HUSBAND digs
(DAY 1 -> 1,000, DEPTH climbing). More rocks pile on her (DOUBT, FAILURE, "THEY LAUGHED"); she slides back toward the
lip. TEMPTATION drives up in a gold car: "HE'S DIGGING FOR NOTHING." / "LET GO. COME WITH ME." She slips -
"I BELIEVE IN HIM." The last strike: a blue light fills the shaft. He climbs out, pushes with her, "NOW!" - they step
aside and the weight rolls over the shaft onto the gold car. HE DUG FOR IT. / SHE HELD FOR HIM.

Real capture: push high object 81_10, digging 79_04, ladder 14_33, run 09_01, walk 07_01, point 18_11, joy 79_69,
forward jump 16_05, idle 79_73.

    python3 stick/dig.py --stills [t ...]   -> stick/dig/stills.png
    python3 stick/dig.py stick/dig.mp4 [--silent]
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import hq  # noqa
import brand  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3  # noqa
from football import P3, floor_it, b3, clip_poly, glow_at, eye_cam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

PUSH, DIG, LADDER, RUN, WALK = "081/81_10", "079/79_04", "014/14_33", "009/09_01", "007/07_01"
POINT, JOY, HOP, IDLE = "018/18_11", "079/79_69", "016/16_05", "079/79_73"
RUN_A, RUN_P = 0.30, 0.742

SC = S * 1.4                  # character scale (about 340 units tall)
FRONT = -160.0                # the mountain's cut face
BACK = 900.0
SH = 150.0                    # the shaft: x in [-SH, SH]
SLOPE0 = 860.0                # foot of the slope
TH = 0.42                     # slope angle
R = 190.0                     # the big boulder (taller than her)
BX0 = 650.0                   # where she catches it
WZ, HZ = -110.0, 160.0
TOG_YAW = float(os.environ.get('TOG_YAW', '-0.9'))         # her and his depth while pushing (so they don't hide each other)

# ---------------------------------------------------------------- the story (story seconds)
CATCH = 1.15                  # she catches the boulder
W_RUN0 = 0.35
DIVE0, DIVE1 = 1.75, 3.0      # the camera dives down the shaft
ROCKS = [(4.25, "DOUBT", 62.0), (6.7, "FAILURE", 70.0), (8.0, "THEY LAUGHED", 76.0)]
CAR0, CAR1 = 8.9, 10.0        # the gold car drives in
T_OUT0, T_OUT1 = 10.1, 11.2   # TEMPTATION walks to the lip
SAY1, SAY2 = 11.3, 12.7
SLIP = 14.1
BELIEVE = 14.9
STRIKE = 16.7                 # the last strike
CLIMB0, CLIMB1 = 17.5, 19.5
OUT1 = 20.2                   # he is beside her
TOGETHER1 = 21.2
NOW = 21.3
RELEASE = 21.75
CRUSH = RELEASE + 1.0
END0 = 23.8
S_LINE1, S_LINE2 = 25.2, 25.9
S_END = 28.4


def bottom(s):
    """the shaft gets deeper as he digs"""
    return -float(np.interp(s, [0.0, 3.0, 9.0, 14.0, STRIKE], [640.0, 700.0, 1200.0, 1550.0, 1700.0]))


def depth_m(s):
    return int(round(np.interp(-bottom(s), [640.0, 1700.0], [40.0, 312.0])))


def day(s):
    return int(round(np.interp(s, [2.0, 3.2, 9.0, 14.1, BELIEVE, STRIKE - 0.05, STRIKE], [1, 1, 300, 700, 999, 999, 1000])))


# ---------------------------------------------------------------- the boulders
def slope_pt(u, r):
    """centre of a ball of radius r resting on the slope, u along the slope from its foot"""
    return np.array([SLOPE0 + u * math.cos(TH) - r * math.sin(TH), u * math.sin(TH) + r * math.cos(TH)])


def big_x(s):
    """the big boulder's centre x (on the flat, y = R)"""
    ks = [(CATCH, BX0), (CATCH + 0.18, BX0 - 16.0)]
    x = BX0 - 16.0
    for t0, _, _ in ROCKS:
        ks += [(t0, x), (t0 + 0.15, x - 20.0)]
        x -= 20.0
    ks += [(SLIP, x), (SLIP + 0.22, BX0 - 112.0), (OUT1 + 0.1, BX0 - 112.0), (TOGETHER1, BX0), (RELEASE, BX0)]
    ks = np.array(ks)
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


ROLL_L = 1400.0


def big_c(s):
    """centre (x, y) and rolled angle"""
    if s < 0.95:                                  # rolling down the slope
        u = ROLL_L * (1 - s / 0.95) ** 1.3
        c = slope_pt(u, R)
        return c, -(u + (SLOPE0 - BX0)) / R
    if s < CATCH:
        k = (s - 0.95) / (CATCH - 0.95)
        x = lerp(SLOPE0 - R * math.sin(TH), BX0, k)
        return np.array([x, R]), -(BX0 - x) / R
    if s < RELEASE:
        x = big_x(s)
        return np.array([x, R]), -(BX0 - x) / R
    u = min(1.0, (s - RELEASE) / (CRUSH - RELEASE))   # rolls left, hops the shaft, lands on the car
    x = lerp(BX0, CAR_STOP + 150, u ** 1.15)
    y = R
    if -SH - 60 < x < SH + 60:
        y += 110 * math.sin(math.pi * (SH + 60 - x) / (2 * SH + 120))
    if u >= 1.0:
        y = R + 60
    return np.array([x, y]), -(BX0 - x) / R


def small_rocks(s):
    """the rocks that roll down onto the big one: (centre, r, label, arrived)"""
    out = []
    bx = big_c(s)[0][0] if s < RELEASE else big_x(RELEASE)
    bx -= BX0
    rest_u = 70.0
    for i, (t0, lab, r) in enumerate(ROCKS):
        if s < t0 - 0.9:
            break
        u_rest = rest_u + r
        rest_u += 2 * r + 4
        k = clamp((s - (t0 - 0.9)) / 0.9)
        u = lerp(1500.0, u_rest, k ** 1.6)
        c = slope_pt(u, r) + np.array([bx + 20.0 * (i + 1), 0.0])
        if s >= RELEASE:                          # they stay up on the slope
            c = slope_pt(u_rest, r) + np.array([-40.0, 0.0])
        out.append((c, r, lab, -u / r, k >= 1))
    return out


# ---------------------------------------------------------------- pose helpers
def shift(p, dx=0.0, dy=0.0, dz=0.0):
    return {j: v + np.array([dx, dy, dz]) for j, v in p.items()}


def lean(p, ang, dirx):
    fx = (p["fl"][0] + p["fr"][0]) / 2
    fy = min(p["fl"][1], p["fr"][1])
    ca, sa = math.cos(ang), math.sin(ang)
    return {j: np.array([fx + (v[0] - fx) * ca + (v[1] - fy) * sa * dirx, fy + (v[1] - fy) * ca - (v[0] - fx) * sa * dirx, v[2]])
            for j, v in p.items()}


def loop(name, a, L, u, pos, heading, xf=0.18):
    """a seamless loop of clip window [a, a+L]: crossfade the end into the start"""
    ph = u % L
    p = P3(name, a + ph, pos, heading, SC)
    if ph > L - xf:
        q = P3(name, a + ph - L, pos, heading, SC)
        p = b3(p, q, smooth((ph - (L - xf)) / xf))
    return p


def run_at(x, z, heading, dist):
    return loop(RUN, RUN_A, RUN_P, dist / 520.0 * RUN_P, (x, z), heading, 0.1)


def walk_at(x, z, heading, dist):
    return loop(WALK, 0.3, 1.2, dist / 300.0 * 1.2, (x, z), heading, 0.12)


def hands(p):
    return (p["hl"] + p["hr"]) / 2


def push_at(bx, s, phase, z=WZ):
    """the real push, leaning into the boulder, its hands put on the boulder's surface"""
    ct = 6.5 + 2.6 * math.sin(s * 0.8 + phase)
    p = floor_it(lean(P3(PUSH, ct, (0.0, z), 0.0, SC), 0.05, 1), 4.0)
    h = hands(p)
    yy = clamp(h[1] - R, -R * 0.95, R * 0.95)
    rr = math.sqrt(max(1.0, R * R - z * z))
    surf = bx - math.sqrt(max(1.0, rr * rr - yy * yy))
    return shift(p, surf - h[0] - 6)


# ---------------------------------------------------------------- the three
def wife_pose(s):
    x0 = 210.0
    if s < W_RUN0:
        return P3(IDLE, 1.0 + s * 0.6, (x0, WZ), math.pi, SC)
    if s < CATCH - 0.1:
        k = (s - W_RUN0) / (CATCH - 0.1 - W_RUN0)
        tgt = push_at(BX0, CATCH, 0.0)["hip"][0]
        x = lerp(x0, tgt, smooth(k))
        p = run_at(x, WZ, 0.0, x - x0)
        if k < 0.2:
            p = b3(P3(IDLE, 1.0 + s * 0.6, (x0, WZ), math.pi, SC), p, k / 0.2)
        return p
    if s < RELEASE:
        bx = big_c(s)[0][0]
        p = push_at(bx, s, 0.0)
        if s < CATCH + 0.15:
            k = (s - (CATCH - 0.1)) / 0.25
            p = b3(run_at(p["hip"][0], WZ, 0.0, 400), p, smooth(k))
        return p
    return aside(push_at(big_x(RELEASE), RELEASE, 0.0), s, -320.0, 0.0)


def aside(last, s, dz, lag):
    """they hop out of the way (toward / away from the camera), then stand and watch, then joy"""
    u = s - RELEASE - lag
    x = last["hip"][0]
    z0 = last["hip"][2]
    heading = -math.pi / 2 if dz < 0 else math.pi / 2
    if u < 0:
        return last
    if u < 0.7:
        k = u / 0.7
        p = P3(HOP, lerp(0.95, 1.85, k), (x, lerp(z0, dz, smooth(k))), heading, SC)
        return b3(last, floor_it(p, 4.0), smooth(min(1.0, k * 4)))
    if s < END0:
        return b3(P3(HOP, 1.85, (x, dz), heading, SC), P3(IDLE, 1.0 + u * 0.4, (x, dz), math.pi, SC), smooth(clamp((u - 0.7) / 0.3)))
    k = smooth(prog(s, END0, END0 + 0.9))      # walk together to the lip and celebrate
    xe = lerp(x, 300.0 + (0 if dz < 0 else 140), k)
    ze = lerp(dz, -60.0 if dz < 0 else 40.0, k)
    if k < 1:
        return walk_at(xe, ze, math.pi if xe < x else 0.0, abs(xe - x))
    return P3(JOY, 0.9 + ((s - END0 - 0.9 + (0.0 if dz < 0 else 0.5)) % 1.6), (xe, ze), -math.pi / 2, SC)


def husband_pose(s):
    yb = bottom(min(s, STRIKE))
    if s < STRIKE + 0.05:
        p = loop(DIG, 3.52, 2.21, s, (-70.0, 0.0), 0.0, 0.2)
        return floor_it(shift(p, 0.0, yb), yb + 4.0)
    if s < CLIMB0:            # the diamond: a jump of joy at the bottom
        p = P3(JOY, 0.9 + (s - STRIKE) * 1.2, (-20.0, 0.0), -math.pi / 2, SC)
        return shift(floor_it(p, 4.0), 0.0, yb)
    if s < CLIMB1:            # up the ladder on the right wall
        k = (s - CLIMB0) / (CLIMB1 - CLIMB0)
        p = loop(LADDER, 2.1, 3.1, (s - CLIMB0) * 3.0, (0.0, 0.0), 0.0, 0.2)
        hy = lerp(yb + 170, 120.0, smooth(k))
        return shift(p, SH - 70 - p["hip"][0], hy - p["hip"][1])
    side = push_at(big_c(OUT1)[0][0], OUT1, 1.3, z=HZ)
    if s < OUT1:              # out of the shaft and over to her
        k = (s - CLIMB1) / (OUT1 - CLIMB1)
        x1 = side["hip"][0]
        x = lerp(SH + 30, x1, k)
        p = walk_at(x, lerp(0.0, HZ, k), 0.0, x - SH)
        if k < 0.3:
            top = loop(LADDER, 2.1, 3.1, (CLIMB1 - CLIMB0) * 3.0, (0.0, 0.0), 0.0, 0.2)
            top = shift(top, SH - 70 - top["hip"][0], 120.0 - top["hip"][1])
            p = b3(top, p, smooth(k / 0.3))
        return p
    if s < RELEASE:
        return push_at(big_c(s)[0][0], s, 1.3, z=HZ)
    return aside(push_at(big_x(RELEASE), RELEASE, 1.3, z=HZ), s, 300.0, 0.06)


def tempt_pose(s):
    if s < T_OUT0:
        return None
    if s < T_OUT1:
        k = (s - T_OUT0) / (T_OUT1 - T_OUT0)
        x = lerp(-560.0, -270.0, k)
        return walk_at(x, -60.0, 0.0, x + 560)
    if s < NOW + 0.25:
        if SAY1 <= s < SAY2 + 0.4:       # points down the shaft
            k = smooth(prog(s, SAY1, SAY1 + 0.3))
            pt = P3(POINT, 2.5 + 0.08 * math.sin(s * 2), (-270.0, -60.0), 0.0, SC)
            return b3(P3(IDLE, 1.0 + s * 0.5, (-270.0, -60.0), 0.0, SC), pt, k)
        return P3(IDLE, 1.0 + s * 0.5, (-270.0, -60.0), 0.0, SC)
    u = s - NOW - 0.25                 # sees it coming, runs for his life, stops, looks back
    stop = -1180.0
    x = max(stop, -270.0 - 700 * u)
    if x <= stop:
        v = (s - NOW - 0.25) - (270.0 - abs(stop)) / -700.0
        k = smooth(clamp((x - stop + 1e-9) * 0 + (u - (abs(stop) - 270.0) / 700.0) / 0.3))
        return b3(run_at(stop, -60.0, math.pi, abs(stop) - 270), P3(IDLE, 1.0 + s * 0.8, (stop, -60.0), 0.0, SC), k)
    if u < 0.2:
        return b3(P3(IDLE, 1.0 + s * 0.5, (-270.0, -60.0), 0.0, SC), run_at(x, -60.0, math.pi, 700 * u), u / 0.2)
    return run_at(x, -60.0, math.pi, 700 * u)


def car_x(s):
    if s < CAR0:
        return -2200.0
    k = clamp((s - CAR0) / (CAR1 - CAR0))
    return lerp(-2000.0, CAR_STOP, 1 - (1 - k) ** 2.2)


CAR_STOP = -760.0


# ---------------------------------------------------------------- the world
_RNG = np.random.default_rng(11)
STONES = [(_RNG.uniform(-2400, 2400), _RNG.uniform(-2400, -20), _RNG.uniform(5, 16), _RNG.uniform(0.7, 1.2)) for _ in range(520)]
STARS = [(_RNG.uniform(0, W), _RNG.uniform(0, H * 0.7), _RNG.uniform(0.6, 2.2), _RNG.uniform(0, 6.28)) for _ in range(160)]
STRATA = [(-120.0 - 210 * i + _RNG.uniform(-30, 30), _RNG.uniform(0, 6.28)) for i in range(12)]


def surface_y(x):
    return 0.0 if x < SLOPE0 else (x - SLOPE0) * math.tan(TH)


def draw_world(st, cam, s):
    d = ImageDraw.Draw(st)
    sky = np.linspace(0, 1, H * K, dtype=np.float32)[:, None]
    top, bot = np.array([5, 7, 20], np.float32), np.array([24, 30, 62], np.float32)
    col = top * (1 - sky) + bot * sky
    arr = np.repeat(col[:, None, :], W * K, axis=1).astype(np.uint8)
    st.paste(Image.fromarray(np.dstack([arr, np.full(arr.shape[:2], 255, np.uint8)]), "RGBA"))
    for x, y, r, ph in STARS:
        a = int(150 + 100 * math.sin(s * 2 + ph))
        ell(d, x, y, r, r, (230, 235, 255, a))
    mx, my = 190 - cam.yaw * 300, 560          # the moon (far away: barely moves)
    glow_at(st, [(mx, my)], 120, (200, 215, 255), 90, blur=0.8)
    ell(d, mx, my, 62, 62, (236, 240, 252, 255))
    ell(d, mx + 16, my - 10, 12, 12, (214, 220, 236, 255))
    ell(d, mx - 20, my + 18, 8, 8, (214, 220, 236, 255))

    def q(pts, col):
        sp = clip_poly(pts, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    for zz, col, amp, off in ((3600, (16, 20, 44), 520, 0.0), (2600, (20, 25, 52), 380, 2.0)):      # far ridges
        pts = [(x, amp * (0.5 + 0.5 * math.sin(x / 700 + off) * math.cos(x / 1300 + off)), zz) for x in np.arange(-5000, 5001, 250)]
        q(pts + [(5000, -50, zz), (-5000, -50, zz)], col)
    # the top of the ground and of the slope
    q([(-3000, 0, FRONT), (-SH, 0, FRONT), (-SH, 0, BACK), (-3000, 0, BACK)], (40, 44, 66))
    q([(SH, 0, FRONT), (SLOPE0, 0, FRONT), (SLOPE0, 0, BACK), (SH, 0, BACK)], (40, 44, 66))
    q([(-SH, 0, FRONT), (SH, 0, FRONT), (SH, 0, 160), (-SH, 0, 160)], (8, 8, 14))
    xe = 3000.0
    q([(SLOPE0, 0, FRONT), (xe, surface_y(xe), FRONT), (xe, surface_y(xe), BACK), (SLOPE0, 0, BACK)], (36, 40, 62))
    # the cut face of the mountain: earth with a hole for the shaft
    yb = bottom(s)
    E = (30, 32, 48)
    q([(-3000, 0, FRONT), (-SH, 0, FRONT), (-SH, -2600, FRONT), (-3000, -2600, FRONT)], E)
    q([(SH, 0, FRONT), (SLOPE0, 0, FRONT), (xe, surface_y(xe), FRONT), (xe, -2600, FRONT), (SH, -2600, FRONT)], E)
    q([(-SH, yb, FRONT), (SH, yb, FRONT), (SH, -2600, FRONT), (-SH, -2600, FRONT)], E)
    # the shaft inside: the back wall, lit by his lamp
    q([(-SH, 0, FRONT + 2), (SH, 0, FRONT + 2), (SH, yb, FRONT + 2), (-SH, yb, FRONT + 2)], (12, 12, 20))
    for y, ph in STRATA:                        # rock layers
        pts = []
        for x in np.arange(-2400, 2401, 120):
            if -SH - 4 < x < SH + 4:
                if pts:
                    sp = [cam.pt(p) for p in pts if cam.depth(p) > 30]
                    if len(sp) > 1:
                        line(d, sp, (40, 43, 62, 255), 3)
                pts = []
                continue
            yy = y + 18 * math.sin(x / 260 + ph)
            if yy < surface_y(x) - 10:
                pts.append((x, yy, FRONT - 1))
        sp = [cam.pt(p) for p in pts if cam.depth(p) > 30]
        if len(sp) > 1:
            line(d, sp, (40, 43, 62, 255), 3)
    for x, y, r, b in STONES:
        if -SH - r < x < SH + r and y > yb - r:
            continue
        if y > surface_y(x) - r:
            continue
        c = (x, y, FRONT - 1)
        if cam.depth(c) < 30:
            continue
        px, py = cam.pt(c)
        if not (-60 < px < W + 60 and -60 < py < H + 60):
            continue
        sc = cam.scale_at(c)
        ell(d, px, py, r * sc, r * 0.7 * sc, (int(48 * b), int(52 * b), int(74 * b), 255))
    for xe_ in (-SH, SH):                      # the shaft's edges
        a, b_ = (xe_, 0, FRONT), (xe_, yb, FRONT)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b_)], (70, 74, 100, 255), max(2, 5 * cam.scale_at(a)))
    a, b_ = (-SH, yb, FRONT), (SH, yb, FRONT)
    if cam.depth(a) > 30:
        line(d, [cam.pt(a), cam.pt(b_)], (70, 74, 100, 255), max(2, 5 * cam.scale_at(a)))
    # timber frames down the shaft and the ladder on the right wall
    for y in np.arange(-150, yb + 40, -230):
        a, b_ = (-SH, y, 40), (SH, y, 40)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b_)], (70, 48, 30, 255), max(2, 11 * cam.scale_at(a)))
    for xr in (SH - 6, SH - 44):
        a, b_ = (xr, 60, 10), (xr, yb, 10)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b_)], (120, 86, 52, 255), max(2, 6 * cam.scale_at(a)))
    for y in np.arange(40, yb, -38):
        a, b_ = (SH - 6, y, 10), (SH - 44, y, 10)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b_)], (120, 86, 52, 255), max(1.5, 5 * cam.scale_at(a)))
    # the headframe over the shaft, a pulley and a rope down to his bucket
    apex = (0, 380, 60)
    for b0 in ((-150, 0, 60), (150, 0, 60), (-150, 0, -60), (150, 0, -60)):
        if cam.depth(b0) > 30 and cam.depth(apex) > 30:
            line(d, [cam.pt(b0), cam.pt(apex)], (86, 60, 38, 255), max(2, 10 * cam.scale_at(apex)))
    if cam.depth(apex) > 30:
        px, py = cam.pt(apex)
        sc = cam.scale_at(apex)
        ell(d, px, py, 26 * sc, 26 * sc, None, (130, 130, 140, 255), max(2, 6 * sc))
        a = cam.pt((22, 380, 60))
        bb = cam.pt((22, yb + 120, 60))
        line(d, [a, bb], (150, 130, 100, 255), max(1.5, 3 * sc))
        lamp = (-60, 300, 60)                       # a lantern on the frame
        lx, ly = cam.pt(lamp)
        glow_at(st, [(lx, ly)], 90 * sc + 20, (255, 190, 110), 150, blur=0.7)
        ell(d, lx, ly, 10 * sc, 13 * sc, (255, 220, 150, 255))
    for x0 in (-1200, -820, 980):                  # a few dead trees
        b0 = (x0, surface_y(x0), 300)
        if cam.depth(b0) < 30:
            continue
        sc = cam.scale_at(b0)
        bx_, by_ = cam.pt(b0)
        line(d, [(bx_, by_), (bx_ + 6 * sc, by_ - 300 * sc)], (14, 16, 30, 255), max(2, 12 * sc))
        for k, (dx, dy) in enumerate(((-70, -230), (80, -200), (-50, -280), (60, -270))):
            line(d, [(bx_ + 4 * sc, by_ - (150 + 40 * k) * sc), (bx_ + dx * sc, by_ + dy * sc)], (14, 16, 30, 255), max(1.5, 6 * sc))


def lamp_glow(st, cam, s):
    """his headlamp lights the bottom of the shaft; the diamond turns it blue"""
    yb = bottom(s)
    c = (0, yb + 180, 0)
    if cam.depth(c) > 30 and s < CLIMB0 + 0.3:
        x, y = cam.pt(c)
        sc = cam.scale_at(c)
        glow_at(st, [(x, y)], 230 * sc + 20, (255, 186, 100), 70, blur=0.8)
    if s >= STRIKE:
        u = s - STRIKE
        k = clamp(u / 0.2) * (1 - 0.6 * smooth(prog(s, CLIMB1, OUT1 + 1)))
        for y in np.arange(yb + 60, 120, 160):
            c = (0, y, 0)
            if cam.depth(c) > 30:
                x, yy = cam.pt(c)
                sc = cam.scale_at(c)
                glow_at(st, [(x, yy)], 150 * sc + 10, (110, 190, 255), int(60 * k), blur=0.8)
        c = (0, yb + 70, 0)
        if cam.depth(c) > 30 and u < 1.2:
            x, yy = cam.pt(c)
            glow_at(st, [(x, yy)], (240 + 900 * u) * cam.scale_at(c), (170, 220, 255), int(240 * (1 - u / 1.2)), blur=0.6)


def draw_rock(st, d, cam, c3, r, ang, label, cracked=0.0):
    if cam.depth(c3) < 30:
        return
    x, y = cam.pt(c3)
    sc = cam.scale_at(c3)
    rr = r * sc
    if not (-rr < x < W + rr and -rr < y < H + rr):
        return
    ell(d, x, y, rr + 3, rr + 3, (12, 12, 18, 255))
    for k in range(6):                         # shading: light from the moon (upper left)
        f = 1 - k / 6
        g = int(70 + 70 * (k / 5))
        ell(d, x - rr * 0.18 * (k / 5), y - rr * 0.2 * (k / 5), rr * f, rr * f, (g - 8, g - 4, g + 12, 255))
    for k in range(5):                         # cracks, turning with the roll
        a = ang + k * 1.3
        pts = [(x + math.cos(a) * rr * 0.15, y + math.sin(a) * rr * 0.15), (x + math.cos(a + 0.3) * rr * 0.55, y + math.sin(a + 0.3) * rr * 0.55),
               (x + math.cos(a + 0.1) * rr * 0.85, y + math.sin(a + 0.1) * rr * 0.85)]
        line(d, pts, (40, 40, 52, 255), max(1.5, 4 * sc))
    if label:
        f = font(BOLD, max(10, int(rr * K * min(0.42, 2.6 / max(4, len(label))))))
        PW.spaced(d, x * K, (y - rr * 0.16) * K, label, f, (236, 238, 246, 255), 2)


def draw_car(st, d, cam, s):
    x0 = car_x(s)
    if x0 < -2100:
        return
    z = 60.0
    crush = smooth(clamp((s - CRUSH) / 0.12)) if s >= CRUSH else 0.0
    hy = lambda y: y * (1 - 0.6 * crush) if y > 40 else y
    body = [(x0 - 190, 40), (x0 + 200, 40), (x0 + 210, 110), (x0 + 120, 120), (x0 + 60, 190), (x0 - 110, 190), (x0 - 170, 120), (x0 - 200, 110)]
    sp = [cam.pt((bx, hy(by), z)) for bx, by in body]
    if min(cam.depth((bx, by, z)) for bx, by in body) < 30:
        return
    poly(d, sp, (214, 170, 60, 255), (60, 44, 14, 255), 3)
    win = [(x0 + 50, 128), (x0 + 108, 124), (x0 + 52, 180), (x0 - 98, 180), (x0 - 150, 124), (x0 - 40, 128)]
    poly(d, [cam.pt((bx, hy(by), z - 1)) for bx, by in win], (22, 24, 36, 255))
    line(d, [cam.pt((x0 - 200, 80, z - 1)), cam.pt((x0 + 205, 80, z - 1))], (255, 226, 140, 255), max(1.5, 4 * cam.scale_at((x0, 80, z))))
    for wx in (x0 - 120, x0 + 120):
        c = (wx, 40, z - 2)
        px, py = cam.pt(c)
        sc = cam.scale_at(c)
        ell(d, px, py, 42 * sc, 42 * sc, (16, 16, 20, 255))
        ell(d, px, py, 20 * sc, 20 * sc, (190, 160, 80, 255))
    if crush < 0.5:                           # headlights
        hx, hy_ = cam.pt((x0 + 205, 92, z - 2))
        sc = cam.scale_at((x0, 92, z))
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        far1, far2 = cam.pt((x0 + 1500, 0, z - 40)), cam.pt((x0 + 1500, 280, z - 40))
        ImageDraw.Draw(lay).polygon([(hx * K, hy_ * K), (far1[0] * K, far1[1] * K), (far2[0] * K, far2[1] * K)], fill=(255, 236, 170, 34))
        st.alpha_composite(lay)
        glow_at(st, [(hx, hy_)], 60 * sc + 10, (255, 236, 170), 220, blur=0.6)


# ---------------------------------------------------------------- people
LOOK = {"WIFE": ((250, 244, 246), "WIFE", (255, 200, 210)), "HUS": ((255, 255, 255), "HUSBAND", (255, 190, 110)),
        "TEM": ((30, 26, 32), "TEMPTATION", (240, 200, 90))}


def big_face(st, sp, expr, f, s, g, fem=False):
    if g < 1.15:
        face(ImageDraw.Draw(st), sp, expr, f, s, fem=fem)
        return
    Rr = 80
    pat = Image.new("RGBA", (2 * Rr * K, 2 * Rr * K), (0, 0, 0, 0))
    hx, hy = sp["head"]
    nx, ny = sp["neck"]
    face(ImageDraw.Draw(pat), {"head": (Rr, Rr), "neck": (Rr + (nx - hx) / g, Rr + (ny - hy) / g)}, expr, f, s, fem=fem)
    n = int(2 * Rr * K * g)
    pat = pat.resize((n, n), Image.LANCZOS)
    st.alpha_composite(pat, (int(hx * K - n / 2), int(hy * K - n / 2)))


def head_dir(sp):
    hx, hy = sp["head"]
    nx, ny = sp["neck"]
    an = math.atan2(hy - ny, hx - nx)
    return hx, hy, an


def draw_person(st, cam, who, p, s):
    sp = cam.pose(p)
    sc = SC * cam.scale_at(p["hip"])
    g = sc / S * 1.1
    body = LOOK[who][0]
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    if who == "WIFE":           # ponytail behind the head
        hx, hy, an = head_dir(sp)
        sw = math.sin(s * 5) * 6
        poly(d, [(hx - f * 22 * g, hy - 18 * g), (hx - f * 70 * g, hy + (20 + sw) * g), (hx - f * 52 * g, hy + (44 + sw) * g), (hx - f * 26 * g, hy + 8 * g)],
             (70, 40, 32, 255))
    if who == "HUS" and s < CLIMB0 + 0.1 and s < STRIKE + 0.05:     # the pickaxe
        h = (np.array(sp["hl"]) + np.array(sp["hr"])) / 2
        e = (np.array(sp["el"]) + np.array(sp["er"])) / 2
        v = h - e
        v = v / max(1e-3, np.linalg.norm(v))
        end = h + v * 120 * g
        line(d, [tuple(h - v * 20 * g), tuple(end)], (40, 26, 14, 255), max(3, 13 * g))
        line(d, [tuple(h - v * 20 * g), tuple(end)], (196, 140, 80, 255), max(2, 9 * g))
        nv = np.array([-v[1], v[0]])
        line(d, [tuple(end - nv * 46 * g + v * 8 * g), tuple(end + nv * 40 * g - v * 10 * g)], (170, 174, 186, 255), max(2, 9 * g))
    if who == "TEM":
        glow_at(st, [sp["neck"], sp["hip"]], 40 * g, (240, 190, 60), 70, blur=0.7)
    figure(st, sp, sc * 1.12, light=(-0.5, -0.85), body=body)
    if who == "WIFE":           # a red dress
        hx, hy = sp["hip"]
        nx, ny = sp["neck"]
        poly(d, [(nx - 16 * g, ny + 10 * g), (nx + 16 * g, ny + 10 * g), (hx + 44 * g, hy + 66 * g), (hx - 44 * g, hy + 66 * g)], (206, 58, 80, 255), (70, 16, 26, 255), 2)
    if who == "HUS":            # a hi-vis vest
        hx, hy = sp["hip"]
        nx, ny = sp["neck"]
        poly(d, [(nx - 20 * g, ny + 6 * g), (nx + 20 * g, ny + 6 * g), (hx + 22 * g, hy + 4 * g), (hx - 22 * g, hy + 4 * g)], (240, 140, 40, 255), (90, 40, 10, 255), 2)
        line(d, [((nx + hx) / 2 - 20 * g, (ny + hy) / 2), ((nx + hx) / 2 + 20 * g, (ny + hy) / 2)], (230, 230, 200, 255), max(1.5, 5 * g))
    if who == "TEM":            # gold chain
        nx, ny = sp["neck"]
        ell(d, nx, ny + 14 * g, 18 * g, 12 * g, None, (240, 200, 80, 255), max(1.5, 4 * g))
    expr = {"WIFE": "determined", "HUS": "determined", "TEM": "smug"}[who]
    if who == "WIFE":
        if SLIP <= s < BELIEVE:
            expr = "shocked"
        elif ROCKS[0][0] <= s < SLIP:
            expr = "tired"
        elif s >= RELEASE + 0.5:
            expr = "happy"
    if who == "HUS" and s >= STRIKE:
        expr = "happy" if not (CLIMB0 <= s < RELEASE + 0.5) else "determined"
    if who == "TEM" and s >= RELEASE:
        expr = "shocked"
    big_face(st, sp, expr, f, s, g, fem=(who == "WIFE"))
    hx, hy, an = head_dir(sp)
    if who == "HUS":            # helmet + headlamp
        r = 31 * sc * 1.12
        ca, sa = math.cos(an), math.sin(an)
        cx, cy = hx + ca * r * 0.25, hy + sa * r * 0.25
        pts = [(cx + math.cos(an + t) * r * 1.08, cy + math.sin(an + t) * r * 1.08) for t in np.linspace(-1.75, 1.75, 16)]
        poly(d, pts, (250, 176, 40, 255), (110, 60, 10, 255), 2)
        line(d, [(cx + math.cos(an - 1.9) * r * 1.25, cy + math.sin(an - 1.9) * r * 1.25),
                 (cx + math.cos(an + 1.9) * r * 1.25, cy + math.sin(an + 1.9) * r * 1.25)], (210, 140, 20, 255), max(2, 6 * g))
        lx, ly = cx + math.cos(an + f * 0.9) * r * 1.0, cy + math.sin(an + f * 0.9) * r * 1.0
        ell(d, lx, ly, 6 * g, 6 * g, (255, 250, 220, 255))
        if s < CLIMB0:
            glow_at(st, [(lx, ly)], 22 * g, (255, 240, 180), 200, blur=0.5)
    if who == "TEM":            # gold glasses
        ex = hx + 7 * f * g
        d.rounded_rectangle(((ex - 22 * g) * K, (hy - 6 * g) * K, (ex + 22 * g) * K, (hy + 6 * g) * K), int(5 * g * K), fill=(240, 196, 60, 255))
    if who == "HUS" and s >= STRIKE + 0.2:      # the diamond
        if CLIMB0 <= s < END0 + 0.8:
            gx, gy = sp["hip"][0] + 26 * g * f, sp["hip"][1] - 6 * g
            gs = 0.5
        else:
            hh = max((sp["hl"], sp["hr"]), key=lambda q: -q[1])
            gx, gy = hh[0], hh[1] - 26 * g
            gs = 1.0
        gem(st, d, gx, gy, 24 * g * gs, s)
    return sp, g


def gem(st, d, x, y, r, s):
    glow_at(st, [(x, y)], r * 3.2, (120, 200, 255), int(180 + 60 * math.sin(s * 6)), blur=0.6)
    pts = [(x - r, y - r * 0.25), (x - r * 0.5, y - r * 0.8), (x + r * 0.5, y - r * 0.8), (x + r, y - r * 0.25), (x, y + r)]
    poly(d, pts, (150, 220, 255, 255), (30, 80, 140, 255), 2)
    poly(d, [(x - r, y - r * 0.25), (x + r, y - r * 0.25), (x, y + r)], (90, 170, 245, 255))
    poly(d, [(x - r * 0.5, y - r * 0.8), (x, y - r * 0.25), (x + r * 0.5, y - r * 0.8)], (220, 245, 255, 255))


# ---------------------------------------------------------------- effects
def impact(st, d, x, y, sc, u, seed, col=(200, 200, 210)):
    if u < 0.2:
        glow_at(st, [(x, y)], 130 * sc + 40, (255, 255, 255), int(220 * (1 - u / 0.2)), blur=0.5)
    if u < 0.35:
        r = (40 + 600 * u) * sc
        ell(d, x, y, r, r * 0.75, None, (255, 255, 255, int(220 * (1 - u / 0.35))), max(2, 8 * sc * (1 - u / 0.35)))
    rng = np.random.default_rng(seed)
    if u < 0.9:
        for k in range(20):
            a = rng.uniform(math.pi, 2 * math.pi)
            v = rng.uniform(200, 560) * sc
            px, py = x + math.cos(a) * v * u, y + math.sin(a) * v * u * 0.8 + 700 * sc * u * u
            r = rng.uniform(4, 10) * sc
            ell(d, px, py, r, r, col + (int(220 * (1 - u / 0.9)),))


def falling_dust(d, cam, s, t0):
    """dust and pebbles rain down the shaft on him after each hit up top"""
    u = s - t0
    if not (0 <= u < 1.4):
        return
    rng = np.random.default_rng(int(t0 * 10))
    yb = bottom(s)
    for k in range(40):
        x = rng.uniform(-SH + 8, SH - 8)
        y = -rng.uniform(0, 300) - 700 * u * u * rng.uniform(0.8, 1.2) * 1.6
        y = max(y, yb + 8)
        c = (x, y, 0)
        if cam.depth(c) > 30:
            px, py = cam.pt(c)
            r = rng.uniform(2, 6) * cam.scale_at(c)
            ell(d, px, py, r, r, (150, 140, 130, int(220 * (1 - u / 1.4))))


def speed_lines(d, box, s, dirx, seed):
    x0, y0, x1, y1 = box
    rng = np.random.default_rng(seed + int(s * 60))
    for k in range(16):
        y = rng.uniform(y0, y1)
        ln = rng.uniform(120, 360)
        xs = (x0 if dirx > 0 else x1) - dirx * rng.uniform(0, 80)
        line(d, [(xs, y), (xs - dirx * ln, y)], (255, 255, 255, int(rng.uniform(80, 190))), rng.uniform(2, 5))


# ---------------------------------------------------------------- cameras
def ec(tx, ty, dist, f=1100, cy=0.52, yaw=0.0, up=60.0):
    return eye_cam((tx + math.sin(yaw) * dist, ty + up, -math.cos(yaw) * dist), (tx, ty, 0), f, cy)


def at_wife(s, dist=1000, dy=0.0, yaw=0.0):
    return (big_c(s)[0][0] - 250, 240 + dy, dist, yaw)


def column(s):
    yb = bottom(s)
    top, bot = 860.0, yb - 80
    hgt = top - bot
    return (230, top - 0.52 * hgt, hgt * 1100 / 1920, 0.0)


def shot(s):
    """(tx, ty, dist, yaw) of the planned shot at s, and whether this is a hard cut"""
    yb = bottom(s)
    dig = (-30, yb + 200, 780, -0.06)
    if s < CATCH:
        k = smooth(s / CATCH)
        return (lerp(900, 430, k), lerp(520, 260, k), lerp(2300, 1150, k), 0.06), False
    if s < DIVE0:
        return at_wife(s, lerp(1150, 1050, prog(s, CATCH, DIVE0))), False
    if s < DIVE1:          # the crane dives down the shaft
        k = smooth(prog(s, DIVE0, DIVE1))
        a = at_wife(s, 1050)
        return tuple(lerp(a[i], dig[i], k) for i in range(4)), False
    if s < ROCKS[0][0] - 0.35:
        return (dig[0], dig[1], lerp(780, 700, prog(s, DIVE1, ROCKS[0][0])), dig[3]), False
    if s < 5.4:            # DOUBT hits her
        return at_wife(s, 1150, 60, 0.08), s < ROCKS[0][0] - 0.3
    if s < ROCKS[1][0] - 0.3:      # the whole column: her up top, him far below
        return column(s), s < 5.45
    if s < 7.6:            # FAILURE, THEY LAUGHED
        return at_wife(s, 1250, 80, 0.1), s < ROCKS[1][0] - 0.25
    if s < CAR0 - 0.1:     # he keeps digging under the falling dust
        return (dig[0], dig[1], lerp(700, 640, prog(s, 7.6, CAR0)), 0.08), s < 7.65
    if s < T_OUT0 + 0.3:   # headlights in the dark
        k = smooth(prog(s, CAR0, T_OUT0 + 0.3))
        return (lerp(-900, -520, k), 240, lerp(1900, 1500, k), 0.1), s < CAR0
    if s < SAY1:
        p = tempt_pose(s)
        return (p["hip"][0] + 60, 240, 1000, 0.12), False
    if s < SAY2:           # "HE'S DIGGING FOR NOTHING."
        p = tempt_pose(s)
        return (p["hip"][0] + 50, 270, lerp(780, 700, prog(s, SAY1, SAY2)), -0.18), s < SAY1 + 0.05
    if s < SLIP - 0.05:    # across the shaft: him, her
        return (90, 240, lerp(1700, 1600, prog(s, SAY2, SLIP)), 0.0), s < SAY2 + 0.05
    if s < BELIEVE:        # she slips
        return at_wife(s, 900, 0, 0.12), s < SLIP
    if s < STRIKE - 0.45:  # "I BELIEVE IN HIM."
        a = wife_pose(s)["head"]
        return (a[0] + 40, a[1] - 80, lerp(640, 580, prog(s, BELIEVE, STRIKE)), -0.15), s < BELIEVE + 0.05
    if s < CLIMB0:         # the last strike
        return (dig[0], dig[1], lerp(740, 660, prog(s, STRIKE - 0.45, CLIMB0)), 0.0), s < STRIKE - 0.4
    if s < CLIMB1 + 0.2:   # the camera rides up with him
        p = husband_pose(s)
        return (60, p["hip"][1] + 40, 900, 0.05), False
    if s < NOW:            # out, beside her, they push it back up
        k = smooth(prog(s, CLIMB1 + 0.2, OUT1))
        return (lerp(60, 420, k), lerp(160, 250, k), lerp(900, 1150, k), lerp(0.05, TOG_YAW, k)), False
    if s < RELEASE + 0.05:
        return (430, 260, 1000, TOG_YAW), False
    if s < CRUSH - 0.08:   # the weight rolls over the shaft onto the gold car
        return (lerp(300, -500, smooth(prog(s, RELEASE, CRUSH))), 260, 1900, 0.0), False
    if s < END0:
        return (-760, 200, lerp(1050, 950, prog(s, CRUSH, END0)), 0.12), s < CRUSH - 0.03
    k = smooth(prog(s, END0, END0 + 1.0))
    return (lerp(-300, 380, k), lerp(220, 280, k), lerp(1900, 880, smooth(prog(s, END0, S_END))), lerp(0.0, 0.1, k)), s < END0 + 0.05


def camera(s):
    (tx, ty, dist, yaw), _ = shot(s)
    sh = shake(s)
    if sh > 0.3:
        rng = np.random.default_rng(int(s * 240))
        tx += rng.uniform(-sh, sh)
        ty += rng.uniform(-sh, sh)
    return ec(tx, ty, dist, yaw=yaw)


def shake(s):
    a = 0.0
    for t0, amp in [(CATCH, 14.0)] + [(t0, 9.0) for t0, _, _ in ROCKS] + [(SLIP, 12.0), (STRIKE, 10.0), (CRUSH, 26.0)]:
        if s >= t0:
            a += amp * math.exp(-(s - t0) * 7.0)
    return a


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    if CATCH - 0.25 <= s < CATCH + 0.15 or SLIP - 0.05 <= s < SLIP + 0.3 or CRUSH - 0.1 <= s < CRUSH + 0.25:
        r = 0.45
    if STRIKE - 0.1 <= s < STRIKE + 0.35:
        r = 0.4
    return r * SPEED


_V, _S = [0.0], [0.0]
while _S[-1] < S_END:
    _S.append(_S[-1] + rate(_S[-1]) / 240)
    _V.append(_V[-1] + 1 / 240)
DUR = _V[-1]
NF = int(round(DUR * FPS))


def story(t):
    return float(np.interp(t, _V, _S))


def video_of(s):
    return float(np.interp(s, _S, _V))


# ---------------------------------------------------------------- HUD
def bubble(dd, x, y, txt, size=46, gold=False, pop=1.0):
    size = int(size * pop)
    f = font(BOLD, size)
    w = sum(f.getlength(c) for c in txt) + 3 * len(txt) + 40
    x = clamp(x, w / 2 + 24, W - w / 2 - 24)
    y = clamp(y, 420, H - 200)
    fill = (24, 20, 10, 235) if gold else (250, 250, 252, 240)
    tc = (250, 206, 80) if gold else (20, 20, 26)
    dd.rounded_rectangle((x - w / 2, y - size * 0.75, x + w / 2, y + size * 0.85), 16, fill=fill, outline=(240, 196, 60, 255) if gold else None, width=4)
    PW.spaced(dd, x, y - size * 0.55, txt, f, tc + (255,), 3)


SAYS = [("TEM", SAY1, SAY2 - 0.05, "HE'S DIGGING FOR NOTHING."), ("TEM", SAY2, SLIP - 0.05, "LET GO. COME WITH ME."),
        ("WIFE", BELIEVE + 0.15, STRIKE - 0.45, "I BELIEVE IN HIM."), ("HUS", NOW, RELEASE + 0.3, "NOW!")]


def hud(im, s, heads, gs):
    dd = ImageDraw.Draw(im)
    if 1.3 <= s < S_LINE1 - 0.5:
        a = smooth(prog(s, 1.3, 1.6))
        text(im, W / 2, 80, "HE DUG FOR THE DREAM.", 58, col=(240, 240, 246), a=a)
        text(im, W / 2, 146, "SHE HELD THE WEIGHT.", 58, col=(255, 200, 90), a=a)
    if 2.0 <= s < S_LINE1 - 0.5:
        n = day(s)
        dep = depth_m(s)
        hot = s >= STRIKE
        PW.spaced(dd, W / 2, 228, f"DAY {n:,}   ·   DEPTH {dep} m", font(SEMI, 34 if not hot else 40),
                  ((140, 210, 255) if hot else (226, 230, 240)) + (255,), 4)
    for who, t0, t1, txt in SAYS:
        if t0 <= s < t1 and who in heads and 0 <= heads[who][0] <= W and 0 <= heads[who][1] <= H:
            x, y = heads[who]
            pop = 1 + 0.3 * max(0.0, 1 - (s - t0) / 0.12)
            bubble(dd, x, y - 90 - 60 * gs.get(who, 1.0), txt, gold=(who == "TEM"), pop=pop)
    for j, (ln, col, t0) in enumerate((("HE DUG FOR IT.", (240, 240, 246), S_LINE1), ("SHE HELD FOR HIM.", (255, 200, 90), S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            text(im, W / 2, 300 + j * 100, ln, 70, col=col, a=al)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.4 + 0.7 * np.exp(-(((_xx - W / 2) / (W * 0.7)) ** 2 + ((_yy - H * 0.55) / (H * 0.6)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def frame_story(t):
    s = story(t)
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    draw_world(st, cam, s)
    lamp_glow(st, cam, s)
    d = ImageDraw.Draw(st)
    draw_car(st, d, cam, s)
    items = []
    for who, fn in (("WIFE", wife_pose), ("HUS", husband_pose), ("TEM", tempt_pose)):
        p = fn(s)
        if p is not None and min(cam.depth(v) for v in p.values()) > 60:
            items.append((cam.depth(p["hip"]), who, p))
    for c, r, lab, ang, _ in small_rocks(s):
        items.append((cam.depth((c[0], c[1], 0.0)) + 1, "ROCK", (c, r, lab, ang)))
    bc, bang = big_c(s)
    items.append((cam.depth((bc[0], bc[1], 0.0)) + 2, "BIG", (bc, bang)))
    items.sort(key=lambda q: -q[0])
    heads, gs = {}, {}
    for dep, who, p in items:
        if who == "ROCK":
            c, r, lab, ang = p
            draw_rock(st, d, cam, (c[0], c[1], 0.0), r, ang, lab)
            continue
        if who == "BIG":
            c, ang = p
            if RELEASE <= s < CRUSH or 0.3 <= s < CATCH:
                x, y = cam.pt((c[0], c[1], 0.0))
                rr = R * cam.scale_at((c[0], c[1], 0.0))
                speed_lines(d, (x - rr, y - rr, x + rr, y + rr), s, -1, 3)
                if s < CATCH:                         # dust kicked up behind it
                    for k in range(6):
                        ell(d, x + rr * (0.6 + 0.25 * k), y + rr * 0.9 - 10 * k, rr * 0.25, rr * 0.18, (120, 120, 140, 110))
            draw_rock(st, d, cam, (c[0], c[1], 0.0), R, ang, "BILLS")
            continue
        sp, g = draw_person(st, cam, who, p, s)
        heads[who] = sp["head"]
        gs[who] = g
    # impacts
    if CATCH <= s < CATCH + 1:
        c = (big_c(CATCH)[0][0] - R, 150, -10)
        if cam.depth(c) > 30:
            x, y = cam.pt(c)
            impact(st, d, x, y, cam.scale_at(c), s - CATCH, 3)
    for i, (t0, _, r) in enumerate(ROCKS):
        if t0 <= s < t0 + 1:
            c = slope_pt(70.0, 70.0) + np.array([big_c(s)[0][0] - BX0, 0.0])
            c3 = (c[0] - 40, c[1] + 40, -10)
            if cam.depth(c3) > 30:
                x, y = cam.pt(c3)
                impact(st, d, x, y, cam.scale_at(c3) * 0.8, s - t0, 10 + i)
        falling_dust(d, cam, s, t0 + 0.2)
    falling_dust(d, cam, s, SLIP + 0.15)
    if s >= CRUSH:
        c = (car_x(s), 120, 0)
        if cam.depth(c) > 30:
            x, y = cam.pt(c)
            impact(st, d, x, y, cam.scale_at(c) * 1.4, s - CRUSH, 21, col=(240, 210, 120))
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.6 * (1 - TOPDARK))
    if s < 0.25:
        a *= smooth(s / 0.25) * 0.7 + 0.3
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.5, thr=170)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    if s < S_LINE1 - 0.5:
        for dep, who, p in items:
            if who in heads:
                hx, hy = heads[who]
                _, lab, lc = LOOK[who]
                PW.spaced(dd, hx, hy - 30 - 52 * gs[who], lab, font(SEMI, 32), lc + (235,), 3)
    hud(im, s, heads, gs)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Reunited.mp3"
HIT = 37.0                     # the swell lands on the strike


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, max(0.0, HIT - video_of(STRIKE)), DUR), 0.0, 0.8, fin=0.3, fout=1.5)
    tt = np.arange(n) / SR
    wind = noise(DUR, 4, lo=60, hi=500)[:n]
    out += (np.pad(wind, (0, n - len(wind))) * 0.025)[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.003, dur * 0.8), at, g, 0.0)
    burst(0.0, 1.2, 30, 300, 0.7, 1)                            # the rumble down the slope
    burst(video_of(CATCH), 0.5, 40, 1500, 1.0, 2)               # THUD: caught
    mix_in(out, tone(50, 0.6, (1, 2), a=0.002, d=0.5), video_of(CATCH), 0.6, 0.0)
    for k, (t0, _, _) in enumerate(ROCKS):
        burst(video_of(t0 - 0.9), 0.9, 30, 250, 0.35, 30 + k)   # rolling
        burst(video_of(t0), 0.4, 40, 1500, 0.8, 40 + k)         # hit
    s = DIVE1 - 0.6
    while s < STRIKE:                                           # pickaxe clinks
        s += 2.21 / 2
        g = 0.32 if (DIVE1 < s < ROCKS[0][0] or 7.6 < s < CAR0) else 0.12
        mix_in(out, tone(1900, 0.18, (1, 2.7, 4.1), a=0.001, d=0.15), video_of(s), g, 0.0)
        burst(video_of(s), 0.08, 1500, 6000, g * 0.6, int(s * 10))
    burst(video_of(CAR0), CAR1 - CAR0 + 0.4, 50, 400, 0.4, 50)  # the engine
    burst(video_of(SLIP), 0.5, 200, 3000, 0.6, 51)               # the scrape
    mix_in(out, tone(1500, 1.4, (1, 2, 3, 4.2), a=0.001, d=1.3), video_of(STRIKE), 0.5, 0.0)    # the strike
    mix_in(out, tone(2600, 1.8, (1, 1.5, 2), a=0.05, d=1.6), video_of(STRIKE + 0.05), 0.25, 0.0)  # shimmer
    burst(video_of(RELEASE), 1.0, 30, 300, 0.7, 52)              # the roll
    burst(video_of(CRUSH), 0.8, 40, 3000, 1.0, 53)               # CRUNCH
    mix_in(out, tone(45, 1.0, (1, 2), a=0.002, d=0.9), video_of(CRUSH), 0.8, 0.0)
    for k in range(10):                                         # glass
        mix_in(out, tone(3000 + 400 * k, 0.2, (1,), a=0.001, d=0.18), video_of(CRUSH) + 0.04 * k, 0.08, 0.0)
    out *= np.clip((DUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "dig"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.4, CATCH + 0.1, 2.2, 3.6, ROCKS[0][0] + 0.1, 6.0, ROCKS[1][0] + 0.2, 8.3, CAR1, SAY1 + 0.4, SAY2 + 0.4,
              SLIP + 0.15, BELIEVE + 0.5, STRIKE + 0.15, 18.5, OUT1 + 0.5, NOW + 0.1, RELEASE + 0.5, CRUSH + 0.1, S_END - 0.4]
        ts = [float(a) for a in sys.argv[2:]] or [video_of(x) for x in ss]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "dig", "stills.png")
        sheet.save(p)
        print(p, "duration", round(DUR, 1))
        return
    out = sys.argv[1]
    silent = "--silent" in sys.argv
    wav = out + ".wav"
    if not silent:
        write_wav(wav, audio())
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ([] if silent else ["-i", wav])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
    cmd += ([] if silent else ["-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest"])
    cmd += ["-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    if not silent:
        os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
