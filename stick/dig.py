#!/usr/bin/env python3
"""HE DUG FOR THE DREAM. SHE HELD THE WEIGHT. - a flat, illustrated night mountain cut open from the side.

WIFE catches a giant boulder (BILLS) rolling down the hill toward the mine shaft and holds it. Under her, HUSBAND digs
(DAY 1 -> 1,000, DEPTH climbing). More rocks pile on (DOUBT, FAILURE, THEY LAUGHED); she slides back toward the lip.
TEMPTATION parks his gold car over the hill and looks down from the top: "HE'S DIGGING FOR NOTHING." / "LET GO.
COME WITH ME." She slips - "I BELIEVE IN HIM." The last strike: blue light. He climbs out, pushes with her: "NOW!" -
the whole weight rolls back up, over the top, down onto the gold car. HE DUG FOR IT. / SHE HELD FOR HIM.

Real capture: push high object 81_10, digging 79_04, ladder 14_33, run 09_01, walk 07_01, point 18_11, joy 79_69,
idle 79_73.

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
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S  # noqa
from money import put, track  # noqa
from football import P3, floor_it, b3, glow_at  # noqa
from puppet import draw_puppet, cap, disc, shape, tag, INK  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

PUSH, DIG, LADDER, RUN, WALK = "081/81_10", "079/79_04", "014/14_33", "009/09_01", "007/07_01"
POINT, JOY, IDLE = "018/18_11", "079/79_69", "079/79_73"
RUN_A, RUN_P = 0.30, 0.742

SC = S * 1.4                  # character scale (about 340 units tall)
SH = 150.0                    # the shaft: x in [-SH, SH]
ROOM = 330.0                  # the chamber at the bottom: x in [-ROOM, ROOM], ROOM_H tall
ROOM_H = 430.0
SLOPE0, CREST0, CREST1, FAR1 = 700.0, 1300.0, 1560.0, 2060.0
TOPY = 300.0
R = 190.0                     # the big boulder (taller than her)
CAR_X = 2420.0

# ---------------------------------------------------------------- the story (story seconds)
CATCH = 1.25
W_RUN0 = 0.45
DIVE0, DIVE1 = 1.8, 3.0
ROCKS = [(4.25, "DOUBT", 92.0), (6.7, "FAILURE", 100.0), (8.0, "THEY LAUGHED", 112.0)]
CAR0, CAR1 = 8.9, 10.0
T_OUT0, T_OUT1 = 10.1, 11.2
SAY1, SAY2 = 11.3, 12.7
SLIP = 14.1
BELIEVE = 14.9
STRIKE = 16.7
CLIMB0, CLIMB1 = 17.5, 19.5
OUT1 = 20.3
NOW = 21.0
RELEASE = 21.5                # the heave: the weight goes back up and over
TOP_T = RELEASE + 0.95        # ... at the top
CRUSH = RELEASE + 1.6         # ... on the gold car
END0 = 24.0
S_LINE1, S_LINE2 = 25.4, 26.1
S_END = 28.6
PRE = 1.0                     # the opening: start on the diamond deep in the rock, rise to the surface


def bottom(s):
    """the floor of his chamber gets deeper as he digs"""
    return -float(np.interp(s, [0.0, 3.0, 9.0, 14.0, STRIKE], [700.0, 760.0, 1250.0, 1600.0, 1750.0]))


GEM_X = 100.0
GEM_Y = None                  # set below (the floor at the last strike)


def depth_m(s):
    return int(round(np.interp(-bottom(s), [700.0, 1750.0], [40.0, 312.0])))


def day(s):
    return int(round(np.interp(s, [2.0, 3.2, 9.0, 14.1, BELIEVE, STRIKE - 0.05, STRIKE], [1, 1, 300, 700, 999, 999, 1000])))


GEM_Y = bottom(STRIKE) + 26


def gem_y(s):
    """the diamond sits in the rock just under the spot he is digging"""
    return bottom(min(s, STRIKE)) - 62


def surface_y(x):
    return float(np.interp(x, [SLOPE0, CREST0, CREST1, FAR1], [0.0, TOPY, TOPY, 0.0]))


# ---------------------------------------------------------------- the rocks roll along the ground
GROUND = np.array([(-3000.0, 0.0), (SLOPE0, 0.0), (CREST0, TOPY), (CREST1, TOPY), (FAR1, 0.0), (5000.0, 0.0)])
_SEG = np.hypot(np.diff(GROUND[:, 0]), np.diff(GROUND[:, 1]))
_ARC = np.concatenate([[0.0], np.cumsum(_SEG)])
BX0 = 560.0                                   # where she catches it
A0 = BX0 + 3000.0                             # the arclength of that point


def ground_at(a, r):
    """centre of a ball of radius r rolling on the ground at arclength a (normals blended at corners)"""
    a = clamp(a, 0.0, _ARC[-1] - 1)
    i = int(np.searchsorted(_ARC, a) - 1)
    i = max(0, min(i, len(_SEG) - 1))
    k = (a - _ARC[i]) / _SEG[i]
    p = GROUND[i] + (GROUND[i + 1] - GROUND[i]) * k

    def nrm(j):
        v = GROUND[j + 1] - GROUND[j]
        v = v / np.linalg.norm(v)
        return np.array([-v[1], v[0]])
    n = nrm(i)
    if k < 0.15 and i > 0:
        n = n * (0.5 + k / 0.3) + nrm(i - 1) * (0.5 - k / 0.3)
    elif k > 0.85 and i < len(_SEG) - 1:
        q = (k - 0.85) / 0.3
        n = n * (1 - q) + nrm(i + 1) * q
    n = n / np.linalg.norm(n)
    return p + n * r


A_TOP = _ARC[3] - 60                          # just over the crest, where everything starts rolling
A_CAR = A0 + (CAR_X - BX0) + 400              # roughly the car (refined below)


def big_a(s):
    """arclength of the big boulder over time"""
    if s < CATCH:                              # from over the crest, down to her
        k = s / CATCH
        return lerp(_ARC[3] + 40, A0, k ** 1.7)
    if s < RELEASE:
        ks = [(CATCH, 0.0), (CATCH + 0.18, -16.0)]
        x = -16.0
        for t0, _, _ in ROCKS:
            ks += [(t0, x), (t0 + 0.15, x - 20.0)]
            x -= 20.0
        ks += [(SLIP, x), (SLIP + 0.22, -60.0), (OUT1 + 0.1, -60.0), (NOW, -60.0), (RELEASE, 10.0)]
        ks = np.array(ks)
        return A0 + float(np.interp(s, ks[:, 0], ks[:, 1]))
    if s < TOP_T:                              # the heave: up the hill, slowing
        k = (s - RELEASE) / (TOP_T - RELEASE)
        return lerp(A0 + 10, _ARC[3] + 30, 1 - (1 - k) ** 1.6)
    a_car = car_arc()
    k = clamp((s - TOP_T) / (CRUSH - TOP_T))
    return lerp(_ARC[3] + 30, a_car, k ** 1.7)


def car_arc():
    return _ARC[4] + (CAR_X - FAR1)


def big_c(s):
    a = big_a(s)
    c = ground_at(a, R)
    if s >= CRUSH:                             # sits on the flattened car
        c = c + np.array([0.0, 70.0])
    elif s > TOP_T:
        x = c[0]
        if x > CAR_X - 260:                    # drops onto the roof
            c = c + np.array([0.0, 150 * clamp((x - (CAR_X - 260)) / 200)])
    return c, -(a - A0) / R


def rock_offsets():
    out, a = [], R
    for _, lab, r in ROCKS:
        out.append(a + r + 4)
        a += 2 * r + 8
    return out


def small_rocks(s):
    out = []
    offs = rock_offsets()
    ab = big_a(s)
    for i, (t0, lab, r) in enumerate(ROCKS):
        if s < t0 - 0.9:
            break
        rest = (big_a(min(s, RELEASE)) if s < RELEASE else ab) + offs[i]
        if s < t0:                             # rolls down from the crest
            k = (s - (t0 - 0.9)) / 0.9
            a = lerp(_ARC[3] + 80, rest, k ** 1.6)
        else:
            a = rest
        if s >= CRUSH:                         # tumbled down past the car
            a = min(a, car_arc() + 160 + 150 * i)
        out.append((ground_at(a, r), r, lab, -a / r))
    return out


# ---------------------------------------------------------------- pose helpers
def shift(p, dx=0.0, dy=0.0):
    return {j: v + np.array([dx, dy, 0.0]) for j, v in p.items()}


def lean(p, ang, dirx):
    fx = (p["fl"][0] + p["fr"][0]) / 2
    fy = min(p["fl"][1], p["fr"][1])
    ca, sa = math.cos(ang), math.sin(ang)
    return {j: np.array([fx + (v[0] - fx) * ca + (v[1] - fy) * sa * dirx, fy + (v[1] - fy) * ca - (v[0] - fx) * sa * dirx, v[2]])
            for j, v in p.items()}


def loop(name, a, L, u, pos, heading, xf=0.18):
    ph = u % L
    p = P3(name, a + ph, pos, heading, SC)
    if ph > L - xf:
        q = P3(name, a + ph - L, pos, heading, SC)
        p = b3(p, q, smooth((ph - (L - xf)) / xf))
    return p


def run_at(x, heading, dist, y=0.0):
    return shift(loop(RUN, RUN_A, RUN_P, dist / 520.0 * RUN_P, (x, 0.0), heading, 0.1), 0.0, y)


def walk_at(x, heading, dist, y=0.0):
    return shift(loop(WALK, 0.3, 1.2, dist / 300.0 * 1.2, (x, 0.0), heading, 0.12), 0.0, y)


def hands(p):
    return (p["hl"] + p["hr"]) / 2


def push_at(bx, s, phase, heave=0.0):
    """the real push, hands on the boulder's left face; heave > 0 lunges into it"""
    ct = 6.5 + 2.6 * math.sin(s * 0.8 + phase)
    p = floor_it(lean(P3(PUSH, ct, (0.0, 0.0), 0.0, SC), 0.05 + 0.25 * heave, 1), 4.0)
    h = hands(p)
    yy = clamp(h[1] - R, -R * 0.95, R * 0.95)
    surf = bx - math.sqrt(R * R - yy * yy)
    return shift(p, surf - h[0] - 4)


