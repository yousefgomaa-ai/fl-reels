#!/usr/bin/env python3
"""4 MINDSETS vs QUICKSAND - WHO GETS OUT?  (the reference idea, our own design)

DISCIPLINE, OBSESSION, MOTIVATION and MADNESS stand waist-deep in quicksand. "The harder you fight, the faster you sink."
OBSESSION tries to jump out, thrashes, stomps MOTIVATION down and becomes MANIA (sinking fast). DISCIPLINE: "Slow down.
Spread out." - floats flat and swims to the edge. MADNESS: "What if I run?" - runs ACROSS the surface to the dead tree
and becomes INSANITY. DISCIPLINE gets out, stands up, lies flat on the ground and pushes a long branch across the pit:
"Take hold!" - MOTIVATION grabs it, and grabs MANIA with the other hand. INSANITY runs back to help, DISCIPLINE becomes
RESISTANCE - they pull the chain out. "Even after I pushed you?"  "You still needed a hand."  "One more round?"
WHICH ONE ARE YOU?

Our design: every character is the same ice white and is told apart by CLOTHES (shirt, trousers, headband / bandana /
cap / spiky hair); a bright desert - blue sky, a blazing sun, red-rock buttes, dunes, cacti and a dead tree - with a dark glowing
quicksand pit and swirling grains, solid neon figures with dark outlines and a perspective follow camera (3D), and the three
name cards as neon title cards.

Real capture: swim 125_06 (stand -> lie flat -> float and swim), get up 140_01, walk 07_01, run 09_01, jump 16_05,
joy 79_69, idle 79_73, two-person pull 18_03. The sitting rest pose is the idle capture with IK.

    python3 stick/quicksand.py --stills [t ...]   -> stick/quicksand/stills.png
    python3 stick/quicksand.py stick/quicksand.mp4 [--silent]
"""
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import hq  # noqa
import brand  # noqa
import track as T  # noqa
import growth as G  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S  # noqa
from money import put, track  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from football import glow_at  # noqa

FPS, SR = 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
MUSIC = "The Escalation.mp3"

RUN, JUMP, SW, GETUP = T.RUN, "016/16_05", "125/125_06", "140/140_01"
WALK, JOY, IDLE, PULL = "007/07_01", "079/79_69", "079/79_73", "018/18_03"
RUN_A, RUN_P, RUN_STRIDE, WALK_STRIDE = T.RUN_A, T.RUN_P, G.RUN_STRIDE, G.WALK_STRIDE
PU_MID, PU_AMP = 2.15, 0.6

# ---------------------------------------------------------------- the world (x along the pit, y up, z into the screen)
PIT_X, PIT_Z, PIT_RX, PIT_RZ = 0.0, 0.0, 900.0, 540.0
Z0 = -100.0                                   # everybody stands along this line
TREE_X = 1010.0
CAMF = 2600.0
PITCH = 0.24

COL = {"DISC": (110, 190, 255), "OBS": (255, 98, 106), "MOT": (255, 206, 84), "MAD": (90, 232, 150)}     # label / card accents only
BODY_W = (238, 242, 252)                                                                                 # everybody is the same ice white
CLOTH = {   # shirt, trousers (None = shorts-free: bare legs), accessory
    "DISC": ((62, 122, 214), (30, 42, 92), "band"),
    "OBS": ((222, 52, 62), (72, 28, 34), "bandana"),
    "MOT": ((250, 192, 44), (96, 72, 40), "cap"),
    "MAD": ((34, 36, 46), (24, 26, 34), "spikes"),
}
X0 = {"DISC": -440.0, "OBS": -170.0, "MOT": 100.0, "MAD": 370.0}
ZZ = {"DISC": -100.0, "OBS": -125.0, "MOT": -95.0, "MAD": -78.0}

# ---------------------------------------------------------------- the story (story seconds; the cards hold story time)
LIT0, LIT1 = 0.15, 1.0
T_FAIL = 1.0
T_SPREAD = 4.0
SWIM0 = 5.7
T_STOMP, T_LAND = 6.3, 7.4
CARDS = [(9.0, 1.0, "MANIA", "OBS"), (12.0, 1.0, "INSANITY", "MAD"), (24.0, 1.0, "RESISTANCE", "DISC")]
T_RUN0, T_RUN1 = 12.35, 13.4
EXIT_T = 14.6
GETUP0, GETUP1 = EXIT_T, EXIT_T + 1.6
WALK0, WALK1 = GETUP1, GETUP1 + 2.2
TURN1 = WALK1 + 0.4
LIE0, LIE1 = TURN1, TURN1 + 1.0
PUSH0, PUSH1 = LIE1, LIE1 + 1.2              # the branch slides across
GRAB_T = PUSH1
MANIA_T = 21.8
DASH0, DASH1 = 21.0, 24.0
PULL0, PULL1 = 25.0, 28.0
SIT_T = 28.2
S_END = 33.2

FIN = {"INS": -1520.0, "RES": -1340.0, "MOT": -1150.0, "OBS": -960.0}     # where they end up
LIE_X = -1250.0
BRANCH_L = 1450.0
MOT_X0 = 100.0
MANIA_X = 215.0

LINES = [   # (t0, t1, who, text)
    (1.0, 2.0, "OBS", "I can jump out."), (2.0, 3.0, "MAD", "Feels like pudding."), (3.0, 4.0, "MOT", "We've got this!"),
    (4.0, 5.4, "DISC", "Slow down. Spread out."), (10.0, 12.0, "MAD", "What if I run?"), (16.0, 17.4, "MOT", "A little help?"),
    (19.9, 21.2, "DISC", "Take hold!"), (21.8, 23.0, "MOT", "I've got you."), (23.0, 24.0, "MAD", "Too heavy..."),
    (24.4, 25.8, "DISC", "Hold on."), (25.8, 27.4, "MAD", "Pull!"), (28.3, 29.5, "OBS", "Even after I pushed you?"),
    (29.5, 31.0, "MOT", "You still needed a hand."), (31.0, 32.2, "MAD", "One more round?"),
]


# ---------------------------------------------------------------- time (cards hold the story)
CARD_V = []


def _build():
    V, Sx = [0.0], [0.0]
    v = s = 0.0
    dt = 1 / 240
    ci, hold = 0, -1.0
    while s < S_END:
        v += dt
        if v >= hold:
            s += dt
            if ci < len(CARDS) and s >= CARDS[ci][0]:
                hold = v + CARDS[ci][1]
                CARD_V.append((v, hold, CARDS[ci][2], CARDS[ci][3]))
                ci += 1
        V.append(v)
        Sx.append(s)
    return V, Sx


_V, _S = _build()
DUR = _V[-1]
NF = int(round(DUR * FPS))


def story(t):
    return float(np.interp(t, _V, _S))


def video_of(s):
    """first video time at which the story clock reaches s (cards before it included)"""
    i = int(np.searchsorted(np.array(_S), s - 1e-9, side="left"))
    return _V[min(i, len(_V) - 1)]


def card_at(t):
    """((name, who), k) if video time t is inside a card, else None"""
    for v0, v1, nm, who in CARD_V:
        if v0 <= t < v1:
            return (nm, who), (t - v0) / (v1 - v0)
    return None


# ---------------------------------------------------------------- poses
def P3(name, t, x, z, h=0.0):
    return pose3(name, t, (x, z), h, S)


def sunk(p, sink):
    return G.grounded(p, -sink)


def idle(s, x, z, h=0.0, sink=0.0):
    return sunk(P3(IDLE, 0.6 + (s * 0.5) % 2.0, x, z, h), sink)


WADE = "079/79_02"


def run_inplace(s, x, z, h=0.0, sink=0.0, rate=1.9):
    """wading through sand: the swimming capture (bent forward, the arms scoop), looped with a crossfade"""
    return sunk(G.loop(WADE, 2.0, 1.4, s * rate * 0.5, (x, z), h, 0.3), sink)


def run_pose(x, z, dist, h=0.0, y=0.0):
    p = G.loop(RUN, RUN_A, RUN_P, dist / RUN_STRIDE * RUN_P + 0.13, (x, z), h, 0.08)
    return G.grounded(p, y)


def walk_pose(x, z, dist, h=0.0):
    return G.grounded(G.loop(WALK, 0.3, 1.2, dist / WALK_STRIDE * 1.2, (x, z), h), 0.0)


def prone(x, z, h, ct=13.0, y=0.0):
    return G.grounded(P3(SW, ct, x, z, h), y)


def lean_about_feet(p, ang, dirx):
    fx = (p["fl"][0] + p["fr"][0]) / 2
    fy = min(p["fl"][1], p["fr"][1])
    ca, sa = math.cos(ang), math.sin(ang)
    out = {}
    for j, v in p.items():
        dx, dy = v[0] - fx, v[1] - fy
        out[j] = np.array([fx + dx * ca + dy * sa * dirx, fy + dy * ca - dx * sa * dirx, v[2]])
    return out


