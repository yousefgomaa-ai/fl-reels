#!/usr/bin/env python3
"""EGO vs DISCIPLINE: WHO SCORES? A 1v1 street-football duel, first to 3, on a floodlit night pitch packed with a
huge stick crowd (phones up, the whole stand laughs, cheers, stands up for the fight).

EGO skins him and scores, backflips for the crowd, shoves him to the floor and scores again - the WHOLE crowd laughs.
They square up, EGO shoves again, the referee and a steward drag them apart. DISCIPLINE answers on the pitch: a
nutmeg (EGO falls - now they laugh at EGO), a goal, another, and while EGO dances for the crowd he takes the ball and
puts it in the top corner. EGO PLAYS FOR THE CROWD. / DISCIPLINE PLAYS FOR THE GOAL.

Real capture for every move: run 09_01, kick with run-up 11_01, kick 10_01, sidestep 06_08, trip 104_13 + 90_16,
knocked back 90_18, get up 140_01, shove 81_06, arguing 80_48, pull apart 18_03/19_03 + 18_05/19_05 (two-person
captures, root motion kept), backflip 87_03, show-off dance 93_03, joy 79_69, sad 79_71, idle 79_73,
crowd: idle 79_73, cheer 79_69, laugh 79_70 / 14_18 / 13_14.

    python3 stick/football.py --stills [t ...]   -> stick/football/stills.png
    python3 stick/football.py stick/football.mp4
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
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S, GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from mocap import SEG  # noqa
from tryagain2 import clip  # noqa

FPS, SR = 30, 44100
SPEED = 1.32
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

RUN, RUN_A, RUN_P, STRIDE = "009/09_01", 0.30, 0.742, 430.0
KICK_RUN, KICK = "011/11_01", "010/10_01"     # strike at 3.4 / 5.0
SIDE, TRIP, DIVE, KOF, GETUP = "006/06_08", "104/104_13", "090/90_16", "090/90_18", "140/140_01"
SHOVE, ARGUE, FLIP, DANCE = "081/81_06", "080/80_48", "087/87_03", "093/93_03"
JOY, SAD, IDLE, WALK = "079/79_69", "079/79_71", "079/79_73", "007/07_01"
WHEEL = "049/49_06"                            # cartwheel (1.2 - 3.4)
PULL_A, PULL_B, ELB_A, ELB_B = "018/18_03", "019/19_03", "018/18_05", "019/19_05"

# ---------------------------------------------------------------- the pitch (y up, x toward the goal, z across)
GX = 2600.0                       # the goal line
GW, GH, GD = 900.0, 300.0, 230.0  # goal width, height, depth
PX0, PZ = -1500.0, 1450.0         # pitch: x from PX0 to GX (+ a little), z in [-PZ, PZ]
BR = 15.0                         # ball radius

# ---------------------------------------------------------------- the story (story seconds)
O_SHOVE1, O_SHOVE2, O_SEP, O_END = 0.6, 1.2, 1.75, 3.9     # the opening: face to face, shoves, pulled apart
M = O_END                                     # kick-off
A_FEINT, A_SHOT = M + 1.05, M + 2.9           # EGO skins him, scores
A_GOAL = A_SHOT + 0.42
B_FLIP = M + 3.9                              # the backflip for the crowd
C_GO, C_SHOVE = M + 5.3, M + 6.45             # DISCIPLINE dribbles, EGO shoves him down
C_SHOT = M + 7.55
C_GOAL = C_SHOT + 0.3
WHEEL_T = C_GOAL + 0.3                        # the cartwheel
LAUGH1 = (C_SHOVE + 0.15, C_GOAL + 0.4)
D_UP = C_GOAL + 0.1
E_GO = C_GOAL + 1.7
E_NUT, E_SHOT = E_GO + 1.15, E_GO + 3.05      # DISCIPLINE: nutmeg, goal
E_GOAL = E_SHOT + 0.42
LAUGH2 = (E_NUT + 0.55, E_NUT + 2.4)
F_SHOT = E_SHOT + 1.5                         # quick second goal
F_GOAL = F_SHOT + 0.33
G_GO = F_SHOT + 0.8                           # EGO dances, DISCIPLINE takes it, top corner
G_STEAL, G_SHOT = G_GO + 1.3, G_GO + 2.8
G_GOAL = G_SHOT + 0.55
BT0, BT1 = G_SHOT - 0.03, G_SHOT + 0.005      # bullet time: the strike frozen, the camera flies round him
S_LINE1, S_LINE2 = G_GOAL + 1.1, G_GOAL + 1.75
S_END = G_GOAL + 3.3
GOALS = [(A_GOAL, "EGO"), (C_GOAL, "EGO"), (E_GOAL, "DIS"), (F_GOAL, "DIS"), (G_GOAL, "DIS")]


def score(s):
    e = sum(1 for t, w in GOALS if s >= t and w == "EGO")
    d = sum(1 for t, w in GOALS if s >= t and w == "DIS")
    return d, e


# ---------------------------------------------------------------- posing
def widen(p, heading=0.0):
    lat = np.array([-math.sin(heading), 0.0, math.cos(heading)])
    p = dict(p)
    for l, r, w in (("kl", "kr", 30.0), ("fl", "fr", 36.0), ("el", "er", 40.0), ("hl", "hr", 34.0)):
        dd = float(np.dot(p[l] - p[r], lat))
        if abs(dd) < w * S:
            sg = 1.0 if dd >= 0 else -1.0
            add = (w * S - abs(dd)) / 2
            p[l] = p[l] + lat * sg * add
            p[r] = p[r] - lat * sg * add
    return p


def root_off(name, t, t_ref, heading, scale=S, ax=None):
    """the capture's own root travel since t_ref, in our world (forward along the clip's axis)"""
    c = clip(name)
    a0, a1 = c.ax if ax is None else ax
    i = c.frame(t)
    j = c.frame(t_ref)

    def hipat(f):
        n = int(f)
        k = f - n
        return c.J["hip"][n] * (1 - k) + c.J["hip"][n + 1] * k
    v = hipat(i) - hipat(j)
    fwd = v[0] * a0 + v[2] * a1
    lat = -v[0] * a1 + v[2] * a0
    k = c.px * scale
    ch, sh = math.cos(heading), math.sin(heading)
    return np.array([(fwd * ch - lat * sh) * k, 0.0, (fwd * sh + lat * ch) * k])


def P3(name, t, pos, heading=0.0, scale=S, root_ref=None):
    p = widen(pose3(name, t, pos, heading, scale), heading)
    if root_ref is not None:
        off = root_off(name, t, root_ref, heading, scale)
        p = {j: v + off for j, v in p.items()}
    return p


def floor_it(p, margin=8.0):
    g = min(v[1] for v in p.values())
    if g < margin:
        return {j: v + np.array([0.0, margin - g, 0.0]) for j, v in p.items()}
    return p


def b3(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return blend3(a, b, k)


def heading_of(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


# plans: ("run", t0, t1, (x0, z0), (x1, z1))  - real run, legs locked to the distance covered
#        ("clip", t0, t1, name, c0, c1, (x, z), heading, root_ref or None, (x1, z1) or None)
EGO_START = (850.0, -180.0)
DX0, EX0, FZ = 1430.0, 1570.0, 40.0           # the face-off
BOX = "013/13_17"                              # the cross (hits at 17.4): a hard shove to the chest
D_START = (1650.0, 60.0)
_KR = 1.6      # 11_01 run-up starts here (strike 3.4)


def kick_spot(name, c_strike, pos, heading, root_ref, foot="fr"):
    """where the kicking foot is at the strike (the ball has to be there)"""
    return P3(name, c_strike, pos, heading, S, root_ref)[foot]


PLANS = {
    "EGO": [
        ("clip", 0.0, O_SHOVE1 - 0.45, ARGUE, 5.4, 5.9, (EX0, FZ), math.pi, None, None),            # "come on then"
        ("clip", O_SHOVE1 - 0.45, O_SHOVE2 - 0.05, BOX, 16.95, 17.4 + (O_SHOVE2 - 0.05 - O_SHOVE1), (EX0, FZ), math.pi, None, (EX0 - 15, FZ)),   # shoves
        ("clip", O_SHOVE2 - 0.05, O_SEP, KOF, 0.7, 0.88, (EX0, FZ), math.pi, None, (EX0 + 40, FZ)),       # shoved back
        ("pair", O_SEP, O_END, ELB_B, 1.7, 3.6, (EX0 + 40, FZ), 0.0),                                    # dragged off
        ("run", M, A_FEINT, EGO_START, (1420.0, -60.0)),
        ("clip", A_FEINT, A_FEINT + 0.55, SIDE, 1.2, 2.0, (1420.0, -60.0), 0.0, 1.2, None),     # the feint
        ("run", A_FEINT + 0.55, A_SHOT - 0.95, (1500.0, 120.0), (1700.0, 150.0)),
        ("clip", A_SHOT - 0.95, A_GOAL + 0.25, KICK_RUN, 2.45, 2.45 + (A_GOAL + 0.25 - A_SHOT + 0.95), (1880.0, 140.0), 0.0, 2.45, None),
        ("clip", A_GOAL + 0.25, B_FLIP, JOY, 0.9, 1.4, (2250.0, 700.0), -math.pi / 2, None, None),
        ("clip", B_FLIP, B_FLIP + 1.3, FLIP, 0.75, 2.05, (2250.0, 700.0), -math.pi / 2, 0.75, None),
        ("clip", B_FLIP + 1.3, C_GO, ARGUE, 3.5, 4.0, (2250.0, 760.0), -math.pi / 2 - 0.3, None, None),
        ("run", C_GO, C_SHOVE - 0.5, (1950.0, 560.0), (1560.0, 170.0)),
        ("clip", C_SHOVE - 0.5, C_SHOT - 0.6, SHOVE, 0.5, 1.6, (1560.0, 170.0), math.pi + 0.35, None, None),
        ("clip", C_SHOT - 0.6, C_SHOT + 0.5, KICK, 4.4, 5.5, (2050.0, 80.0), 0.0, 4.4, None),
        ("clip", C_SHOT + 0.5, WHEEL_T, JOY, 0.9, 1.3, (2150.0, 80.0), -math.pi / 2, None, None),
        ("clip", WHEEL_T, WHEEL_T + 1.35, WHEEL, 1.2, 3.4, (2150.0, 80.0), -math.pi / 2, 1.2, None),   # cartwheel
        ("clip", WHEEL_T + 1.35, E_GO, ARGUE, 4.0, 4.6, (2150.0, 80.0), -math.pi / 2, None, None),
        ("clip", E_GO, E_NUT + 0.3, IDLE, 1.0, 2.2, (1700.0, -40.0), math.pi, None, None),      # legs apart: defend
        ("clip", E_NUT + 0.3, E_NUT + 0.85, TRIP, 0.62, 1.18, (1700.0, -40.0), 0.2, None, None),
        ("clip", E_NUT + 0.85, E_NUT + 1.5, DIVE, 3.3, 3.95, (1730.0, -30.0), math.pi + 0.2, None, None),
        ("clip", E_NUT + 1.5, F_SHOT - 0.4, GETUP, 1.7, 4.6, (1760.0, -20.0), 0.2, None, None),
        ("clip", F_SHOT - 0.4, G_GO, IDLE, 2.0, 3.0, (1900.0, -300.0), 0.4, None, None),
        ("clip", G_GO, G_STEAL + 0.4, DANCE, 0.5, 3.0, (1200.0, 300.0), -math.pi / 2, None, None),   # for the crowd
        ("clip", G_STEAL + 0.4, G_GOAL + 0.2, IDLE, 1.0, 2.5, (1200.0, 300.0), 0.0, None, None),
        ("clip", G_GOAL + 0.2, 99.0, SAD, 1.0, 4.0, (1260.0, 300.0), 0.0, None, None),
    ],
    "DIS": [
        ("clip", 0.0, O_SHOVE1 - 0.05, IDLE, 2.0, 2.6, (DX0, FZ), 0.0, None, None),                     # stares him down
        ("clip", O_SHOVE1 - 0.05, O_SHOVE2 - 0.45, KOF, 0.7, 0.88, (DX0, FZ), 0.0, None, (DX0 - 25, FZ)),
        ("clip", O_SHOVE2 - 0.45, O_SEP, BOX, 16.95, 17.4 + (O_SEP - O_SHOVE2), (DX0 - 25, FZ), 0.0, None, (DX0 - 10, FZ)),  # shoves back
        ("pair", O_SEP, O_END, PULL_B, 1.4, 3.3, (DX0 - 25, FZ), math.pi),                             # held back
        ("clip", M, A_FEINT, SIDE, 0.4, 1.0, D_START, math.pi, None, (1550.0, -60.0)),
        ("clip", A_FEINT + 0.05, A_FEINT + 0.75, TRIP, 0.62, 1.0, (1550.0, -60.0), math.pi - 0.9, None, None),   # sold
        ("run", A_FEINT + 0.75, A_SHOT + 0.3, (1520.0, -140.0), (1800.0, 480.0)),
        ("clip", A_SHOT + 0.3, C_GO, IDLE, 1.5, 3.5, (1800.0, 480.0), 0.3, None, None),
        ("run", C_GO, C_SHOVE, (700.0, 0.0), (1480.0, 120.0)),
        ("clip", C_SHOVE, C_SHOVE + 0.8, KOF, 0.7, 1.45, (1480.0, 120.0), 0.35, None, None),     # shoved down
        ("clip", C_SHOVE + 0.8, D_UP, KOF, 1.45, 1.45, (1480.0, 120.0), 0.35, None, None),
        ("clip", D_UP, E_GO, GETUP, 2.0, 4.6, (1380.0, 120.0), 0.0, None, None),
        ("run", E_GO, E_NUT, (850.0, -40.0), (1500.0, -40.0)),
        ("run", E_NUT, E_SHOT - 0.95, (1500.0, -40.0), (1720.0, 300.0), (1930.0, -20.0)),        # around him
        ("clip", E_SHOT - 0.95, E_SHOT + 0.6, KICK_RUN, 2.45, 3.95, (1930.0, -20.0), 0.0, 2.45, None),
        ("clip", E_SHOT + 0.6, F_SHOT - 0.7, JOY, 0.9, 1.5, (2050.0, 0.0), 0.0, None, None),
        ("clip", F_SHOT - 0.7, F_SHOT + 0.5, KICK, 4.3, 5.5, (2120.0, 260.0), -0.12, 4.3, None),
        ("clip", F_SHOT + 0.5, G_GO, IDLE, 1.0, 2.0, (2150.0, 260.0), math.pi, None, None),
        ("run", G_GO, G_STEAL, (1700.0, -250.0), (1180.0, 220.0)),                               # creeps up...
        ("run", G_STEAL, G_SHOT - 0.5, (1180.0, 220.0), (1800.0, 40.0)),                         # ...and is gone
        ("clip", G_SHOT - 0.5, G_SHOT + 0.5, KICK, 4.5, 5.5, (1800.0, 40.0), 0.08, 4.5, None),
        ("clip", G_SHOT + 0.5, 99.0, JOY, 0.9, 2.5, (1880.0, 60.0), -math.pi / 2 + 0.4, None, None),
    ],
    "REF": [   # the referee drags EGO away; a steward holds DISCIPLINE
        ("clip", 0.0, O_SHOVE1 - 0.3, IDLE, 1.0, 1.0, (1900.0, 900.0), -math.pi / 2, None, None),
        ("run", O_SHOVE1 - 0.3, O_SEP, (1900.0, 900.0), (1720.0, 60.0)),
        ("pair", O_SEP, O_END, ELB_A, 1.7, 3.6, (EX0 + 40, FZ), 0.0),
    ],
    "STW": [
        ("clip", 0.0, O_SHOVE1 - 0.3, IDLE, 1.0, 1.0, (1100.0, 900.0), -math.pi / 2, None, None),
        ("run", O_SHOVE1 - 0.3, O_SEP, (1100.0, 900.0), (1300.0, 60.0)),
        ("pair", O_SEP, O_END, PULL_A, 1.4, 3.3, (DX0 - 25, FZ), math.pi),
    ],
}
# the others who pour onto the pitch to pull them apart (arms out: "calm down!")
_XTRA = [((900.0, 1150.0), (1330.0, -120.0)), ((2100.0, 1150.0), (1700.0, -140.0)), ((1200.0, 1200.0), (1250.0, 230.0)),
         ((1800.0, 1200.0), (1760.0, 250.0)), ((1500.0, 1250.0), (1500.0, 260.0)), ((700.0, 1000.0), (1180.0, 60.0))]
for _k, (_a, _b) in enumerate(_XTRA):
    _hd = math.atan2(FZ - _b[1], (DX0 + EX0) / 2 - _b[0])
    _t0 = O_SHOVE1 - 0.2 + 0.08 * _k
    PLANS["X%d" % _k] = [
        ("clip", 0.0, _t0, IDLE, 1.0 + _k * 0.3, 1.0 + _k * 0.3, _a, -math.pi / 2, None, None),
        ("run", _t0, O_SEP + 0.25 + 0.05 * _k, _a, _b),
        ("clip", O_SEP + 0.25 + 0.05 * _k, 99.0, ARGUE, 3.4 + _k * 0.55, 5.6 + _k * 0.55, _b, _hd, None, None),
    ]
PAIRS = {ELB_B: ELB_A, ELB_A: ELB_A, PULL_B: PULL_A, PULL_A: PULL_A}   # the pair shares A's axis


def _path(sg):
    """run segments: list of points (2 or 3, a curve through the middle one)"""
    return [np.array(q, float) for q in sg[3:]]


def _path_at(pts, u):
    if len(pts) == 2:
        return pts[0] + (pts[1] - pts[0]) * u, pts[1] - pts[0]
    a, m, b = pts      # quadratic bezier
    p = (1 - u) ** 2 * a + 2 * (1 - u) * u * m + u * u * b
    d = 2 * (1 - u) * (m - a) + 2 * u * (b - m)
    return p, d


def _path_len(pts):
    return sum(np.linalg.norm(_path_at(pts, (i + 1) / 20)[0] - _path_at(pts, i / 20)[0]) for i in range(20))


_GRAB = {}


def grab_shift(name, c0, c1, pos, heading):
    """move the puller so his grabbing hand is on the other one's arm at the start (the captures stand a bit apart)"""
    key = (name, c0, pos, heading)
    if key not in _GRAB:
        ref = PAIRS[name]
        b_name = [k for k, v in PAIRS.items() if v == ref and k != ref][0]
        a = _pair_raw(ref, c0, c1, 0.0, pos, heading)
        b = _pair_raw(b_name, c0, c1, 0.0, pos, heading)
        best = None
        for hk in ("hl", "hr"):
            for bk in ("el", "er", "hl", "hr", "neck"):
                dv = b[bk] - a[hk]
                dv[1] = 0.0
                if best is None or np.linalg.norm(dv) < np.linalg.norm(best):
                    best = dv
        _GRAB[key] = best * 0.92
    return _GRAB[key]


