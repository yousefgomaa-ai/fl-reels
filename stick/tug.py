#!/usr/bin/env python3
"""WHO OUTSMARTS DISCIPLINE? - an underground pull club: a dark room, a crowd along the back wall, a pit of spikes in
the middle and a wall of spikes behind each side (owner: the same place and the same punishment, our design, no blood).

DISCIPLINE (STREAK 99) drags MOTIVATION into the mud: 100. "NEXT." OBSESSION (black, glowing red) takes the rope.
EGO joins DISCIPLINE's side - 2 vs 1. "WHO SAID FAIR?" They drag OBSESSION to the edge: "STAY DOWN."
OBSESSION: "...OK." - and lets go. They fly backwards into the spike wall behind them.
"...CHEATER."  "LET GO."  OBSESSION · 0 SCRATCHES.  THEY PULLED HARDER. / OBSESSION THOUGHT FASTER.

Real capture: two-person pull 18_03 (swaying, leaned back further on every heave), knocked back 90_18, trip 104_13, walk 07_01,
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
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD = "InterDisplay-Bold.otf"
SEMI = "Inter-SemiBold.otf"

PULL, PU_MID, PU_AMP = "018/18_03", 2.15, 0.6     # two-person capture "A pulls B": upright, arms out
KOF, TRIP, WALK, IDLE, GETUP = "090/90_18", "104/104_13", "007/07_01", "079/79_73", "140/140_01"

SC = S * 1.6                 # the four are big: they fill the frame like the reference
SEP = 300.0                  # each puller stands this far from the rope's middle
PIT = 95.0                   # the pit: x in [-PIT, PIT]
DEEP = 300.0                 # the shaft's depth
EDGE = 760.0                 # the spike wall behind DISCIPLINE and EGO
LWALL = -760.0               # the spike wall behind the challenger
FRONT = -200.0               # the floor's front edge (cut away like a stage)

# ---------------------------------------------------------------- the story (story seconds)
YANK = 1.0                    # DISCIPLINE yanks: MOTIVATION flies over the pit
PIT_HIT = 1.6                 # ... and lands head first in it, legs up
NEXT = 2.05
MOT_GONE = NEXT + 0.3          # the pit swallows him (out of the later shots)
O_IN0, O_IN1 = 2.55, 3.3      # OBSESSION walks out of the dark
EYES = 3.3                    # punch in on his red eyes
E_IN0, E_IN1 = 3.75, 4.25     # EGO walks in behind DISCIPLINE
FAIR = 4.25                   # "WHO SAID FAIR?"
PULL0, STAY = 5.15, 5.55      # they drag him to the edge, "STAY DOWN."
OK = 6.6                      # "...OK."
LETGO = 7.45                  # he lets go
FLY = 0.34                    # they fly back this long
WALL = LETGO + FLY            # and slam into the spike wall
CHEAT, LETGO_LINE = 9.35, 10.4
S_LINE1, S_LINE2 = 11.5, 12.1
S_END = 13.8


def jerk(s, per=0.62):
    """the tug rhythm: a sharp heave, then a slow give"""
    ph = (s / per) % 1.0
    return ph / 0.14 if ph < 0.14 else (1 - ph) / 0.86


def rope_c(s):
    """where the middle of the rope is (x): it moves toward whoever is winning, in heaves"""
    ks = np.array([(0.0, 0.0), (YANK - 0.05, 60.0), (YANK + 0.4, 120.0), (O_IN1, 0.0), (PULL0, 0.0), (STAY, 60.0), (OK, 105.0),
                   (LETGO, 105.0)])
    c = float(np.interp(s, ks[:, 0], ks[:, 1]))
    if s < YANK - 0.05:
        c += 18 * jerk(s)
    elif PULL0 <= s < OK:
        c += 22 * jerk(s - PULL0)
    return c


def lean(p, ang, dirx):
    """tilt a pose about its feet: ang > 0 leans the top toward dirx (in x-y)"""
    fx = (p["fl"][0] + p["fr"][0]) / 2
    fy = min(p["fl"][1], p["fr"][1])
    ca, sa = math.cos(ang), math.sin(ang)
    out = {}
    for j, v in p.items():
        dx, dy = v[0] - fx, v[1] - fy
        out[j] = np.array([fx + dx * ca + dy * sa * dirx, fy + dy * ca - dx * sa * dirx, v[2]])
    return out


def shift(p, dx=0.0, dy=0.0):
    return {j: v + np.array([dx, dy, 0.0]) for j, v in p.items()}


def pull_pose(x, heading, s, phase=0.0, back=0.38, jk=0.0):
    """heading 0: on the right, pulling to the right. Real pull capture, swaying, leaning hard away from the rope;
    every heave leans a little further."""
    ct = PU_MID + PU_AMP * math.sin(s * 2.0 + phase * 6.28)
    p = P3(PULL, ct, (x, 0.0), heading + math.pi, SC)
    return floor_it(lean(p, back + 0.12 * jk, 1 if heading == 0.0 else -1), 4.0)


# ---------------------------------------------------------------- the four
def dis_pose(s):
    x = rope_c(s) + SEP
    if s < LETGO:
        if NEXT - 0.1 <= s < O_IN1 - 0.05:
            return P3(IDLE, 1.0 + s * 0.5, (x + 10, 0.0), math.pi, SC)       # stands, waits for the next one
        jk = jerk(s) if s < YANK else (jerk(s - PULL0) if PULL0 <= s < OK else 0.0)
        if YANK <= s < YANK + 0.35:          # the big heave
            jk = 2.2 * (1 - (s - YANK) / 0.35)
        return pull_pose(x, 0.0, s, 0.1, jk=jk)
    return fall_back(rope_c(LETGO) + SEP, s, 0.0, lie=True)


def ego_pose(s):
    c = rope_c(s)
    if s < E_IN0:
        return None
    x = c + SEP + 170
    if s < E_IN1:     # strides in from the right
        u = (s - E_IN0) / (E_IN1 - E_IN0)
        return P3(WALK, 0.3 + (u * 1.4 % 1.2), (lerp(EDGE - 60, x, u), -30.0), math.pi, SC)
    if s < LETGO:
        return pull_pose(x, 0.0, s, 0.55, jk=jerk(s - PULL0) if PULL0 <= s < OK else 0.0)
    return fall_back(rope_c(LETGO) + SEP + 170, s, 0.05, lie=False)


def fall_back(x0, s, lag, lie):
    """the rope goes slack: they fly backwards, feet off the floor, slam into the spike wall, and drop"""
    u = max(0.0, s - LETGO - lag)
    xw = EDGE - 70 - (90 if lie else 0)
    if u < FLY:                               # in the air
        k = u / FLY
        p = P3(KOF, lerp(0.7, 1.0, k), (lerp(x0, xw, k ** 0.85), 0.0), math.pi, SC)
        p = lean(p, 0.35 + 0.35 * k, 1)
        return shift(floor_it(p, 4.0), 0.0, 70 * math.sin(math.pi * min(1.0, k * 1.2)) + 40 * k)
    v = u - FLY
    pin = P3(KOF, 1.0, (xw, 0.0), math.pi, SC)
    pin = shift(floor_it(lean(pin, 0.05, 1), 4.0), 0.0, 40.0)
    over = max(q[0] for q in pin.values()) - (EDGE - 14)
    pin = shift(pin, -max(0.0, over))
    if v < 0.28:                              # pinned to the wall, a shiver
        return shift(pin, 5 * math.sin(v * 90) * (1 - v / 0.28))
    k = smooth(clamp((v - 0.28) / 0.55))
    if lie:                                   # slides down and lies flat on the floor
        end = floor_it(P3(KOF, 1.45, (xw - 120, 0.0), math.pi, SC), 4.0)
    else:                                     # stays up, dazed, leaning on the wall
        end = floor_it(lean(P3(IDLE, 1.0 + v * 0.4, (xw - 30, 0.0), math.pi, SC), 0.12, 1), 4.0)
        over = max(q[0] for q in end.values()) - (EDGE - 14)
        end = shift(end, -max(0.0, over))
    return b3(pin, end, k)


def obs_pose(s):
    x = rope_c(s) - SEP
    if s < O_IN0:
        return None
    if s < O_IN1:     # walks in from the dark
        u = (s - O_IN0) / (O_IN1 - O_IN0)
        return P3(WALK, 0.3 + (u * 1.8 % 1.2), (lerp(LWALL + 120, x, u), -30.0), 0.0, SC)
    if s < EYES + 0.9:
        return P3(IDLE, 1.2 + (s - O_IN1) * 0.4, (x, 0.0), 0.0, SC)
    if s < OK:
        jk = jerk(s - PULL0) if PULL0 <= s else 0.0
        return pull_pose(x, math.pi, s, 0.3, back=0.30 - 0.15 * jk)
    if s < LETGO + 0.1:        # stands up straight, looks at them
        k = smooth(prog(s, OK, OK + 0.5))
        return b3(pull_pose(x, math.pi, OK, 0.3, back=0.3), P3(IDLE, 1.2, (x, 0.0), 0.0, SC), k)
    return P3(IDLE, 1.2 + (s - LETGO) * 0.4, (x, 0.0), 0.0, SC)


def mot_path(s):
    """MOTIVATION's flight: yanked off his feet, over the lip, head first into the shaft. -> hip (x, y), tilt"""
    k = clamp((s - YANK) / (PIT_HIT - YANK))
    x0 = rope_c(YANK) - SEP
    p0, p1, p2 = np.array([x0, 190.0]), np.array([-80.0, 760.0]), np.array([0.0, -10.0])
    h = (1 - k) ** 2 * p0 + 2 * (1 - k) * k * p1 + k * k * p2
    return float(h[0]), float(h[1]), lerp(0.2, 3.05, smooth(k))