def hands_to(p, targets):
    """two-bone IK: put the named hands (hl / hr) on 3D targets"""
    q = dict(p)
    for h, tgt in targets.items():
        e = "el" if h == "hl" else "er"
        q[e], q[h] = G.ik2(q["neck"], q[e], q[h], np.asarray(tgt, float))
    return q


def sit_ground(x, z, h, breath, lean=0.42):
    """resting on the ground, legs out in front, leaning back on the hands (the idle capture + IK)"""
    p = P3(IDLE, 0.6, x, z, h)
    sg = 1 if math.cos(h) >= 0 else -1
    hip0 = p["hip"].copy()
    p = G.shift(p, dy=24.0 - hip0[1] + 2.0)
    p = G.recline(p, lean * sg)
    p = G.shift(p, dy=1.2 * math.sin(breath * 3.0))
    hip = p["hip"]
    q = dict(p)
    for f, k, dxs in (("fl", "kl", 0.0), ("fr", "kr", 22.0)):
        tgt = np.array([hip[0] + sg * (95.0 + dxs), 3.0, p[f][2]])
        q[k], q[f] = G.ik2(hip, p[k], p[f], tgt)
    for hnd, dzs in (("hl", 0.0), ("hr", 0.0)):
        tgt = np.array([hip[0] - sg * 50.0, 3.0, p[hnd][2]])
        e = "el" if hnd == "hl" else "er"
        q[e], q[hnd] = G.ik2(q["neck"], q[e], q[hnd], tgt)
    return q


# ---------------------------------------------------------------- how deep each one is (sink)
def mot_x(s):
    if s < PULL0:
        return MOT_X0 - 0.0
    u = clamp((s - PULL0) / (PULL1 - PULL0))
    e = clamp(u + 0.055 * math.sin(2 * math.pi * 4 * u) * (1 - u * 0.3))
    return lerp(MOT_X0, FIN["MOT"], smooth(e) * 0.35 + e * 0.65)


def sink_at(x, deep):
    """the sink shrinks toward the pit's edge (x < -PIT_RX is solid ground)"""
    return deep * clamp((x + PIT_RX) / (PIT_RX + MOT_X0))


def mot_deep(s):
    if s < 6.4:
        return lerp(90, 108, clamp(s / 6.4))
    if s < 7.4:
        return lerp(108, 158, smooth(clamp((s - T_LAND + 0.2) / 0.35)))
    return lerp(158, 182, clamp((s - 7.4) / 9.0))


def obs_sink(s):
    if s < T_FAIL:
        return 90.0
    if s < 2.0:
        return 90 - 78 * math.sin(math.pi * (s - 1.0)) ** 0.8 * (1 - 0.15 * (s - 1.0)) + 16 * smooth(prog(s, 1.5, 2.0))
    if s < T_STOMP:
        return lerp(106, 126, prog(s, 2.0, T_STOMP))
    if s < T_LAND:
        return 126.0
    return lerp(126, 168, smooth(prog(s, T_LAND, 9.0))) if s < 9.0 else lerp(168, 196, clamp((s - 9.0) / 12.0))


# ---------------------------------------------------------------- the four
def disc_state(s):
    z = ZZ["DISC"]
    if s < 3.6:
        return idle(s, X0["DISC"], z, 0.0, 90.0 + 4 * prog(s, 0, 4)), "determined", 0
    if s < T_SPREAD:
        h = math.pi * smooth(prog(s, 3.6, T_SPREAD))
        return idle(s, X0["DISC"], z, h, 92.0), "determined", 0
    if s < SWIM0:                                              # lean forward and lie flat on the sand
        k = smooth(prog(s, T_SPREAD, SWIM0))
        p = prone(X0["DISC"], z, math.pi, ct=lerp(4.4, 11.8, k), y=-lerp(92.0, 14.0, k))
        return p, "determined", 0
    if s < EXIT_T:                                             # floats flat and swims, slowly, to the edge
        x = X0["DISC"] - 52.0 * (s - SWIM0)
        p = G.loop(SW, 13.0, 6.0, (s - SWIM0) * 0.5, (x, z), math.pi, 0.3)
        return G.grounded(p, -14.0 - 3 * math.sin(s * 2.0)), "determined", 0
    xe = X0["DISC"] - 52.0 * (EXIT_T - SWIM0)
    if s < GETUP1:                                             # crawls out, gets up
        k = prog(s, GETUP0, GETUP1)
        a = G.grounded(G.loop(SW, 13.0, 6.0, (s - SWIM0) * 0.5, (xe, z), math.pi, 0.3), 0.0)
        b = G.grounded(P3(GETUP, lerp(1.7, 4.6, k), xe, z, math.pi), 0.0)
        return blend3(a, b, smooth(clamp(k / 0.25))), "tired", 0
    if s < WALK1:
        dist = xe - FIN["RES"]
        x = xe - dist * prog(s, WALK0, WALK1)
        return walk_pose(x, z, xe - x, math.pi), "determined", 0
    xw = FIN["RES"]
    if s < TURN1:
        h = math.pi + math.pi * smooth(prog(s, WALK1, TURN1))
        return idle(s, xw, z, h), "determined", 0
    if s < LIE1:                                               # lies down flat on the ground, facing the pit
        k = smooth(prog(s, LIE0, LIE1))
        return prone(xw, z, 0.0, ct=lerp(4.4, 11.8, k), y=0.0), "determined", 0
    jk = 0.0
    x = xw
    if PULL0 <= s < PULL1:
        jk = _jerk(s - PULL0)
        x = xw - 14 * jk
    p = prone(x, z, 0.0, ct=13.0 + 0.5 * math.sin(s * 3.0 * (1.0 if s < PULL0 else 2.0)), y=0.0)
    if s >= SIT_T:
        k = smooth(prog(s, SIT_T + 0.3, SIT_T + 1.3))
        p = blend3(p, sit_ground(xw, z, 0.0, s), k)
    return p, ("tired" if s >= PULL1 else "determined"), 0


def _jerk(s, per=0.75):
    ph = (s / per) % 1.0
    return ph / 0.14 if ph < 0.14 else (1 - ph) / 0.86


def obs_state(s):
    z = ZZ["OBS"]
    x = X0["OBS"]
    if s < T_FAIL:
        return idle(s, x, z, 0.0, 90.0), "determined"
    if s < 2.0:
        k = prog(s, T_FAIL, 2.0)
        ct = lerp(0.95, 1.5, smooth(clamp(k / 0.55)))
        p = P3(JUMP, ct, x, z, 0.0)
        return sunk(p, obs_sink(s)), "determined"
    if s < T_STOMP:
        return run_inplace(s, x + 4 * math.sin(s * 4), z, 0.0, obs_sink(s), 2.0), "determined"
    if s < T_LAND:
        u = s - T_STOMP
        p = G.jump_pose(u, T_LAND - T_STOMP, x, MANIA_X - 40, -126.0, -130.0, 150.0)
        return G.shift(p, dz=z), "shocked"
    if s < MANIA_T:                                            # MANIA: flailing, sinking
        xm = lerp(MANIA_X - 40, MANIA_X, smooth(prog(s, T_LAND, 9.0)))
        return run_inplace(s, xm, z, 0.0, obs_sink(s), 2.6), "shocked"
    return None, "shocked"


def mad_state(s):
    z = ZZ["MAD"]
    x = X0["MAD"]
    if s < T_RUN0 - 0.35:
        h = 0.0
        if s > 9.6:
            h = 0.0
        return idle(s + 1.7, x, z, h, 90.0 + 3 * prog(s, 0, 8)), "smug" if s < 3.0 else "nervous"
    if s < T_RUN0:                                             # crouches and pulls free
        k = smooth(prog(s, T_RUN0 - 0.35, T_RUN0))
        p = P3(JUMP, lerp(0.95, 1.12, k), x, z, 0.0)
        return sunk(p, lerp(92.0, 40.0, k)), "determined"
    if s < T_RUN1:                                             # across the surface, to the tree
        u = prog(s, T_RUN0, T_RUN1)
        xr = lerp(x, TREE_X - 80, smooth(u) * 0.35 + u * 0.65)
        if u < 0.18:
            p = G.jump_pose(u * (T_RUN1 - T_RUN0), 0.5, x, x + 60, -40.0, 0.0, 70.0)
            return G.shift(p, dz=z), "determined"
        return run_pose(xr, z, xr - x, 0.0), "determined"
    if s < DASH0:
        h = math.pi if s > T_RUN1 + 0.5 else 0.0
        return idle(s, TREE_X - 80, z, h), "determined"
    if s < DASH1:                                              # the dash back, around the front of the pit
        u = prog(s, DASH0, DASH1)
        xs = lerp(TREE_X - 80, FIN["INS"] + 40, smooth(u) * 0.2 + u * 0.8)
        zz = z - 220 * math.sin(math.pi * u) ** 0.8
        return run_pose(xs, zz, (TREE_X - 80) - xs, math.pi), "determined"
    x_in = FIN["INS"] + 40
    if s < PULL0 - 0.6:
        return idle(s, x_in, z, 0.0), "determined"
    return None, "determined"


