#!/usr/bin/env python3
"""WHO IS ??? PART 2 - the hang, over a pool at night. FEAR, EGO, ANGER and ??? (our white stick figures in coloured
shirts) jump from a platform, grab a steel bar, the platform drops into the water and the clock runs.
EGO lets go with one hand to wave at the crowd and slips (0:30, splash). FEAR looks down at the water, slips (1:00).
ANGER screams, burns hot and burns out (2:00). ??? shakes but holds: he is DISCIPLINE (sepia DAY 1 -> DAY 365).
The bar bends. He doesn't. THE BAR CHANGED. / HE DIDN'T.
Motion (all CMU): jump 14_07, hanging legs 01_12, wave 141_16, treading water 125_06. Hands locked on the bar.
The opener reuses four shots of Part 1 (stick/who-is-it.mp4).

    python3 stick/hang.py --stills [t ...]   -> stick/hang/stills.png
    python3 stick/hang.py stick/who-is-it-2.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lift2  # noqa  (post(), VIG)
import lift as L  # noqa  (ik, ring, sparks)
import auras  # noqa
import race as R  # noqa
import brand  # noqa
import perfect_wave as PW  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
SPEED = 1.1
HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["FEAR", "EGO", "???", "ANGER"]
X = {"FEAR": -345.0, "EGO": -115.0, "???": 115.0, "ANGER": 345.0}
SHIRT = {"FEAR": (150, 110, 235), "EGO": (240, 190, 40), "???": (26, 26, 32), "ANGER": (225, 60, 50)}
TAG = {"FEAR": (190, 160, 255), "EGO": (255, 214, 90), "???": (220, 220, 230), "ANGER": (255, 110, 90)}
FACE = -math.pi / 2
HANGL, JUMP, WAVE, SWIM = "001/01_12", "014/14_07", "141/141_16", "125/125_06"
BAR = 760.0              # bar height above the safety net (net at y = 0)
BOX = 410.0              # the platform they jump from
J0, J1 = 2.0, 2.95       # jump (story time) -> clip 12.55 .. 13.5
GRAB = 2.95
CRATE = 3.25             # the platform slides away and drops into the lava
TF = 0.42                # free fall time
DROP = {"EGO": 7.6, "FEAR": 12.6, "ANGER": 17.6}
REVEAL, FB0, FB1 = 21.0, 22.0, 23.9
BEND = FB1 + 0.1          # the bar starts to bend
END, DUR = FB1 + 1.4, FB1 + 2.3
ANG0, ANG1, ANG_RATE = 14.15, 16.35, 2.4    # ANGER: fast angry pull-ups, then he burns out
END_PULL = FB1 + 0.15
TKEYS = [(CRATE, 0), (DROP["EGO"], 30), (DROP["FEAR"], 60), (DROP["ANGER"], 120), (19.6, 180), (REVEAL, 420), (FB0, 600)]
LINES = [(2.0, "PART 2. NO WEIGHTS."), (CRATE, "PULL-UPS. LAST ONE UP WINS."), (4.6, "EGO NEEDS AN AUDIENCE."),
         (DROP["EGO"], "EGO: 5 REPS."), (8.8, "FEAR LOOKS DOWN."), (DROP["FEAR"], "FEAR: 10 REPS."), (13.8, "ANGER GOES FULL SPEED..."),
         (15.8, "...AND BURNS OUT."), (DROP["ANGER"], "ANGER: 20 REPS."), (18.8, "??? NEVER SPEEDS UP."), (19.9, "NEVER STOPS.")]
RECAP = [("FEAR", 15.0), ("EGO", 7.0), ("ANGER", 24.1), ("???", 2.9)]       # Part 1 video times, 0.5 s each


def _jit(s, seed):
    return math.sin(s * 71 + seed) * 0.5 + math.sin(s * 113 + seed * 2.3) * 0.3 + math.sin(s * 167 + seed * 3.7) * 0.2


def htime(s):
    if s < TKEYS[0][0]:
        return 0.0
    for (a, va), (b, vb) in zip(TKEYS, TKEYS[1:]):
        if s < b:
            return lerp(va, vb, (s - a) / (b - a))
    return TKEYS[-1][1]


def mmss(v):
    v = int(v)
    return f"{v // 60}:{v % 60:02d}"


def hanging(s):
    return 4 - sum(1 for v in DROP.values() if s >= v)


def sag(s):
    return 70 * smooth(clamp((s - BEND) / 0.7))


def bar_y(x, s):
    k = sag(s)
    return BAR if k <= 0 else BAR - k * math.exp(-((x - X["???"]) / 260) ** 2)


# ---------------------------------------------------------------- poses
def _pp(s, rate=1.0, ph=0.0):
    u = (s * rate + ph) % 5.6
    return 18.6 + (u if u < 2.8 else 5.6 - u)


PULL0, PULL_T = 4.4, 2.0      # one real pull-up rep in 01_12 (low 4.4 -> chin over 5.45 -> low 6.4)


def pull_up(tp):
    c = pose3(HANGL, tp, (0, 0.0), FACE, S)
    hm = (c["hl"] + c["hr"]) / 2
    return clamp((c["neck"][1] - hm[1] + 61) / 67), c


P0 = CRATE + 0.05
PHASE = {   # (story time, phase in clip seconds of the real rep); a rep tops out at phase 1.05 + 2n
    "EGO": [(P0, 0.0), (6.9, 9.05), (99, 9.05)],                              # 5 quick show-off reps, then holds at the top
    "FEAR": [(P0, 0.0), (8.8, 13.05), (12.2, 19.05), (12.6, 19.9), (99, 19.9)],  # slower and slower: 10
    "ANGER": [(P0, 0.0), (14.0, 23.0), (ANG1, 37.05), (17.3, 39.05), (99, 39.05)],  # full speed, then burns out: 20
    "???": [(P0, 0.0), (18.8, 33.05), (REVEAL, 33.05 + (REVEAL - 18.8) * 7.0), (99, 33.05 + (REVEAL - 18.8) * 7.0 + (99 - REVEAL) * 1.6)],  # never changes pace
}


def phase(nm, s):
    k = PHASE[nm]
    if s <= k[0][0]:
        return 0.0
    for (a, pa), (b, pb) in zip(k, k[1:]):
        if s < b:
            return lerp(pa, pb, (s - a) / (b - a))
    return k[-1][1]


def count(nm, s):
    n = max(0, math.floor((phase(nm, min(s, DROP.get(nm, 99))) - 1.05) / PULL_T) + 1)
    if nm == "???" and s >= 18.8:                 # fast-forward: the count races to 100 while he keeps the same pace
        n = int(lerp(n, 100, smooth(clamp((s - 18.8) / (REVEAL - 18.8))))) if s < REVEAL else 100 + max(0, n - 24)
    return n


def leader(s):
    return max(count(nm, s) for nm in ORDER)


def reps(s, s0, rate):
    return max(0, math.floor(((s - s0) * rate - 1.05) / PULL_T) + 1) if s >= s0 else 0


def leg(o, j):
    """the capture's actor hangs side-on to our camera: turn his leg offsets a quarter turn so both legs show,
    and keep them a hip-width apart"""
    side = -1 if j[1] == "l" else 1
    spread = (20 if j[0] == "k" else 27) * S
    return np.array([0.7 * o[2] + side * spread, o[1], -0.7 * o[0]])


def hang(nm, s, A, bar=None, grip=52, rate=1.0, one=0.0, slide=0.0, pull=None):
    """legs from the capture (01_12) under the hip, hands locked on the bar, tremble A; one = EGO's free hand (141_16)"""
    x = X[nm] if isinstance(nm, str) else nm
    sd = x * 0.013
    src = pose3(HANGL, _pp(s, rate, sd), (0, 0.0), FACE, S)
    sw = 6 * math.sin(s * 1.7 + sd)
    hands = {}
    for side, sx in (("l", -1), ("r", 1)):
        hx = x + sx * (grip + slide) * S
        hands[side] = np.array([hx + 0.3 * A * _jit(s, sd + 10 + sx), (bar_y(hx, s) if bar is None else bar) + 0.4 * A * _jit(s, sd + 14 + sx), -4.0])
    top = (hands["l"] + hands["r"]) / 2
    tx = A * _jit(s, sd + 3)
    neck = np.array([x + sw * 0.3 + tx - one * 40 * S, top[1] - 118 * S + 0.4 * A * _jit(s, sd + 4), 0.0])
    p = {"hl": hands["l"], "hr": hands["r"], "neck": neck}
    p["head"] = neck + np.array([0.5 * A * _jit(s, sd + 6) - one * 8, 40 * S, 6])
    hip = neck + np.array([sw - one * 14, -104 * S, 0])
    p["hip"] = hip
    for j in ("kl", "fl", "kr", "fr"):
        p[j] = hip + leg(src[j] - src["hip"], j) + np.array([sw * (1.6 if j[0] == "f" else 1.0) + 0.5 * A * _jit(s, sd + ord(j[1])), 0, 0])
    if pull is not None:                          # pulling up: the body rises with the capture's rep, legs from the same frames
        k, c = pull
        up, cp = pull_up(PULL0 + (s * 0 + k) % PULL_T)
        lift_ = 102 * up * c
        for j in ("neck", "head", "hip"):
            p[j] = p[j] + np.array([0, lift_, 0])
        for j in ("kl", "fl", "kr", "fr"):
            q = p["hip"] + leg(cp[j] - cp["hip"], j)
            p[j] = p[j] * (1 - c) + (q + np.array([0, 0, 0])) * c
        neck = p["neck"]
    if one > 0:
        wv = pose3(WAVE, 0.35 + s % 1.15, (0, 0.0), FACE, S)
        w_hr = neck + (wv["hr"] - wv["neck"]) * 1.25 + np.array([22, 46, 0])
        w_er = neck + (wv["er"] - wv["neck"]) * 1.25 + np.array([24, 18, 0])
        p["hr"] = p["hr"] * (1 - one) + w_hr * one
    for side, sx in (("l", -1), ("r", 1)):
        e2 = L.ik((neck[0], -neck[1]), (p["h" + side][0], -p["h" + side][1]), 68 * S, 66 * S, sx)
        p["e" + side] = np.array([e2[0], -e2[1], -2.0])
    if one > 0:
        p["er"] = p["er"] * (1 - one) + w_er * one
    return p


