#!/usr/bin/env python3
"""SHE LEFT THE PORCH LIGHT ON FOR 20 YEARS - portrait 1080x1920, ~35 s. Our own design for the owner's reference story.

A mom leaves the porch light on every night for her son: AGE 8 (he runs home, "MOM, I'M HOME!"), AGE 16 (late, in the
rain), AGE 22 (he leaves for the city: "I'LL CALL EVERY DAY!"). Then the years pass on the porch - MISSED CALLS climb -
she ages in the rocking chair, phone glowing in her lap, lantern lit, while he ignores her call at his standing desk.
That night the lantern is OFF. He runs home through the snow ("MOM?!"), kneels at her chair, she opens her eyes
("YOU CAME HOME." / "NOW IT'S MY TURN, MOM."), the light comes back on. CALL THEM. / WHILE THE LIGHT IS STILL ON.

Our design: a stone-and-timber cottage (arched green door, brass lantern, rocking chair, maple tree, mailbox, flower
boxes), characters with outfits and hair (mom: teal dress + bun; kid: blue sweater + yellow backpack; ...), a 3D
perspective camera that pushes in and pulls back, four seasons of weather, all moves from real mocap.

Motion (CMU): run 09_01, walk 07_01, wave 141_16, joy 79_69, sad 79_71, scared 79_73, typing 79_85, sit 13_04,
get up / kneel 140_01, sit + comfort 22_03 / 23_03.

    python3 stick/porchlight.py --stills [t ...]   -> stick/porchlight/stills.png   (t = video seconds)
    python3 stick/porchlight.py stick/porchlight.mp4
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
import hq  # noqa
import brand  # noqa
import plank as PK  # noqa
import biz as BZ  # noqa
import tryagain2 as TA  # noqa
from biz import box, sky, P3, walk3, run3, loop3, blendp, face_bits  # noqa
from janitor import clip_poly, seg3, poly3  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, SERIF_B  # noqa
from mocap import SEG  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, PCam  # noqa
import closer as C  # noqa  (panel, grade, faded, overlay, glow, floor_pool - the portrait render helpers)

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "porchlight"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
FPS, SR = 30, 44100
SPEED = 1.25
CREAM = (250, 240, 222)
LAMP = (255, 214, 150)

RUN, WALK, WAVE, JOY, SADC, SCARED = "009/09_01", "007/07_01", "141/141_16", "079/79_69", "079/79_71", "079/79_73"
IDLE = SCARED
TYPE, SIT, GETUP, SIT_A, KNEEL_B, POINT = "079/79_85", "013/13_04", "140/140_01", "022/22_03", "023/23_03", "018/18_11"
RUN_A, RUN_P, RSTRIDE = BZ.RUN_A, BZ.RUN_P, BZ.RSTRIDE
WALK_A, WALK_P, STRIDE = BZ.WALK_A, BZ.WALK_P, BZ.STRIDE


# ================================================================ characters: outfits, hair, packs
def OUT(**k):
    base = dict(skin=(244, 214, 186), top=(120, 140, 200), pants=(60, 66, 100), calf=None, shoe=(40, 36, 44), hair=(60, 40, 30),
                style="short", skirt=None, pack=None, longsleeve=True, scarf=None)
    base.update(k)
    return base


KID_O = OUT(top=(86, 150, 230), pants=(70, 72, 110), shoe=(214, 70, 60), hair=(70, 44, 30), style="tuft", pack=(250, 190, 50),
            longsleeve=True)
TEEN_O = OUT(top=(88, 168, 128), pants=(54, 62, 96), shoe=(236, 236, 240), hair=(30, 26, 30), style="messy", pack=(60, 64, 80))
SON_O = OUT(top=(222, 164, 62), pants=(48, 56, 88), shoe=(54, 40, 34), hair=(66, 44, 34), style="short")
SON_W = OUT(top=(222, 164, 62), pants=(48, 56, 88), shoe=(54, 40, 34), hair=(66, 44, 34), style="short", scarf=(214, 62, 56))


def mom_out(age):
    """age 0..1: brown -> grey -> white hair; teal dress young, a cardigan when old"""
    hair = tuple(int(lerp(a, b, clamp(age * 1.4))) for a, b in zip((72, 48, 36), (232, 232, 238)))
    dress = tuple(int(lerp(a, b, age)) for a, b in zip((62, 148, 156), (86, 120, 140)))
    return OUT(top=dress, pants=dress, calf=(236, 208, 188), shoe=(60, 44, 40), hair=hair, style="bun", skirt=dress, longsleeve=False,
               scarf=None)


def full_s(p, hd, k):
    """add shoulders and toes (scaled for kids)"""
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
    q = dict(p)
    q["sl"] = p["neck"] + lat * -PK.HALF_SH * k + np.array([0, -4 * k, 0])
    q["sr"] = p["neck"] + lat * PK.HALF_SH * k + np.array([0, -4 * k, 0])
    for s_ in "lr":
        q["t" + s_] = p["f" + s_] + f * 16 * k + np.array([0, -5 * k, 0])
    return q


def bone_col(a, b, o):
    if (a, b) in (("neck", "hip"), ("sl", "sr")):
        return o["top"]
    if (a, b) in (("sl", "el"), ("sr", "er")):
        return o["top"]
    if (a, b) in (("el", "hl"), ("er", "hr")):
        return o["top"] if o["longsleeve"] else o["skin"]
    if (a, b) in (("hip", "kl"), ("hip", "kr")):
        return o["pants"]
    if (a, b) in (("kl", "fl"), ("kr", "fr")):
        return o["calf"] or o["pants"]
    return o["shoe"]


def hair(st, cam, q, hd, o, k):
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    r = 30 * S * k * z
    a = cam.pt(h + np.array([0, 13 * k, 0]))
    col = o["hair"] + (255,)
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    st_ = o["style"]
    if st_ == "bun":                                   # the bun sits behind the head
        back = h - f * 26 * k + np.array([0, 12 * k, 0])
        if cam.depth(back) > cam.depth(h):
            b = cam.pt(back)
            ell(d, b[0], b[1], 17 * S * k * z, 17 * S * k * z, col)
    d.chord(((a[0] - r * 1.04) * K, (a[1] - r * 0.98) * K, (a[0] + r * 1.04) * K, (a[1] + r * 0.62) * K), 180, 360, fill=col)
    if st_ == "tuft":
        for dx in (-0.25, 0.1):
            poly(d, [(a[0] + r * dx, a[1] - r * 0.9), (a[0] + r * (dx + 0.16), a[1] - r * 1.35), (a[0] + r * (dx + 0.34), a[1] - r * 0.88)], col)
    elif st_ == "messy":
        for dx, hh in ((-0.7, 0.35), (-0.25, 0.5), (0.2, 0.42), (0.62, 0.3)):
            poly(d, [(a[0] + r * (dx - 0.18), a[1] - r * 0.72), (a[0] + r * dx, a[1] - r * (0.95 + hh)), (a[0] + r * (dx + 0.2), a[1] - r * 0.72)], col)
    elif st_ == "short":
        d.chord(((a[0] - r * 1.04) * K, (a[1] - r * 1.05) * K, (a[0] + r * 0.4) * K, (a[1] + r * 0.45) * K), 180, 360, fill=tuple(min(255, int(c * 1.18)) for c in o["hair"]) + (255,))


def fshadow(st, cam, q, yf, a=0.5):
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    qq = K / 4
    for a_, b_, r in PK.BONES:
        A = cam.pt(np.array([q[a_][0] + 14, yf, q[a_][2] + 18]))
        B = cam.pt(np.array([q[b_][0] + 14, yf, q[b_][2] + 18]))
        gd.line([(A[0] * qq, A[1] * qq), (B[0] * qq, B[1] * qq)], fill=(0, 0, 0, int(200 * a)), width=max(1, int(2.4 * r * cam.scale_at(q[a_]) * qq)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * qq)).resize(st.size, Image.BILINEAR))


def figure_c(st, cam, p, hd, o, expr="neutral", k=1.0, shadow=True, eyes=True, floor_y=None):
    """capsule figure with an outfit: top, sleeves, pants / skirt, shoes, skin, hair, backpack, scarf"""
    q = full_s(p, hd, k)
    if shadow:
        fshadow(st, cam, q, ground_y(min(q["fl"][2], q["fr"][2])) if floor_y is None else floor_y, 0.5)
    d = ImageDraw.Draw(st)
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    out_col = (24, 24, 30)
    items = [(cam.depth((q[a] + q[b]) / 2), "bone", a, b, r) for a, b, r in PK.BONES]
    items.append((cam.depth(q["head"]) + 4, "head", None, None, 0))
    if o["skirt"]:
        items.append((cam.depth(q["hip"]) - 4, "skirt", None, None, 0))
    if o["pack"]:
        pc = (q["neck"] * 0.55 + q["hip"] * 0.45) - f * 17 * k
        items.append((cam.depth(pc), "pack", None, None, 0))
    items.sort(key=lambda t: -t[0])
    R3 = 30 * S * k
    hp = cam.pt(q["head"])
    for dep, kind, a, b, r in items:
        if kind == "bone":
            sc = cam.scale_at((q[a] + q[b]) / 2)
            PK.capsule(d, cam.pt(q[a]), cam.pt(q[b]), r * S * k * sc, bone_col(a, b, o), out_col)
        elif kind == "head":
            PK.sphere(d, hp, R3 * cam.scale_at(q["head"]), o["skin"], out_col, [], eye=False)
            hair(st, cam, q, hd, o, k)
            d = ImageDraw.Draw(st)
            if eyes:
                face_bits(d, cam, q, hd, expr, R3)
            if o["scarf"]:
                nk = q["neck"] + np.array([0, -4 * k, 0])
                a_ = cam.pt(nk)
                z = cam.scale_at(nk)
                rrect(d, (a_[0] - 24 * S * k * z, a_[1] - 5 * z, a_[0] + 24 * S * k * z, a_[1] + 13 * z), 6 * z, o["scarf"] + (255,), outline=out_col + (255,), w=2)
        elif kind == "skirt":
            lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
            mid = (q["kl"] + q["kr"]) / 2
            pts = [cam.pt(q["hip"] + lat * -18 * k + np.array([0, 12 * k, 0])), cam.pt(q["hip"] + lat * 18 * k + np.array([0, 12 * k, 0])),
                   cam.pt(mid + lat * 40 * k + np.array([0, -6 * k, 0])), cam.pt(mid + lat * -40 * k + np.array([0, -6 * k, 0]))]
            poly(d, pts, o["skirt"] + (255,))
            line(d, [pts[3], pts[2]], tuple(int(c * 0.7) for c in o["skirt"]) + (255,), 3)
        elif kind == "pack":
            pc = (q["neck"] * 0.55 + q["hip"] * 0.45) - f * 17 * k
            a_, b_ = cam.pt(pc + np.array([0, 22 * k, 0])), cam.pt(pc + np.array([0, -22 * k, 0]))
            PK.capsule(d, a_, b_, 17 * S * k * cam.scale_at(pc), o["pack"], out_col)
    return cam.pose(q), q


def P3s(name, t, x, z, hd, k=1.0):
    return pose3(name, t, (x, z), hd, S * k)


def run_s(dist, x, z, hd, k=1.0):
    ph = (dist / (RSTRIDE * k)) % 1.0
    return P3s(RUN, RUN_A + ph * RUN_P, x, z, hd, k)


def walk_s(dist, x, z, hd, k=1.0):
    ph = (dist / (STRIDE * k)) % 1.0
    return P3s(WALK, WALK_A + ph * WALK_P, x, z, hd, k)


def loop_s(name, a, b, tt, x, z, hd, k=1.0, O=0.25):
    L = b - a - O
    tau = tt % L
    p = P3s(name, a + tau, x, z, hd, k)
    if tau < O:
        p = blend3(P3s(name, a + L + tau, x, z, hd, k), p, smooth(tau / O))
    return p


class Path:
    """a polyline on the ground: position + a smoothed heading at distance d"""

    def __init__(self, pts):
        self.pts = [np.array(p, float) for p in pts]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + float(np.linalg.norm(b - a)))
        self.L = self.cum[-1]

    def at(self, d):
        d = clamp(d, 0, self.L)
        for i in range(len(self.pts) - 1):
            if d <= self.cum[i + 1] + 1e-9:
                f = (d - self.cum[i]) / max(1e-9, self.cum[i + 1] - self.cum[i])
                return self.pts[i] * (1 - f) + self.pts[i + 1] * f
        return self.pts[-1]

    def state(self, d, win=45.0):
        a, b = self.at(d - win), self.at(d + win)
        v = b - a
        return self.at(d), math.atan2(v[1], v[0])


DECK, STEP_Z0, STEP_Z1 = 40.0, 0.0, 40.0


def ground_y(z):
    """walking up the three porch steps"""
    return DECK * smooth(clamp((z - STEP_Z0) / (STEP_Z1 - STEP_Z0)))


def rock(p, cx, ang):
    """a rocking chair rocks about its rocker line at x = cx (rotation in the x-y plane)"""
    c, s_ = math.cos(ang), math.sin(ang)
    return {j: np.array([cx + (v[0] - cx) * c - v[1] * s_, (v[0] - cx) * s_ + v[1] * c, v[2]]) for j, v in p.items()}


def say(st, s, t0, t1, txt, sp, dx=0, dy=-110, size=40, col=CREAM):
    """a dialogue bubble: soft dark glass with a warm outline and a little tail"""
    if not (t0 <= s < t1):
        return
    k = hq.pop(s, t0, 0.2) * (1 - smooth(prog(s, t1 - 0.2, t1)))
    if k < 0.05:
        return
    x, y = sp["head"][0] + dx, sp["head"][1] + dy
    f = font(BOLD, max(6, int(size * K * k)))
    tw = f.getlength(txt)
    bw, bh = tw + 44 * K * k, size * 1.9 * K * k
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    x0, y0 = x * K - bw / 2, y * K - bh
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], int(22 * K * k), fill=(14, 16, 28, 215), outline=(255, 214, 150, 255), width=int(3 * K))
    d.polygon([(x * K - 14 * K * k, y0 + bh - 2), (x * K + 14 * K * k, y0 + bh - 2), (x * K - 3 * K * k, y0 + bh + 22 * K * k)], fill=(14, 16, 28, 215))
    d.text((x0 + 22 * K * k, y0 + 9 * K * k), txt, font=f, fill=col + (255,))
    st.alpha_composite(g)


# ================================================================ the cottage world
def tint(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


ENVS = {
    "spring": dict(sky=((8, 14, 42), (38, 58, 94)), ground=(34, 78, 66), canopy=(76, 142, 98), dim=0.62, rain=0.0, snow=0.0, leaves=0.0,
                   flies=True, moon=True, bare=False, snowy=False, hills=((20, 34, 60), (28, 46, 74))),
    "rain": dict(sky=((10, 14, 26), (34, 44, 64)), ground=(28, 62, 58), canopy=(58, 112, 86), dim=0.5, rain=1.0, snow=0.0, leaves=0.0,
                 flies=False, moon=False, bare=False, snowy=False, hills=((18, 28, 46), (24, 38, 58))),
    "autumn": dict(sky=((70, 48, 104), (252, 150, 98)), ground=(104, 96, 52), canopy=(226, 112, 38), dim=0.92, rain=0.0, snow=0.0, leaves=1.0,
                   flies=False, moon=False, bare=False, snowy=False, hills=((84, 56, 92), (112, 66, 90))),
    "winter": dict(sky=((6, 10, 32), (42, 60, 106)), ground=(150, 168, 206), canopy=(0, 0, 0), dim=0.7, rain=0.0, snow=1.0, leaves=0.0,
                   flies=False, moon=True, bare=True, snowy=True, hills=((26, 38, 76), (40, 56, 96))),
    "bloom": dict(sky=((14, 18, 44), (60, 70, 112)), ground=(46, 90, 74), canopy=(244, 152, 186), dim=0.6, rain=0.7, snow=0.0, leaves=0.6,
                  flies=False, moon=False, bare=False, snowy=False, hills=((26, 36, 64), (36, 50, 80))),
}
# the geometry (units ~ our figure scale: a person is ~190 tall)
HX = 400.0                    # half-width of the house
DOOR_X = 215.0
LANT = np.array([40.0, 296.0, 150.0])
CHAIR_X, CHAIR_Z = -215.0, 150.0
STEP_X0, STEP_X1 = -45.0, 85.0
WALK_Z = -70.0


def gblob(st, cam, p3, r, col, a, flat=1.0):
    """a smooth radial light (gaussian falloff) centred on a 3D point; flat < 1 squashes it into a pool on the floor"""
    if a <= 0.004:
        return
    p3 = tuple(p3)
    if cam.depth(p3) < 60:
        return
    w, h = st.size[0] // 4, st.size[1] // 4
    c = cam.pt(p3)
    z = cam.scale_at(p3)
    cx, cy = c[0] * K / 4, c[1] * K / 4
    sx = max(2.0, r * z / 2 * K / 4)
    ys, xs = np.mgrid[0:h, 0:w]
    g = np.exp(-(((xs - cx) / sx) ** 2 + ((ys - cy) / (sx * flat)) ** 2) / 2)
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = col
    arr[..., 3] = np.clip(255 * a * g, 0, 255).astype(np.uint8)
    st.alpha_composite(Image.fromarray(arr, "RGBA").resize(st.size, Image.BILINEAR))


def lit(st, cam, p3, r, col, a, blur=26):
    gblob(st, cam, p3, r, col, a)


def gpool(st, cam, x, y, z, r, col, a):
    gblob(st, cam, (x, y, z), r, col, a, 0.34)


def tree(st, cam, E, s, tx=-690.0, tz=140.0):
    d = ImageDraw.Draw(st)
    trunk = (86, 64, 56) if not E["snowy"] else (74, 62, 62)
    poly3(d, cam, [(tx - 26, 0, tz), (tx + 26, 0, tz), (tx + 14, 280, tz), (tx - 14, 280, tz)], trunk + (255,))
    if E["bare"]:
        rng = np.random.default_rng(5)
        for j in range(11):
            a = rng.uniform(-1.2, 1.2) + math.pi / 2
            L = rng.uniform(110, 230)
            y0 = rng.uniform(200, 300)
            p0 = np.array([tx, y0, tz])
            p1 = p0 + np.array([math.cos(a) * L, math.sin(a) * L, 0])
            seg3(d, cam, p0, p1, trunk + (255,), 7)
            p2 = p1 + np.array([math.cos(a + 0.5) * L * 0.5, math.sin(a + 0.5) * L * 0.5, 0])
            seg3(d, cam, p1, p2, trunk + (255,), 4)
            if E["snowy"]:
                seg3(d, cam, p0 + np.array([0, 4, 0]), p1 + np.array([0, 4, 0]), (236, 244, 255, 255), 3)
        return
    rng = np.random.default_rng(8)
    for j in range(13):
        ang = rng.uniform(0, 6.28)
        rad = rng.uniform(0, 150)
        q = (tx + math.cos(ang) * rad, 380 + math.sin(ang) * rad * 0.62, tz + rng.uniform(-30, 30))
        c = cam.pt(q)
        r = rng.uniform(95, 150) * cam.scale_at(q)
        jit = rng.uniform(0.82, 1.18)
        ell(d, c[0], c[1], r, r * 0.9, tint(E["canopy"], jit * E["dim"] * 1.15) + (255,))


def mailbox(st, cam, E):
    d = ImageDraw.Draw(st)
    x, z = -480.0, 90.0
    seg3(d, cam, np.array([x, 0, z]), np.array([x, 95, z]), (96, 74, 60, 255), 8)
    box(d, cam, x - 34, x + 34, 95, 135, z - 22, z + 22, tint((70, 110, 190), E["dim"] * 1.4))
    box(d, cam, x + 34, x + 40, 118, 150, z - 4, z + 4, (214, 60, 56))


def cottage(st, cam, E, s, lantern=1.0, door_open=0.0, win_on=1.0):
    d = ImageDraw.Draw(st)
    k = E["dim"]
    stone = tint((128, 128, 140), k)
    wood = tint((226, 206, 170), k)
    trim = tint((250, 244, 230), k * 1.05)
    roofc = tint((92, 70, 96) if not E["snowy"] else (92, 70, 96), k)
    # main wall (timber siding over a stone foundation line)
    poly3(d, cam, [(-HX, DECK, 300), (HX, DECK, 300), (HX, 560, 300), (-HX, 560, 300)], wood + (255,))
    for y in np.arange(DECK + 28, 560, 30):
        seg3(d, cam, np.array([-HX, y, 299]), np.array([HX, y, 299]), tint(wood, 0.88) + (255,), 2)
    # chimney
    box(d, cam, 250, 330, 600, 760, 330, 400, tint((150, 98, 86), k))
    box(d, cam, 240, 340, 760, 785, 322, 408, tint((120, 78, 70), k))
    # the main roof (a big slanted quad) + its fascia
    poly3(d, cam, [(-HX - 60, 540, 200), (HX + 60, 540, 200), (HX + 60, 800, 330), (-HX - 60, 800, 330)], roofc + (255,))
    for y in np.arange(560, 800, 24):
        f = (y - 540) / 260
        seg3(d, cam, np.array([-HX - 60, y, 200 + 130 * f]), np.array([HX + 60, y, 200 + 130 * f]), tint(roofc, 0.8) + (255,), 2)
    seg3(d, cam, np.array([-HX - 60, 540, 200]), np.array([HX + 60, 540, 200]), trim + (255,), 6)
    if E["snowy"]:
        poly3(d, cam, [(-HX - 60, 556, 204), (HX + 60, 556, 204), (HX + 60, 800, 330), (-HX - 60, 800, 330)], tint((226, 236, 250), 0.78) + (255,))
    # windows: two upstairs, one downstairs beside the door
    def window(x0, x1, y0, y1, z=298, flowers=False):
        glow_c = (255, 206, 130) if win_on > 0.5 else tint((60, 76, 110), k)
        poly3(d, cam, [(x0 - 12, y0 - 12, z), (x1 + 12, y0 - 12, z), (x1 + 12, y1 + 12, z), (x0 - 12, y1 + 12, z)], trim + (255,))
        poly3(d, cam, [(x0, y0, z - 1), (x1, y0, z - 1), (x1, y1, z - 1), (x0, y1, z - 1)], glow_c + (255,))
        seg3(d, cam, np.array([(x0 + x1) / 2, y0, z - 2]), np.array([(x0 + x1) / 2, y1, z - 2]), trim + (255,), 4)
        seg3(d, cam, np.array([x0, (y0 + y1) / 2, z - 2]), np.array([x1, (y0 + y1) / 2, z - 2]), trim + (255,), 4)
        if flowers:
            box(d, cam, x0 - 14, x1 + 14, y0 - 30, y0 - 8, z - 30, z - 2, tint((120, 80, 60), k))
            for fx in np.linspace(x0, x1, 7):
                c = cam.pt((fx, y0 - 2, z - 16))
                r = 8 * cam.scale_at((fx, y0, z))
                ell(d, c[0], c[1], r, r, [(240, 90, 120), (250, 200, 80), (200, 120, 240)][int(fx) % 3] + (255,))
    window(-280, -150, 420, 520)
    window(150, 280, 420, 520)
    window(285, HX - 25, 170, 300, flowers=True)
    # the arched green door
    dx0, dx1, dy0, dy1 = DOOR_X - 55, DOOR_X + 55, DECK, DECK + 235
    arch = [(DOOR_X + 55 * math.cos(a), dy1 + 52 * math.sin(a), 297) for a in np.linspace(0, math.pi, 14)]
    poly3(d, cam, [(dx0 - 14, dy0, 298), (dx1 + 14, dy0, 298)] + [(x + (14 if x > DOOR_X else -14) * 0.7, y + 12, z) for x, y, z in arch], trim + (255,))
    if door_open > 0:
        poly3(d, cam, [(dx0, dy0, 296), (dx1, dy0, 296), (dx1, dy1, 296)] + arch + [(dx0, dy1, 296)], (255, 226, 160, 255))
        poly3(d, cam, [(dx0, dy0, 296), (dx0 + 22, dy0, 292), (dx0 + 22, dy1 + 6, 292), (dx0, dy1, 296)], tint((46, 112, 92), 1.0) + (255,))
    else:
        poly3(d, cam, [(dx0, dy0, 296), (dx1, dy0, 296), (dx1, dy1, 296)] + arch + [(dx0, dy1, 296)], tint((46, 118, 94), k * 1.25) + (255,))
        for yy in (dy0 + 60, dy0 + 150):
            seg3(d, cam, np.array([dx0 + 14, yy, 295]), np.array([dx1 - 14, yy, 295]), tint((36, 92, 74), k * 1.2) + (255,), 3)
        c = cam.pt((dx1 - 16, dy0 + 112, 294))
        r = 6 * cam.scale_at((dx1, dy0, 294))
        ell(d, c[0], c[1], r, r, (236, 190, 90, 255))
    # the porch: roof (underside), posts, deck, steps, foundation
    under = tint((96, 68, 52), k * 1.1)
    poly3(d, cam, [(-HX, 316, 40), (HX, 316, 40), (HX, 372, 300), (-HX, 372, 300)], under + (255,))
    seg3(d, cam, np.array([-HX, 316, 40]), np.array([HX, 316, 40]), trim + (255,), 8)
    if E["snowy"]:
        poly3(d, cam, [(-HX - 24, 322, 30), (HX + 24, 322, 30), (HX + 24, 336, 60), (-HX - 24, 336, 60)], (234, 242, 252, 255))
    for px in (-HX + 12, HX - 12):
        poly3(d, cam, [(px - 9, DECK, 70), (px + 9, DECK, 70), (px + 9, 316, 70), (px - 9, 316, 70)], trim + (255,))
    poly3(d, cam, [(-HX, DECK, 40), (HX, DECK, 40), (HX, DECK, 300), (-HX, DECK, 300)], tint((156, 112, 78), k * 1.15) + (255,))
    for x in np.arange(-HX, HX + 1, 52):
        seg3(d, cam, np.array([x, DECK + 0.3, 40]), np.array([x, DECK + 0.3, 300]), tint((120, 84, 58), k) + (255,), 2)
    poly3(d, cam, [(-HX, 0, 40), (HX, 0, 40), (HX, DECK, 40), (-HX, DECK, 40)], stone + (255,))
    for row, yy in enumerate((13, 27)):
        seg3(d, cam, np.array([-HX, yy, 39]), np.array([HX, yy, 39]), tint(stone, 0.8) + (255,), 2)
    for i, (z0, z1, h) in enumerate(((27, 40, 13), (14, 27, 26), (0, 14, 40))):
        pass
    for z0, h in ((26, 13.3), (13, 26.6), (0, 40)):
        box(d, cam, STEP_X0, STEP_X1, 0, h, z0, z0 + 14, tint((176, 170, 164), k * 1.15))
    # lantern: chain + brass cage + glass
    L = lantern
    seg3(d, cam, np.array([LANT[0], 372 - 0.26 * (LANT[2] - 40) + 8, LANT[2]]), np.array([LANT[0], LANT[1] + 36, LANT[2]]), (70, 60, 50, 255), 3)
    box(d, cam, LANT[0] - 16, LANT[0] + 16, LANT[1] - 44, LANT[1] + 6, LANT[2] - 16, LANT[2] + 16, (112, 84, 40) if L > 0.05 else (70, 56, 40))
    glass = (255, 232, 160) if L > 0.05 else (44, 44, 52)
    poly3(d, cam, [(LANT[0] - 11, LANT[1] - 38, LANT[2] - 17), (LANT[0] + 11, LANT[1] - 38, LANT[2] - 17), (LANT[0] + 11, LANT[1], LANT[2] - 17), (LANT[0] - 11, LANT[1], LANT[2] - 17)], glass + (255,))
    # the lantern's light: bloom, the warm wash on the deck / wall / path
    if L > 0.02:
        flick = 1.0 + 0.04 * math.sin(s * 11) + 0.03 * math.sin(s * 23)
        lit(st, cam, LANT - np.array([0, 20, 0]), 110, LAMP, 0.6 * L * flick, 10)
        lit(st, cam, LANT - np.array([0, 20, 0]), 420, LAMP, 0.10 * L * flick, 50)
        C.floor_pool(st, cam, LANT[0], 150, 300, LAMP, 0.26 * L, DECK, 30)
        C.floor_pool(st, cam, 0, -60, 600, LAMP, 0.18 * L, 0.0, 50)
    if win_on > 0.5:
        for wx in (-215, 215):
            lit(st, cam, (wx, 470, 296), 200, (255, 200, 120), 0.3)
        lit(st, cam, (332, 235, 296), 180, (255, 200, 120), 0.3)
        gpool(st, cam, 332, 0, 200, 300, (255, 200, 120), 0.18)
    if door_open > 0:
        lit(st, cam, (DOOR_X, 140, 292), 380, (255, 214, 140), 0.5 * door_open)
        gpool(st, cam, DOOR_X - 60, DECK, 150, 420, (255, 220, 150), 0.5 * door_open)


def rocker(st, cam, E, ang=0.0, cx=CHAIR_X, cz=CHAIR_Z):
    """the rocking chair, facing -x (toward the path); rocks about its rocker line"""
    d = ImageDraw.Draw(st)
    k = E["dim"]
    col = tint((150, 96, 60), k * 1.25)

    def R(x, y, z):
        c, s_ = math.cos(ang), math.sin(ang)
        return np.array([cx + (x - cx) * c - y * s_, DECK + (x - cx) * s_ + y * c, z])
    for zz in (-36, 36):          # rockers
        pts = [R(cx - 50 + 100 * f, 3 + 10 * (1 - (2 * f - 1) ** 2) * -1 + 10, cz + zz) for f in np.linspace(0, 1, 9)]
        for a_, b_ in zip(pts, pts[1:]):
            seg3(d, cam, a_, b_, col + (255,), 8)
        seg3(d, cam, R(cx - 34, 12, cz + zz), R(cx - 34, 52, cz + zz), col + (255,), 7)
        seg3(d, cam, R(cx + 34, 12, cz + zz), R(cx + 34, 52, cz + zz), col + (255,), 7)
        seg3(d, cam, R(cx + 34, 52, cz + zz), R(cx + 40, 150, cz + zz), col + (255,), 7)
        seg3(d, cam, R(cx - 34, 52, cz + zz), R(cx - 34, 70, cz + zz), col + (255,), 7)
    q = [R(cx - 38, 52, cz - 40), R(cx + 38, 52, cz - 40), R(cx + 38, 52, cz + 40), R(cx - 38, 52, cz + 40)]
    poly3(d, cam, [tuple(v) for v in q], tint((196, 130, 84), k * 1.2) + (255,))
    for yy in (88, 118, 146):
        seg3(d, cam, R(cx + 37 + (yy - 52) * 0.06, yy, cz - 38), R(cx + 37 + (yy - 52) * 0.06, yy, cz + 38), col + (255,), 6)


def blanket(st, cam, p, hd, E):
    """a red-and-cream checked blanket over her lap"""
    d = ImageDraw.Draw(st)
    hip, kl, kr = p["hip"], p["kl"], p["kr"]
    lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    a = hip + lat * -30 + np.array([0, 20, 0])
    b = hip + lat * 30 + np.array([0, 20, 0])
    c = (kl + kr) / 2 + lat * 34 + np.array([0, 4, 0]) + f * 8
    e = (kl + kr) / 2 + lat * -34 + np.array([0, 4, 0]) + f * 8
    pts = [cam.pt(v) for v in (a, b, c, e)]
    poly(d, pts, tint((214, 78, 70), E["dim"] * 1.3) + (255,))
    for j in range(1, 5):
        t = j / 5
        for u_ in (0.0,):
            pA = [cam.pt(a * (1 - t) + e * t), cam.pt(b * (1 - t) + c * t)]
            line(d, pA, tint((250, 232, 214), E["dim"] * 1.3) + (255,), 4)
    for j in range(1, 4):
        t = j / 4
        line(d, [cam.pt(a * (1 - t) + b * t), cam.pt(e * (1 - t) + c * t)], tint((250, 232, 214), E["dim"] * 1.3) + (255,), 4)


def phone_glow(st, cam, p, hd, on=1.0):
    """her phone lit in her lap: a small bright rectangle in the hand + a cool glow on her face"""
    hand = p["hl"] if p["hl"][1] < p["hr"][1] else p["hr"]
    d = ImageDraw.Draw(st)
    c = cam.pt(hand)
    z = cam.scale_at(hand)
    rrect(d, (c[0] - 7 * z, c[1] - 12 * z, c[0] + 7 * z, c[1] + 10 * z), 2 * z, (200, 230, 255, 255), outline=(30, 40, 60, 255), w=1.5)
    lit(st, cam, hand, 60, (150, 200, 255), 0.55 * on)
    lit(st, cam, p["head"] - np.array([0, 10, 0]), 130, (150, 200, 255), 0.16 * on)


def suitcase(st, cam, x, z, y=0.0, k=1.0):
    d = ImageDraw.Draw(st)
    box(d, cam, x - 26, x + 26, y, y + 66, z - 12, z + 12, (150, 88, 62))
    seg3(d, cam, np.array([x - 26, y + 33, z - 13]), np.array([x + 26, y + 33, z - 13]), (110, 60, 44, 255), 3)
    seg3(d, cam, np.array([x - 8, y + 66, z]), np.array([x + 8, y + 66, z]), (60, 40, 30, 255), 5)


def weather(st, w, h, E, s, seed=1):
    """screen-space rain / snow / leaves / fireflies"""
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    if E["rain"] > 0:
        r2 = np.random.default_rng(int(s * 40))
        for _ in range(int(220 * E["rain"])):
            x, y = r2.uniform(-80, w), r2.uniform(0, h)
            line(d, [(x, y), (x + 8, y + 46)], (176, 196, 236, int(90 * E["rain"] + 20)), 2)
    if E["snow"] > 0:
        for j in range(170):
            x0, y0, sp, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(40, 120), rng.uniform(1.4, 4.0)
            x = (x0 + s * 24 + 22 * math.sin(s * 1.2 + y0)) % w
            y = (y0 + s * sp) % h
            ell(d, x, y, r, r, (244, 248, 255, int(120 + 100 * (r / 4))))
    if E["leaves"] > 0:
        for j in range(int(46 * E["leaves"])):
            x0, y0, sp = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(50, 120)
            x = (x0 + s * 38 + 40 * math.sin(s * 1.6 + j)) % w
            y = (y0 + s * sp) % h
            ang = s * 3 + j
            ell(d, x, y, 9, 4.5, (tint(E["canopy"], 1.0 + 0.2 * math.sin(j)) + (230,)))
    if E["flies"]:
        for j in range(26):
            x = rng.uniform(0, w) + 30 * math.sin(s * 0.7 + j)
            y = rng.uniform(h * 0.45, h * 0.95) + 24 * math.cos(s * 0.9 + j * 2)
            a = 0.5 + 0.5 * math.sin(s * 3 + j * 1.7)
            ell(d, x, y, 3.2, 3.2, (255, 244, 170, int(235 * a)))


def world(st, cam, E, s, lantern=1.0, door_open=0.0, win_on=1.0, chair=True, chair_ang=0.0):
    w, h = st.size[0] / K, st.size[1] / K
    sky(st, E["sky"][0], E["sky"][1], stars=E["moon"] or E["bare"], seed=7)
    d = ImageDraw.Draw(st)
    if E["moon"]:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((w * 0.8 - 150) * K, (h * 0.13 - 150) * K, (w * 0.8 + 150) * K, (h * 0.13 + 150) * K), fill=(190, 205, 255, 60))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)))
        d = ImageDraw.Draw(st)
        ell(d, w * 0.8, h * 0.13, 42, 42, (240, 244, 255, 255))
    for lay, (col, amp, by) in enumerate(((E["hills"][0], 120, 0.33), (E["hills"][1], 80, 0.38))):
        pts = [(0, h)]
        for xx in range(0, int(w) + 41, 40):
            yy = h * by + amp * (0.5 * math.sin(xx / 110 + lay * 2) + 0.3 * math.sin(xx / 47 + lay))
            pts.append((xx, yy))
        pts.append((w, h))
        poly(d, pts, col + (255,))
    # the lawn + the stepping-stone walk
    poly3(d, cam, [(-3000, 0, -2600), (3000, 0, -2600), (3000, 0, 2500), (-3000, 0, 2500)], tint(E["ground"], E["dim"] * 1.2) + (255,))
    stone_c = tint((196, 190, 178) if not E["snowy"] else (230, 238, 250), E["dim"] * 1.25)
    for x in np.arange(-2600, 60, 150):
        poly3(d, cam, [(x, 0.4, WALK_Z - 28), (x + 112, 0.4, WALK_Z - 28), (x + 112, 0.4, WALK_Z + 28), (x, 0.4, WALK_Z + 28)], stone_c + (255,))
    for z in np.arange(-30, 0, 40):
        poly3(d, cam, [(STEP_X0 + 10, 0.4, z), (STEP_X1 - 10, 0.4, z), (STEP_X1 - 10, 0.4, z + 30), (STEP_X0 + 10, 0.4, z + 30)], stone_c + (255,))
    tree(st, cam, E, s)
    cottage(st, cam, E, s, lantern, door_open, win_on)
    mailbox(st, cam, E)
    if chair:
        rocker(st, cam, E, chair_ang)


# ================================================================ the scenes
def deck_y(z):
    return ground_y(z)


def on_ground(p, y):
    return shift3(p, 0, y, 0)


def rock_about(p, cx, y0, ang):
    q = shift3(p, 0, -y0, 0)
    return shift3(rock(q, cx, ang), 0, y0, 0)


def seated(t, k_age_unused=0.0, ang=0.0, ease=0.0):
    """the seated mom on the rocking chair (chin-in-hand sit clip, looped), rocking"""
    p = loop_s(SIT, 4.6, 7.4, t, CHAIR_X, CHAIR_Z, math.pi)
    p = shift3(p, 0, DECK + 6, 0)
    return rock_about(p, CHAIR_X, DECK, ang)


def cam_at(tgt, yaw, pit, dist, w, h, cy=0.56):
    return PCam(tuple(tgt), yaw, pit, dist, 1500, w, h, cy)


def label_age(im, s, t0, t1, txt, y=200):
    a = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    def fn(d):
        f = font(BOLD, 64)
        PW.spaced(d, W / 2 + 3, y + 4, txt, f, (0, 0, 0, 160), 10)
        PW.spaced(d, W / 2, y, txt, f, GOLD + (255,), 10)
    C.faded(im, a, fn)


def narr(im, s, t0, t1, l1, l2=None, y=300, size=64, size2=None):
    a = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    if a > 0.01:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((60, y - 30, W - 60, y + size * (1.35 if l2 else 0.2) + (size2 or size) + 30), 50, fill=(6, 8, 18, int(150 * a)))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(26)))
    a2 = smooth(prog(s, t0 + 0.7, t0 + 1.0)) * (1 - smooth(prog(s, t1 - 0.3, t1)))
    C.ttext(im, W / 2, y, l1, size, a=a)
    if l2:
        C.ttext(im, W / 2, y + size * 1.35, l2, size2 or size, col=GOLD, a=a2)


# ---------------------------------------------------------------- 1  AGE 8
S1D = 7.6
S1_KP = Path([(-600, WALK_Z), (-150, WALK_Z)])
S1_KV = 290.0
S1_MP = Path([(215, 100), (20, 100), (20, -22), (20, WALK_Z), (-80, WALK_Z)])
S1_MV = 420.0
S1_M0 = 0.25                                   # she sets off when he appears
S1_ARR = max(S1_KP.L / S1_KV, S1_M0 + S1_MP.L / S1_MV)


def deck_or_ground(x, z):
    return DECK if z >= STEP_Z1 else (ground_y(z) if STEP_X0 <= x <= STEP_X1 else 0.0)


def s1_draw(st, w, h, u):
    E = ENVS["spring"]
    k = smooth(prog(u, 1.6, 7.2))
    cam = cam_at((lerp(-70, -60, k), lerp(150, 130, k), 20), lerp(0.2, 0.04, k), 0.05, lerp(860, 640, k), w, h, 0.57)
    world(st, cam, E, u, 1.0, 1.0)
    # mom: waves at the open door, then runs down the steps to him and kneels
    md = clamp((u - S1_M0) * S1_MV, 0, S1_MP.L)
    mpos, mhd = S1_MP.state(md)
    if u < S1_M0:
        mom = loop_s(WAVE, 0.4, 1.7, u * 1.1, 215, 100, -math.pi / 2 - 0.3)
        mom = on_ground(mom, DECK)
        mhd, ey = -math.pi / 2 - 0.3, "happy"
    elif md < S1_MP.L - 0.5:
        mom = run_s(md, mpos[0], mpos[1], mhd)
        mom = on_ground(mom, deck_or_ground(mpos[0], mpos[1]))
        mom = blendp(on_ground(loop_s(WAVE, 0.4, 1.7, u * 1.1, 215, 100, mhd), DECK), mom, smooth(clamp((u - S1_M0) / 0.15))) if u < S1_M0 + 0.15 else mom
        ey = "happy"
    else:
        v = u - (S1_M0 + S1_MP.L / S1_MV)
        knee = P3s(KNEEL_B, 2.4, -80, WALK_Z, math.pi)
        mom = blendp(on_ground(run_s(S1_MP.L, -80, WALK_Z, math.pi), 0.0), knee, smooth(clamp(v / 0.3)))
        mhd, ey = math.pi, "happy"
    msp, _ = figure_c(st, cam, mom, mhd, mom_out(0.0), ey, 1.0)
    # the boy runs the walk and into her arms
    kd = clamp(S1_KV * u, 0, S1_KP.L)
    kpos, khd = S1_KP.state(kd)
    if u < S1_KP.L / S1_KV:
        kid = run_s(kd, kpos[0], kpos[1], khd, 0.62)
        ex = "happy"
    else:
        v = u - S1_KP.L / S1_KV
        kid = blendp(run_s(S1_KP.L, -150, WALK_Z, 0.0, 0.62), loop_s(JOY, 0.9, 2.5, v + 0.2, -150, WALK_Z, 0.0, 0.62), smooth(clamp(v / 0.25)))
        khd, ex = 0.0, "laugh"
    ksp, _ = figure_c(st, cam, kid, khd, KID_O, ex, 0.62)
    weather(st, w, h, E, u, 2)
    return {"ksp": ksp, "msp": msp, "cam": cam}


def s1(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s1_draw(st, w, h, s), warm=0.5)
    label_age(im, s, 0.1, 2.3, "AGE 8")
    say_overlay(im, s, 0.25, 2.1, "MOM, I'M HOME!", ex["ksp"], 0, -120, 40)
    narr(im, s, 3.1, 7.2, "I'LL ALWAYS LEAVE", "THE LIGHT ON FOR YOU.", 300, 60)
    return im, ex


def lerp_a(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- 2  AGE 16 (rain): she waits up
S2D = 5.8
S2_P = Path([(-440, WALK_Z), (20, WALK_Z), (20, 52), (-120, 98)])
S2_V = 235.0
S2_STAND = 2.0


def s2_draw(st, w, h, u):
    E = ENVS["rain"]
    k = smooth(prog(u, 0, S2D))
    cam = cam_at((lerp(-50, -90, k), 165, 90), lerp(0.14, 0.02, k), 0.05, lerp(980, 780, k), w, h, 0.57)
    ang = 0.05 * math.sin(u * 1.5) * (1 - smooth(prog(u, S2_STAND, S2_STAND + 0.4)))
    world(st, cam, E, u, 1.0, 0.0, chair_ang=ang)
    # she rises, turns to look for him
    su = u - S2_STAND
    if su < 0:
        mom = seated(u, 0.0, ang)
        mhd = math.pi
    else:
        t = lerp(7.4, 9.9, clamp(su / 1.3))
        mhd = lerp_a(math.pi, 2 * math.pi, smooth(prog(su, 0.9, 1.6)))
        mom = on_ground(P3s(SIT, t, CHAIR_X, CHAIR_Z, mhd), DECK)
    msp, _ = figure_c(st, cam, mom, mhd, mom_out(0.0), "sad" if su < 1.0 else "happy", 1.0)
    # the teen comes in late, hood up, tired
    d_ = clamp(S2_V * u, 0, S2_P.L)
    pos, hd = S2_P.state(d_)
    teen = walk_s(d_, pos[0], pos[1], hd, 0.88)
    teen = on_ground(teen, deck_or_ground(pos[0], pos[1]))
    if d_ >= S2_P.L - 0.5:
        teen = blendp(teen, on_ground(loop_s(IDLE, 0.3, 2.5, u, pos[0], pos[1], math.pi, 0.88), DECK), smooth(clamp((u - S2_P.L / S2_V) / 0.3)))
    tsp, _ = figure_c(st, cam, teen, hd if d_ < S2_P.L - 0.5 else math.pi, TEEN_O, "tired", 0.88)
    weather(st, w, h, E, u, 3)
    return {"msp": msp, "tsp": tsp}


def s2(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s2_draw(st, w, h, s), cool=0.4)
    label_age(im, s, 0.1, 2.2, "AGE 16")
    say_overlay(im, s, 3.0, 4.4, "SORRY I'M LATE...", ex["tsp"], 0, -110, 38)
    say_overlay(im, s, 4.3, 5.7, "ALWAYS.", ex["msp"], 0, -110, 46)
    return im, ex


# ---------------------------------------------------------------- 3  AGE 22 (autumn dusk): he leaves
S3D = 6.0
S3_X_SON, S3_X_MOM = -85.0, 45.0
S3_GO = 3.3
S3_P = Path([(S3_X_SON, WALK_Z), (-760, WALK_Z)])
S3_V = 185.0


def s3_draw(st, w, h, u):
    E = ENVS["autumn"]
    gone = clamp((u - S3_GO) * S3_V, 0, S3_P.L)
    cam = cam_at((lerp(-10, -60, smooth(prog(u, S3_GO, S3D))), 160, 60), lerp(0.1, 0.02, smooth(prog(u, 0, S3D))), 0.05, lerp(900, 800, smooth(prog(u, 0, S3D))), w, h, 0.57)
    world(st, cam, E, u, 1.0, 0.0)
    # mom on the walk, waving her boy off
    mom = loop_s(IDLE, 0.3, 2.5, u, S3_X_MOM, WALK_Z, math.pi)
    if u > 1.3:
        mom = blendp(mom, loop_s(WAVE, 0.4, 1.7, (u - 1.3) * 1.1, S3_X_MOM, WALK_Z, math.pi), smooth(clamp((u - 1.3) / 0.25)))
    msp, _ = figure_c(st, cam, mom, math.pi, mom_out(0.1), "happy" if u < S3_GO else "sad", 1.0)
    # the young man: idle, waves back, then walks off down the road with his case
    if u < 1.5:
        son = loop_s(IDLE, 0.3, 2.5, u, S3_X_SON, WALK_Z, 0.0)
        shd = 0.0
    elif u < S3_GO:
        son = loop_s(WAVE, 0.4, 1.7, (u - 1.5) * 1.1, S3_X_SON, WALK_Z, 0.0)
        shd = 0.0
        son = blendp(loop_s(IDLE, 0.3, 2.5, u, S3_X_SON, WALK_Z, 0.0), son, smooth(clamp((u - 1.5) / 0.2)))
    else:
        pos, shd = S3_P.state(gone)
        shd = lerp_a(0.0, math.pi, smooth(prog(u, S3_GO, S3_GO + 0.5))) if u < S3_GO + 0.5 else shd
        son = walk_s(gone, pos[0], pos[1], shd, 1.0)
        if u < S3_GO + 0.4:
            son = blendp(loop_s(IDLE, 0.3, 2.5, u, S3_X_SON, WALK_Z, shd), son, smooth(clamp((u - S3_GO) / 0.4)))
    ssp, sq = figure_c(st, cam, son, shd, SON_O, "happy" if u < S3_GO else "sad", 1.0)
    cx = son["hip"][0] - 30 * math.cos(shd) + (-34 if u > S3_GO else -40)
    suitcase(st, cam, son["hip"][0] - 40 * (1 if u < S3_GO else 0.2), WALK_Z - 34)
    weather(st, w, h, E, u, 4)
    return {"msp": msp, "ssp": ssp}


def s3(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s3_draw(st, w, h, s), warm=0.6)
    label_age(im, s, 0.1, 2.0, "AGE 22")
    say_overlay(im, s, 1.5, 3.3, "I'LL CALL EVERY DAY!", ex["ssp"], 0, -130, 42)
    return im, ex


def say_overlay(im, s, t0, t1, txt, sp, dx=0, dy=-110, size=40):
    """speech bubble drawn on the finished frame (crisp text, no grade)"""
    if not (t0 <= s < t1):
        return
    k = hq.pop(s, t0, 0.2) * (1 - smooth(prog(s, t1 - 0.2, t1)))
    if k < 0.05:
        return
    x, y = sp["head"][0] + dx, sp["head"][1] + dy
    f = font(BOLD, max(6, int(size * k)))
    tw = f.getlength(txt)
    bw, bh = tw + 44 * k, size * 1.9 * k
    x = clamp(x, bw / 2 + 24, W - bw / 2 - 24)
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    x0, y0 = x - bw / 2, y - bh
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], int(22 * k), fill=(14, 16, 28, 225), outline=(255, 214, 150, 255), width=3)
    tx = clamp(sp["head"][0] + dx, x0 + 40, x0 + bw - 40)
    d.polygon([(tx - 14 * k, y0 + bh - 2), (tx + 14 * k, y0 + bh - 2), (tx - 3 * k, y0 + bh + 22 * k)], fill=(14, 16, 28, 225))
    d.text((x0 + 22 * k, y0 + 9 * k), txt, font=f, fill=CREAM + (255,))
    im.alpha_composite(g)


# ---------------------------------------------------------------- 4  the years pass on the porch
YR = [("1 YEAR LATER", "winter", 0.3, 14), ("3 YEARS LATER", "bloom", 0.55, 202), ("6 YEARS LATER", "rain", 0.8, 640), ("10 YEARS LATER", "winter", 1.0, 1095)]
YD = 1.9
S4D = YD * len(YR)


def s4_draw(st, w, h, u):
    i = min(len(YR) - 1, int(u // YD))
    lab, env, age, _ = YR[i]
    E = ENVS[env]
    kk = smooth(prog(u, 0, S4D))
    cam = cam_at((-150, 150, 130), 0.14, 0.05, lerp(820, 660, kk), w, h, 0.57)
    ang = 0.06 * math.sin(u * 1.5)
    world(st, cam, E, u, 1.0, 0.0, win_on=1.0, chair_ang=ang)
    mom = seated(u, age, ang)
    figure_c(st, cam, mom, math.pi, mom_out(age), "sad", 1.0)
    blanket(st, cam, mom, math.pi, E)
    phone_glow(st, cam, mom, math.pi, 0.6 + 0.4 * math.sin(u * 5) ** 2)
    weather(st, w, h, E, u + i * 3, 5 + i)
    return {"i": i}


def s4(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s4_draw(st, w, h, s), cool=0.35)
    i = ex["i"]
    lu = s - i * YD
    a = smooth(prog(lu, 0.1, 0.4)) * (1 - smooth(prog(lu, YD - 0.25, YD)))
    def lab(d):
        f = font(BOLD, 62)
        PW.spaced(d, W / 2 + 3, 204, YR[i][0], f, (0, 0, 0, 160), 8)
        PW.spaced(d, W / 2, 200, YR[i][0], f, GOLD + (255,), 8)
    C.faded(im, a, lab)
    val = f"{YR[i][3]:,}"
    pop = max(0.0, 1 - (lu - 0.25) / 0.2) if lu > 0.25 else 0.0
    C.counter(im, W / 2, 300, "MISSED CALLS", val, smooth(prog(s, 0.1, 0.5)), (255, 120, 110), pop)
    if lu < 0.2 and i > 0:
        C.overlay(im, (0, 0, 0, int(255 * (1 - lu / 0.2))))
    if lu > YD - 0.2 and i < len(YR) - 1:
        C.overlay(im, (0, 0, 0, int(255 * (lu - (YD - 0.2)) / 0.2)))
    return im, ex


# ---------------------------------------------------------------- 5  his apartment, same night
S5D = 5.0
CITY = None


def office(st, cam, s):
    sky(st, (10, 12, 26), (22, 26, 50), stars=False)
    d = ImageDraw.Draw(st)
    wall, floor = (46, 52, 82), (34, 32, 44)
    poly3(d, cam, [(-900, 0, -700), (900, 0, -700), (900, 0, 330), (-900, 0, 330)], floor + (255,))
    poly3(d, cam, [(-900, 0, 330), (900, 0, 330), (900, 800, 330), (-900, 800, 330)], wall + (255,))
    # the window: the city at night, rain on the glass
    wx0, wx1, wy0, wy1 = -330, 420, 150, 560
    poly3(d, cam, [(wx0, wy0, 328), (wx1, wy0, 328), (wx1, wy1, 328), (wx0, wy1, 328)], (14, 18, 40, 255))
    rng = np.random.default_rng(9)
    x = wx0
    while x < wx1 - 20:
        bw = rng.uniform(40, 90)
        bh = rng.uniform(80, 300)
        poly3(d, cam, [(x, wy0, 327), (min(wx1, x + bw), wy0, 327), (min(wx1, x + bw), wy0 + bh, 327), (x, wy0 + bh, 327)], (22, 28, 56, 255))
        for _ in range(int(bh * bw / 900)):
            c = cam.pt((x + rng.uniform(4, bw - 4), wy0 + rng.uniform(8, bh - 8), 326))
            if rng.uniform() < 0.7:
                r = 3.2 * cam.scale_at((x, wy0, 326))
                ell(d, c[0], c[1], r, r, [(255, 214, 140), (150, 200, 255), (255, 240, 200)][int(rng.uniform(0, 3))] + (int(rng.uniform(140, 255)),))
        x += bw + rng.uniform(6, 30)
    for xx in (wx0, (wx0 + wx1) / 2, wx1):
        seg3(d, cam, np.array([xx, wy0, 325]), np.array([xx, wy1, 325]), (210, 214, 230, 255), 8)
    for yy in (wy0, wy1):
        seg3(d, cam, np.array([wx0, yy, 325]), np.array([wx1, yy, 325]), (210, 214, 230, 255), 8)
    r2 = np.random.default_rng(int(s * 20))
    for _ in range(40):
        c0 = cam.pt((r2.uniform(wx0, wx1), r2.uniform(wy0, wy1), 324))
        line(d, [(c0[0], c0[1]), (c0[0] + 3, c0[1] + 30)], (170, 190, 230, 120), 2)
    # moving boxes, the standing desk, laptop, photo of the house, phone
    box(d, cam, -330, -200, 0, 80, 120, 260, (150, 118, 86))
    box(d, cam, -320, -230, 80, 140, 140, 240, (136, 106, 78))
    box(d, cam, 40, 470, 112, 124, -60, 80, (96, 70, 56))
    for lx in (60, 450):
        box(d, cam, lx, lx + 14, 0, 112, -52, -40, (60, 60, 70))
        box(d, cam, lx, lx + 14, 0, 112, 60, 72, (60, 60, 70))
    box(d, cam, 190, 300, 124, 130, -30, 40, (60, 64, 80))
    q = [(200, 130, 38), (290, 130, 38), (296, 216, 52), (194, 216, 52)]
    poly3(d, cam, q, (190, 220, 255, 255))
    box(d, cam, 408, 446, 124, 168, 20, 26, (232, 214, 168))
    poly3(d, cam, [(412, 130, 19), (442, 130, 19), (442, 162, 19), (412, 162, 19)], (255, 214, 150, 255))
    poly3(d, cam, [(420, 138, 18), (434, 138, 18), (427, 154, 18)], (150, 70, 60, 255))
    box(d, cam, 120, 150, 124, 128, 10, 60, (30, 30, 36))
    lit(st, cam, (245, 190, 20), 340, (140, 190, 255), 0.45)
    gpool(st, cam, 220, 0, 0, 700, (130, 170, 240), 0.2)


S5_RING = (0.35, 2.1)
S5_MSG = 3.1


def s5_draw(st, w, h, u):
    cam = cam_at((170, 170, 20), -0.32, 0.04, lerp(880, 760, smooth(prog(u, 0, S5D))), w, h, 0.57)
    office(st, cam, u)
    ph = (30, 30, 36)
    ringing = S5_RING[0] <= u < S5_RING[1]
    # the phone on the desk lights up + buzzes
    lit(st, cam, (135, 128, 35), 90, (140, 255, 170) if ringing else (255, 120, 110), 0.5 if u >= S5_RING[0] else 0.0)
    if u < S5_MSG:
        son = loop_s(TYPE, 1.5, 7.0, u * 1.7, 0, 10, 0.0)
        ex = "tired"
    else:
        v = u - S5_MSG
        son = blendp(loop_s(TYPE, 1.5, 7.0, u * 1.7, 0, 10, 0.0), loop_s(SADC, 1.0, 3.5, v, 0, 10, 0.0), smooth(clamp(v / 0.5)))
        ex = "sad"
    ssp, _ = figure_c(st, cam, son, 0.0, SON_O, ex, 1.0)
    lit(st, cam, son["head"], 150, (150, 190, 255), 0.18)
    return {"ssp": ssp, "cam": cam}


def ui_card(im, y, title, sub, accent, a=1.0, shake=0.0, buttons=False):
    def fn(d):
        x0, x1 = 90 + shake, W - 90 + shake
        d.rounded_rectangle((x0, y, x1, y + 168), 40, fill=(250, 250, 252, 255))
        d.ellipse((x0 + 26, y + 36, x0 + 122, y + 132), fill=accent + (255,))
        PW.spaced(d, x0 + 74, y + 56, "M", font(BOLD, 52), (255, 255, 255, 255), 0)
        d.text((x0 + 148, y + 34), title, font=font(BOLD, 40), fill=(20, 22, 30, 255))
        d.text((x0 + 148, y + 90), sub, font=font(SEMI, 32), fill=(90, 94, 110, 255))
        if buttons:
            d.ellipse((x1 - 150, y + 44, x1 - 90, y + 104), fill=(235, 70, 60, 255))
            d.ellipse((x1 - 76, y + 44, x1 - 16, y + 104), fill=(60, 200, 110, 255))
    C.faded(im, a, fn)


def s5(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s5_draw(st, w, h, s), cool=0.4)
    a = smooth(prog(s, S5_RING[0], S5_RING[0] + 0.25)) * (1 - smooth(prog(s, S5_RING[1] - 0.25, S5_RING[1]))) if s < S5_RING[1] else 0
    sh = 6 * math.sin(s * 40) if s < S5_RING[1] else 0
    ui_card(im, 360 + 40 * (1 - smooth(prog(s, S5_RING[0], S5_RING[0] + 0.3))), "Mom", "Incoming call...", (86, 150, 160), a, sh, True)
    if S5_RING[1] <= s < S5_MSG - 0.2:
        ui_card(im, 400, "Missed call", "Mom", (235, 90, 80), smooth(prog(s, S5_RING[1], S5_RING[1] + 0.2)) * (1 - smooth(prog(s, S5_MSG - 0.5, S5_MSG - 0.2))))
    narr(im, s, S5_RING[1] + 0.1, S5_MSG - 0.1, "LATER...", None, 1250, 72)
    if s >= S5_MSG:
        ui_card(im, 360, "Mom", "The light is still on.", (86, 150, 160), smooth(prog(s, S5_MSG, S5_MSG + 0.3)))
        def sub2(d):
            d.text((90 + 148, 360 + 126), "Just in case.", font=font(SEMI, 28), fill=(120, 124, 140, 255))
        C.faded(im, smooth(prog(s, S5_MSG + 0.3, S5_MSG + 0.6)), sub2)
    C.counter(im, W / 2, 1560, "MISSED CALLS", "1,095", smooth(prog(s, 0.0, 0.4)), (255, 120, 110))
    return im, ex


# ---------------------------------------------------------------- 6  that same night: the light is off
S6D = 5.8
S6_P = Path([(-700, WALK_Z), (20, WALK_Z), (20, 52), (-120, 98)])
S6_V = 500.0
S6_STOP_D, S6_GO = 380.0, 2.7
S6_T0 = S6_STOP_D / S6_V                    # he reaches the stopping point
S6_T1 = S6_GO + (S6_P.L - S6_STOP_D) / S6_V


def s6_dist(u):
    if u < S6_T0:
        return S6_V * u
    if u < S6_GO:
        return S6_STOP_D
    return min(S6_P.L, S6_STOP_D + S6_V * (u - S6_GO))


def s6_draw(st, w, h, u):
    E = ENVS["winter"]
    k = smooth(prog(u, 0, S6D))
    cam = cam_at((lerp(-150, -70, k), 170, 100), lerp(0.12, 0.02, k), 0.05, lerp(1180, 760, k), w, h, 0.57)
    ang = 0.025 * math.sin(u * 1.1)
    world(st, cam, E, u, 0.0, 0.0, win_on=0.0, chair_ang=ang)
    mom = seated(u * 0.4, 1.0, ang)
    figure_c(st, cam, mom, math.pi, mom_out(1.0), "closed", 1.0)
    blanket(st, cam, mom, math.pi, E)
    d_ = s6_dist(u)
    pos, hd = S6_P.state(d_)
    moving = (u < S6_T0) or (u >= S6_GO)
    if moving:
        son = on_ground(run_s(d_, pos[0], pos[1], hd), deck_or_ground(pos[0], pos[1]))
        if u < S6_T0 and False:
            pass
        ex = "determined" if u < S6_T0 else "shocked"
        if u >= S6_T1:
            son = blendp(son, on_ground(loop_s(IDLE, 0.3, 2.5, u, -120, 98, math.pi), DECK), smooth(clamp((u - S6_T1) / 0.3)))
            hd = math.pi
    else:
        v = u - S6_T0
        son = on_ground(blendp(run_s(S6_STOP_D, pos[0], pos[1], 0.0), loop_s(IDLE, 0.3, 2.5, v + 0.2, pos[0], pos[1], 0.0), smooth(clamp(v / 0.3))), 0.0)
        hd, ex = 0.0, "shocked"
    ssp, _ = figure_c(st, cam, son, hd, SON_W, ex, 1.0)
    weather(st, w, h, E, u, 7)
    return {"ssp": ssp}


def s6(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s6_draw(st, w, h, s), cool=0.5)
    narr(im, s, 0.1, 1.6, "THAT SAME NIGHT", None, 220, 62)
    narr(im, s, 1.4, S6_GO + 0.2, "THE LIGHT IS OFF...", None, 330, 66)
    say_overlay(im, s, S6_GO - 0.1, S6_GO + 1.0, "MOM?!", ex["ssp"], 0, -110, 56)
    return im, ex


# ---------------------------------------------------------------- 7  he kneels at her chair; the light comes back
S7D = 9.2
S7_ON = 5.7
_ca, _cb = TA.clip(SIT_A), TA.clip(KNEEL_B)
_A0 = _ca.J["hip"][int(_ca.frame(0.5))]
_B1 = _cb.J["hip"][int(_cb.frame(2.0))]
_ax = np.array([_B1[0] - _A0[0], _B1[2] - _A0[2]])
PAIR_AX = _ax / np.linalg.norm(_ax)
PAIR_REF = np.array([_A0[0], min(_cb.ground, _ca.J["fl"][:, 1].min(), _ca.J["fr"][:, 1].min()), _A0[2]])


def pose_pair(name, t, hip_at, heading):
    """a two-person capture: keeps the real hip offset between the two so they stay where they were to each other"""
    c = TA.clip(name)
    f = c.frame(t)
    i = int(f)
    a = f - i
    J = {kk: c.J[kk][i] * (1 - a) + c.J[kk][i + 1] * a for kk in c.J}
    ax0, ax1 = PAIR_AX

    def loc(v):
        return np.array([v[0] * ax0 + v[2] * ax1, v[1], -v[0] * ax1 + v[2] * ax0])

    def dd(a_, b_):
        v = loc(J[b_] - J[a_])
        n = np.linalg.norm(v)
        return v / n if n > 1e-6 else np.array([0.0, 1.0, 0.0])
    kk = c.px * S
    rel = loc(J["hip"] - PAIR_REF) * kk
    hip = np.array([rel[0], (J["hip"][1] - PAIR_REF[1]) * kk, rel[2]])
    P = {"hip": hip}
    P["neck"] = hip + dd("hip", "neck") * SEG["neck"] * S
    P["head"] = P["neck"] + dd("neck", "headtop") * SEG["head"] * S
    for s_ in "lr":
        P["e" + s_] = P["neck"] + dd("sh" + s_, "e" + s_) * SEG["el"] * S
        P["h" + s_] = P["e" + s_] + dd("e" + s_, "h" + s_) * SEG["hl"] * S
        P["k" + s_] = hip + dd("hip" + s_, "k" + s_) * SEG["kl"] * S
        P["f" + s_] = P["k" + s_] + dd("k" + s_, "f" + s_) * SEG["fl"] * S
    raw_low = (min(J["fl"][1], J["fr"][1]) - PAIR_REF[1]) * kk
    dy = raw_low - min(P["fl"][1], P["fr"][1])
    ch, sh = math.cos(heading), math.sin(heading)
    out = {}
    for key, v in P.items():
        fwd, up, lat = v[0], v[1] + dy, v[2]
        out[key] = np.array([hip_at[0] + fwd * ch - lat * sh, up, hip_at[1] + fwd * sh + lat * ch])
    return out


PAIR_HD = math.pi
PAIR_DX = 0.0


def pair(t):
    a = pose_pair(SIT_A, t, (CHAIR_X, CHAIR_Z), PAIR_HD)
    b = pose_pair(KNEEL_B, t, (CHAIR_X, CHAIR_Z), PAIR_HD)
    lift = DECK - min(a["fl"][1], a["fr"][1])               # her feet on the deck; he keeps his place relative to her
    return shift3(a, 0, lift, 0), shift3(b, PAIR_DX, lift, 0)


def s7_draw(st, w, h, u):
    E = ENVS["winter"]
    L = 0.0
    if u > S7_ON:
        L = smooth(prog(u, S7_ON, S7_ON + 0.45))
        if u < S7_ON + 0.5:
            L *= 0.7 + 0.3 * (int(u * 30) % 2)
    k = smooth(prog(u, 6.3, 9.0))
    tgt = (lerp(CHAIR_X + 40, -30, k), lerp(120, 270, k), lerp(CHAIR_Z, 110, k))
    cam = cam_at(tgt, lerp(0.1, 0.03, k), lerp(0.04, 0.07, k), lerp(560, 1650, k) if u > 6.3 else lerp(620, 560, smooth(prog(u, 0, 6.3))), w, h, lerp(0.55, 0.52, k))
    world(st, cam, E, u, L, 0.0, win_on=L, chair=False)
    pt = clamp(0.25 + u * 0.78, 0.0, 6.4)
    A, B = pair(pt)
    rocker(st, cam, E, 0.0)
    ex_a = "closed" if u < 2.1 else ("cry" if u < S7_ON else "happy")
    ex_b = "cry" if u < S7_ON else "happy"
    asp, _ = figure_c(st, cam, A, PAIR_HD, mom_out(1.0), ex_a, 1.0, floor_y=DECK)
    blanket(st, cam, A, PAIR_HD, E)
    bsp, _ = figure_c(st, cam, B, PAIR_HD - math.pi, SON_W, ex_b, 1.0, floor_y=DECK)     # he faces her (she is on his right)
    weather(st, w, h, E, u, 9)
    return {"asp": asp, "bsp": bsp, "L": L}


def s7(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s7_draw(st, w, h, s), cool=0.5 * (1 - ex_L(s)), warm=0.5 * ex_L(s))
    say_overlay(im, s, 2.2, 3.9, "YOU CAME HOME.", ex["asp"], 0, -120, 42)
    say_overlay(im, s, 3.9, S7_ON + 0.2, "NOW IT'S MY TURN, MOM.", ex["bsp"], -40, -130, 38)
    narr(im, s, 6.6, S7D, "CALL THEM.", "WHILE THE LIGHT IS STILL ON.", 230, 84, 46)
    if s > S7D - 0.55:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S7D - 0.55, S7D)))))
    return im, ex


def ex_L(s):
    return smooth(prog(s, S7_ON, S7_ON + 0.6))


# ================================================================ timeline, sound, render
SCENES = [(s1, S1D), (s2, S2D), (s3, S3D), (s4, S4D), (s5, S5D), (s6, S6D), (s7, S7D)]
SEG_T = []
_t = 0.0
for _f, _d in SCENES:
    SEG_T.append(_t)
    _t += _d
VDUR_S = _t                      # story time
VDUR = VDUR_S / SPEED            # video time
NF = int(round(VDUR * FPS))


def frame(t):
    t = t * SPEED
    for i, ((f, dur), t0) in enumerate(zip(SCENES, SEG_T)):
        if t < t0 + dur or i == len(SCENES) - 1:
            u = t - t0
            im, _ = f(u)
            if u < 0.25 and i > 0:                  # every scene fades up from black (not a hard cut)
                C.overlay(im, (0, 0, 0, int(255 * (1 - u / 0.25))))
            if i < len(SCENES) - 1 and u > dur - 0.12:
                C.overlay(im, (0, 0, 0, int(255 * (u - (dur - 0.12)) / 0.12)))
            return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


MUS_A = ("Touching Moments Four - Melody.mp3", 4.0)
MUS_B = ("Reunited.mp3", 26.0)


def audio():
    """effects placed in story time and mapped to video time (V); the music plays at its own speed"""
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def V(x):
        return x / SPEED

    def burst(at, dur, lo, hi, g, seed):
        dur = dur / SPEED
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), V(at), g, 0.0)

    def bed(a, b, g, lo, hi, seed=1):
        L = (b - a) / SPEED
        w = noise(L, seed, lo=lo, hi=hi)[:int(L * SR)]
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.4 * SR), 0, 1)
        mix_in(out, w, V(a), g, 0.0)

    def tn(f, d_, at, g):
        mix_in(out, tone(f, d_, (1, 0.5, 0.3), a=0.004, d=d_ * 0.8), V(at), g, 0.0)
    T = SEG_T
    # music: a soft piano theme, then it opens up when the light comes back
    on = V(T[6] + S7_ON)
    put(out, track(MUS_A[0], MUS_A[1], on + 1.2) * 1.9, 0.0, 0.8, fin=0.6, fout=1.0)
    put(out, track(MUS_B[0], MUS_B[1], VDUR - on + 1.0), on - 0.3, 0.9, fin=0.6, fout=1.6)
    # ambience per scene
    bed(T[0], T[1], 0.07, 4000, 9000, 1)                          # spring night: crickets/air
    bed(T[1], T[2], 0.3, 1500, 9000, 2)                           # rain
    bed(T[2], T[3], 0.12, 150, 900, 3)                            # autumn wind
    bed(T[3], T[4], 0.2, 200, 3000, 4)                            # years: wind + rain
    bed(T[4], T[5], 0.16, 1500, 8000, 5)                          # rain on the glass
    bed(T[5], T[6], 0.2, 100, 700, 6)                             # winter wind, hollow
    bed(T[6], T[6] + S7_ON, 0.14, 100, 700, 7)
    # scene 1: footsteps of the run, the hug
    for k in range(6):
        burst(T[0] + 0.5 + 0.22 * k, 0.1, 80, 900, 0.5, 20 + k)
    burst(T[0] + S1_ARR, 0.2, 60, 700, 0.7, 31)
    # scene 2/3: footsteps, the chair creak, the goodbye
    for k in range(8):
        burst(T[1] + 1.0 + 0.4 * k, 0.12, 70, 800, 0.35, 40 + k)
    for k in range(10):
        burst(T[2] + S3_GO + 0.45 * k, 0.12, 70, 800, 0.35, 60 + k)
    for t0 in np.arange(0.0, S4D, 1.3):
        mix_in(out, tone(260 + 20 * (t0 % 3), 0.35 / SPEED, (1, 0.3), a=0.05, d=0.3) * 0.08, V(T[3] + t0), 0.5, 0.0)    # the rocking chair
    # scene 5: the phone buzzes, the message ping
    for k in range(4):
        mix_in(out, tone(180, 0.18, (1, 0.6), a=0.002, d=0.12) * 0.7, V(T[4] + S5_RING[0] + 0.28 * k), 0.5, 0.0)
    tn(880, 0.5, T[4] + S5_MSG, 0.3)
    tn(1320, 0.7, T[4] + S5_MSG + 0.12, 0.25)
    # scene 6: his run; the gasp; scene 7: the switch + the warm chord when the light returns
    for k in range(5):
        burst(T[5] + 0.1 + 0.15 * k, 0.1, 70, 900, 0.5, 80 + k)
    for k in range(7):
        burst(T[5] + S6_GO + 0.14 * k, 0.1, 70, 900, 0.5, 90 + k)
    burst(T[5] + S6_GO - 0.1, 0.4, 600, 3000, 0.3, 99)
    burst(T[6] + S7_ON - 0.05, 0.05, 1500, 7000, 0.9, 101)      # the click
    for f_, dt in ((392, 0.0), (494, 0.05), (587, 0.1), (784, 0.2)):
        tn(f_, 2.2, T[6] + S7_ON + dt, 0.2)
    burst(T[6] + 2.1, 0.5, 500, 2500, 0.3, 102)                  # her breath, waking
    for t0 in T[1:]:
        w2 = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w2, V(t0) - 0.2, 0.1, 0.0)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(x * (VDUR - 0.1) / 27, 1) for x in range(28)]
        cols = 7
        cw, ch = 270, 480
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s, scenes at", [round(x / SPEED, 1) for x in SEG_T])
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-b:v", "9000k",
                          "-maxrate", "12000k", "-bufsize", "16000k", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print('Credit: Music: "Touching Moments Four - Melody", "Reunited" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
