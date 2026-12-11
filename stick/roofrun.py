#!/usr/bin/env python3
"""THE ROOFTOP RUN - long-form (landscape 1920x1080, ~2:30). A kid everyone told to stop jumping; one night his mother
can't breathe, the roads are jammed, and the only open pharmacy is across the city - over the rooftops.

HOOK  0:00  night, rain: he sprints along a roof edge and leaps a huge gap between two buildings (slow motion), traffic
            and sirens far below, a timer 06:12. Freeze in the air: EVERYONE TOLD HIM TO STOP JUMPING. VHS rewind.
CH 1  0:08  the neighbourhood by day: he vaults benches and walls; neighbours shout GET DOWN!; TOLD TO STOP: 1 -> 247.
(next: the night, the empty inhaler, 12:00; the run over the roofs and back; the same leap; 00:09; IT WAS TRAINING.)

Motion (all CMU): run 09_01, running leap 49_04, hurdle 127_25, point 18_11, idle 79_73, joy 79_69, walk 07_01.

    python3 stick/roofrun.py --stills [t ...]   -> stick/roofrun/stills.png   (t = video seconds)
"""
import math
import os
import sys

os.environ.setdefault("TP_WIDE", "1")
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import race as R  # noqa
import hq  # noqa
import brand  # noqa
import plank as PK  # noqa
import biz as BZ  # noqa
from biz import figure3, box, pool, beam, sky, P3, walk3, run3, loop3, blendp, WHITE, GREY  # noqa
from janitor import clip_poly, seg3, poly3, ground3, finish, letterbox, caption, name_card, vhs, haze, dust, cap  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
import subprocess  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "roofrun"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
JUMP, J_C0, J_C1, J_A1, J_L1 = "049/49_04", 1.12, 1.33, 1.78, 2.05
HURD, HU_A, HU_B = "127/127_25", 0.5, 1.15
POINT, IDLE, JOY = "018/18_11", "079/79_73", "079/79_69"
KID = (234, 236, 242)
CAP_COL = (236, 120, 40)
RED = (235, 70, 60)
RV = 640.0                    # run speed

# ---------------------------------------------------------------- timeline
T_LEAP = 1.55                 # takeoff (crouch starts)
TC, TL = 0.18, 0.22
AIR = 1.6                     # slow-motion air time in the hook
T_FREEZE = T_LEAP + TC + AIR * 0.55
T_REW0, T_REW1 = T_FREEZE + 1.6, T_FREEZE + 2.6
CH1 = T_REW1 + 0.2
CH1_END = CH1 + 15.0


# ---------------------------------------------------------------- the night city (hook)
GAP0, GAP1 = 0.0, 520.0       # the gap between roof A (x < 0) and roof B (x > 520)
ROOF_B = -70.0                # roof B is a little lower
STREET = -1700.0


def skyline(d, cam, z=2600, seed=3, col=(26, 28, 46), lit=0.45, x0=-3000, x1=3600):
    """biz.skyline with windows that survive steep camera angles"""
    rng = np.random.default_rng(seed)
    x = x0
    while x < x1:
        w = rng.uniform(220, 380)
        h = rng.uniform(600, 1700)
        box(d, cam, x, x + w, 0, h, z, z + 200, col, top=False)
        for wy in np.arange(80, h - 60, 110):
            for wx in np.arange(x + 30, x + w - 40, 70):
                if rng.uniform() < lit:
                    a, b = cam.pt((wx, wy, z - 1)), cam.pt((wx + 34, wy + 50, z - 1))
                    rrect(d, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), 1, (240, 200, 120, 255))
        x += w + rng.uniform(20, 120)


def tower(d, cam, x0, x1, z0, z1, top, col, seed, lit=0.45):
    """a building block from the street up to `top`, lit windows on the side facing the camera"""
    poly3(d, cam, [(x0, STREET, z0), (x1, STREET, z0), (x1, top, z0), (x0, top, z0)], col + (255,))
    side_x = x1 if cam.C[0] > x1 else (x0 if cam.C[0] < x0 else None)
    if side_x is not None:
        poly3(d, cam, [(side_x, STREET, z0), (side_x, STREET, z1), (side_x, top, z1), (side_x, top, z0)], tuple(int(v * 0.7) for v in col) + (255,))
    rng = np.random.default_rng(seed)
    for y in np.arange(top - 120, STREET + 100, -150):
        for x in np.arange(x0 + 50, x1 - 60, 110):
            if rng.uniform() < lit and cam.depth((x, y, z0)) > 60:
                q = clip_poly([np.array(p, float) for p in ((x, y, z0 - 1), (x + 60, y, z0 - 1), (x + 60, y + 80, z0 - 1), (x, y + 80, z0 - 1))], cam)
                if len(q) >= 3:
                    poly(d, q, ((255, 214, 140) if rng.uniform() < 0.8 else (140, 200, 255)) + (255,))


def roof_props(st, d, cam, x0, x1, top, seed, s):
    rng = np.random.default_rng(seed)
    # parapet
    poly3(d, cam, [(x0, top, -260), (x1, top, -260), (x1, top + 40, -260), (x0, top + 40, -260)], (70, 72, 86, 255))
    # water tank
    tx = rng.uniform(x0 + 150, x1 - 150) if x1 - x0 > 400 else (x0 + x1) / 2
    box(d, cam, tx - 70, tx + 70, top, top + 60, 180, 320, (60, 60, 70))
    PK.capsule(d, cam.pt((tx, top + 110, 250)), cam.pt((tx, top + 230, 250)), 60 * cam.scale_at((tx, top + 170, 250)), (150, 150, 160), (40, 40, 48))
    # AC units + a satellite dish
    for k in range(2):
        ax = rng.uniform(x0 + 80, x1 - 80)
        box(d, cam, ax - 40, ax + 40, top, top + 50, 80 + k * 40, 130 + k * 40, (120, 124, 136))
    dx = rng.uniform(x0 + 100, x1 - 100)
    seg3(d, cam, np.array([dx, top, 260]), np.array([dx, top + 110, 260]), (120, 120, 130, 255), 5)
    c = cam.pt((dx, top + 130, 250))
    r = 34 * cam.scale_at((dx, top + 130, 250))
    ell(d, c[0], c[1], r, r * 0.8, (200, 200, 210, 255))
    # laundry line
    p0, p1 = np.array([x0 + 60, top + 170, 120]), np.array([x0 + 360, top + 170, 120])
    seg3(d, cam, p0, p1, (200, 200, 210, 200), 2)
    for k, col in enumerate(((220, 60, 60), (60, 120, 220), (240, 220, 90))):
        u = 0.25 + 0.25 * k
        a = p0 + (p1 - p0) * u
        sw = 8 * math.sin(s * 3 + k)
        q = clip_poly([a + np.array([-24, 0, 0]), a + np.array([24, 0, 0]), a + np.array([24 + sw, -70, 0]), a + np.array([-24 + sw, -70, 0])], cam)
        if len(q) >= 3:
            poly(d, q, col + (255,))


def traffic(st, cam, s):
    """the jammed street far below: head/tail lights + sirens"""
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for lane, (col, v) in enumerate((((255, 230, 180), 0.0), ((255, 60, 50), 0.0), ((255, 230, 180), 6.0))):
        for j in range(40):
            x = -2500 + j * 150 + (s * v) % 150
            z = -200 + lane * 160
            if cam.depth((x, STREET, z)) < 50:
                continue
            a = cam.pt((x, STREET + 10, z))
            r = 9 * cam.scale_at((x, STREET, z)) + 1
            gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), col + (230,))
    for j, x in enumerate((-300, 700)):     # flashing sirens
        on = int(s * 6 + j) % 2
        a = cam.pt((x, STREET + 40, 0))
        r = 60 * cam.scale_at((x, STREET, 0)) + 6
        gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), ((255, 40, 40) if on else (40, 90, 255)) + (200,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * q)).resize(st.size, Image.BILINEAR))


def rain(st, s, n=320, a=110):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 40))
    for _ in range(n):
        x, y = rng.uniform(-100, W), rng.uniform(0, H)
        line(d, [(x, y), (x + 12, y + 50)], (170, 190, 230, a), 2)


def kid_leap(u, x0, x1, z, air, apex=180.0, y0=0.0, y1=ROOF_B):
    """u: time since the crouch; returns (pose, phase)"""
    J = "049/49_04"
    if u < TC:
        return shift3(P3(J, lerp(J_C0, J_C1, u / TC), x0, z, 0.0), 0, y0, 0), "drive"
    if u < TC + air:
        k = (u - TC) / air
        p = P3(J, lerp(J_C1, J_A1, k), lerp(x0, x1, k), z, 0.0)
        return shift3(p, 0, lerp(y0, y1, k) + 4 * apex * k * (1 - k), 0), "air"
    v = clamp((u - TC - air) / TL)
    return shift3(P3(J, lerp(J_A1, J_L1, v), x1, z, 0.0), 0, y1, 0), "land"


def hook_pose(s):
    x_take = GAP0 - 40
    x_land = GAP1 + 120
    if s < T_LEAP:
        x = x_take - RV * (T_LEAP - s)
        return run3(x, x, 0, 0.0), x
    u = s - T_LEAP
    p, ph = kid_leap(u, x_take, x_land, 0, AIR)
    ue = u - TC - AIR - TL
    if ue > -0.08:          # after the landing he runs on (replay only)
        x = x_land + RV * max(0.0, ue)
        p = blendp(p, shift3(run3(x, x, 0, 0.0), 0, ROOF_B, 0), smooth(clamp((ue + 0.08) / 0.2)))
    return p, p["hip"][0]


