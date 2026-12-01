#!/usr/bin/env python3
"""EGO vs LUCK vs TALENT vs DISCIPLINE: THE LEAP OF FAITH. A night swim race, 200 m from a moonlit beach to a dark
lighthouse, with a high rock in the middle: everyone must climb it and jump. A perspective follow camera, real capture
for every move: freestyle 125_06 (horizontal part 15.5-31.0), forward jump 16_05, climb 3 steps 13_35, show-off dance
93_03, broad jump 83_42 (belly flop), sad 79_71, scared 79_73, knocked back 90_18, laugh 79_70 / 14_18 / 13_14, joy 79_69.
A flashback for each one (lighthouse_fb) shows WHY he made it or didn't:
LUCK rides a current - it turns and takes him away (an old newspaper: he never had to train).
TALENT flies up the rock and jumps first... and stops 15 m short of a 200 m race (CRT video: 25 m was always easy).
EGO poses on the top for the crowd and belly-flops; they laugh (a phone reel: he trained for the camera, 0 laps).
DISCIPLINE is scared at the edge (5:00 AM, 10,000 laps nobody saw; scared every time, jumped anyway), jumps, is hit by a
wave (the counter goes UP), passes TALENT, climbs the steps and the lighthouse lights up.
EVERYONE SEES THE RACE. / NO ONE SEES THE LAPS.

    python3 stick/lighthouse.py --stills [t ...]   -> stick/lighthouse/stills.png   (t = video seconds)
    python3 stick/lighthouse.py stick/lighthouse.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lighthouse_bg as BG  # noqa
import lighthouse_fb as FBM  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
import track as T  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.3
S0 = 0.6               # the video starts mid-dive (motion in frame 0)
SWIM, SW_A, SW_P = "125/125_06", 15.5, 15.5
JUMP, DANCE, BROAD, SAD, SCARED, KOF, CLIMB, JOY, IDLE = ("016/16_05", "093/93_03", "083/83_42", "079/79_71", "079/79_73",
                                                          "090/90_18", "013/13_35", "079/79_69", "079/79_73")
LAUGH = [("079/79_70", 1.0, 5.6), ("014/14_18", 1.8, 4.4), ("013/13_14", 9.8, 13.6)]
NAMES = {"YOU": "DISCIPLINE"}
COL = {"EGO": (140, 80, 200), "LUCK": (70, 175, 95), "TALENT": (222, 178, 60), "YOU": None}
ZL = {"EGO": -270.0, "LUCK": -90.0, "TALENT": 90.0, "YOU": 270.0}       # lanes (z); EGO nearest the camera
FIN = BG.FIN
BLOCK_X, BLOCK_Y = -30.0, 0.0
WATER = (4, 34, 48)
CL0, CL1 = BG.CLIFF
TOPX, TOPY = CL1 - 40, BG.CLIFF_H
LANDX = CL1 + 170
CLB = CL0 - 30          # where they climb out of the water


def jump_x(ct):
    return (T.clip(JUMP).pts(ct, x0=0, floor=0, scale=1)["hip"][0] + 1) * S


def broad_x(ct):
    c = T.clip(BROAD)
    return (c.pts(ct, x0=0, floor=0, scale=1)["hip"][0] - c.pts(2.4, x0=0, floor=0, scale=1)["hip"][0]) * S


# ---------------------------------------------------------------- poses in the water
def swim_pose(x, z, ct, heading=0.0, depth=-20.0):
    p = pose3(SWIM, ct, (x, z), heading, S)
    return shift3(p, dy=depth - p["hip"][1])


def swim_ct(u, rate):
    return SW_A + (u * rate) % SW_P


def tread(name, ct, x, z, heading=0.0, above=46.0):
    """upright in the water: only the chest and head above the surface"""
    p = pose3(name, ct, (x, z), heading, S)
    return shift3(p, dy=above - p["neck"][1])


# ---------------------------------------------------------------- each swimmer's plan: (kind, duration, x0, x1)
ENTRY = 230.0
WAVE_AT = 19.6


def plan(nm):
    out = [("dive", 0.95, BLOCK_X, ENTRY)]
    climb = ("climb", 1.6, CLB, CLB + 120)
    if nm == "LUCK":     # slow strokes, a fast current under him... then it turns
        out += [("swim", 1.45, ENTRY, ENTRY + 200), ("current", 2.6, ENTRY + 200, 1500), ("swept", 60, 1500, 1500)]
    elif nm == "TALENT":
        out += [("swim", 6.0, ENTRY, CLB), climb, ("top", 0.45, TOPX, TOPX), ("leap", 1.0, TOPX, LANDX),
                ("swim", 3.8, LANDX, FIN - 300), ("tired", 60, FIN - 300, FIN - 300)]
    elif nm == "EGO":
        out += [("swim", 7.45, ENTRY, CLB), climb, ("top", 0.2, TOPX, TOPX), ("dance", 1.5, TOPX, TOPX),
                ("flop", 0.9, TOPX, LANDX - 40), ("splat", 0.5, LANDX - 40, LANDX - 40), ("cry", 1.5, LANDX - 40, LANDX - 40),
                ("back", 60, LANDX - 40, LANDX - 40)]
    else:
        v = 260.0
        x_hit = LANDX + v * (WAVE_AT - 16.6)
        back = 210.0
        rest = (FIN - 30) - (x_hit - back)
        out += [("swim", 11.45, ENTRY, CLB), climb, ("scared", 1.6, TOPX, TOPX), ("leap", 1.0, TOPX, LANDX),
                ("swim", WAVE_AT - 16.6, LANDX, x_hit), ("hit", 1.25, x_hit, x_hit - back),
                ("swim", rest / v, x_hit - back, FIN - 30), ("finclimb", 2.2, FIN - 30, FIN + 3 * BG.STEP[1] + 30),
                ("cheer", 60, FIN + 3 * BG.STEP[1] + 30, FIN + 3 * BG.STEP[1] + 30)]
    return out


PLANS = {nm: plan(nm) for nm in ZL}
NOBLEND = ("dive", "top", "scared", "leap", "flop", "dance")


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


RATE = {"LUCK": 0.5, "TALENT": 1.8, "YOU": 1.3, "EGO": 1.3}


def leap_pose(u, k, x0, x1, z, mood):
    """the real forward jump off the top, the fall, into the water and up"""
    if k < 0.35:
        ct = lerp(0.95, 1.4, k / 0.35)
        p = shift3(pose3(JUMP, ct, (x0 + jump_x(ct) * 1.2, z), 0.0, S), dy=TOPY)
    elif k < 0.85:
        q = (k - 0.35) / 0.5
        p = pose3(JUMP, 1.4, (lerp(x0 + jump_x(1.4) * 1.2, x1, q), z), 0.0, S)
        p = shift3(p, dy=TOPY * (1 - q * q) - 40 * q)
        if q > 0.6:
            p = blend3(p, swim_pose(x1, z, swim_ct(0, 1.0), depth=-40), smooth((q - 0.6) / 0.4))
    else:
        q = (k - 0.85) / 0.15
        p = swim_pose(x1, z, swim_ct(0, 1.0), depth=lerp(-60, -20, q))
    return p, mood


def raw_pose(nm, sg, u, z):
    kind, dur, x0, x1 = sg
    k = clamp(u / dur) if dur > 0 else 1.0
    x = lerp(x0, x1, k)
    if kind == "dive":     # the real forward jump off the sand, then stretched out into the water
        ct = lerp(0.95, 1.85, min(1.0, k / 0.62))
        p = pose3(JUMP, ct, (x0 + jump_x(ct) * 1.6, z), 0.0, S)
        if k > 0.45:
            q = swim_pose(x, z, swim_ct(0, 1.0))
            p = blend3(p, q, smooth(clamp((k - 0.45) / 0.45)))
        return p, "determined"
    if kind == "swim":
        return swim_pose(x, z, swim_ct(u + (z / 300), RATE[nm])), ("smug" if nm == "TALENT" else "determined")
    if kind == "current":   # barely swimming, flying along
        x = lerp(x0, x1, smooth(k) * 0.4 + k * 0.6)
        return swim_pose(x, z, swim_ct(u, RATE[nm])), "happy"
    if kind == "swept":     # the current turns: away, out of the lanes, into the dark
        zz = z + 520 * (1 - math.exp(-u * 0.9)) + 60 * u
        xx = x0 + 140 * (1 - math.exp(-u))
        return tread(SCARED, 0.5 + (u * 1.3) % 6.0, xx, zz, -math.pi / 2), "shocked"
    if kind == "climb":     # out of the water, up the first carved steps
        p = pose3(CLIMB, lerp(1.2, 4.5, k), (x, z), -math.pi / 2, S)   # 13_35 faces its lateral axis
        return shift3(p, dy=-10 * (1 - k)), ("smug" if nm == "TALENT" else "determined")
    if kind == "top":
        p = pose3(IDLE, 0.4 + u * 0.3, (x0, z), 0.0, S)
        return shift3(p, dy=TOPY), ("smug" if nm != "YOU" else "nervous")
    if kind == "scared":    # trembling at the edge, looking down
        p = pose3(SCARED, 0.6 + u * 1.1, (x0, z), 0.0, S)
        p = shift3(p, dx=3 * math.sin(u * 47), dy=TOPY)
        return p, "nervous"
    if kind == "leap":
        return leap_pose(u, k, x0, x1, z, "determined" if nm == "YOU" else "smug")
    if kind == "dance":
        p = pose3(DANCE, lerp(0.5, 3.0, k), (x0, z), -math.pi / 2, S)
        return shift3(p, dy=TOPY), "smug"
    if kind == "flop":      # a showy broad jump... then flat on the belly from the top
        if k < 0.35:
            ct = lerp(2.4, 3.0, k / 0.35)
            p = shift3(pose3(BROAD, ct, (x0 + broad_x(ct), z), 0.0, S), dy=TOPY)
            return p, "smug"
        q = (k - 0.35) / 0.65
        p = pose3(BROAD, 3.0, (lerp(x0 + broad_x(3.0), x1, q), z), 0.0, S)
        p = shift3(p, dy=TOPY * (1 - q * q))
        p = blend3(p, swim_pose(lerp(x0 + broad_x(3.0), x1, q), z, 12.2, depth=TOPY * (1 - q * q) - 2), smooth(clamp(q / 0.5)))
        return p, "shocked"
    if kind == "splat":
        return swim_pose(x0, z, 12.2, depth=-2 - 20 * k), "shocked"
    if kind == "cry":
        return tread(SAD, 1.0 + u * 0.8, x0, z, -math.pi / 2), "cry"
    if kind == "back":      # swims back, out of the race
        return swim_pose(x0 - 70 * u, z, swim_ct(u, 0.8), math.pi), "cry"
    if kind == "tired":
        return tread(SAD, 1.0 + (u * 0.7) % 7.0, x, z, 0.0), "tired"
    if kind == "hit":       # the wave: knocked back, under, back up
        p = tread(KOF, lerp(0.7, 1.45, clamp(k / 0.6)), lerp(x0, x1, smooth(clamp(k / 0.55))), z, math.pi)
        dip = -150 * math.sin(math.pi * clamp((k - 0.35) / 0.5))
        return shift3(p, dy=dip), "shocked" if k < 0.75 else "determined"
    if kind == "finclimb":  # 3 steps up out of the water onto the island
        p = pose3(CLIMB, lerp(1.2, 4.5, k), (x, z), -math.pi / 2, S)   # 13_35 faces its lateral axis
        return shift3(p, dy=-10 * (1 - k)), "determined"
    if kind == "cheer":
        p = pose3(JOY, 0.9 + u % 1.6, (x0, z), -math.pi / 2, S)
        return shift3(p, dy=BG.TOP_Y - 2), "happy"
    return pose3(IDLE, 0.4, (x, z), 0.0, S), "neutral"


def runner_pose(nm, s):
    i, sg, u, t0 = seg_of(nm, s)
    p, e = raw_pose(nm, sg, u, ZL[nm])
    if i > 0 and u < 0.15 and sg[0] not in NOBLEND:     # crossfade from the previous move
        prev = PLANS[nm][i - 1]
        q, _ = raw_pose(nm, prev, prev[1], ZL[nm])
        p = blend3(q, p, smooth(u / 0.15))
    return p, e, sg[0]


def xpos(nm, s):
    return runner_pose(nm, s)[0]["hip"][0]


# ---------------------------------------------------------------- the story clock and the camera
LUCK_CUR = seg_start("LUCK", "current")
LUCK_SWEPT = seg_start("LUCK", "swept")
TAL_CLIMB = seg_start("TALENT", "climb")
TAL_TOP = seg_start("TALENT", "top")
TAL_LEAP = seg_start("TALENT", "leap")
TAL_TIRED = seg_start("TALENT", "tired")
EGO_TOP = seg_start("EGO", "top")
EGO_DANCE = seg_start("EGO", "dance")
EGO_FLOP = seg_start("EGO", "splat")
EGO_BACK = seg_start("EGO", "back")
YOU_SCARED = seg_start("YOU", "scared")
YOU_LEAP = seg_start("YOU", "leap")
YOU_HIT = seg_start("YOU", "hit")
YOU_CLIMB = seg_start("YOU", "finclimb")
YOU_TOP = seg_start("YOU", "cheer")
LIT_AT = YOU_TOP - 0.1
STORY_END = YOU_TOP + 3.9


def pass_time():
    s = YOU_HIT + 1.3
    while xpos("YOU", s) < FIN - 300 and s < YOU_CLIMB:
        s += 0.05
    return s


YOU_PASS = pass_time()

# (from, who, yaw, dist, pitch)
SHOTS = [
    (0.0, "START", 1.05, 900, 0.14),
    (1.6, "PACK", 0.35, 1150, 0.22),
    (3.0, "LUCK", 0.45, 760, 0.22),
    (LUCK_SWEPT + 1.1, "TALENT", 0.42, 820, 0.2),
    (TAL_TOP, "TTOP", -0.32, 1150, 0.04),
    (EGO_TOP, "ETOP", -0.36, 900, 0.07),
    (YOU_SCARED, "YTOP", 1.2, 1150, 0.62),
    (YOU_LEAP + 0.1, "YLEAP", -0.36, 1050, 0.05),
    (YOU_LEAP + 1.2, "TTIRED", 0.5, 700, 0.25),
    (TAL_TIRED + 4.3, "YOU", 0.42, 680, 0.25),
    (YOU_PASS - 1.0, "PASS", 0.9, 850, 0.24),
    (YOU_CLIMB - 0.3, "FIN", 0.75, 900, 0.16),
]
SHOTS.sort(key=lambda sh: sh[0])


def cam_at(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    t0, who, yaw, dist, pitch = SHOTS[i]
    v = s - t0
    if who == "START":
        target = (BLOCK_X + 260, 90, 0.0)
        dist -= 120 * v
    elif who == "PACK":
        xs = [xpos(n, s) for n in ("EGO", "TALENT", "YOU")]
        target = (sum(xs) / 3 + 150, 60, 0.0)
    elif who == "TTOP":
        target = (TOPX + 120, 230 - 120 * smooth(prog(s, TAL_LEAP + 0.3, TAL_LEAP + 1.0)), ZL["TALENT"])
    elif who == "ETOP":
        target = (TOPX + 80, 300 - 200 * smooth(prog(s, EGO_FLOP - 0.6, EGO_FLOP)), ZL["EGO"])
    elif who == "YTOP":
        target = (TOPX + 150, 170 - 120 * smooth(prog(s, YOU_LEAP + 0.3, YOU_LEAP + 1.0)), ZL["YOU"])
        dist -= 80 * v
    elif who == "YLEAP":
        target = (TOPX + 140, 230 - 150 * smooth(prog(s, YOU_LEAP + 0.35, YOU_LEAP + 1.0)), ZL["YOU"])
    elif who == "TTIRED":
        target = (FIN - 250, 60, ZL["TALENT"])
    elif who == "FIN":
        target = (FIN + 120, 170 + 330 * smooth(prog(s, LIT_AT - 0.3, LIT_AT + 1.2)),
                  lerp(ZL["YOU"], 0.0, smooth(prog(s, LIT_AT - 0.3, LIT_AT + 1.2))))
        dist += 900 * smooth(prog(s, LIT_AT - 0.3, LIT_AT + 1.6))
        yaw -= 0.25 * smooth(prog(s, LIT_AT - 0.3, LIT_AT + 2.0))
    elif who == "PASS":
        target = (xpos("YOU", s) + 80, 60, ZL["YOU"] - 90)
    elif who == "LUCK" and s > LUCK_SWEPT:
        p, _, _ = runner_pose("LUCK", s)
        target = (p["hip"][0] + 60, 60, p["hip"][2] - 100)
    else:
        p, _, _ = runner_pose(who, s)
        target = (p["hip"][0] + 90, 60 + max(0.0, p["hip"][1] - 60), ZL[who])
    yaw += 0.05 * v
    cam = PCam(target, yaw, pitch, dist, 1500, W, H, 0.6)
    cam.tgt = target
    cam.nr = 0.85 if who in ("LUCK", "PACK", "TALENT") else 0.62
    return cam, i


def draw_swimmer(st, cam, nm, p, e):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    f = cam.facing(0.0)
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    figure(lay, sp, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(lay)
    if COL[nm]:
        outfit(d, sp, COL[nm], f, legs=False)
    face(d, sp, e, f, 0.0)
    z = sc / S
    if nm == "YOU":
        nx, ny = sp["neck"]
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    if nm == "EGO" and e not in ("shocked", "cry"):
        hx, hy = sp["head"]
        rrect(d, (hx - 4 * z - (34 * z if f < 0 else 0), hy - 10 * z, hx + (30 * z if f > 0 else 4 * z), hy + 2 * z), 4, (12, 12, 16, 255))
    # under the surface: faded + tinted (the water line at the swimmer)
    wl = cam.pt((p["hip"][0], 0.0, p["hip"][2]))[1]
    bb = lay.getbbox()
    if bb and bb[3] > wl * K:
        y0 = max(bb[1], int(wl * K))
        box = (bb[0], y0, bb[2], bb[3])
        a = np.asarray(lay.crop(box), np.float32)
        a[..., :3] = a[..., :3] * 0.6 + np.array((40, 120, 140)) * 0.4
        a[..., 3] *= 0.62
        lay.paste(Image.fromarray(a.astype(np.uint8), "RGBA"), box)
    st.alpha_composite(lay)
    return sp, sc


def foam(st, cam, x, z, s, size=1.0, seed=0):
    """white water around a swimmer's head and hands"""
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    for j in range(14):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(20, 90) * size
        ph = (s * 2.2 + rng.uniform(0, 1)) % 1.0
        v = (x + r * math.cos(a) + 40 * ph, 2, z + r * math.sin(a) * 0.6)
        sx, sy = cam.pt(v)
        rr = (6 + 10 * ph) * cam.scale_at(v) * size
        ell(d, sx, sy, rr * 1.6, rr * 0.6, BG.GLOW + (int(220 * (1 - ph)),))


