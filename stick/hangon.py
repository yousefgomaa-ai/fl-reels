#!/usr/bin/env python3
"""WHO HANGS ON LONGEST? Motivated vs Talented vs Disciplined vs Obsessed vs Ego - a dead-hang challenge on a steel
bar over a dark pool in a night arena, LIVE, a TIME clock climbing.

MOTIVATED shouts and drops first. TALENTED shows off pull-ups and drops. DISCIPLINED holds calm, then his grip goes.
OBSESSED tells EGO "YOU'RE DONE." - the crowd laughs - EGO is hurt: red aura, he pulls up and holds. OBSESSED drops.
A HURT EGO / IS UNBEATABLE.

Motion (all CMU): hang 01_12 (dead hang 22.3-24.9, knees-up hang 6.6-10.4, pull-up 4.6-5.5), fall 90_18.

    python3 stick/hangon.py --stills [t ...]   -> stick/hangon/stills.png   (t = video seconds)
    python3 stick/hangon.py stick/hang-on.mp4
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
import brand  # noqa
import money_chars as MC  # noqa
from compare import ell, line, poly, rrect, figure, ik, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "hangon"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "Motivated vs Talented vs Disciplined vs Obsessed vs Ego: Who Hangs On Longest? 🔥 #shorts"

HANG = "001/01_12"
DEAD = (22.3, 24.9)          # dead hang, legs swinging
KNEES = (6.6, 10.4)          # hang with the knees up
PULL = (4.6, 5.5)            # pull-up: from the hang to the chin over the bar
KOF = "090/90_18"
FACE_H = -math.pi / 2        # facing the camera (-z)
WY = -620.0                  # the pool surface (the bar is at y = 0)
RED = (235, 50, 45)

ORDER = ["MOTIVATED", "TALENTED", "DISCIPLINED", "OBSESSED", "EGO"]
XS = {nm: -460.0 + 230.0 * i for i, nm in enumerate(ORDER)}
COL = {"MOTIVATED": (240, 150, 40), "TALENTED": (70, 175, 95), "DISCIPLINED": (70, 120, 220), "OBSESSED": (150, 60, 200),
       "EGO": (40, 40, 48)}
DROP = {"MOTIVATED": 4.2, "TALENTED": 8.0, "DISCIPLINED": 11.0, "OBSESSED": 16.2}
SHAKE0 = {"MOTIVATED": 2.7, "TALENTED": 7.0, "DISCIPLINED": 9.6, "OBSESSED": 14.9, "EGO": 99}
T_DONE = 12.0                # "YOU'RE DONE."
T_LAUGH = 12.7
T_RAGE = 13.9                # the red aura flares
T_PULL = 14.2
END_T = 17.6                 # the ending lines
STORY_END = 21.0
G = 2400.0


def fall_t(nm):
    return math.sqrt(2 * (-WY - 60) / G)


SPLASH = {nm: DROP[nm] + fall_t(nm) for nm in DROP}


# ---------------------------------------------------------------- poses
def leg(o, j):
    """the actor hangs side-on: turn his leg offsets a quarter turn so both legs show, a hip-width apart"""
    side = -1 if j[1] == "l" else 1
    spread = (20 if j[0] == "k" else 27) * S
    return np.array([0.7 * o[2] + side * spread, o[1], -0.7 * o[0]])


def build(src, x, lift, s, seed):
    """hands locked on the bar, long straight arms, body under them; legs (and the swing) from the capture `src`"""
    sw = 0.35 * (src["hip"][2])
    hands = {"l": np.array([x - 52 * S, 0.0, -4.0]), "r": np.array([x + 52 * S, 0.0, -4.0])}
    neck = np.array([x + 0.3 * sw, -118 * S + lift, 0.0])
    p = {"hl": hands["l"], "hr": hands["r"], "neck": neck}
    p["head"] = neck + np.array([0.0, 40 * S + 6, 6.0])
    hip = neck + np.array([sw, -104 * S, 0.0])
    p["hip"] = hip
    for j in ("kl", "fl", "kr", "fr"):
        p[j] = hip + leg(src[j] - src["hip"], j)
    for side, sx in (("l", -1), ("r", 1)):
        e2 = ik((neck[0], -neck[1]), (p["h" + side][0], -p["h" + side][1]), 68 * S, 66 * S, sx)
        p["e" + side] = np.array([e2[0], -e2[1], -2.0])
    return p


def src_at(t):
    return pose3(HANG, t, (0, 0), FACE_H, S)


def loop3(a, b, tt, x, O=0.4, lift=0.0, s=0.0):
    T = b - a
    L = T - O
    tau = tt % L
    src = src_at(a + tau)
    if tau < O:
        src = blend3(src_at(a + L + tau), src, smooth(tau / O))
    return build(src, x, lift, s, 0)


def pull3(k, x):
    """the capture's pull-up drives the lift (0 = dead hang, 1 = chin over the bar) and the legs"""
    src = src_at(lerp(PULL[0], PULL[1], k))
    return build(src, x, 112 * S * k, 0.0, 0)