def pair_pose(name, c0, c1, u, pos, heading):
    p = _pair_raw(name, c0, c1, u, pos, heading)
    if PAIRS[name] == name:       # the puller
        off = grab_shift(name, c0, c1, pos, heading)
        p = {j: v + off for j, v in p.items()}
    return p


def _pair_raw(name, c0, c1, u, pos, heading):
    """two-person capture: root motion kept, both people in the pull frame (forward = the capture's +z),
    anchored on the person being pulled (B), who stands at pos at c0"""
    ref = PAIRS[name]
    ct = lerp(c0, c1, u)
    c = clip(name)
    b = clip([k for k, v in PAIRS.items() if v == ref and k != ref][0])
    b0 = b.J["hip"][int(b.frame(c0))]
    v = c.J["hip"][int(c.frame(ct))] - b0
    k = c.px * S
    fwd, lat = v[2] * k, -v[0] * k
    ch, sh = math.cos(heading), math.sin(heading)
    hip = (pos[0] + fwd * ch - lat * sh, pos[1] + fwd * sh + lat * ch)
    rot = math.atan2(c.ax[1], c.ax[0]) - math.pi / 2     # pose3 turns by the clip's own axis: undo it
    hd = heading + rot
    return widen(pose3(name, ct, hip, hd, S), hd)