T_LAND = T_LEAP + TC + AIR


def hook_scene(st, s, freeze=True):
    s_ = min(s, T_FREEZE) if freeze else s
    p, hx = hook_pose(s_)
    k = smooth(prog(s_, T_LEAP - 0.6, T_LEAP + TC + 0.3))
    run_t = (hx + 160, 150, 0)
    gap_t = ((GAP0 + GAP1) / 2 + 40, 230, 0)
    tg = tuple(lerp(a_, b_, k) for a_, b_ in zip(run_t, gap_t))
    yaw, pit, dist = lerp(-0.25, -0.12, k), lerp(0.08, 0.2, k), lerp(900, 1650, k)
    if not freeze:          # replay: after the landing the camera follows him again, with a hit of shake
        k2 = smooth(prog(s_, T_LAND, T_LAND + 0.9))
        tg = tuple(lerp(a_, b_, k2) for a_, b_ in zip(tg, (hx + 160, ROOF_B + 150, 0)))
        yaw, pit, dist = lerp(yaw, -0.3, k2), lerp(pit, 0.1, k2), lerp(dist, 950, k2)
        sh = max(0.0, 1 - (s_ - T_LAND) / 0.35) if s_ > T_LAND else 0.0
        tg = (tg[0], tg[1] + 14 * sh * math.sin(s_ * 90), tg[2])
    cam = PCam(tg, yaw, pit, dist, 1500, W, H, 0.5)
    sky(st, (6, 8, 18), (26, 28, 48), stars=False)
    d = ImageDraw.Draw(st)
    skyline(d, cam, 3600, 41, (24, 26, 44), 0.5, x0=-4000, x1=5000)
    traffic(st, cam, s_)
    d = ImageDraw.Draw(st)
    tower(d, cam, -2400, GAP0, -320, 380, 0.0, (40, 42, 58), 3)
    tower(d, cam, GAP1, 2600, -320, 380, ROOF_B, (46, 44, 60), 5)
    poly3(d, cam, [(-2400, 0, -320), (GAP0, 0, -320), (GAP0, 0, 380), (-2400, 0, 380)], (54, 56, 70, 255))
    poly3(d, cam, [(GAP1, ROOF_B, -320), (2600, ROOF_B, -320), (2600, ROOF_B, 380), (GAP1, ROOF_B, 380)], (58, 56, 72, 255))
    seg3(d, cam, np.array([GAP0, 0.5, -320]), np.array([GAP0, 0.5, 380]), (150, 150, 170, 255), 4)
    seg3(d, cam, np.array([GAP1, ROOF_B + 0.5, -320]), np.array([GAP1, ROOF_B + 0.5, 380]), (150, 150, 170, 255), 4)
    roof_props(st, d, cam, -1500, -100, 0.0, 7, s_)
    roof_props(st, d, cam, GAP1 + 300, 2000, ROOF_B, 9, s_)
    # neon sign on the far building
    nc = cam.pt((GAP1 + 700, ROOF_B - 300, -322))
    z = cam.scale_at((GAP1 + 700, ROOF_B - 300, -322))
    if cam.depth((GAP1 + 700, ROOF_B - 300, -322)) > 60:
        PW.spaced(d, nc[0] * K, nc[1] * K, "24/7", font(BOLD, max(8, min(300, int(70 * K * z)))), (80, 255, 200, 255), 6 * K)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.15)
    # wet glints on the roofs
    rng = np.random.default_rng(4)
    for _ in range(50):
        x, zz = rng.uniform(-1500, 2000), rng.uniform(-300, 360)
        y = 0.5 if x < GAP0 else (ROOF_B + 0.5 if x > GAP1 else None)
        if y is None or cam.depth((x, y, zz)) < 60:
            continue
        a = cam.pt((x, y, zz))
        L = rng.uniform(20, 60) * cam.scale_at((x, y, zz))
        line(ImageDraw.Draw(st), [(a[0] - L, a[1]), (a[0] + L, a[1])], (150, 170, 230, 90), 2)
    sp, q = figure3(st, cam, p, 0.0, KID, None, "determined")
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


def timer(im, secs, col=RED, y=96, label="SHE HAS"):
    d = ImageDraw.Draw(im)
    m, sc = int(secs) // 60, int(secs) % 60
    PW.spaced(d, W - 210, y, label, font(SEMI, 26), (220, 220, 230, 230), 8)
    PW.spaced(d, W - 210, y + 30, f"{m:02d}:{sc:02d}", font(BOLD, 86), col + (255,), 4)


# ---------------------------------------------------------------- CH 1: the neighbourhood by day
OBS = [(1.2, "bench"), (3.4, "wall"), (5.6, "bench"), (8.0, "rail"), (10.4, "wall"), (12.8, "cart")]   # (time after CH1, kind)
SHOUTS = ["GET DOWN!", "STOP JUMPING!", "YOU'LL BREAK YOUR NECK!", "WASTE OF TIME.", "GET DOWN FROM THERE!", "AGAIN?!"]
TOLD = [1, 14, 38, 90, 160, 247]


def ch1_kid(u):
    """runs along the street (+x) and clears each obstacle with a hurdle or a leap"""
    x = RV * 0.6 * u
    p = run3(x, x, 0, 0.0)
    for t0, kind in OBS:
        v = u - t0
        L = (HU_B - HU_A) if kind in ("bench", "rail", "cart") else (TC + 0.55 + TL)
        if 0 <= v < L:
            if kind in ("bench", "rail", "cart"):
                q = P3(HURD, lerp(HU_A, HU_B, v / L), x, 0, 0.0)
            else:
                if v < TC:
                    q = P3(JUMP, lerp(J_C0, J_C1, v / TC), x, 0, 0.0)
                elif v < TC + 0.55:
                    kk = (v - TC) / 0.55
                    q = shift3(P3(JUMP, lerp(J_C1, J_A1, kk), x, 0, 0.0), 0, 150 * 4 * kk * (1 - kk), 0)
                else:
                    q = P3(JUMP, lerp(J_A1, J_L1, clamp((v - TC - 0.55) / TL)), x, 0, 0.0)
            p = blendp(p, q, smooth(clamp(v / 0.08)) * (1 - smooth(clamp((v - L + 0.08) / 0.08))))
    return p, x


def obstacle(d, cam, x, kind):
    if kind == "bench":
        box(d, cam, x - 90, x + 90, 60, 80, -60, 60, (150, 100, 60))
        for xx in (x - 70, x + 70):
            box(d, cam, xx - 6, xx + 6, 0, 60, -50, 50, (60, 60, 66))
    elif kind == "wall":
        box(d, cam, x - 40, x + 40, 0, 150, -200, 200, (170, 150, 130))
        for y in (40, 80, 120):
            seg3(d, cam, np.array([x - 41, y, -200]), np.array([x - 41, y, 200]), (140, 120, 100, 255), 2)
    elif kind == "rail":
        for xx in (x - 80, x + 80):
            seg3(d, cam, np.array([xx, 0, 0]), np.array([xx, 95, 0]), (200, 200, 210, 255), 5)
        seg3(d, cam, np.array([x - 90, 95, 0]), np.array([x + 90, 95, 0]), (200, 200, 210, 255), 6)
    else:      # a fruit cart
        box(d, cam, x - 80, x + 80, 30, 90, -60, 60, (120, 80, 50))
        for k in range(8):
            c = cam.pt((x - 60 + k * 17, 100, -20 + (k % 2) * 30))
            r = 9 * cam.scale_at((x, 100, 0))
            ell(d, c[0], c[1], r, r, ((240, 120, 40) if k % 2 else (220, 50, 50)) + (255,))


def house(d, cam, x0, x1, z, h, col, seed):
    poly3(d, cam, [(x0, 0, z), (x1, 0, z), (x1, h, z), (x0, h, z)], col + (255,))
    rng = np.random.default_rng(seed)
    for wx in np.arange(x0 + 60, x1 - 80, 160):
        for wy in np.arange(140, h - 80, 170):
            q = clip_poly([np.array(p, float) for p in ((wx, wy, z - 1), (wx + 80, wy, z - 1), (wx + 80, wy + 100, z - 1), (wx, wy + 100, z - 1))], cam)
            if len(q) >= 3:
                poly(d, q, (70, 90, 120, 255))
    # awning
    poly3(d, cam, [(x0 + 20, 260, z - 2), (x1 - 20, 260, z - 2), (x1 - 20, 300, z - 90), (x0 + 20, 300, z - 90)], (200, 70, 60, 255))