def stroke_fx(st, cam, p, s, seed=0):
    """what makes a crawl read: a splash where each hand enters / leaves the water, white water from the kick,
    a small bow wave at the head"""
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed * 1000 + int(s * 30))
    sc0 = cam.scale_at(p["hip"])
    for h in ("hl", "hr"):
        hx, hy, hz = p[h]
        if -30 < hy < 14:            # the hand is crossing the surface
            k = 1 - abs(hy + 8) / 24
            for _ in range(int(10 * k) + 2):
                v = (hx + rng.uniform(-18, 18), max(0.0, rng.uniform(0, 46) * k), hz + rng.uniform(-14, 14))
                sx, sy = cam.pt(v)
                r = rng.uniform(3, 7) * sc0
                ell(d, sx, sy, r, r, (235, 255, 250, int(rng.uniform(150, 240))))
            sx, sy = cam.pt((hx, 0, hz))
            ell(d, sx, sy, 26 * sc0 * k + 6, 8 * sc0 * k + 3, BG.GLOW + (200,))
    fx = (p["fl"][0] + p["fr"][0]) / 2
    fz = (p["fl"][2] + p["fr"][2]) / 2
    for j in range(8):                # the kick
        ph = (s * 3.0 + j * 0.125) % 1.0
        v = (fx - 30 * ph + rng.uniform(-10, 10), 2 + 26 * math.sin(math.pi * ph) * rng.uniform(0.3, 1.0), fz + rng.uniform(-22, 22))
        sx, sy = cam.pt(v)
        r = (4 + 6 * (1 - ph)) * sc0
        ell(d, sx, sy, r, r, (235, 255, 250, int(220 * (1 - ph))))
    bx, by = cam.pt((p["head"][0] + 30, 1, p["head"][2]))
    for k_ in range(3):              # bow wave
        ph = (s * 2.0 + k_ / 3) % 1.0
        ell(d, bx - 30 * ph * sc0, by, (30 + 50 * ph) * sc0, (7 + 6 * ph) * sc0, BG.GLOW + (int(170 * (1 - ph)),))