def raw_pose(who, sg, s):
    kind, t0, t1 = sg[0], sg[1], sg[2]
    u = clamp((s - t0) / max(1e-6, t1 - t0))
    if kind == "run":
        pts = _path(sg)
        L = _path_len(pts)
        p, d = _path_at(pts, u)
        hd = math.atan2(d[1], d[0])
        ph = ((u * L + (hash(who) % 7) * 40) / STRIDE) % 1.0
        return P3(RUN, RUN_A + ph * RUN_P, (p[0], p[1]), hd)
    if kind == "pair":
        _, _, _, nm, c0, c1, pos, hd = sg
        return floor_it(pair_pose(nm, c0, c1, u, pos, hd), 4.0)
    _, _, _, nm, c0, c1, pos, hd, rref, pos1 = sg
    if pos1 is not None:
        pos = (lerp(pos[0], pos1[0], u), lerp(pos[1], pos1[1], u))
    p = P3(nm, lerp(c0, c1, u), pos, hd, S, rref)
    if who == "EGO" and nm == IDLE and abs(t0 - E_GO) < 1e-6:      # a wide defending stance: the nutmeg goes through
        lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
        hip = p["hip"]
        for j, w in (("kl", 34.0), ("fl", 58.0), ("kr", -34.0), ("fr", -58.0)):
            cur = float(np.dot(p[j] - hip, lat))
            p[j] = p[j] + lat * (w - cur)
        for j in ("kl", "kr"):
            p[j] = p[j] - np.array([0.0, 8.0, 0.0])
        p = {j: v - np.array([0.0, 10.0, 0.0]) if j not in ("fl", "fr") else v for j, v in p.items()}
    if nm in (DIVE, KOF, GETUP, TRIP, WHEEL, FLIP):
        p = floor_it(p, 6.0)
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
    if i > 0 and s < pl[i][1] + 0.14:        # crossfade from the previous move
        q = raw_pose(who, pl[i - 1], pl[i][1] - 1e-4)
        p = b3(q, p, smooth((s - pl[i][1]) / 0.14))
    return p


# ---------------------------------------------------------------- the ball
def _seg_by(who, nm, t):
    return [sg for sg in PLANS[who] if sg[0] == "clip" and sg[3] == nm and sg[1] <= t < sg[2] + 1e-3][0]


def strike_at(who, t_hit):
    """the kicking foot's position at the strike"""
    p = pose_of(who, t_hit)
    return p["fr"] + np.array([0.0, BR - p["fr"][1] + 2, 0.0])


def dribble(who, s, lead=46.0):
    """the ball at the feet of a runner: each touch pushes it ahead, he catches up"""
    pl = PLANS[who]
    sg = pl[seg_i(who, s)]
    p = pose_of(who, s)
    if sg[0] == "run":
        pts = _path(sg)
        u = clamp((s - sg[1]) / (sg[2] - sg[1]))
        L = _path_len(pts)
        _, d = _path_at(pts, u)
        d = d / (np.linalg.norm(d) + 1e-9)
        ph = ((u * L) / STRIDE) % 1.0
        ahead = lead + 42 * math.sin(math.pi * ph)
        return np.array([p["hip"][0] + d[0] * ahead, BR, p["hip"][2] + d[1] * ahead])
    hd = sg[7] if sg[0] == "clip" else 0.0
    return np.array([p["hip"][0] + math.cos(hd) * lead, BR, p["hip"][2] + math.sin(hd) * lead])


GOAL_MID = np.array([GX + 40, 0.0, 0.0])
NETS = {A_GOAL: np.array([GX + 6, 150.0, 300.0]), C_GOAL: np.array([GX + 6, 60.0, -180.0]),
        E_GOAL: np.array([GX + 6, 120.0, -340.0]), F_GOAL: np.array([GX + 6, 220.0, 120.0]),
        G_GOAL: np.array([GX + 6, GH - 30.0, 400.0])}


def _fly(p0, p1, u, h, curve=0.0):
    p = p0 + (p1 - p0) * u
    p[1] += h * 4 * u * (1 - u)
    p[2] += curve * 4 * u * (1 - u)
    return p


def _in_net(at, s, t):
    """after the net: the ball drops and rolls back a little"""
    v = s - t
    p = at.copy()
    p[0] = at[0] + GD * 0.6 * (1 - math.exp(-v * 6))
    p[1] = max(BR, at[1] - 600 * v * v)
    return p


def ball(s):
    if s < M:      # on the spot between them while they fight
        return np.array([(DX0 + EX0) / 2 + 10, BR, FZ + 160])
    # A: EGO dribbles, feints, shoots
    if s < A_FEINT:
        return dribble("EGO", s)
    if s < A_SHOT - 0.95:
        a = dribble("EGO", A_FEINT - 1e-3)
        b = dribble("EGO", A_FEINT + 0.56)
        if s < A_FEINT + 0.55:
            return a + (b - a) * smooth(prog(s, A_FEINT, A_FEINT + 0.55))
        return dribble("EGO", s)
    hit = strike_at("EGO", A_SHOT)
    if s < A_SHOT:
        a = dribble("EGO", A_SHOT - 0.951)
        return a + (hit - a) * smooth(prog(s, A_SHOT - 0.95, A_SHOT - 0.25))
    if s < A_GOAL:
        return _fly(hit, NETS[A_GOAL], (s - A_SHOT) / (A_GOAL - A_SHOT), 60)
    if s < C_GO:
        return _in_net(NETS[A_GOAL], s, A_GOAL)
    # C: DISCIPLINE dribbles, shoved, EGO scores
    if s < C_SHOVE:
        return dribble("DIS", s)
    hit2 = strike_at("EGO", C_SHOT)
    if s < C_SHOT:
        a = dribble("DIS", C_SHOVE - 1e-3)
        return a + (hit2 - a) * smooth(prog(s, C_SHOVE, C_SHOT - 0.2))
    if s < C_GOAL:
        return _fly(hit2, NETS[C_GOAL], (s - C_SHOT) / (C_GOAL - C_SHOT), 20)
    if s < E_GO:
        return _in_net(NETS[C_GOAL], s, C_GOAL)
    # E: the nutmeg and the goal
    nut_through = np.array([1960.0, BR, -40.0])
    if s < E_NUT:
        return dribble("DIS", s)
    hit3 = strike_at("DIS", E_SHOT)
    if s < E_NUT + 0.6:
        a = dribble("DIS", E_NUT - 1e-3)
        return a + (nut_through - a) * smooth(prog(s, E_NUT, E_NUT + 0.6) ** 0.8)
    if s < E_SHOT:
        return nut_through + (hit3 - nut_through) * smooth(prog(s, E_NUT + 0.6, E_SHOT - 0.2))
    if s < E_GOAL:
        return _fly(hit3, NETS[E_GOAL], (s - E_SHOT) / (E_GOAL - E_SHOT), 40, -60)
    if s < F_SHOT - 0.6:
        return _in_net(NETS[E_GOAL], s, E_GOAL)
    hit4 = strike_at("DIS", F_SHOT)
    if s < F_SHOT:
        a = np.array([1700.0, BR, 500.0])     # a cross comes in
        return _fly(a, hit4, prog(s, F_SHOT - 0.6, F_SHOT), 160)
    if s < F_GOAL:
        return _fly(hit4, NETS[F_GOAL], (s - F_SHOT) / (F_GOAL - F_SHOT), 30)
    if s < G_GO:
        return _in_net(NETS[F_GOAL], s, F_GOAL)
    # G: EGO dances with it, DISCIPLINE takes it, top corner
    if s < G_STEAL:
        p = pose_of("EGO", s)
        return np.array([p["hip"][0] + 30, BR, p["hip"][2] - 60])
    hit5 = strike_at("DIS", G_SHOT)
    if s < G_SHOT - 0.5:
        return dribble("DIS", s, 40)
    if s < G_SHOT:
        a = dribble("DIS", G_SHOT - 0.501, 40)
        return a + (hit5 - a) * smooth(prog(s, G_SHOT - 0.5, G_SHOT - 0.15))
    if s < G_GOAL:
        return _fly(hit5, NETS[G_GOAL], (s - G_SHOT) / (G_GOAL - G_SHOT), 120, -260)
    return _in_net(NETS[G_GOAL], s, G_GOAL)


# ---------------------------------------------------------------- 3D drawing helpers
def clip_poly(pts, cam, near=8.0):
    ds = [cam.depth(p) for p in pts]
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        da, db = ds[i], ds[(i + 1) % n]
        if da >= near:
            out.append(a)
        if (da >= near) != (db >= near):
            k = (near - da) / (db - da)
            out.append(np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * k)
    return [cam.pt(p) for p in out]


def seg3(d, cam, a, b, col, w):
    """a 3D line, clipped at the near plane, width w at 1 unit -> scaled by depth"""
    da, db = cam.depth(a), cam.depth(b)
    if da < 8 and db < 8:
        return
    a, b = np.asarray(a, float), np.asarray(b, float)
    if da < 8:
        a = a + (b - a) * (8 - da) / (db - da)
    if db < 8:
        b = b + (a - b) * (8 - db) / (da - db)
    sw = max(0.8, w * cam.scale_at((a + b) / 2))
    line(d, [cam.pt(a), cam.pt(b)], col, sw)