def ch1_scene(st, s):
    u = s - CH1
    p, kx = ch1_kid(u)
    cam = PCam((kx + 160, 170, 0), -0.18 + 0.03 * math.sin(u * 0.3), 0.1, 900, 1500, W, H, 0.55)
    sky(st, (130, 170, 220), (240, 220, 190), stars=False)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (150, 140, 128))
    poly3(d, cam, [(-3000, 0.5, -200), (14000, 0.5, -200), (14000, 0.5, 220), (-3000, 0.5, 220)], (178, 168, 152, 255))     # sidewalk
    for x in np.arange((kx // 600) * 600 - 3000, kx + 4000, 600):
        house(d, cam, x, x + 560, 520, 700 + (int(x) // 600 % 3) * 140, [(196, 170, 140), (180, 150, 130), (210, 190, 160)][int(x) // 600 % 3], abs(int(x)))
    # sun pool
    pool(st, cam, kx, 0, 600, (255, 236, 200), 0.25)
    d = ImageDraw.Draw(st)
    for t0, kind in OBS:
        ox = RV * 0.6 * (t0 + 0.32) + 40
        obstacle(d, cam, ox, kind)
    # neighbours: they shout from the doorways as he goes by
    for j, (t0, kind) in enumerate(OBS):
        nx = RV * 0.6 * (t0 + 0.32) + 220
        if abs(nx - kx) > 1500:
            continue
        pn = loop3(POINT, 2.0, 2.85, u * 0.8 + j, nx, 380, -math.pi / 2 - 0.4)
        sp, q = figure3(st, cam, pn, -math.pi / 2 - 0.4, (190, 192, 200), None, "angry")
        if j % 2 == 0:
            cap(st, cam, q, (90, 90, 100))
        R.bubble(st, s, CH1 + t0 + 0.4, CH1 + t0 + 1.9, SHOUTS[j], sp["head"][0] + 30, sp["head"][1] - 120, 44)
    sp, q = figure3(st, cam, p, 0.0, KID, None, "happy")
    cap(st, cam, q, CAP_COL)
    dust(st, cam, s, ((kx - 1200, kx + 1600), (50, 800), (-300, 500)), 40, (255, 250, 230))
    n = 0
    for (t0, _), v in zip(OBS, TOLD):
        if u >= t0 + 0.5:
            n = v
    return n, max([max(0.0, 1 - abs(u - t0 - 0.5) / 0.2) for t0, _ in OBS])


# ---------------------------------------------------------------- shared: clips, mom, the room, cards
LADDER, HANG, SIT, TRIP, DIVE, GETUP, WALK, SADC = ("014/14_33", "001/01_12", "013/13_04", "104/104_13", "090/90_16",
                                                    "140/140_01", "007/07_01", "079/79_71")
MOM = (214, 198, 236)
HAIR = (70, 46, 36)
SEPIA = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]])


def mom_fig(st, cam, p, hd, expr):
    sp, q = figure3(st, cam, p, hd, MOM, None, expr)
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    back = h - np.array([math.cos(hd), 0, math.sin(hd)]) * 26 + np.array([0, 10, 0])
    if cam.depth(back) > cam.depth(h):      # the bun sits behind the head
        b = cam.pt(back)
        ell(d, b[0], b[1], 17 * S * z, 17 * S * z, HAIR + (255,))
    cap(st, cam, q, HAIR)
    return sp, q


def sepia(im, a=1.0):
    x = np.asarray(im.convert("RGB"), np.float32)
    y = np.clip(x @ SEPIA.T, 0, 255) * 0.9 + 12
    out = x * (1 - a) + y * a
    return Image.fromarray(out.astype(np.uint8)).convert("RGBA")


def inhaler(d, cam, x, y, z, glow=False):
    a = cam.pt((x, y, z))
    zz = cam.scale_at((x, y, z))
    rrect(d, (a[0] - 12 * zz, a[1] - 46 * zz, a[0] + 12 * zz, a[1]), 5 * zz, (70, 130, 230, 255), outline=(20, 30, 60, 255), w=2)
    rrect(d, (a[0] - 12 * zz, a[1] - 10 * zz, a[0] + 30 * zz, a[1] + 6 * zz), 4 * zz, (235, 235, 240, 255), outline=(20, 30, 60, 255), w=2)


def room(st, cam, s, night, flash=0.0, lamp=1.0):
    """his flat: a back wall with a window, the armchair, the side table with the inhaler"""
    sky(st, (20, 20, 30), (20, 20, 30), stars=False)
    d = ImageDraw.Draw(st)
    wall = (64, 70, 96) if night else (226, 196, 160)
    floor = (52, 44, 50) if night else (170, 120, 90)
    poly3(d, cam, [(-2000, 0, -900), (2000, 0, -900), (2000, 0, 320), (-2000, 0, 320)], floor + (255,))
    for zz in np.arange(-800, 320, 110):
        seg3(d, cam, np.array([-2000, 0.5, zz]), np.array([2000, 0.5, zz]), tuple(int(v * 0.8) for v in floor) + (255,), 2)
    poly3(d, cam, [(-2000, 0, 320), (2000, 0, 320), (2000, 900, 320), (-2000, 900, 320)], wall + (255,))
    # window: the city outside
    wx0, wx1, wy0, wy1 = -170, 230, 190, 520
    out_col = (16, 22, 44) if night else (150, 190, 230)
    if flash > 0:
        out_col = tuple(int(lerp(v, 235, flash)) for v in out_col)
    poly3(d, cam, [(wx0, wy0, 318), (wx1, wy0, 318), (wx1, wy1, 318), (wx0, wy1, 318)], out_col + (255,))
    rng = np.random.default_rng(3)
    for _ in range(14):
        bx = rng.uniform(wx0, wx1 - 40)
        bh = rng.uniform(60, 220)
        poly3(d, cam, [(bx, wy0, 317), (bx + 50, wy0, 317), (bx + 50, wy0 + bh, 317), (bx, wy0 + bh, 317)],
              ((30, 34, 60) if night else (120, 140, 170)) + (255,))
    if night:
        for k in range(26):
            yy = wy0 + (rng.uniform(0, 1) * (wy1 - wy0) - s * 600) % (wy1 - wy0)
            xx = rng.uniform(wx0, wx1)
            a, b = cam.pt((xx, min(wy1, yy + 30), 316)), cam.pt((xx + 6, yy, 316))
            line(d, [a, b], (150, 170, 220, 160), 2)
    for xx in (wx0, (wx0 + wx1) / 2, wx1):
        seg3(d, cam, np.array([xx, wy0, 315]), np.array([xx, wy1, 315]), (240, 240, 245, 255), 6)
    for yy in (wy0, wy1):
        seg3(d, cam, np.array([wx0, yy, 315]), np.array([wx1, yy, 315]), (240, 240, 245, 255), 6)
    # armchair (mom) and the side table
    box(d, cam, 60, 300, 0, 48, 20, 220, (120, 60, 70))
    box(d, cam, 60, 300, 48, 230, 190, 240, (130, 66, 76))
    box(d, cam, 40, 80, 0, 110, 20, 240, (110, 54, 64))
    box(d, cam, 280, 320, 0, 110, 20, 240, (110, 54, 64))
    box(d, cam, 380, 470, 0, 96, 60, 150, (150, 110, 80))
    # lamp
    seg3(d, cam, np.array([425, 96, 120]), np.array([425, 250, 120]), (60, 60, 60, 255), 4)
    box(d, cam, 390, 460, 250, 300, 85, 155, (250, 220, 160) if lamp > 0.5 else (120, 110, 90))
    if lamp > 0:
        pool(st, cam, 300, 100, 500, (255, 210, 150), 0.22 * lamp)


def flash_at(s, t0s):
    return max([max(0.0, 1 - abs(s - t) / 0.12) * (1.0 if s >= t else 0.4) for t in t0s] + [0.0])


def rr(d, box_, r, fill, outline=None, w=1):
    """rounded rect on the final 1x frame (compare.rrect draws at 2x)"""
    d.rounded_rectangle(box_, int(r), fill=fill, outline=outline, width=int(w))


def card_bg(im, a=0.75):
    g = im.filter(ImageFilter.GaussianBlur(14))
    ImageDraw.Draw(g).rectangle((0, 0, W, H), fill=(0, 0, 0, int(160 * a)))
    return Image.blend(im, g, a)


def chapter(im, s, t0, txt):
    if not (t0 <= s < t0 + 2.6):
        return
    a = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t0 + 2.2, t0 + 2.6)))
    PW.spaced(ImageDraw.Draw(im), 110 + font(SEMI, 30).getlength(txt) / 2 + 4 * len(txt), 100, txt, font(SEMI, 30), GOLD + (int(255 * a),), 8)