def heave(s):
    return smooth(prog(s, NOW + 0.1, RELEASE)) * (1 - smooth(prog(s, RELEASE + 0.1, RELEASE + 0.6)))


# ---------------------------------------------------------------- the three
def wife_pose(s):
    x0 = 230.0
    if s < W_RUN0:
        return P3(IDLE, 1.0 + s * 0.6, (x0, 0.0), math.pi, SC)
    if s < CATCH - 0.1:
        k = (s - W_RUN0) / (CATCH - 0.1 - W_RUN0)
        tgt = push_at(BX0, CATCH, 0.0)["hip"][0]
        x = lerp(x0, tgt, smooth(k))
        p = run_at(x, 0.0, x - x0)
        if k < 0.2:
            p = b3(P3(IDLE, 1.0 + s * 0.6, (x0, 0.0), math.pi, SC), p, k / 0.2)
        return p
    if s < RELEASE + 0.1:
        p = push_at(big_c(s)[0][0], s, 0.0, heave(s))
        if s < CATCH + 0.15:
            p = b3(run_at(p["hip"][0], 0.0, 400), p, smooth((s - (CATCH - 0.1)) / 0.25))
        return p
    return after(push_at(big_c(RELEASE + 0.1)[0][0], RELEASE + 0.1, 0.0, heave(RELEASE + 0.1)), s, 280.0, 0.0)


def after(last, s, x_end, ph):
    """after the heave: stand up and watch, then walk to the lip together and celebrate"""
    u = s - RELEASE - 0.1
    x = last["hip"][0]
    if s < END0:
        k = smooth(clamp(u / 0.5))
        return b3(last, P3(IDLE, 1.0 + u * 0.5, (x, 0.0), 0.0, SC), k)
    k = smooth(prog(s, END0, END0 + 0.9))
    xe = lerp(x, x_end, k)
    if k < 1:
        return b3(P3(IDLE, 1.0 + u * 0.5, (x, 0.0), 0.0, SC), walk_at(xe, math.pi if x_end < x else 0.0, abs(xe - x)), smooth(min(1.0, k * 5)))
    return P3(JOY, 0.9 + ((s - END0 - 0.9 + ph) % 1.6), (xe, 0.0), -math.pi / 2, SC)


LADDER_X = SH - 46
DIG_L = 2.21
HITS = (0.2, 1.3)             # the two strikes in each loop of the dig capture


def hit_weight(s):
    ph = s % DIG_L
    w = 0.0
    for h in HITS:
        w = max(w, smooth(clamp((ph - (h - 0.12)) / 0.12)) * (1 - smooth(clamp((ph - (h + 0.24)) / 0.12))))
    return w


def pick_geom(s, p):
    """handle start, head point and direction (world): on a strike the head lands on the floor right over the diamond"""
    h = (p["hl"][:2] + p["hr"][:2]) / 2
    e = (p["el"][:2] + p["er"][:2]) / 2
    v = h - e
    v = v / max(1e-3, np.linalg.norm(v))
    L = 110.0
    w = hit_weight(s)
    if w > 0:
        tgt = np.array([GEM_X, bottom(min(s, STRIKE)) + 2])
        a = tgt - h
        dist = np.linalg.norm(a)
        a = a / max(1e-3, dist)
        v = v * (1 - w) + a * w
        v = v / max(1e-3, np.linalg.norm(v))
        L = lerp(110.0, max(40.0, dist - 10), w)
    return h, h + v * L, v


def strikes_at(s):
    """time since the last strike landed (or None)"""
    ph = s % DIG_L
    for h in HITS:
        if h <= ph < h + 0.5:
            return ph - h
    return None