def glow_at(st, pts, r, col, al=200, blur=0.6):
    if r < 1 or al <= 0:
        return
    pad = r * (1 + blur * 2.2)
    x0 = max(0, int((min(p[0] for p in pts) - pad) * K))
    y0 = max(0, int((min(p[1] for p in pts) - pad) * K))
    x1 = min(st.size[0], int((max(p[0] for p in pts) + pad) * K))
    y1 = min(st.size[1], int((max(p[1] for p in pts) + pad) * K))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    q = 4
    g = Image.new("RGBA", ((x1 - x0) // q + 1, (y1 - y0) // q + 1), col + (0,))
    gd = ImageDraw.Draw(g)
    for x, y in pts:
        gd.ellipse(((x * K - x0 - r * K) / q, (y * K - y0 - r * K) / q, (x * K - x0 + r * K) / q, (y * K - y0 + r * K) / q), col + (int(al),))
    g = g.filter(ImageFilter.GaussianBlur(max(0.5, r * blur * K / q))).resize((x1 - x0, y1 - y0), Image.BILINEAR)
    st.alpha_composite(g, (x0, y0))


def proj(cam, X):
    """vectorised projection: X (..., 3) -> screen (..., 2), depth (...)"""
    d = X - cam.C
    zc = d @ cam.fw
    zz = np.maximum(zc, 1.0)
    sx = cam.W / 2 - cam.f * (d @ cam.r) / zz
    sy = cam.H * cam.cy - cam.f * (d @ cam.u) / zz
    return np.stack([sx, sy], -1), zc


# ---------------------------------------------------------------- the stadium
FAR_Z = PZ + 260.0          # the far stand starts here (rows climb away, +z)
END_X = GX + 470.0          # the stand behind the goal (rows climb away, +x)
ROWS = 15
ROW_D, ROW_H = 78.0, 66.0
SEAT = 50.0


def stand_faces():
    """the concrete steps of both stands (front faces + treads) and the wall in front"""
    out = []
    for r in range(ROWS + 1):
        y = 40 + r * ROW_H
        z = FAR_Z + r * ROW_D
        out.append(([(PX0 - 700, y, z), (END_X + 300, y, z), (END_X + 300, y, z + ROW_D), (PX0 - 700, y, z + ROW_D)], (30, 33, 44)))
        out.append(([(PX0 - 700, y - ROW_H, z), (END_X + 300, y - ROW_H, z), (END_X + 300, y, z), (PX0 - 700, y, z)], (22, 24, 33)))
        x = END_X + r * ROW_D
        out.append(([(x, y, -FAR_Z - 300), (x, y, FAR_Z), (x + ROW_D, y, FAR_Z), (x + ROW_D, y, -FAR_Z - 300)], (30, 33, 44)))
        out.append(([(x, y - ROW_H, -FAR_Z - 300), (x, y - ROW_H, FAR_Z), (x, y, FAR_Z), (x, y, -FAR_Z - 300)], (22, 24, 33)))
    return out


_CROWD = None
CROWD_CLIPS = {"idle": [(IDLE, 1.0, 5.0)], "cheer": [(JOY, 0.9, 2.5), ("079/79_69", 1.2, 2.4)],
               "laugh": [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)]}
NPH = 24


def _lib():
    """pre-posed crowd poses (local, facing the pitch), per mode, per clip, NPH phases"""
    lib = {}
    keys = ("hip", "neck", "head", "el", "hl", "er", "hr", "kl", "fl", "kr", "fr")
    for mode, cl in CROWD_CLIPS.items():
        lib[mode] = []
        for nm, a, b in cl:
            arr = np.zeros((2, NPH, len(keys), 3))
            for side, hd in ((0, -math.pi / 2), (1, math.pi)):
                for i in range(NPH):
                    p = pose3(nm, lerp(a, b, i / NPH), (0.0, 0.0), hd, 1.0)
                    arr[side, i] = [p[k] for k in keys]
            lib[mode].append(arr)
    return lib, keys


def crowd():
    """everyone in both stands: (position, side, scale, grey, phase seed, phone?)"""
    global _CROWD
    if _CROWD is None:
        rng = np.random.default_rng(7)
        people = []
        for r in range(ROWS):
            y = 40 + r * ROW_H
            for x in np.arange(PX0 - 700, END_X + 200, SEAT):
                people.append((x + rng.uniform(-12, 12), y, FAR_Z + r * ROW_D + ROW_D * 0.45, 0, r))
            for z in np.arange(-FAR_Z - 300, FAR_Z, SEAT):
                people.append((END_X + r * ROW_D + ROW_D * 0.45, y, z + rng.uniform(-12, 12), 1, r))
        n = len(people)
        pos = np.array([(a, b, c) for a, b, c, _, _ in people])
        side = np.array([sd for _, _, _, sd, _ in people])
        row = np.array([r for *_, r in people])
        lib, keys = _lib()
        _CROWD = dict(pos=pos, side=side, row=row, n=n, sc=rng.uniform(0.85, 1.0, n) * S,
                      grey=rng.uniform(82, 160, n) * (1 - row / ROWS * 0.35), seed=rng.uniform(0, 1, n), clipi=rng.integers(0, 3, n),
                      phone=rng.uniform(0, 1, n) < 0.14, lag=rng.uniform(0, 0.35, n), lib=lib, keys=keys)
    return _CROWD


def crowd_mode(s):
    """what the stands do: (mode, since)"""
    for (t0, t1), m in ((LAUGH1, "laugh"), (LAUGH2, "laugh")):
        if t0 <= s < t1:
            return m, t0
    for tg, _ in GOALS:
        if tg <= s < tg + 1.6:
            return "cheer", tg
    if O_SHOVE1 - 0.2 <= s < M:
        return "cheer", O_SHOVE1 - 0.2        # on their feet for the fight
    if B_FLIP + 0.3 <= s < B_FLIP + 1.6 or WHEEL_T <= s < WHEEL_T + 1.3:
        return "cheer", B_FLIP + 0.3
    if G_GO <= s < G_STEAL:
        return "cheer", G_GO
    if s >= G_GOAL:
        return "cheer", G_GOAL
    if s < O_SHOVE1 - 0.2:
        return "idle", 0.0
    return "idle", 0.0


def draw_crowd(st, cam, s):
    c = crowd()
    mode, since = crowd_mode(s)
    lib, keys = c["lib"], c["keys"]
    n = c["n"]
    # each person joins the new mode a little late (a wave through the stand)
    cur = np.where(s - since >= c["lag"], 1, 0)
    J = np.zeros((n, len(keys), 3))
    for m in set(["idle", mode]):
        sel = (cur == 1) if m == mode else (cur == 0)
        if m == mode and mode == "idle":
            sel = np.ones(n, bool)
        if not sel.any():
            continue
        L = lib[m]
        spd = {"idle": 0.25, "cheer": 0.9, "laugh": 0.7}[m]
        for ci in range(len(L)):
            pick = sel & ((c["clipi"] % len(L)) == ci)
            if not pick.any():
                continue
            ph = ((c["seed"][pick] + s * spd) * NPH).astype(int) % NPH
            J[pick] = L[ci][c["side"][pick], ph]
    J = J * c["sc"][:, None, None] + c["pos"][:, None, :]
    if mode == "cheer":       # jumping up and down
        J[:, :, 1] += (np.abs(np.sin((s * 7 + c["seed"] * 6.28))) * 14 * (cur == 1))[:, None]
    scr, dep = proj(cam, J)
    hip_d = dep[:, 0]
    ok = hip_d > 40
    sx = scr[:, 0, 0]
    sy = scr[:, 0, 1]
    ok &= (sx > -80) & (sx < W + 80) & (sy > -80) & (sy < H + 200)
    idx = np.where(ok)[0]
    idx = idx[np.argsort(-hip_d[idx])]
    d = ImageDraw.Draw(st)
    bones = ((1, 0), (0, 7), (7, 8), (0, 9), (9, 10), (1, 3), (3, 4), (1, 5), (5, 6), (1, 2))
    fogk = np.clip((hip_d - 2500) / 6000, 0, 0.7)
    heads = []
    for i in idx:
        sc = cam.f / hip_d[i] * c["sc"][i]
        g = c["grey"][i] * (1 - fogk[i]) + 34 * fogk[i]
        col = (int(g), int(g), int(g * 1.04 + 6), 255)
        ink = (int(g * 0.35), int(g * 0.35), int(g * 0.4), 255)
        w = max(1.0, 17 * sc)
        P = scr[i]
        for a, b in bones:
            d.line([(P[a][0] * K, P[a][1] * K), (P[b][0] * K, P[b][1] * K)], fill=ink, width=int((w + 2) * K))
        for a, b in bones:
            d.line([(P[a][0] * K, P[a][1] * K), (P[b][0] * K, P[b][1] * K)], fill=col, width=int(w * K))
        hr = max(1.6, 26 * sc)
        hx, hy = P[2]
        d.ellipse(((hx - hr - 1) * K, (hy - hr - 1) * K, (hx + hr + 1) * K, (hy + hr + 1) * K), fill=ink)
        d.ellipse(((hx - hr) * K, (hy - hr) * K, (hx + hr) * K, (hy + hr) * K), fill=col)
        heads.append((i, hx, hy, hr))
        if c["phone"][i] and mode != "laugh":      # a phone held up, screen lit
            px, py = P[6]
            pr = max(1.2, 9 * sc)
            ell(d, px, py - pr, pr * 0.8, pr * 1.3, (230, 240, 255, 255))
    return heads, mode


def phone_lights(st, cam, heads, s):
    """the little glows of the phone screens + random camera flashes"""
    c = crowd()
    pts = []
    for i, hx, hy, hr in heads:
        if c["phone"][i]:
            pts.append((hx, hy))
    if pts:
        rng = np.random.default_rng(int(s * 12))
        d = ImageDraw.Draw(st)
        for k in range(min(14, len(pts))):
            x, y = pts[int(rng.integers(0, len(pts)))]
            r = rng.uniform(5, 13)
            ell(d, x, y - 4, r, r, (255, 255, 255, 120))
            line(d, [(x - r * 2.2, y - 4), (x + r * 2.2, y - 4)], (255, 255, 255, 150), 1.4)
            line(d, [(x, y - 4 - r * 2.2), (x, y - 4 + r * 2.2)], (255, 255, 255, 150), 1.4)


def laugh_words(dd, heads, s, since):
    """HAHAHA over the whole stand"""
    if not heads:
        return
    rng = np.random.default_rng(3)
    big = [h for h in heads if h[3] > 3.0]
    pool = big or heads
    for k in range(34):
        i, hx, hy, hr = pool[int(rng.integers(0, len(pool)))]
        al = smooth(prog(s, since + k * 0.02, since + k * 0.02 + 0.15))
        if al <= 0:
            continue
        sz = int(clamp(hr * 2.4, 18, 46))
        word = ["HA", "HAHA", "HAHAHA"][int(rng.integers(0, 3))]
        PW.spaced(dd, hx + rng.uniform(-20, 20), hy - hr * 3 - sz + 5 * math.sin(s * 15 + k), word, font(BOLD, sz),
                  (255, 255, 255, int(235 * al)), 2)


# ---------------------------------------------------------------- the rest of the world
def draw_sky(st, cam, s):
    d = ImageDraw.Draw(st)
    hy = cam.pt(cam.C + np.array([cam.fw[0], 0, cam.fw[2]]) * 50000)[1]
    for y in range(0, H, 6):
        k = clamp((y - hy + 900) / 1100)
        col = (int(lerp(8, 34, k)), int(lerp(10, 38, k)), int(lerp(20, 58, k)), 255)
        d.rectangle((0, y * K, W * K, (y + 6) * K), fill=col)


_BLD = None


def buildings():
    """dark apartment blocks around the stadium, a few warm windows lit"""
    global _BLD
    if _BLD is None:
        rng = np.random.default_rng(12)
        out = []
        for i, x in enumerate(np.arange(PX0 - 1600, END_X + 2600, 520)):
            w, h = rng.uniform(380, 520), rng.uniform(1500, 3200)
            out.append(("z", x, FAR_Z + ROWS * ROW_D + 900 + rng.uniform(0, 500), w, h, rng.integers(0, 99999)))
        for z in np.arange(-3200, 3600, 520):
            w, h = rng.uniform(380, 520), rng.uniform(1500, 3200)
            out.append(("x", END_X + ROWS * ROW_D + 900 + rng.uniform(0, 500), z, w, h, rng.integers(0, 99999)))
        _BLD = out
    return _BLD


def draw_buildings(st, cam):
    d = ImageDraw.Draw(st)
    items = []
    for b in buildings():
        kind, a, c, w, h, seed = b
        if kind == "z":
            q = [(a, 0, c), (a + w, 0, c), (a + w, h, c), (a, h, c)]
        else:
            q = [(a, 0, c), (a, 0, c + w), (a, h, c + w), (a, h, c)]
        items.append((cam.depth(np.mean(np.array(q), 0)), q, b))
    items.sort(key=lambda t: -t[0])
    for dep, q, b in items:
        sp = clip_poly(q, cam)
        if len(sp) < 3:
            continue
        poly(d, sp, (20, 23, 36, 255))
        kind, a, c, w, h, seed = b
        rng = np.random.default_rng(int(seed))
        for fy in np.arange(900, h - 80, 150):
            for fx in np.arange(60, w - 60, 110):
                if rng.uniform() < 0.26:
                    if kind == "z":
                        wq = [(a + fx, fy, c - 1), (a + fx + 50, fy, c - 1), (a + fx + 50, fy + 70, c - 1), (a + fx, fy + 70, c - 1)]
                    else:
                        wq = [(a - 1, fy, c + fx), (a - 1, fy, c + fx + 50), (a - 1, fy + 70, c + fx + 50), (a - 1, fy + 70, c + fx)]
                    ws = clip_poly(wq, cam)
                    if len(ws) >= 3:
                        poly(d, ws, (238, 178, 92, 255) if rng.uniform() < 0.8 else (190, 210, 255, 255))


TOWERS = [(PX0 - 300, FAR_Z + 600), (GX + 200, FAR_Z + 600), (END_X + 700, -FAR_Z + 200), (END_X + 700, FAR_Z + 300)]
TOWER_H = 2100.0


def draw_towers(st, cam, beams=True):
    d = ImageDraw.Draw(st)
    lamps = []
    for x, z in TOWERS:
        seg3(d, cam, (x, 0, z), (x, TOWER_H, z), (24, 26, 34, 255), 34)
        for i in range(3):
            for j in range(4):
                p = np.array([x + (j - 1.5) * 70, TOWER_H + 40 + i * 60, z])
                if cam.depth(p) > 20:
                    lamps.append(cam.pt(p) + (cam.scale_at(p),))
    for x, y, sc in lamps:
        rr = max(2.0, 26 * sc)
        rrect(d, (x - rr, y - rr * 0.7, x + rr, y + rr * 0.7), rr * 0.2, (255, 255, 246, 255))
    if lamps:
        glow_at(st, [(x, y) for x, y, _ in lamps], 60, (210, 225, 255), 140, blur=0.7)
    if beams:     # the big soft light beams down onto the pitch
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for x, z in TOWERS:
            top = np.array([x, TOWER_H + 100, z])
            if cam.depth(top) < 1500:
                continue
            tx, ty = cam.pt(top)
            for tgt in ((GX - 600, 0, 0), (900, 0, 200)):
                q = np.array(tgt, float)
                if cam.depth(q) < 300:
                    continue
                bx, by = cam.pt(q)
                if not (-W < tx < 2 * W and -H < ty < 2 * H):
                    continue
                nx, ny = -(by - ty), bx - tx
                nl = math.hypot(nx, ny) + 1e-6
                spread = 260
                poly(ld, [(tx, ty), (bx + nx / nl * spread, by + ny / nl * spread), (bx - nx / nl * spread, by - ny / nl * spread)],
                     (220, 230, 255, 13))
        st.alpha_composite(lay.filter(ImageFilter.GaussianBlur(14 * K)))


def draw_pitch(st, cam):
    d = ImageDraw.Draw(st)
    # grass in stripes across the pitch, brighter in the middle (under the lights)
    sw = 260.0
    xs = np.arange(PX0 - 1200, END_X + 100, sw)
    for i, x0 in enumerate(xs):
        x1 = x0 + sw
        for zz0, zz1 in ((-PZ - 900, -PZ / 3), (-PZ / 3, PZ / 3), (PZ / 3, FAR_Z)):
            q = [(x0, 0, zz0), (x1, 0, zz0), (x1, 0, zz1), (x0, 0, zz1)]
            sp = clip_poly(q, cam)
            if len(sp) < 3:
                continue
            on = -PZ <= (zz0 + zz1) / 2 <= PZ and PX0 <= (x0 + x1) / 2 <= GX
            mid = np.array([(x0 + x1) / 2, 0, (zz0 + zz1) / 2])
            lit = math.exp(-((mid[0] - 1500) / 2600) ** 2 - (mid[2] / 2100) ** 2)
            base = (30, 74, 44) if i % 2 == 0 else (36, 84, 50)
            if not on:
                base = (22, 52, 32)
            col = tuple(int(c * (0.5 + 0.55 * lit)) for c in base)
            poly(d, sp, col + (255,))
    wl = (214, 222, 214, 255)
    for a, b in (((PX0, 0, -PZ), (GX, 0, -PZ)), ((PX0, 0, PZ), (GX, 0, PZ)), ((GX, 0, -PZ), (GX, 0, PZ)),
                 ((GX, 0, -1100), (GX - 1100, 0, -1100)), ((GX - 1100, 0, -1100), (GX - 1100, 0, 1100)),
                 ((GX - 1100, 0, 1100), (GX, 0, 1100)), ((GX, 0, -500), (GX - 400, 0, -500)),
                 ((GX - 400, 0, -500), (GX - 400, 0, 500)), ((GX - 400, 0, 500), (GX, 0, 500)), ((PX0 + 1500, 0, -PZ), (PX0 + 1500, 0, PZ))):
        seg3(d, cam, a, b, wl, 6)
    ring = [(PX0 + 1500 + math.cos(a) * 640, 0, math.sin(a) * 640) for a in np.linspace(-math.pi / 2, math.pi / 2, 30)]
    for a, b in zip(ring[:-1], ring[1:]):
        seg3(d, cam, a, b, wl, 6)
    arc = [(GX - 1100 + math.cos(a) * 640 * 0.5, 0, math.sin(a) * 640) for a in np.linspace(math.pi * 0.62, math.pi * 1.38, 16)]
    for a, b in zip(arc[:-1], arc[1:]):
        seg3(d, cam, a, b, wl, 6)
    # LED boards along the far touchline and behind the goal
    for x0 in np.arange(PX0 - 400, GX + 300, 520):
        q = [(x0, 0, PZ + 160), (x0 + 500, 0, PZ + 160), (x0 + 500, 90, PZ + 160), (x0, 90, PZ + 160)]
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, (18, 20, 30, 255))
            q2 = [(x0 + 15, 15, PZ + 158), (x0 + 485, 15, PZ + 158), (x0 + 485, 75, PZ + 158), (x0 + 15, 75, PZ + 158)]
            sp2 = clip_poly(q2, cam)
            if len(sp2) >= 3:
                poly(d, sp2, (40, 120, 255, 255) if int(x0 / 520) % 2 else (255, 170, 40, 255))
    for z0 in np.arange(-PZ, PZ, 520):
        q = [(GX + 380, 0, z0), (GX + 380, 0, z0 + 500), (GX + 380, 90, z0 + 500), (GX + 380, 90, z0)]
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, (18, 20, 30, 255))
            q2 = [(GX + 378, 15, z0 + 15), (GX + 378, 15, z0 + 485), (GX + 378, 75, z0 + 485), (GX + 378, 75, z0 + 15)]
            sp2 = clip_poly(q2, cam)
            if len(sp2) >= 3:
                poly(d, sp2, (40, 120, 255, 255) if int(z0 / 520) % 2 else (255, 170, 40, 255))


