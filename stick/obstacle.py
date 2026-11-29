#!/usr/bin/env python3
"""EGO vs LUCK vs TALENT vs DISCIPLINE: THE OBSTACLE RACE. A night course over water (obstacle_bg), a real
perspective camera that follows one runner at a time, real capture for every move:
run 09_01, gap jump 16_05, beam walk 07_01 + balance arms 49_18, hurdle 127_25, trip 104_13 + 90_16,
get up 140_01, show-off dance 93_03, fall in 90_18, swim 125_06, out of gas 79_71, quit walk 07_01, joy 79_69.
EGO dances on the beam and falls in. LUCK lands his jump by luck, then crashes on a hurdle and stays down.
TALENT flies, then runs out of gas and walks off. DISCIPLINE trips at the first hurdle - they laugh - he gets up, wins.
OBSTACLES DON'T STOP YOU. / QUITTING DOES.

    python3 stick/obstacle.py --stills [t ...]   -> stick/obstacle/stills.png
    python3 stick/obstacle.py stick/obstacle-race.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obstacle_bg as BG  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
import track as T  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.15
RUN, JUMP, HURD, WALK, BAL = T.RUN, "016/16_05", "127/127_25", "007/07_01", "049/49_18"
TRIP, DIVE, GETUP, DANCE, KOF, SWIM, TIRED, JOY, IDLE = (T.TRIP, T.DIVE, T.GETUP, "093/93_03", "090/90_18", "125/125_06",
                                                        "079/79_71", "079/79_69", "079/79_73")
LAUGH = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6), ("079/79_70", 2.4, 5.8)]
NAMES = {"YOU": "DISCIPLINE"}
COL = {"EGO": (140, 80, 200), "LUCK": (70, 175, 95), "TALENT": (222, 178, 60), "YOU": None}
ZL = {"EGO": -255.0, "LUCK": -85.0, "TALENT": 85.0, "YOU": 255.0}       # lanes (z); EGO nearest the camera
H1, H2, H3 = BG.HURDLES
GAP0, GAP1 = 600, 700
BEAM0, BEAM1 = 1180, 1800
START = -300
GO = 1.6


def jump_x(ct):
    return (T.clip(JUMP).pts(ct, x0=0, floor=0, scale=1)["hip"][0] + 1) * S


def hurdle_x(ct):
    return (T.clip(HURD).pts(ct, x0=0, floor=0, scale=1)["hip"][0] - 300) * S


# ---------------------------------------------------------------- each runner's plan: (kind, duration, x0, x1)
def plan(nm):
    v = {"EGO": 620, "LUCK": 640, "TALENT": 720, "YOU": 480}[nm]
    out = [("stand", GO, START, START)]
    take = GAP0 - 10
    out.append(("run", (take - START) / v, START, take))
    land = take + jump_x(1.85)
    out.append(("jump", 0.75, take, land))
    if nm == "LUCK":
        out.append(("stumble", 0.6, land, land + 120))
        land += 120
    out.append(("run", (BEAM0 - land) / v, land, BEAM0))
    bv = {"EGO": 230, "LUCK": 260, "TALENT": 320, "YOU": 105}[nm]
    if nm == "EGO":
        mid = BEAM0 + 300
        out += [("beam", (mid - BEAM0) / bv, BEAM0, mid), ("dance", 1.6, mid, mid), ("fallwater", 0.7, mid, mid), ("swim", 30, mid, mid + 400)]
        return out
    out.append(("beam", (BEAM1 - BEAM0) / bv, BEAM0, BEAM1))
    if nm == "YOU":
        out += [("run", (H1 - 150 - BEAM1) / v, BEAM1, H1 - 150), ("trip", 1.0, H1 - 150, H1 - 60), ("lie", 1.6, H1 - 60, H1 - 60),
                ("getup", 1.2, H1 - 60, H1 - 60), ("run", 0.45, H1 - 60, H1 + 160)]
        for h in (H2, H3):
            a = h + hurdle_x(0.5)
            x_prev = out[-1][3]
            out.append(("run", max(0.05, (a - x_prev) / v), x_prev, a))
            out.append(("hurdle", 0.65, a, h + hurdle_x(1.15)))
        x_prev = out[-1][3]
        out += [("run", (BG.FINISH_X + 120 - x_prev) / v, x_prev, BG.FINISH_X + 120), ("cheer", 30, BG.FINISH_X + 120, BG.FINISH_X + 120)]
        return out
    hs = (H1, H2) if nm == "TALENT" else (H1,)
    for h in hs:
        a = h + hurdle_x(0.5)
        x_prev = out[-1][3]
        out.append(("run", max(0.05, (a - x_prev) / v), x_prev, a))
        out.append(("hurdle", 0.6 if nm == "TALENT" else 0.65, a, h + hurdle_x(1.15)))
    x_prev = out[-1][3]
    if nm == "TALENT":
        out += [("run", 1.3, x_prev, x_prev + 680), ("tired", 2.0, x_prev + 680, x_prev + 680), ("quit", 30, x_prev + 680, x_prev + 680)]
    else:   # LUCK crashes the second hurdle and stays down
        out += [("run", (H2 - 150 - x_prev) / v, x_prev, H2 - 150), ("trip", 1.0, H2 - 150, H2 - 60), ("lie", 30, H2 - 60, H2 - 60)]
    return out


PLANS = {nm: plan(nm) for nm in ZL}


def seg_of(nm, s):
    t = 0.0
    P = PLANS[nm]
    for i, sg in enumerate(P):
        if s < t + sg[1] or i == len(P) - 1:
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


def trip_pose(u, x, z):
    T1 = 0.5
    q = pose3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), (x, z), math.pi, S)
    if u >= T1 - 0.08:
        dv = pose3(DIVE, lerp(3.3, 3.95, clamp((u - T1) / 0.45)), (x, z), 0.0, S)
        q = blend3(q, dv, smooth(clamp((u - T1 + 0.08) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


def raw_pose(nm, sg, u, z):
    kind, dur, x0, x1 = sg
    k = clamp(u / dur) if dur > 0 else 1.0
    x = lerp(x0, x1, k)
    if kind == "stand":
        return pose3(IDLE, 0.4 + (u * 0.3) % 1.0, (x, z), 0.0, S), "determined"
    if kind == "run":
        return pose3(RUN, T.RUN_A + ((x / T.STRIDE) % 1.0) * T.RUN_P, (x, z), 0.0, S), "determined"
    if kind == "jump":
        ct = lerp(0.95, 1.85, k)
        return pose3(JUMP, ct, (x0 + jump_x(ct), z), 0.0, S), ("happy" if nm == "EGO" else "determined")
    if kind == "stumble":
        p = pose3(TRIP, lerp(0.62, 0.95, k), (x, z), math.pi, S)
        return blend3(p, pose3(RUN, T.RUN_A + ((x / T.STRIDE) % 1.0) * T.RUN_P, (x, z), 0.0, S), smooth(clamp((k - 0.6) / 0.4))), "shocked"
    if kind == "hurdle":
        ct = lerp(0.5, 1.15, k)
        return pose3(HURD, ct, (x0 - hurdle_x(0.5) + hurdle_x(ct), z), 0.0, S), "determined"
    if kind == "beam":
        legs = pose3(WALK, 0.3 + (u * 1.1 * (dur and (x1 - x0) / dur / 209)) % 1.2, (x, z), 0.0, S)
        arms = pose3(BAL, 2.6 + 0.4 * math.sin(u * 2.3), (x, z), 0.0, S)
        p = dict(legs)
        d = legs["hip"] - arms["hip"]
        for j in ("neck", "head", "el", "hl", "er", "hr"):
            p[j] = arms[j] + d
        sway = 6 * math.sin(u * 3.1 + z)
        p = {j: q + np.array([0, 6, sway * (q[1] / 250)]) for j, q in p.items()}
        return p, ("nervous" if nm != "TALENT" else "smug")
    if kind == "dance":
        return shift3(pose3(DANCE, lerp(0.5, 3.0, k), (x, z), 0.0, S), dy=6), "smug"
    if kind == "fallwater":
        p = pose3(KOF, lerp(0.7, 1.45, k), (x, z + 60 * k), -math.pi / 2, S)
        return shift3(p, dy=6 - 150 * k * k), "shocked"
    if kind == "swim":
        p = pose3(SWIM, 6.0 + u * 0.8, (x0 + 40 * u, z + 60), 0.0, S)
        low = min(q[1] for q in p.values())
        return shift3(p, dy=-60 - low), "cry"
    if kind == "trip":
        return trip_pose(u, x, z), ("shocked" if u < 0.6 else "cry")
    if kind == "lie":
        return trip_pose(1.0, x0, z), ("cry" if nm == "YOU" else "tired")
    if kind == "getup":
        g = pose3(GETUP, lerp(1.7, 4.6, k), (x, z), 0.0, S)
        return blend3(trip_pose(1.0, x, z), g, smooth(clamp(u / 0.25))), "determined"
    if kind == "tired":
        return pose3(TIRED, 1.0 + u * 0.8, (x, z), 0.0, S), "tired"
    if kind == "quit":
        p = pose3(WALK, 0.3 + (u * 1.1) % 1.2, (x, z + 160 * min(u, 2.5)), math.pi / 2, S)
        return p, "sad"
    if kind == "cheer":
        return pose3(JOY, 0.9 + u % 1.6, (x, z), -math.pi / 2, S), "happy"
    return pose3(IDLE, 0.4, (x, z), 0.0, S), "neutral"


def runner_pose(nm, s):
    i, sg, u, t0 = seg_of(nm, s)
    p, e = raw_pose(nm, sg, u, ZL[nm])
    if i > 0 and u < 0.12:     # crossfade from the previous move
        prev = PLANS[nm][i - 1]
        q, _ = raw_pose(nm, prev, prev[1], ZL[nm])
        p = blend3(q, p, smooth(u / 0.12))
    return p, e, sg[0]


def xpos(nm, s):
    return runner_pose(nm, s)[0]["hip"][0]


# ---------------------------------------------------------------- the story clock and the camera
YOU_TRIP = seg_start("YOU", "trip")
YOU_UP = seg_start("YOU", "getup")
EGO_DANCE = seg_start("EGO", "dance")
TAL_TIRED = seg_start("TALENT", "tired")
LUCK_TRIP = seg_start("LUCK", "trip")
YOU_FIN = seg_start("YOU", "cheer")
FB0 = YOU_TRIP - 0.0          # (no flashbacks in v1: the story is fast)
STORY_END = YOU_FIN + 3.4

SHOTS = [   # (from, who / point, yaw, dist, height)
    (0.0, "START", 0.55, 900, 110),
    (GO + 0.3, "PACK", 0.25, 1500, 160),
    (EGO_DANCE - 0.9, "EGO", 0.35, 1100, 150),
    (LUCK_TRIP - 0.7, "LUCK", 0.2, 1000, 120),
    (LUCK_TRIP + 0.9, "TALENT", -0.3, 950, 130),
    (YOU_TRIP - 0.6, "YOU", 0.6, 950, 300),
    (YOU_UP + 1.3, "YOU", -0.45, 1000, 130),
    (YOU_FIN - 0.4, "FIN", 0.6, 1050, 170),
]
SHOTS.sort(key=lambda sh: sh[0])


def cam_at(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    t0, who, yaw, dist, hgt = SHOTS[i]
    v = s - t0
    if who == "START":
        target = (START + 60, 120, 0.0)
    elif who == "PACK":
        xs = [xpos(n, s) for n in ("LUCK", "TALENT", "YOU")]
        target = (sum(xs) / 3 + 100, 120, 0.0)
    elif who == "FIN":
        target = (BG.FINISH_X + 60, 130, ZL["YOU"])
    else:
        p, _, _ = runner_pose(who, s)
        target = (p["hip"][0] + 90, 110, ZL[who])
    yaw += 0.08 * v          # the camera keeps orbiting a little
    return PCam(target, yaw, 0.12 + hgt / 4000, dist, 1500, W, H, 0.6), i


def draw_runner(st, cam, nm, p, e):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    f = cam.facing(0.0) if True else 1
    hx, hy = sp["head"]
    figure(st, sp, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    if COL[nm]:
        outfit(d, sp, COL[nm], f, legs=False)
    face(d, sp, e, f, 0.0)
    z = sc / S
    if nm == "YOU":
        nx, ny = sp["neck"]
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    if nm == "EGO" and e not in ("shocked", "cry"):
        rrect(d, (hx - 4 * z - (34 * z if f < 0 else 0), hy - 10 * z, hx + (30 * z if f > 0 else 4 * z), hy + 2 * z), 4, (12, 12, 16, 255))
    return sp, sc


def splash(st, cam, x, y, z, tau, big=1.0):
    if not (0 <= tau < 0.8):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(x + z))
    for _ in range(int(40 * big)):
        vx, vy, vz = rng.uniform(-160, 160), rng.uniform(200, 560) * big, rng.uniform(-160, 160)
        px, py, pz = x + vx * tau, y + vy * tau - 1100 * tau * tau, z + vz * tau
        if py > y - 10:
            sx, sy = cam.pt((px, py, pz))
            r = 5 * cam.scale_at((px, py, pz))
            ell(d, sx, sy, r, r, (200, 225, 255, int(230 * (1 - tau / 0.8))))
    for k in range(3):
        r = (60 + 260 * tau + k * 40) * big
        pts = [cam.pt((x + r * math.cos(a), y, z + r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 28)]
        line(d, pts + [pts[0]], (220, 235, 255, int(160 * (1 - tau / 0.8))), 3)


def frame(t):
    s = t
    if s >= STORY_END:
        s = STORY_END - 0.01
    cam, shot = cam_at(s)
    labels = []

    def extra(st):
        # laughers on the pier while DISCIPLINE is down
        laugh = []
        if YOU_TRIP + 0.8 <= s < YOU_UP + 0.4:
            for i, (nm, a, b) in enumerate(LAUGH):
                ct = a + (s * 1.0 + i * 0.37) % (b - a)
                p = pose3(nm, ct, (H1 - 300 + i * 150, BG.ZW + 130), -math.pi / 2, S)
                sp = cam.pose(p)
                sc = S * cam.scale_at(p["hip"])
                figure(st, sp, sc, light=(0.4, -0.9), body=(190, 194, 206))
                face(ImageDraw.Draw(st), sp, "laugh", 1, s)
                laugh.append(sp)
        order = sorted(ZL, key=lambda n: -cam.depth(runner_pose(n, s)[0]["hip"]))
        for nm in order:
            p, e, kind = runner_pose(nm, s)
            if kind == "swim" and s - seg_start(nm, "swim") > 2.2:      # he has swum away out of the race
                continue
            if cam.depth(p["hip"]) < 300:          # too close to the lens
                continue
            sp, sc = draw_runner(st, cam, nm, p, e)
            labels.append((nm, sp, sc, kind))
        # splashes
        tw = seg_start("EGO", "fallwater") + 0.45
        splash(st, cam, BEAM0 + 300, -40, ZL["EGO"] + 60, s - tw, 1.4)
        labels.append(("_laugh", laugh, 0, ""))

    im = BG.render(cam, s, extra)
    dd = ImageDraw.Draw(im)
    for nm, sp, sc, kind in labels:
        if nm == "_laugh":
            for i, p in enumerate(sp):
                hx, hy = p["head"]
                PW.spaced(dd, hx, hy - 70 + 8 * math.sin(s * 14 + i), "HAHAHA", font("InterDisplay-Bold.otf", 36), (255, 255, 255, 255), 2)
            continue
        hx, hy = sp["head"]
        if 0 < hx < W and 0 < hy < H and kind not in ("swim",):
            PW.spaced(dd, hx, hy - 60 * sc / S - 30, NAMES.get(nm, nm), font("Inter-SemiBold.otf", max(18, int(16 + 10 * sc / S))),
                      ((246, 200, 90) if nm == "YOU" else (230, 232, 240)) + (255,), 4)
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    pos = {nm: (sp["head"][0], sp["head"][1]) for nm, sp, sc, kind in labels if nm != "_laugh"}
    for who, a, b, txt in (("EGO", EGO_DANCE + 0.1, EGO_DANCE + 1.5, "LOOK AT ME!"),
                           ("LUCK", seg_start("LUCK", "stumble") + 0.1, seg_start("LUCK", "stumble") + 1.2, "LUCKY!"),
                           ("TALENT", TAL_TIRED + 0.3, TAL_TIRED + 1.8, "I'M DONE.")):
        if who in pos:
            R.bubble(st2, s, a, b, txt, pos[who][0] + 40, pos[who][1] - 60, 38)
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    # header: obstacles cleared by DISCIPLINE
    if s < GO:
        text(im, W / 2, 380, "4 RUNNERS.", 100, a=smooth(prog(s, 0.1, 0.35)))
        text(im, W / 2, 500, "3 OBSTACLES.", 100, col=GOLD, a=smooth(prog(s, 0.5, 0.75)))
        if s > GO - 0.5:
            text(im, W / 2, 700, "GO!", 160, col=(230, 70, 60), a=smooth(prog(s, GO - 0.5, GO - 0.3)))
    else:
        alive = [n for n in ZL if PLANS[n][seg_of(n, s)[0]][0] not in ("swim", "lie", "quit", "tired") or (n == "YOU")]
        rank = sorted(ZL, key=lambda n: -xpos(n, s) if n in alive else 1e9)
        pos_you = rank.index("YOU") + 1
        gold = s >= YOU_FIN
        PW.spaced(dd, W / 2, 60, "POSITION", font("Inter-SemiBold.otf", 26), (210, 216, 232, 255), 6)
        PW.spaced(dd, W / 2, 96, f"{pos_you}/4", font("InterDisplay-Bold.otf", 120), (GOLD if gold else (246, 246, 250)) + (255,), 4)
    if YOU_TRIP + 0.9 <= s < YOU_UP + 0.2:
        text(im, W / 2, 380, "EVERYONE LAUGHED.", 76, a=smooth(prog(s, YOU_TRIP + 0.9, YOU_TRIP + 1.1)))
    if YOU_UP + 0.6 <= s < YOU_UP + 2.0:
        text(im, W / 2, 380, "HE GOT UP.", 96, col=GOLD, a=smooth(prog(s, YOU_UP + 0.6, YOU_UP + 0.8)) * (1 - smooth(prog(s, YOU_UP + 1.7, YOU_UP + 2.0))))
    if s >= YOU_FIN + 0.6:
        text(im, W / 2, 380, "OBSTACLES DON'T STOP YOU.", 64, a=smooth(prog(s, YOU_FIN + 0.6, YOU_FIN + 0.9)))
        text(im, W / 2, 470, "QUITTING DOES.", 88, col=GOLD, a=smooth(prog(s, YOU_FIN + 1.3, YOU_FIN + 1.6)))
        rng = np.random.default_rng(int(s * 10) % 9)
        cd = ImageDraw.Draw(im)
        for _ in range(110):
            x, y0 = rng.uniform(0, W), rng.uniform(-200, 0)
            y = y0 + ((s - YOU_FIN) * rng.uniform(300, 600)) % (H + 200)
            cd.rectangle((x, y, x + 10, y + 5), fill=[(246, 200, 90), (230, 70, 60), (255, 255, 255)][int(x) % 3] + (255,))
    for j in range(1, len(SHOTS)):
        if abs(s - SHOTS[j][0]) < 0.1:
            im = whip(im, 1 - abs(s - SHOTS[j][0]) / 0.1)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Rynos Theme.mp3", 53.0


def audio():
    vd = STORY_END / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - YOU_FIN / SPEED, vd), 0.0, 1.1, fin=0.02, fout=1.0)
    mix_in(out, tone(880, 0.3, (1, 2), a=0.002, d=0.2), (GO - 0.5) / SPEED, 0.2, 0.0)
    mix_in(out, noise(0.2, 2, lo=200, hi=5000)[:int(0.2 * SR)] * env(int(0.2 * SR), 0.001, 0.1), GO / SPEED, 0.5, 0.0)   # the gun
    tw = (seg_start("EGO", "fallwater") + 0.45) / SPEED
    mix_in(out, noise(0.9, 5, lo=200, hi=6000)[:int(0.9 * SR)] * env(int(0.9 * SR), 0.005, 0.6), tw, 0.6, 0.0)
    for nm, kind in (("YOU", "trip"), ("LUCK", "trip")):
        at = (seg_start(nm, kind) + 0.7) / SPEED
        mix_in(out, tone(60, 0.4, (1, 0.5), a=0.001, d=0.2), at, 0.6, 0.0)
    l0 = (YOU_TRIP + 0.9) / SPEED
    for k in range(18):
        mix_in(out, noise(0.12, 30 + k, lo=400, hi=2400)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.01, 0.06), l0 + k * 0.12, 0.12, 0.0)
    rng = np.random.default_rng(1)
    for j in range(240):
        at = YOU_FIN / SPEED + rng.uniform(0, vd - YOU_FIN / SPEED - 0.4)
        mix_in(out, noise(0.03, 100 + j, lo=800, hi=6000)[:int(0.03 * SR)] * env(int(0.03 * SR), 0.001, 0.02), at, 0.05, 0.0)
    for t0, *_ in SHOTS[1:]:
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), t0 / SPEED - 0.15, 0.1, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 2.4, EGO_DANCE - 0.5, EGO_DANCE + 0.6, EGO_DANCE + 2.0, EGO_DANCE + 3.2,
                                                  LUCK_TRIP + 0.4, TAL_TIRED + 0.6, YOU_TRIP + 0.2, YOU_TRIP + 1.4, YOU_UP + 0.8,
                                                  YOU_UP + 2.4, YOU_FIN - 0.2, YOU_FIN + 1.8]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (240 * cols, 427 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((240, 427), Image.LANCZOS), ((j % cols) * 240, (j // cols) * 427))
        p = os.path.join(here, "obstacle", "stills.png")
        sheet.save(p)
        print(p, "story", round(STORY_END, 1), "video", round(STORY_END / SPEED, 1), [round(x, 1) for x in ts])
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    NF = int(round(STORY_END / SPEED * FPS))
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