def splash(st, cam, x, y, z, tau, big=1.0):
    if not (0 <= tau < 0.8):
        return
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(abs(int(x + z)))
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


def current_fx(st, cam, s):
    """LUCK's current: glowing streaks racing along his lane, then curling away"""
    if not (LUCK_CUR - 0.4 <= s < LUCK_SWEPT + 2.5):
        return
    d = ImageDraw.Draw(st)
    k_on = smooth(prog(s, LUCK_CUR - 0.4, LUCK_CUR + 0.2))
    turn = smooth(prog(s, LUCK_SWEPT - 0.3, LUCK_SWEPT + 0.8))
    lx = xpos("LUCK", min(s, LUCK_SWEPT))
    z0 = ZL["LUCK"]
    for j in range(26):
        ph = (s * 1.4 + j * 0.137) % 1.0
        off = (j * 53) % 120 - 60
        pts = []
        for q in range(7):
            u = ph + q * 0.03
            xx = lx - 500 + 1100 * u
            zz = z0 + off * 0.8
            if turn > 0:     # the stream bends away (+z)
                bend = max(0.0, xx - lx + 100)
                zz += turn * bend * 1.1
                xx = lx - 100 + (xx - lx + 100) * (1 - 0.7 * turn) if xx > lx - 100 else xx
            pts.append(cam.pt((xx, 3, zz)))
        a_ = int(150 * k_on * math.sin(math.pi * ph))
        line(d, pts, (120, 230, 200, a_), 4)