def jump(nm, s):
    x = X[nm]
    off = {"FEAR": 0.08, "EGO": -0.04, "???": 0.0, "ANGER": 0.04}[nm]
    u = clamp((s - J0 - off) / (J1 - J0))
    q = pose3(JUMP, 12.55 + 0.95 * u, (x, 0.0), FACE, S)
    q = {j: a + np.array([0, BOX - 10, 0]) for j, a in q.items()}
    if s >= J1 + off - 0.14:
        q = blend3(q, hang(nm, s, 1.0), smooth(clamp((s - (J1 + off - 0.14)) / 0.18)))
    return q


def bounce(nm, s):
    """how deep the net is pushed down under a fallen body"""
    td = DROP.get(nm, 99)
    tau = s - td - TF
    if tau < 0:
        return 0.0
    return 16 + 80 * math.exp(-3.2 * tau) * math.cos(12 * tau)
def fallen(nm, s, td, pre):
    """free fall onto the safety net (CMU landings: EGO knocked flat 90_18, FEAR curls up 13_29, ANGER folds 69_70), bouncing"""
    v = s - td
    x = X[nm]
    low = min(pre["fl"][1], pre["fr"][1]) - 4
    if v < TF:
        f = v / TF
        p = {j: a - np.array([0, low * f * f, 0]) for j, a in pre.items()}
        for h_, sx in (("hl", -1), ("hr", 1)):
            p[h_] = p[h_] + np.array([sx * 18 * f, 20 * f, 0])
        return p, "shocked"
    w = v - TF
    base = {j: a - np.array([0, low, 0]) for j, a in pre.items()}
    if nm == "EGO":
        q = pose3(L.KO, lerp(0.7, 1.45, clamp(w / 0.75)), (x + 30 * clamp(w / 0.75), 0.0), 0.3, S)
        ex = "shocked" if w < 1.0 else "cry"
    elif nm == "FEAR":
        q = pose3(L.SQ, 32.3, (x, 0.0), FACE, S)
        q = {j: a + np.array([3 * _jit(s, 3 + len(j)), 0, 0]) for j, a in q.items()}
        ex = "cry"
    else:
        q = pose3(L.LAY, lerp(2.5, 3.3, clamp(w / 0.6)), (x, 0.0), FACE, S)
        ex = "tired"
    lw = min(q["fl"][1], q["fr"][1], q["hip"][1] - 30)
    q = {j: a - np.array([0, max(0, lw - 4) * (nm != "EGO"), 0]) for j, a in q.items()}
    p = blend3(base, q, smooth(clamp(w / 0.12)))
    dy = bounce(nm, s)
    return {j: a - np.array([0, dy, 0]) for j, a in p.items()}, ex
def tremble(nm, s):
    if nm == "EGO":
        return 1.5 + 6 * clamp((s - 5.6) / 2.0)
    if nm == "FEAR":
        return 2.5 + 3 * clamp((s - 8.8) / 1.5) + 9 * clamp((s - 11.6) / 1.0)
    if nm == "ANGER":
        return 3 + 6 * clamp((s - 14.0) / 0.4) + 7 * clamp((s - 16.0) / 1.6)
    a = 0.6 + 4.0 * smooth(clamp((s - 18.8) / 1.2))
    return a * (1 - 0.75 * smooth(clamp((s - REVEAL) / 0.6))) + 0.3 * clamp((s - BEND) / 0.4) * (s < BEND + 1.1)


def body(nm, s):
    if s < GRAB + 0.2:
        return jump(nm, s), ("smug" if nm == "EGO" else "determined"), True
    td = DROP.get(nm, 99)
    A = tremble(nm, s)
    if s < td:
        one, slide, rate = 0.0, 0.0, 1.0
        ex = {"FEAR": "nervous", "EGO": "smug", "ANGER": "angry"}.get(nm, "determined")
        if nm == "EGO":
            one = smooth(clamp((s - 6.95) / 0.2)) * (1 - smooth(clamp((s - 7.35) / 0.15)))
            slide = 14 * clamp((s - 7.3) / 0.3)
            ex = "shocked" if s > 7.35 else ("laugh" if one > 0.3 else "smug")
        if nm == "FEAR":
            slide = 10 * clamp((s - 11.8) / 0.8)
            if s > 11.9:
                ex = "shocked"
        if nm == "ANGER":
            rate = 1.0
            if s > 16.8:
                ex = "tired"
        if nm == "???" and 18.8 < s < REVEAL:
            ex = "tired" if int(s * 2) % 3 == 0 else "determined"
        pull = (phase(nm, s), smooth(clamp((s - P0) / 0.2)))
        if nm == "???" and 18.8 <= s < REVEAL:     # fast-forward look: same steady rep, the clock races
            pull = (phase(nm, 18.8) + (s - 18.8) * 7.0, 1.0)
        return hang(nm, s, A, rate=rate, one=one, slide=slide, pull=pull), ex, True
    pre = hang(nm, td, tremble(nm, td - 0.01), slide=14 if nm == "EGO" else (10 if nm == "FEAR" else 0), pull=(phase(nm, td), 1.0))
    p, ex = fallen(nm, s, td, pre)
    return p, ex, False


# ---------------------------------------------------------------- camera
SHOTS = [(J0, "wide"), (4.0, "EGO"), (DROP["EGO"] - 0.05, ("fall", "EGO")), (8.8, "FEAR"), (10.5, "down"), (11.6, "FEAR"),
         (DROP["FEAR"] - 0.05, ("fall", "FEAR")), (13.8, "ANGER"), (DROP["ANGER"] - 0.05, ("fall", "ANGER")), (18.8, "???"),
         (REVEAL, "reveal"), (FB0, "fb"), (FB1, "end")]