def mot_state(s):
    z = ZZ["MOT"]
    x = MOT_X0
    deep = mot_deep(s)
    if s < 3.0:
        return idle(s, x, z, 0.0, 90.0), "nervous"
    if s < 4.0:
        return sunk(P3(JOY, 0.9 + ((s - 3.0) * 1.0) % 1.6, x, z, 0.0), 92.0), "determined"
    if s < T_STOMP + 0.4:
        return idle(s + 0.6, x, z, 0.0, deep), "nervous"
    if s < 16.0:
        return idle(s, x, z, 0.0, deep), "sad"
    if s < 17.4:                                               # waves for help
        p = idle(s, x, z, 0.0, deep)
        p = hands_to(p, {"hr": (x + 40 + 20 * math.sin(s * 7), p["head"][1] + 70 + 10 * math.sin(s * 5), z)})
        return p, "sad"
    if s < GRAB_T - 0.7:
        return idle(s, x, z, 0.0, deep), "sad"
    if s < PULL0:                                              # turns to the branch, grabs it, grabs MANIA
        h = math.pi * smooth(prog(s, GRAB_T - 0.7, GRAB_T - 0.2))
        p = sunk(P3(IDLE, 0.6 + (s * 0.5) % 2.0, x, z, h), deep)
        tipx = branch_tip(s)
        return p, "determined"
    return None, "determined"


def branch_tip(s):
    if s < PUSH0:
        return -PIT_RX - 120.0
    if s < PUSH1:
        return lerp(-PIT_RX - 120.0, MOT_X0 - 40.0, smooth(prog(s, PUSH0, PUSH1)))
    return mot_x(s) - 40.0


# ---------------------------------------------------------------- the chain (MOTIVATION holds the branch + MANIA) and the pull
def _lie_k(x):
    """how far a rescued one has gone from wading to lying flat: they slide in on their bellies toward the lip"""
    return smooth(clamp((-PIT_RX + 380.0 - x) / 320.0))


def _lie_y(x):
    return -14.0 * clamp((x + PIT_RX + 40.0) / 120.0)


def chain_state(s):
    """from the grab on: MOTIVATION (facing the branch, a hand on it, a hand on MANIA), MANIA behind him"""
    out = {}
    x = mot_x(s)
    z = ZZ["MOT"]
    deep = sink_at(x, mot_deep(s))
    tip = np.array([branch_tip(s), 8.0, ZZ["DISC"] + 12])
    base = lean_about_feet(P3(IDLE, 0.6 + (s * 0.5) % 2.0, x, z, math.pi), 0.30, -1)
    p = sunk(base, deep)
    tg = {"hr": tip + np.array([0.0, 4.0, 0.0])}
    if s >= MANIA_T:
        tg["hl"] = np.array([x + 62.0, 70.0 - deep * 0.45, z])
    p = hands_to(p, tg)
    lk = _lie_k(x)
    if lk > 0:
        p = blend3(p, prone(x, z, math.pi, ct=13.0, y=_lie_y(x)), lk)
    out["MOT"] = p
    mx = x + 118.0
    mdeep = sink_at(mx, 196.0)
    mp = run_inplace(s, mx, ZZ["OBS"], 0.0, mdeep, 2.0 if s < PULL0 else 1.2)
    if s >= MANIA_T:
        mp = hands_to(mp, {"hl": np.array([mx - 56.0, 70.0 - mdeep * 0.3, ZZ["OBS"]])})
    lk = _lie_k(mx)
    if lk > 0:
        mp = blend3(mp, prone(mx, ZZ["OBS"], math.pi, ct=13.0, y=_lie_y(mx)), lk)
    out["OBS"] = mp
    return out


def ins_pull(s):
    """INSANITY crouches behind RESISTANCE and hauls the branch: the real two-person pull capture, hands on the branch"""
    x = FIN["INS"]
    z = ZZ["MAD"]
    jk = _jerk(s - PULL0) if PULL0 <= s < PULL1 else 0.0
    ct = PU_MID + PU_AMP * math.sin(s * 2.0)
    p = P3(PULL, ct, x, z, 0.0)
    p = G.grounded(lean_about_feet(p, 0.62 + 0.14 * jk, -1), 2.0)
    br = np.array([x + 62.0, 22.0, ZZ["DISC"] + 12])
    p = hands_to(p, {"hl": br, "hr": br + np.array([14.0, 0.0, 0.0])})
    return p


def settle_pose(who, s):
    """after the pull: everybody sits, breathing"""
    if who == "MOT":
        x = FIN["MOT"]
        k = smooth(prog(s, SIT_T + 0.5, SIT_T + 1.5))
        a = prone(mot_x(PULL1), ZZ["MOT"], math.pi, ct=13.0)
        a = G.shift(a, dx=FIN["MOT"] - mot_x(PULL1))
        b = sit_ground(x, ZZ["MOT"], 0.0, s + 1.0, 0.38)
        return blend3(a, b, k)
    x = FIN["OBS"]
    k = smooth(prog(s, SIT_T, SIT_T + 1.0))
    a = prone(mot_x(PULL1) + 118.0, ZZ["OBS"], math.pi, ct=13.0)
    a = G.shift(a, dx=FIN["OBS"] - (mot_x(PULL1) + 118.0))
    b = sit_ground(x, ZZ["OBS"], 0.0, s + 2.0, 0.5)
    return blend3(a, b, k)


# ---------------------------------------------------------------- everyone at time s
NAMES = {"DISC": ("DISCIPLINE", "RESISTANCE"), "OBS": ("OBSESSION", "MANIA"), "MOT": ("MOTIVATION", "MOTIVATION"), "MAD": ("MADNESS", "INSANITY")}


def label_of(k, s):
    if k == "DISC":
        return NAMES[k][1] if s >= 24.0 else NAMES[k][0]
    if k == "OBS":
        return "OBSESSION" if s >= SIT_T else (NAMES[k][1] if s >= 9.0 else NAMES[k][0])
    if k == "MAD":
        return NAMES[k][1] if s >= 12.0 else NAMES[k][0]
    return NAMES[k][0]


@lru_cache(maxsize=96)
def chars(s):
    """list of dicts: key, pose, sink-cut?, colour, body colour, expression"""
    out = {}
    dp, de, _ = disc_state(s)
    out["DISC"] = (dp, de)
    if s < MANIA_T:
        op, oe = obs_state(s)
        out["OBS"] = (op, oe)
    mp_, me = mad_state(s)
    if mp_ is not None:
        out["MAD"] = (mp_, me)
    if s < GRAB_T - 0.7:
        pm, mex = mot_state(s)
        out["MOT"] = (pm, mex)
    elif s < PULL1 + 0.3:
        ch = chain_state(s)
        out["MOT"] = (ch["MOT"], "determined")
        out["OBS"] = (ch["OBS"], "shocked")
    else:
        out["MOT"] = (settle_pose("MOT", s), "tired")
        out["OBS"] = (settle_pose("OBS", s), "tired")
    if PULL0 - 0.6 <= s:
        if s < SIT_T + 0.2:
            k = smooth(prog(s, PULL0 - 0.6, PULL0))
            p0 = out["MAD"][0] if "MAD" in out else ins_pull(s)
            out["MAD"] = (blend3(p0, ins_pull(s), k) if s < PULL0 else ins_pull(s), "determined")
        else:
            k = smooth(prog(s, SIT_T + 0.2, SIT_T + 1.0))
            out["MAD"] = (blend3(ins_pull(s), idle(s, FIN["INS"], ZZ["MAD"], 0.0), k), "determined")
        if s >= 30.8:                                          # "One more round?": points at the pit
            p = out["MAD"][0]
            out["MAD"] = (hands_to(p, {"hr": (p["neck"][0] + 120, p["neck"][1] - 20 + 10 * math.sin(s * 4), p["neck"][2])}), "smug")
    return out


def pit_ripples(s):
    """(x, z, strength) for everyone sunk in the sand"""
    r = []
    for k, (p, _) in chars(s).items():
        x, z = float(p["hip"][0]), float(p["hip"][2])
        low = min(v[1] for v in p.values())
        if abs(x - PIT_X) < PIT_RX * math.sqrt(max(0.0, 1 - (((z - PIT_Z) / PIT_RZ) ** 2))) + 10:
            if low < 18:
                r.append((x, z, clamp((18 - low) / 80)))
    return r