def draw_stands(st, cam):
    d = ImageDraw.Draw(st)
    fs = stand_faces()
    fs = [(cam.depth(np.mean(np.array(q), 0)), q, c) for q, c in fs]
    fs.sort(key=lambda t: -t[0])
    for dep, q, col in fs:
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))


def net_bulge(s):
    """(impact point, strength) of the latest goal"""
    best = None
    for tg, _ in GOALS:
        if tg <= s < tg + 1.2:
            best = (NETS[tg], math.exp(-(s - tg) * 3.5) * math.cos((s - tg) * 16) * (170 if tg == G_GOAL else 95))
    return best


def draw_goal(st, cam, s, front):
    """front=False: the net (behind everything at the goal); front=True: the posts and crossbar"""
    d = ImageDraw.Draw(st)
    bl = net_bulge(s)
    z0, z1 = -GW / 2, GW / 2

    def bend(p):
        p = np.array(p, float)
        if bl is None:
            return p
        at, k = bl
        w = math.exp(-((p[1] - at[1]) ** 2 + (p[2] - at[2]) ** 2) / (2 * 140 ** 2)) * max(0.0, (p[0] - GX) / GD)
        p[0] += k * w
        return p
    if not front:
        nc = (220, 226, 236, 110)
        for z in np.linspace(z0, z1, 19):
            pts = [bend((GX, GH, z)), bend((GX + GD * 0.6, GH, z)), bend((GX + GD, GH * 0.4, z)), bend((GX + GD, 0, z))]
            for a, b in zip(pts[:-1], pts[1:]):
                seg3(d, cam, a, b, nc, 1.0)
        for y in np.linspace(0, GH, 9):
            xb = GX + GD if y <= GH * 0.4 else GX + GD - (y - GH * 0.4) / (GH * 0.6) * GD * 0.4
            pts = [bend((xb, y, z)) for z in np.linspace(z0, z1, 10)]
            for a, b in zip(pts[:-1], pts[1:]):
                seg3(d, cam, a, b, nc, 1.0)
        for z in (z0, z1):
            for x in np.linspace(GX, GX + GD, 5):
                top = GH if x <= GX + GD * 0.6 else GH - (x - GX - GD * 0.6) / (GD * 0.4) * GH * 0.6
                seg3(d, cam, (x, 0, z), (x, top, z), nc, 1.0)
        return
    pc = (250, 250, 250, 255)
    for z in (z0, z1):
        seg3(d, cam, (GX, 0, z), (GX, GH, z), (40, 40, 46, 255), 17)
        seg3(d, cam, (GX, 0, z), (GX, GH, z), pc, 13)
    seg3(d, cam, (GX, GH, z0), (GX, GH, z1), (40, 40, 46, 255), 17)
    seg3(d, cam, (GX, GH, z0), (GX, GH, z1), pc, 13)


