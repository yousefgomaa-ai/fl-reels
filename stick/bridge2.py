#!/usr/bin/env python3
"""PLANK BY PLANK - the reference reel beat for beat, in our design (split screen, mocap figures).

Both panels: a couple on an unfinished rope bridge over a chasm at night. She hands planks, he kneels and lays them.
A car (EASY LIFE) stops at the cliff: "COME WITH ME. I'LL MAKE YOU MY QUEEN."
TOP (SHE TOOK THE EASY RIDE): she leaves in the car. "WE'RE HALFWAY THERE!" - no one answers. He walks back for the
  planks, carries a tall stack over his head, the deck end gives way: he hangs under the bridge in the rain holding the
  stack up, for a long time. He climbs back, kneels, finishes alone, stands by the house. She comes back on a bicycle:
  "WAIT FOR ME!" He looks at her... kneels at the bridge end with a torch. The bridge burns and falls.
BOTTOM (SHE STAYED TO BUILD): "NO. I'M BUILDING WITH HIM." They build together. He slips at the end - she grabs his
  hand: "I GOT YOU." They sit a moment, then finish together, reach the house, hug, go in; the window lights up, hearts.

    python3 stick/bridge2.py --stills [t ...]   -> stick/bridge/stills2.png
    python3 stick/bridge2.py stick/plank-by-plank.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge as B  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from tryagain2 import clip, blend  # noqa

FPS, SR = 30, 44100
B.FLOOR = 790                       # lower deck: room above the heads in the close-ups
PANEL, FLOOR = B.PANEL, B.FLOOR
NP, PWD = 24, 35
GAP = NP * PWD                       # 840
HALF = 12
EXT = 400
REACH, SIT, JOY, HANG, IDLE, SAD, WALK = "013/13_10", "013/13_04", B.JOY, B.HANG, B.IDLE, B.SAD, B.WALK
DUR = 37.0
NF = int(round(DUR / 1.15 * FPS))
CARX = -260
PILEX = -90
HOUSEX = GAP + 190
# shared
T_WIDE0, T_CAR, T_RICH, T_ASK, T_ANS = 1.4, 4.6, 5.4, 6.0, 7.8
# top
T_GONE, T_HALF, T_BACK, T_LOAD, T_BREAK, T_CLIMB, T_KNEEL, T_FIN = 9.0, 9.8, 11.2, 12.2, 14.2, 20.4, 21.6, 26.4
T_BIKE, T_WAIT, T_LOOK, T_TORCH, T_FIRE, T_DROP = 28.0, 29.8, 31.2, 32.2, 33.4, 35.2
# bottom
B_GONE, B_SLIP, B_UP, B_SIT, B_GO, B_FIN, B_HUG, B_IN, B_WIN = 9.6, 14.0, 15.6, 16.4, 17.6, 21.0, 25.0, 32.8, 34.0


def planks(p, t):
    if t < T_ANS:
        return lerp(4, HALF, clamp((t - T_WIDE0) / (T_ANS - T_WIDE0)))
    if p == "T":
        if t < T_KNEEL:
            return HALF
        return lerp(HALF, NP, clamp((t - T_KNEEL) / (T_FIN - T_KNEEL)))
    if t < B_SLIP:
        return lerp(HALF, 16, clamp((t - B_GONE) / (B_SLIP - B_GONE)))
    if t < B_GO:
        return 16
    return lerp(16, NP, clamp((t - B_GO) / (B_FIN - B_GO)))


# ---------------------------------------------------------------- camera: wide and still, with a few cut-ins
CAMK = {   # (time, x, zoom): the camera holds, then moves fast (0.55 s) to the next framing
    "T": [(0, 120, 2.5), (1.4, 250, 1.55), (4.6, 20, 1.45), (6.0, -40, 1.95), (7.8, 40, 1.6), (9.0, 320, 1.6), (9.8, 410, 2.3),
          (11.2, 200, 1.55), (12.2, 60, 1.75), (13.0, 300, 1.7), (14.2, 405, 1.9), (20.4, 410, 1.9), (21.6, 560, 1.6),
          (26.4, 860, 1.75), (28.0, 420, 1.1), (29.8, -60, 2.1), (31.2, 880, 2.3), (32.2, 850, 1.75), (33.4, 420, 1.1)],
    "B": [(0, 120, 2.5), (1.4, 250, 1.55), (4.6, 20, 1.45), (6.0, -40, 1.95), (7.8, 10, 2.2), (9.6, 320, 1.55), (14.0, 555, 2.4),
          (16.4, 540, 2.1), (17.6, 650, 1.55), (21.0, 900, 1.9), (25.0, 905, 2.3), (32.8, 980, 1.75), (34.0, 1030, 1.5)]}


def cam(p, t):
    ks = CAMK[p]
    i = max(j for j in range(len(ks)) if ks[j][0] <= t)
    if i == 0:
        return ks[0][1], ks[0][2]
    t0, x1, z1 = ks[i]
    _, x0, z0 = ks[i - 1]
    k = smooth(clamp((t - t0) / 0.55))
    drift = 1 + 0.025 * smooth(clamp((t - t0) / 4.0))       # a slow push-in while it holds
    return lerp(x0, x1, k), lerp(z0, z1, k) * drift


def Xf(c):
    cx, z = c
    return lambda x: W / 2 + (x - cx) * z


# ---------------------------------------------------------------- poses
def lay(x, ph, sc, f=1):
    return B.lay_pose(x, ph, sc, f)


def carry(x, u, sc, f=1, sp=1.0):
    return B.carry_pose(x, u, sc, f, sp)


def walk(x, u, sc, f=1):
    return B.walk_pose(x, u, sc, f)


def idle(x, u, sc, f=1, name=IDLE, ct=None):
    return B.idle_pose(x, u, sc, f, name, ct)


def overhead(x, u, sc, f=1):
    """walking with a tall stack held over the head (upper body from 13_10, reaching up)"""
    legs = clip(WALK).pts(0.3 + (u * 0.8) % 1.2, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)
    arms = clip(REACH).pts(0.9, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)
    p = dict(legs)
    for j in ("el", "hl", "er", "hr", "head"):
        p[j] = (legs["neck"][0] + arms[j][0] - arms["neck"][0], legs["neck"][1] + arms[j][1] - arms["neck"][1])
    return p


def hanging(edge, sc, t, one_hand=False):
    hp = clip(HANG).pts(9.7 + (t * 0.5) % 1.6, x0=0, floor=FLOOR, scale=sc, x_lock=0)
    hx = (hp["hl"][0] + hp["hr"][0]) / 2
    hy = min(hp["hl"][1], hp["hr"][1])
    sh = 3 * (sc / S) * math.sin(t * 29)
    out = {j: (x + edge[0] - hx + sh, y + edge[1] - hy) for j, (x, y) in hp.items()}
    z = sc / S
    out["hl"] = (edge[0] - 7 * z, edge[1] + 2 * z)
    out["hr"] = (edge[0] + 7 * z, edge[1] + 2 * z) if not one_hand else out["hr"]
    return out


def climb(edge, sc, u, end_pose):
    hp = clip(HANG).pts(lerp(8.4, 7.4, min(1, u * 1.5)), x0=0, floor=FLOOR, scale=sc, x_lock=0)
    hx = (hp["hl"][0] + hp["hr"][0]) / 2
    hy = min(hp["hl"][1], hp["hr"][1])
    z = sc / S
    up = 200 * z * smooth(clamp(u / 0.6))
    out = {j: (x + edge[0] - hx, y + edge[1] - hy - up) for j, (x, y) in hp.items()}
    return blend(out, end_pose, smooth(clamp((u - 0.55) / 0.45)))


def seated(x, sc, f=1):
    p = clip(SIT).pts(5.0, x0=0, floor=FLOOR, scale=sc, x_lock=x, facing=f)
    low = max(p["fl"][1], p["fr"][1], p["hip"][1] + 10 * sc / S)
    return {j: (a, b + (FLOOR - (p["hip"][1] + 14 * sc / S))) for j, (a, b) in p.items()}


def hug(pm, ph_, z):
    """her arms around his neck, his around her back"""
    pm, ph_ = dict(pm), dict(ph_)
    nx, ny = pm["neck"]
    ph_["hl"], ph_["hr"] = (nx + 4 * z, ny + 6 * z), (nx - 6 * z, ny + 12 * z)
    ph_["el"], ph_["er"] = ((ph_["neck"][0] + nx) / 2, ny + 18 * z), ((ph_["neck"][0] + nx) / 2, ny + 26 * z)
    hx, hy = ph_["hip"]
    pm["hl"], pm["hr"] = (hx - 6 * z, hy - 40 * z), (hx + 4 * z, hy - 30 * z)
    pm["el"], pm["er"] = ((pm["neck"][0] + hx) / 2, hy - 60 * z), ((pm["neck"][0] + hx) / 2, hy - 50 * z)
    hx2, hy2 = ph_["head"]
    ph_["head"] = (hx2 + (nx - ph_["neck"][0]) * 0.2, hy2 + 4 * z)
    return pm, ph_


# ---------------------------------------------------------------- drawing
def deck(d, p, t, X, z, burn=None, drop=0.0):
    """rails + planks; burn = fire front (x), drop = 0..1 the burnt bridge swinging down from the right cliff"""
    n = planks(p, t)

    def rot(x, y):
        if drop <= 0:
            return X(x), y
        a = drop * math.pi / 2
        dx, dy = (x - GAP) * z, y - FLOOR
        return X(GAP) + dx * math.cos(a) - dy * math.sin(a), FLOOR + dx * math.sin(a) * -1 + dy * math.cos(a) if False else \
            (X(GAP) + dx * math.cos(a) - dy * math.sin(a), FLOOR - dx * math.sin(a) + dy * math.cos(a))[1]

    def R2(x, y):
        a = drop * math.pi / 2
        dx, dy = (x - GAP) * z, y - FLOOR
        return (X(GAP) + dx * math.cos(a) - dy * math.sin(a), FLOOR - dx * math.sin(a) + dy * math.cos(a))
    for yy, al in ((70, 255), (40, 200)):
        pts = [R2(x, FLOOR - (yy + 12 * math.sin(math.pi * x / GAP)) * z) for x in np.linspace(0, GAP, 26)]
        line(d, pts, (150, 112, 70, al), 3)
    for k in range(int(n)):
        x = k * PWD
        sag = 10 * math.sin(math.pi * (x + PWD / 2) / GAP) * z
        a, b = R2(x + 1, FLOOR + sag - 2), R2(x + PWD - 2, FLOOR + sag + 12 * z)
        col = (172, 126, 76)
        if burn is not None and x > burn:
            col = (60, 30, 20)
        poly(d, [R2(x + 1, FLOOR + sag - 2), R2(x + PWD - 2, FLOOR + sag - 2), R2(x + PWD - 2, FLOOR + sag + 12 * z),
                 R2(x + 1, FLOOR + sag + 12 * z)], col + (255,))
        if k % 4 == 0:
            line(d, [R2(x, FLOOR + sag), R2(x, FLOOR - (70 + 12 * math.sin(math.pi * x / GAP)) * z)], (120, 86, 52, 255), 4)
    return n * PWD


def flames(st, pts, t, z, amt=1.0):
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for i, (x, y) in enumerate(pts):
        h = (26 + 14 * math.sin(t * 17 + i * 1.3)) * z * amt
        w_ = 10 * z
        for k, col in enumerate(((255, 90, 20), (255, 160, 40), (255, 230, 120))):
            s = 1 - k * 0.3
            d.polygon([((x - w_ * s) * K, y * K), ((x + w_ * s) * K, y * K), ((x + 3 * z * math.sin(t * 9 + i)) * K, (y - h * s) * K)],
                      col + (230,))
    st.alpha_composite(g)
    gl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    if pts:
        xs = [x for x, _ in pts]
        ImageDraw.Draw(gl).ellipse(((min(xs) - 80) * K, (pts[0][1] - 160 * z) * K, (max(xs) + 80) * K, (pts[0][1] + 60 * z) * K),
                                   (255, 130, 40, int(70 * amt)))
        st.alpha_composite(gl.filter(ImageFilter.GaussianBlur(40 * K)))


def house(st, X, z, glow, door=0.0, couple=False, t=0.0):
    d = ImageDraw.Draw(st)
    hx = X(HOUSEX)
    w, h = 230 * z, 170 * z
    if glow > 0:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((hx - 380 * z) * K, (FLOOR - 440 * z) * K, (hx + 380 * z) * K, (FLOOR + 60 * z) * K),
                                  (255, 200, 110, int(90 * glow)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
        d = ImageDraw.Draw(st)
    rrect(d, (hx - w / 2, FLOOR - h, hx + w / 2, FLOOR), 4, (120, 92, 70, 255))
    poly(d, [(hx - w / 2 - 22 * z, FLOOR - h), (hx, FLOOR - h - 110 * z), (hx + w / 2 + 22 * z, FLOOR - h)], (90, 60, 50, 255))
    win = tuple(int(lerp(40, c, glow)) for c in (255, 214, 120))
    for wx in (-60, 55):
        rrect(d, (hx + (wx - 28) * z, FLOOR - h + 40 * z, hx + (wx + 28) * z, FLOOR - h + 96 * z), 3, win + (255,))
    if couple:          # two silhouettes in the window, heads together
        cx_, cy_ = hx - 60 * z, FLOOR - h + 80 * z
        for s_ in (-1, 1):
            ell(d, cx_ + s_ * 8 * z, cy_ - 16 * z, 7 * z, 7 * z, (60, 40, 30, 255))
            rrect(d, (cx_ + s_ * 8 * z - 6 * z, cy_ - 9 * z, cx_ + s_ * 8 * z + 6 * z, cy_ + 16 * z), 2, (60, 40, 30, 255))
    dw = 46 * z
    rrect(d, (hx - dw / 2, FLOOR - 84 * z, hx + dw / 2, FLOOR), 3, (40, 30, 26, 255))
    rrect(d, (hx - dw / 2, FLOOR - 84 * z, hx - dw / 2 + dw * (1 - door), FLOOR), 3, (70, 50, 40, 255))


def hearts(st, X, z, t, t0, x0):
    if t < t0:
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(5)
    for k in range(9):
        ph = ((t - t0) * 0.35 + k / 9) % 1.0
        x = X(x0) + rng.uniform(-90, 90) * z + 14 * z * math.sin(t * 2 + k)
        y = FLOOR - 230 * z - ph * 220 * z
        r = (7 + 4 * (k % 3)) * z
        a = int(255 * min(1, ph * 4) * (1 - ph))
        ell(d, x - r * 0.5, y, r * 0.6, r * 0.6, (240, 90, 110, a))
        ell(d, x + r * 0.5, y, r * 0.6, r * 0.6, (240, 90, 110, a))
        poly(d, [(x - r * 1.05, y + r * 0.15), (x + r * 1.05, y + r * 0.15), (x, y + r * 1.2)], (240, 90, 110, a))


def bike(d, x, z):
    for wx in (-44, 44):
        d.ellipse(((x + wx * z - 26 * z) * K, (FLOOR - 52 * z) * K, (x + wx * z + 26 * z) * K, FLOOR * K), outline=(40, 40, 46, 255),
                  width=int(5 * z * K))
    line(d, [(x - 44 * z, FLOOR - 26 * z), (x, FLOOR - 26 * z), (x + 44 * z, FLOOR - 26 * z)], (170, 40, 50, 255), 5 * z)
    line(d, [(x - 10 * z, FLOOR - 26 * z), (x - 16 * z, FLOOR - 70 * z)], (170, 40, 50, 255), 5 * z)
    line(d, [(x + 30 * z, FLOOR - 26 * z), (x + 36 * z, FLOOR - 80 * z)], (170, 40, 50, 255), 5 * z)


# ---------------------------------------------------------------- one panel
def panel(p, t):
    c = cam(p, t)
    X = Xf(c)
    z = c[1]
    sc = S * z * 0.9
    bg = B.background(p)
    st = Image.new("RGBA", (W * K, (PANEL + EXT) * K), (8, 6, 8, 255))     # taller canvas: the camera can tilt under the deck
    st.paste(bg, (0, 0))
    d = ImageDraw.Draw(st)
    B.cliff(d, -2000, 0, X, z)
    B.cliff(d, GAP, GAP + 2000, X, z, right=True)
    d.rectangle((0, PANEL * K, max(0, X(0) - 40 * z) * K, (PANEL + EXT) * K), (52, 50, 58, 255))
    d.rectangle((min(W, X(GAP) + 40 * z) * K, PANEL * K, W * K, (PANEL + EXT) * K), (52, 50, 58, 255))
    n = planks(p, t)
    fin = T_FIN if p == "T" else B_FIN
    lit = smooth(clamp((t - fin) / 1.0)) if t > fin else 0.0
    door = smooth(clamp((t - B_IN - 0.4) / 0.6)) if p == "B" else 0.0
    house(st, X, z, lit * (1.0 if p == "B" else 0.55), door=0.0 if t < B_IN + 1.0 or p == "T" else 1 - door * 0 - 0.0,
          couple=(p == "B" and t > B_WIN), t=t)
    d = ImageDraw.Draw(st)
    # the plank pile on the left cliff (shrinks while she hands them / he carries the stack)
    pile_n = 8 if t < T_LOAD else (2 if p == "T" else 8)
    if p == "B" and t > B_GONE:
        pile_n = max(0, 8 - int((t - B_GONE) / 1.4))
    B.pile(d, X, z, pile_n, x=PILEX)
    # the deck (burns and falls at the end of the top panel)
    burn = drop = None
    if p == "T" and t >= T_FIRE:
        burn = GAP - (GAP + 40) * smooth(clamp((t - T_FIRE) / 1.6))
        drop = smooth(clamp((t - T_DROP) / 0.9)) ** 1.5
    xe = deck(d, p, t, X, z, burn, drop or 0.0)
    if burn is not None and (drop or 0) < 0.3:
        pts = [(X(x + PWD / 2), FLOOR - 2) for x in np.arange(max(0, burn), GAP, PWD)]
        flames(st, pts[::2], t, z, 1 - (drop or 0) * 3)
        d = ImageDraw.Draw(st)
    people = []          # (pose, kind, expr, facing, planks held)
    bubbles = []         # (t0, t1, text, who)
    # the car + the rich man
    car_x = None
    if T_CAR - 0.3 <= t:
        if t < T_CAR + 0.8:
            car_x = lerp(-1400, CARX, smooth(clamp((t - T_CAR) / 0.8)))
        else:
            leave = T_GONE if p == "T" else B_GONE
            car_x = CARX if t < leave else lerp(CARX, -1700, smooth(clamp((t - leave) / 1.0)) ** 1.5)
        if car_x > -1600:
            B.car(st, d, X, z, car_x)
            d = ImageDraw.Draw(st)
        leave = T_GONE if p == "T" else B_GONE
        if T_RICH <= t < leave - 0.3:
            people.append((idle(X(CARX + 190), t, sc, 1), "rich", "smug", 1, 0))
            bubbles.append((T_ASK, T_ANS + 0.3, "COME WITH ME. I'LL MAKE YOU MY QUEEN.", "rich"))
    slot = lambda: int(planks(p, t)) * PWD - 44   # noqa
    # ---------------- the opening close-up: she jumps into his arms
    if t < T_WIDE0:
        pm = idle(X(160), t, sc, -1)
        ph_ = B.idle_pose(X(110), t, sc, 1, JOY, 0.9 + (t % 1.6))
        pm, ph_ = hug(pm, ph_, sc / S)
        people += [(pm, "man", "happy", -1, 0), (ph_, "her", "happy", 1, 0)]
    elif t < T_ANS:
        # he lays planks, she brings them from the pile; the car arrives; she turns, holding a few planks
        ph = planks(p, t) % 1.0
        people.append((lay(X(slot()), ph, sc), "man", "determined", 1, 0))
        if t < T_CAR:
            v = (t * 0.7) % 1.0
            if v < 0.5:
                people.append((carry(X(lerp(PILEX + 40, slot() - 150, v / 0.5)), t, sc, 1, 1.5), "her", "happy", 1, 2))
            else:
                people.append((walk(X(lerp(slot() - 150, PILEX + 40, (v - 0.5) / 0.5)), t * 1.5, sc, -1), "her", "happy", -1, 0))
        else:
            hx = lerp(80, 20, clamp((t - T_CAR) / 0.8))
            people.append((carry(X(hx), 0, sc, -1, 0.0), "her", "shocked" if t > T_ASK else "neutral", -1, 3))
    elif p == "T":
        # ---------------- TOP
        if t < T_GONE:      # she walks to the car and gets in
            u = clamp((t - T_ANS) / (T_GONE - 0.4 - T_ANS))
            if u < 1:
                people.append((walk(X(lerp(20, CARX + 120, u)), t, sc, -1), "her", "happy", -1, 0))
        if t < T_HALF + 1.4:          # he is out on the bridge, then turns: "WE'RE HALFWAY THERE!"
            f = 1 if t < T_HALF else -1
            people.append((idle(X(HALF * PWD - 60), t, sc, f), "man", "happy" if t < T_HALF + 0.8 else "sad", f, 0))
            bubbles.append((T_HALF, T_HALF + 1.4, "WE'RE HALFWAY THERE!", "man"))
        elif t < T_LOAD:              # walks back to the pile, alone
            u = clamp((t - T_HALF - 1.4) / (T_LOAD - T_HALF - 1.4))
            people.append((walk(X(lerp(HALF * PWD - 60, PILEX + 40, u)), t, sc, -1), "man", "sad", -1, 0))
        elif t < T_BREAK:             # carries a tall stack over his head out to the end
            u = clamp((t - T_LOAD) / (T_BREAK - T_LOAD))
            people.append((overhead(X(lerp(PILEX + 40, HALF * PWD - 10, u)), t, sc, 1), "man", "determined", 1, -6))
        elif t < T_CLIMB:             # the end gives way: he hangs under it, the stack held up on the deck, rain
            edge = (X(HALF * PWD - 4), FLOOR + 6)
            if t < T_BREAK + 0.4:
                u = (t - T_BREAK) / 0.4
                pp = overhead(X(HALF * PWD - 10), t, sc, 1)
                pp = {j: (x, y + 220 * (sc / S) * u * u) for j, (x, y) in pp.items()}
                people.append((pp, "man", "shocked", 1, 0))
            else:
                people.append((hanging(edge, sc, t), "man", "shocked" if t < T_BREAK + 1.4 else "cry", 1, 0))
            B.pile(d, X, z, 6, x=HALF * PWD - 40)
        elif t < T_KNEEL:
            edge = (X(HALF * PWD - 4), FLOOR + 6)
            people.append((climb(edge, sc, (t - T_CLIMB) / (T_KNEEL - T_CLIMB), lay(X(slot()), 0.5, sc)), "man", "determined", 1, 0))
            B.pile(d, X, z, 6, x=HALF * PWD - 40)
        elif t < T_FIN:               # kneels and finishes alone, from the stack
            people.append((lay(X(slot()), planks(p, t) % 1.0, sc), "man", "tired", 1, 0))
            left = max(0, 6 - int((planks(p, t) - HALF) / 2))
            B.pile(d, X, z, left, x=slot() - 90)
        elif t < T_TORCH:             # stands by the house; she comes back on a bicycle: "WAIT FOR ME!"
            f = 1 if t < T_WAIT else -1
            people.append((idle(X(GAP + 60), t, sc, f), "man", "neutral" if t < T_LOOK else "sad", f, 0))
        else:                         # kneels at the bridge end with a torch
            pp = lay(X(GAP + 40), 0.45, sc, -1)
            people.append((pp, "man", "sad", -1, 0))
            if t < T_FIRE + 0.6:
                hx, hy = pp["hl"]
                flames(st, [(hx, hy)], t, z, 0.8)
                d = ImageDraw.Draw(st)
        if t >= T_BIKE:               # her, alone, on a bicycle
            u = clamp((t - T_BIKE) / 1.4)
            bx = lerp(-700, -110, smooth(u))
            if u < 1:
                bike(d, X(bx), z)
                pp = seated(X(bx - 6), sc, 1)
                pp = {j: (x, y - 26 * z) for j, (x, y) in pp.items()}
                people.append((pp, "her", "neutral", 1, 0))
            else:
                bike(d, X(-170), z)
                people.append((idle(X(-60), t, sc, 1, SAD if t > T_DROP else IDLE, 1.0 + (t * 0.5) % 3 if t > T_DROP else None),
                               "her", "cry" if t > T_FIRE else "nervous", 1, 0))
                bubbles.append((T_WAIT, T_LOOK + 0.6, "WAIT FOR ME!", "her"))
    else:
        # ---------------- BOTTOM
        if t < B_GONE:
            people.append((idle(X(slot()), t, sc, -1), "man", "nervous", -1, 0))
            people.append((carry(X(20), 0, sc, -1, 0.0), "her", "determined", -1, 3))
            bubbles.append((T_ANS, B_GONE, "NO. I'M BUILDING WITH HIM.", "her"))
        elif t < B_SLIP or B_GO <= t < B_FIN:
            ph = planks(p, t) % 1.0
            people.append((lay(X(slot()), ph, sc), "man", "determined", 1, 0))
            v = (t * 0.8) % 1.0
            if v < 0.5:
                people.append((carry(X(lerp(PILEX + 40, slot() - 140, v / 0.5)), t, sc, 1, 1.5), "her", "happy", 1, 2))
            else:
                people.append((walk(X(lerp(slot() - 140, PILEX + 40, (v - 0.5) / 0.5)), t * 1.5, sc, -1), "her", "happy", -1, 0))
        elif t < B_SIT:          # he slips off the end; she grabs his hand: "I GOT YOU."
            xe2 = 16 * PWD
            hp_ = lay(X(xe2 - 46), 0.5, sc)
            hand = (max(hp_["hl"][0], hp_["hr"][0]) + 6 * z, FLOOR + 8 * z)
            if t < B_SLIP + 0.3:
                pp = lay(X(slot()), 0.3, sc)
                pp = {j: (x + 30 * z, y + 260 * z * ((t - B_SLIP) / 0.3) ** 2) for j, (x, y) in pp.items()}
                people.append((pp, "man", "shocked", 1, 0))
                people.append((walk(X(xe2 - 120), t, sc, 1), "her", "shocked", 1, 0))
            elif t < B_UP:
                people.append((hanging((hand[0], hand[1] + 30 * z), sc, t), "man", "shocked", 1, 0))
                pp = dict(hp_)
                pp["hr"] = (hand[0] - 4 * z, hand[1] + 24 * z)
                people.append((pp, "her", "determined", 1, 0))
                bubbles.append((B_SLIP + 0.4, B_UP, "I GOT YOU.", "her"))
            else:
                u = (t - B_UP) / (B_SIT - B_UP)
                people.append((climb((hand[0], hand[1] + 30 * z), sc, u, seated(X(xe2 - 10), sc, 1)), "man", "determined", 1, 0))
                people.append((hp_, "her", "happy", 1, 0))
        elif t < B_GO:           # they sit together a moment
            people.append((seated(X(16 * PWD - 10), sc, 1), "man", "happy", 1, 0))
            people.append((seated(X(16 * PWD - 90), sc, 1), "her", "happy", 1, 0))
        elif t < B_HUG:          # reached the house; she jumps into his arms, he cheers
            pm = idle(X(GAP + 110), t, sc, -1)
            if t < B_FIN + 1.2:
                ph_ = B.idle_pose(X(GAP + 60), t, sc, 1, JOY, 0.9 + (t % 1.6))
                pm, ph_ = hug(pm, ph_, sc / S)
            else:
                pm = B.idle_pose(X(GAP + 110), t, sc, -1, JOY, 0.9 + (t % 1.6)) if t < B_FIN + 2.4 else pm
                ph_ = idle(X(GAP + 60), t, sc, 1)
            people += [(pm, "man", "happy", -1, 0), (ph_, "her", "happy", 1, 0)]
        elif t < B_IN:           # they hold each other by the house, hearts
            pm = idle(X(GAP + 110), t, sc, -1)
            ph_ = idle(X(GAP + 66), t, sc, 1)
            if t < B_HUG + 4.0:
                pm, ph_ = hug(pm, ph_, sc / S)
            people += [(pm, "man", "happy", -1, 0), (ph_, "her", "happy", 1, 0)]
            hearts(st, X, z, t, B_HUG, GAP + 90)
            d = ImageDraw.Draw(st)
        elif t < B_WIN:          # they walk in together
            u = clamp((t - B_IN) / (B_WIN - B_IN))
            if u < 0.9:
                people += [(walk(X(lerp(GAP + 110, HOUSEX, u)), t, sc, 1), "man", "happy", 1, 0),
                           (walk(X(lerp(GAP + 66, HOUSEX - 20, u)), t, sc, 1), "her", "happy", 1, 0)]
        if t >= B_IN:
            hearts(st, X, z, t, B_IN, HOUSEX)
            d = ImageDraw.Draw(st)
    heads = {}
    for pts, kind, ex, f, held in people:
        B.person(st, pts, sc, kind, ex, t, f)
        heads[kind] = pts["head"]
        if held > 0:
            B.held_plank(ImageDraw.Draw(st), pts, sc / S, f, held)
        elif held < 0:       # a tall stack over the head
            dd = ImageDraw.Draw(st)
            hx = (pts["hl"][0] + pts["hr"][0]) / 2
            hy = min(pts["hl"][1], pts["hr"][1])
            for k in range(-held):
                rrect(dd, (hx - 40 * z, hy - (k + 1) * 10 * z, hx + 40 * z, hy - k * 10 * z), 2, (186, 140, 86, 255))
    im = st.resize((W, PANEL + EXT), Image.LANCZOS)
    # the hanging scenes: tilt the camera down under the bridge
    lift = 0.0
    if p == "T":
        lift = smooth(clamp((t - T_BREAK - 0.3) / 0.5)) * (1 - smooth(clamp((t - T_CLIMB - 0.4) / 0.6)))
    else:
        lift = smooth(clamp((t - B_SLIP - 0.25) / 0.4)) * (1 - smooth(clamp((t - B_UP - 0.2) / 0.5)))
    dy = int(330 * lift)
    im = im.crop((0, dy, W, dy + PANEL))
    im = post(im, p, t)
    if p == "T" and T_BREAK + 0.2 <= t < T_KNEEL + 0.4:
        B.rain(im, t, smooth(clamp((t - T_BREAK - 0.2) / 0.6)) * (1 - smooth(clamp((t - T_KNEEL) / 0.4))))
    dd = ImageDraw.Draw(im)
    col = (230, 80, 80) if p == "T" else GOLD
    PW.spaced(dd, W / 2, 30, "SHE TOOK THE EASY RIDE" if p == "T" else "SHE STAYED TO BUILD", font("InterDisplay-Bold.otf", 44), col + (255,), 6)
    lay_ = Image.new("RGBA", (W * K, PANEL * K), (0, 0, 0, 0))
    for t0, t1, s, who in bubbles:
        if who in heads:
            hx, hy = heads[who]
            R.bubble(lay_, t, t0, t1, s, min(W - 300, max(300, hx)), hy - dy - 60 * z, 28)
    im.alpha_composite(lay_.resize((W, PANEL), Image.LANCZOS))
    return im


_yy, _xx = np.mgrid[0:PANEL, 0:W].astype(np.float32)
VIG = np.clip(0.42 + 0.7 * np.exp(-(((_xx - 540) / 700) ** 2 + ((_yy - 520) / 560) ** 2)), 0, 1)[..., None]


def post(im, p, t):
    a = np.asarray(im.convert("RGB"), np.float32)
    # bloom: the bright parts (figures, lights) glow
    small = Image.fromarray(np.clip((a - 150) * 2.2, 0, 255).astype(np.uint8)).resize((W // 4, PANEL // 4), Image.BILINEAR)
    glow = np.asarray(small.filter(ImageFilter.GaussianBlur(6)).resize((W, PANEL), Image.BILINEAR), np.float32)
    a = a + glow * 0.55
    # dust motes drifting in the light cone
    rng = np.random.default_rng(9 if p == "T" else 10)
    xs, ys, sp = rng.uniform(300, 780, 40), rng.uniform(0, 640, 40), rng.uniform(6, 18, 40)
    for x, y, v in zip(xs, ys, sp):
        yy = int((y + t * v) % 640)
        xx = int(x + 10 * math.sin(t * 0.7 + y))
        a[max(0, yy - 1):yy + 2, max(0, xx - 1):xx + 2] += 60
    a *= VIG
    a += np.random.default_rng(int(t * 30) * 3 + (p == "B")).normal(0, 6, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def frame(t):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(panel("T", t), (0, 0))
    im.paste(panel("B", t), (0, H - PANEL))
    ImageDraw.Draw(im).rectangle((0, PANEL, W, H - PANEL), fill=(236, 230, 214, 255))
    return np.asarray(im.convert("RGB"))


SPEED = 1.15


def render(i):
    return frame(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Eternal Hope.mp3", 244.0


def audio():
    raw = _audio()
    idx = np.round(np.arange(0, len(raw), SPEED)).astype(int)
    return raw[idx[idx < len(raw)]]


def _audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - B_FIN, DUR), 0.0, 1.1, fin=0.3, fout=1.5)
    for p in ("T", "B"):      # a knock for every plank laid
        last = int(planks(p, 0))
        for i in range(int(DUR * FPS)):
            t = i / FPS
            k = int(planks(p, t))
            if k > last:
                mix_in(out, tone(420 if p == "B" else 300, 0.12, (1, 2.7), a=0.001, d=0.06), t, 0.06, 0.0)
                last = k
    eng = noise(1.6, 3, lo=40, hi=400)[:int(1.6 * SR)] * env(int(1.6 * SR), 0.4, 0.8)
    for at in (T_CAR, T_GONE, B_GONE):
        mix_in(out, eng, at, 0.25, 0.0)
    mix_in(out, tone(70, 0.5, (1, 0.5), a=0.001, d=0.3), T_BREAK, 0.5, 0.0)                # the deck gives way
    rn = noise(T_KNEEL - T_BREAK, 11, lo=1500, hi=9000)
    m = len(rn)
    mix_in(out, rn * np.clip(np.minimum(np.arange(m), m - np.arange(m)) / SR / 0.6, 0, 1), T_BREAK + 0.2, 0.07, 0.0)   # rain
    mix_in(out, tone(70, 0.4, (1, 0.5), a=0.001, d=0.2), B_SLIP + 0.2, 0.4, 0.0)
    fire = noise(DUR - T_FIRE, 13, lo=300, hi=4000)
    mix_in(out, fire * (np.random.default_rng(2).uniform(0.3, 1, len(fire)) ** 4), T_FIRE, 0.12, 0.0)
    mix_in(out, noise(1.2, 17, lo=60, hi=1200)[:int(1.2 * SR)] * env(int(1.2 * SR), 0.05, 0.9), T_DROP, 0.45, 0.0)   # it falls
    for k, mm in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((mm - 69) / 12), 0.7, (1, 2), a=0.002, d=0.6), B_FIN + k * 0.08, 0.06, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "bridge"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.6, 3.0, 5.8, 7.0, 8.4, 10.2, 13.0, 16.0, 20.9, 24.0, 27.0, 29.0, 30.4, 31.6,
                                                  33.0, 34.2, 35.8, 36.6]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "bridge", "stills2.png")
        sheet.save(p)
        print(p, DUR)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-tune", "grain",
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