# ---------------------------------------------------------------- camera
ALL = ["DISC", "OBS", "MOT", "MAD"]
CAMK = [   # (t, who to frame, x offset, y, zoom multiplier)
    (0.0, ALL, 0.0, 118.0, 1.0), (1.0, ALL, 0.0, 118.0, 1.0), (1.6, ["DISC", "OBS"], 0.0, 125.0, 1.0),
    (2.3, ["MOT", "MAD"], 0.0, 118.0, 1.0), (3.3, ["MOT"], 40.0, 122.0, 0.95), (4.1, ["DISC", "OBS"], 0.0, 118.0, 1.0), (5.7, ["DISC", "OBS"], 0.0, 118.0, 1.0),
    (6.4, ["OBS", "MOT"], -20.0, 125.0, 1.0), (7.6, ["OBS", "MOT"], 0.0, 135.0, 0.95), (8.6, ["OBS", "MOT", "MAD"], 0.0, 118.0, 1.0),
    (10.3, ["OBS", "MOT", "MAD"], 0.0, 112.0, 1.0), (12.2, ["MAD"], 120.0, 112.0, 0.85), (13.1, ["MAD"], 220.0, 118.0, 0.7),
    (13.9, ["MAD"], 30.0, 125.0, 0.95), (14.7, ["DISC"], -120.0, 112.0, 0.9), (16.2, ["DISC", "MOT"], 0.0, 118.0, 1.0),
    (17.4, ["DISC"], 0.0, 120.0, 0.9), (18.6, ["DISC"], 360.0, 108.0, 0.62), (20.3, ["DISC"], 420.0, 105.0, 0.6), (20.9, ["MOT"], -250.0, 105.0, 0.75),
    (21.5, ["MOT", "OBS"], -20.0, 112.0, 0.9), (22.9, ["MOT", "OBS"], -20.0, 112.0, 0.9), (23.4, ["MAD"], -260.0, 118.0, 0.7), (24.1, ["MAD", "DISC"], 0.0, 112.0, 1.0),
    (25.0, ["MAD", "DISC", "MOT"], 0.0, 105.0, 1.0), (26.6, ["MAD", "MOT"], 0.0, 105.0, 1.0), (28.0, ["MOT", "OBS"], -60.0, 112.0, 0.9),
    (29.6, ["DISC", "MOT", "OBS"], 0.0, 112.0, 0.95), (32.0, ["MAD", "DISC", "MOT", "OBS"], 0.0, 115.0, 1.0),
    (34.0, ["MAD", "DISC", "MOT", "OBS"], 0.0, 115.0, 1.0),
]


def _key_cam(s, k):
    t, names, dx, y, zm = k
    ch = chars(s)
    xs = [float(ch[n][0]["hip"][0]) for n in names if n in ch]
    if not xs:
        return 0.0, y, 1.0
    span = max(xs) - min(xs)
    return (min(xs) + max(xs)) / 2 + dx, y, clamp(0.92 * W / (span + 260.0), 0.85, 1.9) * zm


def raw_camera(s):
    i = max(j for j in range(len(CAMK)) if CAMK[j][0] <= s)
    a = _key_cam(s, CAMK[i])
    if i == len(CAMK) - 1:
        return a
    b = _key_cam(s, CAMK[i + 1])
    k = smooth(clamp((s - CAMK[i][0]) / (CAMK[i + 1][0] - CAMK[i][0])))
    return tuple(lerp(a[j], b[j], k) for j in range(3))


def shake(s):
    a = 0.0
    for t0, amp in ((T_LAND, 12.0), (T_FAIL + 0.55, 4.0), (PULL0 + 0.1, 5.0), (PULL0 + 0.85, 5.0), (PULL0 + 1.6, 5.0), (PULL0 + 2.35, 5.0)):
        if s >= t0:
            a += amp * math.exp(-(s - t0) * 8.0)
    return a


def camera(s):
    acc, wsum = np.zeros(3), 0.0
    for k in range(8):
        sk = max(0.0, s - k * 0.05)
        c = raw_camera(sk)
        w = math.exp(-k / 2.6)
        acc += np.array(c) * w
        wsum += w
    tx, ty, zoom = acc / wsum
    sh = shake(s)
    if sh > 0.3:
        rng = np.random.default_rng(int(s * 240))
        tx += rng.uniform(-sh, sh)
        ty += rng.uniform(-sh, sh)
    return PCam((tx, ty, Z0), 0.0, PITCH, CAMF / zoom, CAMF, W, H, 0.6)


# ---------------------------------------------------------------- the desert
def P(cam, x, y, z):
    return cam.pt(np.array([x, y, z], float))


def lerp3(a, b, k):
    return tuple(int(lerp(u, v, k)) for u, v in zip(a, b))


SKY_T, SKY_B = (30, 104, 182), (255, 226, 172)
SAND_NEAR, SAND_FAR = (200, 142, 80), (240, 202, 146)
_R = np.random.default_rng(5)
SPECKS = [(_R.uniform(-3200, 3200), _R.uniform(-700, 1100), _R.uniform(0.6, 2.0)) for _ in range(900)]
BUTTES = [(_R.uniform(0, 2600), _R.uniform(130, 280), _R.uniform(90, 230)) for _ in range(9)]
RIDGE = [(_R.uniform(0, 6.28), _R.uniform(0.6, 1.6), _R.uniform(0.3, 1.0)) for _ in range(6)]
GRAINS = [(_R.uniform(0, 6.283), _R.uniform(0.1, 1.0), _R.uniform(0, 1.0)) for _ in range(420)]
CACTI = [(-1600.0, 760.0, 1.0), (1650.0, 700.0, 1.15), (-2700.0, 1100.0, 1.2), (2500.0, 1000.0, 0.9), (560.0, 1350.0, 1.3), (-700.0, 1600.0, 1.1), (3300.0, 1500.0, 1.0)]
ROCKS = [(-1900.0, 300.0, 90), (1900.0, 240.0, 120), (-380.0, 900.0, 140), (1300.0, 1100.0, 170), (-3000.0, 600.0, 130), (3000.0, 400.0, 100)]
SUNX, SUNY = W * 0.72, H * 0.15


def sky_layer(st, cam, s, lit):
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    k = np.linspace(0, 1, a.shape[0])[:, None, None] ** 1.2
    a[:] = np.array(SKY_T, np.float32) * (1 - k) + np.array(SKY_B, np.float32) * k
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    glow_at(st, [(SUNX, SUNY)], 520, (255, 240, 200), 120, blur=1.0)
    glow_at(st, [(SUNX, SUNY)], 190, (255, 250, 225), 200, blur=0.8)
    ell(d, SUNX, SUNY, 92, 92, (255, 252, 236, 255))
    return cam.pt(np.array([0, 0, 40000.0]))[1]


def mountains(st, cam, s, hy):
    """a far blue range, red-rock buttes with strata, and a low sunlit dune line - so it reads as a desert"""
    d = ImageDraw.Draw(st)
    px = cam.C[0]
    far = lerp3(SKY_B, (150, 110, 120), 0.55)
    pts = [(-20, hy + 4)]
    for xx in range(-20, W + 41, 16):
        wx = xx + px * 0.025
        h = 120 + 70 * math.sin(wx / 210.0) + 46 * math.sin(wx / 97.0 + 1.0) + 30 * math.sin(wx / 53.0)
        pts.append((xx, hy - h * 0.8))
    pts.append((W + 40, hy + 4))
    poly(d, pts, far + (255,))
    for x, hh, ww in BUTTES:                                   # red-rock buttes
        sx = ((x * 1.35 - px * 0.06) % 3000) - 700
        if not -400 < sx < W + 400:
            continue
        top = hy - hh
        body = [(sx - ww * 1.15, hy + 4), (sx - ww * 0.75, top + hh * 0.35), (sx - ww * 0.62, top), (sx + ww * 0.62, top), (sx + ww * 0.8, top + hh * 0.3), (sx + ww * 1.2, hy + 4)]
        poly(d, body, (150, 78, 52, 255))
        poly(d, [(sx - ww * 1.15, hy + 4), (sx - ww * 0.75, top + hh * 0.35), (sx - ww * 0.62, top), (sx - ww * 0.05, top), (sx - ww * 0.05, hy + 4)], (196, 108, 70, 255))
        for j in range(1, 5):                                   # strata
            yb = top + hh * j / 5.2
            line(d, [(sx - ww * (0.62 + 0.55 * j / 5), yb), (sx + ww * (0.62 + 0.55 * j / 5), yb)], (128, 64, 44, 200), max(2, 4))
        poly(d, [(sx - ww * 0.62, top), (sx + ww * 0.62, top), (sx + ww * 0.7, top + 8), (sx - ww * 0.7, top + 8)], (236, 168, 110, 255))
    pts = [(-20, hy + 6)]
    for xx in range(-20, W + 41, 16):
        wx = xx + px * 0.1
        pts.append((xx, hy - 26 - 22 * (0.5 + 0.5 * math.sin(wx / 260.0)) - 8 * math.sin(wx / 70.0)))
    pts.append((W + 40, hy + 6))
    poly(d, pts, lerp3(SAND_FAR, (255, 236, 190), 0.4) + (255,))