def stamp(im, s, t0, txt, col=RED, x=W / 2, y=H / 2, size=150, rot=-8):
    if s < t0:
        return
    k = hq.pop(s, t0, 0.25)
    f = font(BOLD, max(6, int(size * k)))
    tw = f.getlength(txt)
    g = Image.new("RGBA", (int(tw + 120), int(size * 1.7)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.rounded_rectangle((10, 10, g.size[0] - 10, g.size[1] - 10), 24, outline=col + (255,), width=max(2, int(12 * k)))
    gd.text((60, (g.size[1] - size * k * 1.2) / 2), txt, font=f, fill=col + (255,))
    g = g.rotate(rot, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(g, (int(x - g.size[0] / 2), int(y - g.size[1] / 2)))


# ---------------------------------------------------------------- HOME (day): meet mom
def mom_seated(u):
    return loop3(SIT, 4.6, 7.4, u, 180, 110, -math.pi / 2)


def home_scene(st, s, u, night=False):
    cam = PCam((60, 160, 0), -0.12 + 0.02 * u / 7, 0.1, 1150 - 30 * u, 1500, W, H, 0.55)
    room(st, cam, s, night)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    mom_fig(st, cam, mom_seated(u), -math.pi / 2, "happy")
    # the kid walks in from the left and stops by her
    wx = min(-160.0, -1100 + 150 * u)
    if wx < -160:
        p = walk3(wx, wx, 40, 0.0)
        hd = 0.0
    else:
        p = blendp(walk3(-160, -160, 40, 0.0), P3(IDLE, 0.4 + (u * 0.3) % 1.0, -160, 40, -0.5), smooth(prog(u, 6.27, 6.6)))
        hd = -0.5
    sp, q = figure3(st, cam, p, hd, KID, None, "happy")
    cap(st, cam, q, CAP_COL)
    # the label on the inhaler
    a = cam.pt((425, 150, 90))
    if u > 2.4:
        R.bubble(st, s, s - u + 2.4, s - u + 99, "2 PUFFS LEFT", a[0], a[1] - 30, 30)
    return cam


# ---------------------------------------------------------------- STORM (night): she can't breathe
def storm_scene(st, s, u):
    fl = flash_at(u, (0.25, 0.4, 3.1))
    cam = PCam((90, 170, 0), -0.05 + 0.03 * math.sin(u * 0.8), 0.06, 1050 - 30 * u, 1500, W, H, 0.55)
    room(st, cam, s, True, fl, lamp=0.0)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    p = loop3(SIT, 4.6, 7.4, u * 1.6, 180, 110, -math.pi / 2)
    mom_fig(st, cam, p, -math.pi / 2, "cry")
    pk = loop3(IDLE, 0.3, 2.5, u, -140, 20, -0.4)
    sp, q = figure3(st, cam, pk, -0.4, KID, None, "shocked")
    cap(st, cam, q, CAP_COL)
    if fl > 0:
        ImageDraw.Draw(st).rectangle((0, 0, W * K, H * K), fill=(200, 210, 255, int(70 * fl)))
    rain(st, s, 60, 40)


def inhaler_card(im, s, u):
    im = card_bg(im)
    d = ImageDraw.Draw(im)
    cx, cy = W / 2 - 260, H / 2 + 20
    sc = 1 + 0.05 * hq.pop(s, s - u + 0.0, 0.3)
    rr(d, (cx - 80 * sc, cy - 300 * sc, cx + 80 * sc, cy + 40 * sc), 30, (70, 130, 230, 255), outline=(255, 255, 255, 255), w=6)
    rr(d, (cx - 80 * sc, cy - 40 * sc, cx + 190 * sc, cy + 80 * sc), 26, (235, 235, 240, 255), outline=(255, 255, 255, 255), w=6)
    n = 2 - int(u > 0.9) - int(u > 1.7)
    PW.spaced(d, W / 2 + 280, cy - 230, "PUFFS LEFT", font(SEMI, 40), (230, 230, 235, 255), 10)
    pp = 1 + 0.35 * max([max(0.0, 1 - abs(u - t) / 0.2) for t in (0.9, 1.7)])
    PW.spaced(d, W / 2 + 280, cy - 170, str(n), font(BOLD, int(220 * pp)), (RED if n == 0 else (255, 255, 255)) + (255,), 6)
    if u > 2.3:
        stamp(im, u, 2.3, "EMPTY", RED, W / 2 + 280, cy + 190, 110)
    return im


def phone_card(im, s, u):
    im = card_bg(im)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = W / 2 - 230, 120, W / 2 + 230, H - 120
    rr(d, (x0, y0, x1, y1), 50, (14, 16, 22, 255), outline=(200, 200, 210, 255), w=5)
    cx = W / 2
    PW.spaced(d, cx, y0 + 70, "EMERGENCY", font(SEMI, 30), (235, 90, 80, 255), 8)
    if u < 1.3:
        dots = "." * (1 + int(u * 4) % 3)
        PW.spaced(d, cx, y0 + 180, "CALLING" + dots, font(BOLD, 52), (255, 255, 255, 255), 4)
        r = 60 + 30 * ((u * 1.5) % 1)
        d.ellipse((cx - r, y0 + 380 - r, cx + r, y0 + 380 + r), outline=(80, 220, 120, int(255 * (1 - (u * 1.5) % 1))), width=5)
        d.ellipse((cx - 55, y0 + 325, cx + 55, y0 + 435), fill=(60, 200, 100, 255))
    else:
        k = hq.pop(u, 1.3, 0.25)
        PW.spaced(d, cx, y0 + 160, "AMBULANCE", font(SEMI, 34), (220, 220, 230, 255), 8)
        PW.spaced(d, cx, y0 + 210, "45 MIN", font(BOLD, int(130 * k) + 4), RED + (255,), 4)
        if u > 2.0:
            k2 = hq.pop(u, 2.0, 0.25)
            rr(d, (x0 + 40, y0 + 420, x1 - 40, y0 + 520), 20, (60, 20, 20, 255))
            PW.spaced(d, cx, y0 + 442, "ALL ROADS FLOODED", font(BOLD, int(38 * k2) + 2), (255, 200, 190, 255), 3)
    return im


# the city map: home (bottom-left) to the 24/7 pharmacy (top-right)
MAP_HOME, MAP_PH = (430, 840), (1500, 260)


def map_card(im, s, u):
    im = Image.new("RGBA", (W, H), (12, 16, 30, 255))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(8)
    for bx in range(180, 1800, 130):
        for by in range(110, 1000, 120):
            rr(d, (bx, by, bx + 104, by + 94), 8, (30 + int(rng.uniform(0, 14)), 36, 58, 255))
    # the road route: long, winding, jammed
    route = [MAP_HOME, (430, 640), (300, 640), (300, 380), (820, 380), (820, 120), (1240, 120), (1240, 500), (1500, 500), MAP_PH]
    k = smooth(prog(u, 0.4, 2.0))
    pts = []
    tot = sum(math.dist(a, b) for a, b in zip(route, route[1:]))
    run_ = k * tot
    for a, b in zip(route, route[1:]):
        L = math.dist(a, b)
        if run_ <= 0:
            break
        f = min(1.0, run_ / L)
        pts.append(a)
        pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        run_ -= L
    for a, b in zip(pts[::2], pts[1::2]):
        d.line((a, b), fill=RED + (255,), width=16)
    if u > 2.0:
        a = hq.pop(u, 2.0, 0.25)
        rr(d, (560, 560, 860, 660), 20, (60, 16, 16, 255))
        PW.spaced(d, 710, 580, "45 MIN", font(BOLD, int(56 * a) + 2), RED + (255,), 4)
    # the straight line: over the roofs
    if u > 2.8:
        k2 = smooth(prog(u, 2.8, 4.2))
        n = int(28 * k2)
        for j in range(n):
            f0, f1 = j / 28, (j + 0.55) / 28
            a = (lerp(MAP_HOME[0], MAP_PH[0], f0), lerp(MAP_HOME[1], MAP_PH[1], f0))
            b = (lerp(MAP_HOME[0], MAP_PH[0], f1), lerp(MAP_HOME[1], MAP_PH[1], f1))
            d.line((a, b), fill=GOLD + (255,), width=12)
    if u > 4.2:
        a = hq.pop(u, 4.2, 0.25)
        rr(d, (980, 620, 1420, 720), 20, (50, 40, 10, 255))
        PW.spaced(d, 1200, 640, "OVER THE ROOFS", font(BOLD, int(46 * a) + 2), GOLD + (255,), 4)
    for (x, y), lab, col in ((MAP_HOME, "HOME", (255, 255, 255)), (MAP_PH, "24/7 PHARMACY", (80, 255, 160))):
        d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=col + (255,), outline=(0, 0, 0, 255), width=4)
        PW.spaced(d, x, y + 40, lab, font(BOLD, 34), col + (255,), 4)
    return im


# ---------------------------------------------------------------- the climb: a ladder up the alley wall
# 14_33 is a leaning ladder: in the hip frame the hands and planted feet lie on the plane z = A_OFF + SLOPE * y.
# So our ladder leans at the same slope, the hip slides along it, rungs sit at the foot steps (RUNG apart, 2 per loop),
# and planted hands/feet are pinned to the rungs with a two-bone IK (small corrections only).
L_A, L_B = 2.1, 5.2
SLOPE, A_OFF = 0.465, 53.3
LZ0 = -60.0                       # ladder plane: z = LZ0 + SLOPE * y
RUNG = 38.5
LAD_W = 30.0                      # rails at x = +-LAD_W
LAD_TOP = 640.0                   # where it rests on the roof edge


def _raw_climb(tt):
    L = L_B - L_A
    n, tau = int(tt // L), tt % L
    rise = P3(LADDER, L_B, 0, 0, math.pi / 2)["hip"][1] - P3(LADDER, L_A, 0, 0, math.pi / 2)["hip"][1]
    p = P3(LADDER, L_A + tau, 0, 0, math.pi / 2)
    if tau < 0.2 and n > 0:
        p = blend3(shift3(P3(LADDER, L_B - 0.2 + tau, 0, 0, math.pi / 2), 0, -rise, 0), p, smooth(tau / 0.2))
    p = shift3(p, 0, n * rise, 0)
    hz = LZ0 - A_OFF + SLOPE * p["hip"][1]
    return shift3(p, 0, 0, hz)


def ik2(root, mid, end, target):
    l1, l2 = np.linalg.norm(mid - root), np.linalg.norm(end - mid)
    v = target - root
    dd = float(np.clip(np.linalg.norm(v), abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3))
    dr = v / (np.linalg.norm(v) + 1e-9)
    pole = (mid - root) - dr * float(np.dot(mid - root, dr))
    pole = pole / (np.linalg.norm(pole) + 1e-9)
    a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    return root + dr * a + pole * h, root + dr * dd


def climb_pose(u, x, z, rate=1.6):
    tt = u * rate
    p = _raw_climb(tt)
    q = dict(p)
    dt = 0.03
    pa, pb = _raw_climb(max(0.0, tt - dt * rate)), _raw_climb(tt + dt * rate)
    for end, mid, root, off in (("fl", "kl", "hip", 8.0), ("fr", "kr", "hip", 8.0), ("hl", "el", "neck", 0.0), ("hr", "er", "neck", 0.0)):
        vel = np.linalg.norm(pb[end] - pa[end]) / (2 * dt)
        w = smooth(clamp((60.0 - vel) / 30.0))
        y = p[end][1] - off
        ry = round(y / RUNG) * RUNG + off
        lx = float(np.clip(p[end][0], -LAD_W + 6, LAD_W - 6))
        tgt = np.array([lx, ry, LZ0 + SLOPE * (ry - off) - (6 if off else 4)])
        tgt = p[end] + (tgt - p[end]) * w
        q[mid], q[end] = ik2(p[root], p[mid], p[end], tgt)
    return shift3(q, x, 0, z)


def ladder_scene(st, s, u):
    p = climb_pose(u, 0, 0)
    hy = p["hip"][1]
    cam = PCam((0, hy + 50, LZ0 + SLOPE * hy), -1.2 + 0.08 * u, 0.04 + 0.03 * u, 700, 1500, W, H, 0.45)
    sky(st, (6, 8, 18), (20, 22, 40), stars=False)
    d = ImageDraw.Draw(st)
    skyline(d, cam, 2600, 7, (24, 26, 44), 0.4, x0=-3000, x1=3000)
    # the alley floor and the building wall the ladder leans on
    WZ = LZ0 + SLOPE * LAD_TOP + 18
    poly3(d, cam, [(-1500, 0, -900), (1500, 0, -900), (1500, 0, WZ), (-1500, 0, WZ)], (36, 36, 46, 255))
    poly3(d, cam, [(-1500, 0, WZ), (1500, 0, WZ), (1500, LAD_TOP, WZ), (-1500, LAD_TOP, WZ)], (52, 50, 66, 255))
    poly3(d, cam, [(-1500, LAD_TOP, WZ), (1500, LAD_TOP, WZ), (1500, LAD_TOP + 30, WZ - 30), (-1500, LAD_TOP + 30, WZ - 30)], (80, 80, 96, 255))
    rng = np.random.default_rng(5)
    for wy in (90, 370):
        for wx in (-900, -520, 360, 740):
            on = rng.uniform() < 0.5
            poly3(d, cam, [(wx, wy, WZ - 1), (wx + 170, wy, WZ - 1), (wx + 170, wy + 180, WZ - 1), (wx, wy + 180, WZ - 1)],
                  ((255, 210, 140) if on else (30, 32, 46)) + (255,))
    # the ladder: two rails + rungs, leaning on the wall (drawn in depth order with the kid)
    rails = [(np.array([xx, 0.0, LZ0]), np.array([xx, LAD_TOP + 40, LZ0 + SLOPE * (LAD_TOP + 40)])) for xx in (-LAD_W, LAD_W)]
    rungs = [(np.array([-LAD_W, y, LZ0 + SLOPE * y]), np.array([LAD_W, y, LZ0 + SLOPE * y])) for y in np.arange(RUNG, LAD_TOP, RUNG)]
    for a_, b_ in rungs:
        seg3(d, cam, a_, b_, (150, 150, 160, 255), 6)
    for a_, b_ in rails:
        seg3(d, cam, a_, b_, (175, 175, 185, 255), 8)
    sp, q = figure3(st, cam, p, math.pi / 2, KID, None, "determined", shadow=False)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


# ---------------------------------------------------------------- the run: plans over the roofs
def trip_pose(u, x, z):
    q = P3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), x, z, math.pi)
    if u >= 0.42:
        dv = P3(DIVE, lerp(3.3, 3.95, clamp((u - 0.5) / 0.45)), x, z, 0.0)
        q = blend3(q, dv, smooth(clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


def hang_anchor(p, hx, hy):
    """shift a pose so that its higher hand sits on the ledge (hx, hy)"""
    hand = p["hl"] if p["hl"][1] > p["hr"][1] else p["hr"]
    return shift3(p, hx - hand[0], hy - hand[1], 0)


def seg_pose(sg, v, x, y):
    kind, dur = sg[0], sg[1]
    k = clamp(v / dur) if dur > 0 else 1.0
    ex = "determined"
    if kind == "run":
        xx = x + RV * v
        p = shift3(run3(xx, xx, 0, 0.0), 0, y, 0)
    elif kind == "hurdle":
        xx = x + RV * 0.9 * v
        p = shift3(P3(HURD, lerp(HU_A, HU_B, k), xx, 0, 0.0), 0, y, 0)
    elif kind == "leap":
        dx, dy, air = sg[2], sg[3], sg[4]
        p, _ = kid_leap(v, x, x + dx, 0, air, sg[5] if len(sg) > 5 else 150.0, y, y + dy)
        ex = "shocked" if TC < v < TC + air else "determined"
    elif kind == "trip":
        p = shift3(trip_pose(v, x, 0), 0, y, 0)
        ex = "shocked"
    elif kind == "down":
        p = shift3(trip_pose(1.0, x, 0), 0, y, 0)
        ex = "cry"
    elif kind == "getup":
        g = shift3(P3(GETUP, lerp(1.7, 4.6, k), x, 0, 0.0), 0, y, 0)
        p = blend3(shift3(trip_pose(1.0, x, 0), 0, y, 0), g, smooth(clamp(v / 0.25)))
    else:     # stand
        p = shift3(P3(IDLE, 0.4 + (v * 0.3) % 1.0, x, 0, 0.0), 0, y, 0)
    return p, ex


def seg_advance(sg, x, y):
    if sg[0] == "run":
        return x + RV * sg[1], y
    if sg[0] == "hurdle":
        return x + RV * 0.9 * sg[1], y
    if sg[0] == "leap":
        return x + sg[2], y + sg[3]
    return x, y


def plan_pose(plan, u, x=0.0, y=0.0):
    """walk the plan; returns pose, hip x, expr, (segment kind, local time). Segments crossfade over 0.1 s."""
    t = 0.0
    prev = None
    for j, sg in enumerate(plan):
        if u < t + sg[1] or j == len(plan) - 1:
            v = u - t
            p, ex = seg_pose(sg, v, x, y)
            if prev is not None and v < 0.1:
                p = blendp(seg_pose(*prev)[0], p, smooth(v / 0.1))
            return p, p["hip"][0], ex, (sg[0], v)
        prev = (sg, sg[1], x, y)
        x, y = seg_advance(sg, x, y)
        t += sg[1]


def roofs(st, cam, s, R, seed=1, props=True):
    d = ImageDraw.Draw(st)
    order = sorted(R, key=lambda r: -abs((r[0] + r[1]) / 2 - cam.C[0]))
    for j, (x0, x1, top) in enumerate(order):
        tower(d, cam, x0, x1, -320, 380, top, (44 + 4 * (j % 3), 44, 60), seed + j)
        poly3(d, cam, [(x0, top, -320), (x1, top, -320), (x1, top, 380), (x0, top, 380)], (56, 56, 72, 255))
        seg3(d, cam, np.array([x0, top + 0.5, -320]), np.array([x0, top + 0.5, 380]), (150, 150, 170, 255), 4)
        seg3(d, cam, np.array([x1, top + 0.5, -320]), np.array([x1, top + 0.5, 380]), (150, 150, 170, 255), 4)
        if props and x1 - x0 > 700:
            roof_props(st, d, cam, x0 + 80, x1 - 80, top, seed + 7 * j, s)


def night_base(st, cam, s, street_t=0.0):
    sky(st, (6, 8, 18), (26, 28, 48), stars=False)
    d = ImageDraw.Draw(st)
    skyline(d, cam, 3600, 41, (24, 26, 44), 0.5, x0=cam.C[0] - 5000, x1=cam.C[0] + 5000)
    traffic(st, cam, s)


def obstacle_roof(d, cam, x, y, kind):
    if kind == "ac":
        box(d, cam, x - 50, x + 50, y, y + 72, -60, 60, (120, 124, 136))
        for k in range(3):
            seg3(d, cam, np.array([x - 50, y + 18 + 18 * k, -61]), np.array([x + 50, y + 18 + 18 * k, -61]), (80, 84, 96, 255), 3)
    else:   # a vent pipe run
        PK.capsule(d, cam.pt((x, y + 40, -120)), cam.pt((x, y + 40, 120)), 34 * cam.scale_at((x, y + 40, 0)), (150, 150, 160), (40, 40, 48))


def plan_obstacles(plan, x=0.0, y=0.0):
    out = []
    for sg in plan:
        if sg[0] == "hurdle":
            out.append((x + RV * 0.9 * sg[1] * 0.45, y, sg[2]))
            x += RV * 0.9 * sg[1]
        elif sg[0] == "run":
            x += RV * sg[1]
        elif sg[0] == "leap":
            x += sg[2]
            y += sg[3]
    return out


# outbound: roof 1 (two hurdles), the big gap, roof 2, the jump up to roof 3 (hang + pull-up)
PLAN_OUT = [("run", 0.8), ("hurdle", 0.65, "ac"), ("run", 0.55), ("hurdle", 0.65, "vent"), ("run", 0.7),
            ("leap", 430, -30, 1.0, 140), ("run", 1.1), ("hurdle", 0.65, "ac"), ("run", 0.55)]
R1_END = 0.0
_x = -500.0
for _sg in PLAN_OUT[:5]:
    _x += RV * _sg[1] * (0.9 if _sg[0] == "hurdle" else 1.0)
R1_END = _x + 40          # the edge he takes off from
R2_X0 = R1_END + 430 - 120
_x2 = R1_END + 430
for _sg in PLAN_OUT[6:]:
    _x2 += RV * _sg[1] * (0.9 if _sg[0] == "hurdle" else 1.0)
R2_END = _x2 + 40
ROOFS_OUT = [(-2400, R1_END, 0.0), (R2_X0, R2_END, -30.0), (R2_END + 420, R2_END + 3000, 170.0)]
OUT_LEAP_T = sum(sg[1] for sg in PLAN_OUT[:5])


def run_out_scene(st, s, u):
    p, hx, ex, (kind, v) = plan_pose(PLAN_OUT, u, -500.0, 0.0)
    if kind == "leap" and v > TC * 0.5:      # low, wide shot of the big gap
        cam = PCam((R1_END + 215, 60, 0), -0.05, -0.1, 1500, 1500, W, H, 0.5)
    else:
        cam = PCam((hx + 160, 150 + p["hip"][1] - 110, 0), -0.32, 0.12, 900, 1500, W, H, 0.5)
    night_base(st, cam, s)
    roofs(st, cam, s, ROOFS_OUT, 11)
    d = ImageDraw.Draw(st)
    for ox, oy, kd in plan_obstacles(PLAN_OUT, -500.0, 0.0):
        obstacle_roof(d, cam, ox, oy, kd)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.12)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


# the climb up: he leaps for the higher roof, hangs over the drop, pulls up
LEDGE = (ROOFS_OUT[2][0], ROOFS_OUT[2][2])
PLAN_HANG = [("run", 0.5), ("leap", 300, 0, 0.42, 120), ("hang", 2.6, 1.6)]


def hang_scene(st, s, u):
    x0 = LEDGE[0] - 300 - 40 - RV * 0.5
    lx, ly = LEDGE[0] - 6, LEDGE[1] + 4
    if u < 0.5 + TC + 0.42:
        p, hx, ex, _ = plan_pose(PLAN_HANG[:2], u, x0, -30.0)
        k = smooth(clamp((u - 0.5 - TC - 0.25) / 0.17))
        if k > 0:
            p = blendp(p, hang_anchor(P3(HANG, 22.3, lx, 0, 0.0), lx, ly), k)
            ex = "shocked"
    else:
        v = u - 0.5 - TC - 0.42
        p = hang_anchor(P3(HANG, 22.3 + v * 0.9, lx, 0, 0.0) if v < 1.6 else P3(HANG, lerp(4.6, 5.5, clamp((v - 1.6) / 1.0)), lx, 0, 0.0), lx, ly)
        ex = "shocked" if v < 1.6 else "determined"
    hx = p["hip"][0]
    cam = PCam((LEDGE[0] - 140, LEDGE[1] - 90, 0), 0.7, 0.22, 1000 - 60 * min(u, 3), 1500, W, H, 0.42)
    night_base(st, cam, s)
    roofs(st, cam, s, ROOFS_OUT, 11)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex, shadow=False)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


# up on roof 3: he gets up from his knees, runs on; the pharmacy's green cross ahead
PH_X = LEDGE[0] + 1900


def topside_scene(st, s, u):
    x0 = LEDGE[0] + 80
    if u < 1.3:
        p = shift3(to_floor(P3(GETUP, lerp(2.95, 4.6, u / 1.3), x0, 0, 0.0), 1.0), 0, LEDGE[1], 0)
        hx = x0
    else:
        xx = x0 + RV * (u - 1.3)
        p = blendp(shift3(to_floor(P3(GETUP, 4.6, x0, 0, 0.0), 1.0), 0, LEDGE[1], 0), shift3(run3(xx, xx, 0, 0.0), 0, LEDGE[1], 0), smooth(clamp((u - 1.3) / 0.25)))
        hx = xx
    cam = PCam((x0 + 200 + RV * max(0, u - 1.3) * 0.8, LEDGE[1] + 170, 0), -0.45 + 0.1 * u, 0.1, 1000, 1500, W, H, 0.5)
    night_base(st, cam, s)
    roofs(st, cam, s, [ROOFS_OUT[2], (ROOFS_OUT[2][1] + 400, ROOFS_OUT[2][1] + 2400, 120.0)], 31)
    d = ImageDraw.Draw(st)
    # the green cross on the far roof
    c = (PH_X + 900, LEDGE[1] + 520, 300)
    if cam.depth(c) > 60:
        a = cam.pt(c)
        z = cam.scale_at(c)
        on = 0.75 + 0.25 * math.sin(s * 9)
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for r_, al in ((150, 70), (90, 255)):
            w_ = r_ * z * K
            gd.rectangle((a[0] * K - w_ / 3, a[1] * K - w_, a[0] * K + w_ / 3, a[1] * K + w_), fill=(60, 255, 140, int(al * on)))
            gd.rectangle((a[0] * K - w_, a[1] * K - w_ / 3, a[0] * K + w_, a[1] * K + w_ / 3), fill=(60, 255, 140, int(al * on)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6)))
    sp, q = figure3(st, cam, p, 0.0, KID, None, "determined")
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