def mot_pose(s):
    """MOTIVATION, the 100th"""
    x = rope_c(s) - SEP
    if s < YANK:
        return pull_pose(x, math.pi, s, 0.75, back=0.32 - 0.2 * jerk(s))
    if s >= MOT_GONE:
        return None
    hx, hy, ang = mot_path(min(s, PIT_HIT))
    p = b3(P3(TRIP, lerp(0.62, 1.18, clamp((s - YANK) / 0.5)), (0.0, 0.0), 0.0, SC),
           P3(IDLE, 1.0, (0.0, 0.0), 0.0, SC), smooth(clamp((s - YANK - 0.1) / 0.3)))      # straightens into a dive
    p = lean(p, -ang, -1)                 # dives forward, toward the pit
    p = shift(p, hx - p["hip"][0], hy - p["hip"][1])
    if PIT_HIT <= s < PIT_HIT + 1.6:      # stuck: legs kick in the air
        k = s - PIT_HIT
        a = 16 * (1 - k / 1.6)
        p["fl"] = p["fl"] + np.array([a * math.sin(k * 22), 0.0, 0.0])
        p["fr"] = p["fr"] + np.array([-a * math.sin(k * 22 + 1), 0.0, 0.0])
    return p


def hands(p):
    return (p["hl"] + p["hr"]) / 2


