#!/usr/bin/env python3
"""DISCIPLINE vs DISTRACTION: 1000 STEPS - in 3D, first person + chase camera.

A floating stone staircase climbs into a violet night sky; gold lanterns every few steps; a gold door at the top.
DISTRACTION (purple, hooded, glowing hands) waits on the top landing and throws temptations down the stairs.
DISCIPLINE (red scarf) climbs and breaks every one with a real move, half the time seen through HIS eyes (his own
arms punch into the lens), half from behind him:
  phone (POV punch) / couch sliding down (hurdle) / NEXT EPISODE (POV kick) / pizza (roundhouse) / 777 slot
  machine (POV punch) / a PARTY door opens beside the stairs (he walks past) / 5 MORE MINUTES alarm (POV push) /
  FEAR + DOUBT grab him: he falls, HAHAHA, he gets up / he sprints /
  the fight on the landing (orbit camera): the last punch knocks DISTRACTION through the gold door.
IT NEVER STOPS. / NEITHER DID HE.

Motion (all CMU): stairs 83_27, power punch 13_17, hurdle 127_25, high kick 113_13, roundhouse 86_08, push 81_06,
trip 104_13 + dive 90_16, get up 140_01, boxing 13_17, knocked back 90_18, point 18_11, laugh 79_70, dance 93_03,
scared 79_73.

    python3 stick/thousand.py --stills [t ...]   -> stick/thousand/stills.png
    python3 stick/thousand.py stick/thousand-steps.mp4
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
import track as TR  # noqa  (the sepia 5 AM flashback)
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S, GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.28                     # while a temptation is in the air (owner: don't rush them)
SPEED_FAST = 1.55                # everything else (owner: faster pace)
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

# ---------------------------------------------------------------- the staircase (x up the stairs, y up, z across)
RISE, RUN = 17.0, 42.0           # the capture's own stairs (83_27)
HALF = 150.0                     # half width of the staircase
THICK = 520.0                    # rock under the steps
STAIR, ST_A, ST_T, ST_LOW0 = "083/83_27", 4.55, 1.3, 9.0    # two steps per cycle; lowest foot at the cycle start
XT = 2100.0                      # the top landing starts here
HT = math.floor(XT / RUN) * RISE
GATE_X = XT + 320.0              # a stone gate on the summit, gold light inside
DOOR_X = GATE_X
D_X = XT + 160.0                 # DISTRACTION stands on the summit, in front of the gate
PARTY = (720.0, -HALF - 120)     # the party door floats beside the stairs (x, z)


def h(x):
    """height of the tread under x"""
    if x >= XT:
        return HT
    return math.floor(x / RUN) * RISE


# ---------------------------------------------------------------- the story (story seconds)
# hero plan: ("climb", t0, t1, x0, x1) or ("move", t0, t1, clip, c0, c1)
PLAN = [
    ("climb", 0.0, 0.7, 0, 60),
    ("move", 0.7, 1.75, "013/13_17", 16.85, 17.9),           # a power punch through the phone (hit at clip 17.4)
    ("climb", 1.75, 2.45, 60, 120),
    ("move", 2.45, 3.4, "127/127_25", 0.35, 1.3),            # hurdle the couch
    ("climb", 3.4, 3.9, 170, 205),
    ("move", 3.9, 5.0, "113/113_13", 7.55, 8.65),            # kick NEXT EPISODE (foot up at 8.05)
    ("climb", 5.0, 5.5, 205, 245),
    ("move", 5.5, 6.6, "086/86_08", 33.35, 34.45),           # roundhouse the pizza (33.9)
    ("climb", 6.6, 7.1, 245, 285),
    ("move", 7.1, 8.15, "013/13_17", 16.85, 17.9),           # a power punch through the slot machine
    ("climb", 8.15, 10.0, 285, 430),                         # walks past the PARTY door
    ("move", 10.0, 11.1, "081/81_06", 1.0, 2.1),             # push the alarm away
    ("climb", 11.1, 12.3, 430, 520),                         # FEAR + DOUBT rise...
    ("fall", 12.3, 13.4, None, None, None),                  # ...grab him: he falls
    ("lie", 13.4, 14.4, None, None, None),
    ("getup", 14.4, 16.0, None, None, None),
    ("climb", 16.0, 19.0, 540, XT - 10),                     # the sprint (fast)
    ("walkon", 19.0, 19.4, None, None, None),                # onto the summit
    ("fight", 19.4, 24.35, None, None, None),
    ("door", 24.35, 26.8, None, None, None),
]
HIT_PHONE, HIT_COUCH, HIT_TV, HIT_PIZZA, HIT_SLOT, HIT_ALARM = 1.25, 2.95, 4.4, 6.05, 7.65, 10.6
HITS = (HIT_PHONE, HIT_TV, HIT_PIZZA, HIT_SLOT, HIT_ALARM)
LABELS = {"phone": "SOCIAL MEDIA", "couch": "LAZINESS", "tv": "BINGE WATCHING", "pizza": "JUNK FOOD", "slot": "GAMBLING",
          "alarm": "OVERSLEEPING"}
S_PARTY0, S_PARTY1 = 8.3, 10.0
S_FEAR0, S_FALL, S_LAUGH0, S_LAUGH1 = 11.1, 12.3, 12.9, 14.4
S_FB = 13.5                       # the flashback is inserted here
S_UP0, S_UP1 = 14.4, 16.0
S_FIGHT = 19.4
# the fight: DISTRACTION hits first, he cracks and catches fire, then jab, cross, high kick (all landing)
F_DHIT, F_CRACK, F_IGNITE, F_J1, F_J2, F_POWER = 19.85, 20.25, 20.95, 21.6, 22.2, 23.0
S_DOOR = 24.35
S_LINE1, S_LINE2 = 25.45, 26.15
S_END = 27.55
X_FALL = 520.0
X_F = XT + 40.0                   # where he stands to fight (on the summit)

PURPLE = (140, 80, 220)


def widen(p, heading=0.0):
    """the captures are side-on: keep knees, feet, elbows and hands at least a body-width apart sideways"""
    lat = np.array([-math.sin(heading), 0.0, math.cos(heading)])
    p = dict(p)
    for l, r, w in (("kl", "kr", 34.0), ("fl", "fr", 40.0), ("el", "er", 44.0), ("hl", "hr", 40.0)):
        dd = float(np.dot(p[l] - p[r], lat))
        if abs(dd) < w * S:
            sg = 1.0 if dd >= 0 else -1.0
            add = (w * S - abs(dd)) / 2
            p[l] = p[l] + lat * sg * add
            p[r] = p[r] - lat * sg * add
    return p


def P3(name, t, pos, heading=0.0, scale=S):
    return widen(pose3(name, t, pos, heading, scale), heading)


def seg_at(s):
    for sg in PLAN:
        if sg[1] <= s < sg[2]:
            return sg
    return PLAN[-1]


def hero_x(s):
    """his position up the stairs"""
    for sg in PLAN:
        if sg[0] == "climb" and sg[1] <= s < sg[2]:
            u = (s - sg[1]) / (sg[2] - sg[1])
            return lerp(sg[3], sg[4], u)
    if s >= S_DOOR:
        return lerp(X_F, GATE_X - 10, smooth(prog(s, S_DOOR, S_DOOR + 2.0)))
    if s >= S_FIGHT:
        return X_F
    if s >= 19.0:
        return lerp(XT - 10, X_F, (s - 19.0) / 0.4)
    last = 0.0
    for sg in PLAN:
        if sg[1] > s:
            break
        if sg[0] == "climb":
            last = sg[4]
    return last


def climb_pose(x):
    cyc = 2 * RUN
    x0 = math.floor(x / cyc) * cyc
    ph = (x - x0) / cyc
    p = P3(STAIR, ST_A + ph * ST_T, (x, 0.0), 0.0, S)
    dy = h(x0) - ST_LOW0
    return {j: v + np.array([0.0, dy, 0.0]) for j, v in p.items()}


def on_floor(p, x):
    """put a pose standing at x on the tread there"""
    dy = h(x)
    return {j: v + np.array([0.0, dy, 0.0]) for j, v in p.items()}


def ground_stairs(p, margin=10.0, w=1.0):
    """move a body so its lowest joint rests on the stairs under it (w = how much)"""
    g = min(v[1] - h(v[0]) for v in p.values())
    dy = (margin - g) * w
    return {j: v + np.array([0.0, dy, 0.0]) for j, v in p.items()}


def tilt(p, hipx):
    """lay a lying body along the slope of the stairs"""
    k = RISE / RUN
    return {j: v + np.array([0.0, (v[0] - hipx) * k, 0.0]) for j, v in p.items()}


def b3(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return blend3(a, b, k)


def _box(t, x=None):
    x = X_F if x is None else x
    return on_floor(P3("013/13_17", t, (x, 0.0), 0.0, S), x)


FIGHT_MOVES = [   # hero: (from, to, clip, [(story s, clip t), ...])
    (S_FIGHT, F_J1 - 0.35, "013/13_17", [(S_FIGHT, 1.2), (F_DHIT, 1.45), (F_J1 - 0.35, 1.6)]),
    (F_J1 - 0.35, F_J1 + 0.3, "013/13_17", [(F_J1 - 0.35, 1.6), (F_J1, 1.95), (F_J1 + 0.3, 2.3)]),          # jab
    (F_J1 + 0.3, F_J2 + 0.4, "013/13_17", [(F_J1 + 0.3, 16.95), (F_J2, 17.4), (F_J2 + 0.4, 17.85)]),       # power cross
    (F_J2 + 0.4, 99.0, "113/113_13", [(F_J2 + 0.4, 7.55), (F_POWER, 8.2), (F_POWER + 0.5, 8.65), (F_POWER + 1.1, 9.3)]),   # high kick
]


def _move_pose(mv, s):
    s0, s1, nm, ks = mv
    ks = np.array(ks)
    t = float(np.interp(s, ks[:, 0], ks[:, 1]))
    return on_floor(P3(nm, t, (X_F, 0.0), 0.0, S), X_F)


def fight_hero(s, react=True):
    for i, mv in enumerate(FIGHT_MOVES):
        if mv[0] <= s < mv[1] or i == len(FIGHT_MOVES) - 1:
            p = _move_pose(mv, s)
            if i and s < mv[0] + 0.12:          # ease out of the last move
                p = b3(_move_pose(FIGHT_MOVES[i - 1], mv[0] - 0.001), p, smooth((s - mv[0]) / 0.12))
            break
    if react and F_DHIT <= s < F_DHIT + 0.6:     # DISTRACTION's punch snaps his head back
        k = 0.6 * (1 - smooth(prog(s, F_DHIT + 0.12, F_DHIT + 0.6)))
        q = on_floor(P3("090/90_18", 0.7 + 0.15 * prog(s, F_DHIT, F_DHIT + 0.3), (X_F, 0.0), 0.0, S), X_F)
        p = b3(p, q, k)
        p = {j: v + np.array([-18.0 * k, 0.0, 0.0]) for j, v in p.items()}
    return p


def hit_part(s):
    p = fight_hero(s, False)
    return "hr" if p["hr"][0] >= p["hl"][0] else "hl"


def raw_hero(s):
    sg = seg_at(s)
    kind = sg[0]
    x = hero_x(s)
    if kind == "climb":
        return climb_pose(x)
    if kind == "move":
        _, t0, t1, nm, c0, c1 = sg
        u = (s - t0) / (t1 - t0)
        return on_floor(P3(nm, lerp(c0, c1, u), (x, 0.0), 0.0, S), x)
    if kind == "fall":
        u = (s - S_FALL) / 1.1
        if u < 0.5:
            p = P3("104/104_13", lerp(0.62, 1.18, u / 0.5), (x, 0.0), 0.0, S)
        else:
            p = P3("090/90_16", lerp(3.3, 3.95, (u - 0.5) / 0.5), (x + 30, 0.0), math.pi, S)
        p = tilt(on_floor(p, x), x)
        return ground_stairs(p, margin=lerp(30, 10, clamp((u - 0.5) / 0.5))) if u >= 0.5 else p
    if kind == "lie":
        return ground_stairs(tilt(on_floor(P3("140/140_01", 1.7, (X_FALL + 40, 0.0), 0.0, S), X_FALL + 40), X_FALL + 40))
    if kind == "getup":
        u = (s - S_UP0) / (S_UP1 - S_UP0)
        p = on_floor(P3("140/140_01", lerp(1.7, 4.6, u), (X_FALL + 40, 0.0), 0.0, S), X_FALL + 40)
        p = tilt(p, X_FALL + 40) if u < 0.6 else b3(tilt(p, X_FALL + 40), p, smooth((u - 0.6) / 0.4))
        return ground_stairs(p)
    if kind == "walkon":
        return on_floor(P3("007/07_01", 0.3 + (s * 1.0) % 1.2, (x, 0.0), 0.0, S), x)
    if kind == "fight":
        return fight_hero(s)
    if x < XT:                # the last steps, then through the gate
        return climb_pose(x)
    return on_floor(P3("007/07_01", 0.3 + ((s - S_DOOR) * 1.0) % 1.2, (x, 0.0), 0.0, S), x)


def hero_pose(s):
    """blend 0.15 s across plan boundaries"""
    p = raw_hero(s)
    for sg in PLAN[1:]:
        t0 = sg[1]
        if sg[0] in ("lie", "getup"):
            continue
        if t0 - 0.15 <= s < t0:
            p = b3(p, raw_hero(t0 + 0.001), smooth((s - (t0 - 0.15)) / 0.15) * 0.5)
        if t0 <= s < t0 + 0.15:
            p = b3(raw_hero(t0 - 0.001), p, 0.5 + 0.5 * smooth((s - t0) / 0.15))
    return p


# ---------------------------------------------------------------- DISTRACTION
def _dis_fight_raw(s, xd):
    """guard / attack / scared, before the hit reactions"""
    if s < F_DHIT + 0.35:
        ks = np.array([(S_FIGHT - 0.8, 1.2), (F_DHIT - 0.35, 8.55), (F_DHIT, 8.9), (F_DHIT + 0.35, 9.25)])
        return on_floor(P3("013/13_17", float(np.interp(s, ks[:, 0], ks[:, 1])), (xd, 0.0), math.pi, S * 1.08), xd)
    guard = on_floor(P3("013/13_17", 1.2 + 0.2 * (1 + math.sin((s - F_DHIT) * 3.0)), (xd, 0.0), math.pi, S * 1.08), xd)
    if s < F_IGNITE - 0.1:
        return b3(on_floor(P3("013/13_17", 9.25, (xd, 0.0), math.pi, S * 1.08), xd), guard, smooth(prog(s, F_DHIT + 0.35, F_DHIT + 0.6)))
    scared = on_floor(P3("079/79_73", 1.2 + (s - F_IGNITE) * 0.9, (xd, 0.0), math.pi, S * 1.08), xd)
    k = smooth(prog(s, F_IGNITE - 0.1, F_IGNITE + 0.15)) * (1 - smooth(prog(s, F_J1 - 0.45, F_J1 - 0.2)))
    return b3(guard, scared, k)


def _chest(p):
    return p["hip"] + (p["neck"] - p["hip"]) * 0.7


def _contact_x():
    """where DISTRACTION must stand so each punch / kick meets his chest (and his punch meets the hero's head)"""
    out = {}
    q = _dis_fight_raw(F_DHIT, 0.0)
    fist = min((q["hl"], q["hr"]), key=lambda v: v[0])
    out["d"] = fight_hero(F_DHIT, False)["head"][0] + 6 - fist[0]
    for nm, th, part in (("j1", F_J1, None), ("j2", F_J2, None), ("k", F_POWER, "fr")):
        tip = fight_hero(th, False)[part or hit_part(th)]
        out[nm] = tip[0] + 8 - _chest(_dis_fight_raw(th, 0.0))[0]
    return out


_CX = {}


def dis_x(s):
    if not _CX:
        _CX.update(_contact_x())
    c = _CX
    ks = np.array([(S_FIGHT - 1.0, D_X), (F_DHIT - 0.35, c["d"]), (F_DHIT + 0.4, c["d"] + 10), (F_IGNITE, c["d"] + 10),
                   (F_IGNITE + 0.3, c["d"] + 40), (F_J1 - 0.3, c["j1"]), (F_J1 + 0.3, c["j1"] + 22), (F_J2 - 0.3, c["j2"]),
                   (F_J2 + 0.35, c["j2"] + 26), (F_POWER - 0.3, c["k"]), (F_POWER, c["k"])])
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


def dis_pose(s):
    x = D_X
    if s < S_FALL:
        return on_floor(P3("018/18_11", 9.2 + 0.4 * math.sin(s * 3.0), (x, 0.0), math.pi, S * 1.08), x)
    if s < S_UP1:
        ct = 1.0 + ((s - S_FALL) * 1.1) % 4.6
        return on_floor(P3("079/79_70", ct, (x, 0.0), math.pi, S * 1.08), x)
    if s < S_FIGHT - 0.8:
        return on_floor(P3("079/79_73", 1.5 + ((s - S_UP1) * 0.8) % 4.0, (x, 0.0), math.pi, S * 1.08), x)
    xd = dis_x(min(s, F_POWER))
    if s < F_POWER:
        p = _dis_fight_raw(s, xd)
        for hit in (F_J1, F_J2):          # each punch knocks him back
            if hit <= s < hit + 0.45:
                q = on_floor(P3("090/90_18", 0.7 + 0.18 * (s - hit) / 0.45, (xd, 0.0), math.pi, S * 1.08), xd)
                p = b3(p, q, 0.8 * (1 - smooth((s - hit) / 0.45)))
        return p
    # the kick: launched backwards off the side of the summit, into the void
    u = s - F_POWER
    p = on_floor(P3("090/90_18", lerp(0.7, 1.45, clamp(u / 0.7)), (xd, 0.0), math.pi, S * 1.08), xd)
    off = np.array([150.0 * min(u, 1.2), 230 * u - 380 * u * u, -480.0 * min(u, 1.6)])
    return {j: v + off for j, v in p.items()}


def dis_hand(s):
    p = dis_pose(s)
    return p["hr"] if p["hr"][1] > p["hl"][1] else p["hl"]


# ---------------------------------------------------------------- temptations (thrown along an arc, broken on the hit)
THROWS = [   # (name, throw time, hit time, part that hits, size, spin)
    ("phone", -0.2, HIT_PHONE, "hr", 115, 0.5),
    ("couch", 1.6, HIT_COUCH, None, 320, 0.0),
    ("tv", 3.0, HIT_TV, "fr", 175, 0.3),
    ("pizza", 4.7, HIT_PIZZA, "fr", 150, 1.0),
    ("slot", 6.3, HIT_SLOT, "hr", 185, 0.2),
    ("alarm", 9.3, HIT_ALARM, "hr", 125, 0.5),
]
_STRIKE = {}


def strike_point(name):
    if name not in _STRIKE:
        nm, t0, th, part, sz, spin = [t for t in THROWS if t[0] == name][0]
        if part is None:          # the couch slides down the stairs under his jump
            x = hero_x(th) + 30
            _STRIKE[name] = np.array([x, h(x) + 40, 0.0])
        else:
            _STRIKE[name] = hero_pose(th)[part] + np.array([sz * 0.42, 0.0, 0.0])
    return _STRIKE[name]


def throw_pos(name, s):
    nm, t0, th, part, sz, spin = [t for t in THROWS if t[0] == name][0]
    hit = strike_point(name)
    if name == "couch":     # slides down the stairs, bumping on each step
        x0 = hit[0] + 700
        u = clamp((s - t0) / (th - t0))
        x = lerp(x0, hit[0], u) - 400 * max(0.0, s - th)
        return np.array([x, h(x) + 40 + 10 * abs(math.sin(x / RUN * math.pi)), 0.0])
    a = dis_hand(t0)
    u = clamp((s - t0) / (th - t0))
    pos = a * (1 - u) + hit * u
    pos[1] += 260 * math.sin(math.pi * u) * (1 - u * 0.3)
    return pos


# ---------------------------------------------------------------- cameras
def look_cam(eye, yaw, pitch, f=760, cy=0.5):
    D = 400.0
    fwd = np.array([math.sin(yaw) * math.cos(pitch), -math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    tgt = np.asarray(eye, float) + fwd * D
    return PCam(tuple(tgt), yaw, pitch, D, f, W, H, cy)


YAW_UP = math.pi / 2           # looking up the stairs (+x)


def pov_cam(s, pitch=None):
    p = hero_pose(s)
    eye = p["head"] + np.array([-38.0, 10.0, 0.0])
    if pitch is None:     # look up the stairs; tip down to the strike as it comes
        k = 0.0
        for th in (HIT_PHONE, HIT_SLOT, HIT_ALARM):
            k = max(k, smooth(prog(s, th - 0.6, th - 0.15)) * (1 - smooth(prog(s, th + 0.3, th + 0.7))))
        pitch = lerp(-0.24, 0.02, k)
    return look_cam(eye, YAW_UP, pitch, f=720)


def chase_cam(s, dist=560, pitch=0.16, yaw_off=0.18, f=1150):
    p = hero_pose(s)
    tgt = (p["hip"][0] + 160, p["hip"][1] + 90, 0.0)
    return PCam(tgt, YAW_UP + yaw_off, pitch, dist, f, W, H, 0.58)


def side_cam(s, yaw=math.pi * 0.98, dist=640, pitch=0.08, f=1250):
    p = hero_pose(s)
    tgt = (p["hip"][0] + 90, p["hip"][1] + 40, 0.0)
    return PCam(tgt, yaw, pitch, dist, f, W, H, 0.55)


SHOTS = [   # (start, kind)
    (0.0, "chase_r"), (1.75, "chase"), (3.75, "side"), (5.0, "front"), (6.75, "chase_l"), (8.2, "chase_party"), (10.0, "side"),
    (11.1, "chase_fear"), (12.85, "laugh"), (14.4, "getup"), (16.0, "chase_fast"), (S_FIGHT, "orbit"), (F_CRACK - 0.1, "powerup"), (F_J1 - 0.45, "combo"),
    (F_POWER + 0.35, "over_edge"), (S_DOOR, "chase_door")]


def shot_at(s):
    cur = SHOTS[0]
    for sh in SHOTS:
        if s >= sh[0]:
            cur = sh
    return cur


def camera(s):
    t0, kind = shot_at(s)
    u = s - t0
    if kind == "chase_r":     # behind him on the right: the stairs and what's coming
        return chase_cam(s, dist=600 - 30 * u, yaw_off=0.42 - 0.06 * u, pitch=0.15, f=1100), False
    if kind == "chase_l":
        return chase_cam(s, dist=600 - 30 * u, yaw_off=-0.45 + 0.06 * u, pitch=0.15, f=1100), False
    if kind == "getup":       # low behind him, the two shadows above
        p = hero_pose(s)
        return PCam((X_FALL + 110, h(X_FALL) + 110, 0.0), YAW_UP + 1.1, 0.16, 640, 1100, W, H, 0.56), False
    if kind == "chase_door":
        return chase_cam(s, dist=520 - 40 * u, yaw_off=0.12, pitch=0.1, f=1050), False
    if kind == "chase":
        return chase_cam(s, dist=600 - 40 * u), False
    if kind == "side":        # level with him, from the side of the stairs
        p = hero_pose(s)
        return PCam((p["hip"][0] + 70, p["hip"][1] + 30, 0.0), math.pi * 1.06 - 0.05 * u, 0.04, 560, 1150, W, H, 0.55), False
    if kind == "front":     # low, from up the stairs, looking down at him
        return chase_cam(s, dist=620 - 30 * u, yaw_off=-0.55 + 0.08 * u, pitch=0.17, f=1150), False
    if kind == "chase_party":     # behind him, turned a little toward the party door
        p = hero_pose(s)
        tgt = (p["hip"][0] + 220, p["hip"][1] + 100, -110.0)
        return PCam(tgt, YAW_UP + 0.22 - 0.1 * u, 0.12, 640, 1100, W, H, 0.58), False
    if kind == "chase_fear":
        return chase_cam(s, dist=520 - 30 * u, yaw_off=-0.25, pitch=0.2), False
    if kind == "laugh":       # close and low on DISTRACTION laughing
        return PCam((D_X, HT + 160, 0.0), YAW_UP - 0.12 - 0.05 * u, -0.1, 430 - 30 * u, 1150, W, H, 0.5), False
    if kind == "pov_up":
        return pov_cam(s, pitch=lerp(-0.7, -0.24, smooth(prog(s, S_UP0, S_UP1)))), True
    if kind == "chase_fast":
        return chase_cam(s, dist=480, yaw_off=0.1 + 0.1 * math.sin(u), pitch=0.12, f=1000), False
    if kind == "orbit":       # side on: the two of them, his punch lands
        mid = ((X_F + dis_x(s)) / 2, HT + 150, 0.0)
        a = lerp(math.pi * 0.2, math.pi * 0.08, smooth(prog(s, S_FIGHT, F_CRACK)))
        return PCam(mid, math.pi + a, 0.06, 470 - 40 * u, 1250, W, H, 0.55), False
    if kind == "powerup":     # low, in front of him: the cracks, the fire
        p = hero_pose(s)
        tgt = (p["hip"][0], p["hip"][1] + 70, 0.0)
        return PCam(tgt, -math.pi / 2 + 1.0 - 0.15 * u, -0.06, 360 - 70 * smooth(clamp(u / 1.2)), 1100, W, H, 0.55), False
    if kind == "combo":       # side on again for the jab, the cross and the kick
        mid = ((X_F + dis_x(min(s, F_POWER))) / 2, HT + 140, 0.0)
        a = lerp(math.pi * 0.1, -math.pi * 0.1, smooth(prog(s, F_J1 - 0.45, F_POWER)))
        dist = 450 - 100 * smooth(prog(s, F_POWER - 0.5, F_POWER))
        return PCam(mid, math.pi + a, 0.05, dist, 1250, W, H, 0.55), False
    if kind == "over_edge":   # over the edge of the summit: he falls into the fog
        hip = dis_pose(s)["hip"]
        xk = dis_x(F_POWER)
        tgt = (xk + 100, max(HT - 260, (HT + hip[1]) / 2), max(-460, (hip[2] - HALF - 90) / 2))
        return PCam(tgt, math.pi * 0.5 + 0.35, 0.95, 820, 1100, W, H, 0.5), False
    return pov_cam(s, pitch=-0.05), True


# ---------------------------------------------------------------- 3D drawing helpers
def clip_poly(pts, cam, near=8.0):
    """Sutherland-Hodgman against the camera's near plane; returns screen points"""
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
            out.append(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * k)
    return [cam.pt(p) for p in out]


def fogc(col, depth, fog=(40, 50, 78), k0=700, k1=4600):
    k = clamp((depth - k0) / (k1 - k0)) * 0.88
    return tuple(int(lerp(c, f_, k)) for c, f_ in zip(col, fog))


def glow_at(st, pts, r, col, al=200, blur=0.6):
    """soft glow, drawn on a small crop at quarter resolution (cheap)"""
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


_STARS = None


def draw_sky(st, cam, s):
    """the night of the mountain reel: navy sky, moon, stars, low-poly ranges with snow caps, a sea of fog below"""
    global _STARS
    fw = cam.fw.copy()
    fh = np.array([fw[0], 0.0, fw[2]])
    fh /= np.linalg.norm(fh) + 1e-9
    hy = cam.pt(cam.C + fh * 1e6)[1]
    hh = H // 8
    yy = (np.arange(hh) * 8.0)[:, None]
    k = np.clip((yy - (hy - 1300)) / 1300, 0, 1)
    a = np.array([7, 10, 20], np.float32) * (1 - k[..., None]) + np.array([30, 40, 66], np.float32) * k[..., None]
    k2 = np.clip((yy - hy) / 300, 0, 1)
    a = a * (1 - k2[..., None]) + np.array([40, 50, 78], np.float32) * k2[..., None]
    a = np.repeat(a, W // 8, axis=1)
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    if _STARS is None:
        rng = np.random.default_rng(4)
        v = rng.normal(size=(420, 3))
        v[:, 1] = np.abs(v[:, 1]) + 0.05
        _STARS = v / np.linalg.norm(v, axis=1)[:, None]
    for v in _STARS:
        if np.dot(v, cam.fw) < 0.2:
            continue
        x, y = cam.pt(cam.C + v * 1e6)
        if 0 <= x < W and 0 <= y < hy - 60:
            r = 0.7 + 1.4 * abs(v[0] * 7 % 1)
            ell(d, x, y, r, r, (236, 240, 255, int(110 + 120 * abs(math.sin(v[2] * 50 + s * 2)))))
    mv = np.array([0.75, 0.42, 0.5])
    mv /= np.linalg.norm(mv)
    if np.dot(mv, cam.fw) > 0.3:       # the moon
        mx, my = cam.pt(cam.C + mv * 1e6)
        glow_at(st, [(mx, my)], 170, (190, 205, 255), 60, blur=0.4)
        ell(d, mx, my, 48, 48, (238, 242, 252, 255))
    # far ranges: low-poly peaks with snow caps, sliding with the camera's turn
    yawp = math.atan2(cam.fw[0], cam.fw[2])
    for layer, (par, base, amp, col, seed) in enumerate(((900, 40, 330, (30, 38, 62), 3), (1500, 110, 240, (40, 50, 80), 5))):
        rng = np.random.default_rng(seed)
        hs = rng.uniform(0.25, 1.0, 64)
        off = yawp * par
        pts = []
        peaks = []
        for i in range(-2, 16):
            j = i + int(off // 90)
            x = i * 90 - (off % 90)
            hgt = hs[j % 64] * amp
            y = hy + base - hgt
            pts.append((x, y))
            if hs[j % 64] > 0.6:
                peaks.append((x, y, hgt))
        poly(d, pts + [(W + 300, H + 300), (-300, H + 300)], col + (255,))
        for x, y, hgt in peaks:      # snow caps
            w_ = 26 + hgt * 0.06
            poly(d, [(x, y), (x + w_, y + w_ * 0.9), (x + w_ * 0.4, y + w_ * 0.7), (x - w_ * 0.2, y + w_ * 1.0), (x - w_, y + w_ * 0.9)],
                 tuple(int(c * 0.5 + 105) for c in col) + (255,))
    # the fog sea below (low res)
    q = 8
    cl = Image.new("RGBA", (W * K // q, H * K // q), (60, 70, 100, 0))
    cd = ImageDraw.Draw(cl)
    for i in range(16):
        x = (i * 100 - yawp * 700) % (W + 300) - 150
        y = hy + 180 + 60 * math.sin(i * 2.1) + (i % 3) * 50
        cd.ellipse(((x - 240) * K / q, (y - 60) * K / q, (x + 240) * K / q, (y + 60) * K / q), (70, 82, 112, 150))
    st.alpha_composite(cl.filter(ImageFilter.GaussianBlur(18 * K / q)).resize(st.size, Image.BILINEAR))


def _shade(col, k):
    return tuple(int(clamp(c * k / 255) * 255) for c in col)


def stair_faces(cam, x_from, x_to):
    """(depth, pts3d, colour) for every visible face: stone steps with snow, low-poly rock sides"""
    faces = []
    n0, n1 = int(math.floor(x_from / RUN)), int(math.ceil(min(x_to, XT) / RUN))
    for n in range(n0, n1):
        x0, x1 = n * RUN, (n + 1) * RUN
        y = n * RISE
        if x1 > XT:
            break
        jit = 1.0 + 0.08 * math.sin(n * 12.9898)
        faces.append(([(x0, y, -HALF), (x1, y, -HALF), (x1, y, HALF), (x0, y, HALF)], _shade((176, 184, 204), jit)))
        if cam.C[0] < x1:
            faces.append(([(x1, y, -HALF), (x1, y + RISE, -HALF), (x1, y + RISE, HALF), (x1, y, HALF)], _shade((84, 92, 116), jit)))
        for side in (-HALF, HALF):
            if (cam.C[2] - side) * side > 0:
                # the rock under each step, split in two facets with their own light
                sh1 = 0.85 + 0.3 * abs(math.sin(n * 3.7 + side))
                sh2 = 0.85 + 0.3 * abs(math.sin(n * 5.3 - side))
                faces.append(([(x0, y, side), (x1, y, side), (x0, y - THICK, side)], _shade((62, 70, 92), sh1)))
                faces.append(([(x1, y, side), (x1, y - THICK + RISE, side), (x0, y - THICK, side)], _shade((56, 63, 84), sh2)))
    # the summit: a rock plateau
    L0, L1, Z = XT, XT + 420, HALF + 90
    faces.append(([(L0, HT, -Z), (L1, HT, -Z), (L1, HT, Z), (L0, HT, Z)], (168, 176, 198)))
    for side in (-Z, Z):
        if (cam.C[2] - side) * side > 0:
            faces.append(([(L0, HT, side), (L1, HT, side), (L1, HT - THICK * 1.5, side)], (70, 78, 100)))
            faces.append(([(L0, HT, side), (L1, HT - THICK * 1.5, side), (L0, HT - THICK * 1.5, side)], (60, 67, 88)))
    if cam.C[0] < L0:
        faces.append(([(L0, HT, -Z), (L0, HT - THICK, -Z), (L0, HT - THICK, Z), (L0, HT, Z)], (78, 86, 110)))
    return [(cam.depth(np.mean(np.array(pts), axis=0)), pts, col) for pts, col in faces]


def lanterns(cam, x_from, x_to):
    out = []
    every = 8 * RUN
    for i in range(int(x_from // every), int(min(x_to, XT) // every) + 1):
        x = i * every + RUN * 0.5
        for side in (-HALF - 14, HALF + 14):
            base = np.array([x, h(x), side])
            out.append((cam.depth(base), "lantern", base))
    return out


def draw_lantern(st, d, cam, base, s):
    """a stone post with a small warm flame"""
    top = base + np.array([0, 120.0, 0])
    if cam.depth(base) < 10 or cam.depth(top) < 10:
        return
    a, b = cam.pt(base), cam.pt(top)
    if max(a[0], b[0]) < -200 or min(a[0], b[0]) > W + 200 or max(a[1], b[1]) < -200 or min(a[1], b[1]) > H + 200:
        return
    sc = cam.scale_at(top)
    dep = cam.depth(top)
    line(d, [a, b], fogc((44, 48, 60), dep), max(1.5, 16 * sc))
    rrect(d, (b[0] - 13 * sc, b[1] - 6 * sc, b[0] + 13 * sc, b[1] + 6 * sc), max(1, 3 * sc), fogc((70, 74, 88), dep) + (255,))
    r = 12 * sc
    fl = 1 + 0.15 * math.sin(s * 17 + base[0])
    glow_at(st, [(b[0], b[1] - 12 * sc)], r * 5, (255, 170, 80), 55, blur=0.4)
    ell(d, b[0], b[1] - 14 * sc * fl, r * 0.55, r * 0.9 * fl, (255, 200, 110, 255))
    ell(d, b[0], b[1] - 11 * sc, r * 0.3, r * 0.45, (255, 246, 210, 255))


def draw_door(st, d, cam, s):
    """the stone gate on the summit; gold light pours out once DISTRACTION is gone"""
    open_ = smooth(prog(s, F_POWER + 0.5, F_POWER + 1.2))
    x = GATE_X
    w_, ht, pw = 150.0, 330.0, 46.0
    sc = cam.scale_at((x, HT + 160, 0))
    inner = clip_poly([(x, HT, -w_ / 2), (x, HT + ht, -w_ / 2), (x, HT + ht, w_ / 2), (x, HT, w_ / 2)], cam)
    if len(inner) >= 3:
        cx = sum(p[0] for p in inner) / len(inner)
        cy = sum(p[1] for p in inner) / len(inner)
        for r, al in ((620, 25 + 80 * open_), (330, 50 + 110 * open_), (180, 80 + 120 * open_)):
            glow_at(st, [(cx, cy)], r * sc * (0.6 + 0.7 * open_), (255, 196, 100), min(255, al), blur=0.5)
        poly(d, inner, (255, 226, 150, 255) if open_ > 0.3 else (210, 160, 80, 255))
        for j in range(5):     # light rays inside
            k = (j + 0.5) / 5
            poly(d, clip_poly([(x - 1, HT, -w_ / 2 + w_ * (k - 0.06)), (x - 1, HT + ht, -w_ / 2 + w_ * (k - 0.02)),
                               (x - 1, HT + ht, -w_ / 2 + w_ * (k + 0.02)), (x - 1, HT, -w_ / 2 + w_ * (k + 0.06))], cam),
                 (255, 250, 230, int(60 + 120 * open_)))
    for zc in (-w_ / 2 - pw / 2, w_ / 2 + pw / 2):     # two pillars and the lintel
        for face_ in ([(x, HT, zc - pw / 2), (x, HT + ht, zc - pw / 2), (x, HT + ht, zc + pw / 2), (x, HT, zc + pw / 2)],):
            pts = clip_poly(face_, cam)
            if len(pts) >= 3:
                poly(d, pts, fogc((92, 98, 118), cam.depth((x, HT + ht / 2, zc))) + (255,))
                line(d, [pts[0], pts[1]], (130, 136, 156, 255), max(1, 3 * sc))
    lt = clip_poly([(x, HT + ht, -w_ / 2 - pw - 20), (x, HT + ht + 60, -w_ / 2 - pw - 20), (x, HT + ht + 60, w_ / 2 + pw + 20),
                    (x, HT + ht, w_ / 2 + pw + 20)], cam)
    if len(lt) >= 3:
        poly(d, lt, (104, 110, 132, 255))
        poly(d, clip_poly([(x, HT + ht + 60, -w_ / 2 - pw - 20), (x, HT + ht + 72, -w_ / 2 - pw - 20), (x, HT + ht + 72, w_ / 2 + pw + 20),
                           (x, HT + ht + 60, w_ / 2 + pw + 20)], cam), (232, 238, 250, 255))


# ---------------------------------------------------------------- characters
def scarf(d, p2, sc, f=1, t=0.0):
    nx, ny = p2["neck"]
    ell(d, nx, ny + 2, 21 * sc, 11 * sc, (214, 44, 44, 255))
    wv = 8 * sc * math.sin(t * 14)
    poly(d, [(nx, ny), (nx - f * 54 * sc, ny + 20 * sc + wv), (nx - f * 40 * sc, ny + 40 * sc + wv)], (214, 44, 44, 255))


def crack_amt(s):
    return smooth(prog(s, F_CRACK, F_IGNITE)) * (1 - 0.6 * smooth(prog(s, S_DOOR + 0.8, S_DOOR + 1.8)))


def fire_amt(s):
    return smooth(prog(s, F_IGNITE - 0.08, F_IGNITE + 0.2)) * (1 - 0.7 * smooth(prog(s, S_DOOR + 0.8, S_DOOR + 1.8)))


_CRK = None


def _crack_lines():
    """fixed jagged cracks per bone (u along the bone, sideways jitter), with branches"""
    global _CRK
    if _CRK is None:
        rng = np.random.default_rng(23)
        _CRK = []
        for a, b in (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"),
                     ("neck", "er"), ("er", "hr"), ("neck", "hip")):
            pts = [(u, rng.uniform(-1, 1) * 7) for u in np.linspace(0.05, 0.95, 7)]
            _CRK.append((a, b, pts))
            for _ in range(2):
                i = int(rng.integers(1, 6))
                u0, j0 = pts[i]
                sg = 1 if rng.uniform() < 0.5 else -1
                _CRK.append((a, b, [(u0, j0), (u0 + rng.uniform(0.04, 0.1), j0 + sg * rng.uniform(8, 14)),
                                    (u0 + rng.uniform(0.1, 0.18), j0 + sg * rng.uniform(15, 22))]))
    return _CRK


def fire_cracks(st, sp, sc, s, k):
    d = ImageDraw.Draw(st)
    segs = []
    for a, b, pts in _crack_lines():
        (ax, ay), (bx, by) = sp[a], sp[b]
        L = math.hypot(bx - ax, by - ay) + 1e-6
        nx, ny = -(by - ay) / L, (bx - ax) / L
        n = max(2, int(round(len(pts) * min(1.0, k * 1.3))))
        segs.append([(ax + (bx - ax) * u + nx * j * sc, ay + (by - ay) * u + ny * j * sc) for u, j in pts[:n]])
    hx, hy = sp["head"]
    if k > 0.5:
        segs.append([(hx - 14 * sc, hy - 24 * sc), (hx - 4 * sc, hy - 10 * sc), (hx - 10 * sc, hy + 2 * sc), (hx - 2 * sc, hy + 12 * sc)])
        segs.append([(hx + 16 * sc, hy - 18 * sc), (hx + 8 * sc, hy - 6 * sc)])
    pulse = 0.8 + 0.2 * math.sin(s * 13)
    glow_at(st, [p_ for pts in segs for p_ in pts[::2]], 12 * sc, (255, 110, 20), int(150 * k * pulse), blur=0.7)
    for pts in segs:
        line(d, pts, (120, 20, 6, int(255 * k)), max(1.5, 5.0 * sc))
        line(d, pts, (255, 120, 20, int(255 * k)), max(1.2, 3.0 * sc))
        line(d, pts, (255, 236, 150, int(255 * k)), max(0.8, 1.2 * sc))


def _flame(d, x, y, r, col, a, lean=0.0):
    """a teardrop flame tongue, point up"""
    pts = [(x + lean * r * 1.6, y - r * 2.6)]
    for ang in np.linspace(-0.25, math.pi + 0.25, 9):
        pts.append((x + math.cos(ang) * r, y + math.sin(ang) * r * 0.9))
    poly(d, pts, col + (int(a),))


FIRE_BONES = (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"),
              ("neck", "er"), ("er", "hr"), ("head", "neck"))


def flames(st, sp, sc, s, amt, back=True, burst=0.0):
    """fire climbing off his body: big soft tongues behind, small bright ones in front"""
    if back:
        glow_at(st, [sp["hip"], sp["neck"], sp["head"]], (95 + 60 * burst) * sc, (255, 90, 10), int(120 * amt), blur=0.7)
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3 if back else 4)
    n = 46 if back else 30
    for i in range(n):
        a, b = FIRE_BONES[int(rng.integers(0, len(FIRE_BONES)))]
        u = rng.uniform(0.0, 1.0)
        ph = (s * (1.7 if back else 2.3) + rng.uniform()) % 1.0
        (ax, ay), (bx, by) = sp[a], sp[b]
        x = ax + (bx - ax) * u + rng.normal(0, 8) * sc + 9 * sc * math.sin(s * 7 + i)
        y = ay + (by - ay) * u - ph * (95 if back else 60) * sc * (1 + burst)
        r = (1 - ph) ** 0.7 * (15 if back else 8) * sc * (1 + 0.6 * burst) * rng.uniform(0.7, 1.3)
        if r < 0.8:
            continue
        col = (255, 236, 140) if ph < 0.25 else ((255, 150, 30) if ph < 0.55 else (220, 60, 20))
        if back and ph > 0.75:
            col = (60, 36, 40)
        _flame(d, x, y, r, col, 230 * amt * (1 - ph * 0.6), lean=0.25 * math.sin(s * 5 + i))


def draw_hero(st, cam, p, s, expr="determined"):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    f = cam.facing(0.0)
    ck, fa = crack_amt(s), fire_amt(s)
    burst = max(0.0, 1 - abs(s - F_IGNITE - 0.1) / 0.35)
    if fa > 0:
        flames(st, sp, sc, s, fa, True, burst)
    body = tuple(int(lerp(c, w, ck)) for c, w in zip((255, 255, 255), (255, 226, 200)))
    figure(st, sp, sc, light=(0.4, -0.9), body=body)
    d = ImageDraw.Draw(st)
    if np.dot(np.array([1.0, 0.0, 0.0]), cam.fw) < 0.55 or s >= S_FALL and s < S_UP1:   # no face when seen from behind
        face(d, sp, expr, f, s)
    scarf(d, sp, sc, f, s)
    if ck > 0:
        fire_cracks(st, sp, sc, s, ck)
    if fa > 0:
        flames(st, sp, sc, s, fa, False, burst)
    return sp, sc


def draw_dis(st, cam, p, s, expr="smug", a=1.0):
    sp = cam.pose(p)
    sc = S * 1.08 * cam.scale_at(p["hip"])
    f = cam.facing(math.pi)
    glow_at(st, [sp["hip"], sp["neck"]], 80 * sc, PURPLE, int(55 * a))
    figure(st, sp, sc, light=(0.4, -0.9), body=(176, 150, 222), alpha=a)
    d = ImageDraw.Draw(st)
    hx, hy = sp["head"]
    nx, ny = sp["neck"]
    an = math.atan2(hy - ny, hx - nx)
    r = 34 * sc
    pts = [(hx + math.cos(an + u) * r * 1.16, hy + math.sin(an + u) * r * 1.16) for u in np.linspace(-1.5, 1.5, 14)]
    poly(d, pts + [(hx - math.cos(an) * r * 0.2, hy - math.sin(an) * r * 0.2)], (86, 54, 136, int(255 * a)))
    face(d, sp, expr, f, s)
    glow_at(st, [sp["hl"], sp["hr"]], 30 * sc, (210, 130, 255), int(230 * a))
    if a < 1:     # dissolving into purple smoke
        rng = np.random.default_rng(int(s * 30))
        js = list(sp.values())
        for _ in range(60):
            j = js[rng.integers(0, len(js))]
            rr = rng.uniform(4, 14) * sc
            ell(d, j[0] + rng.normal(0, 40 * sc), j[1] + rng.normal(0, 40 * sc) - (1 - a) * 120 * sc, rr, rr, (180, 110, 255, int(min(255, 200 * (1 - a) * a * 4))))
    return sp, sc


def draw_shadow(st, cam, p, s, a=1.0, nm=""):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    glow_at(st, [sp["hip"], sp["neck"]], 90 * sc, (110, 40, 180), int(130 * a))
    figure(st, sp, sc, light=(0.4, -0.9), body=(36, 26, 64), alpha=a)
    d = ImageDraw.Draw(st)
    hx, hy = sp["head"]
    for dx in (-9, 9):
        ell(d, hx + dx * sc, hy, 4.5 * sc, 5.5 * sc, (220, 110, 255, int(255 * a)))
    if nm:
        PW.spaced(d, hx * K, (hy - 70 * sc) * K, nm, font(SEMI, max(8, int(min(30, 26 * sc) * K))), (200, 150, 255, int(255 * a)), 4)


def pov_limbs(st, cam, p, s, near=14.0):
    """his own arms (and a kicking leg) in front of the lens"""
    d = ImageDraw.Draw(st)
    segs = [("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr")]
    items = []
    for a, b in segs:
        A, B = np.asarray(p[a], float), np.asarray(p[b], float)
        da, db = cam.depth(A), cam.depth(B)
        if da < near and db < near:
            continue
        if da < near:
            A = A + (B - A) * (near - da) / (db - da)
        if db < near:
            B = B + (A - B) * (near - db) / (da - db)
        items.append((-(cam.depth(A) + cam.depth(B)) / 2, A, B, b))
    items.sort(key=lambda q: q[0])
    for _, A, B, end in items:
        pa, pb = cam.pt(A), cam.pt(B)
        wa = 10.5 * S * cam.scale_at(A)
        wb = 10.5 * S * cam.scale_at(B)

        def quad(wa_, wb_):
            dx, dy = pb[0] - pa[0], pb[1] - pa[1]
            L = math.hypot(dx, dy) + 1e-6
            nx, ny = -dy / L, dx / L
            return [(pa[0] + nx * wa_, pa[1] + ny * wa_), (pb[0] + nx * wb_, pb[1] + ny * wb_), (pb[0] - nx * wb_, pb[1] - ny * wb_),
                    (pa[0] - nx * wa_, pa[1] - ny * wa_)]
        poly(d, quad(wa + 4, wb + 4), (24, 22, 30, 255))
        ell(d, pb[0], pb[1], wb + 4, wb + 4, (24, 22, 30, 255))
        poly(d, quad(wa, wb), (242, 242, 246, 255))
        ell(d, pb[0], pb[1], wb, wb, (242, 242, 246, 255))
        poly(d, quad(wa * 0.35, wb * 0.35), (255, 255, 255, 255))
        if end in ("hl", "hr"):     # the fist, with a red hand wrap
            r = wb * 1.25
            dx, dy = pb[0] - pa[0], pb[1] - pa[1]
            L = math.hypot(dx, dy) + 1e-6
            ux, uy = dx / L, dy / L
            wx, wy = pb[0] - ux * r * 0.9, pb[1] - uy * r * 0.9
            ell(d, pb[0], pb[1], r + 4, r + 4, (24, 22, 30, 255))
            ell(d, pb[0], pb[1], r, r, (240, 240, 244, 255))
            line(d, [(wx - uy * r, wy + ux * r), (wx + uy * r, wy - ux * r)], (200, 40, 44, 255), r * 0.55)
            for kk in (-0.45, 0.0, 0.45):     # knuckles
                kx, ky = pb[0] + ux * r * 0.55 - uy * r * kk, pb[1] + uy * r * 0.55 + ux * r * kk
                ell(d, kx, ky, r * 0.12, r * 0.12, (190, 190, 200, 255))
    wv = 18 * math.sin(s * 11)      # the end of his red scarf, flapping at the bottom of the frame
    poly(d, [(-20, H - 160 + wv), (180, H - 60), (90, H + 40), (-20, H + 40)], (200, 36, 40, 255))
    poly(d, [(-20, H - 160 + wv), (180, H - 60), (150, H - 50), (-20, H - 120 + wv)], (236, 70, 70, 255))


# ---------------------------------------------------------------- the temptation sprites
_SPR = {}


def sprite(name):
    if name in _SPR:
        return _SPR[name]
    B = 400
    im = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if name == "phone":
        d.rounded_rectangle((120, 40, 280, 360), 26, (16, 16, 22, 255))
        d.rounded_rectangle((130, 54, 270, 346), 18, (70, 130, 255, 255))
        d.rounded_rectangle((140, 110, 260, 170), 12, (250, 250, 255, 255))
        d.text((152, 122), "1 NEW", font=font(BOLD, 22), fill=(20, 20, 30))
        d.text((152, 144), "MESSAGE", font=font(BOLD, 16), fill=(20, 20, 30))
        d.ellipse((246, 70, 276, 100), (240, 50, 60, 255))
    elif name == "couch":
        d.rounded_rectangle((20, 150, 380, 300), 30, (170, 60, 76, 255))
        d.rounded_rectangle((60, 90, 340, 200), 24, (190, 74, 90, 255))
        d.rounded_rectangle((10, 130, 70, 320), 20, (140, 48, 62, 255))
        d.rounded_rectangle((330, 130, 390, 320), 20, (140, 48, 62, 255))
        d.rounded_rectangle((80, 200, 200, 250), 14, (214, 104, 118, 255))
        d.rounded_rectangle((200, 200, 320, 250), 14, (214, 104, 118, 255))
    elif name == "tv":
        d.rounded_rectangle((20, 70, 380, 320), 18, (12, 12, 18, 255))
        d.rounded_rectangle((34, 84, 366, 306), 12, (24, 34, 90, 255))
        PW.spaced(d, 200, 112, "NEXT EPISODE", font(BOLD, 34), (255, 255, 255, 255), 3)
        d.polygon([(178, 170), (178, 240), (238, 205)], (240, 50, 60, 255))
        PW.spaced(d, 200, 262, "PLAYING IN 5", font(BOLD, 22), (200, 200, 220, 255), 2)
    elif name == "pizza":
        d.polygon([(200, 40), (60, 340), (340, 340)], (240, 186, 70, 255))
        d.rounded_rectangle((50, 320, 350, 360), 18, (200, 140, 70, 255))
        for x, y in ((180, 160), (220, 230), (150, 270), (260, 290), (200, 110)):
            d.ellipse((x - 22, y - 22, x + 22, y + 22), (200, 50, 46, 255))
    elif name == "slot":
        d.rounded_rectangle((60, 30, 340, 380), 30, (200, 30, 40, 255))
        d.rounded_rectangle((80, 60, 320, 120), 14, (255, 210, 60, 255))
        PW.spaced(d, 200, 66, "JACKPOT", font(BOLD, 36), (160, 20, 20, 255), 3)
        d.rounded_rectangle((84, 140, 316, 250), 12, (250, 250, 245, 255))
        for i in range(3):
            PW.spaced(d, 122 + i * 78, 150, "7", font(BOLD, 84), (220, 30, 40, 255), 0)
        d.rounded_rectangle((110, 280, 290, 340), 10, (255, 210, 60, 255))
        PW.spaced(d, 200, 290, "EASY $$$", font(BOLD, 30), (160, 20, 20, 255), 2)
    elif name == "alarm":
        d.ellipse((70, 90, 330, 350), (230, 56, 60, 255))
        d.ellipse((100, 120, 300, 320), (250, 248, 238, 255))
        d.line((200, 220, 200, 150), (20, 20, 24, 255), 10)
        d.line((200, 220, 250, 236), (20, 20, 24, 255), 10)
        d.ellipse((70, 50, 150, 130), (230, 56, 60, 255))
        d.ellipse((250, 50, 330, 130), (230, 56, 60, 255))
        PW.spaced(d, 200, 360, "5 MORE MIN", font(BOLD, 30), (255, 255, 255, 255), 2)
    _SPR[name] = im
    return im


def draw_sprite(st, cam, name, pos, size, rot, glowc=(255, 200, 120)):
    if cam.depth(pos) < 20:
        return
    px = size * cam.scale_at(pos)
    if px < 3:
        return
    x, y = cam.pt(pos)
    if x < -px or x > W + px or y < -px or y > H + px:
        return
    im = sprite(name).resize((max(2, int(px * K)), max(2, int(px * K))), Image.BICUBIC).rotate(math.degrees(rot), resample=Image.BICUBIC, expand=True)
    glow_at(st, [(x, y)], px * 0.55, glowc, 110)
    st.alpha_composite(im, (int(x * K - im.size[0] / 2), int(y * K - im.size[1] / 2)))


def shatter(st, cam, at, s, t_hit, cols, n=34, speed=520, seed=1):
    u = s - t_hit
    if not (0 <= u < 0.9):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    for i in range(n):
        v = rng.normal(size=3)
        v[0] = -abs(v[0]) * 1.3 - 0.3      # mostly back toward him (and the lens)
        v /= np.linalg.norm(v)
        p = np.asarray(at) + v * speed * u * rng.uniform(0.5, 1.3) + np.array([0, -300 * u * u, 0])
        if cam.depth(p) < 15:
            continue
        x, y = cam.pt(p)
        r = min(60.0, rng.uniform(4, 12) * cam.scale_at(p) * 1.6)
        col = cols[i % len(cols)]
        a = int(255 * (1 - u / 0.9))
        ang = rng.uniform(0, 6.28) + u * 9
        poly(d, [(x + math.cos(ang) * r, y + math.sin(ang) * r), (x + math.cos(ang + 2.3) * r * 0.7, y + math.sin(ang + 2.3) * r * 0.7),
                 (x + math.cos(ang + 4.1) * r, y + math.sin(ang + 4.1) * r)], col + (a,))
    if u < 0.18:      # the impact flash
        x, y = cam.pt(at) if cam.depth(at) > 15 else (W / 2, H / 2)
        r = min(170.0, 120 * (0.5 + u / 0.18) * max(0.3, cam.scale_at(at)))
        glow_at(st, [(x, y)], r, (255, 240, 200), int(230 * (1 - u / 0.18)), blur=0.5)


def snowfall(st, s, cam, amt=1.0):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(5)
    yawp = math.atan2(cam.fw[0], cam.fw[2])
    for i in range(170):
        x0, y0, sp, sz = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.6, 1.5), rng.uniform(1.2, 4.6)
        x = (x0 + 140 * sp * s - yawp * 300 * sz) % (W + 40) - 20
        y = (y0 + 230 * sp * s + cam.C[1] * 0.25 * sz) % (H + 40) - 20
        ell(d, x, y, sz, sz, (236, 242, 255, int(170 * amt * (0.5 + sz / 9))))


def party_door(st, d, cam, s):
    """a neon door opens in the void beside the stairs: music, purple light, dancers"""
    k = smooth(prog(s, S_PARTY0, S_PARTY0 + 0.4)) * (1 - smooth(prog(s, S_PARTY1 - 0.5, S_PARTY1)))
    if k <= 0:
        return
    x, z = PARTY
    y = h(x) + 10
    pts = clip_poly([(x - 120, y, z), (x - 120, y + 360, z), (x + 120, y + 360, z), (x + 120, y, z)], cam)
    if len(pts) < 3:
        return
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    sc = cam.scale_at((x, y + 180, z))
    hue = (s * 3) % 1
    col = (int(200 + 55 * math.sin(hue * 6.28)), 60, int(200 + 55 * math.cos(hue * 6.28)))
    glow_at(st, [(cx, cy)], 420 * sc * k, col, int(170 * k))
    poly(d, pts, (255, 120, 220, int(235 * k)), outline=col + (int(255 * k),), w=max(3, 12 * sc))
    for j in range(4):     # light beams inside
        bx = cx + (j - 1.5) * 50 * sc + 40 * sc * math.sin(s * 5 + j)
        poly(d, [(bx, cy - 170 * sc), (bx - 30 * sc, cy + 170 * sc), (bx + 30 * sc, cy + 170 * sc)], (255, 255, 255, int(70 * k)))
    for j in range(3):     # dancers inside (real dance, 93_03)
        q = P3("093/93_03", 2.0 + ((s - S_PARTY0) * 1.0 + j * 0.9) % 6.0, (x - 60 + j * 60, z - 20), -math.pi / 2, S * 0.75)
        q = {kk: v + np.array([0, y, 0]) for kk, v in q.items()}
        sp = cam.pose(q)
        figure(st, sp, S * 0.75 * cam.scale_at(q["hip"]), light=(0.4, -0.9), body=(40, 20, 50), alpha=k)
    PW.spaced(d, cx * K, (cy - 250 * sc) * K, "PARTY TONIGHT", font(BOLD, max(8, int(46 * sc * K))), col + (int(255 * k),), 4)


# ---------------------------------------------------------------- time (+ the flashback insert, slow motion)
FB_DUR = 0.0                      # the flashback was cut (owner, Dec 9)


def rate(s):
    r = 1.0
    for th in HITS + (HIT_COUCH,):
        if th - 0.2 <= s < th + 0.2:
            r = min(r, 0.5)
        if th <= s < th + 0.05:          # hit-stop: the frame almost freezes on the impact
            r = min(r, 0.12)
    if F_POWER - 0.25 <= s < F_POWER + 0.45:
        r = min(r, 0.3)
    if F_POWER <= s < F_POWER + 0.06:
        r = min(r, 0.1)
    if F_DHIT - 0.15 <= s < F_DHIT + 0.15:
        r = min(r, 0.5)
    if F_IGNITE - 0.1 <= s < F_IGNITE + 0.3:
        r = min(r, 0.55)
    for th in (F_J1, F_J2):
        if th - 0.15 <= s < th + 0.15:
            r = min(r, 0.45)
        if th <= s < th + 0.04:
            r = min(r, 0.12)
    if S_FALL <= s < S_FALL + 0.6:
        r = min(r, 0.6)
    for nm, t0, th, *_ in THROWS:     # the temptations keep their pace
        if t0 - 0.1 <= s < th + 0.35:
            return r * SPEED
    return r * SPEED_FAST


_V, _S = [0.0], [0.0]
FBV = None
while _S[-1] < S_END:
    if FBV is None and _S[-1] >= S_FB:
        FBV = (_V[-1], _V[-1] + FB_DUR)
        _V.append(_V[-1] + FB_DUR)
        _S.append(_S[-1] + 1e-6)
        continue
    _S.append(_S[-1] + rate(_S[-1]) / 240)
    _V.append(_V[-1] + 1 / 240)
DUR = _V[-1]
NF = int(round(DUR * FPS))


def story(t):
    return float(np.interp(t, _V, _S))


def video_of(s):
    return float(np.interp(s, _S, _V))


# ---------------------------------------------------------------- the counter
def step_n(s):
    ks = np.array([(0, 1), (2.0, 120), (5.0, 260), (8.0, 420), (11.0, 560), (S_FALL, 612), (S_FALL + 0.5, 598), (S_UP1, 598),
                   (S_FIGHT - 0.3, 999), (S_DOOR + 0.8, 999), (S_DOOR + 1.3, 1000)])
    return int(round(float(np.interp(s, ks[:, 0], ks[:, 1]))))


def refused(s):
    return sum(1 for th in (HIT_PHONE, HIT_COUCH, HIT_TV, HIT_PIZZA, HIT_SLOT, S_PARTY1 - 0.4, HIT_ALARM, S_UP1 - 0.3) if s >= th)


def hud(im, s):
    dd = ImageDraw.Draw(im)
    n = step_n(s)
    col = GOLD if n >= 1000 else ((240, 80, 70) if S_FALL <= s < S_UP1 else (246, 246, 250))
    PW.spaced(dd, W / 2, 84, "STEP", font(SEMI, 28), (210, 214, 230, 255), 8)
    PW.spaced(dd, W / 2, 120, f"{n}/1000", font(BOLD, 100), col + (255,), 4)
    r = refused(s)
    if r and s < S_DOOR + 0.5:
        PW.spaced(dd, W / 2, 238, f"REFUSED: {r}", font(SEMI, 30), (246, 200, 90, 255), 5)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.42 + 0.68 * np.exp(-(((_xx - 540) / 720) ** 2 + ((_yy - 980) / 1080) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def hero_expr(s):
    if S_FALL <= s < S_UP0 + 0.6:
        return "shocked" if s < S_FALL + 1.0 else "cry"
    if s >= S_DOOR:
        return "happy"
    return "determined"


IMPACT_COLS = {"phone": [(150, 200, 255), (255, 255, 255), (30, 30, 40)], "tv": [(60, 80, 200), (255, 255, 255), (20, 20, 26)],
               "pizza": [(240, 186, 70), (200, 50, 46)], "slot": [(255, 210, 60), (220, 30, 40), (255, 240, 160)],
               "alarm": [(230, 56, 60), (250, 248, 238)]}


def frame_story(t):
    if FBV and FBV[0] <= t < FBV[1]:
        u = t - FBV[0]
        im = TR.flashback("YOU", u, FB_DUR)
        for e in (0.0, FB_DUR):
            if abs(u - e) < 0.1:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(150 * (1 - abs(u - e) / 0.1)))))
        return im
    s = story(t)
    cam, pov = camera(s)
    sh = 0.0
    for at, amp in ((HIT_PHONE, 16), (HIT_COUCH, 8), (HIT_TV, 16), (HIT_PIZZA, 10), (HIT_SLOT, 18), (HIT_ALARM, 12), (S_FALL + 0.55, 20),
                    (F_DHIT, 12), (F_IGNITE, 16), (F_J1, 16), (F_J2, 22), (F_POWER, 30)):
        if at <= s < at + 0.35:
            sh = max(sh, amp * (1 - (s - at) / 0.35))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    draw_sky(st, cam, s)
    d = ImageDraw.Draw(st)
    hx = hero_x(s)
    faces = stair_faces(cam, hx - 500, hx + 4200)
    faces.sort(key=lambda q: -q[0])
    for dep, pts, col in faces:
        sp = clip_poly(pts, cam)
        if len(sp) < 3:
            continue
        if max(p[0] for p in sp) < -50 or min(p[0] for p in sp) > W + 50 or max(p[1] for p in sp) < -50 or min(p[1] for p in sp) > H + 50:
            continue
        poly(d, sp, fogc(col, dep) + (255,))
        if col[0] > 200:
            line(d, [sp[0], sp[1]], fogc((250, 246, 255), dep) + (255,), max(1, 2.4 * cam.scale_at(pts[0])))
    items = lanterns(cam, hx - 500, hx + 4200)
    items.append((cam.depth((DOOR_X, HT + 150, 0)), "door", None))
    if s < S_DOOR:
        items.append((cam.depth(dis_pose(s)["hip"]), "dis", None))
    if not pov:
        items.append((cam.depth(hero_pose(s)["hip"]), "hero", None))
    for nm, t0, th, part, sz, spin in THROWS:
        if t0 <= s < th + (0.9 if nm == "couch" else 0.0):
            pos = throw_pos(nm, s)
            items.append((cam.depth(pos), "thing", (nm, pos, sz, spin * (s - t0) * 6)))
    if S_FEAR0 <= s < S_UP1:
        items.append((cam.depth(hero_pose(s)["hip"]) + 5, "shadows", None))
    items.sort(key=lambda q: -q[0])
    LBL = []
    for dep, kind, data in items:
        if dep < 10:
            continue
        if kind == "lantern":
            draw_lantern(st, d, cam, data, s)
        elif kind == "door":
            draw_door(st, d, cam, s)
        elif kind == "dis":
            expr = "laugh" if S_FALL <= s < S_UP1 else ("shocked" if s >= F_IGNITE else ("nervous" if S_UP1 <= s < S_FIGHT else "smug"))
            draw_dis(st, cam, dis_pose(s), s, expr, a=1 - smooth(prog(s, F_POWER + 1.15, S_DOOR)))
        elif kind == "hero":
            draw_hero(st, cam, hero_pose(s), s, hero_expr(s))
        elif kind == "thing":
            nm, pos, sz, rot = data
            if nm != "couch":
                for kk in range(1, 7):      # the purple trail of the spell
                    q = throw_pos(nm, s - kk * 0.03)
                    if cam.depth(q) > 20:
                        x_, y_ = cam.pt(q)
                        r_ = max(1.5, 9 * cam.scale_at(q) * (1 - kk / 8))
                        ell(d, x_, y_, r_, r_, (200, 140, 255, int(200 * (1 - kk / 7))))
            draw_sprite(st, cam, nm, pos, sz, rot, glowc=(170, 110, 255))
            if cam.depth(pos) > 20:
                x_, y_ = cam.pt(pos)
                LBL.append((x_, y_ + sz * cam.scale_at(pos) * 0.62 + 8, LABELS[nm]))
        elif kind == "shadows":
            a = smooth(prog(s, S_FEAR0, S_FEAR0 + 0.5)) * (1 - smooth(prog(s, S_UP1 - 0.6, S_UP1)))
            for j, (nm, dz) in enumerate((("FEAR", -70), ("DOUBT", 70))):
                xx = hx + 70 if s < S_FALL else X_FALL + 120
                q = on_floor(P3("079/79_73", 1.0 + (s * 0.9 + j) % 4.0, (xx + 40 * j, dz), math.pi, S * 1.05), xx)
                if s < S_FALL + 0.4:     # rising out of the steps
                    q = {kk: v + np.array([0, -260 * (1 - smooth(prog(s, S_FEAR0, S_FEAR0 + 0.8))), 0]) for kk, v in q.items()}
                draw_shadow(st, cam, q, s, a, nm)
    party_door(st, d, cam, s)
    for nm, t0, th, part, sz, spin in THROWS:      # the motion streak of the strike
        if part and th - 0.22 <= s < th + 0.08:
            pts = [hero_pose(s - kk * 0.018)[part] for kk in range(12)]
            pts = [cam.pt(q) for q in pts if cam.depth(q) > 20]
            for kk in range(len(pts) - 1):
                w_ = 26 * (1 - kk / 12) * cam.scale_at(hero_pose(s)[part])
                line(d, [pts[kk], pts[kk + 1]], (255, 255, 255, int(200 * (1 - kk / 12))), max(1, w_))
    snowfall(st, s, cam)
    for nm, t0, th, part, sz, spin in THROWS:
        if nm != "couch":
            shatter(st, cam, strike_point(nm), s, th, IMPACT_COLS[nm], n=46 if nm == "slot" else 34, seed=len(nm) * 7)
    for th, part in ((F_J1, None), (F_J2, None), (F_POWER, "fr")):     # the fire trail of each strike, then the hit
        part = part or hit_part(th)
        if th - 0.25 <= s < th + 0.06:
            pts = [hero_pose(s - kk * 0.02)[part] for kk in range(12)]
            pts = [cam.pt(q) for q in pts if cam.depth(q) > 20]
            for kk in range(len(pts) - 1):
                w_ = 30 * (1 - kk / 12) * cam.scale_at(hero_pose(s)[part])
                col = (255, 240, 170) if kk < 3 else ((255, 150, 30) if kk < 7 else (220, 60, 20))
                line(d, [pts[kk], pts[kk + 1]], col + (int(230 * (1 - kk / 12)),), max(1, w_))
        at = hero_pose(th)[part]
        big = 1.6 if th == F_POWER else 1.0
        shatter(st, cam, at, s, th, [(255, 160, 30), (255, 236, 150), (190, 110, 255), (220, 60, 20)], n=int(40 * big),
                speed=520 * big, seed=int(th * 10))
        if th <= s < th + 0.5 and cam.depth(at) > 20:      # a ring of fire bursts out of the hit
            u_ = (s - th) / 0.5
            x_, y_ = cam.pt(at)
            r_ = (40 + 260 * u_) * big * cam.scale_at(at)
            ell(d, x_, y_, r_, r_ * 0.8, None, (255, 150, 40, int(230 * (1 - u_))), max(2, int(9 * (1 - u_) * cam.scale_at(at))))
    shatter(st, cam, fight_hero(F_DHIT, False)["head"], s, F_DHIT, [(200, 130, 255), (255, 255, 255)], n=22, speed=380, seed=9)
    if F_IGNITE <= s < F_IGNITE + 0.6:      # he ignites: a ring of fire runs over the summit
        u_ = (s - F_IGNITE) / 0.6
        c0 = hero_pose(s)["hip"]
        ring = [(c0[0] + math.cos(a_) * (40 + 420 * u_), HT + 4, math.sin(a_) * (40 + 420 * u_)) for a_ in np.linspace(0, 2 * math.pi, 40)]
        ring = [cam.pt(q) for q in ring if cam.depth(q) > 20]
        if len(ring) > 3:
            line(d, ring, (255, 150, 40, int(240 * (1 - u_))), max(2, 12 * (1 - u_)))
            line(d, ring, (255, 236, 160, int(240 * (1 - u_))), max(1, 4 * (1 - u_)))
    if pov:
        near_hit = False
        pov_limbs(st, cam, hero_pose(s), s, near=14.0 if near_hit else 1e9)
    im = st.resize((W, H), Image.LANCZOS)
    if sh > 0:
        im = im.transform(im.size, Image.AFFINE, (1, 0, sh * math.sin(s * 91), 0, 1, sh * math.cos(s * 77)), resample=Image.BILINEAR)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if s >= S_DOOR + 0.8:         # the gold light floods in as he walks through the gate...
        k = smooth(prog(s, S_DOOR + 0.8, S_DOOR + 2.0)) * 0.8
        a = a * (1 - k * 0.5) + np.array([255, 220, 150], np.float32) * k * 0.5
    if s >= S_LINE1 - 0.4:        # ...then settles, so the last lines read
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.72 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.5, thr=160)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    if S_LAUGH0 <= s < S_LAUGH1:      # HAHAHA
        sp = cam.pose(dis_pose(s))
        hx_, hy_ = sp["head"]
        for j in range(3):
            al = smooth(prog(s, S_LAUGH0 + 0.12 * j, S_LAUGH0 + 0.12 * j + 0.15))
            PW.spaced(dd, hx_ + (j - 1) * 90, hy_ - 120 - 70 * j + 8 * math.sin(s * 14 + j), "HAHAHA", font(BOLD, 52), (255, 255, 255, int(255 * al)), 3)
    if 1.85 <= s < 3.4 and not pov:   # who is who, once
        for p, nm, col in ((hero_pose(s), "DISCIPLINE", (246, 200, 90)), (dis_pose(s), "DISTRACTION", (210, 170, 255))):
            sp = cam.pose(p)
            sc = cam.scale_at(p["head"])
            hx_, hy_ = sp["head"]
            PW.spaced(dd, hx_, hy_ - 70 * sc - 46, nm, font(SEMI, int(min(34, max(24, 24 * sc + 10)))), col + (255,), 4)
    for x_, y_, lab in LBL:       # what each temptation is
        f_ = font(BOLD, 40)
        y_ = min(H - 260, max(300, y_))
        tw = sum(f_.getlength(ch) for ch in lab) + 3 * (len(lab) - 1)
        dd.rounded_rectangle((x_ - tw / 2 - 16, y_ - 4, x_ + tw / 2 + 16, y_ + 52), 10, fill=(14, 10, 26, 200), outline=(190, 130, 255, 220), width=2)
        PW.spaced(dd, x_, y_, lab, f_, (255, 240, 220, 255), 3)
    hud(im, s)
    for j, (ln, col, t0) in enumerate((("IT NEVER STOPS.", (246, 240, 226), S_LINE1), ("NEITHER DID HE.", GOLD, S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            text(im, W / 2, 330 + j * 104, ln, 88, col=col, a=al)
    for at, amt in ((HIT_PHONE, 40), (HIT_TV, 40), (HIT_PIZZA, 30), (HIT_SLOT, 45), (HIT_ALARM, 30), (F_J1, 35), (F_J2, 45), (F_POWER, 70)):
        if at <= s < at + 0.12:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(amt * (1 - (s - at) / 0.12)))))
    if F_IGNITE <= s < F_IGNITE + 0.25:    # the flash of fire
        im.alpha_composite(Image.new("RGBA", im.size, (255, 150, 50, int(110 * (1 - (s - F_IGNITE) / 0.25)))))
    for t0, _ in SHOTS[1:]:      # a hard cut gets a one-frame blink
        if abs(t - video_of(t0)) < 0.034:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 50)))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    acc = None
    for k in range(2):
        f = frame((i + k / 4) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Undaunted.mp3"
HIT = 60.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    t_hit = video_of(F_POWER)
    put(out, track(MUSIC, max(0.0, HIT - t_hit), DUR), 0.0, 1.4, fin=0.05, fout=1.2)
    tt = np.arange(n) / SR

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    for th, seed in ((HIT_PHONE, 1), (HIT_TV, 2), (HIT_PIZZA, 3), (HIT_SLOT, 4), (HIT_ALARM, 5)):
        burst(video_of(th), 0.4, 1500, 9000, 0.9, seed)        # glass / smash
        burst(video_of(th), 0.25, 40, 600, 0.9, seed + 10)      # the punch
        mix_in(out, tone(60, 0.4, (1, 2), a=0.002, d=0.35), video_of(th), 0.5, 0.0)
    for nm, t0, th, *_ in THROWS:                               # whoosh of every throw
        w = noise(0.6, 30 + int(t0 * 10), lo=300, hi=3000)[:int(0.6 * SR)] * np.sin(np.linspace(0, math.pi, int(0.6 * SR)))
        mix_in(out, w, video_of(th) - 0.55, 0.35, 0.0)
    for k in range(int((S_PARTY1 - S_PARTY0) * 2)):            # the party's muffled bass
        mix_in(out, tone(50, 0.2, (1, 2), a=0.005, d=0.18), video_of(S_PARTY0 + k * 0.5), 0.45, 0.0)
    burst(video_of(S_FALL + 0.55), 0.5, 40, 900, 1.0, 40)       # the fall
    burst(video_of(F_DHIT), 0.2, 60, 1400, 0.8, 41)              # he gets hit
    for k in range(4):                                           # the cracks
        burst(video_of(F_CRACK + 0.15 * k), 0.12, 1500, 7000, 0.35 + 0.1 * k, 50 + k)
    w = noise(1.2, 60, lo=150, hi=3000)[:int(1.2 * SR)] * env(int(1.2 * SR), 0.02, 1.0)
    mix_in(out, w, video_of(F_IGNITE) - 0.05, 1.0, 0.0)          # WHOOMPH: he ignites
    mix_in(out, tone(45, 1.0, (1, 2), a=0.003, d=0.9), video_of(F_IGNITE), 0.8, 0.0)
    fire = noise(DUR, 61, lo=400, hi=5000)[:int(DUR * SR)] * (0.6 + 0.4 * np.sin(tt * 23) * np.sin(tt * 7))
    fire *= np.clip((tt - video_of(F_IGNITE)) / 0.3, 0, 1) * np.clip((video_of(S_DOOR + 1.6) - tt) / 0.8, 0, 1)
    out += fire[:, None] * 0.05                                  # the crackle of the fire around him
    for th in (F_J1, F_J2):
        burst(video_of(th), 0.3, 40, 900, 1.0, 42)
        burst(video_of(th), 0.25, 1200, 6000, 0.4, 44)
        mix_in(out, tone(55, 0.35, (1, 2), a=0.002, d=0.3), video_of(th), 0.6, 0.0)
    burst(video_of(F_POWER), 0.8, 30, 2000, 1.0, 43)
    mix_in(out, tone(40, 1.2, (1, 2), a=0.002, d=1.1), video_of(F_POWER), 0.9, 0.0)
    mix_in(out, tone(660, 1.6, (1, 2, 3), a=0.02, d=1.5) * 0.3, video_of(F_POWER + 0.8), 0.4, 0.0)   # the door
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "thousand"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.3, HIT_PHONE - 0.03, 2.0, HIT_COUCH - 0.1, HIT_TV - 0.03, HIT_PIZZA - 0.03, HIT_SLOT - 0.03, 9.0, HIT_ALARM - 0.03,
              11.9, S_FALL + 0.5, 13.2, 14.0, 14.9, 17.5, F_DHIT + 0.02, F_IGNITE + 0.12, F_J1 + 0.02, F_J2 + 0.02, F_POWER + 0.02, F_POWER + 0.8, S_DOOR + 1.0, S_END - 0.4]
        ts = [float(a) for a in sys.argv[2:]] or [(FBV[0] + 0.7 if x is None else video_of(x)) for x in ss]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, "thousand", "stills.png")
        sheet.save(p)
        print(p, "duration", round(DUR, 1))
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out],
                         stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