def draw_ball(st, cam, p, s, shadow=True):
    if cam.depth(p) < 20:
        return
    d = ImageDraw.Draw(st)
    sc = cam.scale_at(p)
    r = max(3.0, BR * sc)
    if shadow:
        gx, gy = cam.pt((p[0], 0.5, p[2]))
        ell(d, gx, gy, r * 1.1, r * 0.35, (0, 0, 0, 110))
    x, y = cam.pt(p)
    ell(d, x, y, r + max(1, r * 0.12), r + max(1, r * 0.12), (20, 20, 26, 255))
    ell(d, x, y, r, r, (246, 246, 246, 255))
    rot = (p[0] + p[2]) / BR
    for k in range(5):      # the panels turn as it rolls
        a = rot + k * 2 * math.pi / 5
        cx, cy = x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55
        if math.cos(a - 0.8) > -0.3:
            poly(d, [(cx + math.cos(a + j * 1.257) * r * 0.24, cy + math.sin(a + j * 1.257) * r * 0.24) for j in range(5)], (30, 30, 36, 255))
    ell(d, x - r * 0.35, y - r * 0.4, r * 0.25, r * 0.18, (255, 255, 255, 255))


# ---------------------------------------------------------------- the players
LOOK = {"DIS": dict(body=(255, 255, 255), label="DISCIPLINE", lc=(255, 255, 255)),
        "EGO": dict(body=(178, 180, 192), label="EGO", lc=(255, 255, 255)),
        "REF": dict(body=(44, 44, 50), label="REFEREE", lc=(250, 220, 90)),
        "STW": dict(body=(70, 96, 150), label="STEWARD", lc=(170, 200, 255))}
for _k in range(6):
    LOOK["X%d" % _k] = dict(body=(150 + 12 * (_k % 3), 150 + 12 * (_k % 3), 162 + 10 * (_k % 2)), label="", lc=(255, 255, 255))


def expr_of(who, s):
    if who == "DIS":
        if C_SHOVE <= s < D_UP:
            return "shocked" if s < C_SHOVE + 0.6 else "sad"
        if s >= E_GOAL and s < E_GOAL + 0.7 or s >= G_GOAL:
            return "happy"
        return "determined"
    if who == "EGO":
        if s < M:
            return "smug" if s < O_SHOVE2 else "shocked"
        if LAUGH1[0] <= s < LAUGH1[1] or A_GOAL <= s < C_GO or WHEEL_T <= s < E_GO:
            return "laugh"
        if E_NUT <= s < F_SHOT:
            return "shocked" if s < E_NUT + 0.9 else "cry"
        if s >= G_GOAL:
            return "cry"
        if G_STEAL <= s < G_GOAL:
            return "shocked"
        return "smug"
    return "nervous"


def scarf(d, p2, sc, f=1, t=0.0):
    nx, ny = p2["neck"]
    ell(d, nx, ny + 2, 21 * sc, 11 * sc, (214, 44, 44, 255))
    wv = 8 * sc * math.sin(t * 14)
    poly(d, [(nx, ny), (nx - f * 54 * sc, ny + 20 * sc + wv), (nx - f * 40 * sc, ny + 40 * sc + wv)], (214, 44, 44, 255))


def draw_player(st, cam, who, p, s):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    lk = LOOK[who]
    figure(st, sp, sc, light=(0.4, -0.9), body=lk["body"])
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    face(d, sp, expr_of(who, s), f, s)
    if who == "DIS":
        scarf(d, sp, sc, f, s)
    if who == "EGO":      # gold headband + gold boots
        hx, hy = sp["head"]
        nx, ny = sp["neck"]
        an = math.atan2(hy - ny, hx - nx)
        r = 31 * sc
        cx, cy = hx + math.cos(an) * r * 0.45, hy + math.sin(an) * r * 0.45
        px, py = -math.sin(an), math.cos(an)
        line(d, [(cx - px * r * 0.95, cy - py * r * 0.95), (cx + px * r * 0.95, cy + py * r * 0.95)], (240, 196, 60, 255), max(2, 9 * sc))
        for ft in ("fl", "fr"):
            x, y = sp[ft]
            ell(d, x, y, 13 * sc, 9 * sc, (240, 196, 60, 255))
    if who == "REF":      # a yellow stripe
        line(d, [sp["neck"], sp["hip"]], (250, 214, 60, 255), max(1.5, 7 * sc))
    return sp, sc


def label(dd, sp, sc, who):
    lk = LOOK[who]
    hx, hy = sp["head"]
    sz = int(clamp(22 + 14 * sc, 22, 40))
    PW.spaced(dd, hx, hy - 34 * sc - sz - 14, lk["label"], font(SEMI, sz), lk["lc"] + (235,), 3)


# ---------------------------------------------------------------- cameras
def follow(s, who, yaw=0.0, dist=900, pitch=0.12, f=1250, lead=140, cy=0.58):
    p = pose_of(who, s)
    tgt = (p["hip"][0] + lead, p["hip"][1] + 40, p["hip"][2])
    return PCam(tgt, yaw, pitch, dist, f, W, H, cy)


def eye_cam(eye, tgt, f=1150, cy=0.58):
    """a camera standing at eye, looking at tgt"""
    v = np.asarray(tgt, float) - np.asarray(eye, float)
    dist = float(np.linalg.norm(v))
    pitch = math.asin(clamp((eye[1] - tgt[1]) / dist, -0.99, 0.99))
    yaw = math.atan2(v[0], v[2])
    return PCam(tuple(tgt), yaw, pitch, dist, f, W, H, cy)


SHOTS = [(0.0, "o_face"), (O_SHOVE1 - 0.08, "o_shove"), (O_SEP - 0.1, "o_orbit"),
         (M, "a_open"), (A_FEINT - 0.2, "a_feint"), (A_SHOT - 0.5, "a_shot"), (A_GOAL + 0.25, "b_flip"),
         (C_GO, "c_drib"), (C_SHOVE + 0.25, "c_laugh"), (C_SHOT - 0.6, "c_shot"), (C_GOAL + 0.2, "c_wheel"),
         (E_GO, "e_drib"), (E_NUT + 0.45, "e_laugh"), (E_SHOT - 0.5, "e_shot"),
         (F_SHOT - 0.7, "f_goal"), (G_GO, "g_dance"), (G_STEAL - 0.15, "g_run"), (G_SHOT - 0.35, "g_shot"),
         (BT0, "bullet"), (BT1, "g_fly"), (G_GOAL + 0.05, "g_net"), (G_GOAL + 1.0, "end")]


def _chain():
    """every move starts where the last one ended (a jump is allowed only on a camera cut)"""
    cuts = [t for t, _ in SHOTS]
    for who, pl in PLANS.items():
        for i in range(1, len(pl)):
            sg = pl[i]
            t = sg[1]
            if any(abs(t - c) < 0.03 for c in cuts) or sg[0] == "pair":
                continue
            end = raw_pose(who, pl[i - 1], t - 1e-4)["hip"]
            if sg[0] == "run":
                pl[i] = sg[:3] + ((float(end[0]), float(end[2])),) + sg[4:]
            else:
                st = raw_pose(who, sg, t + 1e-4)["hip"]
                dx, dz = float(end[0] - st[0]), float(end[2] - st[2])
                pos = (sg[6][0] + dx, sg[6][1] + dz)
                pos1 = None if sg[9] is None else (sg[9][0] + dx, sg[9][1] + dz)
                pl[i] = sg[:6] + (pos,) + sg[7:9] + (pos1,)