# ---------------------------------------------------------------- the world
BACK = 620.0
WALL_H = 560.0


def draw_room(st, cam, s):
    """the pull club: concrete, high windows, one hanging lamp, the crowd along the back wall, the pit, the spike walls"""
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), fill=(10, 10, 14, 255))

    def q(pts, col):
        sp = clip_poly(pts, cam)
        if len(sp) >= 3:
            poly(d, sp, col + (255,))
    q([(-2400, 0, BACK), (2400, 0, BACK), (2400, 1600, BACK), (-2400, 1600, BACK)], (26, 27, 34))              # back wall
    for x0 in (-640, -90, 460):                                                                               # windows
        q([(x0, 460, BACK - 1), (x0 + 180, 460, BACK - 1), (x0 + 180, 700, BACK - 1), (x0, 700, BACK - 1)], (22, 38, 70))
        for k in range(1, 3):
            a, b = (x0 + k * 60, 460, BACK - 2), (x0 + k * 60, 700, BACK - 2)
            if cam.depth(a) > 30:
                line(d, [cam.pt(a), cam.pt(b)], (14, 16, 22, 255), 3)
    c = (-420, 860, BACK - 2)          # the club's board: the KING changes at the end
    if cam.depth(c) > 30 and cam.pt(c)[1] > 400:      # (kept clear of the title)
        x, y = cam.pt(c)
        sc = cam.scale_at(c)
        rrect(d, (x - 260 * sc, y - 70 * sc, x + 260 * sc, y + 70 * sc), 6 * sc, (18, 30, 24, 255))
        king = "OBSESSION" if s >= WALL + 0.4 else "DISCIPLINE"
        PW.spaced(d, x * K, (y - 52 * sc) * K, "PULL CLUB  -  NO RULES", font(SEMI, max(8, int(30 * sc * K))), (150, 190, 160, 255), 3)
        PW.spaced(d, x * K, (y + 2 * sc) * K, "KING: " + king, font(BOLD, max(8, int(40 * sc * K))),
                  ((255, 90, 70) if king == "OBSESSION" else (200, 230, 200)) + (255,), 3)
    q([(-2400, 0, FRONT), (-PIT, 0, FRONT), (-PIT, 0, BACK), (-2400, 0, BACK)], (34, 34, 40))                  # floor
    q([(PIT, 0, FRONT), (2400, 0, FRONT), (2400, 0, BACK), (PIT, 0, BACK)], (34, 34, 40))
    q([(-PIT, 0, FRONT), (PIT, 0, FRONT), (PIT, 0, BACK), (-PIT, 0, BACK)], (10, 10, 12))                      # the pit's mouth
    crowd(st, d, cam, s, BACK - 90)
    q([(-2400, 0, FRONT), (-PIT, 0, FRONT), (-PIT, -1200, FRONT), (-2400, -1200, FRONT)], (16, 16, 19))
    q([(PIT, 0, FRONT), (2400, 0, FRONT), (2400, -1200, FRONT), (PIT, -1200, FRONT)], (16, 16, 19))
    q([(-PIT, 0, FRONT + 2), (PIT, 0, FRONT + 2), (PIT, -DEEP, FRONT + 2), (-PIT, -DEEP, FRONT + 2)], (5, 5, 7))   # the shaft
    q([(-PIT, -DEEP, FRONT), (PIT, -DEEP, FRONT), (PIT, -1200, FRONT), (-PIT, -1200, FRONT)], (16, 16, 19))
    for a, b in (((-PIT, 0, FRONT), (-PIT, -DEEP, FRONT)), ((PIT, 0, FRONT), (PIT, -DEEP, FRONT)), ((-PIT, -DEEP, FRONT), (PIT, -DEEP, FRONT))):
        if cam.depth(a) > 30:
            line(d, [cam.pt(a), cam.pt(b)], (96, 98, 110, 255), max(1.5, 4 * cam.scale_at(a)))
    # the spike walls: a riveted steel panel, one tight column of spikes along its inner edge, seen side on
    for xw, sg in ((EDGE, -1), (LWALL, 1)):
        x_out = xw - sg * 80
        q([(min(xw, x_out), 0, FRONT), (max(xw, x_out), 0, FRONT), (max(xw, x_out), WALL_H, FRONT), (min(xw, x_out), WALL_H, FRONT)], (52, 54, 62))
        for y in range(40, int(WALL_H) - 20, 120):     # rivets
            for xr in (xw - sg * 20, x_out + sg * 20):
                c_ = (xr, y, FRONT - 1)
                if cam.depth(c_) > 30:
                    x_, y_ = cam.pt(c_)
                    r_ = 4 * cam.scale_at(c_)
                    ell(d, x_, y_, r_, r_, (110, 112, 124, 255))
        for y in np.arange(20, WALL_H - 15, 26.0):
            b0, b1, tip = (xw, y - 10, FRONT - 2), (xw, y + 10, FRONT - 2), (xw + sg * 58, y, FRONT - 2)
            if cam.depth(b0) > 30:
                pa, pb, pt_ = cam.pt(b0), cam.pt(b1), cam.pt(tip)
                poly(d, [pa, pt_, pb], (214, 216, 224, 255), (24, 24, 28, 255), 1.5)
                poly(d, [((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2), pt_, pb], (150, 152, 164, 255))
    lamp = np.array([0.0, 720.0, 0.0])           # the lamp over the pit and its cone of light
    if cam.depth(lamp) > 30:
        lx, ly = cam.pt(lamp)
        top = cam.pt((0, 1600, 0))
        line(d, [top, (lx, ly)], (20, 20, 24, 255), 3)
        gx0, gy0 = cam.pt((-460, 0, -120))
        gx1, gy1 = cam.pt((460, 0, -120))
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).polygon([(lx * K, ly * K), (gx0 * K, gy0 * K), (gx1 * K, gy1 * K)], fill=(240, 240, 255, 30))
        st.alpha_composite(lay)
        glow_at(st, [(lx, ly)], 60 * cam.scale_at(lamp) + 20, (230, 236, 255), 210, blur=0.6)
        ell(d, lx, ly, 18 * cam.scale_at(lamp), 8 * cam.scale_at(lamp), (255, 255, 250, 255))