def ground(st, cam, s):
    d = ImageDraw.Draw(st)
    zs = [-1500.0 + 41500.0 * (i / 70.0) ** 3.4 for i in range(71)]
    X = 60000.0
    for a, b in zip(zs[:-1], zs[1:]):
        k = clamp((math.log(max(a, -1400) + 1500) - 5.0) / 6.0)
        col = lerp3(SAND_NEAR, SAND_FAR, k ** 0.8)
        poly(d, [P(cam, -X, 0, a), P(cam, X, 0, a), P(cam, X, 0, b + 0.5), P(cam, -X, 0, b + 0.5)], col + (255,))
    # big dunes behind the pit: a sunlit slope, a shaded base, a bright crest
    for j, (z0, am, wl, ph) in enumerate(((1700.0, 200.0, 2300.0, 0.4), (2900.0, 250.0, 3100.0, 2.1), (4700.0, 300.0, 2700.0, 4.0), (7400.0, 340.0, 3600.0, 1.2))):
        xs = np.linspace(-12000, 12000, 90)
        crest = [(x, am * (0.4 + 0.45 * math.sin(x / wl * 6.283 + ph) + 0.2 * math.sin(x / (wl * 0.41) + ph * 2.0)), z0) for x in xs]
        k = clamp((math.log(z0 + 1500) - 5.0) / 6.0)
        base_c = lerp3(SAND_NEAR, SAND_FAR, k ** 0.8)
        poly(d, [P(cam, x, max(y, 5), z) for x, y, z in crest] + [P(cam, 12000, 0, z0), P(cam, -12000, 0, z0)], lerp3(base_c, (255, 228, 176), 0.4) + (255,))
        poly(d, [P(cam, x, max(y, 5) * 0.4, z) for x, y, z in crest] + [P(cam, 12000, 0, z0), P(cam, -12000, 0, z0)], lerp3(base_c, (160, 98, 58), 0.3) + (255,))
        line(d, [P(cam, x, max(y, 5), z) for x, y, z in crest], lerp3(base_c, (255, 244, 210), 0.75) + (255,), max(2, 5 * cam.scale_at(np.array([0, 0, z0]))))
    for x, z, r in SPECKS:                                     # sand specks and wind ripples
        if z > cam.C[2] + 60:
            c = P(cam, x, 0, z)
            if -20 < c[0] < W + 20 and -20 < c[1] < H + 20:
                rr = r * cam.scale_at(np.array([x, 0, z])) * 1.5
                ell(d, c[0], c[1], rr * 2.0, rr * 0.55, (150, 98, 58, 90))


def cactus(d, cam, x, z, sz):
    base = np.array([x, 0, z])
    sc = cam.scale_at(base) * sz
    b = P(cam, x, 0, z)
    cd = (34, 96, 62, 255)
    hi = (86, 160, 100, 255)

    def limb(p0, p1, w):
        line(d, [(b[0] + p0[0] * sc, b[1] - p0[1] * sc), (b[0] + p1[0] * sc, b[1] - p1[1] * sc)], cd, max(2, w * sc))
        line(d, [(b[0] + p0[0] * sc - w * sc * 0.22, b[1] - p0[1] * sc), (b[0] + p1[0] * sc - w * sc * 0.22, b[1] - p1[1] * sc)], hi, max(1, w * sc * 0.28))
    limb((0, 0), (0, 230), 40)
    limb((0, 90), (-60, 90), 24)
    limb((-60, 90), (-60, 170), 24)
    limb((0, 130), (58, 130), 24)
    limb((58, 130), (58, 200), 24)
    ell(d, b[0], b[1], 40 * sc, 9 * sc, (120, 74, 46, 160))


def props(st, cam, s):
    d = ImageDraw.Draw(st)
    for x, z, r in ROCKS:
        c = P(cam, x, 0, z)
        sc = cam.scale_at(np.array([x, 0, z]))
        pts = [(c[0] - r * 1.1 * sc, c[1]), (c[0] - r * 0.7 * sc, c[1] - r * 0.7 * sc), (c[0] - r * 0.1 * sc, c[1] - r * 0.95 * sc), (c[0] + r * 0.6 * sc, c[1] - r * 0.6 * sc), (c[0] + r * 1.1 * sc, c[1])]
        poly(d, pts, (150, 88, 58, 255))
        poly(d, [(c[0] - r * 1.1 * sc, c[1]), (c[0] - r * 0.7 * sc, c[1] - r * 0.7 * sc), (c[0] - r * 0.1 * sc, c[1] - r * 0.95 * sc), (c[0] - r * 0.1 * sc, c[1])], (206, 128, 84, 255))
        ell(d, c[0] + r * 0.25 * sc, c[1], r * 1.2 * sc, r * 0.16 * sc, (110, 66, 40, 120))
    for x, z, sz in sorted(CACTI, key=lambda q: -q[1]):
        cactus(d, cam, x, z, sz)


def haze(st, hy):
    h = H // 4
    y = np.arange(h)[:, None] * 4.0
    al = np.exp(-(((y - hy) / 60.0) ** 2)) * 120
    a = np.zeros((h, W // 4, 4), np.float32)
    a[..., 0], a[..., 1], a[..., 2] = 255, 228, 184
    a[..., 3] = al
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).resize(st.size, Image.BILINEAR))


def tree(st, cam, s):
    d = ImageDraw.Draw(st)
    base = np.array([TREE_X, 0, ZZ["MAD"] + 40])
    sc = cam.scale_at(base)
    segs = [((0, 0), (-8, 120), 13), ((-8, 120), (24, 250), 10), ((-8, 120), (-70, 205), 8), ((24, 250), (64, 330), 7), ((24, 250), (-20, 330), 6),
            ((-70, 205), (-120, 250), 5), ((-70, 205), (-98, 160), 5)]
    for (x0, y0), (x1, y1), w in segs:
        a, b = P(cam, TREE_X + x0, y0, base[2]), P(cam, TREE_X + x1, y1, base[2])
        line(d, [a, b], (46, 30, 24, 255), max(2, w * sc * 1.6))
        line(d, [(a[0] - 2 * sc, a[1]), (b[0] - 2 * sc, b[1])], (130, 96, 70, 255), max(1, w * sc * 0.5))
    ell(d, P(cam, TREE_X, 0, base[2])[0], P(cam, TREE_X, 0, base[2])[1], 80 * sc, 12 * sc, (110, 66, 40, 150))


def ring_pts(cam, cx, cz, rx, rz, y=0.5, n=72, rot=0.0):
    return [P(cam, cx + rx * math.cos(2 * math.pi * i / n + rot), y, cz + rz * math.sin(2 * math.pi * i / n + rot)) for i in range(n)]


def pit(st, cam, s, rip):
    d = ImageDraw.Draw(st)
    # a shadow ring, a raised sunlit lip, then the pit: dark wet sand with a glowing amber heart
    poly(d, ring_pts(cam, PIT_X, PIT_Z, PIT_RX * 1.09, PIT_RZ * 1.12), (150, 96, 56, 255))
    poly(d, ring_pts(cam, PIT_X, PIT_Z, PIT_RX * 1.05, PIT_RZ * 1.075), (246, 214, 160, 255))
    poly(d, ring_pts(cam, PIT_X, PIT_Z, PIT_RX * 1.015, PIT_RZ * 1.03), (104, 62, 34, 255))
    for i in range(14):
        k = i / 13
        col = lerp3((70, 40, 22), (196, 124, 52), k ** 1.3)
        poly(d, ring_pts(cam, PIT_X, PIT_Z, PIT_RX * (1 - 0.8 * k * 0.9), PIT_RZ * (1 - 0.8 * k * 0.9)), col + (255,))
    # swirling grains
    for j, (a, rr, ph) in enumerate(GRAINS):
        ang = a + s * (0.25 + 0.5 * (1 - rr))
        x = PIT_X + PIT_RX * 0.95 * rr * math.cos(ang)
        z = PIT_Z + PIT_RZ * 0.95 * rr * math.sin(ang)
        c = P(cam, x, 1.0, z)
        r = (2.0 + 2.4 * ph) * cam.scale_at(np.array([x, 0, z]))
        ell(d, c[0], c[1], r, r * 0.55, (255, 200, 120, int(40 + 90 * ph)))
    for q in range(6):                                          # slow spiral swirls
        rr = 0.18 + q * 0.14
        pts = []
        for i in range(60):
            t = i / 59
            ang = t * 2.4 + s * 0.35 * (1 - rr) + q * 1.05
            r_ = rr * (0.55 + 0.45 * t)
            pts.append(P(cam, PIT_X + PIT_RX * 0.93 * r_ * math.cos(ang) * 1.12, 1.0, PIT_Z + PIT_RZ * 0.93 * r_ * math.sin(ang) * 1.12))
        line(d, pts, (255, 190, 110, 70), max(1.5, 4 * cam.scale_at(np.array([0, 0, 0]))))
    # the lip, lit
    line(d, ring_pts(cam, PIT_X, PIT_Z, PIT_RX * 1.02, PIT_RZ * 1.04) + [P(cam, PIT_X + PIT_RX * 1.02, 0.5, PIT_Z)], (255, 224, 170, 200), max(2, 5 * cam.scale_at(np.array([0, 0, 0]))))