def shot_at(s):
    cur = SHOTS[0]
    for sh in SHOTS:
        if s >= sh[0]:
            cur = sh
    return cur


def camera(s):
    t0, kind = shot_at(s)
    u = s - t0
    if kind == "o_face":       # low and close: face to face, the stand behind
        k = smooth(clamp(u / 0.7))
        return eye_cam((1430, 150, lerp(-700, -620, k)), (1505, 170, FZ), 1250, 0.6)
    if kind == "o_shove":      # tighter: the shoves
        return eye_cam((1440, 160, -560), (1505, 165, FZ), 1250, 0.6)
    if kind == "o_orbit":      # the camera circles the scrum as they pour in
        a = lerp(-0.55, 0.5, smooth(clamp(u / (O_END - O_SEP + 0.1))))
        return PCam((1510, 150, FZ), a, 0.12, 900, 1200, W, H, 0.6)
    if kind == "c_wheel":      # EGO cartwheels away, DISCIPLINE on the floor
        p = pose_of("EGO", s)
        return PCam(((p["hip"][0] + 1480) / 2, 150, p["hip"][2] * 0.5 + 60), 0.2, 0.05, 1150, 1150, W, H, 0.6)
    if kind == "bullet":       # time stops: the camera flies round him on the strike
        k = smooth(prog(s, BT0, BT1))
        p = pose_of("DIS", s)
        return PCam((p["hip"][0] + 20, 120, p["hip"][2]), lerp(-0.35, 2.3, k), 0.07, 520, 1150, W, H, 0.58)
    if kind == "g_fly":        # unfrozen: the ball curls into the top corner
        k = smooth(prog(s, BT1, G_GOAL))
        return eye_cam((1430, 150, -300), (lerp(1950, GX, k), lerp(110, 220, k), lerp(60, 380, k)), 1150, 0.6)
    if kind == "a_open":       # from the side, low: the duel, the packed stand behind
        return follow(s, "EGO", yaw=0.22 - 0.04 * u, dist=900 - 50 * u, pitch=0.05, lead=230, cy=0.62)
    if kind == "a_feint":      # low, close: the feint
        p = pose_of("EGO", s)
        return eye_cam((1080, 150, -900), (p["hip"][0] + 60, 120, p["hip"][2]), 1250, 0.62)
    if kind == "a_shot":       # behind the shooter: the goal ahead, the stand behind it
        k = smooth(prog(s, A_SHOT - 0.1, A_GOAL))
        return eye_cam((1420, 165, -330), (lerp(1960, GX, k), lerp(110, 170, k), lerp(200, 300, k)), 1200, 0.6)
    if kind == "b_flip":       # low in front of the stand: the backflip against the crowd
        return PCam((2230, 230, 680), 0.15 + 0.08 * u, -0.02, 780, 1150, W, H, 0.56)
    if kind == "c_drib":
        return follow(s, "DIS", yaw=0.15, dist=780 - 50 * u, pitch=0.04, lead=180, cy=0.62)
    if kind == "c_laugh":      # him on the floor, the whole stand laughing behind
        return PCam((1600, 230, 400), 0.12, 0.07, 1100 + 60 * u, 1150, W, H, 0.6)
    if kind == "c_shot":
        return PCam((2250, 130, 60), math.pi / 2 - 0.75, 0.05, 760, 1150, W, H, 0.6)
    if kind == "e_drib":        # behind him, low: the ball goes through EGO's legs
        p = pose_of("DIS", s)
        tgt = (min(p["hip"][0] + 280, 1760), 120, -40)
        return PCam(tgt, math.pi / 2 - 0.3, 0.06, 820, 1150, W, H, 0.62)
    if kind == "e_laugh":       # EGO on the floor, the stand laughing at HIM now
        return PCam((1760, 230, 300), -0.05, 0.07, 1050, 1150, W, H, 0.6)
    if kind == "e_shot":
        return PCam((2250, 130, -20), math.pi / 2 - 0.6, 0.05, 1000, 1150, W, H, 0.6)
    if kind == "f_goal":        # behind the net, looking out: the volley comes at us
        return PCam((2330, 150, 220), math.pi / 2 + 0.75, 0.04, 820 + 40 * u, 1150, W, H, 0.58)
    if kind == "g_dance":       # EGO dances for the stand
        return PCam((1250, 170, 340), 0.25 - 0.05 * u, 0.02, 680 - 40 * u, 1150, W, H, 0.62)
    if kind == "g_run":
        return follow(s, "DIS", yaw=0.3, dist=760, pitch=0.04, lead=200, cy=0.62)
    if kind == "g_shot":        # slow motion, low behind him: the curl to the top corner
        k = smooth(prog(s, G_SHOT - 0.05, G_GOAL))
        return eye_cam((1430, 150, -300), (lerp(1950, GX, k), lerp(110, 220, k), lerp(60, 380, k)), 1150, 0.6)
    if kind == "g_net":         # the net bulges, the stand erupts behind it
        return PCam((GX, 190, 320), math.pi / 2 - 0.05, 0.03, 760 + 60 * u, 1100, W, H, 0.58)
    # the end: DISCIPLINE calm, EGO sad, the stand going mad
    return PCam((1600, 170, 160), 0.2, 0.03, 950 + 50 * u, 1150, W, H, 0.64)


_chain()


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    for t, _ in GOALS:
        if t - 0.25 <= s < t + 0.15:
            r = min(r, 0.55)
    if G_SHOT - 0.2 <= s < G_GOAL + 0.1:
        r = min(r, 0.35)
    if BT0 <= s < BT1:                 # bullet time: ~1.3 s of video for 0.035 s of story
        r = min(r, 0.021)
    if O_SHOVE1 - 0.08 <= s < O_SHOVE1 + 0.18 or O_SHOVE2 - 0.08 <= s < O_SHOVE2 + 0.18:
        r = min(r, 0.45)
    if A_FEINT <= s < A_FEINT + 0.35 or E_NUT <= s < E_NUT + 0.4:
        r = min(r, 0.5)
    if C_SHOVE - 0.1 <= s < C_SHOVE + 0.25:
        r = min(r, 0.45)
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
def scoreboard(im, s):
    dd = ImageDraw.Draw(im)
    d, e = score(s)
    x0, y0, w, h = W / 2 - 270, 74, 540.0, 190
    dd.rounded_rectangle((x0, y0, x0 + w, y0 + h), 14, fill=(10, 10, 14, 235), outline=(60, 60, 70, 255), width=3)
    f = font(BOLD, 56)
    flash = [max(0.0, 1 - (s - t) / 0.6) for t, _ in GOALS if t <= s]
    fl = flash[-1] if flash else 0.0
    oc = (255, 168, 40)
    for j, (nm, v) in enumerate((("DISCIPLINE", d), ("EGO", e))):
        y = y0 + 18 + j * 66
        PW.spaced(dd, x0 + 200, y, nm, f, oc + (255,), 2)
        col = (255, 255, 255) if fl > 0 and GOALS[len(flash) - 1][1] == ("DIS" if j == 0 else "EGO") else oc
        PW.spaced(dd, x0 + w - 60, y, str(v), f, col + (255,), 2)
    PW.spaced(dd, W / 2, y0 + h - 40, "FIRST TO 3", font(SEMI, 26), (200, 200, 210, 255), 4)


def goal_text(im, s):
    for t, who in GOALS:
        u = s - t
        if 0 <= u < 1.0:
            al = smooth(clamp(u / 0.12)) * (1 - smooth(prog(u, 0.7, 1.0)))
            z = 1.0 + 0.25 * (1 - smooth(clamp(u / 0.2)))
            text(im, W / 2, 620, "GOAL!", int(150 * z), col=(255, 255, 255) if who == "DIS" else (255, 200, 80), a=al)


# ---------------------------------------------------------------- effects
KICKS = [("EGO", A_SHOT), ("EGO", C_SHOT), ("DIS", E_SHOT), ("DIS", F_SHOT), ("DIS", G_SHOT)]
SHAKES = [(O_SHOVE1, 16), (O_SHOVE2, 16), (C_SHOVE, 14)] + [(th, 10) for _, th in KICKS] + [(tg, 12) for tg, _ in GOALS] + [(G_GOAL, 26)]


def shake(s):
    v = 0.0
    for at, amp in SHAKES:
        if at <= s < at + 0.3:
            v = max(v, amp * (1 - (s - at) / 0.3))
    return v


FLARE_X = [-600.0, 0.0, 600.0, 1150.0, 1700.0, 2250.0, 2800.0]


def flares(st, cam, s):
    """red flares + smoke along the front of the stand after every goal"""
    act = [tg for tg, _ in GOALS if tg <= s < tg + 2.6]
    if not act:
        return
    u = s - act[-1]
    amt = smooth(clamp(u / 0.3)) * (1 - smooth(prog(u, 2.0, 2.6)))
    d = ImageDraw.Draw(st)
    pts = [(x, 150.0, FAR_Z + 40) for x in FLARE_X] + [(END_X + 40, 150.0, z) for z in (-700.0, 0.0, 700.0)]
    for i, q in enumerate(pts):
        if cam.depth(q) < 400:
            continue
        x, y = cam.pt(q)
        if not (-100 < x < W + 100 and -100 < y < H + 100):
            continue
        sc = cam.scale_at(q)
        for k in range(5):          # grey smoke drifting up
            ph = (u * 0.45 + k / 5) % 1.0
            r = min(36.0, (20 + 70 * ph) * sc)
            ell(d, x + 25 * sc * math.sin(k + i + u), y - min(160.0, (40 + 300 * ph) * sc), r, r * 0.8, (118, 118, 124, int(60 * amt * (1 - ph))))
        fl = 1 + 0.3 * math.sin(s * 40 + i * 3)
        glow_at(st, [(x, y)], min(70.0, 120 * sc), (255, 60, 30), int(190 * amt), blur=0.6)
        ell(d, x, y, max(1.5, 7 * sc * fl), max(2.0, 11 * sc * fl), (255, 230, 200, int(255 * amt)))