def husband_pose(s):
    yb = bottom(min(s, STRIKE))
    if s < STRIKE + 0.05:
        p = loop(DIG, 3.52, 2.21, s, (-90.0, 0.0), 0.0, 0.2)
        return floor_it(shift(p, 0.0, yb), yb + 4.0)
    if s < CLIMB0:            # the diamond: joy at the bottom
        p = P3(JOY, 0.9 + (s - STRIKE) * 1.2, (-40.0, 0.0), -math.pi / 2, SC)
        return shift(floor_it(p, 4.0), 0.0, yb)
    if s < CLIMB1:            # up the ladder on the shaft's right wall
        k = (s - CLIMB0) / (CLIMB1 - CLIMB0)
        p = loop(LADDER, 2.1, 3.1, (s - CLIMB0) * 3.0, (0.0, 0.0), 0.0, 0.2)
        hy = lerp(yb + 170, 150.0, smooth(k))
        return shift(p, LADDER_X - 55 - p["hip"][0], hy - p["hip"][1])
    side = push_at(big_c(OUT1)[0][0], OUT1, 1.3)
    side = shift(side, -46.0)
    if s < OUT1:              # out of the shaft and over to her
        k = (s - CLIMB1) / (OUT1 - CLIMB1)
        x1 = side["hip"][0]
        x = lerp(SH + 40, x1, k)
        p = walk_at(x, 0.0, x - SH)
        if k < 0.3:
            top = loop(LADDER, 2.1, 3.1, (CLIMB1 - CLIMB0) * 3.0, (0.0, 0.0), 0.0, 0.2)
            top = shift(top, LADDER_X - 55 - top["hip"][0], 150.0 - top["hip"][1])
            p = b3(top, p, smooth(k / 0.3))
        return p
    if s < RELEASE + 0.1:
        return shift(push_at(big_c(s)[0][0], s, 1.3, heave(s)), -46.0)
    return after(shift(push_at(big_c(RELEASE + 0.1)[0][0], RELEASE + 0.1, 1.3, heave(RELEASE + 0.1)), -46.0), s, 410.0, 0.5)


def tempt_pose(s):
    if s < T_OUT0:
        return None
    if s < T_OUT1:            # along the top of the hill
        k = (s - T_OUT0) / (T_OUT1 - T_OUT0)
        x = lerp(1640.0, 1400.0, k)
        return walk_at(x, math.pi, 1640 - x, TOPY)
    if s < NOW + 0.6:
        base = P3(IDLE, 1.0 + s * 0.5, (1400.0, 0.0), math.pi, SC)
        if SAY1 <= s < SAY2 + 0.4:       # points down at the shaft
            k = smooth(prog(s, SAY1, SAY1 + 0.3)) * (1 - smooth(prog(s, SAY2 + 0.1, SAY2 + 0.4)))
            base = b3(base, P3(POINT, 2.5 + 0.08 * math.sin(s * 2), (1400.0, 0.0), math.pi, SC), k)
        return shift(base, 0.0, TOPY)
    if s < CRUSH - 0.3:       # it's coming up at him: he runs
        u = s - NOW - 0.6
        return run_at(1400 + 700 * u, 0.0, 700 * u, TOPY)
    return P3(IDLE, 1.0 + s * 0.8, (CAR_X + 380, 0.0), math.pi, SC)       # by the road, watching his car go


def car_x(s):
    if s < CAR0:
        return 5000.0
    k = clamp((s - CAR0) / (CAR1 - CAR0))
    return lerp(3900.0, CAR_X, 1 - (1 - k) ** 2.2)


# ---------------------------------------------------------------- a 2D camera
class Cam2:
    def __init__(self, cx, cy, z, sy=0.5):
        self.cx, self.cy, self.z, self.sy = cx, cy, z, sy

    def pt(self, v):
        return (W / 2 + (v[0] - self.cx) * self.z, H * self.sy - (v[1] - self.cy) * self.z)

    def pose(self, p):
        return {j: self.pt(q) for j, q in p.items()}

    def scale_at(self, v=None):
        return self.z


# ---------------------------------------------------------------- the world
SKY0, SKY1 = np.array([10, 14, 42], np.float32), np.array([30, 44, 104], np.float32)
EARTH = (52, 72, 148)
EARTH_D = (38, 54, 118)
EARTH_L = (78, 102, 182)
HOLE = (26, 32, 74)
WOOD, WOOD_D = (150, 100, 58), (96, 62, 36)
_RNG = np.random.default_rng(11)
SPECK = [(_RNG.uniform(-3000, 5000), _RNG.uniform(-2600, 320), _RNG.uniform(3, 8), _RNG.random() < 0.55) for _ in range(3200)]
STARS = [(_RNG.uniform(0, W), _RNG.uniform(0, H), _RNG.uniform(0.8, 2.4), _RNG.uniform(0, 6.28)) for _ in range(150)]
STRATA = [(-180.0 - 230 * i + _RNG.uniform(-40, 40), _RNG.uniform(0, 6.28)) for i in range(12)]


def wpoly(d, cam, pts, fill, ink=INK, ow=4.0):
    sp = [cam.pt(p) for p in pts]
    d.polygon([(x * K, y * K) for x, y in sp], fill=fill + (255,), outline=(ink + (255,)) if ink else None, width=int(ow * K) if ink else 0)