def pit_spikes(d, cam):
    """the row of spikes at the bottom of the shaft - drawn over whoever falls in"""
    for k, xx in enumerate(np.arange(-PIT + 9, PIT - 4, 17.0)):
        hgt = 70 + 16 * ((k * 7) % 3)
        base0, base1, tip = (xx - 8, -DEEP, FRONT - 1), (xx + 8, -DEEP, FRONT - 1), (xx, -DEEP + hgt, FRONT - 1)
        if cam.depth(base0) > 30:
            pa, pb, pt_ = cam.pt(base0), cam.pt(base1), cam.pt(tip)
            poly(d, [pa, pt_, pb], (214, 216, 224, 255), (24, 24, 28, 255), 1.5)
            poly(d, [((pa[0] + pb[0]) / 2, pa[1]), pt_, pb], (150, 152, 164, 255))


_CROWD = None


def crowd(st, d, cam, s, z):
    """grey figures along the back wall; they laugh when someone goes down"""
    global _CROWD
    if _CROWD is None:
        rng = np.random.default_rng(8)
        _CROWD = [(x + rng.uniform(-20, 20), rng.uniform(0, 4), rng.uniform(0.85, 1.0)) for x in np.arange(-1300, 1350, 110)]
    nm = "079/79_70" if (PIT_HIT <= s < O_IN0 or WALL <= s < CHEAT + 0.6) else IDLE
    for x, ph, scl in _CROWD:
        p = pose3(nm, 1.0 + ((s * 0.8 + ph) % 3.0), (x, z), -math.pi / 2, S * 1.3 * scl)
        if min(cam.depth(v) for v in p.values()) < 60:
            continue
        sp = cam.pose(p)
        sc = S * 1.3 * scl * cam.scale_at(p["hip"])
        col = (64, 66, 76, 255)
        for a_, b_ in (("neck", "hip"), ("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr")):
            line(d, [sp[a_], sp[b_]], col, max(1.5, 17 * sc))
        hx, hy = sp["head"]
        ell(d, hx, hy, 26 * sc, 26 * sc, col)


def stars(d, x, y, sc, s):
    for k in range(3):
        a = s * 6 + k * 2.1
        sx, sy = x + math.cos(a) * 60 * sc, y - 50 * sc + math.sin(a) * 16 * sc
        poly(d, [(sx + math.cos(t) * (13 if i % 2 == 0 else 6) * sc, sy + math.sin(t) * (13 if i % 2 == 0 else 6) * sc)
                 for i, t in enumerate(np.linspace(0, 2 * math.pi, 11)[:-1])], (255, 220, 80, 255))


def impact(st, d, x, y, sc, u, seed):
    """a white flash ring and flying dust - no blood"""
    if u < 0.22:
        glow_at(st, [(x, y)], 170 * sc + 50, (255, 255, 255), int(240 * (1 - u / 0.22)), blur=0.5)
    if u < 0.4:
        r = (40 + 700 * u) * sc
        ell(d, x, y, r, r * 0.8, None, (255, 255, 255, int(230 * (1 - u / 0.4))), max(2, 10 * sc * (1 - u / 0.4)))
    rng = np.random.default_rng(seed)
    if u < 0.9:
        for k in range(22):
            a = rng.uniform(0, 2 * math.pi)
            v = rng.uniform(250, 650) * sc
            px, py = x + math.cos(a) * v * u, y + math.sin(a) * v * u * 0.7 + 500 * sc * u * u
            r = rng.uniform(5, 11) * sc
            ell(d, px, py, r, r, (190, 190, 200, int(220 * (1 - u / 0.9))))


