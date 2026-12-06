#!/usr/bin/env python3
"""HE ALWAYS SHOWED UP. Split screen, the same dad, the same son, two answers.
TOP (night, blue): "NOT NOW, DAD." The son stays on his phone; the dad does it alone. TIMES HE SAID YES stays 0.
BOTTOM (sun, gold): "YES, DAD!" They race, they kick, they carry. The counter climbs.
YEARS LATER: top - the son falls in the rain, alone... and the dad he always refused runs in and pulls him up.
Bottom - the old dad asks for a hand, and the son pulls HIM up (the same real two-person take, roles swapped).
Motion (CMU): walk 07_01, run 09_01, soccer kick 10_01, carry a suitcase 70_01, sit on a stool 13_04,
trip 104_13 + fall 90_16, joy 79_69, sad 79_71, scared idle 79_73, the real pull-up 22_02 (sitter) + 23_02 (puller).

    python3 stick/showedup.py --stills [t ...]   -> stick/showedup/stills.png
    python3 stick/showedup.py stick/always-showed-up.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dad2 as D  # noqa   (the body, clothes, faces, bubbles, captions, pose_shared)
import lift2  # noqa
import perfect_wave as PW  # noqa
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, PCam, to_floor  # noqa

FPS, SR = 30, 44100
SPEED = 1.1
WALK, RUN, KICK, CARRY, SIT, TRIP, DIVE, JOY, SAD, IDLE = (
    "007/07_01", "009/09_01", "010/10_01", "070/70_01", "013/13_04", "104/104_13", "090/90_16", "079/79_69",
    "079/79_71", "079/79_73")
PULL_A, PULL_B = "022/22_02", "023/23_02"      # A sits; B pulls A up (one real take, two people)
RUN_A, RUN_P, STRIDE = 0.30, 0.742, 430.0
PH = D.PH
TOP_Y, BOT_Y = 0, PH + 60
RIGHT, LEFT = 0.0, math.pi
FL = 0.0                                       # the ground height (world)

SCENES = [   # name, start, strip label, the dad's ask, son scale
    ("race", 0.0, "AGE 8", "\"RACE YOU, SON?\"", 0.66),
    ("ball", 7.4, "AGE 12", "\"KICK IT, SON!\"", 0.8),
    ("bags", 14.4, "AGE 16", "\"HELP ME, SON?\"", 0.94),
    ("later", 20.8, "YEARS LATER", "", 1.0),
]
END = 29.4
DUR = 32.5
CUTS = [s[1] for s in SCENES[1:]]
YES = [(0, 0), (6.0, 0), (6.25, 1), (10.9, 1), (11.15, 2), (17.6, 2), (17.85, 3), (26.0, 3), (26.25, 4)]
BUBBLES = {   # panel -> (from, to, text, who)
    "top": [(0.7, 1.9, "RACE YOU, SON?", "dad"), (1.8, 3.0, "NOT NOW, DAD.", "kid"),
            (7.8, 8.9, "KICK IT, SON!", "dad"), (8.8, 9.9, "NOT NOW, DAD.", "kid"),
            (14.8, 15.9, "HELP ME, SON?", "dad"), (15.8, 16.9, "NOT NOW, DAD.", "kid"),
            (23.2, 24.6, "DAD...?", "kid"), (26.2, 27.8, "I'M HERE, SON.", "dad")],
    "bot": [(0.7, 1.9, "RACE YOU, SON?", "dad"), (1.8, 2.8, "YES, DAD!", "kid"),
            (7.8, 8.9, "KICK IT, SON!", "dad"), (8.8, 9.7, "YES, DAD!", "kid"),
            (14.8, 15.9, "HELP ME, SON?", "dad"), (15.8, 16.7, "YES, DAD!", "kid"),
            (22.6, 24.0, "HELP ME UP, SON?", "dad"), (24.0, 25.2, "ALWAYS, DAD.", "kid")],
}
CAPS = {
    "top": [(0.0, "NOT NOW, DAD."), (4.0, "HE RAN ALONE."), (7.4, ""), (11.2, "HE PLAYED ALONE."), (14.4, ""),
            (18.0, "HE CARRIED IT ALONE."), (20.8, ""), (27.0, "HE SAID NO. ALWAYS.\nDAD CAME. ALWAYS.")],
    "bot": [(0.0, "YES, DAD."), (7.4, ""), (14.4, ""), (20.8, ""), (26.4, "NOW IT'S HIS TURN.")],
}


def scene_at(s):
    return [sc for sc in SCENES if s >= sc[1]][-1]


# ------------------------------------------------------------------ poses
floor, mix, idle_ = D.floor, D.mix, D.idle


def at(name, t, x, heading, sc, z=0.0):
    return floor(pose3(name, t, (x, z), heading, S * sc))


def idle(x, heading, sc, s, off=0.0):
    return idle_(x, heading, sc, s, off)


def run_pose(x, sc, heading=RIGHT):
    st = STRIDE * sc
    return floor(pose3(RUN, RUN_A + ((x / st) % 1.0) * RUN_P, (x, 0.0), heading, S * sc))


def walk_pose(x, sc, heading, phase=0.0):
    st = 209.0 * sc                                # 07_01: one loop (1.2 s) covers ~209 units at scale 1
    return floor(pose3(WALK, 0.3 + ((abs(x) / st + phase) % 1.0) * 1.2, (x, 0.0), heading, S * sc))


def carry_pose(x, sc, heading, u):
    return floor(pose3(CARRY, 1.6 + (u * 1.0) % 2.4, (x, 0.0), heading, S * sc))


def sit_pose(x, sc, heading, s):
    return floor(pose3(SIT, 5.0 + (s % 1.0) * 0.3, (x, 0.0), heading, S * sc))


def kick_pose(x, sc, heading, ct):
    """10_01: run-up 4.0 -> kick at 4.99 -> follow-through"""
    p = pose3(KICK, ct, (x, 0.0), heading, S * sc)
    return floor(p)


def trip_pose(u, x, sc):
    q = pose3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), (x, 0.0), math.pi, S * sc)
    if u >= 0.42:
        dv = pose3(DIVE, lerp(3.3, 3.95, clamp((u - 0.5) / 0.45)), (x, 0.0), 0.0, S * sc)
        q = blend3(q, dv, smooth(clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


def pull(tp, pos, heading, sc_sit, sc_pull):
    a = D.pose_shared(PULL_A, tp, pos, heading, S * sc_sit, (PULL_A, PULL_B), 0.0)
    b = D.pose_shared(PULL_B, tp, pos, heading, S * sc_pull, (PULL_A, PULL_B), 0.0)
    return floor(a) if tp > 2.4 else a, floor(b)


# ------------------------------------------------------------------ who does what
DAD_C, KID_C = (246, 232, 206), (238, 238, 244)


def cast(panel, s):
    """-> list of (role, pose, scale, facing, expression); also returns world props state"""
    nm, t0, _, _, ks = scene_at(s)
    u = s - t0
    top = panel == "top"
    out, props = [], {}
    if nm == "race":
        KX, DX = -170.0, 120.0
        # the dad jogs in (motion in second one), asks
        dx = lerp(420.0, DX, smooth(clamp(u / 0.9)))
        dad = run_pose(dx, 1.0, LEFT) if u < 0.8 else idle(DX, LEFT, 1.0, s)
        if u < 0.9:
            dad = mix(dad, idle(DX, LEFT, 1.0, s), (u - 0.6) / 0.3)
        if top:
            kid = sit_pose(KX, ks, math.pi / 2, s)
            props["phone"] = True
            if u > 3.0:                              # he runs alone, into the dark; the camera goes with him
                v = u - 3.0
                x = DX + v * 470
                dad = mix(dad, run_pose(x, 1.0, RIGHT), v / 0.3)
                props["camx"] = smooth(clamp(v / 0.8)) * (x - DX + 60)
            elif u > 2.4:
                dad = mix(dad, at(SAD, 1.0 + (u - 2.4), DX, LEFT, 1.0), (u - 2.4) / 0.3)
            out += [("dad", dad, 1.0, -1 if u < 3.0 else 1, "warm" if u < 2.4 else "sad"),
                    ("kid", kid, ks, 1, "cold")]
            props["seat"] = KX
        else:
            kid = idle(KX, RIGHT, ks, s, 1.3)
            props["camx"] = 0.0
            if u > 2.8:                              # GO: side by side, the camera follows
                v = u - 2.8
                x = v * 470
                kid = mix(kid, run_pose(KX + x * 1.06 + 30, ks * 1.0, RIGHT), v / 0.25)
                dad = mix(dad, run_pose(DX - 160 + x, 1.0, RIGHT), v / 0.25)
                props["camx"] = smooth(clamp(v / 0.6)) * (x - 20)
                props["finish"] = KX + 30 + 3.2 * 470 * 1.06 + 40
            if u > 6.1:                              # the boy wins: joy
                w = u - 6.1
                fx = KX + 30 + 3.3 * 470 * 1.06
                kid = mix(kid, at(JOY, 0.9 + w % 1.6, fx, LEFT, ks), w / 0.3)
                dad = mix(dad, at(JOY, 1.3 + w % 1.6, fx - 260 + 120 * smooth(clamp(w / 0.6)), RIGHT, 1.0), w / 0.4)
                props["camx"] = 3.3 * 470 - 20
            out += [("dad", dad, 1.0, -1 if u < 2.8 else 1, "happy"),
                    ("kid", kid, ks, 1, "happy" if u > 1.8 else "warm")]
    elif nm == "ball":
        KX, DX = -20.0, -205.0
        props["camx"] = 30.0
        dad = idle(DX, RIGHT, 1.0, s)
        props["ball"] = (lerp(DX + 60, KX, smooth(clamp(u / 0.7))), 0.0)      # the dad rolls the ball in
        if top:
            dad = idle(-20, LEFT, 1.0, s)
            kid = sit_pose(-225, ks, math.pi / 2, s)
            props["seat"] = -225
            props["phone"] = True
            if u > 2.4:                              # he kicks it himself; nobody watches
                ct = min(5.6, 4.0 + (u - 2.4))
                dad = mix(dad, kick_pose(KX - 70 * (1 - clamp(ct - 4.0)), 1.0, RIGHT, ct), (u - 2.4) / 0.3)
                if u > 3.4:
                    k = u - 3.4
                    props["ball"] = (KX + 900 * k, 160 * math.sin(min(1.0, k * 1.4) * math.pi) * (1 - k * 0.3))
            if u > 4.6:
                dad = mix(dad, at(SAD, 1.0 + (u - 4.6), 60, LEFT, 1.0), (u - 4.6) / 0.4)
            out += [("dad", dad, 1.0, -1 if u < 2.4 or u > 4.6 else 1, "warm" if u < 4.6 else "sad"), ("kid", kid, ks, 1, "cold")]
        else:
            kid = idle(KX, LEFT, ks, s, 1.3)
            if u > 2.4:                              # run-up and a real kick: the net bulges
                ct = min(5.8, 4.0 + (u - 2.4))
                kx = KX - 90 * (1 - clamp(ct - 4.0))
                kid = mix(kid, kick_pose(kx, ks, RIGHT, ct), (u - 2.4) / 0.3)
                if u > 3.4:
                    k = clamp((u - 3.4) / 0.45)
                    props["ball"] = (lerp(KX, 340, k), 30 + 110 * math.sin(k * math.pi * 0.9))
                    props["net"] = clamp((u - 3.85) / 0.2) * (1 - clamp((u - 4.3) / 0.6))
            if u > 3.9:                              # GOAL: both jump for joy
                w = u - 3.9
                kid = mix(kid, at(JOY, 0.9 + w % 1.6, 20, LEFT, ks), w / 0.3)
                dad = mix(dad, at(JOY, 1.4 + w % 1.6, -200, RIGHT, 1.0), w / 0.3)
            out += [("dad", dad, 1.0, 1, "happy"), ("kid", kid, ks, -1 if u < 2.4 or u > 3.9 else 1, "happy" if u > 1.8 else "warm")]
            props["goal"] = True
        if top:
            props["goal"] = True
    elif nm == "bags":
        KX, DX = -200.0, 180.0
        dad = idle(DX, LEFT, 1.0, s)
        props["bags"] = {}
        if top:
            kid = sit_pose(KX - 40, ks, math.pi / 2, s)
            props["seat"] = KX - 40
            props["phone"] = True
            if u > 2.4:                               # two heavy bags, alone, slow
                x = DX - (u - 2.4) * 70
                dad = mix(dad, carry_pose(x, 1.0, LEFT, u), (u - 2.4) / 0.3)
                props["sweat"] = True
            props["bags"]["dad"] = 2 if u > 2.4 else 0
            out += [("dad", dad, 1.0, -1, "warm" if u < 2.4 else "tired"), ("kid", kid, ks, 1, "cold")]
        else:
            kid = idle(KX, RIGHT, ks, s, 1.3)
            if u > 2.3:                               # one bag each, side by side
                x = (u - 2.3) * 120
                dad = mix(dad, carry_pose(DX + 40 - x, 1.0, LEFT, u), (u - 2.3) / 0.3)
                kid = mix(kid, carry_pose(DX - 160 - x, ks, LEFT, u + 0.6), (u - 2.3) / 0.4)
                props["bags"] = {"dad": 1, "kid": 1}
            out += [("dad", dad, 1.0, -1, "happy" if u > 2.3 else "warm"), ("kid", kid, ks, -1 if u > 2.3 else 1,
                                                                             "happy" if u > 1.0 else "warm")]
        props["car"] = True
    else:                                             # years later
        if top:                                       # the son walks home in the rain ... and falls
            SX = 60.0
            sx = lerp(-300, SX, clamp(u / 1.7))
            son = walk_pose(sx, 1.0, RIGHT)
            if u > 1.7:
                son = trip_pose(u - 1.7, SX + 60 * smooth(clamp((u - 1.7) / 0.6)), 1.0)
            if u > 2.6:                               # pushes himself up to sitting on the curb
                sitp, _ = pull(0.3, (SX + 40, 0.0), LEFT, 1.0, 1.0)
                son = mix(son, sitp, (u - 2.6) / 0.6)
            dad = None
            if u > 3.6:                               # the dad runs in, from the dark
                bx = pull(0.3, (SX + 40, 0.0), LEFT, 1.0, 0.97)[1]["hip"][0]
                x = lerp(760, bx, smooth(clamp((u - 3.6) / 1.3)))
                dad = run_pose(x, 0.97, LEFT)
            tp = 0.3
            if u > 4.9:                               # the real pull-up
                tp = min(3.3, 0.3 + (u - 4.9) * 0.95)
                a, b = pull(tp, (SX + 40, 0.0), LEFT, 1.0, 0.97)
                son = mix(son, a, (u - 4.9) / 0.3)
                dad = mix(dad, b, (u - 4.9) / 0.3) if dad is not None else b
            props["curb"] = True
            if dad is not None:
                out.append(("old", dad, 0.97, -1 if u < 4.9 else 1, "warm"))
            out.append(("son", son, 1.0, 1 if u < 3.0 else -1, "sad" if u < 6.4 else "warm"))
            props["pull_t"] = tp
        else:                                         # the old dad on the bench asks; the son pulls HIM up
            OX, HB = 0.0, 0.52
            old, b0 = pull(0.3, (OX, 0.0), HB, 0.97, 1.0)
            bx = b0["hip"][0]
            sx = lerp(-600, bx, smooth(clamp(u / 1.4)))
            son = walk_pose(sx, 1.0, RIGHT) if u < 1.4 else b0
            if u < 1.7:
                son = mix(son, b0, (u - 1.3) / 0.4)
            tp = 0.3
            if u > 4.4:
                tp = min(3.3, 0.3 + (u - 4.4) * 0.95)
                a, b = pull(tp, (OX, 0.0), HB, 0.97, 1.0)
                old = mix(old, a, (u - 4.4) / 0.01)
                son = mix(son, b, (u - 4.4) / 0.3)
            props["bench"] = True
            props["pull_t"] = tp
            props["bench_x"] = old["hip"][0] if u < 4.4 else pull(0.3, (OX, 0.0), HB, 0.97, 1.0)[0]["hip"][0]
            out += [("old", old, 0.97, -1, "happy" if u > 3.2 else "warm"), ("son", son, 1.0, 1, "happy" if u > 3.2 else "warm")]
    return out, props


# ------------------------------------------------------------------ the look
OUTFIT = {   # role -> shirt, pants, sleeve, extra
    "dad": ((214, 150, 70), (60, 80, 118), "long", "knit"),
    "old": ((200, 140, 70), (70, 76, 96), "long", "knit"),
    "kid": ((66, 120, 210), (44, 52, 72), "short", None),
    "son": ((66, 120, 210), (40, 44, 58), "long", None),
}


def cam_for(s, which, props):
    nm, t0, _, _, _ = scene_at(s)
    u = s - t0
    push = 1 - 0.06 * smooth(clamp(u / 7.0))
    tx, ty = 20.0 + props.get("camx", 0.0), 110.0
    for b0, b1, txt, who in BUBBLES[which]:
        if b0 <= s < b1 + 0.5:
            k = smooth(clamp((s - b0) / 0.25)) * (1 - smooth(clamp((s - b1) / 0.5)))
            push *= 1 - 0.12 * k
            ty += 20 * k
    if nm == "later":                                 # slowly in on the pull-up
        k = smooth(clamp((u - 4.6) / 2.5))
        push *= 1 - 0.12 * k
        tx = lerp(tx, 40 if which == "top" else 40, k)
        ty += 15 * k
    return PCam((tx, ty, 0), 0.0, 0.03, 1050 * push, 1500, W, PH, 0.6)


def hexc(c, a=255):
    return tuple(int(v) for v in c) + (a,)


_SKY = {}


def sky(mood):
    """cached sky + far gradient per mood: night / day / dusk / rain"""
    if mood in _SKY:
        return _SKY[mood]
    yy = np.linspace(0, 1, PH, dtype=np.float32)[:, None, None]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    if mood == "day":
        a = np.array([96, 160, 226]) * (1 - yy) + np.array([255, 214, 160]) * yy
        sun = np.exp(-(((xx - 0.78) / 0.16) ** 2 + ((yy - 0.3) / 0.12) ** 2))
        a = a + np.array([255, 220, 140]) * sun * 0.7
    elif mood == "dusk":
        a = np.array([120, 70, 110]) * (1 - yy) + np.array([255, 170, 90]) * yy
        sun = np.exp(-(((xx - 0.72) / 0.18) ** 2 + ((yy - 0.52) / 0.14) ** 2))
        a = a + np.array([255, 200, 120]) * sun * 0.9
    elif mood == "rain":
        a = np.array([12, 16, 28]) * (1 - yy) + np.array([30, 38, 60]) * yy
    else:
        a = np.array([8, 12, 30]) * (1 - yy) + np.array([28, 40, 78]) * yy
    a = a * np.ones((PH, W, 1), np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    if mood == "night":                               # moon + stars
        rng = np.random.default_rng(2)
        for k in range(70):
            x, y, r = rng.uniform(0, W), rng.uniform(0, 420), rng.uniform(0.8, 2.2)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 230, 255, int(rng.uniform(90, 220))))
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((760, 140, 900, 280), fill=(200, 215, 255, 90))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)))
        d = ImageDraw.Draw(im)
        d.ellipse((790, 170, 870, 250), fill=(236, 240, 255, 255))
        d.ellipse((812, 162, 884, 234), fill=(16, 22, 48, 255))
    if mood in ("day", "dusk"):
        cx, cy = (842, 279) if mood == "day" else (778, 484)
        d.ellipse((cx - 50, cy - 50, cx + 50, cy + 50), fill=(255, 244, 210, 255))
    _SKY[mood] = im.resize((W * K, PH * K), Image.BILINEAR)
    return _SKY[mood]


def hills(st, cam, mood, camx):
    """parallax: far hills (0.15), trees (0.45), the ground plane drawn with the camera"""
    d = ImageDraw.Draw(st)
    gy = cam.pt((camx, FL, 0))[1]
    col_far = {"day": (120, 168, 120), "dusk": (150, 90, 80), "night": (20, 30, 56), "rain": (20, 26, 40)}[mood]
    col_mid = {"day": (70, 130, 70), "dusk": (110, 60, 56), "night": (14, 22, 42), "rain": (14, 18, 30)}[mood]
    col_gr = {"day": (96, 160, 74), "dusk": (120, 80, 60), "night": (16, 26, 40), "rain": (22, 26, 36)}[mood]
    off = -camx * 0.15
    pts = [(0, gy)]
    for x in range(0, W + 41, 40):
        pts.append((x, gy - 150 - 60 * math.sin((x - off) / 170) - 30 * math.sin((x - off) / 63)))
    pts.append((W, gy))
    poly(d, pts, hexc(col_far))
    off = -camx * 0.45
    rng = np.random.default_rng(5)
    for k in range(-2, 16):                           # trees, repeating
        x = (k * 170 + off) % (17 * 170) - 170
        h_ = 120 + 50 * ((k * 37) % 5) / 4
        line(d, [(x, gy), (x, gy - h_ * 0.6)], hexc(tuple(v * 0.7 for v in col_mid)), 10)
        ell(d, x, gy - h_ * 0.75, h_ * 0.35, h_ * 0.33, hexc(col_mid))
        ell(d, x - h_ * 0.12, gy - h_ * 0.85, h_ * 0.18, h_ * 0.16, hexc(tuple(min(255, v * 1.18) for v in col_mid)))
    d.rectangle((0, gy * K, W * K, PH * K), fill=hexc(col_gr))
    for k in range(-10, 30):                          # ground stripes move at 1.0: the run reads as speed
        x0 = k * 160 - (camx % 160)
        a, b = cam.pt((camx + x0 - 540, FL, 120)), cam.pt((camx + x0 - 470, FL, 120))
        line(d, [a, b], hexc(tuple(v * 1.12 for v in col_gr), 160), 4)
    line(d, [(0, gy), (W, gy)], hexc(tuple(v * 1.25 for v in col_gr)), 3)


def street(st, cam, mood):
    """years later: a city street with lamp posts; rain on top, golden dusk at the bottom"""
    d = ImageDraw.Draw(st)
    gy = cam.pt((0, FL, 0))[1]
    bcol = (18, 22, 38) if mood == "rain" else (120, 70, 66)
    rng = np.random.default_rng(8)
    x = -40
    while x < W + 40:                                 # the skyline
        w_, h_ = rng.uniform(90, 170), rng.uniform(180, 420)
        d.rectangle((x * K, (gy - 120 - h_) * K, (x + w_) * K, gy * K), fill=hexc(bcol))
        for j in range(int(h_ / 40)):
            for i in range(int(w_ / 36)):
                if rng.uniform() < 0.45:
                    wc = (255, 210, 120, 200) if mood == "rain" else (255, 220, 150, 160)
                    d.rectangle(((x + 12 + i * 36) * K, (gy - 120 - h_ + 20 + j * 40) * K, (x + 26 + i * 36) * K,
                                 (gy - 120 - h_ + 40 + j * 40) * K), fill=wc)
        x += w_ + 8
    road = (24, 26, 34) if mood == "rain" else (110, 72, 58)
    d.rectangle((0, (gy - 120) * K, W * K, PH * K), fill=hexc(tuple(v * 0.8 for v in road)))
    d.rectangle((0, gy * K, W * K, PH * K), fill=hexc(road))
    for lx in (-420, 420):                            # lamp posts with a pool of light
        top_ = cam.pt((lx, 520, -60))
        base = cam.pt((lx, FL, -60))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        lc = (255, 200, 120)
        gd.polygon([(top_[0] * K, top_[1] * K), ((top_[0] - 200) * K, (base[1] + 40) * K), ((top_[0] + 200) * K, (base[1] + 40) * K)],
                   fill=lc + (40,))
        gd.ellipse(((top_[0] - 40) * K, (top_[1] - 40) * K, (top_[0] + 40) * K, (top_[1] + 40) * K), fill=lc + (200,))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(16 * K)))
        d = ImageDraw.Draw(st)
        line(d, [base, top_], (30, 30, 36, 255), 9)
    if mood == "rain":                                # wet reflections
        for k in range(16):
            x = rng.uniform(0, W)
            line(d, [(x, gy + 20 + rng.uniform(0, 160)), (x + 30, gy + 20 + rng.uniform(0, 160))], (255, 200, 120, 50), 3)


def rain(st, t, heavy=1.0):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for k in range(int(110 * heavy)):
        x = rng.uniform(0, W)
        sp_ = rng.uniform(1100, 1600)
        y = (rng.uniform(0, PH) + t * sp_) % (PH + 80) - 40
        line(d, [(x, y), (x - 9, y + 38)], (170, 190, 230, 70), 2)


def phone(st, sp, z):
    """the phone glow at his hands, lighting his face blue"""
    hx = (sp["hl"][0] + sp["hr"][0]) / 2
    hy = (sp["hl"][1] + sp["hr"][1]) / 2
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    r = 90 * z
    gd.ellipse(((hx - r) * K, (hy - r * 1.4) * K, (hx + r) * K, (hy + r * 0.6) * K), fill=(120, 190, 255, 110))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(18 * K)))
    d = ImageDraw.Draw(st)
    w_, h_ = 13 * z, 22 * z
    d.rounded_rectangle(((hx - w_) * K, (hy - h_) * K, (hx + w_) * K, (hy + h_) * K), int(4 * z * K), fill=(200, 235, 255, 255),
                        outline=(14, 14, 18, 255), width=int(3 * K))


def soccer(st, cam, x, y):
    c = cam.pt((x, y + 16, 40))
    r = 16 * cam.scale_at((x, y, 40)) * 1.25
    d = ImageDraw.Draw(st)
    ell(d, c[0], c[1], r + 2, r + 2, (14, 14, 18, 255))
    ell(d, c[0], c[1], r, r, (248, 248, 250, 255))
    poly(d, [(c[0] + r * 0.4 * math.cos(a), c[1] + r * 0.4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 6)[:-1]],
         (20, 20, 24, 255))


def goal(st, cam, x, net, mood):
    d = ImageDraw.Draw(st)
    col = (250, 250, 250, 255) if mood != "night" else (150, 160, 190, 255)
    bulge = 60 * net
    p = lambda a, b, c=0: cam.pt((x + a, b, c))  # noqa
    for j in range(7):                                # the net
        line(d, [p(0, 230 * j / 6, -60), p(110 + bulge * math.sin(math.pi * j / 6), 230 * j / 6 * 0.8, 60)],
             col[:3] + (120,), 2)
    for j in range(5):
        line(d, [p(30 * j + bulge * 0.4, 0, -60 + 30 * j), p(30 * j + bulge * 0.4, 230 - 40 * j / 4, -60 + 30 * j)], col[:3] + (90,), 2)
    for zz in (-60, 60):
        line(d, [p(0, 0, zz), p(0, 230, zz)], col, 10)
    line(d, [p(0, 230, -60), p(0, 230, 60)], col, 10)


def suitcase(st, sp, hand, z, colr):
    hx, hy = sp[hand]
    d = ImageDraw.Draw(st)
    w_, h_ = 50 * z, 64 * z
    d.rounded_rectangle(((hx - w_) * K, (hy + 6 * z) * K, (hx + w_) * K, (hy + 6 * z + h_) * K), int(8 * z * K), fill=colr + (255,),
                        outline=(14, 14, 18, 255), width=int(3 * K))
    d.line(((hx - w_ * 0.6) * K, (hy + 6 * z + h_ * 0.5) * K, (hx + w_ * 0.6) * K, (hy + 6 * z + h_ * 0.5) * K),
           fill=tuple(int(v * 0.7) for v in colr) + (255,), width=int(3 * K))
    d.arc(((hx - 12 * z) * K, (hy - 4 * z) * K, (hx + 12 * z) * K, (hy + 14 * z) * K), 180, 360, fill=(14, 14, 18, 255), width=int(4 * K))


def car_(st, cam, x, mood):
    d = ImageDraw.Draw(st)
    P = lambda a, b: cam.pt((x + a, b, -80))  # noqa
    body = (70, 84, 120, 255) if mood == "night" else (200, 70, 52, 255)
    pts = [P(-210, 18), P(210, 18), P(210, 70), P(150, 80), P(90, 125), P(-80, 125), P(-140, 80), P(-210, 74)]
    poly(d, pts, body)
    line(d, pts + [pts[0]], (12, 12, 16, 255), 4)
    poly(d, [P(80, 82), P(70, 116), P(-10, 116), P(-10, 82)], (150, 190, 230, 255))
    poly(d, [P(-24, 82), P(-24, 116), P(-74, 116), P(-118, 82)], (150, 190, 230, 255))
    for wx in (-130, 130):
        c = P(wx, 18)
        r = 30 * cam.scale_at((x + wx, 18, -80))
        ell(d, c[0], c[1], r, r, (14, 14, 18, 255))
        ell(d, c[0], c[1], r * 0.45, r * 0.45, (150, 150, 160, 255))


def bench(st, cam, x, mood, curb=False):
    d = ImageDraw.Draw(st)
    if curb:
        a, b = cam.pt((-600, 0, 40)), cam.pt((600, 30, 40))
        d.rectangle((0, b[1] * K, W * K, a[1] * K), fill=(58, 62, 74, 255))
        line(d, [(0, b[1]), (W, b[1])], (90, 96, 110, 255), 3)
        return
    hy = 34
    for zz in (-20, 20):
        line(d, [cam.pt((x - 110, hy, zz)), cam.pt((x + 110, hy, zz))], (40, 24, 14, 255), 24)
        line(d, [cam.pt((x - 108, hy, zz)), cam.pt((x + 108, hy, zz))], (176, 122, 70, 255), 18)
    for o in (-90, 90):
        line(d, [cam.pt((x + o, hy, 0)), cam.pt((x + o, 0, 0))], (40, 24, 14, 255), 14)


def ribbon(st, cam, x):
    d = ImageDraw.Draw(st)
    for zz in (-120, 120):
        line(d, [cam.pt((x, 0, zz)), cam.pt((x, 200, zz))], (240, 240, 245, 255), 8)
    line(d, [cam.pt((x, 150, -120)), cam.pt((x, 150, 120))], (220, 40, 50, 255), 6)


def sweat(st, sp, z, t):
    d = ImageDraw.Draw(st)
    hx, hy = sp["head"]
    for k in range(3):
        ph = (t * 1.6 + k / 3) % 1.0
        ell(d, hx - 40 * z + k * 18 * z, hy - 20 * z + ph * 60 * z, 5 * z, 8 * z, (150, 200, 255, int(230 * (1 - ph))))


def burst(st, x, y, k, col=(255, 220, 120)):
    if not 0 < k < 1:
        return
    d = ImageDraw.Draw(st)
    for j in range(12):
        a = j * math.pi / 6
        r0, r1 = 40 + 120 * k, 70 + 200 * k
        line(d, [(x + r0 * math.cos(a), y + r0 * math.sin(a)), (x + r1 * math.cos(a), y + r1 * math.sin(a))], col + (int(255 * (1 - k)),), 5)


def counter(im, y, val, warm):
    d = ImageDraw.Draw(im)
    x0 = 60
    PW.spaced(d, x0 + 150, y, "TIMES HE SAID YES", font("Inter-SemiBold.otf", 24), (230, 230, 240, 220), 4)
    c = (255, 214, 120, 255) if warm else (255, 120, 110, 255)
    for j in range(4):                                # four slots fill up
        cx = x0 + 22 + j * 52
        on = val >= j + 1
        d.ellipse((cx - 18, y + 40, cx + 18, y + 76), fill=c if on else None, outline=(255, 255, 255, 120) if not on else c, width=3)
        if on:
            d.line((cx - 8, y + 58, cx - 2, y + 66, cx + 10, y + 50), fill=(30, 20, 10, 255), width=4)
    PW.spaced(d, x0 + 260, y + 34, f"{int(val)}", font("InterDisplay-Bold.otf", 48), c, 2)


# ------------------------------------------------------------------ one panel
def panel(which, s):
    warm = which == "bot"
    nm, t0, _, _, ks = scene_at(s)
    u = s - t0
    people, props = cast(which, s)
    cam = cam_for(s, which, props)
    mood = ("day" if warm else "night") if nm != "later" else ("dusk" if warm else "rain")
    st = Image.new("RGBA", (W * K, PH * K), (0, 0, 0, 255))
    st.alpha_composite(sky(mood))
    camx = props.get("camx", 0.0)
    if nm == "later":
        street(st, cam, mood)
    else:
        hills(st, cam, mood, camx)
    if props.get("car"):
        car_(st, cam, -330, mood)
    if props.get("goal"):
        goal(st, cam, 320, props.get("net", 0.0), mood)
    if "finish" in props:
        ribbon(st, cam, props["finish"])
    if props.get("bench"):
        bench(st, cam, props.get("bench_x", 0.0), mood)
    if "seat" in props:                              # a low wooden step under the boy on his phone
        kp = [p for r, p, *_ in people if r == "kid"][0]
        x, sy = kp["hip"][0], max(14.0, kp["hip"][1] - 10)
        d = ImageDraw.Draw(st)
        for zz in (-10, 30):
            line(d, [cam.pt((x - 70, sy, zz)), cam.pt((x + 70, sy, zz))], (30, 30, 40, 255), 22)
            line(d, [cam.pt((x - 68, sy, zz)), cam.pt((x + 68, sy, zz))], (110, 92, 110, 255), 16)
        for o in (-56, 56):
            line(d, [cam.pt((x + o, sy, 10)), cam.pt((x + o, 0, 10))], (30, 30, 40, 255), 12)
    if props.get("curb"):
        bench(st, cam, 0, mood, curb=True)
    if warm and nm != "later":                       # warm light behind them
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        c = cam.pt((camx, 120, 0))
        ImageDraw.Draw(g).ellipse(((c[0] - 360) * K, (c[1] - 260) * K, (c[0] + 360) * K, (c[1] + 260) * K), fill=(255, 220, 140, 50))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
    heads = {}
    for role, p, sc, fc, expr in sorted(people, key=lambda q: -q[1]["hip"][2]):
        sp = cam.pose(p)
        z = cam.scale_at(p["hip"])
        hm = 1.25 if role == "kid" and sc < 0.9 else 1.0
        dsh = ImageDraw.Draw(st)
        fx = (sp["fl"][0] + sp["fr"][0]) / 2
        fy = max(sp["fl"][1], sp["fr"][1])
        ell(dsh, fx, fy + 4, 70 * z * sc, 10 * z, (0, 0, 0, 110))
        light = (0.5, -0.85) if warm else (-0.5, -0.85)
        skin = (238, 238, 244) if role != "old" else (226, 220, 206)
        lift2.figure2(st, sp, S * z * sc, light=light, body=skin, alpha=1.0, head=hm)
        D.dress(st, sp, S * z * sc, light, OUTFIT[role], 1.0, teen=(role == "kid" and sc > 0.9))
        hr = 36 * S * z * sc * hm
        if role == "old":                            # grey hair: a little cap of grey
            hx_, hy_ = sp["head"]
            dd = ImageDraw.Draw(st)
            dd.chord(((hx_ - hr) * K, (hy_ - hr) * K, (hx_ + hr) * K, (hy_ + hr) * K), 200, 340, fill=(190, 192, 200, 255),
                     outline=(14, 14, 18, 255), width=int(3 * K))
        e = expr if expr in ("cry", "angry", "worried", "warm", "happy", "cold") else ("worried" if expr in ("sad", "tired") else "warm")
        D.face(ImageDraw.Draw(st), sp, z * sc, fc, e, s, hr)
        if props.get("phone") and role == "kid":
            phone(st, sp, z * sc)
        if props.get("sweat") and role == "dad":
            sweat(st, sp, z, s)
        n = props.get("bags", {}).get(role, 0)
        if n:
            suitcase(st, sp, "hr", z * sc, (120, 70, 50) if role == "dad" else (60, 90, 140))
            if n > 1:
                suitcase(st, sp, "hl", z * sc, (90, 60, 50))
        heads[role] = (sp["head"][0], sp["head"][1] - hr)
    if "ball" in props:
        bx, by = props["ball"]
        soccer(st, cam, bx, by)
    if nm == "ball" and warm and 3.85 < u < 4.8:      # GOAL burst
        c = cam.pt((370, 150, 0))
        burst(st, c[0], c[1], (u - 3.85) / 0.9)
    if nm == "race" and warm and 6.0 < u < 7.0:
        c = heads.get("kid", (540, 300))
        burst(st, c[0], c[1] - 20, (u - 6.0) / 1.0)
    if nm == "later" and props.get("pull_t", 0) > 2.0:  # the moment they are both standing: warm light
        k = smooth(clamp((props["pull_t"] - 2.0) / 1.0))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        c = cam.pt((60 if not warm else -20, 130, 0))
        ImageDraw.Draw(g).ellipse(((c[0] - 330 * k) * K, (c[1] - 300 * k) * K, (c[0] + 330 * k) * K, (c[1] + 300 * k) * K),
                                  fill=(255, 200, 110, int(70 * k)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
    if warm and nm == "later" and s > END - 2.4:     # the payoff: gold rays
        k = smooth(clamp((s - (END - 2.4)) / 2.0))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        c = cam.pt((-20, 130, 0))
        for j in range(14):
            ang = j / 14 * 2 * math.pi + s * 0.25
            L = 900 * k
            gd.polygon([(c[0] * K, c[1] * K), ((c[0] + math.cos(ang - 0.07) * L) * K, (c[1] + math.sin(ang - 0.07) * L) * K),
                        ((c[0] + math.cos(ang + 0.07) * L) * K, (c[1] + math.sin(ang + 0.07) * L) * K)], fill=(255, 210, 120, int(40 * k)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    if not warm and nm != "race" or (not warm and nm == "race"):
        if nm == "later":
            rain(st, s, 1.3)
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    for b0, b1, txt, who in BUBBLES[which]:
        if b0 <= s < b1 and who in heads:
            k = min(1.0, (s - b0) / 0.12) * (1 - smooth(clamp((s - b1 + 0.15) / 0.15)))
            k = k * (1 + 0.12 * math.sin(math.pi * min(1.0, (s - b0) / 0.2)))
            hx, hy = heads[who]
            D.bubble(lay, txt, hx, hy - 24, k * 1.15, warm)
    st.alpha_composite(lay)
    im = st.resize((W, PH), Image.LANCZOS)
    caps = [c for c in CAPS[which] if s >= c[0]]
    if caps and s < END:
        c0, txt = caps[-1]
        D.caption(im, 70, txt, smooth(prog(s, c0, c0 + 0.25)), warm)
    if s < END:
        counter(im, PH - 120, 0 if not warm else float(np.interp(s, *zip(*YES))), warm)
    return im


def frame_story(s):
    nm, t0, age, quote, _ = scene_at(s)
    endk = smooth(clamp((s - END) / 0.6))
    top = D.grade(panel("top", s), False, 0.65 * endk)
    bot = D.grade(panel("bot", s), True, 0.25 * endk)
    a = np.zeros((H, W, 3), np.float32)
    a[TOP_Y:TOP_Y + PH] = top
    a[BOT_Y:BOT_Y + PH] = bot
    a += np.random.default_rng(int(s * 30) % 7).normal(0, 3.0, (H, W))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    d.rectangle((0, PH, W, PH + 60), fill=(8, 8, 10, 255))
    d.line((0, PH, W, PH), fill=(255, 214, 120, 120), width=2)
    d.line((0, PH + 59, W, PH + 59), fill=(255, 214, 120, 120), width=2)
    u = s - t0
    if s < END:
        lab = f"{age}   {quote}" if quote else age
        PW.spaced(d, W / 2, PH + 12, lab, font("InterDisplay-Bold.otf", 34), (255, 214, 120, int(255 * smooth(prog(u, 0, 0.2)))), 3)
    if s >= END:
        v = s - END
        text(im, W / 2, 830, "HE ALWAYS SHOWED UP.", 66, a=smooth(prog(v, 0.2, 0.5)))
        text(im, W / 2, 950, "CALL YOUR DAD TODAY.", 66, col=GOLD, a=smooth(prog(v, 0.7, 1.0)))
    for c in CUTS:
        if abs(s - c) < 0.1:
            im = whip(im, 1 - abs(s - c) / 0.1)
    return np.asarray(im.convert("RGB"))


# ------------------------------------------------------------------ render + audio
VDUR = DUR / SPEED
NF = int(round(VDUR * FPS))
MUSIC, MUSIC_AT = "Reunited.mp3", 0.0


def render(i):
    return frame_story(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR), 0.0, 0.85, fin=0.3, fout=1.0)
    for b0, b1, txt, who in BUBBLES["top"]:          # "not now": a low soft thud
        if txt.startswith("NOT NOW"):
            mix_in(out, tone(70, 0.5, (1, 0.5), a=0.002, d=0.4), b0 / SPEED, 0.4, 0.0)
    for s_ in (6.25, 11.15, 17.85, 26.25):           # every YES lands: a chime
        for j, f0 in enumerate((1047, 1319, 1568, 2093)):
            mix_in(out, tone(f0, 0.8, (1,), a=0.005, d=0.7), s_ / SPEED + j * 0.07, 0.07, 0.0)
    kick = 7.4 + 3.4
    for at_ in (kick,):
        mix_in(out, noise(0.08, 4, lo=80, hi=2000)[:int(0.08 * SR)] * env(int(0.08 * SR), 0.001, 0.06), at_ / SPEED, 0.45, 0.0)
    mix_in(out, noise(0.5, 6, lo=300, hi=4000)[:int(0.5 * SR)] * env(int(0.5 * SR), 0.01, 0.4), (7.4 + 3.85) / SPEED, 0.2, 0.0)
    mix_in(out, noise(0.08, 9, lo=80, hi=2000)[:int(0.08 * SR)] * env(int(0.08 * SR), 0.001, 0.06), (7.4 + 3.4) / SPEED, 0.2, 0.0)
    fall = 20.8 + 2.1                                 # the fall in the rain
    mix_in(out, tone(60, 0.5, (1, 0.6), a=0.002, d=0.4), fall / SPEED, 0.6, 0.0)
    mix_in(out, noise(3.0, 11, lo=2000, hi=9000)[:int(3.0 * SR)] * env(int(3.0 * SR), 0.5, 1.0), 20.8 / SPEED, 0.06, 0.0)
    for c in CUTS:
        w_ = noise(0.3, 7, lo=400, hi=5000)[:int(0.3 * SR)] * np.linspace(0, 1, int(0.3 * SR)) ** 2
        mix_in(out, w_, c / SPEED - 0.25, 0.18, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 1.0, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "showedup"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.4, 2.2, 4.5, 6.6, 8.4, 11.0, 12.5, 16.0, 19.0, 22.2, 24.3, 26.6, 28.6, 30.5]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "showedup", "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "23",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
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
