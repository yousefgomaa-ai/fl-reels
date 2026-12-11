#!/usr/bin/env python3
"""WHO LASTS LONGEST? - a plank challenge in a dark arena, LIVE. Motivated, Talented, Disciplined, Ego, Obsessed.
Glossy 3D tube figures (segmented capsules, both legs and feet visible, a sphere head with one eye), a top 3/4 camera.

MOTIVATED drops first. TALENTED shows off push-ups and drops. DISCIPLINED drops. EGO collapses - OUT - the crowd
laughs. The hurt ego turns red and pushes himself back up (CMU 140_01, the push off the floor). OBSESSED drops.
A HURT EGO / IS UNBEATABLE.

The plank hold and the push-ups are built in code (CMU has no plank/push-up capture - tested with the owner); the
get-back-up is real capture.

    python3 stick/plank.py --stills [t ...]   -> stick/plank/stills.png   (t = video seconds)
    python3 stick/plank.py stick/plank-ego.mp4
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
from compare import ell, line, poly, rrect, ik, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "plank"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
MONO = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"
TITLE = "Motivated vs Talented vs Disciplined vs Ego vs Obsessed: Who Lasts Longest? 🔥 #shorts"
RED = (235, 50, 45)
GETUP = "140/140_01"

ORDER = ["MOTIVATED", "TALENTED", "DISCIPLINED", "EGO", "OBSESSED"]      # far lane -> near lane
LANE = {nm: 360.0 - 180.0 * i for i, nm in enumerate(ORDER)}
DROP = {"MOTIVATED": 2.6, "TALENTED": 5.4, "DISCIPLINED": 8.2, "EGO": 10.4, "OBSESSED": 15.9}
SHAKE0 = {"MOTIVATED": 1.4, "TALENTED": 4.4, "DISCIPLINED": 6.9, "EGO": 9.3, "OBSESSED": 14.4}
PUSHUPS = (0.9, 3.9)          # TALENTED shows off
T_LAUGH = 10.8
T_RAGE = 12.0                 # the red flares
T_UP0, T_UP1 = 12.4, 13.4     # the push off the floor (capture)
T_SET = 13.9                  # back in the plank
END_T = 17.4
STORY_END = 20.5

# ---------------------------------------------------------------- the body (world units, y up; head toward -x)
ARM_U, ARM_F = 44 * S, 42 * S
TORSO, THIGH, SHIN = 104 * S, 58 * S, 58 * S
HALF_SH, HALF_HIP = 21.0, 12.0
X0 = 0.0                      # hands


def plank_pose(z, k=0.0, sag=0.0, tremble=0.0, t=0.0, seed=0):
    """k: 0 = high plank (arms straight), 1 = chest on the floor; sag lowers the hips"""
    tr = tremble * (math.sin(t * 17 + seed) * 0.6 + math.sin(t * 29 + seed * 1.7) * 0.4) + 2.5 * math.sin(t * 2.4 + seed)   # shaking + breathing
    h = lerp(ARM_U + ARM_F - 1.5, 24, k) + tr * 0.6
    neck = np.array([X0 + 8 + tr * 0.3, h, z])
    L = TORSO + THIGH + SHIN
    ay = 12.0
    ax = neck[0] + math.sqrt(max(10.0, L * L - (h - ay) ** 2))
    ankle_c = np.array([ax, ay, z])
    d = ankle_c - neck
    hip = neck + d * (TORSO / L) + np.array([0, -sag + tr, 0])
    knee_c = neck + d * ((TORSO + THIGH) / L) + np.array([0, -sag * 0.4 + tr * 0.5, 0])
    p = {"neck": neck, "hip": hip}
    for side, sz in (("l", -1), ("r", 1)):
        p["k" + side] = knee_c + np.array([0, 0, sz * HALF_HIP])
        p["f" + side] = ankle_c + np.array([0, 0, sz * HALF_HIP])
        p["t" + side] = p["f" + side] + np.array([-3, -11, 0])
        hand = np.array([X0, 0.0, z + sz * (HALF_SH + 4)])
        sh = neck + np.array([0, -4, sz * HALF_SH])
        e2 = ik((sh[0], -sh[1]), (hand[0], -hand[1]), ARM_U, ARM_F, -1)
        p["s" + side] = sh
        p["e" + side] = np.array([e2[0], -e2[1], z + sz * (HALF_SH + 10)])
        p["h" + side] = hand
    p["head"] = neck + np.array([-26 * S, 22 * S, 0])
    return p


def lying_pose(z, t=0.0):
    p = plank_pose(z, 1.0, sag=18, t=t)
    for j in p:
        p[j] = p[j] * np.array([1, 0.0, 1]) + np.array([0, 1.0, 0]) * min(p[j][1], 14 + (16 if j == "head" else 0))
    return p


def capture_pose(z, tt):
    """the real push off the floor (140_01), laid along the lane (head toward -x)"""
    q = pose3(GETUP, tt, (X0 + 110, z), math.pi, S)
    p = {"neck": q["neck"], "hip": q["hip"], "head": q["head"]}
    for side in "lr":
        p["k" + side], p["f" + side], p["e" + side], p["h" + side] = q["k" + side], q["f" + side], q["e" + side], q["h" + side]
        p["s" + side] = q["neck"] + np.array([0, -4, (-1 if side == "l" else 1) * HALF_SH])
        p["t" + side] = q["f" + side] + np.array([-3, -11, 0])
    low = min(v[1] for v in p.values())
    for j in p:
        p[j] = p[j] + np.array([0, -low, 0])
    return p


def blendp(a, b, k):
    return {j: a[j] * (1 - k) + b[j] * k for j in a}


def collapse(nm, s, p_hold):
    u = s - DROP[nm]
    k = smooth(clamp(u / 0.7))
    return blendp(p_hold, lying_pose(LANE[nm], s), k)


def pose_of(nm, s):
    """(pose, state) state: hold | out | rage"""
    z = LANE[nm]
    i = ORDER.index(nm)
    trem = smooth(prog(s, SHAKE0[nm], SHAKE0[nm] + 0.8)) * (1.6 if nm == "MOTIVATED" else 1.0)
    trem = max(trem, 0.15)
    k = 0.0
    if nm == "TALENTED" and PUSHUPS[0] <= s < PUSHUPS[1]:
        u = s - PUSHUPS[0]
        k = 0.85 * (0.5 - 0.5 * math.cos(u * 2 * math.pi / 1.0))
    sag = 10 * smooth(prog(s, SHAKE0[nm], DROP[nm]))
    hold = plank_pose(z, k, sag, 2.2 * trem, s, i * 3.1)
    if nm == "EGO":
        if s < DROP["EGO"]:
            return hold, "hold"
        if s < T_UP0:
            return collapse(nm, s, hold), ("out" if s < T_RAGE else "rage")
        lie = lying_pose(z, s)
        if s < T_UP1:
            u = (s - T_UP0) / (T_UP1 - T_UP0)
            cp = capture_pose(z, lerp(1.62, 1.95, smooth(u)))
            return blendp(lie, cp, smooth(clamp(u / 0.25))), "rage"
        cp = capture_pose(z, 1.95)
        firm = plank_pose(z, 0.0, 0.0, 0.5, s, 7)
        return blendp(cp, firm, smooth(clamp((s - T_UP1) / (T_SET - T_UP1)))), "rage"
    if nm in DROP and s >= DROP[nm]:
        return collapse(nm, s, hold), "out"
    return hold, "hold"


# ---------------------------------------------------------------- capsule figure renderer
BONES = [("neck", "hip", 15), ("sl", "el", 9), ("el", "hl", 8), ("sr", "er", 9), ("er", "hr", 8),
         ("hip", "kl", 11), ("kl", "fl", 9.5), ("fl", "tl", 7), ("hip", "kr", 11), ("kr", "fr", 9.5), ("fr", "tr", 7),
         ("sl", "sr", 9)]


def shade(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def capsule(d, a, b, r, base, out_col):
    line(d, [a, b], out_col + (255,), 2 * r + 3.5)
    line(d, [a, b], base + (255,), 2 * r)
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1
    nx, ny = -dy / n, dx / n
    if ny > 0:
        nx, ny = -nx, -ny          # the normal that points up (toward the light)
    off = 0.4 * r
    line(d, [(a[0] - nx * off, a[1] - ny * off), (b[0] - nx * off, b[1] - ny * off)], shade(base, 0.62) + (255,), 0.55 * r)
    line(d, [(a[0] + nx * off, a[1] + ny * off), (b[0] + nx * off, b[1] + ny * off)], shade(base, 1.18) + (255,), 0.45 * r)


def sphere(d, c, r, base, out_col, eye_dir, eye=True):
    ell(d, c[0], c[1], r + 1.8, r + 1.8, out_col + (255,))
    for k in range(7):
        f = k / 7
        rr = r * (1 - 0.82 * f)
        ox, oy = -0.32 * r * f, -0.36 * r * f
        ell(d, c[0] + ox, c[1] + oy, rr, rr, shade(base, 0.62 + 0.6 * f) + (255,))
    if eye:     # eye_dir = list of (screen point, visibility) for the two eyes
        for (ex, ey), vis in eye_dir:
            if vis <= 0.08:
                continue
            ell(d, ex, ey, 0.17 * r * (0.45 + 0.55 * vis), 0.21 * r, (14, 14, 16, 255))
            ell(d, ex - 0.05 * r, ey - 0.07 * r, 0.05 * r, 0.05 * r, (230, 230, 235, 255))


def draw_figure(st, cam, p, base=(214, 216, 222), red=0.0):
    d = ImageDraw.Draw(st)
    items = []
    for a, b, r in BONES:
        m = (p[a] + p[b]) / 2
        items.append((cam.depth(m), "bone", a, b, r))
    items.append((cam.depth(p["head"]) + 6, "head", "head", None, 30))
    items.sort(key=lambda q: -q[0])
    out_col = (24, 24, 30)
    hp = cam.pt(p["head"])
    R3 = 30 * S
    eyes = []
    for side in (-1, 1):     # two eyes on the face (the face looks toward -x), seen as the camera sees them
        nrm = np.array([-math.cos(0.42), 0.12, side * math.sin(0.42)])
        nrm = nrm / np.linalg.norm(nrm)
        pt3 = p["head"] + nrm * R3 * 0.98
        to_cam = cam.C - pt3
        vis = float(np.dot(nrm, to_cam / np.linalg.norm(to_cam)))
        eyes.append((cam.pt(pt3), vis))
    for dep, kind, a, b, r in items:
        if kind == "head":
            sc = cam.scale_at(p["head"])
            col = base if red <= 0 else tuple(int(lerp(c, t, red * 0.35)) for c, t in zip(base, (255, 120, 110)))
            sphere(d, hp, 30 * S * sc, col, out_col, eyes)
        else:
            sc = cam.scale_at((p[a] + p[b]) / 2)
            col = base
            if red > 0 and (b in ("hl", "hr", "el", "er") or a in ("el", "er")):
                col = tuple(int(lerp(c, t, red)) for c, t in zip(base, (225, 40, 35)))
            elif red > 0:
                col = tuple(int(lerp(c, t, red * 0.3)) for c, t in zip(base, (255, 120, 110)))
            capsule(d, cam.pt(p[a]), cam.pt(p[b]), r * S * sc, col, out_col)


def floor_shadow(st, cam, p, a=0.55):
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for a_, b_, r in BONES:
        A = cam.pt(p[a_] * np.array([1, 0, 1]) + np.array([14, 0, 18]))
        B = cam.pt(p[b_] * np.array([1, 0, 1]) + np.array([14, 0, 18]))
        gd.line([(A[0] * q, A[1] * q), (B[0] * q, B[1] * q)], fill=(0, 0, 0, int(200 * a)), width=max(1, int(2.4 * r * cam.scale_at(p[a_]) * q)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * q)).resize(st.size, Image.BILINEAR))


# ---------------------------------------------------------------- arena
def rage(s):
    return smooth(prog(s, T_RAGE, T_RAGE + 0.4))


def world(cam, s, extra):
    st = Image.new("RGBA", (W * K, H * K), (16, 16, 19, 255))
    d = ImageDraw.Draw(st)
    P = lambda x, y, z: cam.pt((x, y, z))   # noqa
    rg = rage(s)
    laugh = 0.0
    # the stands: rows of grey heads beyond the far lane
    for row in range(9):
        zz = 900 + row * 95
        yy = row * 70
        poly(d, [P(-1600, yy, zz), P(1800, yy, zz), P(1800, yy + 70, zz + 95), P(-1600, yy + 70, zz + 95)], (26, 26, 30, 255))
        for x in np.arange(-1500, 1801, 70):
            xx = x + (row % 2) * 35
            hop = 14 * abs(math.sin(s * 9 + xx * 0.3)) * laugh
            hx, hy = P(xx, yy + 70 + 30 + hop, zz + 40)
            r = 26 * cam.scale_at((xx, yy, zz))
            g = 46 + (int(xx * 7 + row * 13) % 5) * 5
            d.pieslice(((hx - r * 1.3) * K, (hy + r * 0.5) * K, (hx + r * 1.3) * K, (hy + r * 2.6) * K), 180, 360, fill=(g, g, g + 3, 255))
            ell(d, hx, hy, r, r, (g + 8, g + 8, g + 11, 255))
    # floor
    poly(d, [P(-1600, 0, -1400), P(1800, 0, -1400), P(1800, 0, 900), P(-1600, 0, 900)], (44, 44, 48, 255))
    # light pool
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    pts = [P(130 + 420 * math.cos(a), 0, 60 + 520 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40)]
    lc = tuple(int(lerp(a, b, rg * 0.6)) for a, b in zip((235, 235, 240), (255, 70, 60)))
    gd.polygon([(x * q, y * q) for x, y in pts], lc + (150,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(70 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    for zz in np.arange(-450, 541, 180):       # lane lines
        line(d, [P(-500, 0, zz), P(900, 0, zz)], (150, 150, 158, 255), 3 * cam.scale_at((0, 0, zz)))
    line(d, [P(-90, 0, -450), P(-90, 0, 450)], (150, 150, 158, 255), 3 * cam.scale_at((-90, 0, 0)))
    # light beams from above
    beams = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams)
    top = P(100, 2400, 0)
    a_, b_ = P(-300, 0, -200), P(600, 0, 300)
    bd.polygon([((top[0] - 60) * q, -50 * q), ((top[0] + 60) * q, -50 * q), (b_[0] * q, b_[1] * q), (a_[0] * q, a_[1] * q)], lc + (40,))
    st.alpha_composite(beams.filter(ImageFilter.GaussianBlur(30 * q)).resize(st.size, Image.BILINEAR))
    if extra:
        extra(st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = (0.3 + 0.8 * np.exp(-(((xx - 540) / 650) ** 2 + ((yy - 1050) / 1000) ** 2)))[..., None]
    a = hq.bloom(np.clip(a * vig, 0, 255).astype(np.uint8), 0.45, thr=185)
    return Image.fromarray(a).convert("RGBA")


def aura(st, cam, p, amt, s):
    if amt <= 0.01:
        return
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    pul = 1 + 0.15 * math.sin(s * 10)
    for j in ("head", "neck", "hip", "kl", "kr", "fl", "fr", "el", "er", "hl", "hr"):
        x, y = cam.pt(p[j])
        r = 60 * cam.scale_at(p[j]) * pul
        gd.ellipse(((x - r) * q, (y - r) * q, (x + r) * q, (y + r) * q), (255, 40, 30, int(110 * amt)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 24))
    for _ in range(int(40 * amt)):
        j = ["hip", "neck", "kl", "head", "el"][int(rng.integers(5))]
        x, y = cam.pt(p[j] + np.array([rng.uniform(-120, 120), 0, rng.uniform(-60, 60)]))
        up = (s * 1.5 + rng.uniform()) % 1.0
        r = 3 * cam.scale_at(p[j])
        ell(d, x, y - up * 200 * cam.scale_at(p[j]), r, r, (255, 140, 90, int(230 * amt * (1 - up))))


# ---------------------------------------------------------------- camera
SHOTS = [  # (from, target x, z, yaw, pitch, dist)
    (0.0, 150, 0, 0.95, 0.6, 1450),
    (2.0, 120, LANE["MOTIVATED"] - 40, 0.85, 0.5, 820),
    (3.6, 120, LANE["TALENTED"] - 30, 0.7, 0.42, 800),
    (7.0, 120, LANE["DISCIPLINED"] - 30, 1.05, 0.5, 820),
    (9.2, 120, LANE["EGO"] + 30, 0.8, 0.48, 820),
    (T_RAGE - 0.1, 60, LANE["EGO"], 1.7, 0.28, 640),
    (14.2, 120, (LANE["EGO"] + LANE["OBSESSED"]) / 2, 0.95, 0.48, 900),
    (16.4, 150, LANE["EGO"], 0.9, 0.55, 900),
]
CUTS = [sh[0] for sh in SHOTS[1:]]


def cam_at(s):
    i = max(j for j in range(len(SHOTS)) if SHOTS[j][0] <= s)
    t0, x, z, yaw, pitch, dist = SHOTS[i]
    v = s - t0
    if i == 0:
        dist -= 110 * v
        yaw -= 0.03 * v
    elif t0 == 16.4:
        k = smooth(clamp(v / 3.0))
        dist = lerp(800, 1150, k)
        pitch = lerp(0.6, 0.75, k)
        z = lerp(LANE["EGO"], 0, k)
    else:
        dist -= 30 * v
        yaw += 0.04 * v
    return PCam((x, 40, z), yaw, pitch, dist, 1500, W, H, 0.56)


# ---------------------------------------------------------------- frame
def clock(s):
    return int(6.0 * s ** 1.25)


def frame_story(s):
    s = min(s, STORY_END - 0.01)
    cam = cam_at(s)
    labels = []

    def extra(st):
        people = []
        for nm in ORDER:
            p, state = pose_of(nm, s)
            people.append((cam.depth(p["hip"]), nm, p, state))
        for dep, nm, p, state in people:
            floor_shadow(st, cam, p)
        for dep, nm, p, state in sorted(people, key=lambda q: -q[0]):
            if dep < 250:
                continue
            base = (214, 216, 222) if state != "out" else (118, 118, 124)
            if nm == "EGO" and state == "rage":
                aura(st, cam, p, rage(s), s)
            draw_figure(st, cam, p, base, rage(s) if nm == "EGO" and state == "rage" else 0.0)
            labels.append((nm, cam.pt(p["head"] + np.array([0, 75, 0])), state))
        if T_RAGE <= s < T_RAGE + 0.7:     # the shockwave on the floor
            u = (s - T_RAGE) / 0.7
            d = ImageDraw.Draw(st)
            r = 60 + 700 * u
            pts = [cam.pt((110 + r * math.cos(a), 1, LANE["EGO"] + r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 40)]
            line(d, pts + [pts[0]], (255, 70, 55, int(255 * (1 - u))), 6)

    im = world(cam, s, extra)
    dd = ImageDraw.Draw(im)
    mono = font(MONO, 34)
    for nm, (x, y), state in labels:
        if not (0 < x < W and 0 < y < H):
            continue
        col = RED if (nm == "EGO" and rage(s) > 0.3) else (240, 240, 244)
        w = mono.getlength(nm) + 4 * len(nm)
        PW.spaced(dd, x, y - 20, nm, mono, (0, 0, 0, 160), 4)
        PW.spaced(dd, x, y - 22, nm, mono, col + (255,), 4)
        if state == "out" or (nm == "EGO" and DROP["EGO"] + 0.3 <= s < T_UP1):
            PW.spaced(dd, x + w / 2 + 50, y - 22, "OUT", mono, RED + (255,), 4)
            if nm == "EGO" and s >= T_UP0:      # the OUT gets struck through
                k = smooth(clamp((s - T_UP0) / 0.3))
                dd.line([(x + w / 2 + 10, y - 4), (x + w / 2 + 10 + 80 * k, y - 4)], fill=(255, 255, 255, 255), width=5)
    # HAHAHA
    lg = 0.0      # (removed: owner)
    if lg > 0:
        for i, (x, y) in enumerate(((300, 470), (700, 430), (520, 560), (860, 560), (250, 650), (640, 680))):
            PW.spaced(dd, x, y + 8 * math.sin(s * 15 + i), "HAHAHA", font(MONO, 46 + 6 * (i % 3)), (255, 255, 255, int(255 * lg)), 2)
    # HUD
    on = int(s * 2) % 2 == 0
    dd.ellipse((40, 84, 62, 106), fill=RED + ((255 if on else 110),))
    PW.spaced(dd, 98, 74, "LIVE", font(MONO, 34), (255, 255, 255, 255), 4)
    c = clock(s)
    PW.spaced(dd, 960, 74, f"{c // 60}:{c % 60:02d}", font(MONO, 40), ((RED if rage(s) > 0.5 else (255, 255, 255))) + (255,), 4)

    def say(t0, t1, txt, y=300, size=96, col=(246, 246, 250)):
        if t0 <= s < t1:
            a_ = smooth(prog(s, t0, t0 + 0.2)) * (1 - smooth(prog(s, t1 - 0.2, t1)))
            PW.spaced(dd, W / 2, y, txt, font(MONO, size), col + (int(255 * a_),), 6)
    say(0.35, 2.0, "WHO LASTS", y=250)
    say(0.55, 2.0, "LONGEST?", y=360, col=RED)
    if s >= END_T:
        a1 = smooth(prog(s, END_T, END_T + 0.3))
        a2 = smooth(prog(s, END_T + 0.8, END_T + 1.1))
        PW.spaced(dd, W / 2, 250, "A HURT EGO", font(MONO, 92), (246, 246, 250, int(255 * a1)), 6)
        PW.spaced(dd, W / 2, 360, "IS UNBEATABLE", font(MONO, 84), RED + (int(255 * a2),), 6)
    if T_RAGE <= s < T_RAGE + 0.2:
        im.alpha_composite(Image.new("RGBA", im.size, (255, 50, 40, int(150 * (1 - (s - T_RAGE) / 0.2)))))
    for cs in CUTS:
        if abs(s - cs) < 0.1:
            im = whip(im, 1 - abs(s - cs) / 0.1)
    return im


VDUR = STORY_END / SPEED
NF = int(round(VDUR * FPS))


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    acc = None
    for k in range(2):      # a touch of motion blur: smoother movement
        f = frame((i + k / 2) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "Hitman.mp3", 52.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.7, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED
    for nm, t in DROP.items():      # a body hits the mat
        mix_in(out, noise(0.35, 3 + len(nm), lo=40, hi=900)[:int(0.35 * SR)] * env(int(0.35 * SR), 0.002, 0.2), V(t + 0.4), 0.9, 0.0)
        mix_in(out, tone(60, 0.4, (1, 2), a=0.002, d=0.25), V(t + 0.4), 0.6, 0.0)
    for k in range(4):       # heartbeat before the rage
        mix_in(out, tone(50, 0.25, (1, 2), a=0.003, d=0.15), V(T_LAUGH + 0.3 + k * 0.32), 0.7, 0.0)
    mix_in(out, tone(42, 1.4, (1, 2, 3), a=0.002, d=1.0), V(T_RAGE), 1.0, 0.0)
    mix_in(out, noise(0.8, 77, lo=40, hi=1200)[:int(0.8 * SR)] * env(int(0.8 * SR), 0.002, 0.5), V(T_RAGE), 0.9, 0.0)
    mix_in(out, tone(55, 2.0, (1, 1.5), a=0.3, d=1.5) * 0.5, V(T_UP0), 0.5, 0.0)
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
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.0, 2.3, 3.0, 4.2, 5.8, 7.6, 8.6, 9.8, 11.0, 11.8, 12.3, 12.9,
                                                   13.6, 14.8, 16.3, 17.0, 18.0, 19.0, 20.3]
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
