#!/usr/bin/env python3
"""EGO VS EVERYONE - on the rooftop arena (rooftop.py). Real boxing capture (CMU 13_17), knockouts (90_18),
hype jumps (79_69), walk-in (07_01). EGO drops LAZINESS in 0.3 s, MOTIVATION (hype has no defense), TALENT
(natural gift? not enough). Then DISCIPLINE takes EGO's 100% power with 0% damage and drops him: 3-1, first loss.
OBSESSION walks in: "IT'S NOT OVER." "MY TURN." - "I DON'T FEEL PAIN." vs "I DON'T MISS A ROUND." - the clash, white.
Effects: impact shockwaves + sparks + camera shake, hit-stop slow motion and a 360 orbit on every knockout, auras.

    python3 stick/egofight.py --stills [t ...]   -> stick/rooftop/stills.png
    python3 stick/egofight.py stick/ego-vs-everyone.mp4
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
import fight as F  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
DECK = RT.DECK
XL, XR = -95.0, 95.0
STANCE, KO, JOY, WALK = F.STANCE, F.KO, "079/79_69", "007/07_01"
PD = F.PDUR

# ---------------------------------------------------------------- the bouts (story time)
# events: (t, side, kind)  kind = ("J", i) jab | ("P", i) power | "hype" | "walk"
BOUTS = [
    {"name": "LAZINESS", "t0": 2.0, "len": 1.9, "ev": [(0.5, "L", ("P", 0))], "ko": "R", "line": "0.3 SECONDS."},
    {"name": "MOTIVATION", "t0": 3.9, "len": 3.0, "ev": [(0.1, "R", "hype"), (1.3, "L", ("J", 0)), (1.7, "L", ("P", 1))], "ko": "R",
     "line": "HYPE HAS NO DEFENSE."},
    {"name": "TALENT", "t0": 6.9, "len": 3.2, "ev": [(0.2, "R", ("J", 0)), (0.55, "R", ("J", 2)), (0.95, "L", ("J", 1)), (1.3, "R", ("J", 3)),
                                                    (1.75, "L", ("P", 2))], "ko": "R", "line": "NATURAL GIFT? NOT ENOUGH."},
    {"name": "DISCIPLINE", "t0": 10.1, "len": 6.4, "ev": [(0.6, "L", ("P", 0)), (1.25, "L", ("P", 1)), (1.9, "L", ("P", 2)), (2.55, "L", ("P", 0)),
                                                         (3.6, "R", ("P", 1))], "ko": "L", "absorb": True,
     "lines": [(0.0, "100% POWER."), (2.0, "0% DAMAGE."), (4.3, "STAY DOWN.")]},
    {"name": "OBSESSION", "t0": 16.5, "len": 10.0, "final": True},
]
DUR = 26.8
SLOWS = []        # (story t0, story length, speed) hit-stops
for b in BOUTS:
    if "ev" in b:
        hits = [b["t0"] + t + PD * (F.punch_kind(k)[1] - F.punch_kind(k)[0]) / (F.punch_kind(k)[2] - F.punch_kind(k)[0])
                for t, sd, k in b["ev"] if isinstance(k, tuple)]
        b["hits"] = hits
        b["ko_t"] = [h for h, (t, sd, k) in zip(hits, [e for e in b["ev"] if isinstance(e[2], tuple)]) if sd != b["ko"]][-1]
        SLOWS.append((b["ko_t"] - 0.05, 0.6, 0.3))
FINAL_HIT = BOUTS[-1]["t0"] + 8.6


def story_time(v):
    """video time -> story time (slow motion inside the knockouts)"""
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


def bout_at(s):
    b = BOUTS[0]
    for x in BOUTS:
        if s >= x["t0"]:
            b = x
    return b


def hd(f):
    return 0.0 if f == 1 else math.pi


def up(p):
    return {j: q + np.array([0, DECK, 0]) for j, q in p.items()}


def stance(s, x, f, ph=0.0):
    return up(pose3(STANCE, 0.2 + (s + ph) % 1.6, (x, 0.0), hd(f), S))


def fighter_pose(b, side, s):
    """local bout time s"""
    x = XL if side == "L" else XR
    f = 1 if side == "L" else -1
    p = stance(s, x, f, 0.0 if side == "L" else 0.7)
    shocked = False
    for t0, sd, kind in b["ev"]:
        if sd != side:
            continue
        if kind == "hype" and t0 - 0.1 <= s < t0 + 1.1:
            q = up(pose3(JOY, 0.9 + (s - t0) * 1.4, (x, 0.0), hd(f), S))
            p = blend3(p, q, smooth(clamp((s - t0 + 0.1) / 0.15)) * (1 - smooth(clamp((s - t0 - 0.95) / 0.15))))
        elif isinstance(kind, tuple) and t0 - 0.08 <= s < t0 + PD + 0.12:
            a, i, c = F.punch_kind(kind)
            q = up(pose3(STANCE, a + (c - a) * clamp((s - t0) / PD), (x + f * 30, 0.0), hd(f), S))
            p = blend3(p, q, smooth(clamp((s - t0 + 0.08) / 0.1)) * (1 - smooth(clamp((s - t0 - PD) / 0.12))))
    for h, (t0, sd, kind) in zip([h - b["t0"] for h in b["hits"]], [e for e in b["ev"] if isinstance(e[2], tuple)]):
        if sd != side and 0 <= s - h < 0.35:
            if b.get("absorb") and side == "R":
                k = 0.15 * math.sin(math.pi * (s - h) / 0.35)          # he barely moves
            else:
                k = math.sin(math.pi * (s - h) / 0.35) * (1.6 if kind[0] == "P" else 1.0)
                shocked = True
            fv = np.array([f, 0.0, 0.0])
            p = {j: q - fv * 34 * k * (1.3 if j in ("head", "neck") else 0.5) for j, q in p.items()}
    ko = b["ko_t"] - b["t0"]
    if side == b["ko"] and s >= ko:
        u = clamp((s - ko) / 0.7)
        q = up(pose3(KO, lerp(0.7, 1.45, u), (x - f * 110 * u, 0.0), hd(f), S))
        p = blend3(p, q, smooth(clamp((s - ko) / 0.08)))
        shocked = True
    return p, shocked


# ---------------------------------------------------------------- camera
def camera(s, b):
    v = s - b["t0"]
    yaw = 0.35 + 0.25 * math.sin(s * 0.35)
    dist, tgt = 1000, (0, DECK + 120, 0)
    if s < BOUTS[0]["t0"]:
        dist = lerp(1500, 1150, smooth(clamp(s / 2.0)))
    elif "ko_t" in b:
        k_ = b["ko_t"]
        if s >= k_ - 0.05:            # 360 around the knockout
            yaw += 2 * math.pi * smooth(clamp((s - k_ + 0.05) / 0.9))
            dist = 620
        else:
            dist = lerp(900, 640, smooth(clamp(v / 0.8)))
            if b["name"] == "DISCIPLINE":
                dist = lerp(640, 520, smooth(clamp((v - 0.5) / 2.5)))
    else:
        dist = 720 if v < 6 else lerp(720, 520, smooth(clamp((v - 6) / 2.4)))
    # camera shake on every hit
    shake = 0.0
    for h in b.get("hits", []):
        if 0 <= s - h < 0.25:
            shake = max(shake, (1 - (s - h) / 0.25) * (2.0 if h == b.get("ko_t") else 0.8))
    if b.get("final") and 0 <= s - FINAL_HIT < 0.4:
        shake = 3.0
    jit = shake * 8 * math.sin(s * 91), shake * 8 * math.cos(s * 77)
    cam = PCam(tgt, yaw, 0.16, dist, 1500, W, H, 0.5)
    return cam, jit


# ---------------------------------------------------------------- effects
def shockwave(st, cam, pos, tau, col=(255, 240, 200), big=1.0):
    if not (0 <= tau < 0.35):
        return
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    sx, sy = cam.pt(pos)
    sz = cam.scale_at(pos)
    r = (40 + 520 * tau) * sz * big
    a = int(255 * (1 - tau / 0.35))
    gd.ellipse(((sx - r) * K, (sy - r * 0.9) * K, (sx + r) * K, (sy + r * 0.9) * K), outline=col + (a,), width=int(10 * sz * K))
    for k in range(14):                        # light streaks
        an = k * math.pi / 7 + 0.2
        r1, r2 = r * 0.4, r * 1.25
        gd.line([((sx + r1 * math.cos(an)) * K, (sy + r1 * math.sin(an)) * K), ((sx + r2 * math.cos(an)) * K, (sy + r2 * math.sin(an)) * K)],
                fill=col + (a,), width=int(6 * sz * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(2 * K)))
    st.alpha_composite(g)


def sparks(st, cam, pos, tau, col=(255, 200, 90), n=28, seed=0):
    if not (0 <= tau < 0.6):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        v = rng.normal(0, 1, 3)
        v = v / (np.linalg.norm(v) + 1e-9) * rng.uniform(300, 900)
        p0 = np.array(pos) + v * tau + np.array([0, -900 * tau * tau, 0])
        p1 = np.array(pos) + v * max(0, tau - 0.03)
        a, b_ = cam.pt(p0), cam.pt(p1)
        line(d, [a, b_], col + (int(255 * (1 - tau / 0.6)),), 3)


def starburst(st, cam, pos, tau, big=1.0, seed=0, col=(255, 255, 255)):
    """the comic impact star: a white spiky burst that pops, holds, shrinks"""
    if not (0 <= tau < 0.3):
        return
    sx, sy = cam.pt(pos)
    sz = cam.scale_at(pos)
    k = min(1.0, tau / 0.05) * (1 - smooth(clamp((tau - 0.14) / 0.16)))
    rng = np.random.default_rng(seed)
    n = 22
    R = 150 * sz * big * k
    pts = []
    for i in range(n * 2):
        a = i * math.pi / n + rng.uniform(-0.08, 0.08)
        r = R * (rng.uniform(0.9, 1.6) if i % 2 == 0 else rng.uniform(0.38, 0.5))
        pts.append(((sx + r * math.cos(a)) * K, (sy + r * math.sin(a) * 0.95) * K))
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    gd.polygon(pts, col + (255,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(8 * K)))
    st.alpha_composite(g)
    # thin ring around it
    rr = R * (1.3 + 2.5 * tau)
    gr = RT.glow_layer(st.size)
    ImageDraw.Draw(gr).ellipse(((sx - rr) * K, (sy - rr) * K, (sx + rr) * K, (sy + rr) * K), outline=(255, 255, 255, int(200 * (1 - tau / 0.3))),
                               width=int(5 * sz * K))
    st.alpha_composite(gr)


def blood(st, cam, pos, tau, n=22, seed=0):
    if not (0 <= tau < 0.9):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed + 5)
    for _ in range(n):
        v = np.array([rng.uniform(-1, 1), rng.uniform(0.0, 1.2), rng.uniform(-1, 1)]) * rng.uniform(150, 520)
        p = np.array(pos) + v * tau + np.array([0, -1000 * tau * tau, 0])
        if p[1] < DECK:
            p[1] = DECK
        sx, sy = cam.pt(p)
        r = rng.uniform(2, 6) * cam.scale_at(p)
        ell(d, sx, sy, r, r * (0.6 if p[1] <= DECK + 1 else 1), (170, 10, 20, int(230 * (1 - tau / 0.9) ** 0.5)))


def floor_ring(st, cam, x, z, tau):
    """the floor cracks where he lands: an expanding white ring + crack lines"""
    if not (0 <= tau < 1.2):
        return
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    r = 60 + 360 * smooth(clamp(tau / 0.5))
    a = int(255 * (1 - smooth(clamp((tau - 0.4) / 0.8))))
    pts = [cam.pt((x + r * math.cos(q), DECK + 1, z + r * math.sin(q))) for q in np.linspace(0, 2 * math.pi, 48)]
    gd.line([(px * K, py * K) for px, py in pts] + [(pts[0][0] * K, pts[0][1] * K)], fill=(255, 255, 255, a), width=int(10 * K))
    rng = np.random.default_rng(abs(int(x)))
    for k in range(12):
        q = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(80, 260) * smooth(clamp(tau / 0.3))
        p0, p1 = cam.pt((x, DECK + 1, z)), cam.pt((x + L * math.cos(q), DECK + 1, z + L * math.sin(q)))
        gd.line([(p0[0] * K, p0[1] * K), (p1[0] * K, p1[1] * K)], fill=(30, 30, 36, 220), width=int(3 * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    st.alpha_composite(g)


def pillars(st, cam, t, pos, col, amt):
    """a vertical light pillar behind a fighter + debris shards floating up"""
    if amt <= 0:
        return
    sx, sy = cam.pt(pos)
    sz = cam.scale_at(pos)
    g = RT.glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    w = 140 * sz
    for k in range(18):
        x = sx + (k / 17 - 0.5) * 2 * w
        hgt = H * (0.6 + 0.4 * math.sin(t * 9 + k * 1.7) ** 2)
        gd.line([(x * K, sy * K), (x * K, (sy - hgt) * K)], fill=col + (int(110 * amt),), width=int(rng_w(k) * sz * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * K)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for k in range(26):
        ph = (t * 0.6 + k / 26) % 1.0
        x = sx + rng.uniform(-1, 1) * w * 1.4
        y = sy - ph * 900 * sz
        r = rng.uniform(5, 11) * sz
        a0 = rng.uniform(0, 6.28) + t * 3
        poly(d, [(x + r * math.cos(a0 + q * 2.09), y + r * math.sin(a0 + q * 2.09)) for q in range(3)], (20, 20, 26, int(230 * amt * (1 - ph))))


def rng_w(k):
    return 6 + 10 * ((k * 7) % 5) / 4


def shards(im, tau):
    """the final: the screen breaks into white shards with a blue/red crack down the middle"""
    if tau < 0:
        return im
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(11)
    k = smooth(clamp(tau / 0.25))
    cx, cy = W / 2, H * 0.55
    for i in range(30):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0, 200)
        L = rng.uniform(600, 1600) * k
        w = rng.uniform(0.05, 0.16)
        d.polygon([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + L * math.cos(a - w), cy + L * math.sin(a - w)),
                   (cx + L * math.cos(a + w), cy + L * math.sin(a + w))], fill=(255, 255, 255, 255))
    pts = [(cx + 30 * math.sin(y / 37) + rng.uniform(-14, 14), y) for y in range(0, H, 40)]
    for dx, col in ((-12, (80, 150, 255)), (12, (255, 60, 70)), (0, (20, 20, 40))):
        d.line([(x + dx, y) for x, y in pts], fill=col + (int(255 * k),), width=14 if dx else 8)
    return im


def label(d, cam, p, nm):
    sp = cam.pose(p)
    hx, hy = sp["head"]
    tw = 26 * len(nm) + 30
    d.rounded_rectangle((hx - tw / 2, hy - 150, hx + tw / 2, hy - 104), 10, fill=(10, 10, 16, 230),
                        outline=RT.NEON.get(nm, (255, 255, 255)) + (255,), width=3)
    PW.spaced(d, hx, hy - 144, nm, font("InterDisplay-Bold.otf", 30), (255, 255, 255, 255), 3)


def glitch_text(im, x, y, s, size, col, t, a=1.0):
    if a <= 0:
        return
    f = font("InterDisplay-Bold.otf", size)
    for dx, c in ((-4, (255, 40, 60)), (4, (60, 160, 255))):
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(g), x + dx * math.sin(t * 40), y, s, f, c + (int(150 * a),), 4)
        im.alpha_composite(g)
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    PW.spaced(ImageDraw.Draw(g), x, y, s, f, col + (int(255 * a),), 4)
    im.alpha_composite(g)


# ---------------------------------------------------------------- the frame
FALLEN = {"LAZINESS": (-230, 240), "MOTIVATION": (200, 250), "TALENT": (60, 270), "EGO": (-150, 280)}
ORDER = ["LAZINESS", "MOTIVATION", "TALENT", "DISCIPLINE", "OBSESSION"]


def score(s):
    n = sum(1 for b in BOUTS[:3] if s >= b["ko_t"])
    lost = 1 if s >= BOUTS[3]["ko_t"] else 0
    return f"{n} - {lost}"


def frame_story(s):
    b = bout_at(s)
    cam, jit = camera(s, b)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    RT.sky_and_city(st, cam, s)
    hot = "EGO" if s < BOUTS[3]["ko_t"] else ("DISCIPLINE" if s < BOUTS[4]["t0"] + 2.0 else "OBSESSION")
    RT.billboards(st, cam, s, score(s), hot)
    neon = RT.NEON.get(hot, (255, 60, 70))
    RT.ring(st, cam, s, neon)
    RT.smoke(st, cam, s)
    people = []      # (pose, name, expr, facing, aura)
    # the beaten ones lie at the back
    for nm, (x, z) in FALLEN.items():
        bb = [x_ for x_ in BOUTS if x_["name"] == nm] if nm != "EGO" else [BOUTS[3]]
        if bb and s >= bb[0]["ko_t"] + 0.9 and not (bb[0] is b):
            p = up(pose3(KO, 1.45, (x, z), 0.0, S))
            people.append((p, nm, "tired", 1, 0.0))
    v = s - b["t0"]
    if s < BOUTS[0]["t0"]:           # the line-up
        for i, nm in enumerate(["EGO"] + ORDER):
            x = -250 + i * 100
            p = up(pose3(STANCE, 0.2 + (s + i * 0.37) % 1.6, (x, (i % 2) * 60 - 30), hd(1 if nm == "EGO" else -1), S))
            people.append((p, nm, "smug" if nm == "EGO" else "determined", 1 if nm == "EGO" else -1, 0.0))
    elif not b.get("final"):
        for side in ("L", "R"):
            p, sh = fighter_pose(b, side, v)
            nm = "EGO" if side == "L" else b["name"]
            expr = "shocked" if sh else ("smug" if nm == "EGO" else "determined")
            if b["name"] == "DISCIPLINE" and side == "L" and v > 2.0 and not sh:
                expr = "nervous"
            if nm == "MOTIVATION" and not sh:
                expr = "happy"
            aura = 0.0
            if nm == "EGO" and b["name"] == "DISCIPLINE":
                aura = smooth(clamp(v / 0.5)) * (0 if s > b["ko_t"] else 1)
            if nm == "DISCIPLINE":
                aura = 0.6 * smooth(clamp((v - 3.0) / 0.5))
            people.append((p, nm, expr, 1 if side == "L" else -1, aura))
        for h in b["hits"]:
            tau = s - h
            pos = (0.0, DECK + 230, 0.0)
            ko = h == b["ko_t"]
            if b.get("absorb") and h != b["ko_t"]:
                starburst(st, cam, pos, tau, 0.45, int(h * 10))           # it lands... and does nothing
                sparks(st, cam, pos, tau, (255, 120, 100), 10, int(h * 10))
            else:
                starburst(st, cam, pos, tau, 1.5 if ko else 0.9, int(h * 10))
                shockwave(st, cam, pos, tau, big=1.6 if ko else 0.8)
                sparks(st, cam, pos, tau, n=40 if ko else 18, seed=int(h * 10))
                blood(st, cam, pos, tau, 30 if ko else 12, int(h * 10))
            if ko:
                fx = (XL - 110) if b["ko"] == "L" else (XR + 110)
                floor_ring(st, cam, fx, 0.0, tau - 0.55)
    else:                             # the final: OBSESSION walks in, DISCIPLINE waits
        dp = stance(v, XL, 1)
        aura_d = 0.5 + 0.5 * smooth(clamp((v - 4.5) / 0.6))
        if v < 2.2:
            ox = lerp(520, XR, smooth(clamp(v / 2.2)))
            op = up(pose3(WALK, 0.3 + (v * 1.1) % 1.2, (ox, 0.0), math.pi, S))
        else:
            op = stance(v, XR, -1, 0.7)
        aura_o = smooth(clamp((v - 3.0) / 0.6))
        ft = FINAL_HIT - b["t0"]
        if ft - 0.4 <= v:             # both throw the power punch
            for side, x, f in (("L", XL, 1), ("R", XR, -1)):
                a, i, c = F.punch_kind(("P", 1))
                q = up(pose3(STANCE, a + (c - a) * clamp((v - ft + 0.4) / PD), (x + f * 30, 0.0), hd(f), S))
                if side == "L":
                    dp = blend3(dp, q, smooth(clamp((v - ft + 0.4) / 0.1)))
                else:
                    op = blend3(op, q, smooth(clamp((v - ft + 0.4) / 0.1)))
        people.append((dp, "DISCIPLINE", "determined", 1, aura_d))
        people.append((op, "OBSESSION", "smug" if v < 3 else "determined", -1, aura_o))
    people.sort(key=lambda it: -cam.depth(it[0]["hip"]))
    if b.get("final"):
        v_ = s - b["t0"]
        pillars(st, cam, s, (XL, DECK, 0.0), (80, 160, 255), smooth(clamp((v_ - 4.4) / 0.6)))
        pillars(st, cam, s, (XR, DECK, 0.0), (255, 50, 70), smooth(clamp((v_ - 5.5) / 0.6)))
    for p, nm, expr, f, aura in people:
        body = None
        if expr == "tired":
            body = (150, 150, 160)
        if nm == "EGO" and aura > 0.3:
            body = (215, 40, 45)
        if nm == "OBSESSION" and aura > 0.3:
            body = (235, 205, 205)
        RT.fighter(st, cam, nm, p, expr, cam.facing(hd(f)), s, aura, body=body, halo=0.0 if expr == "tired" else 0.7)
    RT.ring(st, cam, s, neon, front=True)
    # final clash light
    if b.get("final"):
        tau = s - FINAL_HIT
        if tau >= 0:
            shockwave(st, cam, (0.0, DECK + 230, 0.0), tau, (220, 230, 255), 2.5)
    im = RT.post(st.resize((W, H), Image.LANCZOS))
    grey = 0.0
    for h in b.get("hits", []):
        if 0 <= s - h < 0.22:
            grey = max(grey, 1 - (s - h) / 0.22)
    if grey > 0:
        a = np.asarray(im.convert("RGB"), np.float32)
        g_ = a.mean(axis=2, keepdims=True)
        g_ = np.clip((g_ - 128) * 1.35 + 128, 0, 255)
        im = Image.fromarray(np.clip(a * (1 - grey) + g_ * grey, 0, 255).astype(np.uint8)).convert("RGBA")
    if jit[0] or jit[1]:
        im = Image.fromarray(np.roll(np.asarray(im), (int(jit[1]), int(jit[0])), axis=(0, 1)))
    d = ImageDraw.Draw(im)
    for p, nm, expr, f, aura in people:
        if not (expr == "tired" and nm != "EGO"):
            if p["head"][1] > DECK + 120:
                label(d, cam, p, nm)
    # HUD: score + the line of the moment
    PW.spaced(d, W / 2, 1600, score(s), font("InterDisplay-Bold.otf", 130), (255, 255, 255, 255), 10)
    if s >= BOUTS[3]["ko_t"]:
        PW.spaced(d, W / 2, 1750, "FIRST LOSS", font("Inter-SemiBold.otf", 28), (255, 90, 90, 255), 8)
    txt = None
    if s < BOUTS[0]["t0"]:
        txt = ("EGO VS EVERYONE", (255, 255, 255), smooth(prog(s, 0.2, 0.5)))
    elif not b.get("final"):
        if "line" in b and v >= b["ko_t"] - b["t0"] - 0.1:
            txt = (b["line"], (255, 255, 255), smooth(prog(v, b["ko_t"] - b["t0"] - 0.1, b["ko_t"] - b["t0"] + 0.1)))
        for t0, ln in b.get("lines", []):
            if v >= t0:
                txt = (ln, (255, 90, 90) if "POWER" in ln else (255, 255, 255), smooth(prog(v, t0, t0 + 0.2)))
    else:
        for t0, ln, col in ((0.3, "IT'S NOT OVER.", (255, 255, 255)), (2.4, "MY TURN.", (255, 70, 90))):
            if v >= t0:
                txt = (ln, col, smooth(prog(v, t0, t0 + 0.2)))
        if v >= 4.5:
            txt = None
            a = smooth(prog(v, 4.5, 4.8))
            glitch_text(im, 290, 180, "I DON'T MISS", 56, (120, 190, 255), s, a)
            glitch_text(im, 290, 246, "A ROUND.", 56, (120, 190, 255), s, a)
            a2 = smooth(prog(v, 5.6, 5.9))
            glitch_text(im, 800, 180, "I DON'T", 56, (255, 90, 100), s, a2)
            glitch_text(im, 800, 246, "FEEL PAIN.", 56, (255, 90, 100), s, a2)
    if txt and txt[2] > 0:
        PW.spaced(d, W / 2, 1790, txt[0], font("InterDisplay-Bold.otf", 52), txt[1] + (int(255 * txt[2]),), 6)
    # flashes: knockouts + the final white
    for bb in BOUTS[:4]:
        if 0 <= s - bb["ko_t"] < 0.12:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(200 * (1 - (s - bb["ko_t"]) / 0.12)))))
    if s >= FINAL_HIT:
        im = shards(im, s - FINAL_HIT)
        if s - FINAL_HIT > 0.9:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(255 * smooth(clamp((s - FINAL_HIT - 0.9) / 0.5))))))
    for bb in BOUTS[1:]:
        if abs(s - bb["t0"]) < 0.1:
            im = whip(im, 1 - abs(s - bb["t0"]) / 0.1)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame_story(story_time(i / FPS)).tobytes()


MUSIC, HIT = "The Escalation.mp3", 308.0


def v_of(s):
    lo, hi = 0.0, VDUR
    for _ in range(40):
        m = (lo + hi) / 2
        if story_time(m) < s:
            lo = m
        else:
            hi = m
    return lo


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - v_of(BOUTS[3]["ko_t"]), VDUR), 0.0, 1.2, fin=0.02, fout=0.6)
    for b in BOUTS[:4]:
        for h in b["hits"]:
            ko = h == b["ko_t"]
            at = v_of(h)
            if b.get("absorb") and not ko:
                mix_in(out, noise(0.12, 3, lo=200, hi=2000)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.001, 0.06), at, 0.35, 0.0)
                continue
            mix_in(out, noise(0.25, 3 + int(h), lo=60, hi=3000)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.001, 0.1), at, 0.9 if ko else 0.55, 0.0)
            if ko:
                mix_in(out, tone(45, 1.0, (1, 0.5), a=0.001, d=0.8), at, 0.7, 0.0)
                mix_in(out, noise(0.9, 21, lo=1500, hi=9000)[:int(0.9 * SR)] * env(int(0.9 * SR), 0.05, 0.6), at + 0.05, 0.15, 0.0)
    fh = v_of(FINAL_HIT)
    mix_in(out, noise(1.6, 9, lo=40, hi=6000)[:int(1.6 * SR)] * env(int(1.6 * SR), 0.003, 1.3), fh, 0.9, 0.0)
    mix_in(out, tone(40, 1.6, (1, 0.5), a=0.002, d=1.4), fh, 0.8, 0.0)
    for b in BOUTS[1:]:
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), v_of(b["t0"]) - 0.15, 0.12, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.8, 2.6, 3.3, 4.4, 5.8, 7.6, 9.0, 10.9, 12.4, 13.9, 14.4, 15.4, 17.4, 19.5, 21.5, 23.6,
                                                  25.0, 26.0]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "rooftop", "stills.png")
        sheet.save(p)
        print(p, "story", DUR, "video", round(VDUR, 1), [round(b["ko_t"], 2) for b in BOUTS[:4]], FINAL_HIT)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "24",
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