# street level: the 24/7 pharmacy
def pharmacy_scene(st, s, u):
    xx = -700 + RV * 0.9 * min(u, 1.6)
    if u < 1.6:
        p = run3(xx, xx, 0, 0.0)
        hd = 0.0
    else:
        p = blendp(run3(xx, xx, 0, 0.0), P3(IDLE, 0.4 + (u * 0.3) % 1.0, xx, 0, math.pi / 2), smooth(clamp((u - 1.6) / 0.3)))
        hd = math.pi / 2
    cam = PCam((xx * 0.5 + 100, 190, 0), -0.2, 0.06, 1100, 1500, W, H, 0.55)
    sky(st, (6, 8, 18), (26, 28, 48), stars=False)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (30, 32, 42))
    poly3(d, cam, [(-3000, 0, 260), (3000, 0, 260), (3000, 1400, 260), (-3000, 1400, 260)], (44, 44, 58, 255))
    # the shop front: glass door + window, white light, green cross sign
    poly3(d, cam, [(140, 0, 258), (900, 0, 258), (900, 330, 258), (140, 330, 258)], (150, 200, 180, 255))
    for xq in (140, 420, 900):
        seg3(d, cam, np.array([xq, 0, 256]), np.array([xq, 330, 256]), (60, 70, 70, 255), 8)
    seg3(d, cam, np.array([140, 330, 256]), np.array([900, 330, 256]), (60, 70, 70, 255), 8)
    label_board = BZ.label_board
    label_board(d, cam, 520, 420, 255, "24/7 PHARMACY", (20, 60, 40), (120, 255, 170), 70, 48)
    c = cam.pt((1000, 400, 255))
    z = cam.scale_at((1000, 400, 255))
    for w_, h_ in ((22, 66), (66, 22)):
        rrect(d, (c[0] - w_ * z, c[1] - h_ * z, c[0] + w_ * z, c[1] + h_ * z), 3, (60, 255, 140, 255))
    pool(st, cam, 520, 120, 600, (180, 255, 210), 0.18)
    # wet street reflections
    rng = np.random.default_rng(2)
    for _ in range(40):
        x_, z_ = rng.uniform(-1500, 1500), rng.uniform(-500, 240)
        a = cam.pt((x_, 0, z_))
        L = rng.uniform(20, 50) * cam.scale_at((x_, 0, z_))
        line(d, [(a[0] - L, a[1]), (a[0] + L, a[1])], (120, 200, 170, 90), 2)
    sp, q = figure3(st, cam, p, hd, KID, None, "determined")
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 160, 170), 0.10)
    rain(st, s)