def draw_world(st, cam, s):
    d = ImageDraw.Draw(st)
    z = cam.z
    hy = cam.pt((0, 0))[1]                     # where the ground line is on screen
    yy = np.linspace(0, 1, H * K, dtype=np.float32)[:, None]
    k = np.clip(yy * H / max(200.0, hy), 0, 1)
    col = SKY0 * (1 - k) + SKY1 * k
    arr = np.repeat(col[:, None, :], W * K, axis=1).astype(np.uint8)
    st.paste(Image.fromarray(np.dstack([arr, np.full(arr.shape[:2], 255, np.uint8)]), "RGBA"))
    for x, y, r, ph in STARS:
        if y < hy - 40:
            ell(d, x, y, r, r, (220, 228, 255, int(140 + 100 * math.sin(s * 2 + ph))))
    mx, my = 190 - cam.cx * 0.02, 420 + (hy - 1300) * 0.08     # the moon
    glow_at(st, [(mx, my)], 110, (190, 205, 255), 70, blur=0.9)
    disc(d, (mx, my), 62, (214, 220, 236), (150, 158, 186), 3)
    for ox, oy, rr in ((-18, -12, 13), (16, 10, 10), (-6, 24, 7), (22, -20, 6)):
        ell(d, mx + ox, my + oy, rr, rr, (186, 192, 214, 255))
    # far hills (parallax), drawn as soft layers
    for par, colh, amp, base in ((0.25, (24, 34, 84), 210, 260), (0.45, (30, 42, 98), 150, 120)):
        pts = []
        for xs in np.arange(-100, W + 101, 40):
            wx = (xs - W / 2) / (z * par) + cam.cx * par * 2.2
            h = amp * (0.55 + 0.45 * math.sin(wx / 520) * math.cos(wx / 1170 + 1.3))
            pts.append((xs, hy - (base + h) * z * par * 1.6))
        pts += [(W + 100, hy + 10), (-100, hy + 10)]
        d.polygon([(x * K, y * K) for x, y in pts], fill=colh + (255,))
    # the ground, cut open: the hill, the shaft, the chamber
    yb = bottom(s)
    ground = [(-3000, 0), (-SH, 0), (-SH, -3000), (-3000, -3000)]
    right = [(SH, 0), (SLOPE0, 0), (CREST0, TOPY), (CREST1, TOPY), (FAR1, 0), (5000, 0), (5000, -3000), (SH, -3000)]
    wpoly(d, cam, ground, EARTH, None)
    wpoly(d, cam, right, EARTH, None)
    wpoly(d, cam, [(-SH - 2, -2), (SH + 2, -2), (SH + 2, -3000), (-SH - 2, -3000)], EARTH, None)
    x0s, x1s = cam.pt((-3000, 0))[0], cam.pt((5000, 0))[0]
    for y, ph in STRATA:                       # rock layers
        pts = []
        for x in np.arange(-3000, 5001, 100):
            y_ = y + 22 * math.sin(x / 300 + ph)
            pts.append(cam.pt((x, y_)))
        line(d, [p for p in pts if -50 < p[0] < W + 50], EARTH_D + (255,), max(1.5, 3 * z)) if len([p for p in pts if -50 < p[0] < W + 50]) > 1 else None
    for x, y, r, light in SPECK:               # speckles
        if y > surface_y(x) - 8:
            continue
        px, py = cam.pt((x, y))
        if -10 < px < W + 10 and -10 < py < H + 10:
            ell(d, px, py, r * z * 0.8, r * z * 0.6, (EARTH_L if light else EARTH_D) + (255,))
    for run in (ground[:2], right[:6]):          # the outline along the top of the ground only
        line(d, [cam.pt(q) for q in run], INK + (255,), max(2, 5 * z))
    # the shaft and the chamber
    room_top = yb + ROOM_H
    wpoly(d, cam, [(-SH, 0), (SH, 0), (SH, room_top), (ROOM, room_top), (ROOM, yb), (-ROOM, yb), (-ROOM, room_top), (-SH, room_top)], HOLE)
    # warm light in the chamber from a hanging bulb
    bulb = (0.0, room_top - 70)
    bx, by = cam.pt(bulb)
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    c0 = cam.pt((-ROOM + 6, yb + 4))
    c1 = cam.pt((ROOM - 6, yb + 4))
    ld.polygon([(bx * K, by * K), (c0[0] * K, c0[1] * K), (c1[0] * K, c1[1] * K)], fill=(255, 196, 120, 46))
    st.alpha_composite(lay)
    glow_at(st, [(bx, by + 120 * z)], 300 * z, (255, 170, 90), 60, blur=1.0)
    line(d, [cam.pt((0, room_top)), (bx, by)], (20, 20, 30, 255), max(1.5, 3 * z))
    disc(d, (bx, by), 11 * z, (255, 236, 170), INK, 2.5 * z)
    glow_at(st, [(bx, by)], 40 * z, (255, 220, 150), 200, blur=0.6)
    # timber frame in the chamber
    for xp in (-ROOM + 30, ROOM - 30):
        a, b = cam.pt((xp, yb)), cam.pt((xp, room_top - 10))
        cap(d, a, b, 20 * z, WOOD, INK, 3 * z)
    cap(d, cam.pt((-ROOM + 20, room_top - 22)), cam.pt((ROOM - 20, room_top - 22)), 22 * z, WOOD, INK, 3 * z)
    for sg in (-1, 1):
        cap(d, cam.pt((sg * (ROOM - 30), room_top - 120)), cam.pt((sg * (ROOM - 130), room_top - 22)), 13 * z, WOOD_D, INK, 2.5 * z)
    # his bag and a crate
    shape(d, [cam.pt((-ROOM + 70, yb + 4)), cam.pt((-ROOM + 160, yb + 4)), cam.pt((-ROOM + 150, yb + 74)), cam.pt((-ROOM + 80, yb + 74))], (176, 130, 70), INK, 3 * z)
    # the diamond, buried below him the whole time: it pulses in the rock
    if s < STRIKE - 0.02:
        gx, gy = cam.pt((GEM_X, gem_y(s)))
        if -100 < gx < W + 100 and -100 < gy < H + 100:
            r = 38 * z
            glow_at(st, [(gx, gy)], r * 5 * (1 + 0.15 * math.sin(s * 3)), (110, 190, 255), 150, blur=0.9)
            ell(d, gx, gy, r * 1.9, r * 1.5, (20, 30, 70, 255))                  # its pocket in the rock, right under his pick
            gem(st, d, gx, gy, r, s)
            for k in range(4):                                                    # sparkles
                a = s * 1.5 + k * 1.57
                sx, sy = gx + math.cos(a) * r * 1.5, gy + math.sin(a) * r * 1.2
                sz = r * 0.35 * (0.6 + 0.4 * math.sin(s * 7 + k))
                line(d, [(sx - sz, sy), (sx + sz, sy)], (230, 246, 255, 230), max(1.5, r * 0.06))
                line(d, [(sx, sy - sz), (sx, sy + sz)], (230, 246, 255, 230), max(1.5, r * 0.06))
    # at the strike it breaks out of the floor
    if s >= STRIKE - 0.02:
        gx, gy = cam.pt((GEM_X, yb + 26))
        gem(st, d, gx, gy, 30 * z * (1 + 0.15 * max(0.0, 1 - (s - STRIKE) / 0.4)), s) if s < STRIKE + 0.35 else None
    # timber across the shaft and the ladder on its right wall
    for y in np.arange(-200, room_top + 10, -260):
        cap(d, cam.pt((-SH + 4, y)), cam.pt((SH - 4, y)), 12 * z, WOOD_D, INK, 2.5 * z)
    for xr in (LADDER_X - 22, LADDER_X + 22):
        cap(d, cam.pt((xr, yb + 2)), cam.pt((xr, 70)), 8 * z, (176, 184, 230), INK, 2.5 * z)
    for y in np.arange(yb + 40, 60, 40):
        cap(d, cam.pt((LADDER_X - 22, y)), cam.pt((LADDER_X + 22, y)), 6 * z, (176, 184, 230), INK, 2 * z)
    # the headframe over the shaft with a pulley, a rope and a lantern
    apex = (-10, 430)
    for b0 in ((-200, 0), (180, 0)):
        cap(d, cam.pt(b0), cam.pt(apex), 16 * z, WOOD, INK, 3 * z)
    cap(d, cam.pt((-110, 200)), cam.pt((90, 200)), 12 * z, WOOD, INK, 3 * z)
    px, py = cam.pt(apex)
    disc(d, (px, py), 24 * z, (130, 134, 156), INK, 3 * z)
    disc(d, (px, py), 8 * z, (70, 72, 90), INK, 2 * z)
    line(d, [cam.pt((14, 430)), cam.pt((14, room_top + 60))], (210, 190, 150, 255), max(1.5, 3 * z))
    lx, ly = cam.pt((-120, 330))
    line(d, [cam.pt((-120, 360)), (lx, ly)], (30, 30, 40, 255), max(1, 2 * z))
    glow_at(st, [(lx, ly)], 120 * z, (255, 190, 110), 130, blur=0.8)
    shape(d, [(lx - 9 * z, ly - 12 * z), (lx + 9 * z, ly - 12 * z), (lx + 11 * z, ly + 14 * z), (lx - 11 * z, ly + 14 * z)], (255, 214, 140), INK, 2.5 * z)
    # the road sign + a few dead trees on the far side
    for x0, hgt in ((1900, 280), (2900, 330), (-900, 300)):
        b0 = cam.pt((x0, surface_y(x0) - 4))
        top = cam.pt((x0 + 6, surface_y(x0) + hgt))
        cap(d, b0, top, 14 * z, (34, 40, 80), INK, 2.5 * z)
        for kk, (dx, dy) in enumerate(((-70, 0.62), (80, 0.72), (-50, 0.86))):
            a = cam.pt((x0 + 4, surface_y(x0) + hgt * (dy - 0.25)))
            b = cam.pt((x0 + dx, surface_y(x0) + hgt * dy))
            cap(d, a, b, 8 * z, (34, 40, 80), INK, 2 * z)