def ripples(st, cam, s, rip):
    d = ImageDraw.Draw(st)
    for x, z, k in rip:
        for j in range(3):
            u = ((s * 0.9 + j / 3.0 + x * 0.001) % 1.0)
            rx, rz = 45 + 110 * u, 18 + 40 * u
            pts = ring_pts(cam, x, z, rx, rz * 1.4, 1.5, 28)
            line(d, pts + [pts[0]], (255, 214, 150, int(200 * (1 - u) * (0.4 + 0.6 * k))), max(1.5, 3.5 * cam.scale_at(np.array([x, 0, z]))))


def branch(st, cam, s):
    if s < PUSH0 - 0.3:
        return
    tip = branch_tip(s)
    butt = tip - BRANCH_L
    d = ImageDraw.Draw(st)
    z = ZZ["DISC"] + 12
    xs = np.linspace(butt, tip, 40)
    pts = [P(cam, x, 6 + 3 * math.sin(x * 0.012), z) for x in xs]
    sc = cam.scale_at(np.array([tip, 0, z]))
    line(d, pts, (22, 14, 12, 255), max(3, 22 * sc))
    line(d, pts, (150, 106, 70, 255), max(2, 15 * sc))
    line(d, [(p[0], p[1] - 3 * sc) for p in pts], (214, 168, 118, 255), max(1, 4 * sc))
    for fx, dy_, ln in ((0.3, 34, 60), (0.55, 28, 44), (0.8, 30, 50), (0.15, 26, 40)):       # twigs
        x = lerp(butt, tip, fx)
        a, b = P(cam, x, 8, z), P(cam, x + ln, 8 + dy_, z)
        line(d, [a, b], (120, 84, 56, 255), max(1.5, 6 * sc))


# ---------------------------------------------------------------- people
def neon(st, sp, sc, col, bodycol=None):
    G.neon(st, sp, sc, col)


def _dark(c, k):
    return tuple(int(v * k) for v in c)


def clothes(d, sp, sc, key):
    """shirt, sleeves and trousers over the white body (scaled to the zoom)"""
    shirt, pants, _ = CLOTH[key]
    ink = _dark(shirt, 0.55)
    nx, ny = sp["neck"]
    hx, hy = sp["hip"]
    vx, vy = hx - nx, hy - ny
    ln = math.hypot(vx, vy) + 1e-6
    ux, uy = vx / ln, vy / ln
    px, py = -uy, ux
    w = 33 * sc
    for a, m, e in (("hip", "kl", "fl"), ("hip", "kr", "fr")):
        line(d, [sp[a], sp[m], sp[e]], _dark(pants, 0.6) + (255,), 28 * sc + 4)
        line(d, [sp[a], sp[m], sp[e]], pants + (255,), 28 * sc)
    for a, m, e in (("neck", "el", "hl"), ("neck", "er", "hr")):
        line(d, [sp[a], sp[m], sp[e]], ink + (255,), 27 * sc + 4)
        line(d, [sp[a], sp[m], sp[e]], shirt + (255,), 27 * sc)
    q = [(nx + px * w / 2, ny + py * w / 2), (nx - px * w / 2, ny - py * w / 2),
         (hx - px * w * 0.47 + ux * 6 * sc, hy - py * w * 0.47 + uy * 6 * sc), (hx + px * w * 0.47 + ux * 6 * sc, hy + py * w * 0.47 + uy * 6 * sc)]
    poly(d, q, shirt + (255,))
    ell(d, nx, ny, w * 0.5, w * 0.34, shirt + (255,))
    for hnd in ("hl", "hr"):
        ell(d, sp[hnd][0], sp[hnd][1], 12.5 * sc, 12.5 * sc, BODY_W + (255,))


def accessory(d, sp, sc, key, f):
    kind = CLOTH[key][2]
    hx, hy = sp["head"]
    R = 39 * sc
    acc = COL[key]
    if kind in ("band", "bandana"):
        pts = [(hx + R * 0.99 * math.cos(math.radians(a)), hy - R * 0.36 + R * 0.16 * math.sin(math.radians(a))) for a in range(180, 361, 12)]
        pts = [(hx - R * 0.99 + (hx + R * 0.99 - (hx - R * 0.99)) * i / (len(pts) - 1), hy - R * 0.38 + R * 0.10 * math.sin(math.pi * i / (len(pts) - 1)) * 0) for i in range(len(pts))]
        col = (62, 122, 214) if kind == "band" else (222, 52, 62)
        line(d, pts, _dark(col, 0.55) + (255,), 11 * sc + 3)
        line(d, pts, col + (255,), 11 * sc)
        if kind == "bandana":
            bx = hx - f * R * 0.95
            poly(d, [(bx, hy - R * 0.38), (bx - f * R * 0.75, hy - R * 0.72), (bx - f * R * 0.62, hy - R * 0.2)], col + (255,))
    elif kind == "cap":
        col = (250, 192, 44)
        dome = [(hx + R * 1.04 * math.cos(math.radians(a)), hy - R * 0.2 + R * 1.0 * math.sin(math.radians(a))) for a in range(180, 361, 10)]
        poly(d, dome, _dark(col, 0.55) + (255,))
        dome = [(hx + R * 0.98 * math.cos(math.radians(a)), hy - R * 0.22 + R * 0.94 * math.sin(math.radians(a))) for a in range(180, 361, 10)]
        poly(d, dome, col + (255,))
        line(d, [(hx + f * R * 0.35, hy - R * 0.3), (hx + f * R * 1.45, hy - R * 0.22)], _dark(col, 0.55) + (255,), 10 * sc + 3)
        line(d, [(hx + f * R * 0.35, hy - R * 0.3), (hx + f * R * 1.45, hy - R * 0.22)], col + (255,), 10 * sc)
    elif kind == "spikes":
        for i, a in enumerate(range(200, 341, 28)):
            ra = math.radians(a)
            b0 = (hx + R * 0.9 * math.cos(ra - 0.2), hy + R * 0.9 * math.sin(ra - 0.2))
            b1 = (hx + R * 0.9 * math.cos(ra + 0.2), hy + R * 0.9 * math.sin(ra + 0.2))
            tip = (hx + R * (1.65 + 0.2 * (i % 2)) * math.cos(ra), hy + R * (1.65 + 0.2 * (i % 2)) * math.sin(ra))
            poly(d, [b0, tip, b1], (26, 28, 36, 255))


def draw_char(st, cam, key, p, expr, s, lit, bodycol=None, face_on=True):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    g = sc / S
    col = lerp3((200, 206, 224), BODY_W, lit)
    xs = [v[0] for v in sp.values()]
    ys = [v[1] for v in sp.values()]
    pad = 120 * sc + 40
    bb = (int(max(0, (min(xs) - pad)) * K), int(max(0, (min(ys) - pad)) * K), int(min(W, max(xs) + pad) * K), int(min(H, max(ys) + pad) * K))
    if bb[2] - bb[0] < 8 or bb[3] - bb[1] < 8:
        return sp, g
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    glow_at(lay, [sp[j] for j in ("head", "neck", "hip", "hl", "hr", "fl", "fr")], 20 * sc, (255, 255, 255), 60, blur=0.6)
    od = ImageDraw.Draw(lay)
    for a_, b_ in G.BONES:
        line(od, [sp[a_], sp[b_]], (26, 16, 24, 255), 30 * sc * 1.1 + 11)
    ell(od, sp["head"][0], sp["head"][1], 35.5 * sc * 1.1 + 5.5, 35.5 * sc * 1.1 + 5.5, (26, 16, 24, 255))
    for a_, b_ in G.BONES:
        line(od, [sp[a_], sp[b_]], col + (255,), 30 * sc * 1.1)
    figure(lay, sp, sc * 1.1, light=(0.4, -0.9), body=col)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    if lit > 0.5:
        clothes(od, sp, sc * 1.1, key)
    if face_on:
        G.big_face(lay, sp, expr, f, s, g)
    if lit > 0.5:
        accessory(od, sp, sc * 1.1, key, f)
    # under the sand: everything below the surface is cut away
    cy = cam.pt(np.array([p["hip"][0], 9.0, p["hip"][2]]))[1]
    lay.paste((0, 0, 0, 0), (0, int(cy * K), W * K, H * K))
    st.alpha_composite(lay.crop(bb), (bb[0], bb[1]))
    return sp, g