def shot(sh, s):
    """target, dist, yaw, pitch, f"""
    if sh == "wide":
        k = smooth(clamp((s - J0) / 2.0))
        return (0.0, 420, 0.0), lerp(1500, 1700, k), lerp(-0.35, 0.1, k), 0.12, 1500
    if sh == "down":                              # FEAR looks down: a dolly-zoom, the water falls away
        k = smooth(clamp((s - 10.5) / 1.1))
        dist = lerp(1380, 1080, k)
        return (X["FEAR"] + 20, 0.0, 60.0), dist, 0.12, 1.02, 1500 * (dist - 640) / (1380 - 640)
    if sh == "reveal":
        return (X["???"], BAR - 160, 0.0), 700, 0.0, 0.04, 1500
    if sh == "end":
        k = smooth(clamp((s - FB1) / 1.6))
        return (X["???"] * (1 - 0.4 * k), lerp(BAR - 170, 420, k), 0.0), lerp(700, 1550, k), lerp(0.25, -0.15, k), 0.07, 1500
    if sh == "fb":
        return (X["???"], BAR - 230, 0.0), 700, 0.0, 0.05, 1500
    if isinstance(sh, tuple):                     # follow the fall down to the water, orbiting
        nm = sh[1]
        td = DROP[nm]
        k = smooth(clamp((s - td + 0.05) / 1.2))
        return (X[nm], lerp(BAR - 260, 120, smooth(clamp((s - td) / 0.6))), 0.0), 950, -0.6 + 1.2 * k, 0.12, 1500
    return (X[sh], BAR - 150, 0.0), 780, 0.22 * math.sin(s * 0.45), 0.05, 1500


def camera(s):
    i = max([j for j in range(len(SHOTS)) if SHOTS[j][0] <= s] + [0])
    tgt, dist, yaw, pitch, f = shot(SHOTS[i][1], s)
    if i > 0 and SHOTS[i][1] not in ("down", "fb") and SHOTS[i - 1][1] != "down":
        t0 = SHOTS[i][0]
        k = smooth(clamp((s - t0) / 0.45))
        if k < 1:
            a = shot(SHOTS[i - 1][1], s)
            tgt = tuple(lerp(u, v, k) for u, v in zip(a[0], tgt))
            dist, yaw, pitch, f = lerp(a[1], dist, k), lerp(a[2], yaw, k), lerp(a[3], pitch, k), lerp(a[4], f, k)
        if not isinstance(SHOTS[i][1], tuple):
            dist *= 1 - 0.05 * smooth(clamp((s - t0) / 3.0))
    shake = 0.0
    for td in DROP.values():
        if 0 <= s - td - TF < 0.4:
            shake = 0.7 * (1 - (s - td - TF) / 0.4)
    if 0 <= s - CRATE - 0.4 < 0.3:
        shake = max(shake, 0.6 * (1 - (s - CRATE - 0.4) / 0.3))
    if BEND <= s < BEND + 1.1:
        shake = max(shake, 0.35)
    return PCam(tgt, yaw, pitch, dist, f, W, H, 0.5), shake


# ---------------------------------------------------------------- the set: a pool at night inside a stadium
_BG = {}
PX0, PX1, PZ0, PZ1 = -1000.0, 1000.0, -650.0, 900.0       # the lava pit
LAVA = -300.0                                             # lava surface (the net is at y = 0)
NX, NZ = 620.0, 210.0                                      # the safety net half-size


def sky(st):
    if "sky" not in _BG:
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        top, low = np.array([6, 8, 24], np.float32), np.array([44, 28, 70], np.float32)
        a = (top * (1 - yy) + low * yy) * np.ones((H, W, 1), np.float32)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(3)
        for _ in range(140):
            x, y, r = rng.uniform(0, W), rng.uniform(0, H * 0.6), rng.uniform(0.6, 2.0)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 225, 255, int(rng.uniform(80, 220))))
        _BG["sky"] = im.resize((W * K, H * K), Image.BILINEAR)
    st.alpha_composite(_BG["sky"])


def _people():
    rng = np.random.default_rng(11)
    out = []
    for tier in range(8):
        z = 1500 + tier * 120
        y = 60 + tier * 95
        for k in range(46):
            x = -2300 + k * 100 + rng.uniform(-30, 30)
            col = tuple(int(c) for c in rng.choice([(200, 60, 60), (60, 120, 220), (230, 200, 70), (220, 220, 230), (90, 190, 120),
                                                    (170, 90, 200)]) * rng.uniform(0.35, 0.6))
            out.append((x, y, z, col, rng.uniform(0, 6.3)))
    return out


PEOPLE = _people()


def stands(st, cam, s):
    d = ImageDraw.Draw(st)
    P = cam.pt
    for tier in range(8):                         # concrete tiers behind the pool
        z, y = 1500 + tier * 120, 60 + tier * 95
        poly(d, [P((-2500, y - 95, z - 60)), P((2500, y - 95, z - 60)), P((2500, y, z - 60)), P((-2500, y, z - 60))], (30, 32, 48, 255))
        poly(d, [P((-2500, y, z - 60)), P((2500, y, z - 60)), P((2500, y, z + 60)), P((-2500, y, z + 60))], (44, 46, 64, 255))
    for x, y, z, col, ph in PEOPLE:
        bob = 6 * abs(math.sin(s * 3 + ph))
        sc = cam.scale_at((x, y, z))
        px, py = P((x, y + 30 + bob, z))
        ell(d, px, py, 15 * sc, 22 * sc, col + (255,))
        ell(d, px, py - 30 * sc, 10 * sc, 10 * sc, tuple(int(c * 0.8) + 20 for c in col) + (255,))
        if (int(s * 5) + int(ph * 10)) % 23 == 0:      # phone flashes
            ell(d, px + 8 * sc, py - 20 * sc, 5 * sc, 5 * sc, (255, 255, 255, 255))
    for sx in (-1, 1):                            # floodlight towers
        bx, bz = sx * 1900, 1800
        line(d, [P((bx, 0, bz)), P((bx, 1500, bz))], (20, 20, 28, 255), 14 * cam.scale_at((bx, 800, bz)) + 2)
        lamp = [P((bx - 220, 1640, bz)), P((bx + 220, 1640, bz)), P((bx + 220, 1480, bz)), P((bx - 220, 1480, bz))]
        poly(d, lamp, (40, 40, 52, 255))
        for i in range(4):
            for j in range(2):
                cx, cy = P((bx - 165 + i * 110, 1600 - j * 80, bz - 5))
                r = 30 * cam.scale_at((bx, 1560, bz))
                ell(d, cx, cy, r, r, (255, 250, 230, 255))
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for sx in (-1, 1):
        bx, bz = sx * 1900, 1800
        cx, cy = P((bx, 1560, bz))
        r = 260 * cam.scale_at((bx, 1560, bz))
        gd.ellipse(((cx - r) * K / 4, (cy - r) * K / 4, (cx + r) * K / 4, (cy + r) * K / 4), (255, 245, 220, 120))
        tx, ty = P((sx * 500, 0, 300))           # beams down onto the pool
        w = 120 * cam.scale_at((bx, 1560, bz))
        gd.polygon([((cx - w) * K / 4, cy * K / 4), ((cx + w) * K / 4, cy * K / 4), ((tx + 500) * K / 4, ty * K / 4), ((tx - 500) * K / 4, ty * K / 4)],
                   (200, 220, 255, 22))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)).resize(st.size, Image.BILINEAR))


def _lava_blobs():
    rng = np.random.default_rng(21)
    return [(rng.uniform(PX0 - 100, PX1 + 100), rng.uniform(PZ0 - 100, PZ1 + 100), rng.uniform(60, 170), rng.uniform(0, 6.3),
             rng.uniform(-30, 30)) for _ in range(70)]


BLOBS = _lava_blobs()


def net_y(x, z, s):
    dy = 0.0
    for nm, td in DROP.items():
        if s >= td + TF:
            dy += bounce(nm, s) * math.exp(-((x - X[nm]) / 170) ** 2 - (z / 150) ** 2)
    return -dy