def lights(st, cam, s):
    """his headlamp at the bottom; the diamond turns the whole shaft blue"""
    yb = bottom(s)
    if s >= STRIKE:
        u = s - STRIKE
        k = clamp(u / 0.2) * (1 - 0.7 * smooth(prog(s, CLIMB1, OUT1 + 1)))
        pts = [cam.pt((0, y)) for y in np.arange(yb + 80, 40, 200)]
        glow_at(st, pts, 200 * cam.z, (110, 190, 255), int(55 * k), blur=0.9)
        if u < 1.2:
            x, y = cam.pt((GEM_X, yb + 30))
            glow_at(st, [(x, y)], (260 + 900 * u) * cam.z, (170, 220, 255), int(240 * (1 - u / 1.2)), blur=0.6)


def draw_rock(d, cam, c, r, ang, label):
    x, y = cam.pt(c)
    rr = r * cam.z
    if not (-rr < x < W + rr and -rr < y < H + rr):
        return
    disc(d, (x, y), rr, (118, 122, 140), INK, 4 * cam.z)
    ell(d, x - rr * 0.08, y - rr * 0.08, rr * 0.88, rr * 0.88, (134, 138, 156, 255))
    for k, (rad, sz) in enumerate(((0.5, 0.2), (0.62, 0.13), (0.3, 0.1), (0.7, 0.09), (0.15, 0.14))):
        a = ang + k * 1.27
        cx, cy = x + math.cos(a) * rr * rad, y + math.sin(a) * rr * rad
        ell(d, cx, cy, rr * sz, rr * sz * 0.85, (96, 100, 118, 255))
        ell(d, cx + rr * sz * 0.2, cy + rr * sz * 0.2, rr * sz * 0.6, rr * sz * 0.5, (106, 110, 128, 255))
    if label:
        f = font(BOLD, max(10, int(rr * K * min(0.42, 2.7 / max(4, len(label))))))
        tw = sum(f.getlength(c_) for c_ in label) + 2 * len(label)
        PW.spaced(d, x * K, (y - f.size / K * 0.62) * K, label, f, (246, 248, 255, 255), 2)


def draw_car(st, d, cam, s):
    x0 = car_x(s)
    if x0 > 4800:
        return
    crush = smooth(clamp((s - CRUSH) / 0.12)) if s >= CRUSH else 0.0
    hy = lambda y: y * (1 - 0.62 * crush) if y > 40 else y
    z = cam.z
    if crush < 0.5:                           # headlights point left (it drove in from the right)
        hx, hy_ = cam.pt((x0 - 205, 92))
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        f1, f2 = cam.pt((x0 - 1500, 0)), cam.pt((x0 - 1500, 300))
        ImageDraw.Draw(lay).polygon([(hx * K, hy_ * K), (f1[0] * K, f1[1] * K), (f2[0] * K, f2[1] * K)], fill=(255, 236, 170, 36))
        st.alpha_composite(lay)
        glow_at(st, [(hx, hy_)], 60 * z + 10, (255, 236, 170), 220, blur=0.6)
    body = [(x0 + 190, 40), (x0 - 200, 40), (x0 - 210, 110), (x0 - 120, 120), (x0 - 60, 190), (x0 + 110, 190), (x0 + 170, 120), (x0 + 200, 110)]
    shape(d, [cam.pt((bx, hy(by))) for bx, by in body], (226, 178, 58), INK, 4 * z)
    shape(d, [cam.pt((bx, hy(by))) for bx, by in [(x0 - 50, 128), (x0 - 108, 124), (x0 - 52, 180), (x0 + 98, 180), (x0 + 150, 124), (x0 + 40, 128)]],
          (40, 48, 92), INK, 3 * z)
    cap(d, cam.pt((x0 + 200, 80)), cam.pt((x0 - 205, 80)), 5 * z, (255, 226, 140), INK, 0.1)
    for wx in (x0 - 120, x0 + 120):
        disc(d, cam.pt((wx, 40)), 40 * z, (24, 24, 32), INK, 3 * z)
        disc(d, cam.pt((wx, 40)), 18 * z, (196, 170, 90), INK, 2 * z)
    if crush > 0:
        rng = np.random.default_rng(5)
        u = s - CRUSH
        if u < 1.0:
            for k in range(22):                  # glass and gold bits
                a = rng.uniform(math.pi * 1.05, math.pi * 1.95)
                v = rng.uniform(300, 700)
                px, py = cam.pt((x0 + math.cos(a) * v * u * -1, 120 - math.sin(a) * v * u - 900 * u * u * -0.0))
                py += 900 * u * u * z
                ell(d, px, py, 6 * z, 4 * z, ((170, 210, 255) if k % 2 else (240, 200, 80)) + (int(255 * (1 - u)),))


# ---------------------------------------------------------------- people
LOOK = {
    "WIFE": dict(skin=(246, 212, 186), top=(232, 92, 120), sleeve="short", pants=(232, 92, 120), skirt=(242, 240, 250), shoes=(232, 92, 120),
                 hair=(58, 32, 40), ponytail=True, clip=(250, 200, 80), blush=(240, 120, 140)),
    "HUS": dict(skin=(230, 186, 146), top=(240, 146, 40), sleeve="long", pants=(56, 78, 140), shoes=(110, 72, 40), hair=(50, 34, 28),
                hat="helmet", hat_col=(252, 202, 44), vest=(250, 240, 210), hands=(200, 150, 70), belt=(90, 60, 30)),
    "TEM": dict(skin=(214, 214, 226), top=(30, 30, 40), sleeve="long", pants=(30, 30, 40), shoes=(14, 14, 18), hair=(20, 20, 24),
                hat="fedora", hat_col=(22, 22, 28), band=(232, 186, 60), shades=(236, 190, 60), tie=(236, 190, 60)),
}
TAGS = {"WIFE": ("WIFE", (236, 104, 134)), "HUS": ("HUSBAND", (244, 182, 60)), "TEM": ("TEMPTATION", (236, 190, 60))}


