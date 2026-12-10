#!/usr/bin/env python3
"""THE LAST FLAME - Talent vs Ego vs Luck vs Discipline: who actually wins? (long-form, LANDSCAPE, ~2:15)

A desert village at golden hour. The beacon on the cliff has gone out: if it isn't lit before the sun sets, the
village stays dark for a year. Four carry a flame across the desert, one world from start to end while the sun sets:
  the dunes      - TALENT runs off and mocks them, EGO turns back to bow to the village, LUCK's torch blows out and
                   lightning sets a dead tree alight next to him, DISCIPLINE keeps the same pace;
  the chasm      - they leap the broken bridge; LUCK jumps without looking, slips at the edge, his torch falls in.
                   DISCIPLINE goes back and pulls him up. LUCK is safe but out;
  the boulder    - TALENT pushes, runs out of breath, sits down: out. EGO won't help; when DISCIPLINE has pushed it
                   off the ledge, EGO runs through first;
  the beacon     - EGO is first to the top and stops to pose for the village; the wind takes his flame, he doesn't
                   notice. DISCIPLINE, shielding his, lights the beacon as the sun goes. The village lights up.
TALENT STARTED. LUCK HELPED. EGO SHOWED OFF. / DISCIPLINE FINISHED.

Real capture only: run 09_01, walk 07_01, running leap 49_04, trip 104_13 + 90_16, get up 140_01, helping someone up
22_01, push heavy box 81_06, out of breath 79_71, sit 13_04, stairs 83_27, arguing 80_48, show-off dance 93_03,
joy 79_69, laugh 79_70, idle 79_73, pointing 18_11.

    TP_WIDE=1 python3 stick/flame.py --stills [t ...]   -> stick/flame/stills.png
    TP_WIDE=1 python3 stick/flame.py stick/flame.mp4 [--silent]
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

os.environ.setdefault("TP_WIDE", "1")      # this one is landscape
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import hq  # noqa
import brand  # noqa
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S, GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from tryagain2 import clip  # noqa
from football import widen, root_off, P3, floor_it, b3, _path, _path_at, _path_len, clip_poly, glow_at, eye_cam, scarf  # noqa

FPS, SR = 30, 44100
SPEED = 1.05
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

RUN, RUN_A, RUN_P, STRIDE = "009/09_01", 0.30, 0.742, 430.0
WALK, WALK_A, WALK_P, WSTRIDE = "007/07_01", 0.3, 1.2, 300.0
LEAP = "049/49_04"                     # running leap: drive 1.12-1.33, air 1.33-1.78, land 1.78-2.05
TRIP, DIVE, GETUP, HELP = "104/104_13", "090/90_16", "140/140_01", "022/22_01"
PUSH, TIRED, SIT, STAIR = "081/81_06", "079/79_71", "013/13_04", "083/83_27"
ARGUE, DANCE, JOY, LAUGH, IDLE, POINT = "080/80_48", "093/93_03", "079/79_69", "079/79_70", "079/79_73", "018/18_11"
ST_A, ST_T, ST_LOW0 = 4.55, 1.3, 9.0  # stairs: two steps per cycle

# ---------------------------------------------------------------- the world (x = along the journey, y up)
CH0, CH1 = 3600.0, 3900.0       # the chasm
NAR0, NAR1 = 4700.0, 5650.0     # the narrow canyon
BOULDER0 = 5250.0
LEDGE_Z = 330.0                 # past the canyon the right side drops away
STX0, RISE, RUNS = 6300.0, 17.0, 42.0
NSTEP = 38
STX1 = STX0 + NSTEP * RUNS      # top of the stairs
TOPH = NSTEP * RISE
BEACON = np.array([STX1 + 260.0, TOPH, 0.0])
TREE = np.array([2050.0, 0.0, 330.0])
PIT = np.array([40.0, 0.0, 210.0])


def ground(x):
    if CH0 <= x < CH1:
        return -2000.0
    if x < STX0:
        return 0.0
    if x < STX1:
        return math.floor((x - STX0) / RUNS) * RISE
    return TOPH


def half_width(x):
    """the walls: wide open desert, then the narrow canyon"""
    if NAR0 + 120 <= x < NAR1 - 120:
        return 300.0
    if NAR0 - 200 <= x < NAR0 + 120:
        return lerp(1500, 300, smooth((x - NAR0 + 200) / 320))
    if NAR1 - 120 <= x < NAR1 + 200:
        return lerp(300, 1500, smooth((x - NAR1 + 120) / 320))
    return 1500.0


# ---------------------------------------------------------------- the story (story seconds)
GO = 9.0
E_BOW0, E_BOW1 = 10.6, 13.0               # EGO turns back to bow to the village
L_OUT, L_BOLT, L_RELIT = 18.0, 21.0, 23.6  # LUCK: torch blown out, lightning, relit at the burning tree
J_T, J_E, J_D, J_L = 35.0, 36.6, 38.4, 40.4  # the leaps
L_SLIP = J_L + 0.9
L_DROP = L_SLIP + 0.25                    # his torch falls
D_BACK, D_PULL = 42.8, 43.8               # DISCIPLINE goes back, pulls him up
L_OUTCARD = 47.0
T_PUSH0, T_TIRED, T_SIT = 53.0, 59.5, 62.5
T_OUTCARD = 63.0
D_PUSH0, D_PUSH1 = 63.0, 76.0             # DISCIPLINE pushes it alone, it goes over the ledge
E_RUN = 76.4
E_TOP, E_POSE = 93.0, 95.0
E_FLAMEOUT = 101.0
D_STAIRS, D_TOP = 80.2, 108.9
IGNITE = 111.0
E_OUTCARD = 113.5
S_LINE1, S_LINE2 = 121.0, 122.6
S_END = 128.0
SUN_T = (GO, IGNITE)                      # "SUNSET IN" runs out exactly as he lights it


def night(s):
    """0 = golden hour ... 1 = night"""
    return float(np.interp(s, [0, 30, 62, 92, 106, 140], [0.42, 0.5, 0.66, 0.86, 1.0, 1.0]))


# ---------------------------------------------------------------- plans
# ("run", t0, t1, (x0, z0), (x1, z1) [, via])   ("walk", ...)   ("leap", t0, t1, (x0, z0), (x1, z1))
# ("climb", t0, t1, x0, x1, z)                 ("clip", t0, t1, name, c0, c1, (x, z), heading, root_ref, (x1, z1)|None)
HD_BACK = math.pi
PLANS = {
    "TALENT": [
        ("clip", 0.0, GO, IDLE, 1.0, 3.0, (150.0, -60.0), 0.0, None, None),
        ("run", GO, 14.5, (150.0, -60.0), (3300.0, -40.0)),                                  # gone
        ("clip", 14.5, 20.0, LAUGH, 1.0, 4.0, (3300.0, -40.0), HD_BACK, None, None),       # laughs back at them
        ("clip", 20.0, J_T - 0.45, IDLE, 1.0, 4.5, (3300.0, -40.0), 0.0, None, None),
        ("run", J_T - 0.45, J_T, (3300.0, -40.0), (3540.0, -40.0)),
        ("leap", J_T, J_T + 1.0, (3540.0, -40.0), (4000.0, -40.0)),
        ("run", J_T + 1.0, J_T + 2.9, (4000.0, -40.0), (5040.0, -30.0)),
        ("clip", J_T + 2.9, T_PUSH0, IDLE, 1.0, 5.0, (5040.0, -30.0), 0.0, None, None),
        ("clip", T_PUSH0, T_TIRED, PUSH, 0.5, 3.2, (5040.0, -60.0), 0.0, None, None),     # pushes...
        ("clip", T_TIRED, T_SIT - 1.2, TIRED, 1.0, 3.0, (5000.0, -60.0), 0.0, None, None),     # ...out of breath
        ("walk", T_SIT - 1.2, T_SIT, (5000.0, -60.0), (4830.0, -250.0)),                         # walks off to the wall
        ("clip", T_SIT, 999.0, SIT, 2.2, 6.0, (4830.0, -250.0), 0.4, None, None),       # sits down: out
    ],
    "EGO": [
        ("clip", 0.0, GO, IDLE, 2.0, 4.0, (150.0, 60.0), 0.0, None, None),
        ("run", GO, E_BOW0, (150.0, 60.0), (900.0, 80.0)),
        ("clip", E_BOW0, E_BOW1, DANCE, 0.5, 3.0, (900.0, 80.0), HD_BACK, None, None),      # for the village
        ("run", E_BOW1, E_BOW1 + 4.5, (900.0, 80.0), (3260.0, 90.0)),
        ("clip", E_BOW1 + 4.5, J_E - 0.5, IDLE, 1.5, 5.5, (3260.0, 90.0), 0.0, None, None),
        ("run", J_E - 0.5, J_E, (3260.0, 90.0), (3540.0, 70.0)),
        ("leap", J_E, J_E + 1.0, (3540.0, 70.0), (4010.0, 70.0)),
        ("run", J_E + 1.0, J_E + 2.8, (4010.0, 70.0), (5000.0, 120.0)),
        ("clip", J_E + 2.8, 53.5, IDLE, 1.0, 4.0, (5000.0, 120.0), 0.0, None, None),
        ("clip", 53.5, E_RUN, ARGUE, 1.5, 9.0, (5000.0, 120.0), 0.0, None, None),         # "you push it"
        ("run", E_RUN, E_RUN + 2.4, (5000.0, 120.0), (STX0 - 20, 0.0)),
        ("climb", E_RUN + 2.4, E_TOP, STX0, STX1, 0.0),                                    # races up
        ("walk", E_TOP, E_TOP + 0.6, (STX1, 0.0), (STX1 + 120.0, -60.0)),
        ("clip", E_TOP + 0.6, E_POSE + 3.6, JOY, 0.9, 2.5, (STX1 + 120.0, -60.0), HD_BACK, None, None),   # waits for applause
        ("clip", E_POSE + 3.6, IGNITE + 1.2, DANCE, 0.5, 3.4, (STX1 + 120.0, -60.0), HD_BACK, None, None),
        ("clip", IGNITE + 1.2, 999.0, TIRED, 1.0, 5.0, (STX1 + 120.0, -60.0), 0.3, None, None),       # his flame is gone
    ],
    "LUCK": [
        ("clip", 0.0, GO, IDLE, 3.0, 5.0, (150.0, 180.0), 0.0, None, None),
        ("walk", GO, L_OUT, (150.0, 180.0), (1850.0, 200.0)),                                  # strolls
        ("clip", L_OUT, L_BOLT + 1.2, IDLE, 1.0, 3.8, (1850.0, 200.0), 0.3, None, None),    # the wind took it
        ("walk", L_BOLT + 1.2, L_RELIT - 0.8, (1850.0, 200.0), (1960.0, 300.0)),
        ("clip", L_RELIT - 0.8, L_RELIT + 0.4, POINT, 8.8, 9.6, (1960.0, 300.0), 0.2, None, None),   # torch to the fire
        ("clip", L_RELIT + 0.4, L_RELIT + 1.6, JOY, 0.9, 2.2, (1960.0, 300.0), -0.3, None, None),
        ("walk", L_RELIT + 1.6, L_RELIT + 7.9, (1960.0, 300.0), (3220.0, 200.0)),
        ("clip", L_RELIT + 7.9, J_L - 0.6, IDLE, 1.0, 4.0, (3220.0, 200.0), 0.0, None, None),
        ("run", J_L - 0.6, J_L, (3220.0, 200.0), (3540.0, 170.0)),
        ("leap", J_L, J_L + 0.9, (3540.0, 170.0), (3905.0, 170.0)),                         # short: on the edge
        ("clip", L_SLIP, L_SLIP + 0.6, TRIP, 0.62, 1.18, (3905.0, 170.0), HD_BACK, None, None),
        ("clip", L_SLIP + 0.6, D_PULL, DIVE, 3.95, 3.95, (3935.0, 170.0), 0.0, None, None),   # down at the brink
        ("clip", D_PULL, D_PULL + 2.6, GETUP, 1.7, 4.6, (3960.0, 170.0), 0.0, None, None),   # pulled up
        ("clip", D_PULL + 2.6, 999.0, TIRED, 1.0, 6.0, (3990.0, 170.0), HD_BACK, None, None),  # looks down: no flame
    ],
    "DIS": [
        ("clip", 0.0, GO, IDLE, 1.5, 3.5, (150.0, -170.0), 0.0, None, None),
        ("walk", GO, 22.0, (150.0, -170.0), (3280.0, -160.0)),                                # one steady pace
        ("clip", 22.0, J_D - 0.5, IDLE, 1.0, 5.0, (3280.0, -160.0), 0.0, None, None),
        ("run", J_D - 0.5, J_D, (3280.0, -160.0), (3540.0, -140.0)),
        ("leap", J_D, J_D + 1.0, (3540.0, -140.0), (4010.0, -140.0)),
        ("walk", J_D + 1.0, J_D + 1.5, (4010.0, -140.0), (4110.0, -140.0)),
        ("clip", J_D + 1.5, D_BACK, IDLE, 1.0, 3.0, (4110.0, -140.0), HD_BACK, None, None),   # turns: LUCK!
        ("walk", D_BACK, D_PULL, (4110.0, -140.0), (4030.0, 110.0)),                          # goes back for him
        ("clip", D_PULL, D_PULL + 2.6, HELP, 1.0, 3.6, (4030.0, 110.0), HD_BACK, None, None),  # pulls him up
        ("run", D_PULL + 2.6, D_PULL + 4.4, (4030.0, 110.0), (5020.0, 20.0)),
        ("clip", D_PULL + 4.4, D_PUSH0, IDLE, 1.0, 5.0, (5020.0, 20.0), 0.0, None, None),
        ("clip", D_PUSH0, D_PUSH0 + 6.5, PUSH, 0.5, 3.6, (5040.0, 10.0), 0.0, None, None),      # pushes alone...
        ("clip", D_PUSH0 + 6.5, D_PUSH1, PUSH, 1.6, 4.6, (5040.0, 10.0), 0.0, None, (5250.0, 10.0)),   # ...it moves
        ("walk", D_PUSH1, D_STAIRS, (5250.0, 10.0), (STX0 - 20, 0.0)),
        ("climb", D_STAIRS, D_TOP, STX0, STX1, 0.0),                                        # step by step
        ("walk", D_TOP, IGNITE - 1.3, (STX1, 0.0), (BEACON[0] - 110, 20.0)),
        ("clip", IGNITE - 1.3, IGNITE + 0.6, POINT, 8.6, 9.6, (BEACON[0] - 110, 20.0), 0.0, None, None),   # lights it
        ("clip", IGNITE + 0.6, 999.0, IDLE, 1.0, 6.0, (BEACON[0] - 120, 20.0), math.pi * 0.9, None, None),
    ],
}
WHO = ["TALENT", "EGO", "LUCK", "DIS"]


def boulder_x(s):
    return BOULDER0 + 210 * smooth(prog(s, D_PUSH0 + 6.5, D_PUSH1))


def boulder_pos(s):
    """rolls forward as he pushes, then off the ledge on the right"""
    r = 175.0
    x = boulder_x(s)
    u = max(0.0, s - D_PUSH1)
    z = 0.0 + 520 * smooth(clamp(u / 1.2))
    y = r - (0 if u < 0.6 else 1400 * (u - 0.6) ** 2)
    return np.array([x + 120 * smooth(clamp(u / 1.5)), y, z]), r


# ---------------------------------------------------------------- posing
def climb_pose(x, z, fast=1.0):
    cyc = 2 * RUNS
    x0 = STX0 + math.floor((x - STX0) / cyc) * cyc
    ph = (x - x0) / cyc
    p = P3(STAIR, ST_A + ph * ST_T, (x, z), 0.0, S)
    dy = ground(x0 + 1) - ST_LOW0
    return {j: v + np.array([0.0, dy, 0.0]) for j, v in p.items()}


def leap_pose(sg, u):
    _, t0, t1, a, b = sg
    a, b = np.array(a, float), np.array(b, float)
    # drive 0 - 0.18, air 0.18 - 0.82, land 0.82 - 1
    hd = math.atan2(b[1] - a[1], b[0] - a[0])
    if u < 0.18:
        k = u / 0.18
        pos = a + (b - a) * 0.08 * k
        return P3(LEAP, lerp(1.12, 1.33, k), tuple(pos), hd)
    if u < 0.82:
        k = (u - 0.18) / 0.64
        pos = a + (b - a) * lerp(0.08, 0.92, k)
        p = P3(LEAP, lerp(1.33, 1.78, k), tuple(pos), hd)
        lift = 150 * 4 * k * (1 - k)
        return {j: v + np.array([0.0, lift, 0.0]) for j, v in p.items()}
    k = (u - 0.82) / 0.18
    pos = a + (b - a) * lerp(0.92, 1.0, k)
    return P3(LEAP, lerp(1.78, 2.05, k), tuple(pos), hd)


def raw_pose(who, sg, s):
    kind, t0, t1 = sg[0], sg[1], sg[2]
    u = clamp((s - t0) / max(1e-6, t1 - t0))
    if kind in ("run", "walk"):
        pts = _path(sg)
        L = _path_len(pts)
        p, d = _path_at(pts, u)
        hd = math.atan2(d[1], d[0])
        if kind == "run":
            ph = ((u * L + 37 * WHO.index(who)) / STRIDE) % 1.0
            q = P3(RUN, RUN_A + ph * RUN_P, (p[0], p[1]), hd)
        else:
            ph = ((u * L + 51 * WHO.index(who)) / WSTRIDE) % 1.0
            q = P3(WALK, WALK_A + ph * WALK_P, (p[0], p[1]), hd)
        g = ground(p[0])
        return {j: v + np.array([0.0, max(g, 0.0) if g > -1 else 0.0, 0.0]) for j, v in q.items()}
    if kind == "leap":
        return leap_pose(sg, u)
    if kind == "climb":
        _, _, _, x0, x1, z = sg
        return climb_pose(lerp(x0, x1, u), z)
    _, _, _, nm, c0, c1, pos, hd, rref, pos1 = sg
    if pos1 is not None:
        pos = (lerp(pos[0], pos1[0], u), lerp(pos[1], pos1[1], u))
    p = P3(nm, lerp(c0, c1, u), pos, hd, S, rref)
    g = ground(pos[0])
    if g > 0:
        p = {j: v + np.array([0.0, g, 0.0]) for j, v in p.items()}
    if nm in (DIVE, TRIP, GETUP, SIT):
        p = floor_it(p, 6.0 + max(0.0, g))
    return p


def seg_i(who, s):
    pl = PLANS[who]
    for i, sg in enumerate(pl):
        if sg[1] <= s < sg[2]:
            return i
    return len(pl) - 1 if s >= pl[-1][1] else 0


def pose_of(who, s):
    pl = PLANS[who]
    i = seg_i(who, s)
    p = raw_pose(who, pl[i], s)
    if i > 0 and s < pl[i][1] + 0.16:
        q = raw_pose(who, pl[i - 1], pl[i][1] - 1e-4)
        p = b3(q, p, smooth((s - pl[i][1]) / 0.16))
    return p


def _chain():
    """every move starts where the last one ended"""
    for who, pl in PLANS.items():
        for i in range(1, len(pl)):
            sg = pl[i]
            t = sg[1]
            end = raw_pose(who, pl[i - 1], t - 1e-4)["hip"]
            if sg[0] in ("run", "walk", "leap"):
                pl[i] = sg[:3] + ((float(end[0]), float(end[2])),) + sg[4:]
            elif sg[0] == "clip":
                st = raw_pose(who, sg, t + 1e-4)["hip"]
                dx, dz = float(end[0] - st[0]), float(end[2] - st[2])
                pos = (sg[6][0] + dx, sg[6][1] + dz)
                pos1 = None if sg[9] is None else (sg[9][0] + dx, sg[9][1] + dz)
                pl[i] = sg[:6] + (pos,) + sg[7:9] + (pos1,)


_chain()


# ---------------------------------------------------------------- the torches
def torch_state(who, s):
    """'hand' (lit, in the hand), 'dark' (in the hand, out), 'ground' (stuck in the sand), 'gone'"""
    if who == "LUCK":
        if L_OUT <= s < L_RELIT:
            return "dark"
        if s >= L_DROP:
            return "gone"
    if who == "TALENT" and s >= T_PUSH0 - 0.3:
        return "ground"
    if who == "DIS" and D_PUSH0 - 0.3 <= s < D_PUSH1 + 0.2:
        return "ground"
    if who == "EGO" and s >= E_FLAMEOUT:
        return "dark"
    return "hand"


GROUND_TORCH = {"TALENT": np.array([4985.0, 0.0, -200.0]), "DIS": np.array([4980.0, 0.0, 150.0])}


def torch_tip(p):
    """the torch rises from the right hand, along the forearm, tipped up"""
    h, e = p["hr"], p["er"]
    d = h - e
    d = d / (np.linalg.norm(d) + 1e-6)
    d = d * 0.4 + np.array([0.0, 1.0, 0.0])
    d = d / np.linalg.norm(d)
    return h, h + d * 62


def flame_strength(who, s):
    if who == "LUCK" and L_OUT - 0.6 <= s < L_OUT:
        return 1 - (s - L_OUT + 0.6) / 0.6
    if who == "EGO" and E_FLAMEOUT - 1.4 <= s < E_FLAMEOUT:
        return 1 - (s - E_FLAMEOUT + 1.4) / 1.4
    if who == "LUCK" and L_RELIT - 0.2 <= s < L_RELIT + 0.4:
        return clamp((s - L_RELIT + 0.2) / 0.6)
    return 1.0


def draw_flame(st, d, cam, at, s, size=1.0, seed=0):
    if cam.depth(at) < 30:
        return
    x, y = cam.pt(at)
    sc = cam.scale_at(at) * size
    glow_at(st, [(x, y)], min(160.0, max(8.0, 70 * sc)), (255, 150, 50), 150, blur=0.6)
    for k, (col, r) in enumerate((((255, 110, 30), 1.0), ((255, 180, 60), 0.7), ((255, 245, 190), 0.38))):
        fl = 1 + 0.18 * math.sin(s * 23 + seed + k * 2)
        rr = 16 * sc * r
        lean = 6 * sc * math.sin(s * 9 + seed)
        poly(d, [(x + lean * 1.4, y - rr * 2.8 * fl)] + [(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.9)
                                                         for a in np.linspace(-0.2, math.pi + 0.2, 9)], col + (255,))


def draw_torch(st, d, cam, who, p, s):
    stt = torch_state(who, s)
    if stt == "gone":
        return
    if stt == "ground":
        base = GROUND_TORCH[who]
        a, b = base, base + np.array([12.0, 90.0, 0.0])
    else:
        a, b = torch_tip(p)
    if cam.depth(a) < 30 or cam.depth(b) < 30:
        return
    sc = cam.scale_at(b)
    line(d, [cam.pt(a), cam.pt(b)], (70, 44, 24, 255), max(1.5, 9 * sc))
    line(d, [cam.pt(b - (b - a) * 0.12), cam.pt(b)], (40, 30, 26, 255), max(2.0, 12 * sc))
    if stt == "dark":
        rng = np.random.default_rng(int(s * 6))
        x, y = cam.pt(b)
        for k in range(4):      # a thin wisp of smoke
            ph = (s * 0.6 + k / 4) % 1.0
            ell(d, x + 10 * sc * math.sin(ph * 6 + k), y - 90 * sc * ph, (5 + 10 * ph) * sc, (5 + 10 * ph) * sc, (150, 150, 155, int(90 * (1 - ph))))
        return
    k = flame_strength(who, s) * (0.6 if stt == "ground" else 1.0)
    if k > 0.02:          # a warm pool of light on the ground around him
        g = np.array([b[0], max(0.0, ground(b[0])), b[2]])
        if cam.depth(g) > 30:
            gx, gy = cam.pt(g)
            r = min(320.0, 260 * cam.scale_at(g) * k)
            lay = Image.new("RGBA", (int(r * 4 * K) + 4, int(r * 1.4 * K) + 4), (0, 0, 0, 0))
            ImageDraw.Draw(lay).ellipse((0, 0, lay.size[0] - 1, lay.size[1] - 1), fill=(255, 150, 60, int(70 * k)))
            lay = lay.filter(ImageFilter.GaussianBlur(max(1, r * 0.35 * K)))
            st.alpha_composite(lay, (int((gx - r * 2) * K), int((gy - r * 0.7) * K)))
        draw_flame(st, d, cam, b + np.array([0, 6, 0]), s, size=k, seed=WHO.index(who) * 3)


def luck_torch_fall(s):
    """his torch tumbles into the chasm"""
    u = s - L_DROP
    if not (0 <= u < 2.2):
        return None
    a = np.array([3895.0, 60.0, 175.0])
    return a + np.array([-60 * u, 120 * u - 600 * u * u, 0.0])


# ---------------------------------------------------------------- 3D helpers
def fogc(col, depth, s, k0=2500, k1=20000):
    hz = haze(s)
    k = clamp((depth - k0) / (k1 - k0)) * 0.7
    return tuple(int(lerp(c, f_, k)) for c, f_ in zip(col, hz))


def haze(s):
    n = night(s)
    if n < 0.4:
        return tuple(int(lerp(a, b, n / 0.4)) for a, b in zip((200, 120, 80), (176, 84, 58)))
    return tuple(int(lerp(a, b, (n - 0.4) / 0.6)) for a, b in zip((176, 84, 58), (16, 18, 36)))


SUN_DIR = np.array([0.92, 0.32, -0.2])
SUN_DIR = SUN_DIR / np.linalg.norm(SUN_DIR)


def lit(col, normal, s):
    n = night(s)
    nn = np.asarray(normal, float)
    nn = nn / (np.linalg.norm(nn) + 1e-9)
    dif = max(0.0, float(np.dot(nn, SUN_DIR))) * (1 - n) ** 1.3
    warm = np.array([1.0, 0.82 - 0.2 * n, 0.62 - 0.2 * n])
    amb = lerp(0.5, 0.2, n)
    night_tint = np.array([0.55, 0.62, 1.0]) * n + (1 - n)
    c = np.array(col, float) * (amb + 0.75 * dif * warm) * night_tint
    return tuple(int(clamp(v / 255) * 255) for v in c)


# ---------------------------------------------------------------- static scenery (built once)
_SCENE = None


def _facet_wall(out, x0, x1, side, rng):
    """the canyon wall on one side, as jagged low-poly facets"""
    step = 160.0
    xs = np.arange(x0, x1 + 1, step)
    tops = [rng.uniform(500, 1100) for _ in xs]
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        za = side * half_width(xa) + side * rng.uniform(0, 40)
        zb = side * half_width(xb) + side * rng.uniform(0, 40)
        ya, yb = tops[i], tops[i + 1]
        mid = ((xa + xb) / 2, (ya + yb) / 2 * rng.uniform(0.45, 0.7), (za + zb) / 2 + side * rng.uniform(-20, 40))
        base = (200, 104, 66) if rng.uniform() < 0.5 else (214, 124, 78)
        for tri in (((xa, 0, za), (xb, 0, zb), mid), ((xa, 0, za), mid, (xa, ya, za)), ((xb, 0, zb), (xb, yb, zb), mid),
                    ((xa, ya, za), mid, (xb, yb, zb))):
            a, b, c = (np.array(v, float) for v in tri)
            n = np.cross(b - a, c - a)
            if n[2] * side > 0:
                n = -n
            out.append((list(tri), base, n))
        # strata: a darker band across each face
        out.append(([(xa, ya * 0.55, za - side * 2), (xb, yb * 0.55, zb - side * 2), (xb, yb * 0.6, zb - side * 2), (xa, ya * 0.6, za - side * 2)],
                    (160, 80, 52), np.array([0, 0, -side])))


def _box(out, x0, x1, y0, y1, z0, z1, col):
    for q, n in (([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1)),
                 ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
                 ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0)),
                 ([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], (1, 0, 0)),
                 ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0))):
        out.append((q, col, np.array(n, float)))


HOUSES = []


def scene():
    """(pts, base colour, normal) for the canyon walls, dunes, the chasm, the stairs, the tower, the village"""
    global _SCENE
    if _SCENE is not None:
        return _SCENE
    rng = np.random.default_rng(4)
    out = []
    for side in (-1, 1):
        _facet_wall(out, NAR0 - 220, NAR1 + 220, side, rng)
    # distant mesas and dunes around the open desert
    for x in np.arange(-3000, 12000, 1100):
        for side in (-1, 1):
            z = side * rng.uniform(4200, 7000)
            hgt = rng.uniform(700, 2200)
            w = rng.uniform(600, 1200)
            col = (178, 96, 66) if side > 0 else (170, 90, 62)
            out.append(([(x - w, 0, z), (x + w, 0, z), (x + w * 0.8, hgt * 0.55, z), (x - w * 0.85, hgt * 0.55, z)], col, np.array([0, 0, -side])))
            out.append(([(x - w * 0.6, hgt * 0.55, z), (x + w * 0.55, hgt * 0.55, z), (x + w * 0.45, hgt, z), (x - w * 0.5, hgt, z)],
                        (194, 108, 72), np.array([0, 0.2, -side])))
            out.append(([(x - w * 0.5, hgt, z), (x + w * 0.45, hgt, z), (x + w * 0.45, hgt, z + side * 400), (x - w * 0.5, hgt, z + side * 400)],
                        (226, 150, 100), np.array([0, 1, 0])))
    # the chasm: a dark rift, lighter rock at its lips, black in the middle
    for z0 in np.arange(-3000, 3000, 300):
        jit = [rng.uniform(-25, 25) for _ in range(4)]
        for (xa, xb, col) in ((CH0 + jit[0], CH0 + 60, (132, 70, 50)), (CH0 + 60, CH0 + 110, (74, 38, 32)), (CH0 + 110, CH1 - 110, (40, 22, 22)),
                              (CH1 - 110, CH1 - 60, (74, 38, 32)), (CH1 - 60, CH1 + jit[1], (132, 70, 50))):
            out.append(([(xa, -1, z0), (xb, -1, z0), (xb, -1, z0 + 300), (xa, -1, z0 + 300)], col, np.array([0, 1, 0])))
    # the plateau and the cliff with the stairs cut into it
    _box(out, STX0 - 60, STX1, -10, 0, -500, 500, (214, 160, 108))
    for i in range(NSTEP):
        x0 = STX0 + i * RUNS
        y = (i + 1) * RISE
        _box(out, x0, x0 + RUNS, y - RISE, y, -150, 150, (206, 150, 104))
    for side in (-1, 1):     # the cliff rock either side of the stairs
        for i in range(0, NSTEP, 2):
            x0 = STX0 + i * RUNS
            y = (i + 2) * RISE
            _box(out, x0, x0 + 2 * RUNS, 0, y + rng.uniform(20, 90), side * 150 if side > 0 else -460, 460 if side > 0 else -150,
                 (190, 112, 74))
    _box(out, STX1, STX1 + 700, 0, TOPH, -520, 520, (196, 118, 78))       # the cliff top
    # the beacon tower: a stone drum with the brazier on top
    bx = BEACON[0]
    for k in range(10):
        a0, a1 = k * 2 * math.pi / 10, (k + 1) * 2 * math.pi / 10
        r = 120
        q = [(bx + math.cos(a0) * r, TOPH, math.sin(a0) * r), (bx + math.cos(a1) * r, TOPH, math.sin(a1) * r),
             (bx + math.cos(a1) * r * 0.8, TOPH + 170, math.sin(a1) * r * 0.8), (bx + math.cos(a0) * r * 0.8, TOPH + 170, math.sin(a0) * r * 0.8)]
        out.append((q, (176, 150, 124), np.array([math.cos((a0 + a1) / 2), 0.2, math.sin((a0 + a1) / 2)])))
    # the village: mud houses
    rng2 = np.random.default_rng(9)
    HOUSES.clear()
    for k in range(16):
        x = rng2.uniform(-1300, 250)
        side = 1 if k % 2 else -1
        z = side * rng2.uniform(520, 1250)
        w, d_, h = rng2.uniform(160, 260), rng2.uniform(160, 240), rng2.uniform(150, 260)
        _box(out, x, x + w, 0, h, z, z + d_, (214, 172, 124))
        HOUSES.append((x, w, h, z, d_))
    _SCENE = out
    return out


def draw_sky(st, cam, s):
    d = ImageDraw.Draw(st)
    n = night(s)
    hz = haze(s)
    top = tuple(int(lerp(a, b, clamp((n - 0.4) / 0.6))) for a, b in zip((52, 40, 70), (5, 6, 16)))
    hy = cam.pt(cam.C + np.array([cam.fw[0], 0, cam.fw[2]]) * 60000)[1]
    for y in range(0, H, 6):
        k = clamp((y - hy + 700) / 900)
        col = tuple(int(lerp(a, b, k)) for a, b in zip(top, hz))
        d.rectangle((0, y * K, W * K, (y + 6) * K), fill=col + (255,))
    if n > 0.55:      # stars
        rng = np.random.default_rng(5)
        a = int(255 * smooth((n - 0.55) / 0.45))
        for _ in range(260):
            x, y = rng.uniform(0, W), rng.uniform(0, max(80.0, min(H, hy - 60)))
            r = rng.uniform(0.6, 1.8)
            ell(d, x, y, r, r, (255, 255, 255, int(a * rng.uniform(0.4, 1))))
    # the sun: low in the west (+x), setting
    sun = cam.C + np.array([60000.0, lerp(5200, -1800, smooth(prog(s, 0, IGNITE))), -9000.0])
    if cam.depth(sun) > 100:
        x, y = cam.pt(sun)
        if -300 < x < W + 300:
            glow_at(st, [(x, y)], 260, (255, 170, 90), int(170 * (1 - n * 0.7)), blur=0.6)
            ell(d, x, y, 46, 46, (255, 236, 190, int(255 * clamp(1.2 - n))))


def draw_ground(st, cam, s, items):
    """sand tiles around the camera (sorted with everything else)"""
    xs = np.arange(-1800, 10200, 400.0)
    zs = np.arange(-4000, 4000, 400.0)
    cx = cam.C[0]
    for x0 in xs:
        if x0 + 400 < cx - 2500 or x0 > cx + 11000:
            continue
        for z0 in zs:
            if CH0 - 400 < x0 + 200 < CH1 + 400 and (CH0 <= x0 + 200 < CH1):
                continue
            xa, xb = x0, x0 + 400
            if xa < CH0 < xb:
                xb = CH0
            if xa < CH1 < xb:
                xa = CH1
            if STX0 - 60 <= (xa + xb) / 2 and abs(z0 + 200) < 600:
                continue
            q = [(xa, 0, z0), (xb, 0, z0), (xb, 0, z0 + 400), (xa, 0, z0 + 400)]
            dep = cam.depth(((xa + xb) / 2, 0, z0 + 200))
            if dep < 10:
                dep = 10
            tone_ = 0.9 + 0.1 * math.sin(x0 * 0.011 + z0 * 0.006) * math.cos(z0 * 0.004)
            items.append((dep + 1e5, "poly", (q, tuple(int(c * tone_) for c in (190, 132, 86)), np.array([0, 1, 0]))))


def draw_bridge(d, cam, s):
    """the broken rope bridge across the chasm: ropes, a few planks on each side, the gap in the middle"""
    n = night(s)
    rope = lit((120, 88, 56), (0, 1, 0), s)
    for z in (-140, 140):
        for xa, xb, sag in ((CH0 - 40, CH0 + 110, 30), (CH1 - 110, CH1 + 40, 30)):
            pts = [(lerp(xa, xb, k), 70 - sag * math.sin(math.pi * k), z) for k in np.linspace(0, 1, 8)]
            sp = [cam.pt(q) for q in pts if cam.depth(q) > 20]
            if len(sp) > 1:
                line(d, sp, rope + (255,), max(1.5, 5 * cam.scale_at(pts[0])))
    for x in list(np.arange(CH0, CH0 + 110, 26)) + list(np.arange(CH1 - 110, CH1, 26)):
        q = [(x, 4, -140), (x + 20, 4, -140), (x + 20, 4, 140), (x, 4, 140)]
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, lit((150, 108, 70), (0, 1, 0), s) + (255,))
    # the posts
    for x in (CH0 - 40, CH1 + 40):
        for z in (-150, 150):
            a, b = (x, 0, z), (x, 110, z)
            if cam.depth(a) > 20 and cam.depth(b) > 20:
                line(d, [cam.pt(a), cam.pt(b)], lit((96, 66, 40), (0, 0, -1), s) + (255,), max(2, 12 * cam.scale_at(b)))
    _ = n


# ---------------------------------------------------------------- characters
LOOK = {"TALENT": dict(body=(250, 206, 92), label="TALENT", lc=(255, 214, 110)),
        "EGO": dict(body=(178, 180, 192), label="EGO", lc=(230, 232, 240)),
        "LUCK": dict(body=(110, 200, 120), label="LUCK", lc=(150, 230, 150)),
        "DIS": dict(body=(255, 255, 255), label="DISCIPLINE", lc=(255, 255, 255))}


def expr_of(who, s):
    if who == "TALENT":
        if s >= T_TIRED:
            return "tired" if s < T_SIT + 1 else "sad"
        if 14.5 <= s < 20:
            return "laugh"
        return "smug"
    if who == "EGO":
        if E_BOW0 <= s < E_BOW1 or E_POSE <= s < IGNITE:
            return "happy"
        if s >= IGNITE + 1.2:
            return "cry"
        return "smug"
    if who == "LUCK":
        if L_OUT <= s < L_BOLT:
            return "nervous"
        if L_BOLT <= s < L_RELIT + 1.6:
            return "shocked" if s < L_BOLT + 0.8 else "happy"
        if L_SLIP <= s < D_PULL:
            return "shocked"
        if s >= D_PULL + 2.6:
            return "sad"
        return "happy"
    if s >= IGNITE + 0.3:
        return "happy"
    if L_SLIP <= s < D_PULL + 2.6:
        return "nervous"
    return "determined"


def draw_person(st, cam, who, p, s):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    lk = LOOK[who]
    body = tuple(int(c) for c in lit(lk["body"], (0.3, 0.6, -1), s))
    body = tuple(int(lerp(a, b, 0.45)) for a, b in zip(body, lk["body"]))
    figure(st, sp, sc, light=(0.6, -0.8), body=body)
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    face(d, sp, expr_of(who, s), f, s)
    if who == "DIS":
        scarf(d, sp, sc, f, s)
    if who == "EGO":
        hx, hy = sp["head"]
        nx, ny = sp["neck"]
        an = math.atan2(hy - ny, hx - nx)
        r = 31 * sc
        cx, cy = hx + math.cos(an) * r * 0.45, hy + math.sin(an) * r * 0.45
        px, py = -math.sin(an), math.cos(an)
        line(d, [(cx - px * r * 0.95, cy - py * r * 0.95), (cx + px * r * 0.95, cy + py * r * 0.95)], (240, 196, 60, 255), max(2, 9 * sc))
    if who == "LUCK":        # a four-leaf clover on his chest
        cx, cy = (sp["neck"][0] * 0.7 + sp["hip"][0] * 0.3), (sp["neck"][1] * 0.7 + sp["hip"][1] * 0.3)
        for a in range(4):
            ang = a * math.pi / 2 + math.pi / 4
            ell(d, cx + math.cos(ang) * 6 * sc, cy + math.sin(ang) * 6 * sc, 6 * sc, 6 * sc, (30, 120, 50, 255))
    draw_torch(st, d, cam, who, p, s)
    return sp, sc


def label(dd, sp, sc, who):
    lk = LOOK[who]
    hx, hy = sp["head"]
    sz = int(clamp(20 + 12 * sc, 20, 34))
    PW.spaced(dd, hx, hy - 34 * sc - sz - 12, lk["label"], font(SEMI, sz), lk["lc"] + (235,), 3)


# villagers: a small crowd at the edge of the village, watching them go (and cheering EGO's bow)
_VIL = None


def villagers():
    global _VIL
    if _VIL is None:
        rng = np.random.default_rng(21)
        _VIL = [(rng.uniform(-650, -80), rng.uniform(330, 900), rng.uniform(0, 4), int(rng.integers(0, 2))) for _ in range(26)]
    return _VIL


def draw_villagers(st, cam, s):
    d = ImageDraw.Draw(st)
    cheer = E_BOW0 <= s < E_BOW1 + 0.8 or s >= IGNITE + 0.5
    for x, z, ph, kind in sorted(villagers(), key=lambda v: -cam.depth((v[0], 100, v[1]))):
        if cam.depth((x, 100, z)) < 60:
            continue
        hd = math.atan2(-z, 600 - x) if s < IGNITE else 0.0
        nm, a, b = (JOY, 0.9, 2.5) if cheer else (IDLE, 1.0, 5.0)
        p = pose3(nm, a + ((s * 0.8 + ph) % 1.0) * (b - a), (x, z), hd, S * 0.95)
        sp = cam.pose(p)
        sc = S * 0.95 * cam.scale_at(p["hip"])
        col = lit((150, 112, 80), (0.3, 0.5, -1), s)
        ink = tuple(int(c * 0.45) for c in col)
        for a_, b_ in (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr")):
            line(d, [sp[a_], sp[b_]], ink + (255,), max(1.5, 20 * sc))
            line(d, [sp[a_], sp[b_]], col + (255,), max(1.0, 16 * sc))
        hx, hy = sp["head"]
        ell(d, hx, hy, 27 * sc, 27 * sc, ink + (255,))
        ell(d, hx, hy, 24 * sc, 24 * sc, col + (255,))


# ---------------------------------------------------------------- weather and effects
def lightning(st, d, cam, s):
    u = s - L_BOLT
    if not (0 <= u < 0.35):
        return
    top = TREE + np.array([-200.0, 3000.0, 400.0])
    pts = [top]
    rng = np.random.default_rng(3)
    for k in range(1, 9):
        q = top + (TREE + np.array([0, 160, 0]) - top) * (k / 8)
        if k < 8:
            q = q + np.array([rng.normal(0, 120), 0, rng.normal(0, 80)])
        pts.append(q)
    sp = [cam.pt(q) for q in pts if cam.depth(q) > 20]
    if len(sp) > 1:
        a = int(255 * (1 - u / 0.35))
        glow_at(st, sp[::2], 40, (200, 210, 255), a, blur=0.6)
        line(d, sp, (240, 244, 255, a), 7)
        line(d, sp, (255, 255, 255, a), 3)


def draw_tree(st, d, cam, s):
    """a dead tree; struck by lightning it burns"""
    base = TREE
    if cam.depth(base) < 40:
        return
    col = lit((90, 66, 48), (0, 0, -1), s) + (255,)
    trunk = [base, base + np.array([10, 160, 0]), base + np.array([-10, 230, 10])]
    branches = [(1, (60, 90, 0)), (1, (-70, 60, 10)), (2, (40, 70, 0)), (2, (-50, 50, 0))]
    sc = cam.scale_at(base + np.array([0, 120, 0]))
    line(d, [cam.pt(q) for q in trunk], col, max(2, 20 * sc))
    for i, off in branches:
        a = trunk[i]
        line(d, [cam.pt(a), cam.pt(a + np.array(off))], col, max(1.5, 9 * sc))
    if s >= L_BOLT:
        k = smooth(clamp((s - L_BOLT) / 0.4)) * (1 - 0.5 * smooth(prog(s, 40, 60)))
        for j, q in enumerate([trunk[1], trunk[2], trunk[1] + np.array([60, 90, 0])]):
            draw_flame(st, d, cam, q, s, size=2.2 * k, seed=j * 7)


def dust(d, cam, s):
    """wind-blown sand streaks, stronger when the wind takes a flame"""
    gust = 0.3 + max(0.0, 1 - abs(s - L_OUT) / 1.2) + max(0.0, 1 - abs(s - E_FLAMEOUT) / 1.5)
    rng = np.random.default_rng(int(s * 10) % 7)
    n = int(40 * gust)
    for k in range(n):
        x = (rng.uniform(0, W) + s * 900 * (1 + k % 3)) % (W + 200) - 100
        y = rng.uniform(H * 0.45, H)
        ln = rng.uniform(20, 70) * gust
        a = int(rng.uniform(40, 110) * min(1.0, gust))
        line(d, [(x, y), (x - ln, y + ln * 0.08)], (255, 236, 200, a), 1.5)


def draw_boulder(st, d, cam, s):
    c, r = boulder_pos(s)
    if cam.depth(c) < 40:
        return
    x, y = cam.pt(c)
    sc = cam.scale_at(c)
    rr = r * sc
    rot = (boulder_x(s) - BOULDER0) / r
    pts = []
    for k in range(11):
        a = k * 2 * math.pi / 11 + rot
        rad = rr * (0.9 + 0.1 * math.sin(k * 3.7))
        pts.append((x + math.cos(a) * rad, y + math.sin(a) * rad))
    poly(d, pts, lit((196, 140, 100), (0.2, 0.6, -1), s) + (255,))
    for k in range(0, 11, 2):     # facets
        poly(d, [(x, y), pts[k], pts[(k + 1) % 11]], lit((222, 164, 118) if k % 4 else (170, 118, 84), (math.cos(k), 0.6, -1), s) + (255,))
    # dust as it grinds
    if D_PUSH0 + 6.5 <= s < D_PUSH1 + 1.5:
        rng = np.random.default_rng(int(s * 20))
        gx, gy = cam.pt((c[0] - 60, 5, c[2]))
        for k in range(10):
            ph = rng.uniform()
            ell(d, gx + rng.normal(0, 60 * sc), gy - 40 * sc * ph, (10 + 30 * ph) * sc, (8 + 20 * ph) * sc, (226, 196, 150, int(120 * (1 - ph))))


def beacon_fire(st, d, cam, s):
    top = BEACON + np.array([0.0, 175.0, 0.0])
    if cam.depth(top) < 40:
        return
    x, y = cam.pt(top)
    sc = cam.scale_at(top)
    # the brazier bowl
    poly(d, [(x - 70 * sc, y - 10 * sc), (x + 70 * sc, y - 10 * sc), (x + 45 * sc, y + 30 * sc), (x - 45 * sc, y + 30 * sc)], lit((90, 76, 64), (0, 0, -1), s) + (255,))
    if s >= IGNITE:
        u = s - IGNITE
        k = smooth(clamp(u / 0.5))
        glow_at(st, [(x, y - 60 * sc)], min(240.0, 300 * sc + 60), (255, 160, 60), int(170 * k), blur=0.6)
        for j in range(5):
            draw_flame(st, d, cam, top + np.array([(j - 2) * 22.0, 10.0, 0.0]), s, size=2.2 * k * (1 + 0.5 * max(0.0, 1 - u)), seed=j * 5)


def village_lights(st, d, cam, s):
    """after the beacon: every house lights up, house by house"""
    if s < IGNITE + 0.6:
        return
    pts = []
    for i, (x, w, h, z, d_) in enumerate(HOUSES):
        if s < IGNITE + 0.6 + i * 0.12:
            continue
        q = (x + w / 2, h * 0.5, z if z > 0 else z + d_)
        if cam.depth(q) > 50:
            pts.append(cam.pt(q))
    for x, y in pts:
        rrect(d, (x - 5, y - 7, x + 5, y + 7), 2, (255, 210, 120, 255))
    if pts:
        glow_at(st, pts, 40, (255, 180, 90), 150, blur=0.6)


# ---------------------------------------------------------------- cameras
SHOTS = [(0.0, "intro"), (4.0, "pit"), (GO - 0.4, "start"), (E_BOW0, "bow"), (E_BOW1 + 0.2, "dunes"), (L_OUT - 0.6, "luck"),
         (L_RELIT + 1.6, "dunes2"), (J_T - 1.4, "chasm"), (L_SLIP - 0.05, "slip"), (D_BACK + 0.3, "rescue"),
         (L_OUTCARD + 1.2, "canyon"), (T_PUSH0 + 0.5, "push"), (T_TIRED, "tired"), (D_PUSH0 + 0.5, "dpush"),
         (D_PUSH1 - 0.3, "ledge"), (E_RUN + 1.2, "stairs"), (E_POSE, "pose"), (D_STAIRS + 6.0, "dclimb"),
         (D_TOP - 0.5, "top"), (IGNITE - 0.6, "ignite"), (IGNITE + 1.4, "village"), (E_OUTCARD + 1.0, "egoout"),
         (E_OUTCARD + 4.0, "end")]


def shot_at(s):
    cur = SHOTS[0]
    for sh in SHOTS:
        if s >= sh[0]:
            cur = sh
    return cur


def mid(*ws, s):
    ps = [pose_of(w, s)["hip"] for w in ws]
    return np.mean(np.array(ps), 0)


def camera(s):
    t0, kind = shot_at(s)
    u = s - t0
    if kind == "intro":       # from above the village, looking west at the cliff and the dead beacon, coming down
        k = smooth(clamp(u / 4.0))
        return eye_cam((lerp(-1500, -900, k), lerp(1400, 420, k), lerp(-900, -700, k)), (lerp(5000, 150, k), lerp(600, 120, k), 0), 1300, 0.55)
    if kind == "pit":         # the four light their torches at the fire pit, the village behind
        return eye_cam((260, 200, -900), (60, 130, 200), 1300, 0.55)
    if kind == "start":
        c = mid("TALENT", "EGO", "LUCK", "DIS", s=s)
        return eye_cam((c[0] - 250, 260, -1150), (c[0] + 250, 120, 0), 1400, 0.55)
    if kind == "bow":         # EGO bows to the village (the villagers far behind him)
        p = pose_of("EGO", s)["hip"]
        return eye_cam((p[0] + 350, 160, p[2] - 420), (p[0] - 500, 130, p[2] + 250), 1300, 0.55)
    if kind in ("dunes", "dunes2"):    # tracking alongside: who is ahead
        c = mid("TALENT", "DIS", s=s) if kind == "dunes" else mid("DIS", "LUCK", s=s)
        return eye_cam((c[0] - 300, 220, -1300), (c[0] + 200, 120, 60), 1350, 0.55)
    if kind == "luck":        # LUCK: the wind, the lightning, the burning tree
        return eye_cam((1650, 200, -480), (1980, 170, 260), 1400, 0.55)
    if kind == "chasm":       # side on to the chasm: the leaps
        return eye_cam((3740, 380, -1500), (3760, 40, 60), 1250, 0.5)
    if kind == "slip":        # close on the edge
        return eye_cam((3700, 260, -380), (3930, 60, 170), 1450, 0.55)
    if kind == "rescue":
        return eye_cam((3760, 220, -520), (3990, 90, 140), 1350, 0.55)
    if kind == "canyon":      # into the narrow canyon, the boulder ahead
        c = mid("TALENT", "EGO", "DIS", s=s)
        return eye_cam((c[0] - 700, 260, -120), (BOULDER0, 140, 0), 1300, 0.55)
    if kind == "push":
        return eye_cam((BOULDER0 - 520, 230, -280), (BOULDER0 - 60, 150, 0), 1000, 0.55)
    if kind == "dpush":       # him pushing alone, TALENT sitting against the wall, EGO waiting
        return eye_cam((BOULDER0 - 950, 300, 40), (BOULDER0 - 150, 120, -60), 1100, 0.55)
    if kind == "tired":       # TALENT gives up, sits; EGO watches with his arms folded
        return eye_cam((4700, 220, -280), (5100, 120, 0), 1000, 0.55)
    if kind == "ledge":       # the boulder goes over the ledge; EGO runs through first
        return eye_cam((5000, 300, -260), (5500, 60, 200), 1200, 0.55)
    if kind == "stairs":      # EGO races up the cliff
        p = pose_of("EGO", s)["hip"]
        return eye_cam((p[0] - 500, p[1] + 160, -760), (p[0] + 150, p[1] + 60, 0), 1300, 0.55)
    if kind == "pose":        # EGO on top, posing for the village far below - his flame is fading
        p = pose_of("EGO", s)["hip"]
        return eye_cam((p[0] - 420, p[1] + 90, p[2] - 300), (p[0], p[1] + 70, p[2]), 1450, 0.55)
    if kind == "dclimb":      # DISCIPLINE climbs, shielding his flame
        p = pose_of("DIS", s)["hip"]
        return eye_cam((p[0] - 380, p[1] + 120, -520), (p[0] + 100, p[1] + 60, 0), 1300, 0.55)
    if kind == "top":
        return eye_cam((STX1 - 250, TOPH + 260, -620), (BEACON[0] - 80, TOPH + 120, 0), 1250, 0.55)
    if kind == "ignite":      # wide enough to see the stone beacon, him beside it
        return eye_cam((BEACON[0] - 900, TOPH + 200, -700), (BEACON[0] - 60, TOPH + 150, 0), 1250, 0.55)
    if kind == "village":     # the light goes out over the desert, the village lights up
        k = smooth(clamp(u / 2.0))      # over his shoulder, down the whole valley to the village lighting up
        return eye_cam((BEACON[0] + 220, TOPH + 330, -260), (lerp(3200, 0, k), 0, lerp(100, 500, k)), lerp(1100, 1700, k), 0.4)
    if kind == "egoout":      # EGO and his dead flame
        p = pose_of("EGO", s)["hip"]
        return eye_cam((p[0] - 300, p[1] + 80, p[2] - 260), (p[0], p[1] + 60, p[2]), 1450, 0.55)
    # the end: the whole journey from above the beacon, all four in their places
    k = smooth(clamp(u / 3.0))
    return eye_cam((BEACON[0] + 400, TOPH + lerp(600, 1100, k), -900), (lerp(5600, 4200, k), 0, 0), 1200, 0.45)


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    for t in (J_T, J_E, J_D, J_L):
        if t + 0.15 <= s < t + 0.85:
            r = min(r, 0.55)
    if L_SLIP - 0.1 <= s < L_DROP + 0.8:
        r = min(r, 0.45)
    if L_BOLT - 0.1 <= s < L_BOLT + 0.4:
        r = min(r, 0.4)
    if IGNITE - 0.3 <= s < IGNITE + 0.5:
        r = min(r, 0.4)
    if 47.5 <= s < 52.5 or 79.5 <= s < 92.0:   # the long walks between the beats move faster
        r = 1.8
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
OUTS = [("LUCK", L_OUTCARD, "HIS LUCK RAN OUT."), ("TALENT", T_OUTCARD, "HE NEVER HAD TO TRY. SO HE DIDN'T."),
        ("EGO", E_OUTCARD, "HE STOPPED TO BE SEEN.")]


def hud(im, s):
    dd = ImageDraw.Draw(im)
    if s >= GO - 0.5 and s < S_LINE1 - 0.6:     # SUNSET IN mm:ss
        left = max(0.0, 1 - prog(s, *SUN_T)) * 120
        m, sec = int(left // 60), int(left % 60)
        col = (255, 90, 70) if left < 20 else (255, 222, 160)
        a = int(255 * smooth(prog(s, GO - 0.5, GO)))
        PW.spaced(dd, W - 190, 34, "SUNSET IN", font(SEMI, 24), (255, 240, 220, a), 5)
        PW.spaced(dd, W - 190, 64, f"{m}:{sec:02d}", font(BOLD, 64), col + (a,), 3)
        # the four, crossed out as they drop
        for j, who in enumerate(WHO):
            x, y = 70 + j * 120, 70
            out = any(w == who and s >= t for w, t, _ in OUTS)
            c = LOOK[who]["body"]
            dd.ellipse((x - 30, y - 30, x + 30, y + 30), fill=(c if not out else (90, 90, 96)) + (a,), outline=(20, 20, 24, a), width=3)
            PW.spaced(dd, x, y + 38, LOOK[who]["label"][:10], font(SEMI, 18), (255, 255, 255, a), 2)
            if out:
                dd.line((x - 26, y - 26, x + 26, y + 26), fill=(230, 50, 40, a), width=7)
                dd.line((x - 26, y + 26, x + 26, y - 26), fill=(230, 50, 40, a), width=7)
    for who, t0, why in OUTS:      # the elimination banner
        u = s - t0
        if 0 <= u < 3.0:
            al = smooth(clamp(u / 0.25)) * (1 - smooth(prog(u, 2.5, 3.0)))
            y = H - 230
            dd.rectangle((0, y - 20, W, y + 140), fill=(10, 8, 10, int(190 * al)))
            text(im, W / 2, y, f"{LOOK[who]['label']}  -  OUT", 64, col=(255, 90, 70), a=al)
            text(im, W / 2, y + 80, why, 38, col=(246, 240, 226), a=al)
    if s < GO - 0.3:                # the opening titles
        a = smooth(prog(s, 0.6, 1.4)) * (1 - smooth(prog(s, 3.6, 4.0)))
        if a > 0:
            text(im, W / 2, H * 0.18, "THE LAST FLAME", 110, col=(255, 230, 170), a=a)
            text(im, W / 2, H * 0.18 + 130, "LIGHT THE BEACON BEFORE THE SUN SETS.", 40, col=(255, 246, 230), a=a)
        b = smooth(prog(s, 5.6, 6.2)) * (1 - smooth(prog(s, GO - 0.8, GO - 0.3)))
        if b > 0:
            text(im, W / 2, H * 0.14, "WHO ACTUALLY WINS?", 96, col=(255, 236, 190), a=b)
    for j, (ln, col, t0) in enumerate((("TALENT STARTED. LUCK HELPED. EGO SHOWED OFF.", (246, 240, 226), S_LINE1),
                                       ("DISCIPLINE FINISHED.", GOLD, S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.4))
        if al > 0:
            text(im, W / 2, H * 0.2 + j * 100, ln, 62 if j == 0 else 86, col=col, a=al)


INTRO_LINES = [("TALENT", 4.3, "NEVER HAD TO TRY."), ("EGO", 5.2, "LOOK AT ME."), ("LUCK", 6.1, "IT ALWAYS WORKS OUT."),
               ("DIS", 7.0, "AGAIN.")]


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.3 + 0.78 * np.exp(-(((_xx - W / 2) / (W * 0.55)) ** 2 + ((_yy - H * 0.55) / (H * 0.7)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 120) / (H * 0.55), 0, 1)


def frame_story(t):
    s = story(t)
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    draw_sky(st, cam, s)
    d = ImageDraw.Draw(st)
    items = []
    draw_ground(st, cam, s, items)
    for q, col, n in scene():
        dep = cam.depth(np.mean(np.array(q, float), 0))
        if dep > 15:
            items.append((dep, "poly", (q, col, n)))
    for who in WHO:
        p = pose_of(who, s)
        if min(cam.depth(v) for v in p.values()) > 150:
            items.append((cam.depth(p["hip"]), "p", (who, p)))
    for who, at in GROUND_TORCH.items():
        if torch_state(who, s) == "ground":
            items.append((cam.depth(at), "gt", who))
    items.append((cam.depth(boulder_pos(s)[0]) + 60, "boulder", None))
    items.append((cam.depth(TREE), "tree", None))
    items.append((cam.depth(BEACON + np.array([0, 170, 0])), "beacon", None))
    items.append((cam.depth((CH0 + 150, 40, 0)) + 5000, "bridge", None))
    items.sort(key=lambda q: (q[1] != "poly", -q[0]))     # all the rock and sand first, then what moves
    labs = []
    for dep, kind, data in items:
        if dep < 15:
            continue
        if kind == "poly":
            q, col, n = data
            sp = clip_poly(q, cam)
            if len(sp) < 3:
                continue
            if max(x for x, _ in sp) < -50 or min(x for x, _ in sp) > W + 50 or max(y for _, y in sp) < -50 or min(y for _, y in sp) > H + 50:
                continue
            poly(d, sp, fogc(lit(col, n, s), min(dep, 9e4), s) + (255,))
        elif kind == "p":
            who, p = data
            sp, sc = draw_person(st, cam, who, p, s)
            labs.append((sp, sc, who))
        elif kind == "gt":
            draw_torch(st, d, cam, data, None, s)
        elif kind == "boulder":
            draw_boulder(st, d, cam, s)
        elif kind == "tree":
            draw_tree(st, d, cam, s)
        elif kind == "beacon":
            beacon_fire(st, d, cam, s)
        elif kind == "bridge":
            draw_bridge(d, cam, s)
    if s < 20 or s >= IGNITE:
        draw_villagers(st, cam, s)
    if s >= IGNITE + 0.3:          # the beacon's light sweeps the valley
        bt = BEACON + np.array([0.0, 200.0, 0.0])
        if cam.depth(bt) > 40:
            bx_, by_ = cam.pt(bt)
            lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ang = math.pi + 0.35 * math.sin((s - IGNITE) * 0.6)
            for wdt, al in ((0.16, 26), (0.07, 40)):
                ex, ey = bx_ + math.cos(ang - wdt) * 3000, by_ + 900 * math.sin(wdt + 0.25)
                fx, fy = bx_ + math.cos(ang + wdt) * 3000, by_ + 900 * math.sin(0.25 - wdt) + 300
                ld.polygon([(bx_ * K, by_ * K), (ex * K, ey * K), (fx * K, fy * K)], fill=(255, 200, 120, al))
            st.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10 * K)))
    if s < GO:                      # the fire pit
        draw_flame(st, d, cam, PIT + np.array([0, 20, 0]), s, size=3.0, seed=11)
    f = luck_torch_fall(s)
    if f is not None and cam.depth(f) > 30:
        draw_flame(st, d, cam, f, s, size=0.9, seed=4)
    lightning(st, d, cam, s)
    village_lights(st, d, cam, s)
    dust(d, cam, s)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if L_BOLT <= s < L_BOLT + 0.2:      # the lightning flash
        a = a * 0.6 + 255 * 0.4 * (1 - (s - L_BOLT) / 0.2)
    if s >= S_LINE1 - 0.5:
        k = smooth(prog(s, S_LINE1 - 0.5, S_LINE1 + 0.2))
        a = a * (1 - k * 0.65 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.5, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    show_all = GO <= s < GO + 4 or 4.0 <= s < GO
    for sp, sc, who in labs:
        intro = [ln for w, t0, ln in INTRO_LINES if w == who and t0 <= s < GO]
        if intro or show_all or (who == "EGO" and E_BOW0 <= s < E_BOW1) or (who == "LUCK" and L_OUT <= s < L_RELIT + 1):
            label(dd, sp, sc, who)
        if intro:
            hx, hy = sp["head"]
            PW.spaced(dd, hx, hy + 60 * sc + 120, '"' + intro[0] + '"', font(SEMI, 26), (255, 246, 226, 235), 2)
    hud(im, s)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "The Escalation.mp3"
HIT = 60.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, max(0.0, HIT - video_of(IGNITE)), DUR), 0.0, 1.0, fin=0.5, fout=2.0)
    tt = np.arange(n) / SR
    wind = noise(DUR, 3, lo=120, hi=1600)[:n]
    wind = np.pad(wind, (0, n - len(wind)))
    lvl = 0.05 + 0.12 * np.exp(-((tt - video_of(L_OUT)) / 0.8) ** 2) + 0.12 * np.exp(-((tt - video_of(E_FLAMEOUT)) / 1.0) ** 2)
    out += (wind * lvl)[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    burst(video_of(L_BOLT), 1.6, 30, 3000, 1.0, 5)                    # thunder
    mix_in(out, tone(38, 2.0, (1, 2), a=0.01, d=1.8), video_of(L_BOLT), 0.8, 0.0)
    burst(video_of(L_SLIP + 0.1), 0.4, 300, 3000, 0.7, 6)             # the plank cracks
    for t in (J_T, J_E, J_D, J_L):
        burst(video_of(t + 0.85), 0.15, 60, 800, 0.6, 7)              # landings
    burst(video_of(D_PUSH0 + 6.5), video_of(D_PUSH1) - video_of(D_PUSH0 + 6.5), 30, 400, 0.5, 8)   # the grinding rock
    burst(video_of(D_PUSH1 + 0.8), 1.5, 25, 900, 1.0, 9)              # over the ledge
    burst(video_of(IGNITE), 1.4, 100, 5000, 0.9, 10)                  # WHOOMPH
    mix_in(out, tone(45, 2.0, (1, 2), a=0.02, d=1.8), video_of(IGNITE), 0.7, 0.0)
    out *= np.clip((DUR - tt) / 1.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "flame"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [1.5, 5.0, GO + 1.0, E_BOW0 + 1.0, 15.0, L_OUT + 0.3, L_BOLT + 0.1, L_RELIT, J_T + 0.5, J_L + 0.5,
              L_DROP + 0.4, D_PULL + 1.2, L_OUTCARD + 0.8, T_PUSH0 + 2.0, T_SIT + 1.0, D_PUSH0 + 9.0, D_PUSH1 + 0.9,
              E_TOP - 4.0, E_POSE + 4.0, E_FLAMEOUT + 1.0, D_TOP + 2.0, IGNITE + 0.4, IGNITE + 2.0, E_OUTCARD + 1.5, S_END - 0.6]
        ts = [float(a) for a in sys.argv[2:]] or [video_of(x) for x in ss]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "flame", "stills.png")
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
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p"]
    cmd += ([] if silent else ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest"])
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
