#!/usr/bin/env python3
"""Look test: the obstacle-race arena (background only). Night, 3D: a course over water - start deck, a gap, the
balance beam, hurdles, the wall, the finish arch - floodlight towers, fog, the crowd, reflections.
    python3 stick/obstacle_bg.py -> stick/obstacle/bg.png"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import font, lerp  # noqa
from orbit3d import Cam, PCam  # noqa

GOLD = (246, 200, 90)
LANES = 4
ZW = 340           # course half width


def shade(c, k):
    return tuple(int(max(0, min(255, v * k))) for v in c[:3]) + ((c[3],) if len(c) > 3 else (255,))


def cuboid(d, cam, x0, x1, y0, y1, z0, z1, col, edge=None):
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    faces = [([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 1.15),     # top
             ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 0.8),      # front
             ([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], 0.6)]      # side
    # visible side faces: the ones facing the camera
    C = cam.C
    if C[0] < x0:
        faces[2] = ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], 0.6)
    elif C[0] < x1:
        faces.pop(2)
    if C[2] > z1:
        faces[1] = ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0.8)
    for pts, k in faces:
        poly(d, [P(*p) for p in pts], shade(col, k))
    if edge:
        line(d, [P(x0, y1, z0), P(x1, y1, z0)], edge, 3)


def render(cam, t=0.0):
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    # sky
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    k = np.linspace(0, 1, a.shape[0])[:, None, None]
    a[:] = np.array([4, 6, 16]) * (1 - k) + np.array([22, 30, 58]) * k
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(2)
    for _ in range(120):
        ell(d, rng.uniform(0, W), rng.uniform(0, 620), 1.4, 1.4, (210, 220, 255, int(rng.uniform(60, 200))))
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    # crowd stands far behind (tiers of heads)
    for tier in range(9):
        z = 1500 + tier * 70
        y = 30 + tier * 55
        pts = [P(-1400, y, z), P(3600, y, z), P(3600, y + 55, z + 70), P(-1400, y + 55, z + 70)]
        poly(d, pts, (30 + tier * 3, 34 + tier * 3, 52 + tier * 3, 255))
        for x in range(-1400, 3600, 34):
            hx, hy = P(x + (tier % 2) * 17, y + 62, z + 30)
            r_ = 7 * cam.scale_at((x, y + 62, z))
            c_ = [(170, 60, 60), (60, 90, 170), (200, 170, 80), (80, 140, 90), (150, 150, 165), (110, 80, 140)][int(rng.uniform(0, 6))]
            c_ = tuple(int(v * rng.uniform(0.45, 0.8)) for v in c_)
            ell(d, hx, hy + r_ * 1.6, r_ * 1.3, r_ * 1.2, c_ + (255,))
            ell(d, hx, hy, r_, r_ * 1.08, (int(rng.uniform(120, 190)),) * 3 + (255,))
            if rng.uniform() < 0.035:
                ell(d, hx, hy - 3, 2.5, 2.5, (255, 250, 230, 255))
    # floodlight towers + volumetric beams
    beams = Image.new("RGBA", st.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams)
    for x in (-300, 900, 2100, 3300):
        base, top = P(x, -40, 1300), P(x, 1250, 1300)
        line(d, [base, top], (38, 40, 52, 255), 10)
        for j in range(3):
            for i in range(4):
                lx, ly = P(x - 90 + i * 60, 1250 + j * 50, 1300)
                rrect(d, (lx - 18, ly - 14, lx + 18, ly + 14), 4, (230, 238, 255, 255))
        lx, ly = P(x, 1300, 1300)
        g0, g1 = P(x - 500, -40, -200), P(x + 500, -40, -200)
        bd.polygon([((lx - 60) * K, ly * K), ((lx + 60) * K, ly * K), (g1[0] * K, g1[1] * K), (g0[0] * K, g0[1] * K)], (200, 215, 255, 34))
        bd.ellipse(((lx - 160) * K, (ly - 120) * K, (lx + 160) * K, (ly + 120) * K), (210, 225, 255, 90))
    st.alpha_composite(beams.filter(ImageFilter.GaussianBlur(26 * K)))
    d = ImageDraw.Draw(st)
    # the water (dark, glossy, light streaks)
    poly(d, [P(-3000, -40, -2600), P(5200, -40, -2600), P(5200, -40, 1450), P(-3000, -40, 1450)], (10, 26, 46, 255))
    refl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(refl)
    for x in (-300, 900, 2100, 3300):     # the lamps reflected in the water (mirror below the surface)
        mx, my = P(x, -40 - 1340, 1300)
        sx, sy = P(x, -40, 1300)
        rd.line([(mx * K, sy * K), (mx * K, min(H, my) * K)], fill=(200, 215, 255, 60), width=int(46 * K))
    for j in range(260):
        x, z = rng.uniform(-1400, 3600), rng.uniform(-900, 1400)
        a_ = P(x, -40, z)
        rd.line([(a_[0] * K, a_[1] * K), ((a_[0] + rng.uniform(20, 60) * cam.scale_at((x, -40, z))) * K, a_[1] * K)], fill=(120, 170, 230, int(rng.uniform(30, 90))), width=int(2 * K))
    for x in (-300, 900, 2100, 3300):     # shimmering dashes under each lamp
        mx, my = P(x, -40 - 1340, 1300)
        sx, sy = P(x, -40, 1300)
        for j in range(60):
            yy = sy + (min(H, my) - sy) * j / 60
            w_ = rng.uniform(10, 60)
            rd.line([((mx - w_) * K, yy * K), ((mx + w_) * K, yy * K)], fill=(230, 236, 255, int(rng.uniform(40, 140))), width=int(3 * K))
    for j in range(140):                  # ripples
        x, z = rng.uniform(-600, 3200), rng.uniform(-900, -360)
        a_ = P(x, -40, z)
        L = rng.uniform(40, 120) * cam.scale_at((x, -40, z))
        rd.line([((a_[0] - L) * K, a_[1] * K), ((a_[0] + L) * K, a_[1] * K)], fill=(90, 140, 210, int(rng.uniform(40, 110))), width=int(3 * K))
    st.alpha_composite(refl.filter(ImageFilter.GaussianBlur(2 * K)))
    d = ImageDraw.Draw(st)
    for zz in (-ZW - 70, ZW + 70):        # lane floats along the course
        for x in range(-500, 3500, 40):
            fx, fy = P(x, -36, zz)
            r_ = 9 * cam.scale_at((x, -36, zz))
            ell(d, fx, fy, r_, r_ * 0.7, ((230, 60, 60) if (x // 40) % 4 < 2 else (240, 240, 245)) + (255,))
    # the course: (x0, x1, kind)
    WOOD, METAL, PAD = (150, 104, 62), (120, 126, 140), (210, 60, 60)
    items = []
    items.append(("deck", -500, 600))
    items.append(("deck", 820, 1180))
    items.append(("beam", 1180, 1800))
    items.append(("deck", 1800, 2600))
    items.append(("deck", 2900, 3500))
    for kind, x0, x1 in items:
        if kind == "deck":
            cuboid(d, cam, x0, x1, -40, 0, -ZW, ZW, WOOD)
            for xx in range(int(x0) + 60, int(x1), 60):
                line(d, [P(xx, 0, -ZW), P(xx, 0, ZW)], (120, 80, 46, 200), 2)
            line(d, [P(x0, 0, -ZW), P(x1, 0, -ZW)], (230, 190, 140, 255), 3)
            for li in range(1, LANES):
                z = -ZW + li * 2 * ZW / LANES
                line(d, [P(x0, 0, z), P(x1, 0, z)], (240, 236, 220, 160), 3)
        else:
            for li in range(LANES):
                zc = -ZW + (li + 0.5) * 2 * ZW / LANES
                cuboid(d, cam, x0, x1, -6, 6, zc - 9, zc + 9, METAL, edge=(200, 206, 220, 255))
                for x in range(int(x0) + 100, int(x1), 200):
                    cuboid(d, cam, x - 5, x + 5, -40, -6, zc - 5, zc + 5, (70, 74, 86))
    # hurdles on the third deck
    for x in (1980, 2240):
        for li in range(LANES):
            zc = -ZW + (li + 0.5) * 2 * ZW / LANES
            for zz in (zc - 60, zc + 60):
                line(d, [P(x, 0, zz), P(x, 95, zz)], (220, 220, 230, 255), 5)
            for j in range(6):
                za, zb = zc - 60 + j * 20, zc - 40 + j * 20
                line(d, [P(x, 95, za), P(x, 95, zb)], ((235, 235, 240) if j % 2 else PAD) + (255,), 9)
    # the wall at the end of the third deck
    cuboid(d, cam, 2480, 2560, 0, 330, -ZW, ZW, (70, 64, 70), edge=(150, 146, 150, 255))
    for li in range(LANES):
        zc = -ZW + (li + 0.5) * 2 * ZW / LANES
        line(d, [P(2482, 330, zc), P(2482, 0, zc)], (200, 150, 80, 255), 4)   # the climbing rope on the wall face
    # the finish arch + flags
    for zz in (-ZW - 20, ZW + 20):
        cuboid(d, cam, 3180, 3220, 0, 420, zz - 20, zz + 20, (30, 30, 36))
    cuboid(d, cam, 3180, 3220, 420, 480, -ZW - 40, ZW + 40, (24, 24, 30))
    fx, fy = P(3200, 450, 0)
    PW.spaced(d, fx * K, (fy - 22) * K, "FINISH", font("InterDisplay-Bold.otf", int(34 * K)), GOLD + (255,), 6 * K)
    for j in range(8):
        za, zb = -ZW + j * 2 * ZW / 8, -ZW + (j + 1) * 2 * ZW / 8
        poly(d, [P(3200, 1, za), P(3230, 1, za), P(3230, 1, zb), P(3200, 1, zb)], ((245, 245, 245) if j % 2 else (20, 20, 24)) + (255,))
    for x in (-400, 700, 1900, 3000):
        bx, by = P(x, 0, -ZW - 30)
        tx, ty = P(x, 260, -ZW - 30)
        sz = cam.scale_at((x, 260, -ZW - 30))
        line(d, [(bx, by), (tx, ty)], (200, 200, 210, 255), 3)
        poly(d, [(tx, ty), (tx + 46 * sz, ty + 12 * sz), (tx, ty + 26 * sz)], GOLD + (255,))
    # fog + vignette
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    hy = cam.pt((1500, -40, 1200))[1]
    fog = np.exp(-((yy - hy) / 160) ** 2)[..., None]
    a = a * (1 - 0.35 * fog) + np.array([90, 104, 140]) * 0.35 * fog
    vig = (0.45 + 0.65 * np.exp(-(((xx - 540) / 760) ** 2 + ((yy - 1000) / 1150) ** 2)))[..., None]
    a = a * vig
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    return im


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    a = render(PCam((1500, 60, 0), 1.15, 0.16, 2600, 1500, W, H, 0.56))     # from behind the start, down the course
    b = render(PCam((1500, 80, 0), 0.0, 0.10, 1300, 1500, W, H, 0.56))     # the side tracking shot
    sheet = Image.new("RGB", (1080, 960))
    sheet.paste(a.convert("RGB").resize((540, 960), Image.LANCZOS), (0, 0))
    sheet.paste(b.convert("RGB").resize((540, 960), Image.LANCZOS), (540, 0))
    p = os.path.join(here, "obstacle", "bg.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
