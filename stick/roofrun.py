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
from perfect_wave import clamp, font, lerp, prog, smooth  # noqa
from money_chars import S, GOLD  # noqa
from money import text  # noqa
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
CH1_END = CH1 + 26.0


# ---------------------------------------------------------------- the night city (hook)
GAP0, GAP1 = 0.0, 520.0       # the gap between roof A (x < 0) and roof B (x > 520)
ROOF_B = -70.0                # roof B is a little lower
STREET = -1700.0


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


def kid_leap(u, x0, x1, z, air, apex=180.0):
    """u: time since the crouch; returns (pose, phase)"""
    J = "049/49_04"
    if u < TC:
        return P3(J, lerp(J_C0, J_C1, u / TC), x0, z, 0.0), "drive"
    if u < TC + air:
        k = (u - TC) / air
        p = P3(J, lerp(J_C1, J_A1, k), lerp(x0, x1, k), z, 0.0)
        y0 = 0.0
        y1 = ROOF_B
        return shift3(p, 0, lerp(y0, y1, k) + 4 * apex * k * (1 - k), 0), "air"
    v = clamp((u - TC - air) / TL)
    return shift3(P3(J, lerp(J_A1, J_L1, v), x1, z, 0.0), 0, ROOF_B, 0), "land"


def hook_pose(s):
    x_take = GAP0 - 40
    x_land = GAP1 + 120
    if s < T_LEAP:
        x = x_take - RV * (T_LEAP - s)
        return run3(x, x, 0, 0.0), x
    u = s - T_LEAP
    p, ph = kid_leap(u, x_take, x_land, 0, AIR)
    return p, p["hip"][0]


def hook_scene(st, s):
    s_ = min(s, T_FREEZE)
    p, hx = hook_pose(s_)
    k = smooth(prog(s_, T_LEAP - 0.6, T_LEAP + TC + 0.3))
    run_t = (hx + 160, 150, 0)
    gap_t = ((GAP0 + GAP1) / 2 + 40, 230, 0)
    cam = PCam(tuple(lerp(a_, b_, k) for a_, b_ in zip(run_t, gap_t)), lerp(-0.25, -0.12, k), lerp(0.08, 0.2, k), lerp(900, 1650, k), 1500, W, H, 0.5)
    sky(st, (6, 8, 18), (26, 28, 48), stars=False)
    d = ImageDraw.Draw(st)
    BZ.skyline(d, cam, 3600, 41, (24, 26, 44), 0.5, x0=-4000, x1=5000)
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


# ---------------------------------------------------------------- frame
_FRZ = {}


def frame_story(s):
    if s < T_FREEZE + 0.001 or s < T_REW0:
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


def frame(t):
    return np.asarray(brand.tag(frame_story(t), y=86).convert("RGB"))


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 0.9, 1.6, 2.1, 2.6, 3.3, 4.6, 6.2, 7.2, 9.6, 11.5, 13.0, 15.5, 18.5, 20.5, 23.0]
        cols = 4
        cw, ch = 480, 270
        import math as _m
        sheet = Image.new("RGB", (cw * cols, ch * _m.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "freeze", round(T_FREEZE, 2), "ch1", round(CH1, 2))
        return


if __name__ == "__main__":
    main()