def speed_lines(d, box, s, dirx, seed):
    """streaks behind someone moving fast"""
    x0, y0, x1, y1 = box
    rng = np.random.default_rng(seed + int(s * 60))
    for k in range(16):
        y = rng.uniform(y0, y1)
        ln = rng.uniform(120, 360)
        xs = (x0 if dirx > 0 else x1) - dirx * rng.uniform(0, 80)
        line(d, [(xs, y), (xs - dirx * ln, y)], (255, 255, 255, int(rng.uniform(90, 200))), rng.uniform(2, 5))


# ---------------------------------------------------------------- drawing people and the rope
LOOK = {"DIS": ((255, 255, 255), "DISCIPLINE", (255, 255, 255)), "EGO": ((178, 180, 192), "EGO", (230, 232, 240)),
        "OBS": ((22, 18, 22), "OBSESSION", (255, 80, 70)), "MOT": ((250, 190, 90), "MOTIVATION", (255, 210, 130))}


def big_face(st, sp, expr, f, s, sc):
    """money_chars.face is drawn for a normal head; draw it on a patch and scale it up to this head"""
    g = sc / S
    if g < 1.15:
        face(ImageDraw.Draw(st), sp, expr, f, s)
        return
    R = 80
    pat = Image.new("RGBA", (2 * R * K, 2 * R * K), (0, 0, 0, 0))
    hx, hy = sp["head"]
    nx, ny = sp["neck"]
    face(ImageDraw.Draw(pat), {"head": (R, R), "neck": (R + (nx - hx) / g, R + (ny - hy) / g)}, expr, f, s)
    n = int(2 * R * K * g)
    pat = pat.resize((n, n), Image.LANCZOS)
    st.alpha_composite(pat, (int(hx * K - n / 2), int(hy * K - n / 2)))


def draw_person(st, cam, who, p, s):
    sp = cam.pose(p)
    sc = SC * cam.scale_at(p["hip"])
    body, _, _ = LOOK[who]
    if who == "OBS":
        heat = 0.6 + 0.5 * smooth(prog(s, PULL0, STAY)) + 0.6 * max(0.0, 1 - abs(s - OK) / 0.7) + 0.5 * max(0.0, 1 - abs(s - EYES - 0.2) / 0.5)
        glow_at(st, [sp["hip"], sp["neck"], sp["head"], sp["fl"], sp["fr"], sp["hl"], sp["hr"]], 40 * sc, (255, 40, 30), int(min(255, 150 * heat)), blur=0.6)
    figure(st, sp, sc * 1.12, light=(0.4, -0.9), body=body)
    d = ImageDraw.Draw(st)
    f = 1 if sp["head"][0] >= sp["neck"][0] - 2 else -1
    g = sc / S
    if who == "OBS":         # two red eyes, no face
        hx, hy = sp["head"]
        for dx in (-9, 9):
            ell(d, hx + (dx + 6 * f) * g, hy - 2 * g, 5.5 * g, 3.5 * g, (255, 70, 60, 255))
        glow_at(st, [(hx + 6 * f * g, hy - 2 * g)], 16 * g, (255, 40, 30), 160, blur=0.5)
    else:
        if who == "DIS":
            expr = "determined" if s < LETGO else ("shocked" if s < WALL + 0.3 else "tired")
        elif who == "EGO":
            expr = "smug" if s < LETGO else ("shocked" if s < WALL + 0.3 else "sad")
        else:
            expr = "nervous" if s < YANK else "shocked"
        big_face(st, sp, expr, f, s, sc)
    if who == "EGO":
        hx, hy = sp["head"]
        nx, ny = sp["neck"]
        an = math.atan2(hy - ny, hx - nx)
        r = 31 * sc * 1.12
        cx, cy = hx + math.cos(an) * r * 0.45, hy + math.sin(an) * r * 0.45
        px, py = -math.sin(an), math.cos(an)
        line(d, [(cx - px * r * 0.95, cy - py * r * 0.95), (cx + px * r * 0.95, cy + py * r * 0.95)], (240, 196, 60, 255), max(2, 9 * sc))
    return sp, sc


def rope_points(s):
    """the rope runs hand to hand; slack once one side lets go"""
    left = None
    if s < YANK + 0.22:
        left = hands(mot_pose(s))
    elif O_IN1 + 0.6 <= s < LETGO:
        left = hands(obs_pose(s))
    right = []
    if s < LETGO + 0.12:
        right.append(hands(dis_pose(s)))
    e = ego_pose(s)
    if e is not None and E_IN1 <= s < LETGO + 0.15:
        right.append(hands(e))
    if not right:
        return [], 0.0
    if left is None:      # slack: from their hands down to the floor, lying toward the pit
        a = right[0]
        slack = clamp((s - LETGO) / 0.3) if s >= LETGO else 1.0
        end = np.array([lerp(a[0] - 300, PIT + 10, slack), 5.0, a[2]])
        return [a, np.array([a[0] - 120, lerp(a[1], 5.0, slack), a[2]]), end], 1.0
    return [left] + right, 0.25


