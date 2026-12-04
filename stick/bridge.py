#!/usr/bin/env python3
"""SHE TOOK THE EASY RIDE / SHE STAYED TO BUILD. Split screen, two couples on the same unfinished bridge over a chasm
at night. A rich man's car (EASY LIFE): "COME WITH ME. I'LL MAKE YOU MY QUEEN." Top: she leaves with him, he builds
alone, slowly. Bottom: "NO. I'M BUILDING WITH HIM." - they build together, reach the other side first; the house
lights up. Top: he gets there alone; she comes back on foot, alone. THEY BUILT IT PLANK BY PLANK.
Motion: laying a plank = CMU 69_70 (squat, set down, rise); walking 07_01 with the carrying arms of 69_69;
standing 79_73; sad 79_71; joy 79_69.

    python3 stick/bridge.py --stills [t ...]   -> stick/bridge/stills.png
    python3 stick/bridge.py stick/plank-by-plank.mp4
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
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa

FPS, SR = 30, 44100
LAY, CARRY, WALK, IDLE, SAD, JOY = "069/69_70", "069/69_69", "007/07_01", "079/79_73", "079/79_71", "079/79_69"
PANEL = 952
FLOOR = 640                       # bridge deck level inside a panel (screen y)
NP, PWD = 40, 35                  # planks, plank width (world px)
GAP = NP * PWD                    # the chasm
DUR = 27.0
NF = int(round(DUR * FPS))
T_CAR_IN, T_ASK, T_ANS, T_CAR_OUT, T_MONT = 3.6, 4.6, 6.3, 8.0, 9.0
T_DONE = {"B": 17.0, "T": 23.0}
T_WIDE = 24.4
HANG = "001/01_09"
T_FALL = 12.6                       # top: alone, with a heavy stack on his shoulder, he slips off the unfinished end
FALL = (T_FALL, T_FALL + 0.5, T_FALL + 4.6, T_FALL + 6.0)     # slip, hang (one hand, the stack pushed up), climb, back to work
T_RAIN = (T_FALL + 0.3, T_FALL + 6.6)
PAUSE = FALL[3] - FALL[0]
MAN, HER, RICH = (196, 150, 96), (214, 44, 60), (28, 28, 34)
SKY = {"T": ((26, 8, 12), (8, 6, 10), (220, 50, 50)), "B": ((30, 22, 8), (10, 8, 6), (255, 200, 110))}


def planks(p, t):
    if t < T_MONT:
        return lerp(2, 8, t / T_MONT)
    if p == "T":            # no planks while he is hanging there
        te = t - clamp(t - FALL[0], 0, PAUSE)
        return min(NP, lerp(8, NP, clamp((te - T_MONT) / (T_DONE[p] - PAUSE - T_MONT))))
    return min(NP, lerp(8, NP, clamp((t - T_MONT) / (T_DONE[p] - T_MONT))))


def end_x(p, t):
    return planks(p, t) * PWD


# ---------------------------------------------------------------- poses (2D side view, our mocap helpers)
def cam(p, t):
    if t >= T_WIDE:
        k = smooth(clamp((t - T_WIDE) / 1.2))
        return lerp(min(GAP + 120, max(150, end_x(p, T_WIDE) - 120)), GAP / 2 + 280, k), lerp(0.95, 0.42, k)
    cx = max(150, end_x(p, t) - 120)
    if t < T_MONT + 0.8:      # the car scene: frame the left cliff too
        cx = lerp(-130, cx, smooth(clamp((t - T_CAR_OUT - 0.4) / 1.4)))
    if p == "B" and t > T_DONE["B"]:
        cx = lerp(cx, GAP + 120, smooth(clamp((t - T_DONE["B"]) / 2.0)))
    if p == "T" and t > T_DONE["T"]:
        cx = lerp(cx, GAP + 120, smooth(clamp((t - T_DONE["T"]) / 1.6)))
    return cx, 0.95


def Xf(c):
    cx, z = c
    return lambda x: W / 2 + (x - cx) * z


def lay_pose(x, ph, sc, f=1):
    return clip(LAY).pts(lerp(2.3, 4.1, ph), x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)


_ARMS = None


def carry_pose(x, u, sc, f=1, speed=1.0):
    """walking legs with the carrying arms of 69_69 (object held in front)"""
    global _ARMS
    legs = clip(WALK).pts(0.3 + (u * 1.1 * speed) % 1.2, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)
    arms = clip(CARRY).pts(5.0, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=1)
    p = dict(legs)
    for j in ("el", "hl", "er", "hr"):
        dx = arms[j][0] - arms["neck"][0]
        dy = arms[j][1] - arms["neck"][1]
        p[j] = (legs["neck"][0] + f * dx, legs["neck"][1] + dy)
    return p


def fall_pose(t, X, xe, z, sc):
    """slips off the end, catches the deck edge, hangs there in the rain (CMU 01_09), climbs back up and kneels to work"""
    from track import TRIP
    edge = (X(xe), FLOOR)
    if t < FALL[1]:
        u = (t - FALL[0]) / (FALL[1] - FALL[0])
        p = clip(TRIP).pts(lerp(0.62, 1.05, u), x0=0, floor=FLOOR, scale=sc, x_lock=X(xe - 30 + 40 * u))
        return {j: (x, y + 120 * z * u * u) for j, (x, y) in p.items()}
    if t < FALL[2]:
        ct = 9.7 + ((t - FALL[1]) * 0.6) % 1.8
        hp = clip(HANG).pts(ct, x0=0, floor=FLOOR, scale=sc, x_lock=0)
        shake = 3 * z * math.sin(t * 31)
    else:
        u = (t - FALL[2]) / (FALL[3] - FALL[2])
        hp = clip(HANG).pts(lerp(8.4, 7.4, min(1, u * 1.5)), x0=0, floor=FLOOR, scale=sc, x_lock=0)
        shake = 0
    hx = (hp["hl"][0] + hp["hr"][0]) / 2
    hy = min(hp["hl"][1], hp["hr"][1])
    dx, dy = edge[0] - hx + shake, edge[1] - hy
    out = {j: (x + dx, y + dy) for j, (x, y) in hp.items()}
    if t < FALL[2]:
        for s_ in ("hl", "hr"):
            out[s_] = (edge[0] + (-6 if s_ == "hl" else 6) * z, edge[1] + 4 * z)
        return out
    # climbing: the body rises over the edge, then he kneels on the deck (the laying crouch)
    u = (t - FALL[2]) / (FALL[3] - FALL[2])
    up = 190 * z * smooth(clamp(u / 0.6))
    out = {j: (x, y - up) for j, (x, y) in out.items()}
    k = smooth(clamp((u - 0.55) / 0.45))
    crouch = lay_pose(X(xe - 44), 0.5, sc)
    return blend(out, crouch, k)


def rain(im, t, a):
    if a <= 0:
        return
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(int(t * 30))
    for _ in range(160):
        x, y = rng.uniform(-40, W), rng.uniform(0, PANEL)
        d.line([(x, y), (x + 7, y + 34)], fill=(200, 200, 220, int(110 * a)), width=2)


def walk_pose(x, u, sc, f=1):
    return clip(WALK).pts(0.3 + (u * 1.1) % 1.2, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)


def idle_pose(x, u, sc, f=1, name=IDLE, ct=None):
    return clip(name).pts(ct if ct is not None else 0.4 + (u * 0.3) % 1.5, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)


# ---------------------------------------------------------------- the world
_BG = {}


def background(p):
    if p not in _BG:
        top, bot, lamp = SKY[p]
        a = np.zeros((PANEL, W, 3), np.float32)
        k = np.linspace(0, 1, PANEL)[:, None, None]
        a[:] = np.array(top) * (1 - k) + np.array(bot) * k
        im = Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize((W * K, PANEL * K))
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(3)
        for _ in range(90):
            ell(d, rng.uniform(0, W), rng.uniform(0, 500), 1.4, 1.4, (230, 230, 240, int(rng.uniform(60, 200))))
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))          # the overhead light cone
        ImageDraw.Draw(g).polygon([((W / 2 - 80) * K, 0), ((W / 2 + 80) * K, 0), ((W / 2 + 520) * K, (FLOOR + 40) * K),
                                   ((W / 2 - 520) * K, (FLOOR + 40) * K)], lamp + (40,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
        _BG[p] = im
    return _BG[p].copy()


def cliff(d, x0, x1, X, z, right=False):
    a, b = X(x0), X(x1)
    pts = [(a, FLOOR), (b, FLOOR)]
    if right:
        pts += [(b, PANEL), (a + 40 * z, PANEL), (a + 20 * z, FLOOR + 160 * z), (a + 34 * z, FLOOR + 300 * z)]
    else:
        pts += [(b - 34 * z, FLOOR + 300 * z), (b - 20 * z, FLOOR + 160 * z), (b - 40 * z, PANEL), (a, PANEL)]
    poly(d, pts, (52, 50, 58, 255))
    line(d, [(a, FLOOR), (b, FLOOR)], (96, 92, 104, 255), 5)
    for k in range(6):
        yy = FLOOR + 40 + k * 50
        xx = (b - 60 * z) if not right else (a + 60 * z)
        line(d, [(xx - 30 * z, yy), (xx + 20 * z, yy + 12)], (40, 38, 46, 255), 3)


def bridge(d, p, t, X, z):
    n = planks(p, t)
    xe = n * PWD
    # the rope rails across the whole chasm (the plan), the posts where it is built
    for yy, a in ((70, 255), (40, 200)):
        pts = [(X(x), FLOOR - (yy + 18 * math.sin(math.pi * x / GAP)) * z) for x in np.linspace(0, GAP, 30)]
        line(d, pts, (150, 112, 70, a), 3)
    for k in range(int(n)):
        x = k * PWD
        sag = 14 * math.sin(math.pi * (x + PWD / 2) / GAP) * z
        rrect(d, (X(x) + 1, FLOOR + sag - 2, X(x + PWD) - 2, FLOOR + sag + 12 * z), 2, (172, 126, 76, 255))
        line(d, [(X(x) + 2, FLOOR + sag + 3), (X(x + PWD) - 3, FLOOR + sag + 3)], (130, 90, 52, 255), 2)
        if k % 4 == 0:
            line(d, [(X(x), FLOOR + sag), (X(x), FLOOR - (70 + 18 * math.sin(math.pi * x / GAP)) * z)], (120, 86, 52, 255), 4)
    return xe


STACK0 = 6          # planks she holds at the start (he takes them one by one)


def pile(d, X, z, n_left, x=-140):
    """low stacks, 6 planks high, side by side going left (the last stack shrinks first)"""
    for k in range(n_left):
        col, row = divmod(k, 6)
        cx = X(x - col * 112)
        y = FLOOR - 2 - row * 9 * z
        rrect(d, (cx - 50 * z, y - 9 * z, cx + 50 * z, y), 2, (172, 126, 76, 255))
        line(d, [(cx - 48 * z, y - 2), (cx + 48 * z, y - 2)], (130, 90, 52, 255), 1)


def stack_left(p, t):
    """planks still in her arms (taken one per plank laid until T_MONT)"""
    return max(0, STACK0 + 2 - int(planks(p, min(t, T_MONT))))


def pile_left(p, t):
    n = int(planks(p, t))
    return max(0, NP - max(n, 8))


def house(st, X, z, glow):
    d = ImageDraw.Draw(st)
    hx = X(GAP + 300)
    w, h = 220 * z, 170 * z
    if glow > 0:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((hx - 360 * z) * K, (FLOOR - 420 * z) * K, (hx + 360 * z) * K, (FLOOR + 60 * z) * K),
                                  (255, 200, 110, int(90 * glow)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
        d = ImageDraw.Draw(st)
    rrect(d, (hx - w / 2, FLOOR - h, hx + w / 2, FLOOR), 4, (120, 92, 70, 255))
    poly(d, [(hx - w / 2 - 20 * z, FLOOR - h), (hx, FLOOR - h - 110 * z), (hx + w / 2 + 20 * z, FLOOR - h)], (90, 60, 50, 255))
    win = tuple(int(lerp(40, c, glow)) for c in (255, 214, 120))
    for wx in (-55, 45):
        rrect(d, (hx + (wx - 25) * z, FLOOR - h + 40 * z, hx + (wx + 25) * z, FLOOR - h + 90 * z), 3, win + (255,))
    rrect(d, (hx - 22 * z, FLOOR - 80 * z, hx + 22 * z, FLOOR), 3, (70, 50, 40, 255))


def car(st, d, X, z, x, label=True):
    cx = X(x)
    z = z * 1.25
    w, h = 300 * z, 70 * z
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).polygon([((cx + w / 2) * K, (FLOOR - 40 * z) * K), ((cx + w / 2 + 420 * z) * K, (FLOOR - 120 * z) * K),
                               ((cx + w / 2 + 420 * z) * K, (FLOOR + 30 * z) * K)], (255, 250, 220, 50))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 * K)))
    d = ImageDraw.Draw(st)
    poly(d, [(cx - w / 2, FLOOR - 24 * z), (cx - w / 2 + 20 * z, FLOOR - h), (cx - 40 * z, FLOOR - h - 10 * z), (cx + 10 * z, FLOOR - h - 50 * z),
             (cx + 90 * z, FLOOR - h - 50 * z), (cx + 140 * z, FLOOR - h), (cx + w / 2, FLOOR - h + 20 * z), (cx + w / 2, FLOOR - 24 * z)],
         (18, 18, 22, 255))
    poly(d, [(cx - 30 * z, FLOOR - h - 6 * z), (cx + 16 * z, FLOOR - h - 42 * z), (cx + 84 * z, FLOOR - h - 42 * z), (cx + 120 * z, FLOOR - h - 6 * z)],
         (60, 70, 90, 255))
    line(d, [(cx - w / 2 + 10 * z, FLOOR - 40 * z), (cx + w / 2 - 10 * z, FLOOR - 40 * z)], GOLD + (255,), 3)
    for wx in (-w / 2 + 60 * z, w / 2 - 60 * z):
        ell(d, cx + wx, FLOOR - 14 * z, 30 * z, 30 * z, (10, 10, 12, 255))
        ell(d, cx + wx, FLOOR - 14 * z, 14 * z, 14 * z, GOLD + (255,))
    ell(d, cx + w / 2 - 6 * z, FLOOR - h + 30 * z, 8 * z, 6 * z, (255, 250, 220, 255))
    if label:
        PW.spaced(d, cx * K, (FLOOR - 56 * z) * K, "EASY LIFE", font("InterDisplay-Bold.otf", int(22 * z * K)), GOLD + (255,), 3 * K)


def person(st, pts, sc, kind, expr, t, f=1):
    z = sc / S
    d = ImageDraw.Draw(st)
    if kind == "her":                       # long hair down her back
        hx, hy = pts["head"]
        nx, ny = pts["neck"]
        poly(d, [(hx - f * 30 * z, hy - 10 * z), (hx + f * 6 * z, hy - 30 * z), (nx - f * 14 * z, ny + 40 * z),
                 (nx - f * 34 * z, ny + 34 * z)], (70, 40, 30, 255))
    figure(st, pts, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    if kind == "her":                       # a red dress
        nx, ny = pts["neck"]
        hx_, hy_ = pts["hip"]
        poly(d, [(nx - 12 * z, ny + 6 * z), (nx + 12 * z, ny + 6 * z), (hx_ + 10 * z, hy_ - 4 * z), (hx_ + 42 * z, hy_ + 52 * z),
                 (hx_ - 42 * z, hy_ + 52 * z), (hx_ - 10 * z, hy_ - 4 * z)], HER + (255,))
        line(d, [(hx_ - 12 * z, hy_ - 6 * z), (hx_ + 12 * z, hy_ - 6 * z)], (150, 20, 30, 255), 4 * z)
    elif kind == "man":
        outfit(d, pts, MAN, f, legs=False)
    else:
        outfit(d, pts, RICH, f, legs=False)
        hx, hy = pts["head"]
        rrect(d, (hx - 4 * z - (34 * z if f < 0 else 0), hy - 10 * z, hx + (30 * z if f > 0 else 4 * z), hy + 2 * z), 4, (8, 8, 10, 255))
        nx, ny = pts["neck"]
        d.arc(((nx - 14 * z) * K, (ny - 4 * z) * K, (nx + 14 * z) * K, (ny + 16 * z) * K), 0, 180, fill=GOLD + (255,), width=int(3 * z * K))
    face(d, pts, expr, f, t, fem=(kind == "her"))
    hx, hy = pts["head"]
    if kind == "her":                       # hair on top of the head
        d.pieslice(((hx - 31 * z) * K, (hy - 33 * z) * K, (hx + 31 * z) * K, (hy + 20 * z) * K), 180, 360, fill=(70, 40, 30, 255))
    if kind == "man":                       # a builder's hard hat
        d.pieslice(((hx - 30 * z) * K, (hy - 36 * z) * K, (hx + 30 * z) * K, (hy + 14 * z) * K), 180, 360, fill=(240, 190, 40, 255))
        line(d, [(hx - 36 * z, hy - 10 * z), (hx + 36 * z, hy - 10 * z)], (200, 150, 20, 255), 5 * z)


def held_plank(d, pts, z, f, n=1):
    a, b = pts["hl"], pts["hr"]
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    for k in range(n):
        y = my - k * 9 * z
        rrect(d, (mx - 50 * z, y - 8 * z, mx + 50 * z, y), 2, (186, 140, 86, 255))
        line(d, [(mx - 48 * z, y - 1), (mx + 48 * z, y - 1)], (130, 90, 52, 255), 1)


# ---------------------------------------------------------------- one panel
def panel(p, t):
    c = cam(p, t)
    X = Xf(c)
    z = c[1]
    sc = S * z
    st = background(p)
    d = ImageDraw.Draw(st)
    cliff(d, -2000, 0, X, z)
    cliff(d, GAP, GAP + 2000, X, z, right=True)
    lit = 0.0
    if t > T_DONE[p] + 1.0:
        lit = smooth(clamp((t - T_DONE[p] - 1.0) / 1.0))
    house(st, X, z, lit if p == "B" else lit * 0.55)
    d = ImageDraw.Draw(st)
    pile(d, X, z, pile_left(p, t))
    if p == "T" and t >= T_ANS:          # she dropped what was left in her arms at the edge
        pile(d, X, z, stack_left(p, t), x=-20)
    xe = bridge(d, p, t, X, z)
    people = []         # (pose, kind, expr, facing, holds plank)
    hands = []          # the builder holding the next plank
    done = T_DONE[p]
    # the car
    if T_CAR_IN - 0.2 <= t < T_CAR_OUT + 1.2:
        if t < T_CAR_IN + 0.9:
            cxw = lerp(-1300, -520, smooth(clamp((t - T_CAR_IN) / 0.9)))
        elif t < T_CAR_OUT:
            cxw = -520
        else:
            cxw = lerp(-520, -1500, smooth(clamp((t - T_CAR_OUT) / 1.0)) ** 1.6)
        car(st, d, X, z, cxw)
        d = ImageDraw.Draw(st)
        if T_CAR_IN + 0.8 <= t < T_CAR_OUT - 0.1:
            people.append((idle_pose(X(-300), t, sc, 1), "rich", "smug", 1, False))
    # the builder
    if p == "T" and FALL[0] <= t < FALL[3]:
        people.append((fall_pose(t, X, xe, z, sc), "man", ("shocked" if t < FALL[1] + 1.2 else ("cry" if t < FALL[2] else "determined")), 1, False))
        sp_ = FALL[1] + 0.15                 # the stack he carried: pushed up onto the deck, slides back in place
        if t >= sp_:
            pile(d, X, z, 5, x=xe - 70)
    elif t < done:
        n = planks(p, t)
        ph = n - int(n)
        slot = int(n) * PWD - 44
        alone = p == "T" and t >= T_MONT and stack_left(p, t) == 0
        if alone and ph < 0.35:             # back from the pile with the next plank (a heavy load before the slip)
            hx = lerp(slot - 420, slot, ph / 0.35)
            load = 5 if T_FALL - 1.2 < t < T_FALL else 1
            people.append((carry_pose(X(hx), t * 2, sc, 1, 1.4 if load == 1 else 0.8), "man", "tired", 1, load))
        elif alone and ph > 0.8:            # off to the pile for another
            hx = lerp(slot, slot - 420, (ph - 0.8) / 0.2)
            people.append((walk_pose(X(hx), t * 2, sc, -1), "man", "tired", -1, False))
        else:
            q = clamp((ph - 0.35) / 0.45) if alone else ph
            lp = lay_pose(X(slot), q, sc)       # one squat per plank: down with it, set it at the slot, up
            people.append((lp, "man", "determined", 1, False))
            if q < 0.52:                        # the plank is in his hands until it touches the deck
                hands.append(lp)
    else:
        v = t - done
        hx = min(xe + 60 + 200 * v, GAP + 160)
        if hx < GAP + 160:
            people.append((walk_pose(X(hx), v, sc), "man", "happy", 1, False))
        elif p == "B":
            people.append((idle_pose(X(GAP + 160), v, sc), "man", "happy", 1, False))
        else:
            people.append((idle_pose(X(GAP + 160), v, sc, -1, SAD, 1.0 + (v * 0.6) % 3), "man", "sad", -1, False))
    # her
    if p == "B" or t < T_ANS:
        sl = stack_left(p, t)
        if t < T_ASK:
            people.append((carry_pose(X(xe - 150), 0, sc, 1, 0.0), "her", "happy", 1, sl))
        elif t < T_MONT:
            ex = "shocked" if t < T_ANS else ("determined" if p == "B" else "nervous")
            f_ = -1 if t < T_CAR_OUT else 1
            people.append((carry_pose(X(xe - 150), 0, sc, f_, 0.0), "her", ex, f_, sl))
        elif t < done:            # she carries planks to him
            per = 1.0
            v = (t - T_MONT) % per / per
            if v < 0.5:
                hx = lerp(xe - 330, xe - 110, v / 0.5)
                people.append((carry_pose(X(hx), t, sc, 1, 1.6), "her", "determined", 1, 1))
            else:
                hx = lerp(xe - 110, xe - 330, (v - 0.5) / 0.5)
                people.append((walk_pose(X(hx), t * 1.6, sc, -1), "her", "happy", -1, False))
        else:
            v = t - done
            hx = min(xe - 40 + 200 * v, GAP + 110)
            if hx < GAP + 110:
                people.append((walk_pose(X(hx), v, sc), "her", "happy", 1, False))
            else:
                pt = idle_pose(X(GAP + 110), v, sc)
                pt = dict(pt)
                hx_, hy_ = pt["head"]
                pt["head"] = (hx_ + 12 * z * smooth(clamp((v - 1.0) / 0.6)), hy_ + 4 * z)      # leans her head on him
                people.append((pt, "her", "happy", 1, False))
    else:                     # top: she walks off to the car... and later comes back alone
        if t < T_CAR_OUT - 0.1:
            hx = lerp(end_x(p, T_ANS) - 170, -330, clamp((t - T_ANS) / (T_CAR_OUT - 0.1 - T_ANS)))
            people.append((walk_pose(X(hx), t, sc, -1), "her", "happy", -1, False))
        elif t > done + 0.8:
            v = t - done - 0.8
            hx = min(-400 + 160 * v, -60)
            if hx < -60:
                people.append((walk_pose(X(hx), v, sc), "her", "sad", 1, False))
            else:
                people.append((idle_pose(X(-60), v, sc, 1, SAD, 1.0 + (v * 0.5) % 3), "her", "cry", 1, False))
    for pts, kind, ex, f, plank in people:
        person(st, pts, sc, kind, ex, t, f)
        if plank:
            held_plank(ImageDraw.Draw(st), pts, z, f, int(plank))
    for pts in hands:
        a, b = pts["hl"], pts["hr"]
        hx_ = max(a[0], b[0])
        hy_ = max(a[1], b[1])
        rrect(ImageDraw.Draw(st), (hx_ - PWD * z * 0.4, min(hy_, FLOOR) - 6 * z, hx_ + PWD * z * 0.6, min(hy_, FLOOR) + 8 * z), 2,
              (186, 140, 86, 255))
    im = st.resize((W, PANEL), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    if p == "T":
        rain(im, t, smooth(clamp((t - T_RAIN[0]) / 0.5)) * (1 - smooth(clamp((t - T_RAIN[1]) / 0.6))))
    # time-lapse flicker in the montage
    if T_MONT <= t < done and int(t * 12) % 2 == 0 and not (p == "T" and FALL[0] - 0.3 <= t < FALL[3]):
        im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 10)))
    # HUD
    col = (230, 70, 70) if p == "T" else GOLD
    dd.rounded_rectangle((24, 20, W - 24, 118), 18, fill=(8, 8, 12, 230))
    PW.spaced(dd, 400, 42, "SHE TOOK THE EASY RIDE" if p == "T" else "SHE STAYED TO BUILD", font("InterDisplay-Bold.otf", 44), col + (255,), 3)
    pct = int(round(100 * planks(p, t) / NP))
    PW.spaced(dd, 900, 26, "BRIDGE", font("Inter-SemiBold.otf", 24), (200, 200, 214, 255), 5)
    PW.spaced(dd, 900, 54, f"{pct}%", font("InterDisplay-Bold.otf", 52), ((246, 246, 250) if pct < 100 else GOLD) + (255,), 2)
    # speech
    heads = {kind: pts["head"] for pts, kind, ex, f, plank in people}
    lay = Image.new("RGBA", (W * K, PANEL * K), (0, 0, 0, 0))
    if "rich" in heads:
        R.bubble(lay, t, T_ASK, T_ANS, "COME WITH ME. I'LL MAKE YOU MY QUEEN.", min(W - 330, max(330, heads["rich"][0] + 160)),
                 heads["rich"][1] - 60, 28)
    if p == "B" and "her" in heads:
        R.bubble(lay, t, T_ANS, T_CAR_OUT, "NO. I'M BUILDING WITH HIM.", min(W - 260, max(260, heads["her"][0])), heads["her"][1] - 60, 30)
    im.alpha_composite(lay.resize((W, PANEL), Image.LANCZOS))
    return im


def frame(t):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(panel("T", t), (0, 0))
    im.paste(panel("B", t), (0, H - PANEL))
    dd = ImageDraw.Draw(im)
    dd.rectangle((0, PANEL, W, H - PANEL), fill=(236, 230, 214, 255))
    if t >= T_WIDE + 0.6:
        a = smooth(prog(t, T_WIDE + 0.6, T_WIDE + 1.0))
        text(im, W / 2, H - PANEL + 200, "THEY BUILT IT", 80, a=a)
        text(im, W / 2, H - PANEL + 300, "PLANK BY PLANK.", 80, col=GOLD, a=a)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


MUSIC, HIT = "Eternal Hope.mp3", 244.0


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - (T_DONE["B"] + 1.0), DUR), 0.0, 1.2, fin=0.3, fout=1.5)
    for p in ("T", "B"):          # a knock on every plank laid
        last = 0
        for i in range(int(DUR * FPS)):
            t = i / FPS
            k = int(planks(p, t))
            if k > last and t < T_DONE[p]:
                mix_in(out, tone(420 if p == "B" else 300, 0.12, (1, 2.7), a=0.001, d=0.06), t, 0.07, 0.0)
                last = k
    eng = noise(2.0, 3, lo=40, hi=400)[:int(2.0 * SR)] * env(int(2.0 * SR), 0.4, 0.8)
    mix_in(out, eng, T_CAR_IN, 0.25, 0.0)
    mix_in(out, eng, T_CAR_OUT, 0.25, 0.0)
    for k, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.7, (1, 2), a=0.002, d=0.6), T_DONE["B"] + 1.0 + k * 0.08, 0.06, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "bridge"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [1.0, 4.4, 5.6, 7.0, 8.4, 11.0, 15.0, 18.6, 21.0, 23.4, 25.0, 26.6]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "bridge", "stills.png")
        sheet.save(p)
        print(p, DUR)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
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