def got_it_card(im, s, u):
    im = card_bg(im, 0.6)
    d = ImageDraw.Draw(im)
    k = hq.pop(u, 0.0, 0.3)
    cx, cy = W / 2, H / 2 - 30
    rr(d, (cx - 330 * k, cy - 200 * k, cx + 330 * k, cy + 200 * k), 30, (245, 245, 240, 255))
    if k > 0.6:
        PW.spaced(d, cx, cy - 150, "24/7 PHARMACY", font(SEMI, 30), (40, 120, 80, 255), 8)
        PW.spaced(d, cx, cy - 90, "1x INHALER", font(BOLD, 74), (20, 20, 26, 255), 3)
    if u > 0.7:
        stamp(im, u, 0.7, "GOT IT", (40, 170, 90), cx, cy + 90, 80, -6)
    return im


# the way back: the slip on the wet roof
SLIP_X = 0.0
PLAN_SLIP = [("run", 1.0), ("trip", 0.9), ("down", 2.6), ("getup", 1.9), ("run", 1.5)]
ECHO = [("WASTE OF TIME.", -330, -250), ("GET DOWN!", 260, -300), ("STOP JUMPING!", -120, -420), ("YOU'LL NEVER MAKE IT.", 330, -150)]


def slip_scene(st, s, u):
    p, hx, ex, (kind, v) = plan_pose(PLAN_SLIP, u, -RV * 1.0, 0.0)
    if kind == "run" and u < 1.0:
        cam = PCam((hx + 160, 150, 0), -0.3, 0.1, 900, 1500, W, H, 0.5)
    else:
        k = smooth(prog(u, 1.0, 2.2))
        cam = PCam((lerp(hx + 160, 60, k), lerp(150, 70, k), 0), lerp(-0.3, -0.9, k), lerp(0.1, 0.35, k), lerp(900, 640, k), 1500, W, H, 0.5)
        if u > 4.5:
            k3 = smooth(prog(u, 4.5, 6.4))
            cam = PCam((lerp(60, hx + 160, k3), lerp(70, 150, k3), 0), lerp(-0.9, -0.3, k3), lerp(0.35, 0.05, k3), lerp(640, 900, k3), 1500, W, H, 0.5)
    night_base(st, cam, s)
    roofs(st, cam, s, [(-3000, 3000, 0.0)], 51)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.12)
    # a puddle where he slips
    c = [cam.pt((80 + 150 * math.cos(a_), 0.6, 60 * math.sin(a_))) for a_ in np.linspace(0, 2 * math.pi, 24)]
    poly(ImageDraw.Draw(st), c, (90, 110, 160, 160))
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.12)
    rain(st, s, 420, 130)
    return sp


