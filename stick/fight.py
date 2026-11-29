#!/usr/bin/env python3
"""TALENT vs EGO vs LUCK vs DISCIPLINE: THE TOURNAMENT. One night ring, a 4-man bracket, real fight capture.
SEMI 1  EGO dances for the crowd (CMU 93_03 charleston) - DISCIPLINE's straight right (111_19) - EGO down (90_18).
SEMI 2  LUCK swings wild and misses (111_19) - TALENT's high kick (113_13) - LUCK down.
memories (the track race's flashbacks): TALENT never had to practice; DISCIPLINE 5 AM every day.
FINAL   TALENT's kick drops DISCIPLINE (104_13 + 90_16), the crowd laughs (79_70, 14_18, 13_14), he gets up (140_01),
        eats another kick and stays up, TALENT runs out of gas (79_71), DISCIPLINE's roundhouse (86_08) - champion.
TALENT STARTS FIGHTS. / DISCIPLINE ENDS THEM.

    python3 stick/fight.py --stills [t ...]   -> stick/fight/stills.png
    python3 stick/fight.py stick/tournament.mp4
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
import track as T  # noqa
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
STANCE, PUNCH, KICK, ROUND, DANCE, KO = "013/13_17", "111/111_19", "113/113_13", "086/086_08".replace("086_", "86_"), "093/93_03", "090/90_18"
TRIP, DIVE, GETUP, TIRED, JOY = T.TRIP, T.DIVE, T.GETUP, "079/79_71", "079/79_69"
P_A, P_B, P_HIT = 1.0, 2.0, 1.55
K_A, K_B, K_HIT = 7.67, 8.87, 8.33
R_A, R_B, R_HIT = 33.4, 34.4, 33.93
Z = 2.0
FL = 1600
XL, XR = -90, 90
COLS = {n: T.RUNNERS[n][1] for n in ("TALENT", "EGO", "LUCK")}
NAMES = {"YOU": "DISCIPLINE"}
# video timeline
SPEED = 1.3


HOOK = 1.5


def _timeline():
    global SEMI1, SEMI2, FB, FINAL, DUR, NF
    SEMI1 = (HOOK, SCRIPTS["semi1"]["len"])
    SEMI2 = (SEMI1[0] + SEMI1[1], SCRIPTS["semi2"]["len"])
    FB = (SEMI2[0] + SEMI2[1], 2.0)
    FINAL = (FB[0] + FB[1], SCRIPTS["final"]["len"])
    DUR = FINAL[0] + FINAL[1]
    NF = int(round(DUR / SPEED * FPS))


def X(x):
    return W / 2 + x * Z


def Y(y):
    return FL + y * Z


SC = S * Z


def stance(t, x, f, ph=0.0):
    return clip(STANCE).pts(0.2 + (t + ph) % 1.6, x0=0, floor=FL, scale=SC, x_lock=X(x), facing=f)


def move(name, a, b, u, x, f):
    return clip(name).pts(a + (b - a) * clamp(u), x0=0, floor=FL, scale=SC, x_lock=X(x), facing=f)


def ko(s, t0, x, f):
    """knocked back onto the back from t0"""
    u = clamp((s - t0) / 0.6)
    return clip(KO).pts(lerp(0.7, 1.45, u), x0=0, floor=FL, scale=SC, x_lock=X(x + f * -60 * u), facing=f)


def strike(name, a, b, hit, s, t0, dur, x, f, base):
    """play a strike starting at t0; returns pose and the impact time"""
    ti = t0 + dur * (hit - a) / (b - a)
    if s < t0 - 0.1 or s > t0 + dur + 0.15:
        return base, ti
    p = move(name, a, b, (s - t0) / dur, x, f)
    k = smooth(clamp((s - t0 + 0.1) / 0.12)) * (1 - smooth(clamp((s - t0 - dur) / 0.15)))
    return blend(base, p, k), ti


# ---------------------------------------------------------------- the fights: scripted punches (scene time s)
# punches from the boxing capture (13_17): (start, impact, end) in clip time; POWER ones finish fights
JABS = [(1.65, 1.95, 2.25), (3.0, 3.3, 3.6), (4.95, 5.25, 5.55), (8.6, 8.9, 9.2), (14.3, 14.6, 14.9)]
POWER = [(17.1, 17.4, 17.75), (21.6, 21.9, 22.25), (27.75, 28.05, 28.4)]
PDUR = 0.42                       # a punch on screen


def punch_kind(k):
    return POWER[k[1] % 3] if k[0] == "P" else JABS[k[1] % 5]


def script(scene):
    """events: (t0, who, kind); kinds: ("J", i) jab, ("P", i) power, "dance", "fall", "tired", "joy", "ko"."""
    if scene == "semi1":     # DISCIPLINE (L) vs EGO (R)
        return {"L": "YOU", "R": "EGO", "ev": [
            (0.3, "L", ("J", 0)), (0.9, "R", ("J", 1)), (1.4, "L", ("J", 2)),
            (2.0, "R", "dance"), (3.6, "R", ("J", 3)), (4.3, "L", ("J", 1)), (4.75, "L", ("J", 4)), (5.2, "L", ("P", 0))],
            "ko": "R", "len": 7.0}
    if scene == "semi2":     # TALENT (L) vs LUCK (R)
        return {"L": "TALENT", "R": "LUCK", "ev": [
            (0.3, "R", ("J", 2)), (0.9, "L", ("J", 0)), (1.5, "R", ("P", 1)), (2.4, "L", ("J", 3)), (2.85, "L", ("J", 1)),
            (3.3, "L", ("J", 2)), (3.8, "L", ("P", 2))], "ko": "R", "len": 6.0}
    # FINAL: DISCIPLINE (L) vs TALENT (R), three rounds
    ev = [(0.9, "R", ("J", 0)), (1.35, "R", ("J", 1)), (1.8, "L", ("J", 2)), (2.3, "R", ("J", 3)), (2.75, "R", ("P", 1))]
    fall = 2.75 + PDUR * 0.7
    up0, up1 = fall + 2.4, fall + 3.6
    r2 = up1 + 0.9
    ev += [(r2 + 0.4, "R", ("J", 4)), (r2 + 0.85, "L", ("J", 0)), (r2 + 1.3, "R", ("J", 2)), (r2 + 1.75, "L", ("J", 1)),
           (r2 + 2.2, "R", ("P", 0)), (r2 + 2.75, "L", ("J", 3)), (r2 + 3.2, "L", ("J", 4))]
    tired = r2 + 3.7
    r3 = tired + 1.4
    ev += [(r3 + 0.4, "L", ("J", 0)), (r3 + 0.8, "L", ("J", 2)), (r3 + 1.2, "L", ("J", 1)), (r3 + 1.65, "L", ("P", 2))]
    return {"L": "YOU", "R": "TALENT", "ev": ev, "ko": "R", "fall": fall, "up": (up0, up1), "tired": tired,
            "rounds": [(0.0, "ROUND 1"), (r2, "ROUND 2"), (r3, "ROUND 3")], "len": r3 + 1.65 + PDUR * 0.7 + 4.2}


SCRIPTS = {k: script(k) for k in ("semi1", "semi2", "final")}
_timeline()


def impacts(sc):
    out = []
    for t0, who, kind in sc["ev"]:
        if isinstance(kind, tuple):
            a, i, b = punch_kind(kind)
            out.append((t0 + PDUR * (i - a) / (b - a), who, kind))
    return out


def ko_time(sc):
    return [ti for ti, who, k in impacts(sc) if who != sc["ko"]][-1]


def fighter_pose(sc, side, s):
    x = XL if side == "L" else XR
    f = 1 if side == "L" else -1
    nm = sc[side]
    p = stance(s, x, f, 0.0 if side == "L" else 0.7)
    expr = "determined" if nm == "YOU" else ("smug" if nm in ("EGO", "TALENT") else "happy")
    for t0, who, kind in sc["ev"]:
        if who != side:
            continue
        if kind == "dance" and t0 - 0.1 <= s < t0 + 1.6:
            q = move(DANCE, 0.5, 3.4, (s - t0) / 1.6, x + f * -20, f)
            p = blend(p, q, smooth(clamp((s - t0 + 0.1) / 0.2)) * (1 - smooth(clamp((s - t0 - 1.45) / 0.15))))
        elif isinstance(kind, tuple) and t0 - 0.08 <= s < t0 + PDUR + 0.12:
            a, i, b = punch_kind(kind)
            q = clip(STANCE).pts(a + (b - a) * clamp((s - t0) / PDUR), x0=0, floor=FL, scale=SC, x_lock=X(x + f * 25), facing=f)
            p = blend(p, q, smooth(clamp((s - t0 + 0.08) / 0.1)) * (1 - smooth(clamp((s - t0 - PDUR) / 0.12))))
    # getting hit: snapped back
    for ti, who, kind in impacts(sc):
        if who != side and 0 <= s - ti < 0.35:
            k = math.sin(math.pi * (s - ti) / 0.35) * (1.6 if kind[0] == "P" else 1.0)
            p = {j: (px - f * 34 * k * (1.3 if j in ("head", "neck") else 0.5), py + (6 * k if j == "head" else 0)) for j, (px, py) in p.items()}
            expr = "shocked"
    # DISCIPLINE knocked down in the final, the crowd laughs, he gets up
    if "fall" in sc and side == "L" and s >= sc["fall"] - 0.05:
        t1 = sc["fall"]
        up0, up1 = sc["up"]
        T1 = t1 + 0.5
        u = clamp((s - (t1 - 0.05)) / 0.55)
        q = clip(TRIP).pts(lerp(0.62, 1.18, u), x0=0, floor=FL, scale=SC, x_lock=X(XL + 70), facing=-1)
        if s >= T1 - 0.08:
            dv = clip(DIVE).pts(lerp(3.3, 3.95, clamp((s - T1) / 0.45)), x0=0, floor=FL, scale=SC, x_lock=X(XL + 70), facing=1)
            q = blend(q, dv, smooth(clamp((s - T1 + 0.08) / 0.16)))
        if s > t1 + 0.3:
            low = max(y for _, y in q.values()) + 9 * Z
            k = smooth(clamp((s - t1 - 0.3) / 0.3)) * (1 - smooth(clamp((s - up0 - 0.2) / 0.3)))
            q = {j: (px, py + (FL - low) * k) for j, (px, py) in q.items()}
        if s >= up0 - 0.1:
            g = clip(GETUP).pts(lerp(1.7, 4.6, clamp((s - up0) / (up1 - up0))), x0=0, floor=FL, scale=SC, x_lock=X(XL + 70), facing=1)
            q = blend(q, g, smooth(clamp((s - up0 + 0.1) / 0.25)))
        out = smooth(clamp((s - up1 + 0.1) / 0.3))
        p = blend(q, p, out) if s >= up1 - 0.1 else q
        if s < up1:
            expr = "shocked" if s < t1 + 0.6 else "cry"
    if "tired" in sc and side == "R" and sc["tired"] <= s < sc["rounds"][2][0] + 0.4:
        q = clip(TIRED).pts(1.0 + (s - sc["tired"]) * 0.8, x0=0, floor=FL, scale=SC, x_lock=X(x), facing=f)
        p = blend(p, q, smooth(clamp((s - sc["tired"]) / 0.3)) * (1 - smooth(clamp((s - sc["rounds"][2][0] - 0.1) / 0.3))))
        expr = "tired"
    if "tired" in sc and side == "R" and s >= sc["tired"]:
        expr = "tired"
    tk = ko_time(sc)
    if side == sc["ko"] and s >= tk:
        p = blend(p, ko(s, tk, x - f * 40 if side == "L" else XR - 50, f), smooth(clamp((s - tk) / 0.1)))
        expr = "shocked"
    if side != sc["ko"] and s >= tk + 0.9 and sc is SCRIPTS["final"]:
        p = blend(p, clip(JOY).pts(0.9 + (s - tk - 0.9) % 1.6, x0=0, floor=FL, scale=SC, x_lock=X(x)), smooth(clamp((s - tk - 0.9) / 0.3)))
        expr = "happy"
    if nm == "EGO" and any(k == "dance" and t0 <= s < t0 + 1.6 for t0, w, k in sc["ev"]):
        expr = "smug"
    return p, expr, f


def fight_state(scene, s):
    sc = SCRIPTS[scene]
    fs = {}
    for side in ("L", "R"):
        p, e, f = fighter_pose(sc, side, s)
        fs[sc[side]] = (p, e, f)
    return fs, [ti for ti, w, k in impacts(sc)]


# ---------------------------------------------------------------- drawing
_ARENA = {}


def arena():
    if "a" not in _ARENA:
        st = Image.new("RGBA", (W * K, H * K), (6, 7, 14, 255))
        d = ImageDraw.Draw(st)
        rng = np.random.default_rng(3)
        for row in range(10):           # crowd
            y = 560 + row * 52
            for x in np.arange(-10, W + 10, 30):
                sh = int(22 + row * 3 + rng.uniform(-6, 6))
                ell(d, x + rng.uniform(-6, 6) + (15 if row % 2 else 0), y, 12, 13, (sh, sh, sh + 10, 255))
                if rng.uniform() < 0.04:
                    ell(d, x, y - 6, 4, 4, (255, 250, 230, 255))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))   # spotlight
        ImageDraw.Draw(g).polygon([((W / 2 - 90) * K, 0), ((W / 2 + 90) * K, 0), ((W / 2 + 520) * K, FL * K), ((W / 2 - 520) * K, FL * K)],
                                  (255, 240, 210, 40))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
        d = ImageDraw.Draw(st)
        poly(d, [(20, FL - 10), (W - 20, FL - 10), (W, FL + 90), (0, FL + 90)], (170, 176, 196, 255))     # canvas
        d.rectangle((0, (FL + 90) * K, W * K, H * K), (24, 26, 40, 255))
        for x in (40, W - 40):
            rrect(d, (x - 14, FL - 420, x + 14, FL), 5, (200, 200, 210, 255))
        _ARENA["a"] = st
    return _ARENA["a"].copy()


def ropes(d):
    for k, y in enumerate((FL - 150, FL - 270, FL - 390)):
        line(d, [(40, y), (W - 40, y)], ((220, 60, 60) if k == 1 else (240, 240, 245)) + (230,), 6)


def fighter(st, nm, p, expr, f, t):
    figure(st, p, SC, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    if nm == "YOU":
        face(d, p, expr, f, t)
        nx, ny = p["neck"]
        ell(d, nx, ny + 2, 21 * Z, 11 * Z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * Z, ny + 26 * Z), (nx - f * 30 * Z, ny + 40 * Z)], (214, 44, 44, 255))
        gl = (214, 44, 44)
    else:
        outfit(d, p, COLS[nm], f, legs=False)
        face(d, p, expr, f, t)
        gl = tuple(int(c * 0.7) for c in COLS[nm])
        if nm == "EGO" and expr != "shocked":
            hx, hy = p["head"]
            rrect(d, (hx - 4 * f - (34 if f < 0 else 0) * Z, hy - 10 * Z, hx + (30 if f > 0 else 4) * Z, hy + 2 * Z), 4, (12, 12, 16, 255))
    for side in ("hl", "hr"):
        ell(d, p[side][0], p[side][1], 15 * Z, 15 * Z, gl + (255,))


def impact(d, x, y, tau):
    y = FL - 340
    if 0 <= tau < 0.25:
        for k in range(12):
            a = k * math.pi / 6
            r1, r2 = 30 + 260 * tau, 70 + 380 * tau
            line(d, [(x + r1 * math.cos(a), y + r1 * math.sin(a)), (x + r2 * math.cos(a), y + r2 * math.sin(a))],
                 (255, 240, 180, int(255 * (1 - tau / 0.25))), 7)


LAUGH = [(-430, "079/79_70", 1.0, 5.6, 1), (-300, "014/14_18", 1.8, 4.4, 1), (330, "013/13_14", 9.8, 13.6, -1), (450, "079/79_70", 2.4, 5.8, -1)]


def laughers(st, s):
    out = []
    for i, (dx, nm, a, b, f) in enumerate(LAUGH):
        ct = a + (s * 1.0 + i * 0.37) % (b - a)
        sc = S * 0.95
        p = clip(nm).pts(ct, x0=0, floor=FL - 330, scale=sc, x_lock=W / 2 + dx * 1.1, facing=f)
        figure(st, p, sc, light=(0.4, -0.9), body=(170, 174, 188))
        face(ImageDraw.Draw(st), p, "laugh", f, s)
        out.append(p)
    return out


BRACKET = [("DISCIPLINE", "EGO"), ("TALENT", "LUCK")]


def bracket(st, t):
    """the 4-man bracket at the top (drawn on a 2x layer); winners light up gold"""
    d = ImageDraw.Draw(st)
    win1 = t >= SEMI1[0] + ko_time(SCRIPTS["semi1"]) + 0.6
    win2 = t >= SEMI2[0] + ko_time(SCRIPTS["semi2"]) + 0.6
    champ = t >= FINAL[0] + ko_time(SCRIPTS["final"]) + 0.6
    a = smooth(prog(t, 0.1, 0.5))
    f = font("InterDisplay-Bold.otf", 30 * K)
    grey = (120, 124, 140)
    rows = [(80, "DISCIPLINE"), (160, "EGO"), (260, "TALENT"), (340, "LUCK")]
    for y, nm in rows:
        lost = (nm == "EGO" and win1) or (nm == "LUCK" and win2) or (nm == "TALENT" and champ)
        won = (nm == "DISCIPLINE" and win1) or (nm == "TALENT" and win2 and not champ)
        col = GOLD if won else ((110, 110, 120) if lost else (236, 236, 242))
        rrect(d, (40, y - 30, 340, y + 30), 10, (20, 22, 34, int(235 * a)))
        PW.spaced(d, 190 * K, (y - 18) * K, nm, f, col + (int(255 * a),), 3 * K)
        if lost:
            line(d, [(70, y), (310, y)], (220, 60, 60, int(255 * a)), 4)
    for y0, y1, w in ((80, 160, win1), (260, 340, win2)):
        c = (GOLD if w else grey) + (int(255 * a),)
        line(d, [(340, y0), (390, y0), (390, y1), (340, y1)], c, 4)
        line(d, [(390, (y0 + y1) / 2), (440, (y0 + y1) / 2)], c, 4)
    c = (GOLD if champ else grey) + (int(255 * a),)
    line(d, [(440, 120), (440, 300)], c, 4)
    line(d, [(440, 210), (500, 210)], c, 4)
    rrect(d, (500, 165, 860, 255), 12, ((70, 54, 12) if champ else (20, 22, 34)) + (int(235 * a),))
    PW.spaced(d, 680 * K, 186 * K, "DISCIPLINE" if champ else ("FINAL" if t >= FINAL[0] else "CHAMPION?"),
              font("InterDisplay-Bold.otf", 36 * K), ((GOLD if champ else (236, 236, 242)) + (int(255 * a),)), 3 * K)


def frame(t):
    if FB[0] <= t < FB[0] + FB[1]:
        u = t - FB[0]
        kind, uu = ("TALENT", u) if u < 1.0 else ("YOU", u - 1.0)
        im = T.flashback(kind, uu, 1.0)
        if uu < 0.1:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(150 * (1 - uu / 0.1)))))
        return np.asarray(im.convert("RGB"))
    st = arena()
    d = ImageDraw.Draw(st)
    laugh = []
    lines_ = []
    F = SCRIPTS["final"]
    t1, (up0, up1), t3 = F["fall"], F["up"], ko_time(F)
    if t < SEMI2[0]:
        s = max(0.0, t - SEMI1[0])
        fs, hits = fight_state("semi1", s) if t >= SEMI1[0] else ({"YOU": (stance(t, XL, 1), "determined", 1), "EGO": (stance(t, XR, -1, 0.7), "smug", -1)}, [])
    elif t < FB[0]:
        s = t - SEMI2[0]
        fs, hits = fight_state("semi2", s)
    else:
        s = t - FINAL[0]
        fs, hits = fight_state("final", s)
        if t1 + 0.9 <= s < up0 + 0.3:
            laugh = laughers(st, s)
    order = sorted(fs.items(), key=lambda kv: 0 if kv[0] != "YOU" else 1)
    for nm, (p, ex, f) in order:
        ell(d, p["hip"][0], FL + 6, 70 * Z, 12 * Z, (0, 0, 0, 90))
    for nm, (p, ex, f) in order:
        fighter(st, nm, p, ex, f, t)
    d = ImageDraw.Draw(st)
    ropes(d)
    for ti in hits:
        impact(d, W / 2 + 40, FL - 300, s - ti)
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    for nm, (p, ex, f) in fs.items():
        hx, hy = p["head"]
        PW.spaced(dd, hx, hy - 96, NAMES.get(nm, nm), font("Inter-SemiBold.otf", 30),
                  ((246, 200, 90) if nm == "YOU" else (220, 224, 236)) + (255,), 4)
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    bracket(st2, t)
    if t < HOOK:
        a = smooth(prog(t, 0.2, 0.5))
        text(im, W / 2, 560, "4 FIGHTERS.", 96, a=a)
        text(im, W / 2, 670, "1 BELT.", 96, col=GOLD, a=smooth(prog(t, 0.6, 0.9)))
    elif t < SEMI2[0]:
        if 2.0 <= s < 3.7:
            R.bubble(st2, s, 2.1, 3.6, "LOOK AT ME!", fs["EGO"][0]["head"][0] + 60, fs["EGO"][0]["head"][1] - 60, 36)
    elif t >= FINAL[0]:
        for r0, lab in F["rounds"]:
            if r0 <= s < r0 + 0.9:
                text(im, W / 2, 600, lab + ("  FINAL" if r0 == 0 else ""), 96, col=GOLD,
                     a=smooth(prog(s, r0, r0 + 0.15)) * (1 - smooth(prog(s, r0 + 0.7, r0 + 0.9))))
        if t1 + 0.9 <= s < up0 + 0.3:
            for i, p in enumerate(laugh):
                hx, hy = p["head"]
                PW.spaced(dd, hx, hy - 80 + 8 * math.sin(s * 14 + i), "HAHAHA", font("InterDisplay-Bold.otf", 38), (255, 255, 255, 255), 2)
            R.bubble(st2, s, t1 + 1.0, up0, "TOO EASY.", fs["TALENT"][0]["head"][0] + 40, fs["TALENT"][0]["head"][1] - 60, 36)
        if up1 - 0.3 <= s < up1 + 0.9:
            a = smooth(prog(s, up1 - 0.3, up1)) * (1 - smooth(prog(s, up1 + 0.6, up1 + 0.9)))
            text(im, W / 2, 600, "HE GOT UP.", 96, col=GOLD, a=a)
        if s >= t3 + 1.2 and False:
            pass
        if s >= t3 + 1.2:
            text(im, W / 2, 560, "TALENT STARTS FIGHTS.", 70, a=smooth(prog(s, t3 + 1.2, t3 + 1.5)))
            text(im, W / 2, 660, "DISCIPLINE ENDS THEM.", 70, col=GOLD, a=smooth(prog(s, t3 + 1.9, t3 + 2.2)))
        if s >= t3 + 0.9:      # confetti
            rng = np.random.default_rng(int(t * 10) % 7)
            for _ in range(90):
                x, y0 = rng.uniform(0, W), rng.uniform(-200, 0)
                y = y0 + ((s - t3 - 0.9) * rng.uniform(300, 600)) % (H + 200)
                ImageDraw.Draw(st2).rectangle((x * K, y * K, (x + 10) * K, (y + 5) * K),
                                              fill=[(246, 200, 90), (230, 70, 60), (255, 255, 255)][int(x) % 3] + (255,))
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    for ti in hits:
        if 0 <= s - ti < 0.12:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(90 * (1 - (s - ti) / 0.12)))))
    for edge in (SEMI2[0], FINAL[0]):
        if abs(t - edge) < 0.12:
            im = whip(im, 1 - abs(t - edge) / 0.12)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Rynos Theme.mp3", 53.0


def all_hits():
    out = []
    for scene, (t0, _) in (("semi1", SEMI1), ("semi2", SEMI2), ("final", FINAL)):
        out += [(t0 + ti, k[0] == "P") for ti, w, k in impacts(SCRIPTS[scene])]
    return out


def audio():
    """built on the video clock (story time / SPEED)"""
    vd = DUR / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    F = SCRIPTS["final"]
    t3 = (FINAL[0] + ko_time(F)) / SPEED
    put(out, track(MUSIC, HIT - t3, vd), 0.0, 1.2, fin=0.02, fout=1.0)
    for th, power in all_hits():
        th /= SPEED
        mix_in(out, noise(0.2, 3 + int(th * 10), lo=80, hi=2500)[:int(0.2 * SR)] * env(int(0.2 * SR), 0.001, 0.08), th, 0.9 if power else 0.5, 0.0)
        if power:
            mix_in(out, tone(60, 0.4, (1, 0.5), a=0.001, d=0.2), th + 0.35, 0.5, 0.0)
    l0 = (FINAL[0] + F["fall"] + 0.9) / SPEED
    for j in range(16):
        mix_in(out, noise(0.12, 30 + j, lo=400, hi=2400)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.01, 0.06), l0 + j * 0.11, 0.12, 0.0)
    for r0, _ in F["rounds"]:
        mix_in(out, tone(1400, 0.8, (1, 2.7, 5.4), a=0.002, d=0.6), (FINAL[0] + r0) / SPEED, 0.1, 0.0)
    mix_in(out, tone(1400, 1.4, (1, 2.7, 5.4), a=0.002, d=1.2), t3 + 0.4, 0.18, 0.0)       # the final bell
    rng = np.random.default_rng(1)
    for j in range(240):
        at = t3 + 0.5 + rng.uniform(0, vd - t3 - 0.7)
        mix_in(out, noise(0.03, 100 + j, lo=800, hi=6000)[:int(0.03 * SR)] * env(int(0.03 * SR), 0.001, 0.02), at, 0.05, 0.0)
    for edge in (SEMI2[0], FB[0], FINAL[0]):
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), edge / SPEED - 0.15, 0.12, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "fight"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.4, 2.3, 3.8, 6.5, 7.5, 9.8, 12.0, 13.2, 14.6, 16.4, 18.6, 20.3, 22.6]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (240 * cols, 427 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((240, 427), Image.LANCZOS), ((j % cols) * 240, (j // cols) * 427))
        p = os.path.join(here, "fight", "stills.png")
        sheet.save(p)
        print(p, 'story', round(DUR, 1), 'video', round(DUR / SPEED, 1), SEMI1, SEMI2, FB, FINAL)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
