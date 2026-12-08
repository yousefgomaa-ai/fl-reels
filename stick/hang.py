#!/usr/bin/env python3
"""WHO IS ??? PART 2 - the hang. Same four (FEAR, EGO, ANGER, ???) on the same dark stage. They jump from crates, grab
a high bar, the crates drop away and the clock runs. EGO lets go with one hand to wave at the crowd and slips (0:30).
FEAR looks down, the floor stretches away, he slips (1:00). ANGER screams, burns hot and burns out (2:00). ??? shakes
but holds. He is DISCIPLINE: a sepia flashback DAY 1 -> DAY 365. The bar bends. He doesn't.
THE BAR CHANGED. / HE DIDN'T.
Motion: jump 14_07, hanging legs 01_12, wave 141_16, landings 90_18 / 69_70, run 09_01, squat 13_29 (all CMU).
Hands are locked on the bar (as in Part 1). The opener reuses four shots of Part 1 (stick/who-is-it.mp4).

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
import lift2  # noqa  (patches the Part 1 look into lift)
import lift as L  # noqa
import race as R  # noqa
import perfect_wave as PW  # noqa
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
SPEED = 1.1
S = L.S
HERE = os.path.dirname(os.path.abspath(__file__))
X = {nm: L.LIFTERS[nm][0] for nm in L.ORDER}
COL = {nm: L.LIFTERS[nm][2] for nm in L.ORDER}
HANGL, JUMP, WAVE = "001/01_12", "014/14_07", "141/141_16"
KO, RUN, LAY, SQ = L.KO, L.RUN, L.LAY, L.SQ
BAR = 760.0              # bar height
BOX = 410.0              # crate top (they jump from here)
J0, J1 = 2.0, 2.95       # jump (story time) -> clip 12.55 .. 13.5
GRAB = 2.95
CRATE = 3.25             # the crates drop away
TF = 0.42                # free fall time
DROP = {"EGO": 7.6, "FEAR": 12.6, "ANGER": 17.6}
REVEAL, FB0, FB1, END, DUR = 21.0, 22.0, 24.8, 27.2, 28.4
TKEYS = [(CRATE, 0), (DROP["EGO"], 30), (DROP["FEAR"], 60), (DROP["ANGER"], 120), (19.6, 180), (REVEAL, 420), (FB0, 600)]
LINES = [(2.0, "PART 2. NO WEIGHTS."), (CRATE, "JUST HANG. LAST ONE WINS."), (4.6, "EGO NEEDS AN AUDIENCE."),
         (DROP["EGO"], "EGO: 0:30."), (8.8, "FEAR LOOKS DOWN."), (DROP["FEAR"], "FEAR: 1:00."), (13.8, "ANGER BURNS HOT..."),
         (15.8, "...AND BURNS OUT."), (DROP["ANGER"], "ANGER: 2:00."), (18.8, "??? IS SHAKING TOO."), (19.9, "BUT HE WON'T LET GO.")]
RECAP = [("FEAR", 15.0), ("EGO", 7.0), ("ANGER", 24.1), ("???", 2.9)]       # Part 1 video times, 0.5 s each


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
    """the bar bends under ??? at the end"""
    return 70 * smooth(clamp((s - 24.9) / 0.9))


def bar_y(x, s):
    k = sag(s)
    if k <= 0:
        return BAR
    return BAR - k * math.exp(-((x - X["???"]) / 260) ** 2)


# ---------------------------------------------------------------- poses
def _pp(s, rate=1.0, ph=0.0):
    u = (s * rate + ph) % 5.6
    return 18.6 + (u if u < 2.8 else 5.6 - u)


def hang(nm, s, A, bar=None, grip=52, rate=1.0, one=0.0, slide=0.0):
    """hanging: legs from the capture (01_12) under the hip, hands locked on the bar, tremble A.
    one = 0..1 how far the right hand has left the bar (EGO's wave, CMU 141_16)."""
    x = X[nm] if isinstance(nm, str) else nm
    sd = x * 0.013
    src = pose3(HANGL, _pp(s, rate, sd), (0, 0.0), L.FACE, S)
    sw = 6 * math.sin(s * 1.7 + sd)
    hands = {}
    for side, sx in (("l", -1), ("r", 1)):
        hx = x + sx * (grip + slide) * S
        hands[side] = np.array([hx + 0.3 * A * lift2._jit(s, sd + 10 + sx), (bar_y(hx, s) if bar is None else bar)
                                + 0.4 * A * lift2._jit(s, sd + 14 + sx), -4.0])
    top = (hands["l"] + hands["r"]) / 2
    tx = A * lift2._jit(s, sd + 3)
    neck = np.array([x + sw * 0.3 + tx - one * 40 * S, top[1] - 118 * S + 0.4 * A * lift2._jit(s, sd + 4), 0.0])
    p = {"hl": hands["l"], "hr": hands["r"], "neck": neck}
    p["head"] = neck + np.array([0.5 * A * lift2._jit(s, sd + 6) - one * 8, 40 * S, 6])
    hip = neck + np.array([sw - one * 14, -104 * S, 0])
    p["hip"] = hip
    for j in ("kl", "fl", "kr", "fr"):
        p[j] = hip + (src[j] - src["hip"]) + np.array([sw * (1.6 if j[0] == "f" else 1.0) + 0.5 * A * lift2._jit(s, sd + len(j) + ord(j[1])), 0, 0])
    if one > 0:                                   # the free hand waves (capture: hand relative to the neck)
        wv = pose3(WAVE, 0.35 + (s * 1.0) % 1.15, (0, 0.0), L.FACE, S)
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
    """standing on the crate, the capture's jump (14_07); at the top the hands meet the bar"""
    x = X[nm]
    off = {"FEAR": 0.08, "EGO": -0.04, "???": 0.0, "ANGER": 0.04}[nm]
    u = clamp((s - J0 - off) / (J1 - J0))
    q = pose3(JUMP, 12.55 + 0.95 * u, (x, 0.0), L.FACE, S)
    q = {j: a + np.array([0, BOX - 10, 0]) for j, a in q.items()}
    if s >= J1 + off - 0.14:                      # grab
        k = smooth(clamp((s - (J1 + off - 0.14)) / 0.18))
        q = blend3(q, hang(nm, s, 1.0), k)
    return q


def fallen(nm, s, td, pre):
    """free fall from the bar, then a CMU landing: EGO knocked flat (90_18), FEAR crouch then runs (09_01),
    ANGER folds (69_70)"""
    v = s - td
    x = X[nm]
    if v < TF:
        f = v / TF
        dy = (min(pre["fl"][1], pre["fr"][1]) - 4) * f * f
        p = {j: a - np.array([0, dy, 0]) for j, a in pre.items()}
        for h_, sx in (("hl", -1), ("hr", 1)):    # the arms fly up a little as he drops
            p[h_] = p[h_] + np.array([sx * 18 * f, 20 * f, 0])
        return p, "shocked"
    w = v - TF
    base = {j: a - np.array([0, min(pre["fl"][1], pre["fr"][1]) - 4, 0]) for j, a in pre.items()}
    if nm == "EGO":
        q = pose3(KO, lerp(0.7, 1.45, clamp(w / 0.75)), (x + 30 * clamp(w / 0.75), 0.0), 0.3, S)
        ex = "shocked" if w < 1.2 else "sad"
    elif nm == "FEAR":
        if w < 0.45:
            q = pose3(SQ, 32.3, (x, 0.0), L.FACE, S)
        else:
            rx = x - 520 * min(w - 0.45, 3.0)
            q = pose3(RUN, 0.3 + ((rx / 300) % 1.0) * 0.742, (rx, 40.0), math.pi, S)
        ex = "shocked"
    else:
        q = pose3(LAY, lerp(2.5, 3.3, clamp(w / 0.6)), (x, 0.0), L.FACE, S)
        ex = "sad"
    low = min(q["fl"][1], q["fr"][1], q["hip"][1] - 30)
    q = {j: a - np.array([0, max(0, low - 4) * (nm != "EGO"), 0]) for j, a in q.items()}
    return blend3(base, q, smooth(clamp(w / 0.12))), ex


def tremble(nm, s):
    if nm == "EGO":
        return 1.5 + 6 * clamp((s - 5.6) / 2.0)
    if nm == "FEAR":
        return 2.5 + 3 * clamp((s - 8.8) / 1.5) + 9 * clamp((s - 11.6) / 1.0)
    if nm == "ANGER":
        return 3 + 6 * clamp((s - 14.0) / 0.4) + 7 * clamp((s - 16.0) / 1.6)
    a = 0.6 + 4.0 * smooth(clamp((s - 18.8) / 1.2))
    return a * (1 - 0.75 * smooth(clamp((s - REVEAL) / 0.6))) + 0.3 * clamp((s - 24.9) / 0.4) * (s < 26)


def body(nm, s):
    """pose, expression, alive"""
    if s < J0 + 2:
        if s < GRAB + 0.2:
            return jump(nm, s), ("smug" if nm == "EGO" else "determined"), True
    td = DROP.get(nm, 99)
    A = tremble(nm, s)
    if s < td:
        one, slide, rate = 0.0, 0.0, 1.0
        ex = {"FEAR": "nervous", "EGO": "smug", "ANGER": "angry"}.get(nm, "neutral")
        if nm == "EGO":
            one = smooth(clamp((s - 5.2) / 0.25)) * (1 - smooth(clamp((s - 7.0) / 0.2)))
            slide = 14 * clamp((s - 7.1) / 0.5)
            if s > 6.9:
                ex = "nervous"
            if s > 7.3:
                ex = "shocked"
        if nm == "FEAR":
            slide = 10 * clamp((s - 11.8) / 0.8)
            if s > 11.9:
                ex = "shocked"
        if nm == "ANGER":
            rate = 1.0 + 1.6 * clamp((s - 14.0) / 0.3) * (1 - 0.7 * clamp((s - 16.2) / 1.0))     # kicking legs
            if s > 16.8:
                ex = "tired"
        return hang(nm, s, A, rate=rate, one=one, slide=slide), ex, True
    pre = hang(nm, td, tremble(nm, td - 0.01), slide=14 if nm == "EGO" else (10 if nm == "FEAR" else 0))
    p, ex = fallen(nm, s, td, pre)
    return p, ex, False


# ---------------------------------------------------------------- camera
SHOTS = [(J0, "wide"), (4.0, "EGO"), (DROP["EGO"] - 0.05, ("fall", "EGO")), (8.8, "FEAR"), (10.5, "down"), (11.6, "FEAR"),
         (DROP["FEAR"] - 0.05, ("fall", "FEAR")), (13.8, "ANGER"), (DROP["ANGER"] - 0.05, ("fall", "ANGER")), (18.8, "???"),
         (REVEAL, "reveal"), (FB0, "fb"), (FB1, "end")]


def shot(sh, s):
    """target, dist, yaw, pitch, f"""
    if sh == "wide":
        return (0.0, 470, 0.0), 1560, 0.0, 0.05, 1500
    if sh == "down":                              # FEAR looks down: a dolly-zoom, the floor falls away
        k = smooth(clamp((s - 10.5) / 1.1))
        x = X["FEAR"]
        dist = lerp(1380, 1080, k)
        f = 1500 * (dist - 640) / (1380 - 640)
        return (x + 20, 0.0, 60.0), dist, 0.12, 1.02, f
    if sh == "reveal":
        return (X["???"], BAR - 210, 0.0), 560, 0.0, 0.04, 1500
    if sh == "end":
        k = smooth(clamp((s - FB1) / 2.0))
        return (X["???"] * (1 - 0.4 * k), lerp(BAR - 230, 440, k), 0.0), lerp(700, 1500, k), 0.0, 0.05, 1500
    if sh == "fb":
        return (X["???"], BAR - 230, 0.0), 700, 0.0, 0.05, 1500
    if isinstance(sh, tuple):                     # follow the fall down, orbiting
        nm = sh[1]
        td = DROP[nm]
        k = smooth(clamp((s - td + 0.05) / 1.1))
        return (X[nm], lerp(BAR - 260, 160, smooth(clamp((s - td) / 0.6))), 0.0), 900, -0.6 + 1.2 * k, 0.08, 1500
    return (X[sh], BAR - 225, 0.0), 650, 0.0, 0.04, 1500


def camera(s):
    i = max([j for j in range(len(SHOTS)) if SHOTS[j][0] <= s] + [0])
    tgt, dist, yaw, pitch, f = shot(SHOTS[i][1], s)
    if i > 0 and SHOTS[i][1] not in ("down", "fb") and SHOTS[i - 1][1] not in ("down",):
        t0 = SHOTS[i][0]
        k = smooth(clamp((s - t0) / 0.45))
        if k < 1:
            a = shot(SHOTS[i - 1][1], s)
            tgt = tuple(lerp(u, v, k) for u, v in zip(a[0], tgt))
            dist, yaw, pitch, f = lerp(a[1], dist, k), lerp(a[2], yaw, k), lerp(a[3], pitch, k), lerp(a[4], f, k)
        if not isinstance(SHOTS[i][1], tuple):
            dist *= 1 - 0.05 * smooth(clamp((s - t0) / 3.0))
    yaw += 0.05 * math.sin(s * 0.5)
    shake = 0.0
    for td in DROP.values():
        if 0 <= s - td - TF < 0.4:
            shake = 1 - (s - td - TF) / 0.4
    if 0 <= s - CRATE - 0.4 < 0.3:
        shake = max(shake, 0.6 * (1 - (s - CRATE - 0.4) / 0.3))
    if 24.9 <= s < 26.0:
        shake = max(shake, 0.35)
    return PCam(tgt, yaw, pitch, dist, f, W, H, 0.5), shake


# ---------------------------------------------------------------- set
def floor(st, cam):
    d = ImageDraw.Draw(st)
    hi = cam.fw[1] < -0.5
    z0 = cam.C[2] + 140 if cam.fw[1] > -0.5 else -900
    P = cam.pt
    poly(d, [P((-2200, 0, z0)), P((2200, 0, z0)), P((2200, 0, 1500)), P((-2200, 0, 1500))], (22, 20, 24, 255))
    for zz in np.arange(-800, 1500, 110):         # boards
        if zz > z0:
            line(d, [P((-2200, 0, zz)), P((2200, 0, zz))], (60, 56, 64, 255) if hi else (38, 35, 40, 255), 3 if hi else 2)
    for xx in np.arange(-2200, 2201, 220):
        line(d, [P((xx, 0, max(z0, -800))), P((xx, 0, 1500))], (52, 48, 56, 255) if hi else (32, 30, 34, 255), 3 if hi else 2)


def crate(st, cam, x, y):
    if y < -5:
        return
    d = ImageDraw.Draw(st)
    P = cam.pt
    w, z0, z1 = 100, -70, 70
    top = [P((x - w, y, z0)), P((x + w, y, z0)), P((x + w, y, z1)), P((x - w, y, z1))]
    front = [P((x - w, y, z0)), P((x + w, y, z0)), P((x + w, y - BOX, z0)), P((x - w, y - BOX, z0))]
    side_x = x + w if cam.C[0] > x + w else x - w
    side = [P((side_x, y, z0)), P((side_x, y, z1)), P((side_x, y - BOX, z1)), P((side_x, y - BOX, z0))]
    poly(d, side, (52, 36, 26, 255))
    poly(d, front, (78, 54, 38, 255))
    poly(d, top, (104, 74, 50, 255))
    for k in range(1, 5):
        yy = y - BOX * k / 5
        line(d, [P((x - w, yy, z0)), P((x + w, yy, z0))], (56, 38, 26, 255), 3)
    line(d, [P((x - w, y, z0)), P((x + w, y - BOX, z0))], (60, 40, 28, 255), 5)
    for q in (top, front, side):
        line(d, q + [q[0]], (8, 8, 10, 255), 4)


def crate_y(s):
    v = s - CRATE
    if v < 0:
        return BOX
    return max(-10.0, BOX - 0.5 * 5000 * v * v)


def rig(st, cam, s):
    """two black posts and the steel bar (it bends under ??? at the end)"""
    d = ImageDraw.Draw(st)
    P = cam.pt
    for px in (-600, 600):
        sc = cam.scale_at((px, BAR, 0))
        line(d, [P((px, 0, 0)), P((px, BAR + 40, 0))], (8, 8, 10, 255), 30 * sc + 6)
        line(d, [P((px, 0, 0)), P((px, BAR + 40, 0))], (44, 44, 52, 255), 30 * sc)
        line(d, [P((px - 8, 0, 0)), P((px - 8, BAR + 40, 0))], (70, 70, 80, 255), 5 * sc)
        poly(d, [P((px - 60, 0, -50)), P((px + 60, 0, -50)), P((px + 60, 0, 50)), P((px - 60, 0, 50))], (30, 30, 36, 255))
    xs = np.linspace(-600, 600, 49)
    pts = [P((xx, bar_y(xx, s), -4)) for xx in xs]
    sc = cam.scale_at((0, BAR, 0))
    line(d, pts, (8, 8, 10, 255), 16 * sc + 6)
    line(d, pts, (175, 178, 190, 255), 16 * sc)
    line(d, [(a, b - 4 * sc) for a, b in pts], (235, 238, 245, 255), 4 * sc)


def crowd(im, s):
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(5)
    for k in range(15):
        x = 20 + k * 74 + rng.uniform(-10, 10)
        y = 1800 + 6 * math.sin(s * 5 + k)
        d.ellipse((x - 36, y, x + 36, y + 110), fill=(6, 6, 9, 255))
        d.ellipse((x - 24, y - 40, x + 24, y + 8), fill=(6, 6, 9, 255))
    if 4.0 <= s < DROP["EGO"] + 0.4:              # phones for EGO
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
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # cover Part 1's HUD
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
FB_DAYS = [(FB0, 1, 4), (FB0 + 1.0, 1, 4), (FB0 + 1.8, 365, 300)]


def fb_frame(s):
    u = s - FB0
    cam = PCam((40, 290, 0), 0.3, 0.08, 640, 1500, W, H, 0.5)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    d = ImageDraw.Draw(st)
    poly(d, [(0, 0), (W, 0), (W, H), (0, H)], (40, 34, 30, 255))
    P = cam.pt
    poly(d, [P((-1500, 0, -300)), P((1500, 0, -300)), P((1500, 0, 1200)), P((-1500, 0, 1200))], (26, 22, 20, 255))
    poly(d, [P((-1500, 0, 600)), P((1500, 0, 600)), P((1500, 1300, 600)), P((-1500, 1300, 600))], (48, 40, 34, 255))
    for xx in (-700, -100, 500):                  # a garage: wall panels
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
            p = hang(x, u, 9.0, bar=fb_bar)
            ex = "nervous"
        else:
            pre = hang(x, td, 9.0, bar=fb_bar)
            v = u - td
            lowp = min(pre["fl"][1], pre["fr"][1]) - 4
            if v < 0.2:
                f = v / 0.2
                p = {j: a - np.array([0, lowp * f * f, 0]) for j, a in pre.items()}
            else:
                base = {j: a - np.array([0, lowp, 0]) for j, a in pre.items()}
                q = pose3(KO, lerp(0.7, 1.45, clamp((v - 0.2) / 0.7)), (x + 20, 0.0), 0.3, S)
                p = blend3(base, q, smooth(clamp((v - 0.2) / 0.1)))
            ex = "sad"
    else:
        p = hang(x, u, 2.5 * (1 - clamp((u - 1.7) / 0.5)) + 0.5, bar=fb_bar)
        ex = "determined"
    _sp, _sc = L.lifter(st, cam, "???", p, ex, s, 0, 0, 0.6 if u < 0.45 else 0.0)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    g = a.mean(axis=2, keepdims=True)
    sep = np.clip(g * np.array([1.12, 0.92, 0.68]) + np.array([30, 18, 4]), 0, 255)
    sep = sep * (0.55 + 0.45 * lift2.VIG) + np.random.default_rng(int(s * 30)).normal(0, 7, a.shape[:2])[..., None]
    im = Image.fromarray(np.clip(sep, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    for k in range(6):                            # film scratches
        xx = (k * 173 + int(s * 300) * 37) % W
        d.line([(xx, 0), (xx + 4, H)], fill=(255, 240, 210, 40), width=2)
    day, secs = FB_DAYS[0][1], FB_DAYS[0][2]
    for (a0, d0, s0), (a1, d1, s1) in zip(FB_DAYS, FB_DAYS[1:]):
        if s >= a0:
            k = smooth(clamp((s - a0) / (a1 - a0))) if s < a1 else 1.0
            day, secs = int(lerp(d0, d1, k)), lerp(s0, s1, k)
    if u < 0.45:
        secs = 4 * u / 0.45
    d.rounded_rectangle((W / 2 - 230, 150, W / 2 + 230, 350), 20, fill=(30, 24, 18, 220), outline=(230, 210, 170, 200), width=3)
    PW.spaced(d, W / 2, 162, f"DAY {day}", font("InterDisplay-Bold.otf", 96), (250, 236, 205, 255), 4)
    PW.spaced(d, W / 2, 284, f"HELD {mmss(secs)}", font("Inter-SemiBold.otf", 40), (220, 196, 150, 255), 6)
    if u < 0.12:
        im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(200 * (1 - u / 0.12)))))
    return im