def wave_fx(st, cam, s):
    """the wave that hits DISCIPLINE: a dark ridge with a white crest, rolling in against the swimmers"""
    if not (YOU_HIT - 1.3 <= s < YOU_HIT + 1.2):
        return
    xh = PLANS["YOU"][[k for k, sg in enumerate(PLANS["YOU"]) if sg[0] == "hit"][0]][2]
    u = s - (YOU_HIT - 1.6)
    xw = xh + 520 - 360 * u            # crest position (moves toward the pier)
    hgt = 105 * math.sin(math.pi * clamp(u / 2.6)) + 15
    d = ImageDraw.Draw(st)
    zs = np.linspace(ZL["YOU"] - 140, ZL["YOU"] + 420, 30)
    back = [cam.pt((xw + 220, 0, z)) for z in zs]
    crest = [cam.pt((xw + 25 * math.sin(z * 0.02 + s * 3), hgt * (0.75 + 0.25 * math.cos(z * 0.013)), z)) for z in zs]
    front = [cam.pt((xw - 140, 0, z)) for z in zs]
    poly(d, back + crest[::-1], (22, 48, 86, 255))
    poly(d, crest + front[::-1], (36, 72, 120, 255))
    line(d, crest, (235, 244, 255, 255), 9)
    rng = np.random.default_rng(int(s * 30))
    for c in crest[::2]:
        for _ in range(3):
            ell(d, c[0] + rng.uniform(-20, 20), c[1] - rng.uniform(0, 26), 7, 5, (240, 248, 255, 230))


