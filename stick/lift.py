#!/usr/bin/env python3
"""WHO IS ??? - the hold challenge on the rooftop. FEAR, EGO, ??? and ANGER hold a barbell overhead while the weight
climbs 60 -> 300 KG. EGO sees a crowd, adds plates, shows off, drops (CMU 90_18). FEAR imagines being crushed, drops
it and runs (09_01). ANGER screams, burns, breaks at 200 KG (69_70 crouch). ??? never moves: the bar bends, the
floor cracks, he holds. WHO IS ??? / COMMENT YOUR GUESS.
Legs: CMU 13_29 (squat depth = strain), stance from the capture, hands locked on the bar. Rooftop look from rooftop.py.

    python3 stick/lift.py --stills [t ...]   -> stick/lift/stills.png
    python3 stick/lift.py stick/who-is-it.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rooftop as RT  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, poly, rrect, figure, ik, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
SQ, KO, RUN, LAY = "013/13_29", "090/90_18", "009/09_01", "069/69_70"
LIFTERS = {   # x, body colour, label colour
    "FEAR": (-345.0, (170, 130, 245), (190, 160, 255)),
    "EGO": (-115.0, (245, 205, 70), (255, 214, 90)),
    "???": (115.0, (34, 34, 42), (200, 200, 210)),
    "ANGER": (345.0, (240, 85, 70), (255, 110, 90)),
}
ORDER = ["FEAR", "EGO", "???", "ANGER"]
FACE = -math.pi / 2
DROP = {"EGO": 10.4, "FEAR": 15.6, "ANGER": 27.2}
WKEYS = [(0, 60), (2.4, 70), (4.4, 80), (6.4, 90), (7.2, 100), (10.4, 110), (13.0, 120), (15.6, 140), (18.4, 150), (20.4, 160),
         (22.6, 180), (25.0, 190), (27.2, 200), (29.4, 220), (31.4, 250), (33.0, 280), (33.8, 300)]
DUR = 38.0
END = 34.6
LINES = [(0.0, "4 HOLDING. 1 WINS."), (2.4, "??? DIDN'T EVEN FLINCH."), (4.4, "EVERYONE ELSE IS SHAKING."),
         (6.4, "EGO SEES A CROWD."), (8.4, "EGO SHOWS OFF."), (10.4, "ONE DOWN. THREE LEFT."),
         (13.0, "FEAR THINKS THE WORST."), (15.6, "FEAR DROPS IT AND RUNS."), (18.4, "NOW IT'S ANGER VS ???"),
         (20.4, "THE LOUDER ANGER GETS..."), (22.6, "...THE QUIETER ??? GETS."), (25.0, "THE BARS START TO BEND."),
         (27.2, "AT 200 KG ANGER BREAKS."), (29.4, "??? STILL HOLDS."), (31.4, "NO ANGER. NO EGO. NO FEAR.")]


def weight(s):
    xs, ys = zip(*WKEYS)
    return float(np.interp(s, xs, ys))


def _adds():
    out, last = [], 60
    for i in range(int(DUR * 100)):
        t = i / 100
        w = int(float(np.interp(t, *zip(*WKEYS))) // 10 * 10)
        if w > last:
            out.append(t)
            last = w
    return out


ADDS = _adds()          # the moments a plate is added (+10 kg)


def _shift_adds():
    """keep every plate slam clear of a camera cut (else the whip-pan hides it)"""
    cuts = [0.0, 2.4, 4.4, 6.4, 12.0, 13.0, 17.6, 20.4, 22.6, 25.0, 29.4]
    out = []
    for a in ADDS:
        for c in cuts:
            if -0.2 < a - c < 0.6:
                a = c + 0.7
        out.append(a)
    return sorted(out)


ADDS = _shift_adds()


def wstep(s):
    """the weight as shown: it jumps 10 kg at a time"""
    return 60 + 10 * sum(1 for a in ADDS if a <= s)


def dip(s):
    """the bar (and the lifter) sinks when a plate lands, then pushes back up"""
    d = 0.0
    for a in ADDS:
        tau = s - a
        if 0 <= tau < 0.45:
            d = max(d, 18 * math.sin(math.pi * min(1, tau / 0.3)) * (1 - tau / 0.45) + (6 * math.exp(-tau * 10)))
    return d


def flash(st, cam, x, y, z, tau):
    """a plate slams on: a white flash at both ends + sparkle stars + dashes flying out"""
    if not (0 <= tau < 0.35):
        return
    a = 1 - tau / 0.35
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    for side in (-1, 1):
        cx, cy = cam.pt((x + side * 105, y, z))
        sz = cam.scale_at((x, y, z))
        r = (34 + 30 * tau) * sz
        gd.ellipse(((cx - r) * K, (cy - r * 1.3) * K, (cx + r) * K, (cy + r * 1.3) * K), fill=(200, 230, 255, int(220 * a)))
        for k in range(4):                         # sparkle stars
            q = k * math.pi / 2 + 0.4
            sx, sy = cx + 34 * sz * math.cos(q + side), cy - 50 * sz + 20 * sz * math.sin(q)
            L = 18 * sz * a
            gd.line([((sx - L) * K, sy * K), ((sx + L) * K, sy * K)], fill=(255, 255, 255, int(255 * a)), width=int(3 * K))
            gd.line([(sx * K, (sy - L) * K), (sx * K, (sy + L) * K)], fill=(255, 255, 255, int(255 * a)), width=int(3 * K))
        for k in range(6):                         # dashes flying up and out
            q = -math.pi / 2 + side * (0.3 + k * 0.18)
            d0, d1 = (70 + 160 * tau) * sz, (100 + 230 * tau) * sz
            gd.line([((cx + d0 * math.cos(q)) * K, (cy + d0 * math.sin(q)) * K), ((cx + d1 * math.cos(q)) * K, (cy + d1 * math.sin(q)) * K)],
                    fill=(230, 235, 250, int(230 * a)), width=int(4 * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * K)))
    st.alpha_composite(g)


def holding(s):
    return 4 - sum(1 for v in DROP.values() if s >= v)


def ego_plates(s):
    return 2 if s >= 7.2 else 0


def strain(nm, s):
    w = weight(s)
    if nm == "???":
        return 0.12 + 0.25 * clamp((w - 150) / 150)
    if nm == "EGO":
        return 0.25 + 0.75 * clamp((s - 7.4) / 3.0)
    if nm == "FEAR":
        return 0.45 + 0.55 * clamp((s - 11.0) / 4.6)
    return 0.3 + 0.7 * clamp((s - 18.4) / 8.8)


# ---------------------------------------------------------------- the hold pose (capture legs, hands locked on the bar)
def hold(nm, s, x):
    st_ = strain(nm, s)
    sh = (2.0 + 9.0 * st_ ** 1.5) if nm != "???" else 0.6
    p = pose3(SQ, 31.9 + 0.5 * st_, (x, 0.0), FACE, S)
    low = min(p["fl"][1], p["fr"][1])
    p = {j: q - np.array([0, low - 4, 0]) for j, q in p.items()}
    for j, dx in (("kl", -24), ("fl", -30), ("kr", 24), ("fr", 30)):      # a lifter's stance
        p[j] = p[j] + np.array([dx * S, 0, 0])
    hip = p["hip"]
    tr = sh * math.sin(s * 37 + x)
    neck = hip + np.array([tr * 0.3, 104 * S, 0])
    p["neck"] = neck
    p["head"] = neck + np.array([tr * 0.2, 44 * S, -4])
    up_ = 128 * S * (1 - 0.12 * st_)              # long arms locked out well above the head (like the reference)
    bar_y = neck[1] + up_ + tr * 0.4
    for side, sx in (("l", -1), ("r", 1)):
        hand = np.array([x + sx * 52 * S + tr, bar_y, -6.0])
        p["h" + side] = hand
        e2 = ik((neck[0], -neck[1]), (hand[0], -hand[1]), 68 * S, 66 * S, -sx)
        p["e" + side] = np.array([e2[0], -e2[1], -3.0])
    return p, bar_y, tr


# ---------------------------------------------------------------- drawing
def _ring(cam, xp, y, z, r, n=28):
    return [cam.pt((xp, y + r * math.cos(q), z + r * math.sin(q))) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def plate(d, cam, xp, y, z, r, th, col, outward):
    """a real disc: back face, the rim band, the visible face with rings + hub, a black outline"""
    a = _ring(cam, xp - th / 2, y, z, r)
    b = _ring(cam, xp + th / 2, y, z, r)
    near, far = (a, b) if cam.depth((xp - th / 2, y, z)) < cam.depth((xp + th / 2, y, z)) else (b, a)
    dark = tuple(int(c * 0.45) for c in col)
    hull = far + near
    pts = np.array(hull)
    # band: the convex hull of both rims (painted dark), then the near face
    from math import atan2
    cxm, cym = pts[:, 0].mean(), pts[:, 1].mean()
    hull = sorted(hull, key=lambda p: atan2(p[1] - cym, p[0] - cxm))
    poly(d, hull, (14, 16, 22, 255))
    poly(d, [(x_, y_) for x_, y_ in far], dark + (255,))
    for k in range(len(near)):                     # the rim band: dark ridged edge
        p0, p1, q0 = near[k], near[(k + 1) % len(near)], far[k]
        poly(d, [p0, p1, far[(k + 1) % len(near)], q0], tuple(int(c * (0.55 + 0.12 * (k % 2))) for c in col) + (255,))
    poly(d, near, col + (255,))
    inner = _ring(cam, xp + (-th / 2 if near is a else th / 2), y, z, r * 0.78)
    line(d, inner + [inner[0]], tuple(int(c * 0.7) for c in col) + (255,), 2)
    hub = _ring(cam, xp + (-th / 2 if near is a else th / 2), y, z, r * 0.24, 16)
    poly(d, hub, (30, 32, 40, 255))
    line(d, near + [near[0]], (10, 10, 14, 255), 3)
    hi = _ring(cam, xp + (-th / 2 if near is a else th / 2), y + r * 0.05, z - r * 0.05, r * 0.9, 28)[3:9]
    line(d, hi, (255, 255, 255, 130), 3)


def bar(st, cam, x, y, z, w, extra=0, tr=0.0, bend=0.0, tilt=0.0):
    if min(cam.depth((x - 130, y, z)), cam.depth((x + 130, y, z))) < 160:
        return
    sx = [cam.pt((x + u * 130, y, z))[0] for u in (-1, 1)]
    if max(sx) < -300 or min(sx) > W + 300:
        return
    d = ImageDraw.Draw(st)
    L = 130.0
    n = 1 + int((w - 60) / 35) + extra
    yb = lambda u: y - bend * 38 * u * u + tilt * 30 * u      # noqa
    # the shaft: black outline under a steel bar, knurl marks
    pts = [cam.pt((x + u * L + tr, yb(u), z)) for u in np.linspace(-1, 1, 25)]
    line(d, pts, (10, 10, 14, 255), 12)
    line(d, pts, (196, 200, 212, 255), 7)
    line(d, [(p[0], p[1] - 2) for p in pts], (240, 242, 248, 255), 2)
    # plates (inner = biggest), collars, sleeve ends
    order = []
    for side in (-1, 1):
        u0 = side * 0.56
        cx_, cy_ = cam.pt((x + u0 * L + tr, yb(u0), z))
        order.append(("collar", side, u0))
        for k in range(n):
            u = side * (0.6 + k * 0.07)
            if abs(u) > 0.97:
                break
            r = 50 - 3 * k
            gold = extra and k >= n - extra
            order.append(("plate", side, u, r, (240, 190, 50) if gold else (44, 116, 245)))
    # far side first
    order.sort(key=lambda o: -cam.depth((x + o[2] * L, y, z)))
    for o in order:
        u = o[2]
        xp = x + u * L + tr
        if o[0] == "collar":
            plate(d, cam, xp, yb(u), z, 11, 6, (120, 124, 136), 1)
        else:
            plate(d, cam, xp, yb(u), z, o[3], 8, o[4], o[1])
    for side in (-1, 1):
        e0, e1 = cam.pt((x + side * L * 0.97 + tr, yb(side * 0.97), z)), cam.pt((x + side * L * 1.08 + tr, yb(side * 1.08), z))
        line(d, [e0, e1], (10, 10, 14, 255), 11)
        line(d, [e0, e1], (215, 218, 228, 255), 6)


def flames(st, sp, z, col, amt, t):
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    hx, hy = sp["hip"]
    fy = max(sp["fl"][1], sp["fr"][1]) + 6 * z
    rng = np.random.default_rng(int(t * 24))
    for k in range(34):
        u = rng.uniform(-1, 1)
        bx = hx + u * 95 * z
        L = rng.uniform(140, 420) * z * (1 - 0.55 * abs(u))
        w_ = rng.uniform(5, 13) * z
        c_ = [col, tuple(min(255, int(c * 0.6 + 110)) for c in col), (255, 255, 255)][int(rng.uniform(0, 3))]
        gd.polygon([((bx - w_) * K, fy * K), ((bx + w_) * K, fy * K), ((bx + rng.uniform(-6, 6) * z) * K, (fy - L) * K)], c_ + (int(190 * amt),))
    g2 = g.filter(ImageFilter.GaussianBlur(10 * K))
    st.alpha_composite(g2)
    st.alpha_composite(g)


def lifter(st, cam, nm, p, expr, t, aura=0.0, glow=0.0, strain_=0.0):
    xs = [cam.pt(q)[0] for q in p.values()]
    if min(cam.depth(q) for q in p.values()) < 160 or max(xs) < -400 or min(xs) > W + 400:     # behind the lens / far off screen
        return cam.pose(p), 0.0
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    z = sc / S
    x, body, lab = LIFTERS[nm]
    if aura > 0:      # a pulsing red ring behind him + flames from the floor
        g = RT.glow_layer(st.size)
        hx, hy = sp["neck"]
        for k in range(2):
            ph = (t * 1.3 + k * 0.5) % 1.0
            r = (120 + 120 * ph) * z
            ImageDraw.Draw(g).ellipse(((hx - r) * K, (hy - r) * K, (hx + r) * K, (hy + r) * K), outline=(255, 40, 40, int(200 * aura * (1 - ph))),
                                      width=int(8 * z * K))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * K)))
        st.alpha_composite(g)
        import auras
        auras.lightning(st, sp, z, t, (255, 50, 50), aura)
    if glow > 0:
        g = RT.glow_layer(st.size)
        hx, hy = sp["neck"]
        ImageDraw.Draw(g).ellipse(((hx - 170 * z) * K, (hy - 230 * z) * K, (hx + 170 * z) * K, (hy + 260 * z) * K), (200, 220, 255, int(70 * glow)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    figure(st, sp, sc, light=(0.4, -0.9), body=body)
    d = ImageDraw.Draw(st)
    if nm == "???":          # no face, just two white eyes
        hx, hy = sp["head"]
        for s_ in (-1, 1):
            ell(d, hx + s_ * 9 * z, hy + 2 * z, 4.5 * z, 5.5 * z, (245, 245, 250, 255))
    else:
        face(d, sp, expr, 1, t)
    for f_ in ("fl", "fr"):          # shoes
        fx, fy = sp[f_]
        ell(d, fx, fy - 2 * z, 17 * z, 9 * z, (10, 10, 14, 255))
        ell(d, fx, fy - 3 * z, 15 * z, 7 * z, (190, 192, 204, 255))
    for h_ in ("hl", "hr"):          # fists around the bar
        hx, hy = sp[h_]
        ell(d, hx, hy, 12 * z, 12 * z, (10, 10, 14, 255))
        ell(d, hx, hy, 10 * z, 10 * z, body + (255,))
    if nm == "ANGER" and aura > 0.3:        # glowing veins
        g = RT.glow_layer(st.size)
        gd = ImageDraw.Draw(g)
        for a, b in (("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("neck", "hip")):
            p0, p1 = sp[a], sp[b]
            pts = [((lerp(p0[0], p1[0], k) + 4 * z * math.sin(k * 11 + t * 6)) * K, lerp(p0[1], p1[1], k) * K) for k in np.linspace(0.08, 0.92, 9)]
            gd.line(pts, fill=(255, 40, 30, 255), width=int(3 * z * K))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(5 * K)))
        st.alpha_composite(g)
    if strain_ > 0.5:                # sweat drops flying off the head
        hx, hy = sp["head"]
        rng = np.random.default_rng(len(nm))
        for k in range(6):
            ph = (t * 1.6 + k / 6) % 1.0
            sx = rng.choice([-1, 1])
            px = hx + sx * (20 + 90 * ph) * z
            py = hy - 20 * z - 60 * ph * z + 160 * ph * ph * z
            ell(d, px, py, 4 * z, 6 * z, (150, 200, 255, int(230 * (1 - ph))))
    if strain_ > 0.35:               # strain dashes above the bar ends
        hx, hy = sp["head"]
        rng = np.random.default_rng(int(t * 8) + len(nm))
        for k in range(5):
            px = hx + rng.uniform(-150, 150) * z
            py = hy - rng.uniform(70, 150) * z
            line(d, [(px, py), (px + rng.uniform(-8, 8) * z, py - 18 * z)], (200, 200, 210, int(200 * strain_)), 3)
    return sp, sc


def spotlight(st, cam, x, amt, col=(255, 240, 220)):
    if amt <= 0:
        return
    q = 4                                     # drawn at 1/4 size (it is blurred anyway)
    g = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    bx, by = cam.pt((x, 0, 0))
    tx, ty = cam.pt((x, 900, 0))
    sz = cam.scale_at((x, 0, 0))
    k = K / q
    gd.polygon([((tx - 30 * sz) * k, ty * k), ((tx + 30 * sz) * k, ty * k), ((bx + 170 * sz) * k, by * k), ((bx - 170 * sz) * k, by * k)],
               col + (int(46 * min(1, amt)),))
    gd.ellipse(((bx - 190 * sz) * k, (by - 40 * sz) * k, (bx + 190 * sz) * k, (by + 40 * sz) * k), col + (int(70 * min(1.5, amt)),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(18 * k)).resize(st.size, Image.BILINEAR))


def roof(st, cam, s):
    d = ImageDraw.Draw(st)
    P = cam.pt
    E = 900
    poly(d, [P((-E, 0, -E)), P((E, 0, -E)), P((E, 0, E)), P((-E, 0, E))], (24, 24, 32, 255))
    for v in range(-E, E + 1, 150):
        line(d, [P((v, 0, -E)), P((v, 0, E))], (32, 32, 42, 255), 2)
        line(d, [P((-E, 0, v)), P((E, 0, v))], (32, 32, 42, 255), 2)
    for nm in ORDER:      # platforms
        x = LIFTERS[nm][0]
        RT.cube(d, cam, x - 100, x + 100, -1, 6, -70, 70, (70, 52, 38))
        line(d, [P((x - 100, 6, -70)), P((x + 100, 6, -70))], (120, 90, 60, 255), 2)


def cracks(st, cam, x, amt):
    if amt <= 0:
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(4)
    for k in range(16):
        q = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(60, 240) * amt
        pts = [cam.pt((x, 7, 0))]
        px, pz = x, 0.0
        for j in range(4):
            px += L / 4 * math.cos(q + rng.uniform(-0.4, 0.4))
            pz += L / 4 * math.sin(q + rng.uniform(-0.4, 0.4))
            pts.append(cam.pt((px, 7, pz)))
        line(d, pts, (10, 10, 14, 255), 3)
        line(d, [(a + 1, b + 1) for a, b in pts], (200, 210, 255, int(120 * amt)), 1)


def dust(st, cam, x, tau):
    if not (0 <= tau < 1.0):
        return
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    rng = np.random.default_rng(abs(int(x)) % 97 + 3)
    for k in range(16):
        q = rng.uniform(0, 2 * math.pi)
        r = (40 + 300 * tau) * rng.uniform(0.6, 1.2)
        px, py = cam.pt((x + r * math.cos(q), 10 + 60 * tau * rng.uniform(0.3, 1.2), r * math.sin(q) * 0.6))
        rr = (30 + 60 * tau) * cam.scale_at((x, 0, 0))
        gd.ellipse(((px - rr) * K, (py - rr * 0.6) * K, (px + rr) * K, (py + rr * 0.6) * K), (210, 210, 225, int(110 * (1 - tau))))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(8 * K)))


def sparks(st, cam, pos, tau, n=36, seed=0):
    if not (0 <= tau < 0.6):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        v = rng.normal(0, 1, 3)
        v[1] = abs(v[1])
        v = v / (np.linalg.norm(v) + 1e-9) * rng.uniform(300, 900)
        p0 = np.array(pos) + v * tau + np.array([0, -900 * tau * tau, 0])
        p1 = np.array(pos) + v * max(0, tau - 0.03)
        line(d, [cam.pt(p0), cam.pt(p1)], (255, 200, 90, int(255 * (1 - tau / 0.6))), 3)


def ring(st, cam, x, tau):
    if not (0 <= tau < 0.5):
        return
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    r = 40 + 600 * tau
    pts = [cam.pt((x + r * math.cos(q), 8, r * math.sin(q))) for q in np.linspace(0, 2 * math.pi, 40)]
    gd.line([(a * K, b * K) for a, b in pts + [pts[0]]], fill=(255, 255, 255, int(255 * (1 - tau / 0.5))), width=int(8 * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(2 * K)))
    st.alpha_composite(g)


# ---------------------------------------------------------------- the camera (story time)
SHOTS = [(0.0, "wide"), (2.4, "???"), (4.4, ("FEAR", "EGO")), (6.4, "EGO"), (12.0, "wide"), (13.0, "FEAR"), (17.6, "wide"),
         (20.4, "ANGER"), (22.6, "???"), (25.0, ("???", "ANGER")), (29.4, "???"), (END, "end")]
SLOWS = [(v - 0.05, 0.7, 0.3) for v in sorted(DROP.values())]


def shot_target(sh, s):
    if sh == "wide":
        return (0.0, 160, 0.0), 1450, 0.18
    if sh == "end":
        return (LIFTERS["???"][0], 200, 0.0), 640, 0.3
    if isinstance(sh, tuple):
        xs = [LIFTERS[n][0] for n in sh]
        return (sum(xs) / 2, 175, 0.0), 860, 0.25
    return (LIFTERS[sh][0], 185, 0.0), 540, 0.32


def camera(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    tgt, dist, yaw = shot_target(SHOTS[i][1], s)
    if i > 0:
        t0 = SHOTS[i][0]
        ptgt, pdist, pyaw = shot_target(SHOTS[i - 1][1], s)
        k = smooth(clamp((s - t0) / 0.5))
        tgt = tuple(lerp(a, b, k) for a, b in zip(ptgt, tgt))
        dist, yaw = lerp(pdist, dist, k), lerp(pyaw, yaw, k)
        dist *= 1 - 0.06 * smooth(clamp((s - t0) / 4.0))
    yaw += 0.08 * math.sin(s * 0.5)
    for nm, td in DROP.items():          # orbit around every drop
        if td - 0.05 <= s < td + 1.1:
            k = smooth(clamp((s - td + 0.05) / 1.0))
            tgt = (LIFTERS[nm][0], 150, 0.0)
            dist = 820
            yaw = 0.55 * math.sin(math.pi * k) + 2 * math.pi * k * 0 + (k * 1.6 - 0.8) * 0.0
            yaw = -0.9 + 1.8 * k
    shake = 0.0
    for td in DROP.values():
        if 0.2 <= s - td < 0.6:
            shake = 1 - (s - td - 0.2) / 0.4
    if s >= 29.4:
        shake = max(shake, 0.25 * smooth(clamp((s - 29.4) / 4)))
    return PCam(tgt, yaw, 0.12, dist, 1500, W, H, 0.52), shake


# ---------------------------------------------------------------- the frame
def frame_story(s):
    cam, shake = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    RT.sky_and_city(st, cam, s)
    RT.billboards(st, cam, s, f"{wstep(s)} KG", "???" if s > 29 else "EGO")
    roof(st, cam, s)
    w = weight(s)
    for nm in ORDER:
        x = LIFTERS[nm][0]
        on = 1.0 if s < DROP.get(nm, 99) else 0.25
        if nm == "???":
            on = 1.0 + 0.6 * smooth(clamp((s - 29.4) / 2))
        spotlight(st, cam, x, on)
    cracks(st, cam, LIFTERS["???"][0], smooth(clamp((s - 24.0) / 9.0)))
    RT.smoke(st, cam, s)
    tags = []
    for nm in ORDER:
        x = LIFTERS[nm][0]
        td = DROP.get(nm, 99)
        p, by, tr = hold(nm, min(s, td), x)
        expr = {"FEAR": "nervous", "EGO": "smug", "ANGER": "angry"}.get(nm, "neutral")
        if nm == "EGO" and s > 8.6:
            expr = "nervous"
        aura = smooth(clamp((s - 20.4) / 0.6)) if nm == "ANGER" and s < td + 0.3 else 0.0
        glow = 0.6 * smooth(clamp((s - 29.4) / 2)) if nm == "???" else 0.0
        bx, bz = x, -6.0
        if s < td:                        # a plate lands: everything above the knees sinks, then pushes back
            dp_ = dip(s)
            for j in ("hip", "neck", "head", "el", "hl", "er", "hr"):
                p[j] = p[j] - np.array([0, dp_, 0])
            for j in ("kl", "kr"):
                p[j] = p[j] - np.array([0, dp_ * 0.45, 0])
            by -= dp_
        bend = clamp((w - 140) / 160) * (1.0 if nm == "???" else 0.6)
        tilt = 0.0
        if s >= td:                       # the drop
            v = s - td
            y0 = by
            if nm == "EGO":
                q = pose3(KO, lerp(0.7, 1.45, clamp(v / 0.7)), (x + 40 * clamp(v / 0.7), 0.0), 0.3, S)
                expr = "shocked"
            elif nm == "FEAR":
                if v < 0.5:
                    q = pose3(SQ, 32.3, (x, 0.0), FACE, S)
                else:
                    rx = x - 520 * min(v - 0.5, 2.5)          # gone off the roof after that
                    q = pose3(RUN, 0.3 + ((rx / 300) % 1.0) * 0.742, (rx, 40.0), math.pi, S)
                expr = "shocked"
            else:
                q = pose3(LAY, lerp(2.5, 3.3, clamp(v / 0.6)), (x, 0.0), FACE, S)
                expr = "sad"
            low = min(q["fl"][1], q["fr"][1], q["hip"][1] - 30)
            q = {j: a - np.array([0, max(0, low - 4) * (nm != "EGO"), 0]) for j, a in q.items()}
            p = blend3(p, q, smooth(clamp(v / 0.15)))
            fall = clamp(v / 0.42)
            by = max(48.0, y0 - (y0 - 48) * fall * fall)
            bz = -6 - 60 * fall
            tilt = (0.6 if nm != "FEAR" else -0.5) * smooth(clamp(v / 0.42)) * (1 - 0.6 * clamp((v - 0.42) / 0.2))
            tr = 0.0
            bend = 0.0
            if 0.42 <= v < 0.55:
                by += 14 * math.sin((v - 0.42) / 0.13 * math.pi)
        if nm == "FEAR" and s >= td + 3.0:
            bar(st, cam, bx, 48.0, -66.0, wstep(td), 0, 0, 0, 0.24)
            tags.append((nm, cam.pose(p), False))
            continue
        sp, sc = lifter(st, cam, nm, p, expr, s, aura, glow, strain(nm, s) if s < td else 0.0)
        bar(st, cam, bx, by, bz, wstep(s) if s < td else wstep(td), ego_plates(s) if nm == "EGO" else 0, tr, bend, tilt)
        if s < td:
            for a_ in ADDS:
                flash(st, cam, bx, by, bz, s - a_)
        if s >= td:
            v = s - td
            ring(st, cam, x, v - 0.42)
            sparks(st, cam, (x, 50, -60), v - 0.42, 40, abs(int(x)))
            dust(st, cam, x, v - 0.42)
        tags.append((nm, sp, s < td))
    im = RT.post(st.resize((W, H), Image.LANCZOS))
    # grey hit frame + white flash on drops
    for td in DROP.values():
        tau = s - td - 0.42
        if 0 <= tau < 0.25:
            a = np.asarray(im.convert("RGB"), np.float32)
            g_ = np.clip((a.mean(axis=2, keepdims=True) - 128) * 1.35 + 128, 0, 255)
            k = 1 - tau / 0.25
            im = Image.fromarray(np.clip(a * (1 - k) + g_ * k, 0, 255).astype(np.uint8)).convert("RGBA")
            if tau < 0.08:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(170 * (1 - tau / 0.08)))))
    if shake > 0:
        im = Image.fromarray(np.roll(np.asarray(im), (int(shake * 10 * math.sin(s * 91)), int(shake * 10 * math.cos(s * 77))), axis=(0, 1)))
    d = ImageDraw.Draw(im)
    # crowd phones for EGO
    if 6.4 <= s < 10.4:
        rng = np.random.default_rng(2)
        for k in range(14):
            x = 40 + k * 76 + rng.uniform(-10, 10)
            d.ellipse((x - 34, 1790, x + 34, 1900), fill=(8, 8, 12, 255))
            if (int(s * 6) + k) % 4 == 0:
                d.rounded_rectangle((x + 10, 1720, x + 30, 1758), 4, fill=(255, 255, 255, 255))
                g = Image.new("RGBA", im.size, (0, 0, 0, 0))
                ImageDraw.Draw(g).ellipse((x - 40, 1690, x + 80, 1790), fill=(255, 255, 255, 90))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
                d = ImageDraw.Draw(im)
    # name tags under the platforms
    for nm, sp, alive in tags:
        fx = (sp["fl"][0] + sp["fr"][0]) / 2
        fy = max(sp["fl"][1], sp["fr"][1]) + 40
        if 0 < fx < W and fy < H - 60 and s < END:
            col = LIFTERS[nm][2] if alive else (110, 110, 120)
            PW.spaced(d, fx, fy, nm, font("InterDisplay-Bold.otf", 30), col + (255,), 4)
    # bubbles
    lay = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    heads = {nm: sp["head"] for nm, sp, a in tags}
    for t0, t1, txt, who in ((7.2, 8.4, "MORE!", "EGO"), (8.6, 10.2, "LOOK AT ME!", "EGO"), (13.2, 14.4, "WHAT IF IT CRUSHES ME?", "FEAR"),
                             (20.6, 22.2, "AAAARGH!", "ANGER")):
        hx, hy = heads[who]
        R.bubble(lay, s, t0, t1, txt, min(W - 450, max(450, hx)), hy - 90, 58)
    im.alpha_composite(lay.resize((W, H), Image.LANCZOS))
    if 14.4 <= s < 15.6:          # FEAR imagines himself crushed under the bar
        hx, hy = heads["FEAR"]
        cx, cy = min(W - 200, max(200, hx)), max(330, hy - 260)
        a = int(255 * smooth(prog(s, 14.4, 14.6)))
        d.rounded_rectangle((cx - 170, cy - 110, cx + 170, cy + 110), 18, fill=(250, 250, 252, a))
        d.line([(cx - 130, cy + 70), (cx + 130, cy + 70)], fill=(40, 40, 48, a), width=4)
        d.line([(cx - 90, cy + 66), (cx + 50, cy + 66)], fill=(170, 130, 245, a), width=12)
        d.ellipse((cx - 112, cy + 50, cx - 80, cy + 82), fill=(170, 130, 245, a))
        d.line([(cx - 120, cy + 48), (cx + 120, cy + 48)], fill=(150, 150, 160, a), width=7)
        for sx in (-1, 1):
            d.rounded_rectangle((cx + sx * 100 - 9, cy - 10, cx + sx * 100 + 9, cy + 66), 4, fill=(40, 110, 240, a))
        for k in range(6):
            d.line([(cx - 40 + k * 16, cy + 22), (cx - 30 + k * 16, cy + 36)], fill=(200, 40, 40, a), width=3)
        PW.spaced(d, cx, cy - 96, "!!!", font("InterDisplay-Bold.otf", 40), (200, 40, 40, a), 4)
    # HUD: weight + holding + the line
    if s < END:
        d.rounded_rectangle((W / 2 - 170, 90, W / 2 + 170, 236), 22, fill=(10, 10, 16, 230), outline=(255, 255, 255, 60), width=2)
        pop = max([1 - (s - a_) / 0.2 for a_ in ADDS if 0 <= s - a_ < 0.2] + [0])
        PW.spaced(d, W / 2, 100 - 6 * pop, f"{wstep(s)} KG", font("InterDisplay-Bold.otf", int(84 + 18 * pop)), (255, 255, 255 - int(80 * pop), 255), 4)
        PW.spaced(d, W / 2, 196, f"{holding(s)} HOLDING", font("Inter-SemiBold.otf", 26), (200, 205, 220, 255), 6)
        ln = [l for t0, l in LINES if s >= t0][-1]
        t0 = [t0 for t0, l in LINES if s >= t0][-1]
        a = smooth(prog(s, t0, t0 + 0.2))
        for word, col in (("EGO", LIFTERS["EGO"][2]), ("FEAR", LIFTERS["FEAR"][2]), ("ANGER", LIFTERS["ANGER"][2])):
            pass
        PW.spaced(d, W / 2, 268, ln, font("InterDisplay-Bold.otf", 46), (255, 255, 255, int(255 * a)), 4)
    else:
        v = s - END
        text(im, W / 2, 230, "WHO IS ???", 120, a=smooth(prog(v, 0.1, 0.4)))
        text(im, W / 2, 380, "COMMENT YOUR GUESS.", 58, col=GOLD, a=smooth(prog(v, 0.7, 1.0)))
    for t0, _ in SHOTS[1:]:
        if abs(s - t0) < 0.1 and t0 not in DROP.values():
            im = whip(im, 1 - abs(s - t0) / 0.1)
    return np.asarray(im.convert("RGB"))


def story_time(v):
    s, tt = 0.0, 0.0
    for a, L, sp in SLOWS:
        if v <= tt + (a - s):
            return s + (v - tt)
        tt += a - s
        s = a
        if v <= tt + L / sp:
            return s + (v - tt) * sp
        tt += L / sp
        s = a + L
    return s + (v - tt)


VDUR = DUR + sum(L / sp - L for a, L, sp in SLOWS)
NF = int(round(VDUR * FPS))


def v_of(s):
    lo, hi = 0.0, VDUR
    for _ in range(40):
        m = (lo + hi) / 2
        if story_time(m) < s:
            lo = m
        else:
            hi = m
    return lo


def render(i):
    return frame_story(story_time(i / FPS)).tobytes()


MUSIC, HIT = "The Escalation.mp3", 308.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - v_of(END), VDUR), 0.0, 1.1, fin=0.05, fout=0.8)
    for a_ in ADDS:                            # a heavy clank + thud for every plate
        at = v_of(a_)
        mix_in(out, tone(1100, 0.3, (1, 2.4, 5.1), a=0.001, d=0.2), at, 0.08, 0.0)
        mix_in(out, tone(70, 0.3, (1, 0.5), a=0.001, d=0.18), at, 0.35, 0.0)
    for nm, td in DROP.items():
        at = v_of(td + 0.42)
        mix_in(out, noise(1.0, 5, lo=60, hi=7000)[:SR] * env(SR, 0.002, 0.8), at, 0.8, 0.0)
        mix_in(out, tone(45, 1.0, (1, 0.5), a=0.001, d=0.8), at, 0.7, 0.0)
        for k in range(6):
            mix_in(out, tone(900 + 230 * k, 0.4, (1, 2.7), a=0.001, d=0.3), at + 0.05 + k * 0.06, 0.05, 0.0)
    for k in range(int((END - 22.6) / 0.85)):  # heartbeat on ??? from 22.6
        at = v_of(22.6 + k * 0.85)
        mix_in(out, tone(55, 0.18, (1,), a=0.002, d=0.12), at, 0.35, 0.0)
        mix_in(out, tone(50, 0.18, (1,), a=0.002, d=0.12), at + 0.18, 0.25, 0.0)
    mix_in(out, noise(1.2, 11, lo=200, hi=3000)[:int(1.2 * SR)] * env(int(1.2 * SR), 0.05, 0.6), v_of(20.6), 0.25, 0.0)   # the scream
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "lift"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.8, 3.0, 5.0, 7.6, 9.4, 10.9, 12.4, 14.8, 16.4, 19.0, 21.0, 23.4, 26.0, 27.7,
                                                  30.0, 32.4, 35.0, 37.0]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "lift", "stills.png")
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