def shake(p, amt, s, seed):
    if amt <= 0:
        return p
    out = {}
    for j, q in p.items():
        if j in ("hl", "hr"):
            out[j] = q
            continue
        w = (q[1] - p["hl"][1]) / -250.0      # more at the feet
        out[j] = q + np.array([amt * 9 * w * math.sin(s * 47 + seed), amt * 3 * math.sin(s * 61 + seed * 2), amt * 6 * w * math.sin(s * 39 + seed)])
    return out


def hang_pose(nm, s):
    """(pose, expr, state)"""
    x = XS[nm]
    i = ORDER.index(nm)
    base = loop3(*(KNEES if nm == "OBSESSED" else DEAD), s * (0.8 + 0.07 * i) + i * 0.7, x)
    expr = {"MOTIVATED": "happy", "TALENTED": "smug", "DISCIPLINED": "determined", "OBSESSED": "determined", "EGO": "smug"}[nm]
    if nm == "TALENTED" and 4.5 <= s < 6.9:     # showing off: pull-ups
        u = s - 4.5
        k = abs(math.sin(u / 1.2 * math.pi)) if u < 2.4 else 0.0
        base = blend3(base, pull3(smooth(k), x), smooth(clamp(u / 0.2)) * (1 - smooth(clamp((u - 2.2) / 0.2))))
    if nm == "EGO" and s >= T_PULL:              # the hurt ego pulls up and holds
        k = smooth(clamp((s - T_PULL) / 0.7))
        hold = pull3(0.93 + 0.05 * math.sin((s - T_PULL) * 2.3), x)
        base = blend3(base, pull3(k, x), smooth(clamp((s - T_PULL) / 0.15))) if k < 1 else hold
    if nm == "EGO":
        if s >= T_DONE + 0.3:
            expr = "shocked" if s < T_RAGE else "angry"
    sh = smooth(prog(s, SHAKE0[nm], SHAKE0[nm] + 1.0))
    if nm in DROP and s >= SHAKE0[nm]:
        expr = "nervous" if nm != "DISCIPLINED" else "tired"
    p = shake(base, sh * (1.4 if nm == "MOTIVATED" else 1.0), s, i)
    if nm in DROP and s >= DROP[nm]:            # the grip goes: falls to the pool
        u = s - DROP[nm]
        f = pose3(KOF, lerp(0.75, 1.45, clamp(u / 0.7)), (x, 0), math.pi / 2, S)
        f = shift3(f, 0, p["hip"][1] - f["hip"][1], 0)
        p = blend3(p, f, smooth(clamp(u / 0.25)))
        p = shift3(p, 0, -0.5 * G * u * u, 0)
        return p, "shocked", "fall"
    return p, expr, "hang"


# ---------------------------------------------------------------- the arena
_rng = np.random.default_rng(4)
CROWD = []
for tier in range(10):
    z = 1500 + tier * 80
    y = -260 + tier * 70
    for x in np.arange(-1500, 1501, 42):
        CROWD.append((x + (tier % 2) * 21, y, z, int(_rng.integers(6)), _rng.uniform(0.45, 0.8), _rng.uniform(120, 190), _rng.uniform()))