def cliff_h(x):
    """height of the rock at x (the carved steps, then the platform)"""
    run = (CL1 - 120 - CL0) / 12
    if x < CL0 or x > CL1:
        return -1e9
    return min(TOPY, (int((x - CL0) // run) + 1) * TOPY / 12)


def occluded(cam, v):
    """is the point hidden behind the rock from this camera?"""
    C = cam.C
    v = np.asarray(v, float)
    for t in np.linspace(0.03, 0.97, 48):
        p = C + (v - C) * t
        if abs(p[2]) <= BG.ZW + 200 and p[1] < cliff_h(p[0]):
            return True
    return False


def laughers(st, cam, s):
    """the crowd on top of the rock laughing at EGO's belly flop"""
    out = []
    if not (EGO_FLOP - 0.3 <= s < YOU_SCARED - 0.05):
        return out
    for i, (nm, a, b) in enumerate(LAUGH):
        ct = a + (s + i * 0.37) % (b - a)
        p = pose3(nm, ct, (TOPX - 30 - i * 25, ZL["EGO"] + 190 + i * 110), -0.6, S)
        p = shift3(p, dy=TOPY)
        if cam.depth(p["hip"]) < 200:
            continue
        sp = cam.pose(p)
        sc = S * cam.scale_at(p["hip"])
        figure(st, sp, sc, light=(0.4, -0.9), body=(190, 194, 206))
        face(ImageDraw.Draw(st), sp, "laugh", 1, s)
        out.append(sp)
    return out


TAG = {"EGO": (140, 80, 200), "LUCK": (52, 150, 80), "TALENT": (206, 150, 30), "YOU": (214, 44, 44)}
OUT_T = {"EGO": EGO_BACK, "LUCK": LUCK_SWEPT + 0.6, "TALENT": TAL_TIRED + 0.8}


def race_map(im, s, shot):
    """the top bar: a map from the beach to the lighthouse with the rock in the middle, one dot per swimmer;
    the followed one's metres left below"""
    dd = ImageDraw.Draw(im)
    x0, x1, y = 120, 930, 92
    dd.rounded_rectangle((40, 40, W - 40, 144), 52, fill=(30, 16, 40, 170))
    dd.line([(x0, y), (x1, y)], fill=(255, 255, 255, 120), width=6)
    for m in (25, 75):
        xm = lerp(x0, x1, m / 100)
        dd.line([(xm, y - 10), (xm, y + 10)], fill=(255, 140, 60, 255), width=4)
    xm = lerp(x0, x1, (CL0 + CL1) / 2 / FIN)        # the rock
    dd.polygon([(xm - 30, y + 18), (xm + 30, y + 18), (xm + 18, y - 22), (xm - 6, y - 30), (xm - 22, y - 14)], fill=(110, 108, 130, 255))
    dd.polygon([(xm + 18, y - 22), (xm + 18, y - 44), (xm + 36, y - 38), (xm + 18, y - 32)], fill=(255, 120, 40, 255))
    dd.ellipse((x0 - 46, y - 16, x0 - 14, y + 16), fill=(150, 150, 176, 255))
    lx = x1 + 40
    lc = (255, 240, 180) if s >= LIT_AT else (236, 232, 222)
    dd.polygon([(lx - 12, y + 26), (lx + 12, y + 26), (lx + 8, y - 16), (lx - 8, y - 16)], fill=lc + (255,))
    dd.rectangle((lx - 8, y - 4, lx + 8, y + 4), fill=(40, 60, 92, 255))
    dd.polygon([(lx - 11, y - 16), (lx + 11, y - 16), (lx, y - 30)], fill=(200, 60, 50, 255))
    for k_, nm in enumerate(("EGO", "LUCK", "TALENT", "YOU")):
        gone = nm in OUT_T and s >= OUT_T[nm]
        px = lerp(x0, x1, clamp(xpos(nm, min(s, OUT_T.get(nm, 99))) / FIN))
        py = y + (k_ - 1.5) * 7
        r = 17 if nm == "YOU" else 13
        col = (110, 100, 110) if gone else TAG[nm]
        dd.ellipse((px - r - 3, py - r - 3, px + r + 3, py + r + 3), fill=(255, 255, 255, 255))
        dd.ellipse((px - r, py - r, px + r, py + r), fill=col + (255,))
        if gone:
            dd.line([(px - 9, py - 9), (px + 9, py + 9)], fill=(255, 255, 255, 255), width=4)
            dd.line([(px - 9, py + 9), (px + 9, py - 9)], fill=(255, 255, 255, 255), width=4)
    who = SHOTS[shot][1]
    who = {"PASS": "YOU", "FIN": "YOU", "START": "YOU", "PACK": "TALENT", "TTOP": "TALENT", "ETOP": "EGO", "YTOP": "YOU", "YLEAP": "YOU",
           "TTIRED": "TALENT"}.get(who, who)
    n = counter_of(who, s)
    hitk = smooth(prog(s, YOU_HIT + 0.1, YOU_HIT + 0.3)) * (1 - smooth(prog(s, YOU_HIT + 1.3, YOU_HIT + 1.8))) if who == "YOU" else 0
    ncol = tuple(int(lerp(a_, b_, hitk)) for a_, b_ in zip((255, 255, 255), (255, 70, 60)))
    f_ = font("InterDisplay-Bold.otf", 30)
    lab = NAMES.get(who, who)
    tw = f_.getlength(lab) + 3 * len(lab)
    dd.rounded_rectangle((W / 2 - tw / 2 - 18, 160, W / 2 + tw / 2 + 18, 204), 22, fill=TAG[who] + (235,))
    PW.spaced(dd, W / 2, 164, lab, f_, (255, 255, 255, 255), 3)
    PW.spaced(dd, W / 2, 210, f"{n}", font("InterDisplay-Bold.otf", 120), ncol + (255,), 2)
    PW.spaced(dd, W / 2, 340, "METERS LEFT", font("Inter-SemiBold.otf", 30), (255, 236, 220, 255), 6)


def stext(im, x, y, txt, size, col=(246, 240, 226), a=1.0):
    """big serif text with a soft dark shadow, composited (so fades really fade)"""
    if a <= 0.01:
        return
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for dx, dy in ((4, 5), (-2, 5), (2, 7)):
        text(lay, x + dx, y + dy, txt, size, col=(20, 10, 30), a=0.5)
    text(lay, x, y, txt, size, col=col, a=1.0)
    if a < 0.999:
        lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(lay)


def counter_of(nm, s):
    x = min(xpos(nm, min(s, OUT_T.get(nm, 99))), FIN)
    return int(round(200 * clamp((FIN - x) / FIN)))


# ---------------------------------------------------------------- flashbacks: the story clock stops, a card plays
FBS = sorted([(LUCK_SWEPT + 1.0, "LUCK"), (EGO_FLOP + 0.9, "EGO"), (YOU_SCARED + 0.9, "YOU"), (TAL_TIRED + 4.25, "TALENT")])
TOTAL = STORY_END - S0 + sum(FBM.dur(n) for _, n in FBS)
_FRZ = {}


def vmap(t):
    """video clock * SPEED -> ("race", s) or ("fb", name, u, s_freeze)"""
    off = -S0
    for s0, nm in FBS:
        if t < s0 + off:
            return ("race", t - off)
        if t < s0 + off + FBM.dur(nm):
            return ("fb", nm, t - s0 - off, s0)
        off += FBM.dur(nm)
    return ("race", t - off)


def v_of(s):
    return (s - S0 + sum(FBM.dur(n) for s0, n in FBS if s0 <= s)) / SPEED


def frame(t):
    m = vmap(t)
    if m[0] == "fb":
        _, nm, u, s0 = m
        if s0 not in _FRZ:
            _FRZ[s0] = Image.fromarray(race_frame(s0, clean=True)).convert("RGBA")
        im = FBM.flashback(nm, u, _FRZ[s0])
        if u < 0.08:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(200 * (1 - u / 0.08)))))
        return np.asarray(im.convert("RGB"))
    return race_frame(m[1])


