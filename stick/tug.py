#!/usr/bin/env python3
"""WHO OUTSMARTS DISCIPLINE? - an underground pull club: a dark room, a crowd along the back wall, a pit of spikes in
the middle and a wall of spikes behind each side (owner: the same place and the same punishment, our design, no blood).

DISCIPLINE (STREAK 99) drags MOTIVATION into the mud: 100. "NEXT." OBSESSION (black, glowing red) takes the rope.
EGO joins DISCIPLINE's side - 2 vs 1. "WHO SAID FAIR?" They drag OBSESSION to the edge: "STAY DOWN."
OBSESSION: "...OK." - and lets go. They fly backwards into the spike wall behind them.
"...CHEATER."  "LET GO."  OBSESSION · 0 SCRATCHES.  THEY PULLED HARDER. / OBSESSION THOUGHT FASTER.

Real capture: pull heavy object 81_07 (the steady pull 3.0-4.5), knocked back 90_18, trip 104_13, walk 07_01,
idle 79_73, laugh 79_70 (the crowd).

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

PULL, PU_MID, PU_AMP = "018/18_03", 2.15, 0.6     # two-person capture "A pulls B": upright, leaning back, arms out
KOF, TRIP, WALK, IDLE, JOY, SWIM = "090/90_18", "104/104_13", "007/07_01", "079/79_73", "079/79_69", "125/125_06"

PIT = 95.0                   # the mud pit: x in [-PIT, PIT]
EDGE = 640.0                 # the spike wall behind DISCIPLINE and EGO
LWALL = -640.0               # the spike wall behind the challenger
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
SPLASH = LETGO + 0.55          # they hit the spike wall
CHEAT, LETGO_LINE = 11.0, 12.2
S_LINE1, S_LINE2 = 13.4, 14.1
S_END = 16.0


def rope_c(s):
    """where the middle of the rope is (x): it moves toward whoever is winning"""
    ks = [(0.0, 0.0), (0.7, 40.0), (M_FALL, 160.0), (O_IN1, 0.0), (PULL0, 0.0), (STAY, 70.0), (OK, 110.0), (LETGO, 110.0)]
    ks = np.array(ks)
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


def pull_pose(x, heading, s, phase=0.0, sc=S):
    """heading = the old convention (0: on the right, pulling to the right); the capture's arms point forward, so turn it
    round. The clip time sways smoothly to and fro (no loop seam)."""
    ct = PU_MID + PU_AMP * math.sin(s * 2.0 + phase * 6.28)
    return P3(PULL, ct, (x, 0.0), heading + math.pi, sc)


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
        z = lerp(-520.0, 60.0, u)
        return P3(WALK, 0.3 + (u * 2.4 % 1.2), (c + 410, z), math.pi / 2)
    x = c + 410
    if s < LETGO:
        return pull_pose(x, 0.0, s, 0.55)
    return fall_back(x, s, 0.12)


def fall_back(x, s, lag):
    """the rope goes slack: they fly backwards into the spike wall and slide down it"""
    u = max(0.0, s - LETGO - lag)
    k = clamp(u / 0.75)
    p = P3(KOF, lerp(0.7, 1.45, k), (x, 0.0), math.pi, S)
    dx = min(EDGE - 60 - x, 330 * (1 - (1 - min(u, 0.6) / 0.6) ** 2))
    p = {j: v + np.array([dx, 0.0, 0.0]) for j, v in p.items()}
    over = max(v[0] for v in p.values()) - (EDGE - 12)
    if over > 0:                      # nothing goes through the wall
        p = {j: v - np.array([over, 0.0, 0.0]) for j, v in p.items()}
    return floor_it(p, 6.0)


def water_head(who, s):
    return None


def obs_pose(s):
    c = rope_c(s)
    x = c - 250
    if s < O_IN0:
        return None
    if s < O_IN1:     # walks in from the dark
        u = (s - O_IN0) / (O_IN1 - O_IN0)
        xx = lerp(LWALL + 90, x, u)
        return P3(WALK, 0.3 + (u * 2.4 % 1.2), (xx, -30.0), 0.0)
    if s < OK:
        return pull_pose(x, math.pi, s, 0.3)
    if s < LETGO + 0.1:        # stands up straight, looks at them
        k = smooth(prog(s, OK, OK + 0.5))
        return b3(pull_pose(x, math.pi, OK, 0.3), P3(IDLE, 1.2, (x, 0.0), 0.0), k)
    return P3(IDLE, 1.2 + (s - LETGO) * 0.4, (x, 0.0), 0.0)


def mot_pose(s):
    """MOTIVATION, the 99th... no, the 100th: dragged into the mud"""
    if s >= M_FALL + 0.55:
        return None
    c = rope_c(s)
    x = c - 250
    if s < M_FALL - 0.35:
        return pull_pose(x, math.pi, s, 0.75)
    u = s - (M_FALL - 0.35)
    p = P3(TRIP, lerp(0.62, 1.18, clamp(u / 0.6)), (lerp(x, -20, clamp(u / 0.5)), 0.0), 0.0)
    if u > 0.35:      # into the pit
        p = {j: v + np.array([0.0, -190 * clamp((u - 0.35) / 0.4) ** 1.5, 0.0]) for j, v in p.items()}
    return p


def hands(p):
    return (p["hl"] + p["hr"]) / 2


# ---------------------------------------------------------------- the world
def draw_room(st, cam, s):
    """the pull club: concrete, high windows, one hanging lamp, the crowd along the back wall, the spike pit, the spike walls"""
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), fill=(10, 10, 14, 255))
    BACK = 620.0

    def q(pts, col):
        sp = clip_poly(pts, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    q([(-2000, 0, BACK), (2000, 0, BACK), (2000, 1400, BACK), (-2000, 1400, BACK)], (26, 27, 34))              # back wall
    for x0 in (-520, -60, 400):                                                                               # windows
        q([(x0, 620, BACK - 1), (x0 + 180, 620, BACK - 1), (x0 + 180, 900, BACK - 1), (x0, 900, BACK - 1)], (22, 38, 70))
        for k in range(1, 3):
            a, b = (x0 + k * 60, 620, BACK - 2), (x0 + k * 60, 900, BACK - 2)
            if cam.depth(a) > 30:
                line(d, [cam.pt(a), cam.pt(b)], (14, 16, 22, 255), 3)
    c = (-420, 1060, BACK - 2)          # the club's board: the KING changes at the end
    if cam.depth(c) > 30 and cam.pt(c)[1] > 380:      # (kept clear of the title)
        x, y = cam.pt(c)
        sc = cam.scale_at(c)
        rrect(d, (x - 260 * sc, y - 70 * sc, x + 260 * sc, y + 70 * sc), 6 * sc, (18, 30, 24, 255))
        king = "OBSESSION" if s >= LETGO + 0.4 else "DISCIPLINE"
        PW.spaced(d, x * K, (y - 52 * sc) * K, "PULL CLUB  -  NO RULES", font(SEMI, max(8, int(30 * sc * K))), (150, 190, 160, 255), 3)
        PW.spaced(d, x * K, (y + 2 * sc) * K, "KING: " + king, font(BOLD, max(8, int(40 * sc * K))),
                  ((255, 90, 70) if king == "OBSESSION" else (200, 230, 200)) + (255,), 3)
    q([(-2000, 0, -200), (-PIT, 0, -200), (-PIT, 0, BACK), (-2000, 0, BACK)], (34, 34, 40))                    # floor
    q([(PIT, 0, -200), (2000, 0, -200), (2000, 0, BACK), (PIT, 0, BACK)], (34, 34, 40))
    q([(-PIT, 0, -200), (PIT, 0, -200), (PIT, 0, BACK), (-PIT, 0, BACK)], (10, 10, 12))                        # the pit's mouth
    crowd(st, d, cam, s, BACK - 90)
    FRONT = -200.0                               # the floor's front edge: we see it cut away, like a stage
    q([(-2000, 0, FRONT), (-PIT, 0, FRONT), (-PIT, -900, FRONT), (-2000, -900, FRONT)], (16, 16, 19))
    q([(PIT, 0, FRONT), (2000, 0, FRONT), (2000, -900, FRONT), (PIT, -900, FRONT)], (16, 16, 19))
    # the pit: a narrow shaft going down, its walls lit at the edges, a row of steel spikes at the bottom
    q([(-PIT, 0, FRONT + 2), (PIT, 0, FRONT + 2), (PIT, -215, FRONT + 2), (-PIT, -215, FRONT + 2)], (5, 5, 7))
    for xe in (-PIT, PIT):
        a, b = (xe, 0, FRONT), (xe, -215, FRONT)
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b)], (96, 98, 110, 255), max(1.5, 4 * cam.scale_at(a)))
    a, b = (-PIT, -215, FRONT), (PIT, -215, FRONT)
    if cam.depth(a) > 30:
        line(d, [cam.pt(a), cam.pt(b)], (96, 98, 110, 255), max(1.5, 4 * cam.scale_at(a)))
    for k, xx in enumerate(np.arange(-PIT + 9, PIT - 4, 17.0)):
        hgt = 62 + 14 * ((k * 7) % 3)
        base0, base1, tip = (xx - 8, -215, FRONT - 1), (xx + 8, -215, FRONT - 1), (xx, -215 + hgt, FRONT - 1)
        if cam.depth(base0) > 30:
            pa, pb, pt_ = cam.pt(base0), cam.pt(base1), cam.pt(tip)
            poly(d, [pa, pt_, pb], (214, 216, 224, 255), (24, 24, 28, 255), 1.5)
            poly(d, [((pa[0] + pb[0]) / 2, pa[1]), pt_, pb], (150, 152, 164, 255))
    # the spike walls: a riveted steel panel, one tight column of spikes along its inner edge, seen side on
    for xw, sg in ((EDGE, -1), (LWALL, 1)):
        x_out = xw - sg * 70
        q([(min(xw, x_out), 0, FRONT), (max(xw, x_out), 0, FRONT), (max(xw, x_out), 560, FRONT), (min(xw, x_out), 560, FRONT)], (52, 54, 62))
        for y in range(40, 540, 120):     # rivets
            for xr in (xw - sg * 18, x_out + sg * 18):
                c_ = (xr, y, FRONT - 1)
                if cam.depth(c_) > 30:
                    x_, y_ = cam.pt(c_)
                    r_ = 3.5 * cam.scale_at(c_)
                    ell(d, x_, y_, r_, r_, (110, 112, 124, 255))
        for y in np.arange(20, 545, 24.0):
            b0, b1, tip = (xw, y - 9, FRONT - 2), (xw, y + 9, FRONT - 2), (xw + sg * 52, y, FRONT - 2)
            if cam.depth(b0) > 30:
                pa, pb, pt_ = cam.pt(b0), cam.pt(b1), cam.pt(tip)
                poly(d, [pa, pt_, pb], (214, 216, 224, 255), (24, 24, 28, 255), 1.5)
                poly(d, [((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2), pt_, pb], (150, 152, 164, 255))
    lamp = np.array([0.0, 640.0, 0.0])           # the lamp over the pit and its cone of light
    if cam.depth(lamp) > 30:
        lx, ly = cam.pt(lamp)
        top = cam.pt((0, 1400, 0))
        line(d, [top, (lx, ly)], (20, 20, 24, 255), 3)
        gx0, gy0 = cam.pt((-380, 0, -120))
        gx1, gy1 = cam.pt((380, 0, -120))
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).polygon([(lx * K, ly * K), (gx0 * K, gy0 * K), (gx1 * K, gy1 * K)], fill=(240, 240, 255, 30))
        st.alpha_composite(lay)
        glow_at(st, [(lx, ly)], 60, (230, 236, 255), 210, blur=0.6)
        ell(d, lx, ly, 18 * cam.scale_at(lamp), 8 * cam.scale_at(lamp), (255, 255, 250, 255))


_CROWD = None


def crowd(st, d, cam, s, z):
    """grey figures along the back wall; they laugh when someone goes down"""
    global _CROWD
    if _CROWD is None:
        rng = np.random.default_rng(8)
        _CROWD = [(x + rng.uniform(-20, 20), rng.uniform(0, 4), rng.uniform(0.85, 1.0)) for x in np.arange(-900, 950, 95)]
    nm = "079/79_70" if (M_FALL <= s < NEXT or LETGO + 0.2 <= s < CHEAT) else IDLE
    for x, ph, scl in _CROWD:
        p = pose3(nm, 1.0 + ((s * 0.8 + ph) % 3.0), (x, z), -math.pi / 2, S * scl)
        if min(cam.depth(v) for v in p.values()) < 60:
            continue
        sp = cam.pose(p)
        sc = S * scl * cam.scale_at(p["hip"])
        col = (70, 72, 82, 255)
        for a_, b_ in (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr")):
            line(d, [sp[a_], sp[b_]], col, max(1.5, 17 * sc))
        hx, hy = sp["head"]
        ell(d, hx, hy, 26 * sc, 26 * sc, col)


def spike_hit(st, d, cam, s):
    """they slam into the spike wall: a white impact, dust, dizzy stars - no blood"""
    u = s - SPLASH
    if not (0 <= u < 3.5):
        return
    at = np.array([EDGE - 30, 180.0, 0.0])
    if cam.depth(at) < 30:
        return
    x, y = cam.pt(at)
    sc = cam.scale_at(at)
    if u < 0.25:
        glow_at(st, [(x, y)], 160 * sc + 40, (255, 255, 255), int(230 * (1 - u / 0.25)), blur=0.5)
    rng = np.random.default_rng(4)
    if u < 1.0:
        for k in range(16):
            a = rng.uniform(0, 2 * math.pi)
            r = (40 + 260 * u) * sc
            ell(d, x + math.cos(a) * r, y + math.sin(a) * r * 0.6 + 200 * sc * u, 10 * sc, 8 * sc, (150, 150, 160, int(180 * (1 - u))))
    for who in ("DIS", "EGO"):       # dizzy stars over their heads
        p = (dis_pose if who == "DIS" else ego_pose)(s)
        if p is None or u < 0.8:
            continue
        hx, hy = cam.pt(p["head"])
        sc2 = cam.scale_at(p["head"])
        for k in range(3):
            a = s * 5 + k * 2.1
            sx, sy = hx + math.cos(a) * 40 * sc2, hy - 40 * sc2 + math.sin(a) * 12 * sc2
            poly(d, [(sx + math.cos(t) * (9 if i % 2 == 0 else 4) * sc2, sy + math.sin(t) * (9 if i % 2 == 0 else 4) * sc2)
                     for i, t in enumerate(np.linspace(0, 2 * math.pi, 11)[:-1])], (255, 220, 80, 255))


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
    figure(st, sp, sc * 1.35, light=(0.4, -0.9), body=body)      # thicker, stronger bodies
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
        return eye_cam((300, 230, -950), (420, 150, 0), 1100, 0.62)
    if s < LETGO_LINE - 0.1:         # EGO in the water: "...CHEATER."
        return eye_cam((EDGE - 420, 160, -560), (EDGE - 120, 60, 0), 1150, 0.6)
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
            PW.spaced(dd, W / 2, 238, "OBSESSION  ·  0 SCRATCHES", font(SEMI, 34), (255, 80, 70, 255), 4)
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
    draw_room(st, cam, s)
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
    splash(st, d, cam, np.array([0.0, 20.0, 0.0]), s, M_FALL + 0.1, 0.6, col=(150, 150, 160))      # dust from the pit
    spike_hit(st, d, cam, s)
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
        if who in heads and s < S_LINE1 - 0.5:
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
    burst(video_of(SPLASH), 0.6, 40, 2500, 1.0, 7)                # THUD into the wall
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