def draw_rope(d, cam, s):
    pts, sag = rope_points(s)
    if len(pts) < 2:
        return
    seg = []
    for a, b in zip(pts[:-1], pts[1:]):
        for k in np.linspace(0, 1, 12):
            q = a + (b - a) * k
            q[1] -= 30 * math.sin(math.pi * k) * sag
            seg.append(q)
    sp = [cam.pt(q) for q in seg if cam.depth(q) > 30]
    if len(sp) > 1:
        sc = cam.scale_at(seg[len(seg) // 2])
        line(d, sp, (60, 40, 20, 255), max(2, 13 * sc))
        line(d, sp, (196, 160, 96, 255), max(1.5, 9 * sc))
    mid = np.array([rope_c(s), (pts[0][1] + pts[1][1]) / 2 - 8, pts[0][2]])          # the red flag
    if sag < 0.5 and cam.depth(mid) > 30:
        x, y = cam.pt(mid)
        sc = cam.scale_at(mid)
        poly(d, [(x, y), (x + 6 * sc, y + 60 * sc), (x - 6 * sc, y + 60 * sc)], (220, 40, 40, 255))


# ---------------------------------------------------------------- cameras
def ec(tx, ty, dist, f=1100, cy=0.52, yaw=0.0, up=40.0):
    return eye_cam((tx + math.sin(yaw) * dist, ty + up, -math.cos(yaw) * dist), (tx, ty, 0), f, cy)


def camera(s):
    c = rope_c(s)
    if s < YANK:                     # two-shot, pushing in
        return ec(c * 0.5, 190, lerp(1080, 980, s / YANK))
    if s < PIT_HIT - 0.12:           # follow MOTIVATION through the air
        fx, fy, _ = mot_path(s)
        k = smooth(prog(s, YANK, PIT_HIT - 0.12))
        return ec(lerp(c * 0.5, 0.0, k), lerp(190, 200, k), lerp(980, 820, k))
    if s < NEXT:                     # the pit: legs up, the crowd laughs
        return ec(0.0, lerp(10, 0, prog(s, PIT_HIT - 0.12, NEXT)), lerp(760, 700, prog(s, PIT_HIT, NEXT)), cy=0.5)
    if s < O_IN0:                    # "NEXT."
        x = dis_pose(s)["hip"][0]
        return ec(x - 60, 240, lerp(560, 520, prog(s, NEXT, O_IN0)), yaw=-0.12)
    if s < EYES:                     # OBSESSION walks out of the dark
        x = obs_pose(s)["hip"][0]
        return ec(x + 120, 210, 680, yaw=0.1)
    if s < E_IN0:                    # punch in on his eyes
        x = obs_pose(s)["head"][0]
        k = smooth(prog(s, EYES, EYES + 0.18))
        return ec(x + 10, lerp(260, 360, k), lerp(680, 260, k), cy=0.5)
    if s < PULL0:                    # EGO joins: 2 vs 1
        x = rope_c(s) + SEP + 80
        return ec(x, 210, lerp(700, 640, prog(s, E_IN0, PULL0)), yaw=-0.1)
    if s < STAY:                     # the pull: all three and the pit
        return ec(c + 90, 170, lerp(1450, 1350, prog(s, PULL0, STAY)), cy=0.55)
    if s < OK - 0.1:                 # "STAY DOWN."
        return ec(c + SEP + 90, 210, lerp(760, 700, prog(s, STAY, OK)), yaw=-0.12)
    if s < LETGO:                    # close on OBSESSION: "...OK."
        p = obs_pose(s)["head"]
        return ec(p[0] + 40, p[1] - 30, lerp(400, 330, prog(s, OK, LETGO)), yaw=0.15)
    if s < WALL + 0.9:               # they fly back into the wall
        k = smooth(prog(s, LETGO, WALL))
        return ec(lerp(rope_c(LETGO) + SEP + 100, EDGE - 220, k), 200, 760)
    if s < LETGO_LINE - 0.05:        # by the wall: "...CHEATER."
        return ec(EDGE - 230, 150, lerp(620, 570, prog(s, WALL + 0.9, LETGO_LINE)), yaw=-0.1)
    if s < S_LINE1 - 0.4:            # OBSESSION: "LET GO."
        p = obs_pose(s)["head"]
        return ec(p[0] + 30, p[1] - 40, lerp(380, 340, prog(s, LETGO_LINE, S_LINE1)), yaw=0.12)
    return ec(30, 150, lerp(1700, 1580, prog(s, S_LINE1, S_END)), cy=0.6)


def shake(s):
    a = 0.0
    for t0, amp in ((PIT_HIT, 22.0), (WALL, 34.0)):
        if s >= t0:
            a += amp * math.exp(-(s - t0) * 6.0)
    return a


# ---------------------------------------------------------------- time
def rate(s):
    r = 1.0
    if YANK + 0.05 <= s < PIT_HIT - 0.05:
        r = 0.5
    if LETGO - 0.03 <= s < WALL + 0.12:
        r = 0.42
    if EYES <= s < EYES + 0.35:
        r = 0.7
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
def bubble(dd, x, y, txt, size=48, red=False, pop=1.0):
    size = int(size * pop)
    f = font(BOLD, size)
    w = sum(f.getlength(c) for c in txt) + 4 * len(txt) + 40
    x = clamp(x, w / 2 + 24, W - w / 2 - 24)
    y = clamp(y, 400, H - 200)
    fill = (20, 10, 12, 235) if red else (250, 250, 252, 240)
    tc = (255, 70, 60) if red else (20, 20, 26)
    dd.rounded_rectangle((x - w / 2, y - size * 0.75, x + w / 2, y + size * 0.85), 16, fill=fill, outline=(255, 70, 60, 255) if red else None, width=4)
    PW.spaced(dd, x, y - size * 0.55, txt, f, tc + (255,), 3)


SAYS = [("DIS", NEXT, NEXT + 0.5, "NEXT."), ("EGO", FAIR, FAIR + 0.9, "WHO SAID FAIR?"), ("DIS", STAY, STAY + 1.0, "STAY DOWN."),
        ("OBS", OK, LETGO, "...OK."), ("EGO", CHEAT, CHEAT + 1.0, "...CHEATER."), ("OBS", LETGO_LINE, LETGO_LINE + 1.0, "LET GO.")]


def hud(im, s, heads):
    dd = ImageDraw.Draw(im)
    if s < S_LINE1 - 0.5:
        text(im, W / 2, 80, "WHO OUTSMARTS", 66, col=(240, 240, 246), a=1.0)
        text(im, W / 2, 152, "DISCIPLINE?", 66, col=(255, 196, 60), a=1.0)
        if s < O_IN1:
            n = 99 if s < PIT_HIT else 100
            pop = 1 + 0.35 * max(0.0, 1 - (s - PIT_HIT) / 0.3) if s >= PIT_HIT else 1.0
            PW.spaced(dd, W / 2, 238, f"DISCIPLINE  ·  STREAK {n}", font(SEMI, int(32 * pop)), ((255, 220, 120) if pop > 1.01 else (230, 232, 240)) + (255,), 4)
        elif s < WALL + 0.3:
            PW.spaced(dd, W / 2, 238, "DISCIPLINE + EGO  vs  OBSESSION", font(SEMI, 32), (230, 232, 240, 255), 4)
        else:
            PW.spaced(dd, W / 2, 238, "OBSESSION  ·  0 SCRATCHES", font(SEMI, 36), (255, 80, 70, 255), 4)
    if E_IN1 <= s < PULL0 + 1.2:
        pop = 1 + 0.4 * max(0.0, 1 - (s - E_IN1) / 0.25)
        PW.spaced(dd, W / 2, 300, "2  vs  1", font(BOLD, int(56 * pop)), (255, 120, 100, 255), 4)
    for who, t0, t1, txt in SAYS:
        if t0 <= s < t1 and who in heads and 0 <= heads[who][0] <= W and 0 <= heads[who][1] <= H:     # only who is in shot
            x, y = heads[who]
            pop = 1 + 0.3 * max(0.0, 1 - (s - t0) / 0.12)
            bubble(dd, x, y - 190, txt, red=(who == "OBS"), pop=pop)
    if PIT_HIT - 0.25 <= s < NEXT:                       # the scream, then the crowd
        if s < PIT_HIT + 0.15:
            text(im, W / 2 + 60, 760, "AAAAA!", int(96 * (1 + 0.15 * math.sin(s * 60))), col=(255, 255, 255), serif=False)
    for t0, t1, word in ((PIT_HIT + 0.1, NEXT + 0.35, "HAHA"), (WALL + 0.15, CHEAT + 0.5, "OOOH")):
        if t0 <= s < t1:
            rng = np.random.default_rng(3)
            for k in range(5):
                x, y = rng.uniform(110, 400), 470 + k * 52
                a = clamp((s - t0 - k * 0.08) / 0.15) * clamp((t1 - s) / 0.3)
                if a > 0:
                    PW.spaced(dd, x, y + 6 * math.sin(s * 14 + k), word, font(BOLD, 40), (170, 172, 184, int(230 * a)), 3)
    for j, (ln, col, t0) in enumerate((("THEY PULLED HARDER.", (240, 240, 246), S_LINE1), ("OBSESSION THOUGHT FASTER.", (255, 90, 70), S_LINE2))):
        al = smooth(prog(s, t0, t0 + 0.3))
        if al > 0:
            text(im, W / 2, 300 + j * 96, ln, 56, col=col, a=al)


# ---------------------------------------------------------------- frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.35 + 0.75 * np.exp(-(((_xx - W / 2) / (W * 0.65)) ** 2 + ((_yy - H * 0.55) / (H * 0.55)) ** 2)))[..., None]
EDGEV = np.clip(1 - np.exp(-(((_xx - W / 2) / (W * 0.45)) ** 2 + ((_yy - H / 2) / (H * 0.42)) ** 2)), 0, 1)[..., None]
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
        if p is not None and min(cam.depth(v) for v in p.values()) > 60:
            items.append((cam.depth(p["hip"]), who, p))
    items.sort(key=lambda q: -q[0])
    heads = {}
    draw_rope(d, cam, s)
    for dep, who, p in items:
        if who in ("DIS", "EGO") and LETGO <= s < WALL + 0.05:          # flying back
            sp = cam.pose(p)
            xs, ys = [v[0] for v in sp.values()], [v[1] for v in sp.values()]
            speed_lines(d, (min(xs), min(ys), max(xs), max(ys)), s, 1, 7 if who == "DIS" else 9)
        if who == "MOT" and YANK + 0.05 <= s < PIT_HIT:
            sp = cam.pose(p)
            xs, ys = [v[0] for v in sp.values()], [v[1] for v in sp.values()]
            speed_lines(d, (min(xs), min(ys), max(xs), max(ys)), s, 1, 5)
        sp, sc = draw_person(st, cam, who, p, s)
        heads[who] = sp["head"]
    pit_spikes(d, cam)
    if PIT_HIT <= s < MOT_GONE:      # MOTIVATION: dust and stars at the bottom of the shaft
        at = np.array([0.0, -DEEP + 80, 0.0])
        if cam.depth(at) > 30:
            x, y = cam.pt(at)
            impact(st, d, x, y, cam.scale_at(at), s - PIT_HIT, 4)
            stars(d, x, y + 10 * cam.scale_at(at), cam.scale_at(at) * 1.6, s)
    if s >= WALL:                    # the spike wall
        at = np.array([EDGE - 40, 260.0, 0.0])
        if cam.depth(at) > 30:
            x, y = cam.pt(at)
            impact(st, d, x, y, cam.scale_at(at) * 1.3, s - WALL, 6)
        if s >= WALL + 0.6:
            for who in ("DIS", "EGO"):
                if who in heads:
                    hx, hy = heads[who]
                    stars(d, hx, hy, SC * cam.scale_at(np.array([EDGE, 100.0, 0.0])) / S, s)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    red = 0.0
    if OK - 0.1 <= s < LETGO + 0.3:          # the room goes red around him
        red = smooth(prog(s, OK - 0.1, OK + 0.3)) * (1 - smooth(prog(s, LETGO, LETGO + 0.3)))
    if EYES <= s < E_IN0:
        red = max(red, 0.8 * (1 - smooth(prog(s, E_IN0 - 0.15, E_IN0))))
    if red > 0:
        a = a * (1 - 0.3 * red * EDGEV) + np.array([150, 0, 0], np.float32) * 0.45 * red * EDGEV
    if s >= S_LINE1 - 0.4:
        k = smooth(prog(s, S_LINE1 - 0.4, S_LINE1 + 0.2))
        a = a * (1 - k * 0.6 * (1 - TOPDARK))
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.45, thr=175)
    im = Image.fromarray(a).convert("RGBA")
    sh = shake(s)
    if sh > 0.5:
        rng = np.random.default_rng(int(s * 240))
        dx, dy = rng.uniform(-sh, sh), rng.uniform(-sh, sh)
        z = 1 + 2.2 * sh / W
        im = im.transform(im.size, Image.AFFINE, (1 / z, 0, (W - W / z) / 2 - dx, 0, 1 / z, (H - H / z) / 2 - dy), Image.BILINEAR)
    dd = ImageDraw.Draw(im)
    for dep, who, p in items:
        if who in heads and s < S_LINE1 - 0.5:
            hx, hy = heads[who]
            if not (who == "MOT" and s >= YANK + 0.3):
                _, lab, lc = LOOK[who]
                PW.spaced(dd, hx, hy - 105, lab, font(SEMI, 34), lc + (240,), 3)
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
    put(out, track(MUSIC, max(0.0, HIT - video_of(LETGO)), DUR), 0.0, 0.85, fin=0.05, fout=1.0)
    tt = np.arange(n) / SR
    room = noise(DUR, 4, lo=80, hi=900)[:n]
    out += (np.pad(room, (0, n - len(room))) * 0.03)[:, None]

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.8), at, g, 0.0)
    for k in range(int(YANK / 0.62) + 1):                           # the heaves
        burst(video_of(k * 0.62), 0.12, 200, 1200, 0.25, 20 + k)
    burst(video_of(YANK), 0.5, 300, 3000, 0.6, 5)                   # WHOOSH over the pit
    burst(video_of(PIT_HIT), 0.5, 40, 2500, 1.0, 8)                 # CRASH
    mix_in(out, tone(55, 0.6, (1, 2), a=0.002, d=0.5), video_of(PIT_HIT), 0.6, 0.0)
    mix_in(out, tone(60, 0.5, (1, 2), a=0.002, d=0.4), video_of(EYES), 0.5, 0.0)       # the eyes: a low hit
    burst(video_of(LETGO), 0.15, 800, 5000, 0.55, 6)                # the rope snaps slack
    burst(video_of(LETGO + 0.03), 0.4, 300, 3000, 0.5, 9)           # WHOOSH backwards
    burst(video_of(WALL), 0.7, 40, 2500, 1.0, 7)                    # SLAM into the wall
    mix_in(out, tone(45, 0.9, (1, 2), a=0.002, d=0.8), video_of(WALL), 0.75, 0.0)
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "tug"), exist_ok=True)
    if "--stills" in sys.argv:
        ss = [0.3, YANK + 0.15, YANK + 0.4, PIT_HIT + 0.15, NEXT + 0.2, O_IN0 + 0.4, EYES + 0.3, FAIR + 0.4, STAY + 0.4,
              OK + 0.4, LETGO + 0.15, WALL + 0.1, WALL + 0.9, CHEAT + 0.4, LETGO_LINE + 0.4, S_END - 0.3]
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