# the final stretch home: one hurdle, one leap, his own roof door
PLAN_HOME = [("run", 0.6), ("hurdle", 0.65, "vent"), ("run", 0.5), ("leap", 380, 0, 0.62, 140), ("run", 1.2)]


def stretch_scene(st, s, u):
    p, hx, ex, _ = plan_pose(PLAN_HOME, u, -400.0, 0.0)
    cam = PCam((hx + 180, 160, 0), -0.25, 0.1, 950, 1500, W, H, 0.5)
    night_base(st, cam, s)
    e1 = -400 + RV * (0.6 + 0.5) + RV * 0.9 * 0.65 + 40
    roofs(st, cam, s, [(-3000, e1, 0.0), (e1 + 260, e1 + 3000, 0.0)], 71)
    d = ImageDraw.Draw(st)
    for ox, oy, kd in plan_obstacles(PLAN_HOME, -400.0, 0.0):
        obstacle_roof(d, cam, ox, oy, kd)
    # his roof door (light inside)
    dx = e1 + 260 + RV * 1.2 + 150
    box(d, cam, dx, dx + 260, 0, 300, 80, 300, (70, 70, 86))
    poly3(d, cam, [(dx + 60, 0, 79), (dx + 200, 0, 79), (dx + 200, 230, 79), (dx + 60, 230, 79)], (255, 214, 150, 255))
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)


# home: he bursts in; she breathes; she stands up
def arrive_scene(st, s, u):
    cam = PCam((60, 170, 0), -0.1, 0.08, 980 - 20 * u, 1500, W, H, 0.55)
    room(st, cam, s, True, 0.0, lamp=1.0)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    if u < 3.0:
        mp = loop3(SIT, 4.6, 7.4, u * 1.6, 180, 110, -math.pi / 2)
        mex = "cry" if u < 1.8 else "closed"
    else:
        mp = P3(SIT, lerp(8.0, 9.6, clamp((u - 3.0) / 1.6)), 180, 110, -math.pi / 2)
        mex = "happy"
    mom_fig(st, cam, mp, -math.pi / 2, mex)
    xx = min(-160.0, -1100 + RV * u)
    if xx < -160:
        p, hd, kex = run3(xx, xx, 40, 0.0), 0.0, "determined"
    elif u < 3.2:
        p = blendp(run3(-160, -160, 40, 0.0), P3(IDLE, 0.4 + (u * 0.3) % 1.0, -160, 40, -0.5), smooth(prog(u, 1.47, 1.8)))
        hd, kex = -0.5, "tired"
    else:
        p, hd, kex = loop3(JOY, 0.9, 2.5, u - 3.2, -160, 40, -0.5), -0.5, "laugh"
    sp, q = figure3(st, cam, p, hd, KID, None, kex)
    cap(st, cam, q, CAP_COL)
    if 1.8 < u < 3.4:     # she breathes: a soft glow
        pool(st, cam, 180, 110, 420, (255, 240, 210), 0.25 * math.sin((u - 1.8) / 1.6 * math.pi))


# dawn: the neighbours at their windows; he leaps the gap one more time, into the sun
NB_WIN = [(-820, 140), (-430, 140), (-40, 140), (-620, 430), (-230, 430)]


def dawn_scene(st, s, u):
    sky(st, (90, 110, 180), (255, 180, 120), stars=False)
    T0 = 5.2
    if u < T0:
        p = P3(IDLE, 0.4 + (u * 0.3) % 1.0, -300, 0, 0.0)
        hx = -300
        ex = "happy"
    else:
        p, _ = kid_leap((u - T0) * 0.55, -300, 200, 0, 0.9, 170, 0.0, 0.0)
        hx = p["hip"][0]
        ex = "determined"
    k = smooth(prog(u, 0.0, 4.5))
    cam = PCam((lerp(-200, 0, k), lerp(300, 220, k), 0), lerp(0.3, -0.15, k), lerp(0.05, -0.03, k), lerp(1400, 1100, k), 1500, W, H, 0.5)
    d = ImageDraw.Draw(st)
    # the sun
    c = cam.pt((1400, 1250, 3000))
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for r_, al in ((260, 60), (150, 120), (90, 255)):
        gd.ellipse(((c[0] - r_) * K, (c[1] - r_) * K, (c[0] + r_) * K, (c[1] + r_) * K), fill=(255, 236, 190, al))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20)))
    skyline(d, cam, 3000, 41, (120, 90, 110), 0.0, x0=-4000, x1=4000)
    # the neighbours' building behind him (windows facing the roof)
    poly3(d, cam, [(-1300, -1200, 900), (150, -1200, 900), (150, 900, 900), (-1300, 900, 900)], (150, 120, 120, 255))
    for j, (wx, wy) in enumerate(NB_WIN):
        poly3(d, cam, [(wx - 110, wy, 898), (wx + 110, wy, 898), (wx + 110, wy + 210, 898), (wx - 110, wy + 210, 898)], (60, 50, 60, 255))
        npos = P3(JOY if (u > 6.4 and j % 2 == 0) else IDLE, (0.9 + (u * 0.8) % 1.5) if (u > 6.4 and j % 2 == 0) else 0.4 + (u * 0.3 + j) % 1.0, wx, 860, -math.pi / 2)
        npos = shift3(npos, 0, wy - 120, 0)
        figure3(st, cam, npos, -math.pi / 2, (200, 196, 205), None, "shocked" if u < T0 else "happy", shadow=False)
        d = ImageDraw.Draw(st)
        poly3(d, cam, [(wx - 140, wy - 400, 856), (wx + 140, wy - 400, 856), (wx + 140, wy + 4, 856), (wx - 140, wy + 4, 856)], (150, 120, 120, 255))
        seg3(d, cam, np.array([wx - 120, wy + 4, 855]), np.array([wx + 120, wy + 4, 855]), (230, 220, 220, 255), 6)
    roofs(st, cam, s, [(-3000, -60, 0.0), (240, 3000, 0.0)], 81, props=False)
    pool(st, cam, hx, 0, 300, (255, 220, 180), 0.2)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (255, 210, 170), 0.12)
    return T0


# ---------------------------------------------------------------- the timeline
SCENES = [("home", 7.0), ("storm", 6.0), ("inhaler", 3.6), ("phone", 3.6), ("map", 5.6), ("ladder", 5.0),
          ("out", OUT_LEAP_T + TC + 1.0 + 0.6), ("hang", 3.7), ("top", 3.4), ("pharm", 3.2), ("gotit", 2.0),
          ("replay", T_LAND + 1.6), ("slip", 7.9), ("stretch", 4.4), ("arrive", 6.6), ("dawn", 9.8)]
_t = CH1_END
SC_T = {}
for _n, _d in SCENES:
    SC_T[_n] = (_t, _t + _d)
    _t += _d
VDUR = _t
# the timer: (scene, value at start, value at end) - seconds left
TIMER = {"map": None, "ladder": (720, 700), "out": (690, 600), "hang": (590, 560), "top": (552, 530),
         "pharm": (505, 470), "gotit": (440, 420), "slip": (280, 228), "stretch": (130, 20), "arrive": (12, 9)}


def scene_at(s):
    for n, (a, b) in SC_T.items():
        if s < b:
            return n, s - a, b - a
    n = SCENES[-1][0]
    return n, s - SC_T[n][0], SC_T[n][1] - SC_T[n][0]


def flash_insert(s, u, at, ch1_u):
    """a 0.35 s sepia memory of the same move by day"""
    if at <= u < at + 0.35:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        ch1_scene(st, CH1 + ch1_u)
        im = sepia(finish(st, s), 1.0)
        ImageDraw.Draw(im).rectangle((0, 0, W, H), outline=(255, 240, 210, 255), width=16)
        return im
    return None


_FRZ = {}