def draw_person(st, d, cam, who, p, s):
    sp = cam.pose(p)
    zz = {j: float(v[2]) for j, v in p.items()}
    g = cam.z * SC / (S * 1.4) * 1.0
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    if who == "HUS" and s < STRIKE + 0.05:      # the pickaxe, behind his hands
        hw, ew, vw = pick_geom(s, p)
        h, end = np.array(cam.pt(hw)), np.array(cam.pt(ew))
        v = np.array([vw[0], -vw[1]])
        cap(d, tuple(h - v * 24 * g), tuple(end), 9 * g, (190, 136, 76), INK, 3 * g)
        nv = np.array([-v[1], v[0]])
        shape(d, [tuple(end - nv * 50 * g - v * 4 * g), tuple(end + v * 10 * g), tuple(end + nv * 44 * g - v * 6 * g), tuple(end - v * 8 * g)],
              (176, 182, 204), INK, 3 * g)
    if who == "TEM":
        glow_at(st, [sp["neck"], sp["hip"]], 50 * g, (240, 190, 60), 50, blur=0.8)
    expr = {"WIFE": "determined", "HUS": "determined", "TEM": "smug"}[who]
    if who == "WIFE":
        if SLIP <= s < BELIEVE:
            expr = "shocked"
        elif ROCKS[0][0] <= s < SLIP:
            expr = "tired"
        elif s >= RELEASE + 0.5:
            expr = "happy"
        elif s < CATCH - 0.2:
            expr = "shocked"
    if who == "HUS" and s >= STRIKE:
        expr = "happy" if not (CLIMB0 <= s < RELEASE + 0.5) else "determined"
    if who == "TEM" and s >= NOW + 0.4:
        expr = "shocked"
    draw_puppet(d, sp, zz, g, LOOK[who], expr, f, s)
    if who == "HUS" and s >= STRIKE + 0.35:     # the diamond: in his pocket while he climbs, held up at the end
        if s >= END0 + 0.9 or s < CLIMB0:
            hh = min((sp["hl"], sp["hr"]), key=lambda q: q[1])
            gem(st, d, hh[0], hh[1] - 28 * g, 26 * g, s)
        else:
            gx, gy = sp["hip"][0] + 24 * g * f, sp["hip"][1] - 4 * g
            glow_at(st, [(gx, gy)], 30 * g, (120, 200, 255), 160, blur=0.6)
    return sp, g


def gem(st, d, x, y, r, s):
    glow_at(st, [(x, y)], r * 3.2, (120, 200, 255), int(180 + 60 * math.sin(s * 6)), blur=0.6)
    shape(d, [(x - r, y - r * 0.25), (x - r * 0.5, y - r * 0.8), (x + r * 0.5, y - r * 0.8), (x + r, y - r * 0.25), (x, y + r)], (150, 222, 255), (24, 70, 130), 2.5)
    shape(d, [(x - r, y - r * 0.25), (x + r, y - r * 0.25), (x, y + r)], (86, 170, 246), (24, 70, 130), 2.0)
    shape(d, [(x - r * 0.5, y - r * 0.8), (x, y - r * 0.25), (x + r * 0.5, y - r * 0.8)], (226, 246, 255), (24, 70, 130), 1.5)


# ---------------------------------------------------------------- effects
def impact(st, d, x, y, z, u, seed, col=(214, 220, 240)):
    if u < 0.2:
        glow_at(st, [(x, y)], 130 * z + 40, (255, 255, 255), int(200 * (1 - u / 0.2)), blur=0.5)
    if u < 0.35:
        r = (40 + 600 * u) * z
        ell(d, x, y, r, r * 0.75, None, (255, 255, 255, int(200 * (1 - u / 0.35))), max(2, 8 * z * (1 - u / 0.35)))
    rng = np.random.default_rng(seed)
    if u < 0.9:
        for k in range(20):
            a = rng.uniform(math.pi, 2 * math.pi)
            v = rng.uniform(200, 560) * z
            px, py = x + math.cos(a) * v * u, y + math.sin(a) * v * u * 0.8 + 700 * z * u * u
            r = rng.uniform(4, 10) * z
            ell(d, px, py, r, r, col + (int(220 * (1 - u / 0.9)),))


def falling_dust(d, cam, s, t0):
    u = s - t0
    if not (0 <= u < 1.4):
        return
    rng = np.random.default_rng(int(t0 * 10))
    yb = bottom(s)
    for k in range(40):
        x = rng.uniform(-SH + 10, SH - 10)
        y = max(-rng.uniform(0, 300) - 1100 * u * u * rng.uniform(0.8, 1.2), yb + 8)
        px, py = cam.pt((x, y))
        r = rng.uniform(2, 6) * cam.z
        ell(d, px, py, r, r, (180, 170, 160, int(230 * (1 - u / 1.4))))


def speed_lines(d, box, s, dirx, seed):
    x0, y0, x1, y1 = box
    rng = np.random.default_rng(seed + int(s * 60))
    for k in range(14):
        y = rng.uniform(y0, y1)
        ln = rng.uniform(100, 300)
        xs = (x0 if dirx > 0 else x1) - dirx * rng.uniform(0, 60)
        line(d, [(xs, y), (xs - dirx * ln, y)], (230, 236, 255, int(rng.uniform(70, 170))), rng.uniform(2, 5))


# ---------------------------------------------------------------- cameras
def at_wife(s, z=1.1, dy=0.0):
    return (big_c(s)[0][0] - 160, 300 + dy, z)


def column(s):
    yb = bottom(s)
    top, bot = 760.0, yb - 160
    z = H / (top - bot)
    return (190, top - 0.5 * (top - bot), z)