def pit(st, cam, s):
    d = ImageDraw.Draw(st)
    P = cam.pt
    z_near = cam.C[2] + 160 if cam.fw[1] > -0.5 else -1500
    zn = max(-1400, z_near)
    # lava (drawn big; the walls and the deck cover what is outside the pit)
    lz0 = max(PZ0, zn)
    lq = [P((PX0, LAVA, lz0)), P((PX1, LAVA, lz0)), P((PX1, LAVA, PZ1)), P((PX0, LAVA, PZ1))]
    poly(d, lq, (230, 70, 12, 255))
    for bx, bz, r, ph, vx in BLOBS:              # dark cooling crust plates drifting on the lava
        cx, cz = bx + vx * s * 0.3, bz + 8 * math.sin(s * 0.4 + ph)
        if cz < lz0 + 20:
            continue
        pts = [P((cx + r * (0.75 + 0.25 * math.sin(a * 3 + ph)) * math.cos(a), LAVA, cz + 0.8 * r * (0.75 + 0.25 * math.cos(a * 2 + ph)) * math.sin(a)))
               for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
        poly(d, pts, (58, 18, 10, 255))
        line(d, pts + [pts[0]], (255, 200, 70, 255), 2.5)
    q = 4
    g = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    k = K / q
    gd.polygon([(a * k, b * k) for a, b in lq], (255, 150, 40, 120))
    rng = np.random.default_rng(int(s * 3))
    for i in range(10):                           # hot bright pools + bubbles
        bx, bz = PX0 + (i * 397 % 2000), PZ0 + ((i * 613) % 1500)
        if bz < lz0:
            continue
        pul = 0.5 + 0.5 * math.sin(s * 2.4 + i)
        cx, cy = P((bx, LAVA, bz))
        r = (50 + 40 * pul) * cam.scale_at((bx, LAVA, bz))
        gd.ellipse(((cx - r) * k, (cy - r * 0.5) * k, (cx + r) * k, (cy + r * 0.5) * k), (255, 230, 120, int(140 * pul)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    for i in range(6):                            # popping bubbles
        ph = (s * 0.8 + i / 6) % 1.0
        bx, bz = PX0 + 200 + (i * 331 % 1600), PZ0 + 300 + (i * 211 % 1100)
        if bz < lz0:
            continue
        cx, cy = P((bx, LAVA + 10 * ph, bz))
        r = 26 * ph * cam.scale_at((bx, LAVA, bz))
        ell(d, cx, cy, r, r * 0.7, (255, 200, 80, int(255 * (1 - ph))))
    # inner rock walls (back and sides), glowing near the lava
    for wall in ([(PX0, PZ1), (PX1, PZ1)], [(PX0, lz0), (PX0, PZ1)], [(PX1, lz0), (PX1, PZ1)]):
        (ax, az), (bx, bz) = wall
        poly(d, [P((ax, LAVA, az)), P((bx, LAVA, bz)), P((bx, 0, bz)), P((ax, 0, az))], (34, 26, 26, 255))
        for j in range(6):
            yy = LAVA + j * 50
            line(d, [P((ax, yy, az)), P((bx, yy, bz))], (44, 34, 32, 255), 2)
        gw = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
        ImageDraw.Draw(gw).polygon([(a * k, b * k) for a, b in (P((ax, LAVA, az)), P((bx, LAVA, bz)), P((bx, LAVA + 120, bz)), P((ax, LAVA + 120, az)))],
                                   (255, 110, 30, 140))
        st.alpha_composite(gw.filter(ImageFilter.GaussianBlur(8)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    # the deck around the pit
    dc, dl = (44, 40, 44, 255), (56, 51, 56, 255)
    strips = [((-2600, 2600), (zn, PZ0)), ((-2600, 2600), (PZ1, 1450)), ((-2600, PX0), (PZ0, PZ1)), ((PX1, 2600), (PZ0, PZ1))]
    for (x0, x1), (z0, z1) in strips:
        z0 = max(z0, zn)
        if z1 <= z0:
            continue
        poly(d, [P((x0, 0, z0)), P((x1, 0, z0)), P((x1, 0, z1)), P((x0, 0, z1))], dc)
        for xx in np.arange(x0, x1 + 1, 200):
            line(d, [P((xx, 0, z0)), P((xx, 0, z1))], dl, 2)
        for zz in np.arange(-1400, 1450, 200):
            if z0 < zz < z1:
                line(d, [P((x0, 0, zz)), P((x1, 0, zz))], dl, 2)
    rim = [P((PX0, 1, max(PZ0, zn))), P((PX0, 1, PZ1)), P((PX1, 1, PZ1)), P((PX1, 1, max(PZ0, zn)))]
    line(d, rim, (250, 190, 40, 255), 8 * cam.scale_at((0, 0, 300)) + 2)           # yellow safety edge
    if PZ0 > zn:
        line(d, [P((PX0, 1, PZ0)), P((PX1, 1, PZ0))], (250, 190, 40, 255), 8 * cam.scale_at((0, 0, PZ0)) + 2)
    # heat glow rising out of the pit
    gh = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
    a_, b_ = P((0, 120, 200))
    r = 900 * cam.scale_at((0, 120, 200))
    ImageDraw.Draw(gh).ellipse(((a_ - r) * k, (b_ - r * 0.5) * k, (a_ + r) * k, (b_ + r * 0.5) * k), (255, 110, 30, 60))
    st.alpha_composite(gh.filter(ImageFilter.GaussianBlur(30)).resize(st.size, Image.BILINEAR))


def net(st, cam, s):
    d = ImageDraw.Draw(st)
    P = cam.pt
    xs = np.arange(-NX, NX + 1, 40)
    zs = np.arange(-NZ, NZ + 1, 35)
    sc = cam.scale_at((0, 0, 0))
    col, ink = (236, 230, 214, 255), (20, 16, 16, 255)
    for zz in zs:
        pts = [P((xx, net_y(xx, zz, s), zz)) for xx in xs]
        line(d, pts, col, max(1.5, 2.2 * sc))
    for xx in xs:
        pts = [P((xx, net_y(xx, zz, s), zz)) for zz in zs]
        line(d, pts, col, max(1.5, 2.2 * sc))
    edge = [P((xx, net_y(xx, -NZ, s), -NZ)) for xx in xs] + [P((NX, 0, zz)) for zz in zs] + \
           [P((xx, net_y(xx, NZ, s), NZ)) for xx in xs[::-1]] + [P((-NX, 0, zz)) for zz in zs[::-1]]
    line(d, edge + [edge[0]], ink, 9 * sc + 2)
    line(d, edge + [edge[0]], (250, 190, 40, 255), 6 * sc)
    for sx in (-1, 1):                            # ropes to the posts
        for sz in (-1, 1):
            line(d, [P((sx * NX, 0, sz * NZ)), P((sx * 640, 40, 0))], (250, 190, 40, 255), 5 * sc)
def platform(st, cam, s):
    v = s - CRATE
    zo = 0.0 if v < 0 else min(520.0, 2600 * v * v)
    y = BOX if v < 0.22 else BOX - 0.5 * 5000 * (v - 0.22) ** 2
    if y < LAVA - 40:
        return
    d = ImageDraw.Draw(st)
    P = cam.pt
    x0, x1, z0, z1 = -500, 500, -80, 80
    for lx in (-440, 440):
        for lz in (z0 + 10, z1 - 10):
            line(d, [P((lx, y - BOX + LAVA, lz + zo)), P((lx, y, lz + zo))], (30, 30, 38, 255), 10 * cam.scale_at((lx, y, lz)) + 2)
    z0, z1 = z0 + zo, z1 + zo
    top = [P((x0, y, z0)), P((x1, y, z0)), P((x1, y, z1)), P((x0, y, z1))]
    front = [P((x0, y, z0)), P((x1, y, z0)), P((x1, y - 26, z0)), P((x0, y - 26, z0))]
    poly(d, front, (60, 62, 72, 255))
    poly(d, top, (96, 100, 114, 255))
    for k in range(8):
        xx = x0 + (k + 0.5) * (x1 - x0) / 8
        line(d, [P((xx, y + 1, z0)), P((xx, y + 1, z1))], (40, 40, 48, 255), 2)
    for q in (top, front):
        line(d, q + [q[0]], (12, 10, 14, 255), 3)


def rig(st, cam, s):
    d = ImageDraw.Draw(st)
    P = cam.pt
    for px in (-640, 640):
        sc = cam.scale_at((px, BAR, 0))
        line(d, [P((px, LAVA, 0)), P((px, BAR + 50, 0))], (10, 10, 14, 255), 34 * sc + 6)
        line(d, [P((px, LAVA, 0)), P((px, BAR + 50, 0))], (230, 196, 40, 255), 34 * sc)        # yellow steel
        for k in range(12):                       # hazard stripes
            y0 = LAVA + k * 90
            line(d, [P((px, y0, -1)), P((px, y0 + 40, -1))], (20, 20, 24, 255), 30 * sc)
    xs = np.linspace(-640, 640, 49)
    pts = [P((xx, bar_y(xx, s), -4)) for xx in xs]
    sc = cam.scale_at((0, BAR, 0))
    line(d, pts, (8, 8, 10, 255), 16 * sc + 6)
    line(d, pts, (175, 178, 190, 255), 16 * sc)
    line(d, [(a, b - 4 * sc) for a, b in pts], (240, 242, 248, 255), 4 * sc)


def splash(st, cam, x, z, tau, big=1.0, y=LAVA):
    """a lava splash: molten drops and a glowing ring"""
    if not (0 <= tau < 1.0):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(abs(x)) + 1)
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for k in range(3):
        r = (60 + 420 * tau + k * 60) * big
        pts = [cam.pt((x + r * math.cos(a), y + 2, z + r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 32)]
        gd.line([(a * K, b * K) for a, b in pts + [pts[0]]], fill=(255, 200, 80, int(220 * (1 - tau))), width=int(6 * K))
    for _ in range(int(70 * big)):
        vx, vy, vz = rng.uniform(-300, 300), rng.uniform(300, 900) * big, rng.uniform(-220, 220)
        px, py, pz = x + vx * tau, y + vy * tau - 1400 * tau * tau, z + vz * tau
        if py > y:
            sx, sy = cam.pt((px, py, pz))
            r = 8 * cam.scale_at((px, py, pz))
            ell(gd, sx, sy, r, r, (255, 150 + int(rng.uniform(0, 90)), 40, int(255 * (1 - tau))))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * K)))
    st.alpha_composite(g)


# ---------------------------------------------------------------- ANGER's fire (replaces Part 1's red lightning)
BONES = (("neck", "hip"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"),
         ("kr", "fr"), ("neck", "head"))


def _crack_paths():
    rng = np.random.default_rng(17)
    out = []
    for bi, (a, b) in enumerate(BONES):
        for _ in range(3 if a != "neck" or b != "head" else 4):
            n = int(rng.integers(5, 9))
            u0 = rng.uniform(0.0, 0.5)
            us = np.sort(u0 + np.cumsum(rng.uniform(0.05, 0.16, n)))
            vs = np.clip(rng.uniform(-0.9, 0.9) + np.cumsum(rng.uniform(-0.45, 0.45, n)), -0.95, 0.95)
            out.append((a, b, list(zip(us, vs)), rng.uniform(0, 0.8)))
    return out


CRACKS = _crack_paths()


def cracks(st, sp, z, t, amt, cool):
    """lava cracks spreading over the body; cool = 0..1 they go dark (rock)"""
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    dk = Image.new("RGBA", st.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dk)
    pul = 0.8 + 0.2 * math.sin(t * 9)
    for a, b, path, start in CRACKS:
        if amt <= start:
            continue
        frac = clamp((amt - start) / 0.35)
        (ax, ay), (bx, by) = sp[a], sp[b]
        if b == "head":
            hx, hy = sp["head"]
            r = 30 * z
            pts = [(hx + r * v * 0.9, hy + r * (u * 2 - 1.2)) for u, v in path]
        else:
            L_ = math.hypot(bx - ax, by - ay) or 1
            nx_, ny_ = -(by - ay) / L_, (bx - ax) / L_
            hw = 12 * z
            pts = [(ax + (bx - ax) * min(u, 1) + nx_ * v * hw, ay + (by - ay) * min(u, 1) + ny_ * v * hw) for u, v in path]
        pts = pts[:max(2, int(len(pts) * frac))]
        P2 = [(x * K, y * K) for x, y in pts]
        hot = 1 - cool
        if hot > 0:
            gd.line(P2, fill=(255, 110, 20, int(255 * hot)), width=max(2, int(7 * z * K)))
            gd.line(P2, fill=(255, 235, 140, int(255 * hot * pul)), width=max(1, int(2.6 * z * K)))
        if cool > 0:
            dd.line(P2, fill=(28, 24, 24, int(255 * cool)), width=max(1, int(3 * z * K)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(5 * K)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(5 * K)))
    st.alpha_composite(g)
    st.alpha_composite(dk)


def chunks(st, sp, z, t, t0):
    """rock pieces breaking off and falling"""
    v = t - t0
    if not (0 <= v < 2.5):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(9)
    for i in range(26):
        a, b = BONES[int(rng.integers(len(BONES)))]
        u = rng.uniform()
        st_ = rng.uniform(0, 1.2)
        w = v - st_
        if w < 0:
            continue
        bx = lerp(sp[a][0], sp[b][0], u) + rng.uniform(-10, 10) * z
        by = lerp(sp[a][1], sp[b][1], u)
        x = bx + rng.uniform(-60, 60) * z * w
        y = by + 900 * z * w * w
        r = rng.uniform(5, 11) * z
        q = w * 8 + i
        poly(d, [(x + r * math.cos(q + k * 2.1), y + r * math.sin(q + k * 2.1)) for k in range(3)], (62, 56, 54, 255))


def fire(st, sp, z, t, amt, front=False):
    """real-looking flames licking up off the whole body: white-hot core, orange tongues, red tips, embers"""
    q = 2
    g = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    k = K / q
    rng = np.random.default_rng(7)
    n = 110
    for i in range(n):
        a, b = BONES[rng.integers(len(BONES))]
        u = rng.uniform()
        bx = lerp(sp[a][0], sp[b][0], u) + rng.uniform(-14, 14) * z
        by = lerp(sp[a][1], sp[b][1], u)
        ph = (t * rng.uniform(1.6, 2.6) + rng.uniform()) % 1.0
        rise = (30 + 130 * amt) * z * ph
        x = bx + 16 * z * math.sin(t * 9 + i) * ph
        y = by - rise
        r = (17 * (1 - ph) + 4) * z * (0.6 + 0.5 * amt)
        if front and ph < 0.45:
            continue
        if ph < 0.25:
            col = (255, 245, 190)
        elif ph < 0.55:
            col = (255, 160, 40)
        else:
            col = (230, 60, 20)
        al = int((150 if front else 230) * amt * (1 - ph) ** 0.7)
        gd.ellipse(((x - r * 0.7) * k, (y - r * 1.5) * k, (x + r * 0.7) * k, (y + r * 0.6) * k), col + (al,))
    for i in range(24):                           # embers
        ph = (t * 0.9 + i / 24) % 1.0
        x = sp["neck"][0] + (rng.uniform(-120, 120) + 30 * math.sin(t * 3 + i)) * z
        y = sp["hip"][1] - (60 + 520 * ph) * z
        r = 3.5 * z
        gd.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), (255, 200, 90, int(255 * amt * (1 - ph))))
    glow = g.filter(ImageFilter.GaussianBlur(16 * k))
    big = glow.resize(st.size, Image.BILINEAR)
    st.alpha_composite(big)
    if not front:
        st.alpha_composite(big)
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(2 * k)).resize(st.size, Image.BILINEAR))