def race_frame(s, clean=False):
    s = min(s, STORY_END - 0.01)
    cam, shot = cam_at(s)
    lit = smooth(prog(s, LIT_AT, LIT_AT + 0.6))
    labels = []
    laugh_pts = []

    def extra(st):
        current_fx(st, cam, s)
        items = []
        for nm in ZL:
            p, e, kind = runner_pose(nm, s)
            if kind == "back" and s - EGO_BACK > 2.5:
                continue
            if kind == "swept" and s - LUCK_SWEPT > 2.6:
                continue
            if cam.depth(p["hip"]) < max(260, cam.nr * cam.depth(cam.tgt)):
                continue
            if occluded(cam, p["hip"]) and occluded(cam, p["head"]):
                continue
            items.append((cam.depth(p["hip"]), nm, p, e, kind))
        if YOU_HIT - 1.3 <= s < YOU_HIT + 1.2:
            xh = xpos("YOU", YOU_HIT)
            items.append((cam.depth((xh + 520 - 360 * (s - YOU_HIT + 1.6), 0, ZL["YOU"])), "_wave", None, None, None))
        for dep, nm, p, e, kind in sorted(items, key=lambda it: -it[0]):
            if nm == "_wave":
                wave_fx(st, cam, s)
                continue
            if kind in ("swim", "current", "back") and p["hip"][1] < 10:
                stroke_fx(st, cam, p, s, seed=len(nm))
            sp, sc = draw_swimmer(st, cam, nm, p, e)
            labels.append((nm, sp, sc, kind))
        for nm in ("LUCK", "TALENT", "YOU", "EGO"):
            splash(st, cam, ENTRY, 0, ZL[nm], s - 0.75, 0.9)
        splash(st, cam, LANDX, 0, ZL["TALENT"], s - (TAL_LEAP + 0.85), 1.3)
        splash(st, cam, LANDX - 40, 0, ZL["EGO"], s - EGO_FLOP, 2.0)
        splash(st, cam, LANDX, 0, ZL["YOU"], s - (YOU_LEAP + 0.85), 1.3)
        splash(st, cam, xpos("YOU", YOU_HIT + 0.4), 0, ZL["YOU"], s - (YOU_HIT + 0.35), 1.6)
        laugh_pts.extend(laughers(st, cam, s))

    im = BG.render(cam, s, lit, extra)
    dd = ImageDraw.Draw(im)
    for i, p in enumerate(laugh_pts):
        hx, hy = p["head"]
        PW.spaced(dd, hx, hy - 70 + 8 * math.sin(s * 14 + i), "HAHAHA", font("InterDisplay-Bold.otf", 36), (255, 255, 255, 255), 2)
    for nm, sp, sc, kind in labels:      # name tags: coloured pills
        hx, hy = sp["head"]
        if 0 < hx < W and 0 < hy < H and not (nm == "EGO" and kind == "back"):
            fs = max(18, int(14 + 9 * sc / S))
            f_ = font("InterDisplay-Bold.otf", fs)
            nm_ = NAMES.get(nm, nm)
            tw = f_.getlength(nm_) + 3 * len(nm_)
            y_ = hy - 60 * sc / S - 34
            dd.rounded_rectangle((hx - tw / 2 - 14, y_ - 4, hx + tw / 2 + 14, y_ + fs + 8), (fs + 12) // 2, fill=TAG[nm] + (235,))
            PW.spaced(dd, hx, y_, nm_, f_, (255, 255, 255, 255), 3)
    if not clean:
        st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
        pos = {nm: (sp["head"][0], sp["head"][1]) for nm, sp, sc, kind in labels}
        for who, a, b, txt in (("LUCK", LUCK_CUR + 0.4, LUCK_CUR + 2.0, "EASY!"),
                               ("LUCK", LUCK_SWEPT + 0.1, LUCK_SWEPT + 1.0, "NO NO NO!"),
                               ("TALENT", TAL_TOP + 0.05, TAL_LEAP + 0.3, "TOO EASY."),
                               ("EGO", EGO_DANCE + 0.1, EGO_DANCE + 1.5, "WATCH THIS!"),
                               ("TALENT", TAL_TIRED + 4.4, TAL_TIRED + 5.6, "I'M DONE.")):
            if who in pos:
                R.bubble(st2, s, a, b, txt, pos[who][0] + 40, pos[who][1] - 70, 38)
        im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    # header
    if s < 2.9 and not clean:
        a_ = smooth(prog(s, 0.7, 0.95)) * (1 - smooth(prog(s, 2.6, 2.9)))
        stext(im, W / 2, 440, "200 METERS.", 92, a=a_)
        stext(im, W / 2, 550, "1 LEAP OF FAITH.", 80, col=GOLD, a=a_ * smooth(prog(s, 1.0, 1.25)))
    if s < STORY_END - 3.2 and not clean:
        race_map(im, s, shot)
    if not clean and YOU_SCARED + 0.2 <= s < YOU_LEAP + 0.3:
        stext(im, W / 2, 440, "HE WAS SCARED.", 84, a=smooth(prog(s, YOU_SCARED + 0.2, YOU_SCARED + 0.45)))
    if YOU_HIT + 1.0 <= s < YOU_CLIMB - 0.4:
        a_ = smooth(prog(s, YOU_HIT + 1.3, YOU_HIT + 1.6)) * (1 - smooth(prog(s, YOU_CLIMB - 0.8, YOU_CLIMB - 0.4)))
        stext(im, W / 2, 440, "PUSHED BACK.", 90, a=a_)
        stext(im, W / 2, 550, "KEPT SWIMMING.", 90, col=GOLD, a=a_ * smooth(prog(s, YOU_HIT + 1.8, YOU_HIT + 2.1)))
    if s >= LIT_AT + 0.9:
        stext(im, W / 2, 300, "EVERYONE SEES THE RACE.", 64, a=smooth(prog(s, LIT_AT + 0.9, LIT_AT + 1.2)))
        stext(im, W / 2, 390, "NO ONE SEES THE LAPS.", 72, col=GOLD, a=smooth(prog(s, LIT_AT + 1.7, LIT_AT + 2.0)))
    if LIT_AT <= s < LIT_AT + 0.35:     # the flash when the lamp comes on
        k = 1 - (s - LIT_AT) / 0.35
        im.alpha_composite(Image.new("RGBA", im.size, (255, 240, 200, int(170 * k))))
    for j in range(1, len(SHOTS)):
        if abs(s - SHOTS[j][0]) < 0.1 and not clean:
            im = whip(im, 1 - abs(s - SHOTS[j][0]) / 0.1)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Crossing the Chasm.mp3", 134.0


def audio():
    vd = TOTAL / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, HIT - v_of(LIT_AT), vd), 0.0, 1.1, fin=0.02, fout=1.0)

    def splashsnd(at, g, ln=0.9, seed=5):
        mix_in(out, noise(ln, seed, lo=200, hi=6000)[:int(ln * SR)] * env(int(ln * SR), 0.005, ln * 0.7), at, g, 0.0)
    for k_ in range(4):
        splashsnd(max(0.0, v_of(0.75)) + k_ * 0.04, 0.35, 0.6, 11 + k_)
    splashsnd(v_of(TAL_LEAP + 0.85), 0.6, 0.9, 2)
    splashsnd(v_of(EGO_FLOP), 0.9, 1.0, 3)
    splashsnd(v_of(YOU_LEAP + 0.85), 0.7, 0.9, 6)
    splashsnd(v_of(YOU_HIT + 0.35), 0.8, 1.2, 4)
    mix_in(out, noise(1.6, 7, lo=80, hi=1500)[:int(1.6 * SR)] * env(int(1.6 * SR), 1.0, 0.4), v_of(YOU_HIT - 1.3), 0.5, 0.0)  # wave roar
    mix_in(out, tone(220, 1.6, (1, 2, 3), a=0.005, d=1.4), v_of(LIT_AT), 0.18, 0.0)                        # the lamp
    for s0, nm in FBS:     # rewind whoosh into each memory, a soft chime out
        at = v_of(s0 - 1e-3)
        mix_in(out, noise(0.5, 21, lo=300, hi=6000)[:int(0.5 * SR)] * env(int(0.5 * SR), 0.35, 0.1), at - 0.1, 0.25, 0.0)
        mix_in(out, tone(660, 0.8, (1, 2), a=0.01, d=0.6), at + 0.05, 0.06, 0.0)
    for t0, *_ in SHOTS[1:]:
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), v_of(t0) - 0.15, 0.1, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "lighthouse"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]]
        if not ts:
            st_ = [0.3, 1.2, LUCK_CUR + 0.8, LUCK_SWEPT + 0.6, TAL_CLIMB + 0.8, TAL_TOP + 0.2, TAL_LEAP + 0.6, EGO_DANCE + 0.7,
                   EGO_FLOP - 0.3, EGO_FLOP + 0.5, YOU_SCARED + 0.5, YOU_LEAP + 0.5, TAL_TIRED + 4.6, YOU_HIT - 0.3,
                   YOU_HIT + 1.8, YOU_PASS + 0.2, YOU_CLIMB + 1.0, LIT_AT + 0.5, STORY_END - 0.1]
            ts = [v_of(x) for x in st_] + [v_of(s0 - 1e-3) + FBM.dur(n) * 0.6 / SPEED for s0, n in FBS]
        cols = 8
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (240 * cols, 427 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t * SPEED)).resize((240, 427), Image.LANCZOS), ((j % cols) * 240, (j // cols) * 427))
        p = os.path.join(here, "lighthouse", "stills.png")
        sheet.save(p)
        print(p, "video", round(TOTAL / SPEED, 1), [round(t, 1) for t in ts])
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    NF = int(round(TOTAL / SPEED * FPS))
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