def frame_story(s):
    if s < T_REW0:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        hook_scene(st, s)
        im = finish(st, s)
        timer(im, 6 * 60 + 12 - (min(s, T_FREEZE)) * 1.0)
        if s >= T_FREEZE:
            caption(im, s, T_FREEZE + 0.1, T_REW0 + 0.3, "EVERYONE TOLD HIM", "TO STOP JUMPING.", y=150)
        letterbox(im)
        return im
    if s < T_REW1:
        if "f" not in _FRZ:
            _FRZ["f"] = frame_story(T_REW0 - 0.01)
        im = vhs(_FRZ["f"], smooth(prog(s, T_REW0, T_REW0 + 0.2)), s)
        letterbox(im)
        return im
    if s < CH1_END:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        n, pop = ch1_scene(st, s)
        im = finish(st, s)
        if s < T_REW1 + 0.3:
            im = vhs(im, 1 - smooth(prog(s, T_REW1, T_REW1 + 0.3)), s)
        caption(im, s, CH1 + 0.1, CH1 + 2.4, "ONE YEAR EARLIER.", None, y=140)
        name_card(im, s, CH1 + 2.6, CH1 + 5.2, "ZAK, 14", "CAN'T STOP JUMPING.")
        d = ImageDraw.Draw(im)
        if n:
            pp = 1 + 0.3 * pop
            d.rounded_rectangle([W - 260, 84, W - 24, 236], 18, fill=(14, 14, 22, 190))
            PW.spaced(d, W - 236, 96, "TOLD TO STOP", font(SEMI, 26), (235, 235, 240, 255), 8)
            PW.spaced(d, W - 236, 126, str(n), font(BOLD, int(86 * pp)), RED + (255,), 4)
        letterbox(im)
        return im
    nm, u, dur = scene_at(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    im = None
    if nm == "home":
        home_scene(st, s, u)
    elif nm in ("storm", "inhaler", "phone"):
        storm_scene(st, s, u + (0 if nm == "storm" else 6.0 if nm == "inhaler" else 9.6))
    elif nm == "map":
        im = map_card(None, s, u)
    elif nm == "ladder":
        ladder_scene(st, s, u)
    elif nm == "out":
        im = flash_insert(s, u, 0.85, 1.25) or flash_insert(s, u, OUT_LEAP_T + TC + 0.3, 3.65)
        if im is None:
            run_out_scene(st, s, u)
    elif nm == "hang":
        hang_scene(st, s, u)
    elif nm == "top":
        topside_scene(st, s, u)
    elif nm in ("pharm", "gotit"):
        pharmacy_scene(st, s, u + (0 if nm == "pharm" else 3.2))
    elif nm == "replay":
        hook_scene(st, u, freeze=False)
    elif nm == "slip":
        slip_scene(st, s, u)
    elif nm == "stretch":
        im = flash_insert(s, u, 0.75, 8.05)
        if im is None:
            stretch_scene(st, s, u)
    elif nm == "arrive":
        arrive_scene(st, s, u)
    elif nm == "dawn":
        dawn_scene(st, s, u)
    if im is None:
        im = finish(st, s)
    # overlays per scene
    if nm == "home":
        name_card(im, s, s - u + 3.0, s - u + 6.4, "HIS MOM", "SEVERE ASTHMA.")
    elif nm == "storm":
        chapter(im, s, s - u, "II  ·  THE STORM")
        caption(im, s, s - u + 2.0, s - u + 5.8, "THAT NIGHT,", "SHE COULDN'T BREATHE.", y=130)
    elif nm == "inhaler":
        im = inhaler_card(im, s, u)
    elif nm == "phone":
        im = phone_card(im, s, u)
    elif nm == "map" and u > 4.6:
        timer(im, 720, col=GOLD)
        stamp(im, u, 4.6, "12:00", GOLD, W / 2, H / 2 + 260, 90, 0)
    elif nm == "ladder":
        chapter(im, s, s - u, "III  ·  THE RUN")
        caption(im, s, s - u + 2.2, s - u + 4.9, "TONIGHT,", "HE DIDN'T STOP.", y=780)
    elif nm == "replay":
        timer(im, 6 * 60 + 12 - u)
        if T_FREEZE - 0.3 < u < T_FREEZE + 1.4:
            caption(im, s, s - u + T_FREEZE - 0.3, s - u + T_FREEZE + 1.4, "NOT THIS TIME.", None, y=150)
    elif nm == "slip":
        for j, (txt, dx, dy) in enumerate(ECHO):
            t0 = 2.0 + 0.45 * j
            if t0 <= u < 4.6:
                a = smooth(prog(u, t0, t0 + 0.2)) * (1 - smooth(prog(u, 4.3, 4.6)))
                f = font(BOLD, 54)
                d = ImageDraw.Draw(im)
                x, y = W / 2 + dx, H / 2 + dy + 40
                d.text((x - f.getlength(txt) / 2, y), txt, font=f, fill=(235, 215, 180, int(220 * a)))
    if nm in TIMER and TIMER[nm]:
        a, b = TIMER[nm]
        v = lerp(a, b, clamp(u / dur))
        col = RED
        if nm == "arrive":
            v = max(9, 12 - u * 2.2)
            col = GOLD if v <= 9 else RED
        timer(im, v, col=col)
        if nm == "slip" and 1.8 < u < 4.6 and int(u * 4) % 2 == 0:
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, W, H), outline=RED + (120,), width=26)
    if nm == "dawn":
        d = ImageDraw.Draw(im)
        if 1.0 < u < 7.4:
            al = int(255 * smooth(prog(u, 1.0, 1.4)) * (1 - smooth(prog(u, 7.0, 7.4))))
            d.rounded_rectangle([W - 340, 84, W - 24, 300], 18, fill=(14, 14, 22, int(al * 0.75)))
            PW.spaced(d, W - 182, 96, "TOLD TO STOP", font(SEMI, 26), (235, 235, 240, al), 8)
            PW.spaced(d, W - 182, 126, "247", font(BOLD, 64), RED + (al,), 4)
            if u > 2.6:
                PW.spaced(d, W - 182, 206, "TIMES HE STOPPED", font(SEMI, 26), (235, 235, 240, al), 6)
                PW.spaced(d, W - 182, 232, "0", font(BOLD, int(64 * (1 + 0.3 * max(0, 1 - abs(u - 2.8) / 0.2)))), GOLD + (al,), 4)
        caption(im, s, s - u + 7.0, s - u + 9.8, "THEY CALLED IT A WASTE OF TIME.", "IT WAS TRAINING.", y=760)
        if u > dur - 0.6:
            ImageDraw.Draw(im).rectangle((0, 0, W, H), fill=(0, 0, 0, int(255 * smooth(prog(u, dur - 0.6, dur)))))
    letterbox(im)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t), y=86).convert("RGB"))


# ---------------------------------------------------------------- render + sound
FPS, SR = 30, 44100
NF = int(round(VDUR * FPS))
MUSIC = [("Undaunted.mp3", 0.0, 0.0, CH1_END, 0.55),                          # (file, file start, at, until, gain)
         ("Sad Trio.mp3", 0.0, CH1_END - 0.5, SC_T["ladder"][0], 0.6),
         ("The Escalation.mp3", 150.0, SC_T["ladder"][0] - 0.3, SC_T["arrive"][0] + 1.0, 0.6),
         ("Eternal Hope.mp3", 0.0, SC_T["arrive"][0] + 0.5, VDUR, 0.7)]


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))
    for f, fs, at, until, g in MUSIC:
        put(out, track(f, fs, until - at + 0.5), at, g, fin=0.4, fout=1.0)

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def rain_bed(a, b, g):
        L = b - a
        w = noise(L, int(a * 7), lo=1200, hi=9000)[:int(L * SR)]
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.3 * SR), 0, 1)
        mix_in(out, w, a, g, 0.0)
    rain_bed(0.0, T_REW0, 0.35)
    for nm in ("storm", "inhaler", "phone", "ladder", "out", "hang", "top", "pharm", "gotit", "replay", "slip", "stretch"):
        a, b = SC_T[nm]
        rain_bed(a, b, 0.22 if nm in ("storm", "inhaler", "phone") else 0.33)
    # thunder
    for t in (SC_T["storm"][0] + 0.25, SC_T["storm"][0] + 3.1):
        burst(t + 0.15, 2.2, 20, 300, 1.0, int(t * 3))
    # hook: takeoff + whoosh, rewind
    burst(T_LEAP + 0.1, 0.25, 60, 1500, 0.7, 1)
    burst(T_LEAP + TC, 0.9, 400, 4000, 0.3, 2)
    w = noise(1.0, 5, lo=300, hi=6000)[:SR]
    mix_in(out, w * np.linspace(0.2, 1, SR) * np.sin(np.linspace(0, 60, SR)) ** 2, T_REW0, 0.5, 0.0)
    # CH1 landings + counter ticks
    for t0, _ in OBS:
        burst(CH1 + t0 + 0.55, 0.2, 60, 1800, 0.5, int(t0 * 10))
        mix_in(out, tone(880, 0.12, (1, 0.3), a=0.002, d=0.1), CH1 + t0 + 0.5, 0.25, 0.0)
    # inhaler clicks, the empty buzz
    a0 = SC_T["inhaler"][0]
    for t in (0.9, 1.7):
        burst(a0 + t, 0.08, 1000, 6000, 0.6, int(t * 10) + 50)
    mix_in(out, tone(110, 0.6, (1, 0.6, 0.4), a=0.01, d=0.4), a0 + 2.3, 0.4, 0.0)
    # phone ring
    p0 = SC_T["phone"][0]
    for k in range(2):
        mix_in(out, (tone(440, 0.4, (1,), a=0.01, d=0.05) + tone(480, 0.4, (1,), a=0.01, d=0.05)) * 0.5, p0 + 0.1 + 0.6 * k, 0.25, 0.0)
    # landings and whooshes in the run
    for nm, ts in (("out", (0.8 + 0.3, 2.0 + 0.3, OUT_LEAP_T + TC + 1.0)), ("hang", (0.5 + TC + 0.42, )), ("replay", (T_LAND,)),
                   ("slip", (1.0 + 0.5,)), ("stretch", (1.1 + 0.3, 2.75 + TC + 0.62))):
        for t in ts:
            burst(SC_T[nm][0] + t, 0.3, 50, 1500, 0.8, int(t * 13))
    for nm, _ in SCENES:
        t0 = SC_T[nm][0]
        w_ = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, t0 - 0.2, 0.12, 0.0)
    # heartbeat while he lies there
    s0 = SC_T["slip"][0]
    for k in range(6):
        for dt, g in ((0.0, 0.9), (0.22, 0.6)):
            mix_in(out, tone(55, 0.18, (1, 0.5), a=0.003, d=0.15), s0 + 1.9 + 0.5 * k + dt, g, 0.0)
    # the 00:09 hit, and the last chord
    mix_in(out, tone(523, 1.6, (1, 0.5, 0.3), a=0.005, d=1.2) * 0.4, SC_T["arrive"][0] + 1.5, 0.5, 0.0)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 1.0, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 2.6, 8.0, 15.0, 24.0, 30.0, 35.0, 39.0, 44.0, 49.0, 54.0, 58.0,
                                                   62.0, 65.0, 71.0, 77.0, 83.0, 89.0, 96.0, 101.0]
        cols = 4
        cw, ch = 480, 270
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)


if __name__ == "__main__":
    main()
