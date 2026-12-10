#!/usr/bin/env python3
"""EGO vs FEAR vs LAZINESS vs DISCIPLINE: WHO CROSSES THE FROZEN LAKE? Night, aurora, 3D perspective cameras.

The ice cracks under the runners from frame 0. FEAR never steps off the shore. EGO stops in the middle to show off
(dance 93_03) - the ice breaks, he goes in (90_18) and swims (125_06). LAZINESS starts fast and stops to rest (79_71).
DISCIPLINE trips (104_13 + 90_16) - LAZINESS laughs (79_70) - a notebook flashback - he gets up (140_01). The whole lake
starts breaking behind him (LAZINESS goes in); he leaps floe to floe (running leap 49_04, the last one in slow motion)
to the far shore at sunrise. ICE LEFT n% counts down.
THE ICE BROKE FOR EVERYONE. / ONLY ONE KEPT MOVING.

    python3 stick/icelake.py --stills [t ...]   -> stick/icelake/stills.png   (t = video seconds)
    python3 stick/icelake.py stick/frozen-lake.mp4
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
import obstacle_fb as FBM  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.05
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "icelake"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "Ego vs Fear vs Laziness vs Discipline: Who Crosses The Frozen Lake? 🧊 #shorts"

RUN, RUN_A, RUN_P, STRIDE = "009/09_01", 0.30, 0.742, 430.0
WALK = "007/07_01"
TRIP, DIVE, GETUP = "104/104_13", "090/90_16", "140/140_01"
DANCE, KOF, SWIM, TIRED, JOY, SCARED = "093/93_03", "090/90_18", "125/125_06", "079/79_71", "079/79_69", "079/79_73"
LAUGH = "079/79_70"
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05
TC, TL = 0.2, 0.22

NAMES = {"YOU": "DISCIPLINE", "LAZY": "LAZINESS"}
COL = {"EGO": (140, 80, 200), "FEAR": (110, 135, 215), "LAZY": (232, 132, 40), "YOU": None}
ZL = {"YOU": -240.0, "EGO": -60.0, "LAZY": 110.0, "FEAR": 160.0}
WY = -24.0                         # water level (ice top = 0)
SHORE0 = 0.0                       # the start shore ends here (x < 0 is land)
SHORE1 = 4060.0                    # the far shore starts here
GAPS = [(3000.0, 3180.0), (3420.0, 3600.0), (3840.0, SHORE1 - 0.0)]   # open water ahead (the last gap reaches the shore)
GAPS[2] = (3840.0, 4010.0)
FAR_ICE_END = SHORE1

# ---------------------------------------------------------------- plans: (kind, dur, x0, x1[, extra])
V_YOU, V_EGO, V_LAZY = 470.0, 660.0, 560.0
X_DANCE = 1700.0
X_REST = 2300.0
X_TRIP = 2500.0


def leap_seg(x0, x1, ta, apex):
    return ("leap", TC + ta + TL, x0, x1, (ta, apex))


def plan_you():
    out = [("stand", 0.12, -60, -60)]
    out.append(("run", (X_TRIP + 60) / V_YOU, -60, X_TRIP))
    out.append(("trip", 0.95, X_TRIP, X_TRIP + 120))
    out.append(("lie", 0.45, X_TRIP + 120, X_TRIP + 120))
    out.append(("getup", 1.3, X_TRIP + 120, X_TRIP + 120))
    x = X_TRIP + 120
    for k, (g0, g1) in enumerate(GAPS):
        a, b = g0 - 45, g1 + 70
        out.append(("run", (a - x) / V_YOU, x, a))
        last = k == len(GAPS) - 1
        out.append(leap_seg(a, b, 0.75 if last else 0.52, 170 if last else 120))
        x = b
    out.append(("run", 160 / V_YOU, x, x + 160))
    out.append(("cheer", 30, x + 160, x + 160))
    return out


def plan_ego():
    return [("stand", 0.12, -40, -40), ("run", (X_DANCE + 40) / V_EGO, -40, X_DANCE), ("dance", 1.6, X_DANCE, X_DANCE),
            ("drop", 0.55, X_DANCE, X_DANCE + 25), ("swim", 30, X_DANCE + 25, X_DANCE + 25)]


def plan_lazy():
    return [("stand", 0.12, -50, -50), ("run", (X_REST + 50) / V_LAZY, -50, X_REST), ("tired", 1.4, X_REST, X_REST),
            ("laugh", 1.5, X_REST, X_REST), ("tired2", 30, X_REST, X_REST)]


PLANS = {"YOU": plan_you(), "EGO": plan_ego(), "LAZY": plan_lazy(), "FEAR": [("scared", 60, -260, -260)]}


def seg_of(nm, s):
    t = 0.0
    P_ = PLANS[nm]
    for i, sg in enumerate(P_):
        if s < t + sg[1] or i == len(P_) - 1:
            return i, sg, s - t, t
        t += sg[1]


def seg_start(nm, kind, n=0):
    t = 0.0
    for sg in PLANS[nm]:
        if sg[0] == kind:
            if n == 0:
                return t
            n -= 1
        t += sg[1]
    return None


EGO_DANCE = seg_start("EGO", "dance")
EGO_DROP = seg_start("EGO", "drop")
EGO_SPLASH = EGO_DROP + 0.55
YOU_TRIP = seg_start("YOU", "trip")
YOU_LIE = seg_start("YOU", "lie")
YOU_UP = seg_start("YOU", "getup")
YOU_RUN2 = YOU_UP + 1.3
LEAPS = [seg_start("YOU", "leap", k) for k in range(3)]
YOU_FIN = seg_start("YOU", "cheer")
LAZY_REST = seg_start("LAZY", "tired")
LAZY_LAUGH = seg_start("LAZY", "laugh")
FRONT0 = YOU_UP + 0.5              # the lake starts breaking behind him
FRONT_V = 390.0
LAZY_DROP = FRONT0 + (X_REST - X_DANCE) / FRONT_V
LAZY_SPLASH = LAZY_DROP + 0.55
FEAR_OUT = FRONT0 + X_DANCE / 640.0
STORY_END = YOU_FIN + 3.3
SLOW = (LEAPS[2] + TC, LEAPS[2] + TC + 0.75, 0.45)      # story range played at 45 % speed
FB_AT = YOU_LIE + 0.25
FB_DUR = 2.3


def lazy_state(s):
    if s >= LAZY_DROP:
        return ("drop", s - LAZY_DROP) if s < LAZY_SPLASH else ("swim", s - LAZY_SPLASH)
    return None


# ---------------------------------------------------------------- poses
def run3(x, z):
    return pose3(RUN, RUN_A + ((x / STRIDE) % 1.0) * RUN_P, (x, z), 0.0, S)


def trip_pose(u, x, z):
    T1 = 0.5
    q = pose3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), (x, z), math.pi, S)
    if u >= T1 - 0.08:
        dv = pose3(DIVE, lerp(3.3, 3.95, clamp((u - T1) / 0.45)), (x, z), 0.0, S)
        q = blend3(q, dv, smooth(clamp((u - T1 + 0.08) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


def raw_pose(nm, sg, u, z, s):
    kind, dur, x0, x1 = sg[:4]
    k = clamp(u / dur) if dur > 0 else 1.0
    x = lerp(x0, x1, k)
    if kind == "stand":
        return run3(x, z), "determined"
    if kind == "run":
        return run3(x, z), ("smug" if nm == "EGO" else "determined")
    if kind == "scared":
        return pose3(SCARED, 1.0 + (u * 0.8) % 5.0, (x, z), 0.15, S), "nervous"
    if kind == "dance":
        return pose3(DANCE, lerp(0.5, 3.4, k), (x, z), -math.pi / 2, S), "smug"
    if kind == "drop":      # the ice gives way: down into the water
        p = pose3(KOF, lerp(0.75, 1.2, k), (x, z), math.pi, S)
        return shift3(p, dy=(WY - 40) * k * k), "shocked"
    if kind == "swim":
        p = pose3(SWIM, 6.0 + u * 0.8, (x0 + 30 * math.sin(u), z), -math.pi / 2, S)
        low = min(q[1] for q in p.values())
        return shift3(p, dy=WY - 30 - low), "cry"
    if kind in ("tired", "tired2"):
        return pose3(TIRED, 1.0 + (u * 0.8) % 1.8, (x, z), -math.pi / 2, S), "tired"
    if kind == "laugh":
        return pose3(LAUGH, 1.0 + (u * 1.1) % 4.4, (x, z), -math.pi / 2, S), "laugh"
    if kind == "trip":
        return trip_pose(u, x, z), ("shocked" if u < 0.6 else "cry")
    if kind == "lie":
        return trip_pose(1.0, x0, z), "cry"
    if kind == "getup":
        g = pose3(GETUP, lerp(1.7, 4.6, k), (x, z), 0.0, S)
        return blend3(trip_pose(1.0, x, z), g, smooth(clamp(u / 0.25))), "determined"
    if kind == "leap":
        ta, apex = sg[4]
        if u < TC:
            return pose3(JUMP, lerp(J_C0, J_C1, u / TC), (x0, z), 0.0, S), "determined"
        if u < TC + ta:
            kk = (u - TC) / ta
            p = pose3(JUMP, lerp(J_C1, J_A1, kk), (lerp(x0, x1, kk), z), 0.0, S)
            return shift3(p, dy=4 * apex * kk * (1 - kk)), "determined"
        return pose3(JUMP, lerp(J_A1, J_L1, clamp((u - TC - ta) / TL)), (x1, z), 0.0, S), "determined"
    if kind == "cheer":
        return pose3(JOY, 0.9 + u % 1.6, (x, z), -math.pi / 2, S), "happy"
    return run3(x, z), "neutral"


def runner_pose(nm, s):
    if nm == "LAZY" and lazy_state(s):
        m, u = lazy_state(s)
        x = X_REST
        if m == "drop":
            p, e = raw_pose(nm, ("drop", 0.55, x, x + 20), u, ZL[nm], s)
            q, _ = raw_pose(nm, ("tired2", 30, x, x), s - LAZY_REST - 2.9, ZL[nm], s)
            return blend3(q, p, smooth(clamp(u / 0.12))), e, "drop"
        p, e = raw_pose(nm, ("swim", 30, x + 20, x + 20), u, ZL[nm], s)
        return p, e, "swim"
    i, sg, u, t0 = seg_of(nm, s)
    p, e = raw_pose(nm, sg, u, ZL[nm], s)
    if i > 0 and u < 0.12:
        prev = PLANS[nm][i - 1]
        q, _ = raw_pose(nm, prev, prev[1], ZL[nm], s)
        p = blend3(q, p, smooth(u / 0.12))
    if i + 1 < len(PLANS[nm]) and sg[0] == "leap" and u > sg[1] - 0.08:     # land into the run
        nx = PLANS[nm][i + 1]
        q, _ = raw_pose(nm, nx, 0.0, ZL[nm], s)
        p = blend3(p, q, smooth((u - (sg[1] - 0.08)) / 0.08))
    return p, e, sg[0]


def xpos(nm, s):
    return runner_pose(nm, s)[0]["hip"][0]


# ---------------------------------------------------------------- the ice (a jittered grid of slabs)
GX = np.arange(SHORE0, FAR_ICE_END + 1, 150.0)
GZ = np.arange(-900.0, 901.0, 150.0)
_rng = np.random.default_rng(3)
GRID = np.zeros((len(GX), len(GZ), 2))
for i, x in enumerate(GX):
    for j, z in enumerate(GZ):
        jx = 0 if i in (0, len(GX) - 1) else _rng.uniform(-50, 50)
        GRID[i, j] = (x + jx, z + _rng.uniform(-50, 50))
CELLS = []      # (corners xz, center, tb, kind, seed, shade)
for i in range(len(GX) - 1):
    for j in range(len(GZ) - 1):
        cs = [GRID[i, j], GRID[i + 1, j], GRID[i + 1, j + 1], GRID[i, j + 1]]
        cx, cz = np.mean(cs, axis=0)
        kind, tb = "floe", 1e9
        if any(g0 - 20 <= cx <= g1 + 20 for g0, g1 in GAPS):
            kind, tb = "open", -1.0
        else:
            dx, dz = cx - X_DANCE, cz - ZL["EGO"]
            if math.hypot(dx * 0.9, dz) < 210:
                kind, tb = "hole", EGO_DROP + 0.02 + math.hypot(dx, dz) / 2500
            elif cx >= X_DANCE - 80:
                tb = FRONT0 + (cx - X_DANCE) / FRONT_V + _rng.uniform(-0.12, 0.12) + abs(cz) / 2200
            else:
                tb = FRONT0 + (X_DANCE - cx) / 640.0 + _rng.uniform(-0.12, 0.12) + abs(cz) / 2200
        CELLS.append((cs, (cx, cz), tb, kind, int(_rng.integers(1000)), _rng.uniform(0.94, 1.04)))
N_ICE = sum(1 for c in CELLS if c[3] != "open")
_TBS = np.array([c[2] for c in CELLS if c[3] != "open"])


def ice_left(s):
    return 100.0 * float(np.mean(1 - np.clip((s - _TBS) / 0.5, 0, 1)))


def cell_tb(x, z):
    best, bd = 1e9, 1e9
    for cs, (cx, cz), tb, kind, *_ in CELLS:
        d = (cx - x) ** 2 + (cz - z) ** 2
        if d < bd:
            bd, best = d, tb
    return best


# cracks: (x, z, t0, length, seed) - grow radially from a point while the ice holds
CRACKS = []
for nm, v, x_stop in (("YOU", V_YOU, X_TRIP), ("EGO", V_EGO, X_DANCE), ("LAZY", V_LAZY, X_REST)):
    for k, x in enumerate(np.arange(150, x_stop, 260)):
        CRACKS.append((x + 40, ZL[nm] + 30, 0.12 + (x + 60) / v - 0.15, 120.0 + 40 * (k % 3), 7 + k + int(v)))
CRACKS.append((X_DANCE, ZL["EGO"], EGO_DANCE + 0.3, 520.0, 99))
CRACKS.append((X_DANCE + 60, ZL["EGO"] + 40, EGO_DANCE + 0.9, 420.0, 98))
CRACKS.append((X_REST, ZL["LAZY"], LAZY_REST + 0.4, 360.0, 97))
CRACKS.append((X_TRIP + 120, ZL["YOU"], YOU_LIE, 300.0, 96))
CRACKS = [(x, z, t0, L, sd, cell_tb(x, z)) for x, z, t0, L, sd in CRACKS]


def crack_lines(x, z, L, seed):
    rng = np.random.default_rng(seed)
    out = []
    for b in range(int(rng.integers(5, 8))):
        a = rng.uniform(0, 2 * math.pi)
        pts = [(x, z)]
        px, pz = x, z
        n = 6
        for k in range(n):
            a += rng.uniform(-0.6, 0.6)
            st = L / n * rng.uniform(0.6, 1.3)
            px, pz = px + math.cos(a) * st, pz + math.sin(a) * st * 0.8
            pts.append((px, pz))
        out.append(pts)
    return out


CRACK_GEOM = [crack_lines(x, z, L, sd) for x, z, t0, L, sd, _ in CRACKS]


# ---------------------------------------------------------------- sky
_SKY = {}


def sky_img(kind):
    if kind not in _SKY:
        h4, w4 = H // 4, W // 4
        k = np.linspace(0, 1, h4)[:, None, None]
        if kind == "night":
            a = np.array([3, 6, 16], np.float32) * (1 - k) + np.array([16, 34, 52], np.float32) * k
        else:
            a = np.array([34, 30, 70], np.float32) * (1 - k) ** 1.3 + np.array([255, 150, 90], np.float32) * k ** 1.6
        a = np.broadcast_to(a, (h4, w4, 3)).copy()
        if kind == "night":   # aurora curtains
            yy, xx = np.mgrid[0:h4, 0:w4].astype(np.float32)
            for (c, y0, amp, ph, col) in ((0, 120, 40, 0.0, (60, 255, 170)), (1, 160, 30, 1.7, (90, 200, 255)), (2, 95, 25, 3.1, (170, 110, 255))):
                curve = y0 + amp * np.sin(xx / 60 + ph) + 12 * np.sin(xx / 17 + ph * 2)
                band = np.exp(-np.clip(yy - curve, 0, None) / 55) * (yy > curve - 70) * np.exp(-np.clip(curve - yy, 0, None) / 8)
                rays = 0.55 + 0.45 * np.sin(xx / 3.1 + ph) ** 2
                a += band[..., None] * rays[..., None] * np.array(col, np.float32) * (0.35 if c else 0.5)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").resize((W * K, H * K), Image.BILINEAR)
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(5)
        for _ in range(170 if kind == "night" else 40):
            x, y = rng.uniform(0, W), rng.uniform(0, H * 0.55)
            r = rng.uniform(0.8, 2.0)
            ell(d, x, y, r, r, (230, 240, 255, int(rng.uniform(60, 210))))
        _SKY[kind] = im
    return _SKY[kind]


def dawn(s):
    return smooth(prog(s, LEAPS[2] - 0.6, YOU_FIN + 1.2))


# ---------------------------------------------------------------- the world
def render_world(cam, s, extra):
    st = sky_img("night").copy()
    dk = dawn(s)
    if dk > 0:
        st = Image.blend(st, sky_img("dawn"), dk)
    d = ImageDraw.Draw(st)
    P = lambda x, y, z: cam.pt((x, y, z))   # noqa
    # far mountains (beyond the far shore) + the far side
    rng = np.random.default_rng(8)
    pts = []
    for x in np.arange(-6000, 12001, 600):
        pts.append(P(x, rng.uniform(500, 1500), 9000))
    pts += [P(12000, -50, 9000), P(-6000, -50, 9000)]
    poly(d, pts, (int(lerp(18, 70, dk)), int(lerp(24, 50, dk)), int(lerp(44, 80, dk)), 255))
    if dk > 0:     # the sun rises behind the far shore
        sx, sy = P(SHORE1 + 3000, lerp(-600, 900, dk), 6000)
        g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        q = K / 4
        for r, al in ((620, 70), (360, 120), (190, 200)):
            gd.ellipse(((sx - r) * q, (sy - r) * q, (sx + r) * q, (sy + r) * q), (255, 190, 110, int(al * dk)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * q)).resize(st.size, Image.BILINEAR))
        d = ImageDraw.Draw(st)
        ell(d, sx, sy, 80, 80, (255, 236, 190, int(255 * dk)))
    # the water plane
    poly(d, [P(-4000, WY, -6000), P(14000, WY, -6000), P(14000, WY, 9000), P(-4000, WY, 9000)],
         (int(lerp(8, 40, dk)), int(lerp(20, 36, dk)), int(lerp(36, 64, dk)), 255))
    refl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(refl)
    for j in range(160):
        x, z = rng.uniform(-600, 5200), rng.uniform(-1200, 2500)
        a_ = P(x, WY, z)
        Lr = rng.uniform(30, 90) * cam.scale_at((x, WY, z))
        col = (90, 230, 170) if j % 3 == 0 else (110, 160, 230)
        if dk > 0.3:
            col = (255, 180, 120)
        rd.line([((a_[0] - Lr) * K, a_[1] * K), ((a_[0] + Lr) * K, a_[1] * K)], fill=col + (int(rng.uniform(30, 90)),), width=int(2 * K))
    st.alpha_composite(refl)
    d = ImageDraw.Draw(st)
    # shores (snowy banks)
    for x0, x1 in ((-3000, SHORE0), (SHORE1, 9000)):
        top = 14
        for face_ in ([P(x0, top, -3000), P(x1, top, -3000), P(x1, top, 4000), P(x0, top, 4000)],):
            poly(d, face_, (int(lerp(150, 235, dk)), int(lerp(170, 205, dk)), int(lerp(200, 200, dk)), 255))
        edge = SHORE0 if x1 == SHORE0 else SHORE1
        poly(d, [P(edge, top, -3000), P(edge, top, 4000), P(edge, WY, 4000), P(edge, WY, -3000)], (90, 100, 128, 255))
        line(d, [P(edge, top, -3000), P(edge, top, 4000)], (235, 242, 255, 255), 3)
    # pines on both shores
    trees = [(x, z) for x, z in zip(np.random.default_rng(31).uniform(SHORE1 + 250, SHORE1 + 1800, 26),
                                     np.random.default_rng(32).uniform(300, 2600, 26))]
    trees += [(x, z) for x, z in zip(np.random.default_rng(33).uniform(-1600, -350, 18), np.random.default_rng(34).uniform(300, 2600, 18))]
    trees.sort(key=lambda p: -cam.depth((p[0], 0, p[1])))
    for x, z in trees:
        if cam.depth((x, 0, z)) < 200:
            continue
        hgt = 380 + (x * 7 % 220)
        for lvl in range(3):
            yb = 40 + lvl * hgt * 0.24
            w_ = (130 - lvl * 32)
            a, b, c = P(x - w_, yb, z), P(x + w_, yb, z), P(x, yb + hgt * 0.45, z)
            poly(d, [a, b, c], (int(lerp(14, 30, dk)), int(lerp(36, 40, dk)), int(lerp(40, 46, dk)), 255))
            line(d, [a, c], (220, 232, 250, 150), 2)
    # the ice slabs, far to near
    order = sorted(range(len(CELLS)), key=lambda i: -cam.depth((CELLS[i][1][0], 0, CELLS[i][1][1])))
    for i in order:
        cs, (cx, cz), tb, kind, seed, shade = CELLS[i]
        if kind == "open":
            continue
        if cam.depth((cx, 0, cz)) < 60:
            continue
        v = clamp((s - tb) / 0.5)
        if kind == "hole":
            shrink = lerp(1.0, 0.25, v)
            drop = lerp(0, WY - 30, smooth(clamp((s - tb) / 1.2)))
            if s - tb > 1.2:
                continue
        else:
            shrink = lerp(1.0, 0.78, v)
            drop = lerp(0, -9, v) + (3 * math.sin(s * 2.6 + seed) if v > 0 else 0)
        tilt = v * 8 * math.sin(seed)
        pts3 = []
        for gx_, gz_ in cs:
            x = cx + (gx_ - cx) * shrink
            z = cz + (gz_ - cz) * shrink
            y = drop + tilt * ((x - cx) / 100)
            pts3.append((x, y, z))
        top = [P(*p) for p in pts3]
        if max(t[0] for t in top) < -50 or min(t[0] for t in top) > W + 50 or min(t[1] for t in top) > H + 50:
            continue
        if v > 0:      # broken: the slab shows its thickness
            for a_, b_ in zip(pts3, pts3[1:] + pts3[:1]):
                poly(d, [P(*a_), P(*b_), P(b_[0], b_[1] - 22, b_[2]), P(a_[0], a_[1] - 22, a_[2])], (70, 110, 150, 255))
        base = (lerp(150, 235, dk), lerp(185, 205, dk), lerp(215, 205, dk))
        col = tuple(int(c_ * shade * (1 - 0.18 * v)) for c_ in base)
        poly(d, top, col + (255,))
        if v > 0:
            line(d, top + [top[0]], (230, 245, 255, 200), 2)
    # cracks (white, glowing) on the ice that still holds
    for (x, z, t0, L, sd, tb), geom in zip(CRACKS, CRACK_GEOM):
        if s < t0 or s >= tb:
            continue
        g = smooth(clamp((s - t0) / (1.2 if L > 300 else 0.35)))
        for br in geom:
            n = max(1, int(round(g * (len(br) - 1))))
            pts = [P(px, 0.5, pz) for px, pz in br[:n + 1]]
            if len(pts) > 1:
                line(d, pts, (235, 248, 255, 230), 2.2)
    if extra:
        extra(st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    hy = cam.pt((1500, 0, 6000))[1]
    fog = np.exp(-((yy - hy) / 170) ** 2)[..., None]
    fc = np.array([lerp(80, 230, dk), lerp(110, 170, dk), lerp(150, 150, dk)])
    a = a * (1 - 0.35 * fog) + fc * 0.35 * fog
    vig = (0.45 + 0.65 * np.exp(-(((xx - 540) / 760) ** 2 + ((yy - 1000) / 1150) ** 2)))[..., None]
    a = hq.bloom(np.clip(a * vig, 0, 255).astype(np.uint8), 0.4, thr=180)
    return Image.fromarray(a).convert("RGBA")


# ---------------------------------------------------------------- camera
SHOTS = [   # (from, who, yaw, dist, pitch, lead)
    (0.0, "PACK", 0.55, 1150, 0.16, 120),
    (1.25, "FEAR", 0.9, 850, 0.12, 0),
    (2.3, "EGO", 0.32, 1000, 0.15, 60),
    (EGO_SPLASH + 0.55, "TRIP", 0.5, 1100, 0.15, 0),
    (YOU_RUN2 - 0.2, "CHASE", -1.05, 1150, 0.2, 0),
    (LEAPS[0] - 0.3, "YOU", 0.12, 1150, 0.12, 120),
    (YOU_FIN + 0.1, "FIN", -1.25, 1200, 0.22, 0),
]
CUTS = [sh[0] for sh in SHOTS[1:]]


def cam_at(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    t0, who, yaw, dist, pitch, lead = SHOTS[i]
    v = s - t0
    if who == "PACK":
        xs = [xpos(n, s) for n in ("YOU", "EGO", "LAZY")]
        target = (sum(xs) / 3 + lead, 120, -60)
        dist = dist - 90 * v
    elif who == "FEAR":
        target = (-240, 130, ZL["FEAR"])
        dist = dist - 80 * v
    elif who == "TRIP":
        p = runner_pose("YOU", s)[0]
        target = ((p["hip"][0] + X_REST) / 2 + 80, 110, -70)
    elif who == "CHASE":
        p = runner_pose("YOU", s)[0]
        target = (p["hip"][0] - 120, 110, ZL["YOU"] + 40)
    elif who == "FIN":
        p = runner_pose("YOU", s)[0]
        k = smooth(clamp(v / 2.4))
        target = (lerp(p["hip"][0], p["hip"][0] - 700, k), 130, lerp(ZL["YOU"], 0, k))
        dist = lerp(700, 2300, k)
        pitch = lerp(0.12, 0.3, k)
        yaw = lerp(-1.0, -1.45, k)
        v = 0
    else:
        p = runner_pose(who, s)[0]
        target = (p["hip"][0] + lead, 110, ZL[who])
    yaw += 0.07 * v
    return PCam(target, yaw, pitch, dist, 1500, W, H, 0.6), i


# ---------------------------------------------------------------- drawing
def draw_runner(st, cam, nm, p, e, s):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    if sc < 0.08:
        return sp, sc
    f = cam.facing(0.0)
    figure(st, sp, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    z = sc / S
    if COL[nm]:
        MC.S = sc
        outfit(d, sp, COL[nm], f, legs=False)
        MC.S = S
    if abs(z - 1) < 0.08:
        face(d, sp, e, f, s)
    else:
        Rr = 60
        lay = Image.new("RGBA", (2 * Rr * K, 2 * Rr * K), (0, 0, 0, 0))
        face(ImageDraw.Draw(lay), {"head": (Rr, Rr), "neck": (Rr, Rr + 40)}, e, f, s)
        n = max(2, int(2 * Rr * K * z))
        lay = lay.resize((n, n), Image.LANCZOS)
        hx, hy = sp["head"]
        st.paste(lay, (int((hx - Rr * z) * K), int((hy - Rr * z) * K)), lay)
    d = ImageDraw.Draw(st)
    hx, hy = sp["head"]
    if nm == "YOU":
        nx, ny = sp["neck"]
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    if nm == "EGO" and e not in ("shocked", "cry"):
        rrect(d, (hx - 4 * z - (34 * z if f < 0 else 0), hy - 10 * z, hx + (30 * z if f > 0 else 4 * z), hy + 2 * z), 4, (12, 12, 16, 255))
    if nm == "LAZY":     # a beanie
        ell(d, hx, hy - 14 * z, 30 * z, 18 * z, (232, 132, 40, 255))
        ell(d, hx, hy - 36 * z, 8 * z, 8 * z, (250, 240, 230, 255))
    return sp, sc


def splash(st, cam, x, y, z, tau, big=1.0):
    if not (0 <= tau < 0.8):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(x + z))
    for _ in range(int(44 * big)):
        vx, vy, vz = rng.uniform(-160, 160), rng.uniform(200, 560) * big, rng.uniform(-160, 160)
        px, py, pz = x + vx * tau, y + vy * tau - 1100 * tau * tau, z + vz * tau
        if py > y - 10:
            sx, sy = cam.pt((px, py, pz))
            r = 5 * cam.scale_at((px, py, pz))
            ell(d, sx, sy, r, r, (210, 232, 255, int(230 * (1 - tau / 0.8))))
    for k in range(3):
        r = (60 + 260 * tau + k * 40) * big
        pts = [cam.pt((x + r * math.cos(a), y, z + r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 28)]
        line(d, pts + [pts[0]], (220, 235, 255, int(160 * (1 - tau / 0.8))), 3)


def race_frame(s, clean=False):
    s = min(s, STORY_END - 0.01)
    cam, shot = cam_at(s)
    # shake on the big moments
    labels = []

    def extra(st):
        order = sorted(ZL, key=lambda n: -cam.depth(runner_pose(n, s)[0]["hip"]))
        for nm in order:
            p, e, kind = runner_pose(nm, s)
            if cam.depth(p["hip"]) < 480:      # too close to the lens (and very slow to draw)
                continue
            hx_, hy_ = cam.pt(p["hip"])
            if not (-250 < hx_ < W + 250 and -250 < hy_ < H + 250):      # off screen
                continue
            sp, sc = draw_runner(st, cam, nm, p, e, s)
            labels.append((nm, sp, sc, kind))
        splash(st, cam, X_DANCE + 25, WY, ZL["EGO"], s - EGO_SPLASH, 1.5)
        splash(st, cam, X_REST + 20, WY, ZL["LAZY"], s - LAZY_SPLASH, 1.3)
        for k in range(3):      # a spray of ice on every leap landing
            ln = LEAPS[k] + TC + PLANS["YOU"][[i for i, sg in enumerate(PLANS["YOU"]) if sg[0] == "leap"][k]][4][0]
            tau = s - ln
            if 0 <= tau < 0.5:
                x1 = PLANS["YOU"][[i for i, sg in enumerate(PLANS["YOU"]) if sg[0] == "leap"][k]][3]
                dd = ImageDraw.Draw(st)
                rng = np.random.default_rng(k + 50)
                for _ in range(26):
                    a = rng.uniform(0, 2 * math.pi)
                    r = rng.uniform(40, 200) * tau / 0.5
                    px, pz = x1 + math.cos(a) * r, ZL["YOU"] + math.sin(a) * r
                    py = 300 * tau - 900 * tau * tau + rng.uniform(0, 30)
                    sx, sy = cam.pt((px, max(0, py), pz))
                    rr = 4 * cam.scale_at((px, 0, pz))
                    ell(dd, sx, sy, rr, rr, (235, 245, 255, int(255 * (1 - tau / 0.5))))

    im = render_world(cam, s, extra)
    dd = ImageDraw.Draw(im)
    out_t = {"EGO": EGO_SPLASH - 0.2, "LAZY": LAZY_SPLASH - 0.2, "FEAR": FEAR_OUT}
    used = []
    for nm, sp, sc, kind in sorted(labels, key=lambda q: -q[2]):
        hx, hy = sp["head"]
        hy = hy - 60 * sc / S - 34
        while any(abs(hx - ux) < 190 and abs(hy - uy) < 34 for ux, uy in used):
            hy -= 34
        used.append((hx, hy))
        hy = hy + 60 * sc / S + 34
        if 0 < hx < W and 60 < hy < H and kind not in ("swim", "drop", "laugh") and sc > 0.25 and not clean:
            PW.spaced(dd, hx, hy - 60 * sc / S - 34, NAMES.get(nm, nm), font(SEMI, max(18, int(14 + 12 * sc / S))),
                      ((246, 200, 90) if nm == "YOU" else (230, 232, 240)) + (255,), 4)
    # bubbles + HAHAHA
    pos = {nm: sp["head"] for nm, sp, sc, kind in labels}
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    for who, a, b, txt in (("FEAR", 1.35, 2.3, "WHAT IF IT BREAKS?"), ("EGO", EGO_DANCE + 0.1, EGO_DANCE + 1.4, "WATCH THIS!"),
                           ("LAZY", LAZY_REST + 0.3, LAZY_REST + 1.4, "5 MORE MINUTES."), ("EGO", EGO_SPLASH + 0.1, EGO_SPLASH + 0.55, "HELP!")):
        if who in pos and not clean:
            R.bubble(st2, s, a, b, txt, pos[who][0] + 40, pos[who][1] - 70, 40)
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    if LAZY_LAUGH <= s < LAZY_LAUGH + 1.5 and "LAZY" in pos and not clean:
        hx, hy = pos["LAZY"]
        for i in range(2):
            PW.spaced(dd, hx + 40 * i - 20, hy - 120 - 60 * i + 8 * math.sin(s * 14 + i), "HAHAHA", font(BOLD, 46), (255, 255, 255, 255), 2)
    if clean:
        return im
    # roster (left) + ICE LEFT (right)
    a0 = smooth(prog(s, 0.6, 0.9))
    for i, nm in enumerate(("EGO", "FEAR", "LAZY", "YOU")):
        y = 70 + i * 46
        gone = nm in out_t and s >= out_t[nm]
        col = (120, 120, 130) if gone else ((246, 200, 90) if nm == "YOU" else (236, 238, 244))
        dd.rounded_rectangle((26, y - 4, 250, y + 38), 8, fill=(10, 12, 22, int(190 * a0)))
        PW.spaced(dd, 138, y, NAMES.get(nm, nm), font(BOLD, 28), col + (int(255 * a0),), 3)
        if gone:
            dd.line([(44, y + 17), (232, y + 17)], fill=(230, 60, 60, 255), width=5)
    if s < YOU_FIN + 0.3:
        il = ice_left(s)
        col = (246, 246, 250) if il > 60 else ((255, 190, 80) if il > 30 else (240, 80, 70))
        PW.spaced(dd, 860, 74, "ICE LEFT", font(SEMI, 28), (210, 214, 230, int(255 * a0)), 6)
        PW.spaced(dd, 860, 108, f"{int(round(il))}%", font(BOLD, 92), col + (int(255 * a0),), 2)
    # labels (not explanations)

    def say(t0, t1, txt, y=470, size=84, col=(246, 240, 226)):
        if t0 <= s < t1:
            a_ = smooth(prog(s, t0, t0 + 0.2)) * (1 - smooth(prog(s, t1 - 0.2, t1)))
            text(im, W / 2, y, txt, size, col=col, a=a_)
    say(0.7, 1.25, "THIN ICE.", size=96)
    say(YOU_RUN2 - 0.1, YOU_RUN2 + 1.3, "THE LAKE IS BREAKING.", size=70)
    say(LEAPS[2] + TC, LEAPS[2] + TC + 0.75, "DON'T STOP.", size=96, col=GOLD)
    if s >= YOU_FIN + 0.9:
        text(im, W / 2, 330, "THE ICE BROKE FOR EVERYONE.", 50, a=smooth(prog(s, YOU_FIN + 0.9, YOU_FIN + 1.2)))
        text(im, W / 2, 420, "ONLY ONE KEPT MOVING.", 64, col=GOLD, a=smooth(prog(s, YOU_FIN + 1.7, YOU_FIN + 2.0)))
    if SLOW[0] <= s < SLOW[1]:
        PW.spaced(dd, W / 2, 1720, "SLOW MOTION", font(SEMI, 30), (255, 230, 170, 180), 10)
    for at, amt in ((EGO_DROP, 70), (LAZY_DROP, 60), (FRONT0, 90)):
        if at <= s < at + 0.18:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(amt * (1 - (s - at) / 0.18)))))
    for cs in CUTS:
        if abs(s - cs) < 0.1:
            im = whip(im, 1 - abs(s - cs) / 0.1)
    return im


# ---------------------------------------------------------------- the clock: slow motion + the flashback
def story_of(t):
    """video clock (before SPEED) -> ("race", s) or ("fb", u)"""
    if t < FB_AT:
        return ("race", t)
    if t < FB_AT + FB_DUR:
        return ("fb", t - FB_AT)
    s = t - FB_DUR
    a, b, r = SLOW
    if s < a:
        return ("race", s)
    if s < a + (b - a) / r:
        return ("race", a + (s - a) * r)
    return ("race", s - (b - a) / r + (b - a))


TOTAL = STORY_END + FB_DUR + (SLOW[1] - SLOW[0]) * (1 / SLOW[2] - 1)
VDUR = TOTAL / SPEED
NF = int(round(VDUR * FPS))


def v_of(s):
    t = s + (FB_DUR if s >= FB_AT else 0.0)
    a, b, r = SLOW
    if s > a:
        t += (min(s, b) - a) * (1 / r - 1)
    return t / SPEED


_FRZ = {}


def flashback(u, freeze):
    k_in = float(smooth(clamp(u / 0.25)))
    k_out = float(1 - smooth(clamp((u - (FB_DUR - 0.2)) / 0.2)))
    z = 1 + 0.12 * k_in
    bg = freeze.resize((int(W * z), int(H * z)), Image.BILINEAR)
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    a = np.asarray(bg.convert("RGB"), np.float32)
    g = a.mean(axis=2, keepdims=True)
    sep = np.concatenate([g * 1.08, g * 0.9, g * 0.7], axis=2)
    a = (sep * 0.8 + a * 0.2) * (1 - 0.55 * k_in)
    bg = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").filter(ImageFilter.GaussianBlur(6 * k_in))
    card = FBM.notebook_card(u * 1.2)
    sc = (0.55 + 0.45 * k_in) * k_out + 0.001
    c = card.resize((max(2, int(card.width * sc)), max(2, int(card.height * sc))), Image.BILINEAR).rotate((1 - k_in) * -6, expand=True,
                                                                                                          resample=Image.BILINEAR)
    bg.alpha_composite(c, (W // 2 - c.width // 2, 1060 - c.height // 2))
    d = ImageDraw.Draw(bg)
    p = clamp(u / 1.6)
    n = int(lerp(1, 1000, p ** 1.6))
    PW.spaced(d, W / 2, 300, "FALLS IN PRACTICE", font(SEMI, 28), (210, 214, 230, int(255 * k_in * k_out)), 6)
    PW.spaced(d, W / 2, 336, f"{n:,}", font(BOLD, 96), (240, 80, 70, int(255 * k_in * k_out)), 2)
    text(bg, W / 2, 140, "DISCIPLINE,", 70, col=GOLD, a=k_in * k_out)
    if u < 1.6:
        text(bg, W / 2, 222, "HE HAS FALLEN BEFORE.", 56, col=(246, 240, 226), a=smooth(clamp((u - 0.3) / 0.25)) * k_out)
    else:
        text(bg, W / 2, 222, "HE ALWAYS GETS UP.", 64, col=GOLD, a=smooth(clamp((u - 1.65) / 0.2)) * k_out)
    return bg


def frame(t):
    m = story_of(t * SPEED)
    if m[0] == "fb":
        if "f" not in _FRZ:
            _FRZ["f"] = race_frame(FB_AT, clean=True)
        im = flashback(m[1], _FRZ["f"])
        if m[1] < 0.08:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(200 * (1 - m[1] / 0.08)))))
    else:
        im = race_frame(m[1])
    return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "Crossing the Chasm.mp3", 0.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.8, fin=0.02, fout=1.2)

    def crack(at, g=0.35, seed=1):
        for k in range(5):
            mix_in(out, noise(0.05, seed * 10 + k, lo=1500, hi=9000)[:int(0.05 * SR)] * env(int(0.05 * SR), 0.001, 0.02),
                   at + k * 0.045, g * (1 - k * 0.12), 0.0)
        mix_in(out, tone(70, 0.4, (1, 2), a=0.002, d=0.25), at, g * 0.6, 0.0)

    for x, z, t0, L, sd, tb in CRACKS:
        if t0 > 0:
            crack(v_of(t0), 0.25 if L < 300 else 0.5, sd)
    for tw in (EGO_SPLASH, LAZY_SPLASH):
        mix_in(out, noise(0.9, 5, lo=150, hi=6000)[:int(0.9 * SR)] * env(int(0.9 * SR), 0.005, 0.6), v_of(tw), 0.75, 0.0)
    for tb in (EGO_DROP, LAZY_DROP):
        crack(v_of(tb), 0.8, 77)
    rumble = noise(4.0, 8, lo=30, hi=400)[:int(4.0 * SR)] * np.linspace(0, 1, int(4.0 * SR)) ** 0.5 * np.linspace(1, 0.2, int(4.0 * SR))
    mix_in(out, rumble, v_of(FRONT0), 0.6, 0.0)
    for k in range(10):
        crack(v_of(FRONT0 + k * 0.45), 0.35, 200 + k)
    mix_in(out, noise(0.4, 3, lo=40, hi=900)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.002, 0.3), v_of(YOU_TRIP + 0.55), 0.8, 0.0)
    for k in range(3):     # leaps: whoosh + landing
        lsg = [sg for sg in PLANS["YOU"] if sg[0] == "leap"][k]
        ta = lsg[4][0]
        wh = noise(0.6, 60 + k, lo=300, hi=3000)[:int(0.6 * SR)] * np.sin(np.linspace(0, math.pi, int(0.6 * SR)))
        mix_in(out, wh, v_of(LEAPS[k] + TC), 0.3, 0.0)
        mix_in(out, noise(0.3, 70 + k, lo=60, hi=2500)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.002, 0.2), v_of(LEAPS[k] + TC + ta), 0.6, 0.0)
    mix_in(out, noise(0.5, 21, lo=300, hi=6000)[:int(0.5 * SR)] * env(int(0.5 * SR), 0.35, 0.1), v_of(FB_AT) - 0.4, 0.25, 0.0)
    for cs in CUTS:
        w_ = noise(0.25, int(cs * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, v_of(cs) - 0.2, 0.15, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(VDUR * k / 19, 2) for k in range(20)]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, 460), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s", "events:", {k: round(v_of(v), 2) for k, v in
              (("ego_dance", EGO_DANCE), ("ego_splash", EGO_SPLASH), ("trip", YOU_TRIP), ("fb", FB_AT), ("up", YOU_UP),
               ("front", FRONT0), ("lazy_splash", LAZY_SPLASH), ("leap0", LEAPS[0]), ("leap2", LEAPS[2]), ("fin", YOU_FIN))})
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
