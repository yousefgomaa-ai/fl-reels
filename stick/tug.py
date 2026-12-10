#!/usr/bin/env python3
"""WHO OUTSMARTS DISCIPLINE? - tug of war on a wooden pier at night, a mud pit in the middle, the sea behind them.

DISCIPLINE (STREAK 99) drags MOTIVATION into the mud: 100. "NEXT." OBSESSION (black, glowing red) takes the rope.
EGO joins DISCIPLINE's side - 2 vs 1. "WHO SAID FAIR?" They drag OBSESSION to the edge: "STAY DOWN."
OBSESSION: "...OK." - and lets go. They fly backwards off the end of the pier into the sea.
"...CHEATER."  "LET GO."  OBSESSION · 0 PULLS.  THEY PULLED HARDER. / OBSESSION THOUGHT FASTER.

Real capture: pull heavy object 81_07 (the steady pull 3.0-4.5 + root motion), knocked back 90_18, trip 104_13,
walk 07_01, idle 79_73, joy 79_69, swim 125_06 (in the water).

    python3 stick/tug.py --stills [t ...]   -> stick/tug/stills.png
    python3 stick/tug.py stick/tug.mp4 [--silent]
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
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, S, GOLD  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, PCam  # noqa
from football import P3, floor_it, b3, clip_poly, glow_at, eye_cam  # noqa

FPS, SR = 30, 44100
SPEED = 1.05
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

PULL, PU_A, PU_B = "081/81_07", 3.0, 4.5
KOF, TRIP, WALK, IDLE, JOY, SWIM = "090/90_18", "104/104_13", "007/07_01", "079/79_73", "079/79_69", "125/125_06"

PIT = 95.0                   # the mud pit: x in [-PIT, PIT]
EDGE = 690.0                 # the end of the pier behind DISCIPLINE (the sea beyond)
PIER_L = -900.0
PIER_Z = 170.0

# ---------------------------------------------------------------- the story (story seconds)
M_FALL = 1.45                 # MOTIVATION goes into the mud
NEXT = 2.2
O_IN0, O_IN1 = 2.4, 3.6       # OBSESSION walks in, takes the rope
E_IN0, E_IN1 = 3.3, 4.5       # EGO walks in behind DISCIPLINE
FAIR = 4.6                    # "WHO SAID FAIR?"
PULL0, STAY = 5.6, 7.0        # they drag him to the edge, "STAY DOWN."
OK = 8.4                      # "...OK."
LETGO = 9.2                   # he lets go
SPLASH = LETGO + 0.85
CHEAT, LETGO_LINE = 11.0, 12.2
S_LINE1, S_LINE2 = 13.4, 14.1
S_END = 16.0


def rope_c(s):
    """where the middle of the rope is (x): it moves toward whoever is winning"""
    ks = [(0.0, 0.0), (0.7, 40.0), (M_FALL, 160.0), (O_IN1, 0.0), (PULL0, 0.0), (STAY, 70.0), (OK, 110.0), (LETGO, 110.0)]
    ks = np.array(ks)
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


def pull_pose(x, heading, s, phase=0.0, sc=S):
    ct = PU_A + ((s * 0.7 + phase) % 1.0) * (PU_B - PU_A)
    return P3(PULL, ct, (x, 0.0), heading, sc)


# ---------------------------------------------------------------- the four
def dis_pose(s):
    c = rope_c(s)
    x = c + 250
    if s < LETGO:
        if NEXT - 0.2 <= s < O_IN1 - 0.1:
            return P3(IDLE, 1.0 + s * 0.5, (x + 10, 0.0), math.pi)       # stands, waits for the next one
        return pull_pose(x, 0.0, s, 0.1)
    return fall_back(x, s, 0.0)


def ego_pose(s):
    c = rope_c(s)
    if s < E_IN0:
        return None
    if s < E_IN1:     # walks in from the end of the pier
        u = (s - E_IN0) / (E_IN1 - E_IN0)
        x = lerp(EDGE - 40, c + 410, u)
        return P3(WALK, 0.3 + (u * 2.4 % 1.2), (x, 60.0), math.pi)
    x = c + 410
    if s < LETGO:
        return pull_pose(x, 0.0, s, 0.55)
    return fall_back(x, s, 0.12)


def fall_back(x, s, lag):
    """the rope goes slack: they fly backwards, off the end of the pier, into the sea"""
    u = max(0.0, s - LETGO - lag)
    k = clamp(u / 0.75)
    p = P3(KOF, lerp(0.7, 1.45, k), (x, 0.0), math.pi, S)
    dx = 330 * (1 - (1 - min(u, 0.9) / 0.9) ** 2)
    p = {j: v + np.array([dx, 0.0, 0.0]) for j, v in p.items()}
    hip = p["hip"]
    if hip[0] > EDGE + 20:            # past the edge: down into the water
        fall = (hip[0] - EDGE - 20) / 120
        p = {j: v + np.array([0.0, -min(600.0, 260 * fall * fall), 0.0]) for j, v in p.items()}
    return p


def water_head(who, s):
    """after the splash: just the head bobbing in the water"""
    if s < SPLASH + 0.6:
        return None
    x = EDGE + (190 if who == "EGO" else 120)
    z = 80 if who == "EGO" else -40
    return np.array([x, -60 + 8 * math.sin(s * 3 + (1 if who == "EGO" else 0)), z])


def obs_pose(s):
    c = rope_c(s)
    x = c - 250
    if s < O_IN0:
        return None
    if s < O_IN1:     # walks in from the dark
        u = (s - O_IN0) / (O_IN1 - O_IN0)
        xx = lerp(PIER_L + 80, x, u)
        return P3(WALK, 0.3 + (u * 2.4 % 1.2), (xx, -30.0), 0.0)
    if s < OK:
        return pull_pose(x, math.pi, s, 0.3)
    if s < LETGO + 0.1:        # stands up straight, looks at them
        k = smooth(prog(s, OK, OK + 0.5))
        return b3(pull_pose(x, math.pi, OK, 0.3), P3(IDLE, 1.2, (x, 0.0), 0.0), k)
    return P3(IDLE, 1.2 + (s - LETGO) * 0.4, (x, 0.0), 0.0)


def mot_pose(s):
    """MOTIVATION, the 99th... no, the 100th: dragged into the mud"""
    if s >= M_FALL + 0.8:
        return None
    c = rope_c(s)
    x = c - 250
    if s < M_FALL - 0.35:
        return pull_pose(x, math.pi, s, 0.75)
    u = s - (M_FALL - 0.35)
    p = P3(TRIP, lerp(0.62, 1.18, clamp(u / 0.6)), (lerp(x, -20, clamp(u / 0.5)), 0.0), 0.0)
    if u > 0.35:      # into the pit
        p = {j: v + np.array([0.0, -140 * clamp((u - 0.35) / 0.4), 0.0]) for j, v in p.items()}
    return p


def hands(p):
    return (p["hl"] + p["hr"]) / 2


# ---------------------------------------------------------------- the world
def draw_sky_sea(st, cam, s):
    d = ImageDraw.Draw(st)
    hy = cam.pt(cam.C + np.array([cam.fw[0], 0, cam.fw[2]]) * 40000)[1]
    for y in range(0, H, 6):
        if y < hy:
            k = clamp((y - hy + 1400) / 1400)
            col = (int(lerp(4, 22, k)), int(lerp(6, 24, k)), int(lerp(14, 44, k)))
        else:
            k = clamp((y - hy) / 900)
            col = (int(lerp(16, 6, k)), int(lerp(22, 10, k)), int(lerp(40, 20, k)))
        d.rectangle((0, y * K, W * K, (y + 6) * K), fill=col + (255,))
    rng = np.random.default_rng(3)
    for _ in range(220):
        x, y = rng.uniform(0, W), rng.uniform(0, max(10.0, hy - 40))
        r = rng.uniform(0.5, 1.8)
        ell(d, x, y, r, r, (255, 255, 255, int(rng.uniform(80, 230))))
    moon = cam.C + np.array([0.35, 0.22, 1.0]) * 40000
    if cam.depth(moon) > 100:
        mx, my = cam.pt(moon)
        glow_at(st, [(mx, my)], 140, (190, 210, 255), 90, blur=0.6)
        ell(d, mx, my, 46, 46, (236, 238, 228, 255))
        for k in range(18):       # its reflection on the sea, broken by the waves
            yy = hy + 12 + k * 26
            if yy > H:
                break
            w = (30 + k * 6) * (0.6 + 0.4 * math.sin(s * 2 + k * 1.7))
            line(d, [(mx - w, yy), (mx + w, yy)], (200, 215, 255, int(110 * (1 - k / 18))), 3)
    # far city lights on the horizon
    for k in range(60):
        x = (k * 37.3 + 13) % W
        ell(d, x, hy - 3 - (k % 5), 1.6, 1.6, (255, 200, 120, 200))


def draw_pier(st, cam, s):
    d = ImageDraw.Draw(st)
    # posts going down into the water
    for x in np.arange(PIER_L, EDGE + 1, 180):
        for z in (-PIER_Z, PIER_Z):
            a, b = (x, 0, z), (x, -320, z)
            if cam.depth(a) > 30:
                line(d, [cam.pt(a), cam.pt(b)], (40, 30, 26, 255), max(2, 18 * cam.scale_at(a)))
    # the deck: planks across, the mud pit cut in the middle
    xs = list(np.arange(PIER_L, EDGE, 46.0))
    for i, x0 in enumerate(xs):
        x1 = min(EDGE, x0 + 44)
        if -PIT < (x0 + x1) / 2 < PIT:
            continue
        sh = 0.85 + 0.15 * math.sin(i * 7.7)
        col = (int(120 * sh), int(86 * sh), int(58 * sh))
        q = [(x0, 0, -PIER_Z), (x1, 0, -PIER_Z), (x1, 0, PIER_Z), (x0, 0, PIER_Z)]
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    front = [(PIER_L, 0, -PIER_Z), (EDGE, 0, -PIER_Z), (EDGE, -26, -PIER_Z), (PIER_L, -26, -PIER_Z)]
    sp = clip_poly(front, cam)
    if len(sp) >= 3:
        poly(d, sp, (62, 44, 32, 255))
    # the mud pit
    for (y, col) in ((-1, (54, 38, 26)), (-36, (86, 60, 36))):
        q = [(-PIT, y, -PIER_Z), (PIT, y, -PIER_Z), (PIT, y, PIER_Z), (-PIT, y, PIER_Z)]
        sp = clip_poly(q, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    for k in range(5):        # bubbles in the mud
        ph = (s * 0.7 + k * 0.23) % 1.0
        q = (-60 + k * 30, -34, -100 + k * 45)
        if cam.depth(q) > 30:
            x, y = cam.pt(q)
            r = 6 * ph * cam.scale_at(q)
            ell(d, x, y, r, r * 0.6, (120, 92, 60, int(200 * (1 - ph))))
    # the lamp over the pit: a post with a hanging light and its cone
    top = np.array([0.0, 560.0, PIER_Z + 40])
    for a, b in (((0, 0, PIER_Z + 40), top), (top, (0, 560, 0)), ((0, 560, 0), (0, 520, 0))):
        if cam.depth(a) > 30 and cam.depth(b) > 30:
            line(d, [cam.pt(a), cam.pt(b)], (30, 32, 40, 255), max(2, 10 * cam.scale_at(a)))
    lamp = np.array([0.0, 515.0, 0.0])
    if cam.depth(lamp) > 30:
        lx, ly = cam.pt(lamp)
        gx0, gy0 = cam.pt((-320, 0, 0))
        gx1, gy1 = cam.pt((320, 0, 0))
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).polygon([(lx * K, ly * K), (gx0 * K, gy0 * K), (gx1 * K, gy1 * K)], fill=(255, 236, 190, 34))
        st.alpha_composite(lay)
        glow_at(st, [(lx, ly)], 60, (255, 230, 170), 200, blur=0.6)
        ell(d, lx, ly, 14 * cam.scale_at(lamp), 8 * cam.scale_at(lamp), (255, 248, 220, 255))
    # the sign at the far end: PIER 9 · TUG NIGHT
    sx = PIER_L + 60
    for zz in (-90, 90):
        a, b = (sx, 0, zz + PIER_Z * 0.6), (sx, 300, zz + PIER_Z * 0.6)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b)], (36, 28, 24, 255), max(2, 10 * cam.scale_at(a)))
    c = (sx, 340, PIER_Z * 0.6)
    if cam.depth(c) > 30:
        x, y = cam.pt(c)
        sc = cam.scale_at(c)
        rrect(d, (x - 120 * sc, y - 40 * sc, x + 120 * sc, y + 40 * sc), 8 * sc, (20, 14, 18, 255), (255, 70, 90, 255), max(1, 3 * sc))
        PW.spaced(d, x * K, (y - 24 * sc) * K, "TUG NIGHT", font(BOLD, max(8, int(34 * sc * K))), (255, 90, 110, 255), 2)


def splash(st, d, cam, at, s, t0, big=1.0, col=(200, 220, 255)):
    u = s - t0
    if not (0 <= u < 1.2) or cam.depth(at) < 30:
        return
    x, y = cam.pt(at)
    sc = cam.scale_at(at) * big
    rng = np.random.default_rng(int(at[0]))
    for k in range(30):
        a = rng.uniform(0.2, math.pi - 0.2)
        v = rng.uniform(250, 600) * sc
        px, py = x + math.cos(a) * v * u, y - math.sin(a) * v * u + 900 * sc * u * u
        r = rng.uniform(3, 8) * sc
        ell(d, px, py, r, r, col + (int(230 * (1 - u / 1.2)),))
    ell(d, x, y, 120 * sc * (0.3 + u), 26 * sc * (0.3 + u), None, col + (int(200 * (1 - u / 1.2)),), max(1, 3 * sc))


# ---------------------------------------------------------------- drawing people and the rope
LOOK = {"DIS": ((255, 255, 255), "DISCIPLINE", (255, 255, 255)), "EGO": ((178, 180, 192), "EGO", (230, 232, 240)),
        "OBS": ((22, 18, 22), "OBSESSION", (255, 80, 70)), "MOT": ((250, 190, 90), "MOTIVATION", (255, 210, 130))}


def draw_person(st, cam, who, p, s):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    body, _, _ = LOOK[who]
    if who == "OBS":
        heat = 0.5 + 0.5 * smooth(prog(s, PULL0, STAY)) + 0.5 * max(0.0, 1 - abs(s - OK) / 0.6)
        glow_at(st, [sp["hip"], sp["neck"], sp["head"], sp["fl"], sp["fr"]], 46 * sc, (255, 40, 30), int(min(255, 150 * heat)), blur=0.6)
    figure(st, sp, sc, light=(0.4, -0.9), body=body)
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    if who == "OBS":         # red outline + two red eyes, no face
        hx, hy = sp["head"]
        for dx in (-9, 9):
            ell(d, hx + (dx + 6 * f) * sc, hy - 2 * sc, 5 * sc, 3.5 * sc, (255, 60, 50, 255))
    else:
        if who == "DIS":
            expr = "determined" if s < LETGO else "shocked"
        elif who == "EGO":
            expr = "smug" if s < LETGO else "shocked"
        else:
            expr = "nervous" if s < M_FALL - 0.4 else "shocked"
        face(d, sp, expr, f, s)
    if who == "EGO":
        hx, hy = sp["head"]
        nx, ny = sp["neck"]
        an = math.atan2(hy - ny, hx - nx)
        r = 31 * sc
        cx, cy = hx + math.cos(an) * r * 0.45, hy + math.sin(an) * r * 0.45
        px, py = -math.sin(an), math.cos(an)
        line(d, [(cx - px * r * 0.95, cy - py * r * 0.95), (cx + px * r * 0.95, cy + py * r * 0.95)], (240, 196, 60, 255), max(2, 9 * sc))
    return sp, sc


def rope_points(s):
    """the rope runs hand to hand; slack (lying on the deck) once he lets go"""
    left = None
    if s < NEXT + 0.6:
        p = mot_pose(s)
        if p is not None and s < M_FALL + 0.2:
            left = hands(p)
    elif s >= O_IN1 - 0.1:
        p = obs_pose(s)
        if p is not None and s < LETGO:
            left = hands(p)
    right = [hands(dis_pose(s))] if s < LETGO + 0.15 else []
    e = ego_pose(s)
    if e is not None and E_IN1 <= s < LETGO + 0.2:
        right.append(hands(e))
    if left is None and not right:
        return []
    if left is None:      # slack: from their hands down to the deck, lying toward the pit
        a = right[0]
        pts = [a, np.array([a[0] - 120, 5.0, a[2]]), np.array([-60.0, 5.0, a[2]]), np.array([-300.0, 5.0, a[2] - 20])]
        return pts
    pts = [left]
    for r in right:
        pts.append(r)
    return pts


def draw_rope(d, cam, s):
    pts = rope_points(s)
    if len(pts) < 2:
        return
    seg = []
    for a, b in zip(pts[:-1], pts[1:]):
        for k in np.linspace(0, 1, 10):
            q = a + (b - a) * k
            q[1] -= 22 * math.sin(math.pi * k) * (0.3 if s < LETGO else 1.0)
            seg.append(q)
    sp = [cam.pt(q) for q in seg if cam.depth(q) > 30]
    if len(sp) > 1:
        sc = cam.scale_at(seg[len(seg) // 2])
        line(d, sp, (60, 40, 20, 255), max(2, 9 * sc))
        line(d, sp, (196, 160, 96, 255), max(1.5, 6 * sc))
    # the red flag in the middle of the rope
    mid = np.array([rope_c(s), (pts[0][1] + pts[-1][1]) / 2 - 10, pts[0][2]])
    if s < LETGO and cam.depth(mid) > 30:
        x, y = cam.pt(mid)
        sc = cam.scale_at(mid)
        poly(d, [(x, y), (x + 4 * sc, y + 40 * sc), (x - 4 * sc, y + 40 * sc)], (220, 40, 40, 255))


# ---------------------------------------------------------------- cameras
def camera(s):
    if s < NEXT:                     # wide, side on: DISCIPLINE drags MOTIVATION in
        return eye_cam((60, 190, -800), (40, 160, 0), 1100, 0.66)
    if s < O_IN1:                    # NEXT: the dark end of the pier, OBSESSION walks out of it
        return eye_cam((-200, 190, -760), (-380, 160, 0), 1100, 0.64)
    if s < PULL0:                    # EGO joins: 2 vs 1
        return eye_cam((240, 190, -720), (260, 160, 0), 1100, 0.64)
    if s < OK - 0.2:                 # the pull, wide
        return eye_cam((60, 190, -800), (40, 160, 0), 1100, 0.66)
    if s < LETGO:                    # close on OBSESSION: "...OK."
        p = obs_pose(s)["hip"]
        return eye_cam((p[0] + 220, 220, -520), (p[0], 220, 0), 1150, 0.58)
    if s < CHEAT - 0.4:              # they fly off the end
        return eye_cam((360, 230, -950), (540, 90, 0), 1100, 0.62)
    if s < LETGO_LINE - 0.1:         # EGO in the water: "...CHEATER."
        return eye_cam((EDGE - 120, 150, -520), (EDGE + 180, -40, 60), 1150, 0.6)
    if s < S_LINE1 - 0.6:            # OBSESSION: "LET GO."
        p = obs_pose(s)["hip"]
        return eye_cam((p[0] + 160, 230, -420), (p[0], 230, 0), 1150, 0.6)
    return eye_cam((40, 230, -950), (60, 130, 0), 1100, 0.66)


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    if M_FALL - 0.2 <= s < M_FALL + 0.4 or LETGO - 0.05 <= s < SPLASH + 0.3:
        r = 0.45
    if OK - 0.1 <= s < LETGO:
        r = min(r, 0.7)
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
def bubble(dd, x, y, txt, col=(255, 255, 255), size=40, red=False):
    f = font(BOLD, size)
    w = sum(f.getlength(c) for c in txt) + 4 * len(txt) + 36
    x = clamp(x, w / 2 + 20, W - w / 2 - 20)
    fill = (20, 10, 12, 235) if red else (250, 250, 252, 240)
    tc = (255, 70, 60) if red else (20, 20, 26)
    dd.rounded_rectangle((x - w / 2, y - size * 0.75, x + w / 2, y + size * 0.85), 14, fill=fill, outline=(255, 70, 60, 255) if red else None, width=3)
    PW.spaced(dd, x, y - size * 0.55, txt, f, tc + (255,), 3)


SAYS = [("DIS", NEXT, NEXT + 1.0, "NEXT."), ("EGO", FAIR, FAIR + 1.1, "WHO SAID FAIR?"), ("DIS", STAY, STAY + 1.1, "STAY DOWN."),
        ("OBS", OK, LETGO, "...OK."), ("EGO", CHEAT, CHEAT + 1.1, "...CHEATER."), ("OBS", LETGO_LINE, LETGO_LINE + 1.1, "LET GO.")]


def hud(im, s, heads):
    dd = ImageDraw.Draw(im)
    if s < S_LINE1 - 0.5:
        text(im, W / 2, 80, "WHO OUTSMARTS", 66, col=(240, 240, 246), a=1.0)
        text(im, W / 2, 152, "DISCIPLINE?", 66, col=(255, 196, 60), a=1.0)
        if s < O_IN1:
            n = 99 if s < M_FALL + 0.2 else 100
            PW.spaced(dd, W / 2, 238, f"DISCIPLINE  ·  STREAK {n}", font(SEMI, 30), (230, 232, 240, 255), 4)
        elif s < LETGO + 0.6:
            PW.spaced(dd, W / 2, 238, "DISCIPLINE + EGO  vs  OBSESSION", font(SEMI, 30), (230, 232, 240, 255), 4)
        else:
            PW.spaced(dd, W / 2, 238, "OBSESSION  ·  0 PULLS", font(SEMI, 34), (255, 80, 70, 255), 4)
    if E_IN1 <= s < PULL0 + 1.5:
        PW.spaced(dd, W / 2, 300, "2  vs  1", font(BOLD, 46), (255, 120, 100, 255), 4)
    for who, t0, t1, txt in SAYS:
        if t0 <= s < t1 and who in heads:
            x, y = heads[who]
            bubble(dd, x, y - 110, txt, red=(who == "OBS"))
    for j, (ln, col, t0) in enumerate((("THEY PULLED HARDER.", (240, 240, 246), S_LINE1), ("OBSESSION THOUGHT FASTER.", (255, 90, 70), S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.35))
        if al > 0:
            text(im, W / 2, 300 + j * 96, ln, 56, col=col, a=al)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.35 + 0.75 * np.exp(-(((_xx - W / 2) / (W * 0.65)) ** 2 + ((_yy - H * 0.55) / (H * 0.55)) ** 2)))[..., None]
TOPDARK = np.clip((_yy[..., None] - 150) / 900, 0, 1)


def frame_story(t):
    s = story(t)
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    draw_sky_sea(st, cam, s)
    draw_pier(st, cam, s)
    d = ImageDraw.Draw(st)
    items = []
    for who, fn in (("DIS", dis_pose), ("EGO", ego_pose), ("OBS", obs_pose), ("MOT", mot_pose)):
        p = fn(s)
        if p is not None and min(cam.depth(v) for v in p.values()) > 120:
            items.append((cam.depth(p["hip"]), who, p))
    items.sort(key=lambda q: -q[0])
    heads = {}
    draw_rope(d, cam, s)
    for dep, who, p in items:
        if who in ("DIS", "EGO") and s >= SPLASH + 0.1:
            continue        # under the water now
        sp, sc = draw_person(st, cam, who, p, s)
        heads[who] = sp["head"]
    for who in ("DIS", "EGO"):
        hp = water_head(who, s)
        if hp is not None and cam.depth(hp) > 40:
            x, y = cam.pt(hp)
            sc = S * cam.scale_at(hp)
            col = (255, 255, 255) if who == "DIS" else (178, 180, 192)
            ell(d, x, y, 33 * sc, 33 * sc, (20, 20, 26, 255))
            ell(d, x, y, 30 * sc, 30 * sc, col + (255,))
            face(d, {"head": (x, y), "neck": (x, y + 40 * sc)}, "cry" if who == "DIS" else "sad", -1, s)
            ell(d, x, y + 26 * sc, 60 * sc, 10 * sc, None, (190, 210, 255, 200), max(1, 2 * sc))
            heads[who] = (x, y)
    splash(st, d, cam, np.array([0.0, -30.0, 0.0]), s, M_FALL + 0.1, 0.8, col=(120, 90, 56))
    splash(st, d, cam, np.array([EDGE + 130, -40.0, 0.0]), s, SPLASH, 1.4)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    if OK - 0.1 <= s < LETGO + 0.3:          # the room goes red around him
        k = smooth(prog(s, OK - 0.1, OK + 0.3)) * (1 - smooth(prog(s, LETGO, LETGO + 0.3)))
        a = a * (1 - 0.25 * k) + np.array([120, 0, 0], np.float32) * 0.25 * k
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.6 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    dd = ImageDraw.Draw(im)
    for dep, who, p in items:
        if who in heads and s < S_LINE1 - 0.5 and not (who in ("DIS", "EGO") and s >= SPLASH):
            hx, hy = heads[who]
            _, lab, lc = LOOK[who]
            PW.spaced(dd, hx, hy - 80, lab, font(SEMI, 32), lc + (240,), 3)
    hud(im, s, heads)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC = "Hitman.mp3"
HIT = 40.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, max(0.0, HIT - video_of(LETGO)), DUR), 0.0, 0.9, fin=0.05, fout=1.0)
    tt = np.arange(n) / SR
    sea = noise(DUR, 4, lo=80, hi=900)[:n]
    sea = np.pad(sea, (0, n - len(sea))) * (0.04 + 0.02 * np.sin(tt * 0.8))
    out += sea[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    burst(video_of(M_FALL + 0.1), 0.6, 60, 900, 0.8, 5)           # SPLAT (mud)
    burst(video_of(LETGO), 0.15, 800, 5000, 0.5, 6)               # the rope snaps slack
    burst(video_of(SPLASH), 1.2, 100, 6000, 1.0, 7)               # SPLASH
    mix_in(out, tone(50, 0.8, (1, 2), a=0.002, d=0.7), video_of(SPLASH), 0.6, 0.0)
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "tug"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.3, 1.0, M_FALL + 0.3, NEXT + 0.3, 3.0, 4.0, FAIR + 0.4, 6.2, STAY + 0.4, OK + 0.3, LETGO + 0.25, LETGO + 0.6,
              SPLASH + 0.2, CHEAT + 0.4, LETGO_LINE + 0.4, S_END - 0.5]
        ts = [float(a) for a in sys.argv[2:]] or [video_of(x) for x in ss]
        cols = 4
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "tug", "stills.png")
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