def foreground(st, cam, s):
    """blurred things close to the lens: dark rocks and a cactus along the bottom, drifting motes"""
    lw, lh = st.size[0] // 4, st.size[1] // 4
    q = lw / W
    fg = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(fg)
    zf = cam.C[2] + 380.0
    for x, w, hh in ((-1500, 90, 150), (-420, 70, 110), (700, 110, 190), (1900, 80, 120), (-2600, 100, 160)):
        a = cam.pt(np.array([x - w, 0, zf]))
        b = cam.pt(np.array([x + w, 0, zf]))
        t = cam.pt(np.array([x, hh, zf]))
        if b[0] < -300 or a[0] > W + 300:
            continue
        d.polygon([(a[0] * q, H * q + 20), (a[0] * q, (t[1] + 160) * q), (t[0] * q - 30 * q, t[1] * q), (t[0] * q + 30 * q, t[1] * q + 20 * q), (b[0] * q, (t[1] + 140) * q), (b[0] * q, H * q + 20)], fill=(70, 38, 26, 235))
    fg = fg.filter(ImageFilter.GaussianBlur(7)).resize(st.size, Image.BILINEAR)
    st.alpha_composite(fg)
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for _ in range(26):
        x, y, z = rng.uniform(-2600, 2400), rng.uniform(20, 700), rng.uniform(cam.C[2] + 500, cam.C[2] + 900)
        c = cam.pt(np.array([x + 40 * math.sin(s * 0.6 + x), y + 25 * math.cos(s * 0.4 + y), z]))
        r = 14 * cam.scale_at(np.array([x, y, z]))
        glow_at(st, [c], r, (255, 236, 200), 70, blur=0.9)


def sand_fx(st, cam, s):
    """sand thrown up at the stomp, at the jump out, and the dust of the run"""
    d = ImageDraw.Draw(st)
    evs = [(T_FAIL + 0.55, X0["OBS"], ZZ["OBS"], 90), (T_LAND, MANIA_X - 40, ZZ["OBS"], 190), (T_RUN0 + 0.05, X0["MAD"], ZZ["MAD"], 120),
           (PULL1 - 0.1, -PIT_RX, ZZ["MOT"], 120)]
    for t0, x, z, n in evs:
        u = s - t0
        if not 0 <= u < 0.9:
            continue
        rng = np.random.default_rng(int(t0 * 100))
        for _ in range(n // 2):
            a = rng.uniform(0.3, math.pi - 0.3)
            v = rng.uniform(150, 520)
            qx = x + math.cos(a) * v * u * rng.choice([-1, 1]) * 0.8
            qy = 20 + math.sin(a) * v * u - 900 * u * u
            if qy < 0:
                continue
            c = P(cam, qx, qy, z + rng.uniform(-30, 30))
            r = rng.uniform(2, 5) * cam.scale_at(np.array([qx, qy, z]))
            ell(d, c[0], c[1], r, r, (255, 206, 140, int(230 * (1 - u / 0.9))))
    if T_RUN0 <= s < T_RUN1 + 0.2:                              # dust behind the runner
        x = mad_state(s)[0]["hip"][0] if mad_state(s)[0] is not None else 0
        for k in range(10):
            u = k / 10
            c = P(cam, x - 60 - 90 * u, 14 + 30 * u, ZZ["MAD"])
            r = (12 + 26 * u) * cam.scale_at(np.array([x, 0, ZZ["MAD"]]))
            ell(d, c[0], c[1], r, r * 0.7, (220, 180, 130, int(110 * (1 - u))))
    if DASH0 <= s < DASH1:
        p = chars(s).get("MAD")
        if p is not None:
            x = p[0]["hip"][0]
            z = p[0]["hip"][2]
            for k in range(10):
                u = k / 10
                c = P(cam, x + 60 + 90 * u, 12 + 28 * u, z)
                r = (12 + 26 * u) * cam.scale_at(np.array([x, 0, z]))
                ell(d, c[0], c[1], r, r * 0.7, (226, 186, 140, int(130 * (1 - u))))


# ---------------------------------------------------------------- text and cards
def pill(im, cx, cy, text, col, size=44):
    f = font(BOLD, size)
    d = ImageDraw.Draw(im)
    bb = d.textbbox((0, 0), text, font=f)
    w, h = bb[2] - bb[0] + 44, bb[3] - bb[1] + 30
    x0 = clamp(cx - w / 2, 16, W - w - 16)
    y0 = cy - h / 2
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 22, fill=(8, 8, 22, 230), outline=col + (255,), width=4)
    d.text((x0 + 22 - bb[0], y0 + 15 - bb[1]), text, font=f, fill=(255, 255, 255, 255))


def card_frame(nm, who, k, t):
    base = COL[who]
    bg = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H)[:, None]
    tint = np.array(base, np.float32) / 255.0
    bg[:] = (np.array([6, 7, 14], np.float32)[None, None, :] + 24 * tint[None, None, :] * (1 - yy[..., None]) ** 2)
    im = Image.fromarray(bg.astype(np.uint8)).convert("RGBA")
    pop = hq.pop(k, 0.0, 0.18) if hasattr(hq, "pop") else 1.0
    cam = PCam((0, 125, 0), 0.0, 0.0, CAMF / (3.0 + 0.25 * k), CAMF, W, H, 0.6)
    tt = k * 1.0
    if nm == "MANIA":
        p = G.grounded(P3(JOY, 1.0 + tt * 1.2, 0, 0, -math.pi / 2), 0.0)
        wob = 14 * math.sin(tt * 14)
        p = hands_to(p, {"hl": (p["neck"][0] - 175 + wob, p["head"][1] + 70 - wob, 0.0), "hr": (p["neck"][0] + 175 + wob, p["head"][1] + 70 + wob, 0.0)})
        lg = 26 + 8 * math.sin(tt * 14)
        for f_, k_, sg in (("fl", "kl", -1), ("fr", "kr", 1)):
            tg = np.array([p["hip"][0] + sg * lg * 1.4, 4.0, 0.0])
            p[k_], p[f_] = G.ik2(p["hip"], p[k_], p[f_], tg)
    elif nm == "INSANITY":
        p = G.grounded(G.loop(RUN, RUN_A, RUN_P, tt * 1.4 * RUN_P / 0.742 * 1.8, (0, 0), 0.0, 0.08), 0.0)
        p = G.shift(p, dx=-20)
    else:
        p = G.grounded(G.loop(WALK, 0.3, 1.2, tt * 1.3, (0, 0), 0.0), 0.0)
    col = lerp3((236, 240, 255), base, 1.0)
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    lay = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    ring = cam.pt(np.array([0, 0, 0]))
    glow_at(lay, [(ring[0], ring[1])], 330, col, 90, blur=0.9)
    glow_at(lay, [sp[j] for j in ("head", "neck", "hip", "hl", "hr", "fl", "fr")], 26 * sc, col, 130, blur=0.7)
    od = ImageDraw.Draw(lay)
    for a_, b_ in G.BONES:
        line(od, [sp[a_], sp[b_]], col + (255,), 30 * sc * 1.1 + 12)
    ell(od, sp["head"][0], sp["head"][1], 35.5 * sc * 1.1 + 6, 35.5 * sc * 1.1 + 6, col + (255,))
    figure(lay, sp, sc * 1.1, light=(0.4, -0.9), body=BODY_W)
    clothes(od, sp, sc * 1.1, who)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    face(ImageDraw.Draw(lay), sp, "shocked" if nm in ("MANIA", "INSANITY") else "determined", f, t)
    accessory(od, sp, sc * 1.1, who, f)
    im.alpha_composite(lay.resize((W, H), Image.LANCZOS))
    # the neon word
    d = ImageDraw.Draw(im)
    f = font(BOLD, 190 if nm != "RESISTANCE" else 160)
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.text((W / 2, 390), nm, font=f, fill=col + (255,), anchor="mm", stroke_width=10, stroke_fill=col + (255,))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(26)))
    d.text((W / 2, 390), nm, font=f, fill=(12, 12, 26, 255), anchor="mm", stroke_width=7, stroke_fill=col + (255,))
    a = np.asarray(im.convert("RGB"), np.float32)
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.5, thr=150)
    return Image.fromarray(a).convert("RGBA")