def crowd(d, cam, s, laugh):
    P = lambda x, y, z: cam.pt((x, y, z))   # noqa
    for tier in range(10):
        z = 1500 + tier * 80
        y = -260 + tier * 70
        poly(d, [P(-1600, y, z), P(1600, y, z), P(1600, y + 70, z + 80), P(-1600, y + 70, z + 80)], (24 + tier * 2, 24 + tier * 2, 30 + tier * 2, 255))
    for x, y, z, c, k, g, r in CROWD:
        jump = 10 * abs(math.sin(s * 9 + r * 20)) * laugh
        hx, hy = P(x, y + 70 + jump, z + 30)
        rr = 8 * cam.scale_at((x, y, z))
        col = [(150, 60, 60), (60, 80, 150), (170, 150, 80), (70, 120, 80), (130, 130, 140), (100, 70, 120)][c]
        col = tuple(int(v * k * 0.6) for v in col)
        ell(d, hx, hy + rr * 1.6, rr * 1.3, rr * 1.2, col + (255,))
        ell(d, hx, hy, rr, rr * 1.08, (int(g * 0.6),) * 3 + (255,))
        if r < 0.03:
            ell(d, hx, hy - 3, 2.5, 2.5, (255, 250, 230, 255))     # phone flashes


def rage(s):
    return smooth(prog(s, T_RAGE, T_RAGE + 0.4))