def smoke(st, sp, z, t, amt, base=None):
    if amt <= 0:
        return
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    k = K / 4
    bx, by = base if base else sp["head"]
    for i in range(14):
        ph = (t * 0.7 + i / 14) % 1.0
        x = bx + (30 * math.sin(i * 2.1 + t) + 60 * (i % 3 - 1) * ph) * z
        y = by - (20 + 330 * ph) * z
        r = (20 + 70 * ph) * z
        gd.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), (150, 150, 158, int(120 * amt * (1 - ph))))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(5)).resize(st.size, Image.BILINEAR))


def steam(st, cam, x, tau):
    if not (0 <= tau < 2.0):
        return
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    k = K / 4
    rng = np.random.default_rng(3)
    for i in range(26):
        vx, vy = rng.uniform(-260, 260), rng.uniform(150, 480)
        px, py = cam.pt((x + vx * min(tau, 1.2) * 0.6, 0.5 * vy * (1 - math.exp(-tau * 2.5)), rng.uniform(-80, 80)))
        r = (60 + 160 * tau) * cam.scale_at((x, 100, 0)) * rng.uniform(0.7, 1.2)
        gd.ellipse(((px - r) * k, (py - r) * k, (px + r) * k, (py + r) * k), (150, 140, 134, int(150 * (1 - tau / 2.0))))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)).resize(st.size, Image.BILINEAR))