# ---------------------------------------------------------------- the frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.62 + 0.5 * np.exp(-(((_xx - W / 2) / (W * 0.75)) ** 2 + ((_yy - H * 0.6) / (H * 0.6)) ** 2)))[..., None]


def scene(t):
    s = story(t)
    cam = camera(s)
    lit = smooth(prog(s, LIT0, LIT1))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    hy = sky_layer(st, cam, s, lit)
    mountains(st, cam, s, hy)
    G.soften(st, 1.6)
    ground(st, cam, s)
    haze(st, hy)
    props(st, cam, s)
    tree(st, cam, s)
    rip = pit_ripples(s)
    pit(st, cam, s, rip)
    ch = chars(s)
    branch(st, cam, s)
    heads = {}
    order = sorted(ch.keys(), key=lambda k: -float(ch[k][0]["hip"][2]))
    for key in order:
        p, expr = ch[key]
        if min(cam.depth(v) for v in p.values()) < 100:
            continue
        ins = key == "MAD" and s >= 12.0
        sp, g = draw_char(st, cam, key, p, expr, s, lit, bodycol=(14, 12, 26) if ins else None, face_on=not ins)
        heads[key] = (sp["head"], g, COL[key], p)
    ripples(st, cam, s, rip)
    sand_fx(st, cam, s)
    foreground(st, cam, s)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = a * (0.12 + 0.88 * lit)
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.42, thr=170)
    return Image.fromarray(a).convert("RGBA"), heads, s


def overlay(im, heads, s):
    """tags, speech bubbles, titles: drawn once on the blended frame so the text stays sharp"""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    if s < S_END - 1.9:
        PW.spaced(sd, W / 2, 114, "4 MINDSETS vs QUICKSAND", font(BOLD, 60), (30, 14, 8, 255), 3)
        PW.spaced(sd, W / 2, 192, "WHO GETS OUT?" if s < T_SPREAD else "THE HARDER YOU FIGHT, THE FASTER YOU SINK", font(SEMI, 30), (30, 14, 8, 255), 3)
    else:
        PW.spaced(sd, W / 2, 132, "WHICH ONE ARE YOU?", font(BOLD, 76), (30, 14, 8, int(255 * smooth(prog(s, S_END - 1.9, S_END - 1.5)))), 3)
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    im.alpha_composite(sh)
    im.alpha_composite(sh)
    dd = ImageDraw.Draw(im)
    boxes = []
    fnt = font(SEMI, 27)
    for key, ((hx, hy_), g, col, p) in sorted(heads.items(), key=lambda kv: kv[1][0][0]):
        top = float(p["head"][1])
        if 0 < hx < W and 260 < hy_ < H - 40 and top > 6:
            nm = label_of(key, s)
            bb = dd.textbbox((0, 0), nm, font=fnt)
            tw = bb[2] - bb[0] + 22
            x0, y0 = hx - tw / 2, hy_ - 52 - 36 * g
            for bx0, bx1, by0 in boxes:
                if x0 < bx1 + 6 and x0 + tw > bx0 - 6 and abs(y0 - by0) < 40:
                    y0 = by0 - 46
            boxes.append((x0, x0 + tw, y0))
            dd.rounded_rectangle((x0, y0, x0 + tw, y0 + 38), 9, fill=(8, 8, 22, 205), outline=col + (230,), width=2)
            dd.text((x0 + 11 - bb[0], y0 + 6 - bb[1]), nm, font=fnt, fill=col + (255,))
    for t0, t1, who, text in LINES:
        if t0 <= s < t1 and who in heads:
            (hx, hy_), g, col, p = heads[who]
            k = hq.pop(s, t0, 0.2)
            if k > 0.05 and 90 < hx < W - 90:
                pill(im, hx, hy_ - 130 - 44 * g - (46 if any(abs(b[2] - (hy_ - 52 - 36 * g)) < 4 for b in boxes) and False else 0), text, col, 44)
    if s < S_END - 1.9:
        PW.spaced(dd, W / 2, 112, "4 MINDSETS vs QUICKSAND", font(BOLD, 60), (255, 255, 255, 250), 3)
        sub = "WHO GETS OUT?" if s < T_SPREAD else "THE HARDER YOU FIGHT, THE FASTER YOU SINK"
        PW.spaced(dd, W / 2, 190, sub, font(SEMI, 30), (255, 214, 120, 245), 3)
    else:
        al = smooth(prog(s, S_END - 1.9, S_END - 1.5))
        PW.spaced(dd, W / 2, 130, "WHICH ONE ARE YOU?", font(BOLD, 76), (255, 255, 255, int(255 * al)), 3)
    if 17.4 <= s < 19.0:
        al = smooth(prog(s, 17.4, 17.7)) * (1 - smooth(prog(s, 18.7, 19.0)))
        dd.rounded_rectangle((W / 2 - 440, 420, W / 2 + 440, 520), 28, fill=(8, 8, 22, int(200 * al)), outline=(255, 214, 120, int(255 * al)), width=4)
        PW.spaced(dd, W / 2, 470, "WHO DO YOU SAVE?", font(BOLD, 80), (255, 226, 150, int(255 * al)), 4)
    return im


def frame_story(t):
    cd = card_at(t)
    if cd is not None:
        (nm, who), k = cd
        return card_frame(nm, who, k, t), None, story(t)
    return scene(t)


def frame(t):
    if card_at(t) is not None:
        return np.asarray(brand.tag(card_frame(*card_at(t)[0], card_at(t)[1], t)).convert("RGB"))
    ia, _, _ = scene(max(0.0, t - 1 / 120))
    ib, heads, s = scene(t + 1 / 120)
    a = np.asarray(ia.convert("RGB"), np.float32)
    b = np.asarray(ib.convert("RGB"), np.float32)
    im = Image.fromarray(((a + b) / 2).astype(np.uint8)).convert("RGBA")
    im = overlay(im, heads, story(t))
    return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 0.55, fin=0.3, fout=1.6)
    tt = np.arange(n) / SR

    def burst(at, dur, lo, hi, g, seed):
        m = int(dur * SR)
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:m] * env(m, 0.004, dur * 0.85), at, g, 0.0)

    def thud(at, f=58, g=0.6):
        mix_in(out, tone(f, 0.45, (1, 2), a=0.002, d=0.35), at, g, 0.0)
    sq = [T_FAIL + 0.1, T_FAIL + 0.55, T_LAND, T_RUN0, 6.0, 9.5, 14.2, 20.4, 22.0]
    for i, s_ in enumerate(sq):
        burst(video_of(s_), 0.5, 60, 700, 0.55, 100 + i)
    thud(video_of(T_LAND), 52, 0.8)
    burst(video_of(T_LAND), 0.7, 300, 3500, 0.5, 120)
    for c0, cd, nm, _ in CARDS:                                   # the cards: a whoosh in, a hit
        v0 = video_of(c0)
        burst(v0 - 0.05, 0.35, 800, 6000, 0.55, 130 + int(c0))
        thud(v0 + 0.05, 46, 0.9)
        mix_in(out, tone(220, 0.7, (1, 2), a=0.003, d=0.55), v0 + 0.05, 0.12, 0.0)
    burst(video_of(T_RUN0), 1.0, 400, 5000, 0.28, 140)
    burst(video_of(DASH0), 3.0, 300, 4500, 0.22, 141)
    burst(video_of(PUSH0), 1.2, 1200, 5000, 0.35, 142)                # the branch scraping
    for k in range(4):                                            # the heaves
        at = video_of(PULL0 + 0.15 + k * 0.75)
        thud(at, 70, 0.5)
        burst(at, 0.4, 100, 1500, 0.5, 150 + k)
    burst(video_of(PULL0), 3.0, 200, 2500, 0.18, 160)
    burst(video_of(PULL1 - 0.2), 0.5, 80, 800, 0.7, 161)
    out *= np.clip((DUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "quicksand"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.2, 0.9, 1.5, 2.5, 3.5, 4.7, 5.5, 6.9, 7.3, 8.6, 9.0, 10.8, 12.0, 12.8, 13.8, 15.0, 17.0, 18.0, 19.2, 19.8,
              20.6, 21.9, 23.0, 24.0, 25.4, 26.5, 27.6, 28.8, 30.0, 31.5, 33.0, 33.8]
        ts = [float(a) for a in sys.argv[2:]] if len(sys.argv) > 2 else [video_of(x) + 0.001 if x not in (9.0, 12.0, 24.0) else video_of(x) + 0.5 for x in ss]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "quicksand", "stills.png")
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