# ---------------------------------------------------------------- the frame
def frame_story(s):
    if s < J0:
        return np.asarray(recap_frame(s).convert("RGB"))
    if FB0 <= s < FB1:
        return np.asarray(fb_frame(s).convert("RGB"))
    cam, shake = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    lift2.stage(st, cam, s)
    floor(st, cam)
    for nm in L.ORDER:
        lift2.spot(st, cam, X[nm], 1.0 if s < DROP.get(nm, 99) else 0.25)
    order = sorted(L.ORDER, key=lambda n: -cam.depth((X[n], 400, 0)))
    for nm in order:
        crate(st, cam, X[nm], crate_y(s))
    rig(st, cam, s)
    tags = []
    for nm in order:
        p, ex, alive = body(nm, s)
        aura = smooth(clamp((s - 14.0) / 0.5)) * (1 - smooth(clamp((s - 16.6) / 1.0)) * 0.7) if nm == "ANGER" and alive else 0.0
        glow = 0.7 * smooth(clamp((s - REVEAL) / 0.8)) if nm == "???" else 0.0
        strain_ = clamp(tremble(nm, s) / 9.0) if alive else 0.0
        sp, sc = L.lifter(st, cam, nm, p, ex, s, aura, glow, strain_)
        if sc:
            tags.append((nm, sp, alive))
        td = DROP.get(nm, 99)
        if s >= td:
            tau = s - td - TF
            L.ring(st, cam, X[nm], tau)
            L.dust(st, cam, X[nm], tau)
        if nm == "???" and 24.9 <= s < 25.8:      # the bar bends: sparks off the posts
            for px in (-600, 600):
                L.sparks(st, cam, (px, BAR, 0), (s - 24.9) % 0.6, 14, int(s * 5) + px + 700)
    if 0 <= s - CRATE - 0.4 < 1.0:
        for nm in L.ORDER:
            L.dust(st, cam, X[nm], s - CRATE - 0.4)
    im = lift2.post(st.resize((W, H), Image.LANCZOS))
    for td in DROP.values():                      # grey hit frame + white flash on every landing
        tau = s - td - TF
        if 0 <= tau < 0.25:
            a = np.asarray(im.convert("RGB"), np.float32)
            g_ = np.clip((a.mean(axis=2, keepdims=True) - 128) * 1.35 + 128, 0, 255)
            k = 1 - tau / 0.25
            im = Image.fromarray(np.clip(a * (1 - k) + g_ * k, 0, 255).astype(np.uint8)).convert("RGBA")
            if tau < 0.08:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(170 * (1 - tau / 0.08)))))
    if shake > 0:
        im = Image.fromarray(np.roll(np.asarray(im), (int(shake * 10 * math.sin(s * 91)), int(shake * 10 * math.cos(s * 77))), axis=(0, 1)))
    if SHOTS[[j for j in range(len(SHOTS)) if SHOTS[j][0] <= s][-1]][1] != "down":
        crowd(im, s)
    d = ImageDraw.Draw(im)
    for nm, sp, alive in tags:                    # name tags under the feet
        fx = (sp["fl"][0] + sp["fr"][0]) / 2
        fy = max(sp["fl"][1], sp["fr"][1]) + 36
        if 0 < fx < W and fy < 1700 and s < REVEAL:
            label = nm
            col = COL[nm] if alive else (110, 110, 120)
            if nm == "???" and s >= REVEAL + 0.3:
                label, col = "DISCIPLINE", (255, 214, 90)
            PW.spaced(d, fx, fy, label, font("InterDisplay-Bold.otf", 30), col + (255,), 4)
    lay = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    heads = {nm: sp["head"] for nm, sp, a in tags}
    for t0, t1, txt, who in ((5.2, 6.6, "ONE HAND! LOOK!", "EGO"), (7.0, 7.5, "WAIT-", "EGO"), (9.0, 10.4, "DON'T LOOK DOWN...", "FEAR"),
                             (11.7, 12.5, "TOO HIGH!", "FEAR"), (14.0, 15.4, "AAAARGH!", "ANGER"), (16.8, 17.5, "WHY... SO... HEAVY", "ANGER")):
        if who in heads:
            hx, hy = heads[who]
            R.bubble(lay, s, t0, t1, txt, min(W - 400, max(400, hx)), max(420, hy - 100), 56)
    im.alpha_composite(lay.resize((W, H), Image.LANCZOS))
    if s < FB1:                                   # HUD: hang time + how many still hang + the line
        d.rounded_rectangle((W / 2 - 170, 90, W / 2 + 170, 236), 22, fill=(10, 10, 16, 230), outline=(255, 255, 255, 60), width=2)
        pop = max([1 - (s - v) / 0.25 for v in list(DROP.values()) + [REVEAL] if 0 <= s - v < 0.25] + [0])
        ht = htime(s)
        col = (255, 255, 255 - int(120 * pop), 255)
        PW.spaced(d, W / 2, 100 - 6 * pop, mmss(ht), font("InterDisplay-Bold.otf", int(84 + 18 * pop)), col, 4)
        PW.spaced(d, W / 2, 196, f"{hanging(s)} HANGING", font("Inter-SemiBold.otf", 26), (200, 205, 220, 255), 6)
        if s < REVEAL:
            ln = [l for t0, l in LINES if s >= t0][-1]
            t0 = [t0 for t0, l in LINES if s >= t0][-1]
            PW.spaced(d, W / 2, 268, ln, font("InterDisplay-Bold.otf", 46), (255, 255, 255, int(255 * smooth(prog(s, t0, t0 + 0.2)))), 4)
        if s < J0 + 1.0:
            a = smooth(prog(s, J0, J0 + 0.15)) * (1 - smooth(prog(s, J0 + 0.8, J0 + 1.0)))
            text(im, W / 2, 400, "PART 2", 150, a=a)
    if REVEAL <= s < FB0:                         # ??? -> DISCIPLINE
        v = s - REVEAL
        if v < 0.3:
            word = "???" if int(v * 40) % 2 else "DISC?PL?NE"
        else:
            word = "DISCIPLINE"
        text(im, W / 2, 1330, word, 120, col=(255, 214, 90), a=smooth(prog(v, 0.0, 0.15)))
    if s >= FB1:
        v = s - FB1
        if v < 0.1:
            im = whip(im, 1 - v / 0.1)
        if s >= 25.9:
            text(im, W / 2, 300, "THE BAR CHANGED.", 92, a=smooth(prog(s, 25.9, 26.2)))
        if s >= 26.5:
            text(im, W / 2, 430, "HE DIDN'T.", 110, col=GOLD, a=smooth(prog(s, 26.5, 26.8)))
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


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - vt(REVEAL), VDUR), 0.0, 1.0, fin=0.05, fout=0.8)
    for k in range(4):                            # recap cuts
        mix_in(out, noise(0.25, 2 + k, lo=400, hi=6000)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.01, 0.2), vt(0.5 * k), 0.25, 0.0)
    mix_in(out, noise(0.3, 9, lo=200, hi=5000)[:int(0.3 * SR)] * np.linspace(0, 1, int(0.3 * SR)) ** 2, vt(J0) - 0.25, 0.3, 0.0)
    for k in range(4):                            # four hands slap the bar
        mix_in(out, tone(1300 + 90 * k, 0.25, (1, 2.4, 5.1), a=0.001, d=0.18), vt(GRAB - 0.05 + 0.04 * k), 0.07, 0.0)
    at = vt(CRATE + 0.4)                          # the crates hit the floor
    mix_in(out, noise(0.8, 5, lo=60, hi=3000)[:int(0.8 * SR)] * env(int(0.8 * SR), 0.002, 0.6), at, 0.7, 0.0)
    mix_in(out, tone(50, 0.8, (1, 0.5), a=0.001, d=0.6), at, 0.6, 0.0)
    for nm, td in DROP.items():
        mix_in(out, noise(0.4, 7, lo=1500, hi=8000)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.005, 0.3), vt(td - 0.1), 0.18, 0.0)  # slip
        w = noise(TF, 3, lo=300, hi=4000)[:int(TF * SR)] * np.linspace(0, 1, int(TF * SR)) ** 2
        mix_in(out, w, vt(td), 0.25, 0.0)
        at = vt(td + TF)
        mix_in(out, noise(1.0, 5, lo=60, hi=7000)[:SR] * env(SR, 0.002, 0.8), at, 0.8, 0.0)
        mix_in(out, tone(45, 1.0, (1, 0.5), a=0.001, d=0.8), at, 0.7, 0.0)
    for k in range(int((FB0 - 18.8) / 0.8)):     # heartbeat on ???
        at = vt(18.8 + k * 0.8)
        mix_in(out, tone(55, 0.18, (1,), a=0.002, d=0.12), at, 0.35, 0.0)
        mix_in(out, tone(50, 0.18, (1,), a=0.002, d=0.12), at + 0.18, 0.25, 0.0)
    mix_in(out, noise(1.2, 11, lo=200, hi=3000)[:int(1.2 * SR)] * env(int(1.2 * SR), 0.05, 0.6), vt(14.0), 0.25, 0.0)   # scream
    mix_in(out, tone(80, 1.2, (1, 1.5, 2.2), a=0.01, d=1.0), vt(REVEAL), 0.4, 0.0)                                      # reveal hit
    mix_in(out, noise(0.5, 13, lo=500, hi=6000)[:int(0.5 * SR)] * env(int(0.5 * SR), 0.01, 0.4), vt(FB0) - 0.1, 0.25, 0.0)
    tt = np.arange(int(1.0 * SR)) / SR                                                                                   # the bar groans
    groan = np.sin(2 * np.pi * (70 + 25 * np.sin(tt * 9)) * tt) * env(len(tt), 0.1, 0.9)
    mix_in(out, groan, vt(24.9), 0.35, 0.0)
    for k in range(3):
        mix_in(out, tone(2200 + 300 * k, 0.2, (1, 2.7), a=0.001, d=0.15), vt(25.0 + 0.25 * k), 0.06, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "hang"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.2, 1.7, 2.3, 2.9, 3.6, 5.8, 7.9, 9.4, 10.9, 12.3, 12.9, 14.6, 17.0, 18.1,
                                                  19.8, 21.4, 22.6, 24.2, 25.4, 26.9]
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
    with Pool(3) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