def heat(s):
    return smooth(clamp((s - 14.0) / 0.3)) * (1 - smooth(clamp((s - ANG1) / 0.5)))


def ash(s):
    return smooth(clamp((s - ANG1) / 0.6))


# ---------------------------------------------------------------- characters (our stick figures)
def char(st, cam, nm, p, ex, t, aura=0.0, glow=0.0, strain_=0.0, wet=False, sepia=False):
    if min(cam.depth(q) for q in p.values()) < 160:
        return None, 0.0
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    z = sc / S
    lay = st
    a_sh = ash(t) if nm == "ANGER" else 0.0
    if glow > 0:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        hx, hy = sp["neck"]
        ImageDraw.Draw(g).ellipse(((hx - 190 * z) * K, (hy - 250 * z) * K, (hx + 190 * z) * K, (hy + 280 * z) * K), (255, 220, 140, int(90 * glow)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    bodyc = (226, 227, 232)
    if nm == "ANGER":                             # the skin darkens to volcanic rock as the cracks open
        hot = smooth(clamp(heat(t) * 1.3)) if t < ANG1 + 1 else 0.0
        rock = max(hot, a_sh)
        bodyc = tuple(int(lerp(c, r_, rock)) for c, r_ in zip(bodyc, (74, 58, 54)))
        bodyc = tuple(int(lerp(c, g_, a_sh)) for c, g_ in zip(bodyc, (96, 92, 90)))
        if aura > 0:                              # heat glow behind him
            g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
            hx, hy = sp["neck"]
            ImageDraw.Draw(g).ellipse(((hx - 200 * z) * K / 4, (hy - 160 * z) * K / 4, (hx + 200 * z) * K / 4, (hy + 300 * z) * K / 4),
                                      (255, 90, 20, int(110 * aura)))
            st.alpha_composite(g.filter(ImageFilter.GaussianBlur(45)).resize(st.size, Image.BILINEAR))
    figure(lay, sp, sc, light=(0.4, -0.9), body=bodyc)
    d = ImageDraw.Draw(lay)
    shirt = SHIRT[nm]
    if nm == "ANGER":
        shirt = tuple(int(lerp(lerp(c, h, 0.6 * aura), g_, 0.8 * a_sh)) for c, h, g_ in zip(shirt, (110, 20, 14), (70, 66, 66)))
    outfit(d, sp, shirt, 1, legs=False)
    # face drawn at the base size then scaled with the head
    hx, hy = sp["head"]
    fl = Image.new("RGBA", (120 * K, 120 * K), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fl)
    face(fd, {"head": (60 * K / K, 60)}, ex, 1, t)
    zz = sc / S * 1.0
    fw = max(2, int(120 * K * zz))
    fl = fl.resize((fw, fw), Image.LANCZOS)
    lay.alpha_composite(fl, (int(hx * K - fw / 2), int(hy * K - fw / 2)))
    d = ImageDraw.Draw(lay)
    if nm == "EGO" and ex not in ("shocked", "cry", "sad"):        # sunglasses
        poly(d, [(hx - 22 * z, hy - 6 * z), (hx + 26 * z, hy - 6 * z), (hx + 22 * z, hy + 8 * z), (hx - 18 * z, hy + 8 * z)], (12, 12, 16, 255))
        line(d, [(hx - 12 * z, hy - 3 * z), (hx - 4 * z, hy - 3 * z)], (120, 120, 140, 255), 2)
    if nm == "???":                               # the red scarf
        nx, ny = sp["neck"]
        ell(d, nx, ny + 2 * z, 21 * z, 11 * z, (214, 44, 44, 255))
        for k, ln in enumerate((110, 85)):
            pts_t, pts_b = [], []
            for j in range(11):
                v = j / 10
                px = nx + 10 * z + v * ln * z
                py = ny + 8 * z + v * (38 + 12 * k) * z + (8 + 14 * v) * z * math.sin(t * 11 - v * 7 + k * 1.3)
                wd = (12 - 4 * v) * z
                pts_t.append((px, py - wd / 2))
                pts_b.append((px, py + wd / 2))
            poly(d, pts_t + pts_b[::-1], (150, 24, 28, 255) if k else (214, 44, 44, 255))
    if nm == "ANGER" and t >= 14.0:
        amt = clamp((t - 14.0) / 2.0)
        cracks(lay, sp, z, t, amt, a_sh)
        if aura > 0.2:                            # glowing embers rising off him
            rng = np.random.default_rng(4)
            for i in range(16):
                ph = (t * 0.9 + i / 16) % 1.0
                ex_ = sp["neck"][0] + (rng.uniform(-110, 110) + 20 * math.sin(t * 3 + i)) * z
                ey_ = sp["hip"][1] - (40 + 420 * ph) * z
                ell(d, ex_, ey_, 3.5 * z, 3.5 * z, (255, 190, 80, int(255 * aura * (1 - ph))))
        if a_sh > 0:
            chunks(lay, sp, z, t, ANG1 + 0.3)
            smoke(lay, sp, z, t, a_sh * 0.6 * (1 - clamp((t - ANG1 - 1.6) / 0.6)))
    if strain_ > 0.5 and nm != "ANGER":           # sweat
        rng = np.random.default_rng(len(nm))
        for k in range(6):
            ph = (t * 1.6 + k / 6) % 1.0
            sx = rng.choice([-1, 1])
            ell(d, hx + sx * (20 + 90 * ph) * z, hy - 20 * z - 60 * ph * z + 160 * ph * ph * z, 4 * z, 6 * z, (150, 200, 255, int(230 * (1 - ph))))
    return sp, sc


def crowd(im, s):
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(5)
    for k in range(15):
        x = 20 + k * 74 + rng.uniform(-10, 10)
        y = 1800 + 6 * math.sin(s * 5 + k)
        d.ellipse((x - 36, y, x + 36, y + 110), fill=(6, 6, 12, 255))
        d.ellipse((x - 24, y - 40, x + 24, y + 8), fill=(6, 6, 12, 255))
    if 4.0 <= s < DROP["EGO"] + 0.4:
        for k in range(15):
            x = 20 + k * 74
            if (int(s * 6) + k) % 4 == 0:
                d.rounded_rectangle((x + 10, 1730, x + 30, 1768), 4, fill=(255, 255, 255, 255))
                g = Image.new("RGBA", im.size, (0, 0, 0, 0))
                ImageDraw.Draw(g).ellipse((x - 40, 1700, x + 80, 1800), fill=(255, 255, 255, 90))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
                d = ImageDraw.Draw(im)
    if 18.9 <= s < FB0:                           # Part 1 comments, held up as signs
        for j, (txt, x, t0) in enumerate((("OBSESSION", 250, 18.9), ("FOCUS", 830, 19.2), ("MY DAD", 560, 19.5))):
            k = smooth(prog(s, t0, t0 + 0.3))
            if k <= 0:
                continue
            y = 1560 + (1 - k) * 260 + 10 * math.sin(s * 4 + j * 2)
            f = font("InterDisplay-Bold.otf", 40)
            tw = d.textlength(txt, font=f) + 50
            d.rectangle((x - 5, y + 40, x + 5, y + 260), fill=(70, 54, 40, 255))
            d.rounded_rectangle((x - tw / 2, y - 40, x + tw / 2, y + 44), 6, fill=(245, 242, 232, 255), outline=(10, 10, 12, 255), width=4)
            PW.spaced(d, x, y - 24, txt, f, (20, 20, 26, 255), 2)


# ---------------------------------------------------------------- the Part 1 recap
def recap_frame(s):
    k = min(3, int(s / 0.5))
    nm, t0 = RECAP[k]
    t = t0 + (s - 0.5 * k)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", os.path.join(HERE, "who-is-it.mp4"), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    im = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for y in range(0, 400):
        gd.line([(0, y), (W, y)], fill=(6, 6, 9, int(255 * min(1, (400 - y) / 60))))
    im.alpha_composite(g)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 110, 120, W / 2 + 110, 186), 14, fill=(200, 30, 38, 255))
    PW.spaced(d, W / 2, 128, "PART 1", font("InterDisplay-Bold.otf", 44), (255, 255, 255, 255), 6)
    ph = s - 0.5 * k
    if k > 0 and ph < 0.08:
        im = whip(im, 1 - ph / 0.08)
    return im