def shot(s):
    """(cx, cy, zoom) of the planned shot at s, and whether this frame is a hard cut"""
    yb = bottom(s)
    dig = (30.0, yb + 250, 1.35)
    if s < CATCH:                     # the boulder rolls over the top and down the hill at her
        k = smooth(s / CATCH)
        return (lerp(1150, 480, k), lerp(480, 300, k), lerp(0.75, 1.05, k)), False
    if s < DIVE0:
        return at_wife(s, lerp(1.05, 1.12, prog(s, CATCH, DIVE0))), False
    if s < DIVE1:                     # down the shaft
        k = smooth(prog(s, DIVE0, DIVE1))
        a = at_wife(s, 1.12)
        return tuple(lerp(a[i], dig[i], k) for i in range(3)), False
    if s < ROCKS[0][0] - 0.35:
        return dig, False
    if s < 5.4:
        return (big_c(s)[0][0] + 20, 360, 0.95), s < ROCKS[0][0] - 0.3
    if s < ROCKS[1][0] - 0.3:         # the whole column: her up top, him far below
        return column(s), s < 5.45
    if s < 7.6:
        return (big_c(s)[0][0] + 140, 380, 0.85), s < ROCKS[1][0] - 0.25
    if s < CAR0 - 0.1:
        return dig, s < 7.65
    if s < T_OUT0:                    # headlights on the road over the hill
        return (lerp(2900, 2560, smooth(prog(s, CAR0, T_OUT0))), 360, 0.85), s < CAR0
    if s < SAY1:                      # he walks along the top
        p = tempt_pose(s)
        return (p["hip"][0] - 40, TOPY + 220, 1.05), s < T_OUT0 + 0.05
    if s < SAY2:                      # "HE'S DIGGING FOR NOTHING."
        return (1330, TOPY + 260, lerp(1.4, 1.5, prog(s, SAY1, SAY2))), s < SAY1 + 0.05
    if s < SLIP - 0.05:               # down the hill: him on top, her holding the weight
        return (790, 360, 0.66), s < SAY2 + 0.05
    if s < BELIEVE:
        return at_wife(s, 1.2), s < SLIP
    if s < STRIKE - 0.45:             # "I BELIEVE IN HIM."
        a = wife_pose(s)["head"]
        return (a[0] + 60, a[1] - 60, lerp(1.7, 1.8, prog(s, BELIEVE, STRIKE))), s < BELIEVE + 0.05
    if s < CLIMB0:                    # the last strike
        return dig, s < STRIKE - 0.4
    if s < CLIMB1 + 0.2:              # the camera rides up with him
        p = husband_pose(s)
        return (60, p["hip"][1] + 40, 1.15), False
    if s < NOW:
        k = smooth(prog(s, CLIMB1 + 0.2, OUT1))
        return (lerp(60, 400, k), lerp(190, 300, k), lerp(1.15, 1.05, k)), False
    if s < RELEASE + 0.1:
        return (420, 310, lerp(1.05, 1.15, prog(s, NOW, RELEASE))), False
    if s < CRUSH - 0.05:              # the weight goes back up, over the top, down onto the car
        c = big_c(s)[0]
        k = smooth(prog(s, RELEASE + 0.1, RELEASE + 0.5))
        return (lerp(500, c[0], k), lerp(320, c[1] + 120, k), lerp(1.05, 0.62, k)), False
    if s < END0:
        return (CAR_X + 120, 300, lerp(0.95, 0.88, prog(s, CRUSH, END0))), s < CRUSH
    k = smooth(prog(s, END0, END0 + 1.2))
    return (lerp(700, 330, k), lerp(380, 330, k), lerp(0.62, 1.25, smooth(prog(s, END0, S_END)))), s < END0 + 0.05


def shake(s):
    a = 0.0
    for t0, amp in [(CATCH, 16.0)] + [(t0, 10.0) for t0, _, _ in ROCKS] + [(SLIP, 14.0), (STRIKE, 10.0), (CRUSH, 28.0)]:
        if s >= t0:
            a += amp * math.exp(-(s - t0) * 7.0)
    return a


def intro(s):
    """s in [-PRE, 0]: from the diamond, up through the rock, past him, to the hilltop"""
    k = smooth((s + PRE) / PRE)
    a = (GEM_X - 40, bottom(0.0) + 120, 1.7)
    b = shot(0.0)[0]
    kz = smooth(clamp((k - 0.55) / 0.45))
    return (lerp(a[0], b[0], kz), lerp(a[1], b[1], k ** 1.4), lerp(a[2], b[2], kz))


def camera(s):
    (cx, cy, z), _ = shot(s) if s >= 0 else (intro(s), False)
    sh = shake(s)
    if sh > 0.3:
        rng = np.random.default_rng(int(s * 240))
        cx += rng.uniform(-sh, sh) / z
        cy += rng.uniform(-sh, sh) / z
    return Cam2(cx, cy, z)


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    if CATCH - 0.25 <= s < CATCH + 0.15 or SLIP - 0.05 <= s < SLIP + 0.3 or CRUSH - 0.12 <= s < CRUSH + 0.25:
        r = 0.45
    if STRIKE - 0.1 <= s < STRIKE + 0.35:
        r = 0.4
    return r * SPEED


_V, _S = [0.0], [-PRE]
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
def bubble(dd, x, y, txt, size=44, dark=False, pop=1.0):
    size = int(size * pop)
    f = font(BOLD, size)
    w = sum(f.getlength(c) for c in txt) + 3 * len(txt) + 44
    x = clamp(x, w / 2 + 24, W - w / 2 - 24)
    y = clamp(y, 430, H - 200)
    fill = (22, 22, 34, 240) if dark else (250, 250, 255, 245)
    tc = (250, 206, 80) if dark else (24, 26, 50)
    oc = (236, 190, 60, 255) if dark else (24, 26, 50, 255)
    dd.polygon([(x - 14, y + size * 0.85 - 2), (x + 14, y + size * 0.85 - 2), (x, y + size * 0.85 + 18)], fill=oc)
    dd.rounded_rectangle((x - w / 2, y - size * 0.78, x + w / 2, y + size * 0.88), 22, fill=fill, outline=oc, width=4)
    PW.spaced(dd, x, y - size * 0.56, txt, f, tc + (255,), 3)


SAYS = [("TEM", SAY1, SAY2 - 0.05, "HE'S DIGGING FOR NOTHING."), ("TEM", SAY2, SLIP - 0.05, "LET GO. COME WITH ME."),
        ("WIFE", BELIEVE + 0.15, STRIKE - 0.45, "I BELIEVE IN HIM."), ("HUS", NOW, RELEASE + 0.3, "NOW!")]