def confetti(im, s):
    """gold and white confetti falls over the screen after DISCIPLINE's goals"""
    act = [tg for tg, w in GOALS if w == "DIS" and tg <= s < tg + 2.2]
    if not act:
        return
    u = s - act[-1]
    big = act[-1] == G_GOAL
    rng = np.random.default_rng(int(act[-1] * 10))
    d = ImageDraw.Draw(im)
    n = 140 if big else 60
    for k in range(n):
        x0 = rng.uniform(-50, W + 50)
        y0 = rng.uniform(-900, -20)
        v = rng.uniform(380, 620)
        y = y0 + v * u
        x = x0 + 40 * math.sin(u * rng.uniform(2, 5) + k)
        if -20 < y < H:
            a = rng.uniform(0, 6.28) + u * rng.uniform(4, 9)
            w, h = rng.uniform(7, 13), rng.uniform(3, 6) * abs(math.cos(a))
            col = [(255, 210, 80), (255, 255, 255), (255, 120, 60), (120, 200, 255)][k % 4]
            al = int(255 * (1 - smooth(prog(u, 1.6, 2.2))))
            ca, sa = math.cos(a), math.sin(a)
            d.polygon([(x + ca * w - sa * h, y + sa * w + ca * h), (x - ca * w - sa * h, y - sa * w + ca * h),
                       (x - ca * w + sa * h, y - sa * w - ca * h), (x + ca * w + sa * h, y + sa * w - ca * h)], fill=col + (al,))


def net_rip(st, cam, s):
    """the last one rips the net: white threads burst out the back"""
    u = s - G_GOAL
    if not (0 <= u < 0.9):
        return
    at = NETS[G_GOAL]
    if cam.depth(at) < 30:
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(77)
    for k in range(40):
        v = rng.normal(size=3)
        v[0] = abs(v[0]) * 1.5 + 0.4
        v /= np.linalg.norm(v)
        p = at + v * 650 * u * rng.uniform(0.5, 1.2) + np.array([0, -400 * u * u, 0])
        q = p - v * 40
        if cam.depth(p) > 30 and cam.depth(q) > 30:
            line(d, [cam.pt(p), cam.pt(q)], (255, 255, 255, int(255 * (1 - u / 0.9))), 2.0)
    if u < 0.2:
        x, y = cam.pt(at)
        glow_at(st, [(x, y)], 160, (255, 240, 200), int(240 * (1 - u / 0.2)), blur=0.5)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.45 + 0.65 * np.exp(-(((_xx - W / 2) / (W * 0.7)) ** 2 + ((_yy - H * 0.52) / (H * 0.6)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def frame_story(t):
    s = story(t)
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    draw_sky(st, cam, s)
    draw_buildings(st, cam)
    draw_towers(st, cam, beams=False)
    draw_stands(st, cam)
    heads, mode = draw_crowd(st, cam, s)
    if mode != "laugh":
        phone_lights(st, cam, heads, s)
    draw_pitch(st, cam)
    flares(st, cam, s)
    draw_goal(st, cam, s, front=False)
    items = []
    whos = ["EGO", "DIS"] + (["REF", "STW"] + ["X%d" % k for k in range(6)] if s < M else [])
    for w in whos:
        p = pose_of(w, s)
        items.append((cam.depth(p["hip"]), "p", (w, p)))
    bp = ball(s)
    items.append((cam.depth(bp), "b", bp))
    items.append((cam.depth((GX, GH / 2, 0)), "g", None))
    items.sort(key=lambda q: -q[0])
    labs = []
    for dep, kind, data in items:
        if dep < 20:
            continue
        if kind == "p":
            w, p = data
            if min(cam.depth(v) for v in p.values()) < 200:    # right at the lens: leave him out
                continue
            sp, sc = draw_player(st, cam, w, p, s)
            if w in ("EGO", "DIS"):
                labs.append((sp, sc, w))
        elif kind == "b":
            draw_ball(st, cam, data, s)
        else:
            draw_goal(st, cam, s, front=True)
    d = ImageDraw.Draw(st)
    for (who, th), (tg, _) in zip(KICKS, GOALS):      # the strike: a glowing trail all the way to the net
        if th <= s < tg + 0.05:
            fire = th == G_SHOT
            pts = [ball(max(th, s - k * 0.02)) for k in range(14)]
            pts = [cam.pt(q) for q in pts if cam.depth(q) > 20]
            for k in range(len(pts) - 1):
                c0 = (255, 170, 40) if fire else ((255, 214, 110) if who == "EGO" else (190, 230, 255))
                line(d, [pts[k], pts[k + 1]], c0 + (int(220 * (1 - k / 14)),), max(1.5, (14 - k) * 1.4))
            if pts:
                glow_at(st, [pts[0]], 34, (255, 150, 40) if fire else (255, 255, 230), 170, blur=0.6)
            if fire and len(pts) > 2:      # the ball is on fire
                rng = np.random.default_rng(int(s * 200))
                for k in range(16):
                    j = int(rng.integers(0, min(6, len(pts))))
                    x, y = pts[j]
                    r = rng.uniform(4, 12) * (1 - j / 7)
                    ell(d, x + rng.normal(0, 5), y + rng.normal(0, 5) - r, r * 0.7, r * 1.3, ((255, 230, 120) if k % 3 == 0 else (255, 120, 30)) + (220,))
        if th <= s < th + 0.15 and cam.depth(ball(th)) > 20:
            x, y = cam.pt(ball(th))
            glow_at(st, [(x, y)], 60 * cam.scale_at(ball(th)) + 20, (255, 255, 240), int(220 * (1 - (s - th) / 0.15)), blur=0.5)
    net_rip(st, cam, s)
    draw_towers(st, cam, beams=True)
    im = st.resize((W, H), Image.LANCZOS)
    sh = shake(s)
    if sh > 0:
        im = im.transform(im.size, Image.AFFINE, (1, 0, sh * math.sin(s * 97), 0, 1, sh * math.cos(s * 83)), resample=Image.BILINEAR)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if BT0 <= s < BT1 + 0.01:         # bullet time: cold, desaturated, the world stopped
        g = a.mean(-1, keepdims=True)
        a = (a * 0.45 + g * 0.55) * np.array([0.85, 0.95, 1.12], np.float32)
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.7 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=170)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    if mode == "laugh":
        laugh_words(dd, heads, s, crowd_mode(s)[1])
    for sp, sc, w in labs:
        label(dd, sp, sc, w)
    confetti(im, s)
    goal_text(im, s)
    scoreboard(im, s)
    for j, (ln, col, t0) in enumerate((("EGO PLAYS FOR THE CROWD.", (246, 240, 226), S_LINE1),
                                       ("DISCIPLINE PLAYS FOR THE GOAL.", GOLD, S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            text(im, W / 2, 330 + j * 90, ln, 52, col=col, a=al)
    for t0, _ in SHOTS[1:]:      # a hard cut gets a one-frame blink
        if abs(t - video_of(t0)) < 0.034:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 40)))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Crossing the Chasm.mp3"
HIT = 60.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, max(0.0, HIT - video_of(G_GOAL)), DUR), 0.0, 1.0, fin=0.05, fout=1.2)
    tt = np.arange(n) / SR
    roar = noise(DUR, 2, lo=250, hi=2500)[:n]
    roar = np.pad(roar, (0, n - len(roar)))
    lvl = np.full(n, 0.05)
    for tg, _ in GOALS:
        v = video_of(tg)
        lvl += 0.25 * np.clip((tt - v) / 0.1, 0, 1) * np.exp(-np.clip(tt - v, 0, None) * 1.2)
    for a, b in (LAUGH1, LAUGH2):     # the whole stand laughing: a pulsing roar
        va, vb = video_of(a), video_of(b)
        win = np.clip((tt - va) / 0.15, 0, 1) * np.clip((vb - tt) / 0.3, 0, 1)
        lvl += win * 0.18 * (0.5 + 0.5 * np.sign(np.sin(tt * 2 * math.pi * 5.5)))
    out += (roar * lvl)[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    for who, th in KICKS:
        burst(video_of(th), 0.12, 60, 900, 0.9, 11)
        mix_in(out, tone(70, 0.2, (1, 2), a=0.002, d=0.18), video_of(th), 0.5, 0.0)
    for tg, _ in GOALS:
        burst(video_of(tg), 0.35, 1500, 6000, 0.35, 21)        # the net
    for th in (C_SHOVE, O_SHOVE1, O_SHOVE2):
        burst(video_of(th), 0.25, 50, 700, 0.8, 31)
    burst(video_of(BT0), 0.6, 200, 4000, 0.5, 41)                    # time stops: a whoosh
    mix_in(out, tone(50, 1.4, (1, 2), a=0.05, d=1.2), video_of(BT0), 0.5, 0.0)
    w = np.sin(2 * math.pi * 2900 * np.arange(int(0.6 * SR)) / SR) * (0.6 + 0.4 * np.sin(np.arange(int(0.6 * SR)) / SR * 2 * math.pi * 28))
    w *= env(len(w), 0.01, 0.5)
    mix_in(out, w * 0.25, video_of(O_SEP - 0.1), 1.0, 0.0)          # the referee's whistle
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "football"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.3, O_SHOVE1 + 0.02, O_SHOVE2 + 0.02, O_SEP + 0.6, O_END - 0.3, A_FEINT + 0.2, A_SHOT + 0.05, B_FLIP + 0.65,
              C_SHOVE + 0.05, C_GOAL + 0.3, WHEEL_T + 0.6, E_NUT + 0.2, E_NUT + 0.9, E_SHOT + 0.1, F_SHOT + 0.2, G_GO + 0.7,
              G_STEAL + 0.4, BT0 + 0.01, BT0 + 0.025, G_SHOT + 0.2, G_GOAL + 0.3, S_END - 0.4]
        ts = [float(a) for a in sys.argv[2:]] or [video_of(x) for x in ss]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "football", "stills.png")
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