# ---------------------------------------------------------------- the flashback (sepia): DAY 1 -> DAY 365
FB_DAYS = [(FB0, 1, 0), (FB0 + 1.0, 1, 0), (FB0 + 1.55, 365, 100)]


def fb_frame(s):
    u = s - FB0
    cam = PCam((40, 290, 0), 0.3, 0.08, 640, 1500, W, H, 0.5)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    d = ImageDraw.Draw(st)
    poly(d, [(0, 0), (W, 0), (W, H), (0, H)], (40, 34, 30, 255))
    P = cam.pt
    poly(d, [P((-1500, 0, -300)), P((1500, 0, -300)), P((1500, 0, 1200)), P((-1500, 0, 1200))], (26, 22, 20, 255))
    poly(d, [P((-1500, 0, 600)), P((1500, 0, 600)), P((1500, 1300, 600)), P((-1500, 1300, 600))], (48, 40, 34, 255))
    for xx in (-700, -100, 500):
        line(d, [P((xx, 0, 600)), P((xx, 1300, 600))], (36, 30, 26, 255), 4)
    fb_bar = 470.0
    for px in (-180, 260):
        line(d, [P((px, 0, 0)), P((px, fb_bar + 30, 0))], (10, 10, 12, 255), 20)
        line(d, [P((px, 0, 0)), P((px, fb_bar + 30, 0))], (60, 56, 52, 255), 14)
    line(d, [P((-180, fb_bar, -4)), P((260, fb_bar, -4))], (10, 10, 12, 255), 14)
    line(d, [P((-180, fb_bar, -4)), P((260, fb_bar, -4))], (170, 165, 155, 255), 9)
    x = 40.0
    if u < 1.0:                                   # DAY 1: hangs, shakes hard, drops in under a second
        td = 0.45
        if u < td:
            p, ex = hang(x, u, 9.0, bar=fb_bar, pull=(0.6 * u / td, 1.0)), "nervous"      # halfway up... and no more
        else:
            pre = hang(x, td, 9.0, bar=fb_bar, pull=(0.6, 1.0))
            v = u - td
            lowp = min(pre["fl"][1], pre["fr"][1]) - 4
            if v < 0.2:
                f = v / 0.2
                p = {j: a - np.array([0, lowp * f * f, 0]) for j, a in pre.items()}
            else:
                base = {j: a - np.array([0, lowp, 0]) for j, a in pre.items()}
                q = pose3(L.KO, lerp(0.7, 1.45, clamp((v - 0.2) / 0.7)), (x + 20, 0.0), 0.3, S)
                p = blend3(base, q, smooth(clamp((v - 0.2) / 0.1)))
            ex = "sad"
    else:
        p, ex = hang(x, u, 2.5 * (1 - clamp((u - 1.7) / 0.5)) + 0.5, bar=fb_bar, pull=((u - 1.0) * 2.2, 1.0)), "determined"
    char(st, cam, "???", p, ex, s, strain_=0.6 if u < 0.45 else 0.0)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    g = a.mean(axis=2, keepdims=True)
    sep = np.clip(g * np.array([1.12, 0.92, 0.68]) + np.array([30, 18, 4]), 0, 255)
    sep = sep * (0.55 + 0.45 * lift2.VIG) + np.random.default_rng(int(s * 30)).normal(0, 7, a.shape[:2])[..., None]
    im = Image.fromarray(np.clip(sep, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    for k in range(6):
        xx = (k * 173 + int(s * 300) * 37) % W
        d.line([(xx, 0), (xx + 4, H)], fill=(255, 240, 210, 40), width=2)
    day, secs = 1, 4
    for (a0, d0, s0), (a1, d1, s1) in zip(FB_DAYS, FB_DAYS[1:]):
        if s >= a0:
            k = smooth(clamp((s - a0) / (a1 - a0))) if s < a1 else 1.0
            day, secs = int(lerp(d0, d1, k)), lerp(s0, s1, k)
    if u < 1.0:
        secs = 0
    d.rounded_rectangle((W / 2 - 230, 150, W / 2 + 230, 350), 20, fill=(30, 24, 18, 220), outline=(230, 210, 170, 200), width=3)
    PW.spaced(d, W / 2, 162, f"DAY {day}", font("InterDisplay-Bold.otf", 96), (250, 236, 205, 255), 4)
    PW.spaced(d, W / 2, 284, f"REPS {int(secs)}", font("Inter-SemiBold.otf", 40), (220, 196, 150, 255), 6)
    if u < 0.12:
        im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(200 * (1 - u / 0.12)))))
    return im


# ---------------------------------------------------------------- the frame
def hud(d, s):
    d.rounded_rectangle((W / 2 - 190, 80, W / 2 + 190, 250), 26, fill=(26, 10, 6, 225), outline=(255, 130, 40, 220), width=4)
    pop = max([1 - (s - v) / 0.25 for v in list(DROP.values()) + [REVEAL] if 0 <= s - v < 0.25] + [0])
    PW.spaced(d, W / 2, 94, "REPS", font("Inter-SemiBold.otf", 24), (255, 170, 90, 255), 8)
    PW.spaced(d, W / 2, 120 - 6 * pop, str(leader(s) if s < FB0 else count("???", s)), font("InterDisplay-Bold.otf", int(84 + 18 * pop)),
              (255, 255, 255 - int(120 * pop), 255), 4)
    for k in range(4):                            # one light per hanger
        on = k < hanging(s)
        cx = W / 2 - 54 + k * 36
        d.ellipse((cx - 10, 222 - 10, cx + 10, 222 + 10), fill=(60, 230, 140, 255) if on else (60, 60, 70, 255))


def frame_story(s):
    return np.asarray(brand.tag(Image.fromarray(_frame(s)).convert("RGBA")).convert("RGB"))