def hud(im, s, heads, gs):
    dd = ImageDraw.Draw(im)
    if 1.3 <= s < S_LINE1 - 0.5:
        a = smooth(prog(s, 1.3, 1.6))
        PW.spaced(dd, W / 2, 62, "HE DUG FOR THE DREAM.", font(BOLD, 60), (246, 246, 252, int(255 * a)), 3)
        PW.spaced(dd, W / 2, 134, "SHE HELD THE WEIGHT.", font(BOLD, 60), (255, 200, 80, int(255 * a)), 3)
    if 2.0 <= s < S_LINE1 - 0.5:
        hot = s >= STRIKE
        txt = f"DAY {day(s):,}   ·   DEPTH {depth_m(s)} m"
        f = font(BOLD, 36)
        w = sum(f.getlength(c) for c in txt) + 4 * len(txt) + 50
        dd.rounded_rectangle((W / 2 - w / 2, 214, W / 2 + w / 2, 270), 28, fill=(16, 20, 46, 220), outline=((120, 200, 255) if hot else (90, 100, 160)) + (255,), width=3)
        PW.spaced(dd, W / 2, 220, txt, f, ((150, 220, 255) if hot else (236, 238, 250)) + (255,), 4)
    for who, t0, t1, txt in SAYS:
        if t0 <= s < t1 and who in heads and 0 <= heads[who][0] <= W and 0 <= heads[who][1] <= H:
            x, y = heads[who]
            pop = 1 + 0.3 * max(0.0, 1 - (s - t0) / 0.12)
            bubble(dd, x, y - 130 - 92 * gs.get(who, 1.0), txt, dark=(who == "TEM"), pop=pop)
    for j, (ln, col, t0) in enumerate((("HE DUG FOR IT.", (246, 246, 252), S_LINE1), ("SHE HELD FOR HIM.", (255, 200, 80), S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            PW.spaced(dd, W / 2, 300 + j * 100, ln, font(BOLD, 74), col + (int(255 * al),), 4)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.55 + 0.5 * np.exp(-(((_xx - W / 2) / (W * 0.8)) ** 2 + ((_yy - H * 0.55) / (H * 0.7)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def frame_story(t):
    s_raw = story(t)
    cam = camera(s_raw)
    s = max(0.0, s_raw)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    draw_world(st, cam, s)
    lights(st, cam, s)
    d = ImageDraw.Draw(st)
    draw_car(st, d, cam, s)
    for c, r, lab, ang in small_rocks(s):
        draw_rock(d, cam, c, r, ang, lab)
    bc, bang = big_c(s)
    if 0.3 <= s < CATCH or RELEASE + 0.1 <= s < CRUSH:
        x, y = cam.pt(bc)
        rr = R * cam.z
        speed_lines(d, (x - rr, y - rr, x + rr, y + rr), s, -1 if s < CATCH else (1 if bc[0] < CREST1 else 1), 3)
    draw_rock(d, cam, bc, R, bang, "BILLS")
    heads, gs = {}, {}
    order = [("HUS", husband_pose), ("WIFE", wife_pose), ("TEM", tempt_pose)]
    for who, fn in order:
        p = fn(s_raw if who == "HUS" else s)
        if p is None:
            continue
        sp, g = draw_person(st, d, cam, who, p, s)
        heads[who], gs[who] = sp["head"], g
    if CATCH <= s < CATCH + 1:
        x, y = cam.pt((BX0 - R, 170))
        impact(st, d, x, y, cam.z, s - CATCH, 3)
    for i, (t0, _, r) in enumerate(ROCKS):
        if t0 <= s < t0 + 1:
            c = ground_at(big_a(s) + R, 10)
            x, y = cam.pt((c[0], c[1] + 120))
            impact(st, d, x, y, cam.z * 0.8, s - t0, 10 + i)
        falling_dust(d, cam, s, t0 + 0.2)
    falling_dust(d, cam, s, SLIP + 0.15)
    u = strikes_at(s_raw)
    if u is not None and s_raw < STRIKE:
        x, y = cam.pt((GEM_X, bottom(s_raw) + 2))
        z = cam.z
        rng = np.random.default_rng(abs(int((s_raw // DIG_L) * 7 + (s_raw % DIG_L > 1.0))))
        if u < 0.12:
            glow_at(st, [(x, y)], 60 * z, (255, 236, 180), int(230 * (1 - u / 0.12)), blur=0.5)
        for k in range(14):
            a = rng.uniform(math.pi * 1.1, math.pi * 1.9)
            vv = rng.uniform(250, 600) * z
            px, py = x + math.cos(a) * vv * u, y + math.sin(a) * vv * u + 1400 * z * u * u
            if k < 7:
                line(d, [(px, py), (px - math.cos(a) * 16 * z, py - math.sin(a) * 16 * z)], (255, 230, 150, int(255 * max(0.0, 1 - u / 0.3))), max(1.5, 3 * z))
            else:
                ell(d, px, py, 5 * z, 4 * z, (90, 110, 180, int(255 * max(0.0, 1 - u / 0.5))))
    if s >= CRUSH:
        x, y = cam.pt((CAR_X, 130))
        impact(st, d, x, y, cam.z * 1.4, s - CRUSH, 21, col=(240, 210, 120))
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.55 * (1 - TOPDARK))
    if s_raw < -PRE + 0.25:
        a *= smooth((s_raw + PRE) / 0.25) * 0.7 + 0.3
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.35, thr=190)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    if s < S_LINE1 - 0.5:
        ft = font(BOLD, 36)
        placed = []
        for who in ("WIFE", "TEM", "HUS"):
            if who not in heads:
                continue
            hx, hy = heads[who]
            if -50 < hx < W + 50 and 300 < hy < H:
                lab, col = TAGS[who]
                ty = hy - 52 * gs[who] - 44
                for px_, py_ in placed:              # stack tags that would overlap
                    if abs(px_ - hx) < 230 and abs(py_ - ty) < 60:
                        ty = py_ - 66
                placed.append((hx, ty))
                tag(dd, hx, ty, lab, col, ft)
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
    burst(video_of(0.0), 1.3, 30, 300, 0.7, 1)
    mix_in(out, tone(1200, 1.2, (1, 1.5, 2), a=0.05, d=1.1), 0.05, 0.18, 0.0)      # the diamond's shimmer
    burst(video_of(CATCH), 0.5, 40, 1500, 1.0, 2)
    mix_in(out, tone(50, 0.6, (1, 2), a=0.002, d=0.5), video_of(CATCH), 0.6, 0.0)
    for k, (t0, _, _) in enumerate(ROCKS):
        burst(video_of(t0 - 0.9), 0.9, 30, 250, 0.35, 30 + k)
        burst(video_of(t0), 0.4, 40, 1500, 0.8, 40 + k)
    s = DIVE1 - 0.6
    while s < STRIKE:
        s += 2.21 / 2
        g = 0.32 if (DIVE1 < s < ROCKS[0][0] or 7.6 < s < CAR0) else 0.12
        mix_in(out, tone(1900, 0.18, (1, 2.7, 4.1), a=0.001, d=0.15), video_of(s), g, 0.0)
        burst(video_of(s), 0.08, 1500, 6000, g * 0.6, int(s * 10))
    burst(video_of(CAR0), CAR1 - CAR0 + 0.4, 50, 400, 0.4, 50)
    burst(video_of(SLIP), 0.5, 200, 3000, 0.6, 51)
    mix_in(out, tone(1500, 1.4, (1, 2, 3, 4.2), a=0.001, d=1.3), video_of(STRIKE), 0.5, 0.0)
    mix_in(out, tone(2600, 1.8, (1, 1.5, 2), a=0.05, d=1.6), video_of(STRIKE + 0.05), 0.25, 0.0)
    burst(video_of(RELEASE), 1.6, 30, 300, 0.7, 52)
    burst(video_of(CRUSH), 0.8, 40, 3000, 1.0, 53)
    mix_in(out, tone(45, 1.0, (1, 2), a=0.002, d=0.9), video_of(CRUSH), 0.8, 0.0)
    for k in range(10):
        mix_in(out, tone(3000 + 400 * k, 0.2, (1,), a=0.001, d=0.18), video_of(CRUSH) + 0.04 * k, 0.08, 0.0)
    out *= np.clip((DUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "dig"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [-0.9, -0.4, 0.5, CATCH + 0.1, 2.2, 3.6, ROCKS[0][0] + 0.1, 6.0, ROCKS[1][0] + 0.2, 8.3, CAR1, SAY1 + 0.4, SAY2 + 0.4,
              SLIP + 0.15, BELIEVE + 0.5, STRIKE + 0.15, 18.5, OUT1 + 0.4, NOW + 0.2, TOP_T, CRUSH + 0.1, S_END - 0.4]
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