def world(cam, s, extra):
    st = Image.new("RGBA", (W * K, H * K), (6, 6, 10, 255))
    d = ImageDraw.Draw(st)
    P = lambda x, y, z: cam.pt((x, y, z))   # noqa
    rg = rage(s)
    laugh = smooth(prog(s, T_LAUGH, T_LAUGH + 0.3)) * (1 - smooth(prog(s, T_RAGE + 0.6, T_RAGE + 1.2)))
    crowd(d, cam, s, laugh)
    # the pool
    poly(d, [P(-2000, WY, -1500), P(2000, WY, -1500), P(2000, WY, 1400), P(-2000, WY, 1400)], (8, 22, 34, 255))
    for zz in np.arange(-900, 1300, 260):      # lane ropes
        pts = [P(x, WY + 4, zz) for x in np.arange(-1800, 1801, 60)]
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            line(d, [a, b], ((210, 60, 60) if (k // 3) % 2 else (230, 230, 235)) + (200,), 4 * cam.scale_at((0, WY, zz)))
    rng = np.random.default_rng(9)
    refl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(refl)
    for j in range(160):     # glints on the water
        x, z = rng.uniform(-1600, 1600), rng.uniform(-1200, 1300)
        a_ = P(x, WY, z)
        L = rng.uniform(20, 70) * cam.scale_at((x, WY, z))
        col = (255, 90, 80) if (rg > 0 and j % 2) else (160, 190, 230)
        rd.line([((a_[0] - L) * K, a_[1] * K), ((a_[0] + L) * K, a_[1] * K)], fill=col + (int(rng.uniform(30, 100)),), width=int(2 * K))
    st.alpha_composite(refl)
    d = ImageDraw.Draw(st)
    # spotlights (cones from above onto each hanger; red on EGO once he is hurt)
    beams = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams)
    q = K / 4
    for nm in ORDER:
        x = XS[nm]
        on = 1.0 if nm not in DROP else 1 - smooth(prog(s, DROP[nm] + 0.3, DROP[nm] + 0.9))
        if on <= 0.02:
            continue
        col = (210, 220, 255) if nm != "EGO" else tuple(int(lerp(a, b, rg)) for a, b in zip((210, 220, 255), (255, 40, 30)))
        top = P(x, 1400, -100)
        a, b = P(x - 170, WY, 0), P(x + 170, WY, 0)
        bd.polygon([((top[0] - 30) * q, top[1] * q), ((top[0] + 30) * q, top[1] * q), (b[0] * q, b[1] * q), (a[0] * q, a[1] * q)],
                   col + (int(46 * on * (1 + 0.6 * rg * (nm == "EGO"))),))
        c0 = P(x, WY, 0)
        r = 220 * cam.scale_at((x, WY, 0))
        bd.ellipse(((c0[0] - r) * q, (c0[1] - r * 0.3) * q, (c0[0] + r) * q, (c0[1] + r * 0.3) * q), col + (int(70 * on),))
    st.alpha_composite(beams.filter(ImageFilter.GaussianBlur(18 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    # the rig: two posts + the bar
    for xp in (-700, 700):
        for zp in (-30, 30):
            line(d, [P(xp, WY, zp), P(xp, 40, zp)], (90, 94, 108, 255), 16 * cam.scale_at((xp, 0, zp)))
    line(d, [P(-720, 0, 0), P(720, 0, 0)], (200, 205, 220, 255), 9 * cam.scale_at((0, 0, 0)))
    line(d, [P(-720, 4, 0), P(720, 4, 0)], (245, 248, 255, 255), 3 * cam.scale_at((0, 0, 0)))
    if extra:
        extra(st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = (0.35 + 0.75 * np.exp(-(((xx - 540) / 700) ** 2 + ((yy - 1000) / 1100) ** 2)))[..., None]
    a = a * vig
    if rg > 0:   # the whole picture turns a little red
        a = a * (1 - 0.18 * rg) + np.array([90, 0, 0]) * 0.18 * rg
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.5, thr=170)
    return Image.fromarray(a).convert("RGBA")


def aura(st, cam, p, amt, s):
    if amt <= 0.01:
        return
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    sp = cam.pose(p)
    z = cam.scale_at(p["hip"])
    pul = 1 + 0.12 * math.sin(s * 11)
    for j in ("head", "neck", "hip", "kl", "kr", "fl", "fr", "el", "er"):
        x, y = sp[j]
        r = 70 * z * pul
        gd.ellipse(((x - r) * q, (y - r) * q, (x + r) * q, (y + r) * q), (255, 40, 30, int(120 * amt)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(16 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 30))
    hx, hy = sp["hip"]
    for _ in range(int(24 * amt)):      # embers rising
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(40, 220) * z
        up = ((s * 1.7 + rng.uniform()) % 1.0)
        ell(d, hx + math.cos(a) * r, hy + math.sin(a) * r * 0.6 - up * 260 * z, 3 * z, 3 * z, (255, 120, 80, int(230 * amt * (1 - up))))


def splash(st, cam, x, z, tau):
    if not (0 <= tau < 0.8):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(x + 2000))
    for _ in range(60):
        vx, vy, vz = rng.uniform(-200, 200), rng.uniform(300, 760), rng.uniform(-200, 200)
        px, py, pz = x + vx * tau, WY + vy * tau - 1400 * tau * tau, z + vz * tau
        if py > WY - 10:
            sx, sy = cam.pt((px, py, pz))
            r = 6 * cam.scale_at((px, py, pz))
            ell(d, sx, sy, r, r, (215, 232, 255, int(230 * (1 - tau / 0.8))))
    for k in range(3):
        r = 60 + 320 * tau + k * 50
        pts = [cam.pt((x + r * math.cos(a), WY, z + r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 30)]
        line(d, pts + [pts[0]], (220, 235, 255, int(170 * (1 - tau / 0.8))), 3)


# ---------------------------------------------------------------- camera
SHOTS = [   # (from, x, y, yaw, pitch, dist)
    (0.0, 0.0, -200, 0.3, 0.02, 1500),
    (3.4, XS["MOTIVATED"] + 60, -260, 0.38, 0.04, 1000),
    (5.9, XS["TALENTED"] + 30, -230, -0.3, 0.0, 950),
    (9.2, XS["DISCIPLINED"], -230, 0.3, 0.04, 950),
    (11.6, (XS["OBSESSED"] + XS["EGO"]) / 2, -190, -0.35, 0.0, 950),
    (T_RAGE - 0.15, XS["EGO"], -120, 0.15, -0.12, 760),
    (15.4, (XS["OBSESSED"] + XS["EGO"]) / 2, -220, 0.35, 0.03, 1000),
    (16.9, XS["EGO"], -100, -0.2, 0.05, 900),
]
CUTS = [sh[0] for sh in SHOTS[1:]]


def cam_at(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    t0, x, y, yaw, pitch, dist = SHOTS[i]
    v = s - t0
    if i == 0:
        yaw -= 0.12 * v
        dist -= 90 * v
    elif t0 == 16.9:      # the final pull-out
        k = smooth(clamp(v / 3.0))
        dist = lerp(900, 1800, k)
        yaw = lerp(-0.2, 0.15, k)
        y = lerp(-100, -260, k)
        x = lerp(XS["EGO"], 150, k)
    else:
        yaw += 0.06 * v
        dist -= 40 * v
    return PCam((x, y, 0.0), yaw, pitch, dist, 1500, W, H, 0.55)


# ---------------------------------------------------------------- drawing
def draw_person(st, cam, nm, p, e, s):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    f = cam.facing(FACE_H)
    figure(st, sp, sc, light=(0.4, -0.9), body=(235, 235, 240))
    d = ImageDraw.Draw(st)
    z = sc / S
    MC.S = sc
    outfit(d, sp, COL[nm], f, legs=False)
    MC.S = S
    Rr = 60
    lay = Image.new("RGBA", (2 * Rr * K, 2 * Rr * K), (0, 0, 0, 0))
    face(ImageDraw.Draw(lay), {"head": (Rr, Rr), "neck": (Rr, Rr + 40)}, e, f, s)
    n = max(2, int(2 * Rr * K * z))
    lay = lay.resize((n, n), Image.LANCZOS)
    hx, hy = sp["head"]
    st.paste(lay, (int((hx - Rr * z) * K), int((hy - Rr * z) * K)), lay)
    d = ImageDraw.Draw(st)
    if nm == "EGO" and e not in ("shocked", "angry"):    # sunglasses
        rrect(d, (hx - 26 * z, hy - 10 * z, hx + 26 * z, hy + 2 * z), 4, (12, 12, 16, 255))
    if nm == "MOTIVATED":     # headband
        line(d, [(hx - 29 * z, hy - 14 * z), (hx + 29 * z, hy - 14 * z)], (230, 50, 50, 255), 7 * z)
    return sp, sc


def frame_story(s, clean=False):
    s = min(s, STORY_END - 0.01)
    cam = cam_at(s)
    labels = []

    def extra(st):
        people = []
        for nm in ORDER:
            p, e, state = hang_pose(nm, s)
            if state == "fall" and s > SPLASH[nm] + 0.1:
                continue
            people.append((cam.depth(p["hip"]), nm, p, e))
        for dep, nm, p, e in sorted(people, key=lambda q: -q[0]):
            if dep < 300:
                continue
            hx_, hy_ = cam.pt(p["hip"])
            if not (-300 < hx_ < W + 300 and -300 < hy_ < H + 400):
                continue
            if nm == "EGO":
                aura(st, cam, p, rage(s) * (1 + 0.5 * max(0.0, 1 - abs(s - T_RAGE - 0.1) / 0.3)), s)
            sp, sc = draw_person(st, cam, nm, p, e, s)
            labels.append((nm, sp, sc))
        for nm in DROP:
            splash(st, cam, XS[nm], 0.0, s - SPLASH[nm])
        if T_RAGE <= s < T_RAGE + 0.6:     # shockwave
            u = (s - T_RAGE) / 0.6
            d = ImageDraw.Draw(st)
            c0 = cam.pt(hang_pose("EGO", s)[0]["hip"])
            r = (80 + 900 * u) * cam.scale_at((XS["EGO"], 0, 0))
            d.ellipse(((c0[0] - r) * K, (c0[1] - r) * K, (c0[0] + r) * K, (c0[1] + r) * K), outline=(255, 80, 60, int(255 * (1 - u))), width=int(8 * K))

    im = world(cam, s, extra)
    dd = ImageDraw.Draw(im)
    for nm, sp, sc in labels:
        hx, hy = sp["head"]
        if 0 < hx < W and 60 < hy < H and not clean:
            col = RED if (nm == "EGO" and rage(s) > 0.5) else (236, 238, 244)
            PW.spaced(dd, hx, hy - 60 * sc / S - 40, nm, font(SEMI, max(16, int(12 + 12 * sc / S))), col + (255,), 4)
    pos = {nm: sp["head"] for nm, sp, sc in labels}
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    for who, a, b, txt in (("MOTIVATED", 0.6, 2.2, "LET'S GOOO!"), ("TALENTED", 6.0, 7.0, "TOO EASY."),
                           ("DISCIPLINED", 9.4, 10.6, "ONE MORE SECOND..."), ("OBSESSED", T_DONE, T_DONE + 1.4, "YOU'RE DONE."),
                           ("MOTIVATED", DROP["MOTIVATED"] - 0.6, DROP["MOTIVATED"], "NOOO-")):
        if who in pos and not clean:
            R.bubble(st2, s, a, b, txt, min(W - 210, max(210, pos[who][0] + 30)), pos[who][1] - 80, 40)
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    if clean:
        return im
    # HAHAHA from the crowd
    lg = smooth(prog(s, T_LAUGH, T_LAUGH + 0.2)) * (1 - smooth(prog(s, T_RAGE - 0.1, T_RAGE + 0.1)))
    if lg > 0:
        for i, (x, y) in enumerate(((430, 360), (760, 330), (600, 450), (900, 460), (420, 560), (740, 570))):
            PW.spaced(dd, x, y + 8 * math.sin(s * 15 + i), "HAHAHA", font(BOLD, 44 + 6 * (i % 3)), (255, 255, 255, int(255 * lg)), 2)
    # HUD: LIVE + TIME + roster
    on = (int(s * 2) % 2 == 0)
    ell(dd, 48, 92, 9, 9, (235, 50, 45, 255 if on else 120))
    PW.spaced(dd, 92, 76, "LIVE", font(BOLD, 30), (255, 255, 255, 255), 4)
    secs = int(9.5 * s ** 1.22)
    PW.spaced(dd, 940, 64, "TIME", font(SEMI, 26), (210, 214, 230, 255), 6)
    PW.spaced(dd, 940, 96, f"{secs // 60}:{secs % 60:02d}", font(BOLD, 76), (RED if rage(s) > 0.5 else (246, 246, 250)) + (255,), 2)
    for i, nm in enumerate(ORDER):
        y = 140 + i * 42
        out = nm in DROP and s >= DROP[nm] + 0.2
        col = (120, 120, 130) if out else (RED if nm == "EGO" and rage(s) > 0.5 else (236, 238, 244))
        dd.rounded_rectangle((26, y - 4, 300, y + 34), 8, fill=(10, 10, 16, 190))
        PW.spaced(dd, 130, y, nm, font(BOLD, 26), col + (255,), 3)
        if out:
            PW.spaced(dd, 262, y, "OUT", font(BOLD, 26), RED + (255,), 2)

    def say(t0, t1, txt, y=330, size=92, col=(246, 240, 226)):
        if t0 <= s < t1:
            a_ = smooth(prog(s, t0, t0 + 0.2)) * (1 - smooth(prog(s, t1 - 0.2, t1)))
            text(im, W / 2, y, txt, size, col=col, a=a_)
    say(0.5, 2.6, "WHO HANGS ON", y=380)
    say(0.8, 2.6, "LONGEST?", y=490, col=RED)
    if s >= END_T:
        text(im, W / 2, 380, "A HURT EGO", 104, a=smooth(prog(s, END_T, END_T + 0.3)))
        text(im, W / 2, 500, "IS UNBEATABLE.", 92, col=RED, a=smooth(prog(s, END_T + 0.8, END_T + 1.1)))
    for at, amt in ((T_RAGE, 140),):
        if at <= s < at + 0.2:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 60, 40, int(amt * (1 - (s - at) / 0.2)))))
    for cs in CUTS:
        if abs(s - cs) < 0.1:
            im = whip(im, 1 - abs(s - cs) / 0.1)
    return im


VDUR = STORY_END / SPEED
NF = int(round(VDUR * FPS))


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "The Escalation.mp3", 290.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.75, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED
    for nm in DROP:
        mix_in(out, noise(0.12, 3, lo=800, hi=6000)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.001, 0.06), V(DROP[nm]), 0.4, 0.0)   # the grip slips
        wh = noise(0.6, 11, lo=300, hi=3000)[:int(0.6 * SR)] * np.linspace(0, 1, int(0.6 * SR)) ** 2
        mix_in(out, wh, V(DROP[nm]), 0.25, 0.0)
        mix_in(out, noise(1.0, 5, lo=150, hi=6000)[:int(1.0 * SR)] * env(int(1.0 * SR), 0.005, 0.6), V(SPLASH[nm]), 0.8, 0.0)
    for k in range(12):     # crowd laugh: noisy bursts
        mix_in(out, noise(0.12, 40 + k, lo=300, hi=2500)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.01, 0.08), V(T_LAUGH + k * 0.1), 0.25, 0.0)
    mix_in(out, tone(42, 1.4, (1, 2, 3), a=0.002, d=1.0), V(T_RAGE), 1.0, 0.0)          # the rage hit
    mix_in(out, noise(0.8, 77, lo=40, hi=1200)[:int(0.8 * SR)] * env(int(0.8 * SR), 0.002, 0.5), V(T_RAGE), 0.9, 0.0)
    mix_in(out, tone(55, 2.5, (1, 1.5), a=0.3, d=2.0) * 0.5, V(T_PULL), 0.5, 0.0)
    for cs in CUTS:
        w_ = noise(0.25, int(cs * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, V(cs) - 0.2, 0.15, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.5, 3.0, 4.3, 4.7, 5.6, 6.6, 7.8, 8.3, 9.8, 11.2, 12.3, 13.2,
                                                   14.1, 14.8, 15.8, 16.5, 17.5, 18.8, 20.5]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, 460), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