def _frame(s):
    if s < J0:
        return np.asarray(recap_frame(s).convert("RGB"))
    if FB0 <= s < FB1:
        return np.asarray(fb_frame(s).convert("RGB"))
    cam, shake = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    sky(st)
    stands(st, cam, s)
    pit(st, cam, s)
    platform(st, cam, s)
    splash(st, cam, 0, 560, s - CRATE - 0.75, 1.6)
    for nm in ORDER:
        lift2.spot(st, cam, X[nm], 0.7 if s < DROP.get(nm, 99) else 0.2, (255, 225, 190))
    rig(st, cam, s)
    net(st, cam, s)
    tags = []
    order = sorted(ORDER, key=lambda n: -cam.depth((X[n], 400, 0)))
    for nm in order:
        p, ex, alive = body(nm, s)
        td = DROP.get(nm, 99)
        aura = heat(s) if nm == "ANGER" and alive else 0.0
        glow = 0.8 * smooth(clamp((s - REVEAL) / 0.8)) if nm == "???" else 0.0
        strain_ = clamp(tremble(nm, s) / 9.0) if alive else 0.0
        sp, sc = char(st, cam, nm, p, ex, s, aura, glow, strain_)
        if sp:
            tags.append((nm, sp, alive))
        steam(st, cam, X[nm], s - td - TF)
        if nm == "???" and BEND <= s < BEND + 0.9:
            for px in (-640, 640):
                L.sparks(st, cam, (px, BAR, 0), (s - BEND) % 0.6, 14, int(s * 5) + px + 700)
    im = lift2.post(st.resize((W, H), Image.LANCZOS))
    for td in DROP.values():
        tau = s - td - TF
        if 0 <= tau < 0.1:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 235, 210, int(120 * (1 - tau / 0.1)))))
    if shake > 0:
        im = Image.fromarray(np.roll(np.asarray(im), (int(shake * 10 * math.sin(s * 91)), int(shake * 10 * math.cos(s * 77))), axis=(0, 1)))
    if SHOTS[[j for j in range(len(SHOTS)) if SHOTS[j][0] <= s][-1]][1] != "down":
        crowd(im, s)
    d = ImageDraw.Draw(im)
    for nm, sp, alive in tags:
        fx = (sp["fl"][0] + sp["fr"][0]) / 2
        fy = max(sp["fl"][1], sp["fr"][1]) + 36
        if alive and 0 < fx < W and fy < 1700 and s < REVEAL:
            PW.spaced(d, fx, fy, nm, font("InterDisplay-Bold.otf", 30), TAG[nm] + (255,), 4)
    lay = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    heads = {nm: sp["head"] for nm, sp, a in tags}
    for t0, t1, txt, who in ((4.4, 5.8, "TOO EASY!", "EGO"), (6.9, 7.5, "ONE HAND! LOOK!", "EGO"), (9.0, 10.4, "DON'T LOOK DOWN...", "FEAR"),
                             (11.7, 12.5, "TOO HIGH!", "FEAR"), (14.0, 15.4, "AAAARGH!", "ANGER"), (16.8, 17.5, "WHY... SO... HEAVY", "ANGER")):
        if who in heads:
            hx, hy = heads[who]
            R.bubble(lay, s, t0, t1, txt, min(W - 400, max(400, hx)), max(420, hy - 110), 56)
    im.alpha_composite(lay.resize((W, H), Image.LANCZOS))
    d = ImageDraw.Draw(im)
    for who in ORDER:                             # each one's own count, popping on every rep
        n = count(who, s)
        if who in heads and n > 0 and s < DROP.get(who, 99) + 0.8 and 120 < heads[who][0] < W - 120 and heads[who][1] > 420:
            if FB0 <= s < FB1:
                continue
            ph = phase(who, s)
            top = 1.05 + (n - 1) * PULL_T
            pop = 1 - clamp((ph - top) / 0.5) if who != "???" or not (18.8 <= s < REVEAL) else 0.5
            hx, hy = heads[who]
            col = TAG[who] if who != "???" else GOLD
            PW.spaced(d, min(W - 110, max(110, hx + 170)), hy - 70 - 16 * pop, f"{n}", font("InterDisplay-Bold.otf", int(60 + 30 * pop)), col + (255,), 2)
    if 18.8 <= s < REVEAL:                        # fast-forward badge
        a = int(255 * (0.6 + 0.4 * (int(s * 6) % 2)))
        PW.spaced(d, W / 2, 340, ">> FAST FORWARD", font("InterDisplay-Bold.otf", 34), (255, 255, 255, a), 3)
    if s < FB1:
        hud(d, s)
        if s < REVEAL:
            ln = [l for t0, l in LINES if s >= t0][-1]
            t0 = [t0 for t0, l in LINES if s >= t0][-1]
            PW.spaced(d, W / 2, 282, ln, font("InterDisplay-Bold.otf", 46), (255, 255, 255, int(255 * smooth(prog(s, t0, t0 + 0.2)))), 4)
        if s < J0 + 1.0:
            a = smooth(prog(s, J0, J0 + 0.15)) * (1 - smooth(prog(s, J0 + 0.8, J0 + 1.0)))
            text(im, W / 2, 400, "PART 2", 150, a=a)
    if REVEAL <= s < FB0:
        v = s - REVEAL
        word = ("???" if int(v * 40) % 2 else "DISC?PL?NE") if v < 0.3 else "DISCIPLINE"
        text(im, W / 2, 1330, word, 120, col=(255, 214, 90), a=smooth(prog(v, 0.0, 0.15)))
    if s >= FB1:
        v = s - FB1
        if v < 0.1:
            im = whip(im, 1 - v / 0.1)
        if s >= FB1 + 0.35:
            text(im, W / 2, 300, "THE BAR CHANGED.", 92, a=smooth(prog(s, FB1 + 0.35, FB1 + 0.6)))
        if s >= FB1 + 0.8:
            text(im, W / 2, 430, "HE DIDN'T.", 110, col=GOLD, a=smooth(prog(s, FB1 + 0.8, FB1 + 1.05)))
    for t0, nm in SHOTS[1:]:
        if abs(s - t0) < 0.08 and nm not in ("fb", "end") and not isinstance(nm, tuple):
            im = whip(im, 1 - abs(s - t0) / 0.08)
    if REVEAL <= s < REVEAL + 0.1:
        im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(220 * (1 - (s - REVEAL) / 0.1)))))
    return np.asarray(im.convert("RGB"))


# ---------------------------------------------------------------- render + audio
VDUR = DUR / SPEED
NF = int(round(VDUR * FPS))


def vt(s):
    return s / SPEED


def render(i):
    return frame_story(i / FPS * SPEED).tobytes()


MUSIC, HIT = "The Escalation.mp3", 308.0


def splash_sfx(dur=1.2, seed=5):
    n = int(dur * SR)
    return noise(dur, seed, lo=150, hi=9000)[:n] * env(n, 0.003, dur * 0.8) * (1 + 0.5 * np.sin(np.arange(n) / SR * 2 * np.pi * 9))


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - vt(REVEAL), VDUR), 0.0, 1.0, fin=0.05, fout=0.8)
    for k in range(4):
        mix_in(out, noise(0.25, 2 + k, lo=400, hi=6000)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.01, 0.2), vt(0.5 * k), 0.25, 0.0)
    mix_in(out, noise(0.3, 9, lo=200, hi=5000)[:int(0.3 * SR)] * np.linspace(0, 1, int(0.3 * SR)) ** 2, vt(J0) - 0.25, 0.3, 0.0)
    for k in range(4):
        mix_in(out, tone(1300 + 90 * k, 0.25, (1, 2.4, 5.1), a=0.001, d=0.18), vt(GRAB - 0.05 + 0.04 * k), 0.07, 0.0)
    at = vt(CRATE + 0.35)                         # the platform hits the water
    mix_in(out, splash_sfx(1.6, 4), at, 0.8, 0.0)
    mix_in(out, tone(50, 0.8, (1, 0.5), a=0.001, d=0.6), at, 0.5, 0.0)
    for nm, td in DROP.items():
        mix_in(out, noise(0.4, 7, lo=1500, hi=8000)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.005, 0.3), vt(td - 0.1), 0.18, 0.0)
        w = noise(TF, 3, lo=300, hi=4000)[:int(TF * SR)] * np.linspace(0, 1, int(TF * SR)) ** 2
        mix_in(out, w, vt(td), 0.25, 0.0)
        mix_in(out, splash_sfx(1.2, 6 + len(nm)), vt(td + TF), 0.85, 0.0)
        mix_in(out, tone(60, 0.6, (1, 0.5), a=0.001, d=0.5), vt(td + TF), 0.4, 0.0)
    for k in range(int((FB0 - 18.8) / 0.8)):
        at = vt(18.8 + k * 0.8)
        mix_in(out, tone(55, 0.18, (1,), a=0.002, d=0.12), at, 0.35, 0.0)
        mix_in(out, tone(50, 0.18, (1,), a=0.002, d=0.12), at + 0.18, 0.25, 0.0)
    mix_in(out, noise(1.2, 11, lo=200, hi=3000)[:int(1.2 * SR)] * env(int(1.2 * SR), 0.05, 0.6), vt(14.0), 0.25, 0.0)
    mix_in(out, tone(80, 1.2, (1, 1.5, 2.2), a=0.01, d=1.0), vt(REVEAL), 0.4, 0.0)
    mix_in(out, noise(0.5, 13, lo=500, hi=6000)[:int(0.5 * SR)] * env(int(0.5 * SR), 0.01, 0.4), vt(FB0) - 0.1, 0.25, 0.0)
    tt = np.arange(int(1.0 * SR)) / SR
    groan = np.sin(2 * np.pi * (70 + 25 * np.sin(tt * 9)) * tt) * env(len(tt), 0.1, 0.9)
    mix_in(out, groan, vt(BEND), 0.35, 0.0)
    for k in range(3):
        mix_in(out, tone(2200 + 300 * k, 0.2, (1, 2.7), a=0.001, d=0.15), vt(BEND + 0.1 + 0.25 * k), 0.06, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "hang"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.2, 1.7, 2.3, 2.9, 3.6, 5.8, 7.9, 9.4, 10.9, 12.3, 13.4, 14.6, 17.0, 18.6,
                                                  19.8, 21.4, 22.6, 23.6, 24.4, 25.6]
        cols = 5
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, "hang", "stills.png")
        sheet.save(p)
        print(p, "story", DUR, "video", round(VDUR, 1))
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "24",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(3) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
