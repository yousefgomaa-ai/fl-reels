#!/usr/bin/env python3
"""The sea for "Who Reaches The Lighthouse?": night, a 3D water plane (y = 0), the start pier, lane floats, the rock
island with 3 steps and the (dark until reached) lighthouse, the moon and its road on the water.
    python3 stick/lighthouse_bg.py -> stick/lighthouse/bg.png"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import font, lerp, smooth, clamp  # noqa
from orbit3d import PCam  # noqa
from obstacle_bg import cuboid, shade  # noqa

GOLD = (246, 200, 90)
ZW = 360                 # course half width (4 lanes)
LANES = 4
PIER = (-700, 0)         # the start pier (x range), deck top at PIER_Y
PIER_Y = 70
FIN = 2000               # the island's first step (100 m = 2000 units)
STEP = (27, 40)          # each step: rise, run
TOP_Y = 3 * STEP[0]
LH = (FIN + 330, 0.0)    # lighthouse (x, z)
LH_H = 980
MOON_DIR = np.array([1.0, 0.0, 0.35])


def horizon_y(cam):
    d = np.array([cam.fw[0], 0.0, cam.fw[2]])
    d /= np.linalg.norm(d)
    return cam.H * cam.cy - cam.f * float(np.dot(d, cam.u)) / float(np.dot(d, cam.fw))


def far_pt(cam, dirv, elev):
    """screen point of a direction at infinity (dirv horizontal, elev radians up)"""
    v = np.array([dirv[0], 0, dirv[2]]) / np.linalg.norm([dirv[0], dirv[2]])
    v = v * math.cos(elev) + np.array([0, math.sin(elev), 0])
    zc = float(np.dot(v, cam.fw))
    if zc <= 0.05:
        return None
    return (cam.W / 2 - cam.f * float(np.dot(v, cam.r)) / zc, cam.H * cam.cy - cam.f * float(np.dot(v, cam.u)) / zc)


def vis(cam, v, near=60):
    return cam.depth(v) > near


def render(cam, t=0.0, lit=0.0, extra=None, under=None):
    """lit: 0 = the lighthouse is dark, 1 = its lamp is on (gold light everywhere).
    under(st): drawn after the water, before the pier/island (swimmers far away). extra(st): on top."""
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    hy = horizon_y(cam)
    # sky + water gradients
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    yy = np.arange(a.shape[0])[:, None] * 4.0
    ks = np.clip(yy / max(1, hy), 0, 1)[..., None]
    sky = np.array([5, 7, 20]) * (1 - ks) + np.array([28, 36, 70]) * ks
    kw = np.clip((yy - hy) / 900, 0, 1)[..., None]
    sea = np.array([16, 30, 54]) * (1 - kw) + np.array([6, 14, 28]) * kw
    a[:] = np.where(yy[..., None] < hy, sky, sea)
    if lit > 0:
        a = a * (1 + 0.35 * lit) + np.array([30, 22, 6]) * lit
    st.alpha_composite(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for _ in range(160):     # stars (fixed on the sky dome)
        th, el = rng.uniform(-math.pi, math.pi), rng.uniform(0.03, 0.9)
        p = far_pt(cam, np.array([math.cos(th), 0, math.sin(th)]), el)
        if p and p[1] < hy - 4:
            tw = 0.6 + 0.4 * math.sin(t * 3 + th * 9)
            ell(d, p[0], p[1], 1.5, 1.5, (215, 225, 255, int(rng.uniform(70, 210) * tw)))
    # the moon + its road on the water
    mp = far_pt(cam, MOON_DIR, 0.22)
    glow = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    if mp:
        gd.ellipse(((mp[0] - 170) * K, (mp[1] - 170) * K, (mp[0] + 170) * K, (mp[1] + 170) * K), (190, 205, 255, 60))
        mh = far_pt(cam, MOON_DIR, 0.0)
        if mh:
            for j in range(90):
                yy_ = mh[1] + (H - mh[1]) * (j / 90) ** 1.6
                w_ = (8 + 220 * (j / 90) ** 1.4) * rng.uniform(0.3, 1.0)
                xx_ = mh[0] + (mh[0] - W / 2) * 0.15 * (j / 90) + 14 * math.sin(t * 2 + j)
                gd.line([((xx_ - w_) * K, yy_ * K), ((xx_ + w_) * K, yy_ * K)], fill=(210, 220, 255, int(rng.uniform(40, 120))), width=int(3 * K))
    st.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3 * K)))
    d = ImageDraw.Draw(st)
    if mp:
        ell(d, mp[0], mp[1], 62, 62, (238, 240, 250, 255))
        ell(d, mp[0] - 16, mp[1] - 10, 12, 10, (215, 218, 232, 255))
        ell(d, mp[0] + 20, mp[1] + 16, 9, 8, (220, 223, 236, 255))
    # far coast silhouette
    pts = []
    for j in range(41):
        th = -math.pi + 2 * math.pi * j / 40
        p = far_pt(cam, np.array([math.cos(th), 0, math.sin(th)]), 0.012 + 0.01 * abs(math.sin(th * 5)) + 0.006 * math.sin(th * 13))
        if p:
            pts.append(p)
    # ripples on the water (world-anchored, they drift)
    rip = Image.new("RGBA", st.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rip)
    for j in range(520):
        x, z = rng.uniform(-900, 3200), rng.uniform(-1600, 1800)
        x += 30 * math.sin(t * 0.9 + j)
        v = (x, 0, z)
        if not vis(cam, v, 80):
            continue
        sx, sy = cam.pt(v)
        if not (-50 < sx < W + 50 and hy < sy < H + 20):
            continue
        L = rng.uniform(30, 90) * cam.scale_at(v)
        rd.line([((sx - L) * K, sy * K), ((sx + L) * K, sy * K)], fill=(110, 150, 210, int(rng.uniform(30, 100))), width=max(1, int(2.5 * K)))
    st.alpha_composite(rip.filter(ImageFilter.GaussianBlur(1.2 * K)))
    d = ImageDraw.Draw(st)
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    # lane float lines (red / white buoys)
    for li in range(LANES + 1):
        z = -ZW + li * 2 * ZW / LANES
        for x in range(20, FIN - 40, 50):
            v = (x, 2, z)
            if not vis(cam, v):
                continue
            fx, fy = cam.pt(v)
            if not (-30 < fx < W + 30 and -30 < fy < H + 30):
                continue
            r_ = 10 * cam.scale_at(v)
            ell(d, fx, fy, r_, r_ * 0.7, ((225, 60, 60) if (x // 50) % 4 < 2 else (240, 240, 245)) + (255,))
    # distance markers on the far floats: 25 / 50 / 75 M
    for m in (25, 50, 75):
        x = m * FIN / 100
        v = (x, 60, ZW + 40)
        if vis(cam, v):
            sx, sy = cam.pt(v)
            sc = cam.scale_at(v)
            if 30 < sx < W - 30 and sc > 0.25:
                bx, by = P(x, 0, ZW + 40)
                line(d, [(bx, by), (sx, sy)], (200, 200, 210, 255), max(2, 4 * sc))
                rrect(d, (sx - 46 * sc, sy - 30 * sc, sx + 46 * sc, sy + 4 * sc), 6 * sc, (240, 200, 80, 255))
                PW.spaced(d, sx * K, (sy - 27 * sc) * K, f"{100 - m}M", font("InterDisplay-Bold.otf", max(8, int(24 * sc * K))), (30, 24, 10, 255), 1)
    if under:
        under(st)
        d = ImageDraw.Draw(st)
    # the pier
    WOOD = (150, 104, 62)
    x0, x1 = PIER
    if vis(cam, (x1, 0, 0), 30) or vis(cam, (x0, 0, 0), 30):
        for xx in range(x0 + 40, x1, 160):
            for zz in (-ZW - 30, 0, ZW + 30):
                if vis(cam, (xx, 0, zz), 30):
                    cuboid(d, cam, xx - 14, xx + 14, -40, PIER_Y - 14, zz - 14, zz + 14, (70, 56, 44))
        if vis(cam, (x1, PIER_Y, 0), 30):
            cuboid(d, cam, x0, x1, PIER_Y - 16, PIER_Y, -ZW - 80, ZW + 80, WOOD, edge=(230, 190, 140, 255))
            for li in range(LANES):        # start blocks
                zc = -ZW + (li + 0.5) * 2 * ZW / LANES
                cuboid(d, cam, x1 - 50, x1 - 8, PIER_Y, PIER_Y + 22, zc - 26, zc + 26, (225, 225, 232))
    # the island: rock + 3 steps + the lighthouse
    ROCK = (58, 56, 64)
    if vis(cam, (FIN, 0, 0), 30):
        cuboid(d, cam, FIN + 3 * STEP[1], FIN + 900, -30, TOP_Y, -ZW - 260, ZW + 260, ROCK)
        for i in range(3):     # the steps (lit edge)
            cuboid(d, cam, FIN + i * STEP[1], FIN + 3 * STEP[1], -30, (i + 1) * STEP[0], -ZW - 60, ZW + 60, (92, 90, 98), edge=(170, 170, 180, 255))
        lx, lz = LH
        # tower: stacked tapering rings, red / white
        n = 12
        for i in range(n):
            ya, yb = TOP_Y + i * (LH_H - TOP_Y) / n, TOP_Y + (i + 1) * (LH_H - TOP_Y) / n
            ra, rb = lerp(110, 70, i / n), lerp(110, 70, (i + 1) / n)
            col = (200, 50, 50) if (i // 2) % 2 == 0 else (236, 236, 240)
            if lit > 0:
                col = tuple(int(min(255, c * (1 + 0.25 * lit))) for c in col)
            pa, pb = P(lx, ya, lz), P(lx, yb, lz)
            sa, sb = ra * cam.scale_at((lx, ya, lz)), rb * cam.scale_at((lx, yb, lz))
            poly(d, [(pa[0] - sa, pa[1]), (pa[0] + sa, pa[1]), (pb[0] + sb, pb[1]), (pb[0] - sb, pb[1])], col + (255,))
            poly(d, [(pa[0] + sa * 0.35, pa[1]), (pa[0] + sa, pa[1]), (pb[0] + sb, pb[1]), (pb[0] + sb * 0.35, pb[1])], shade(col, 0.72))
        # gallery + lamp room + roof
        gy = LH_H
        pg = P(lx, gy, lz)
        sg = cam.scale_at((lx, gy, lz))
        rrect(d, (pg[0] - 100 * sg, pg[1] - 14 * sg, pg[0] + 100 * sg, pg[1] + 6 * sg), 3, (30, 30, 36, 255))
        pl = P(lx, gy + 60, lz)
        lamp = (60, 66, 80) if lit <= 0 else tuple(int(lerp(c0, c1, lit)) for c0, c1 in zip((60, 66, 80), (255, 236, 160)))
        rrect(d, (pl[0] - 58 * sg, pl[1] - 50 * sg, pl[0] + 58 * sg, pl[1] + 44 * sg), 4, lamp + (255,))
        for k_ in (-1, 0, 1):
            line(d, [(pl[0] + k_ * 30 * sg, pl[1] - 50 * sg), (pl[0] + k_ * 30 * sg, pl[1] + 44 * sg)], (30, 30, 36, 255), max(2, 5 * sg))
        pr = P(lx, gy + 110, lz)
        poly(d, [(pr[0] - 74 * sg, pr[1]), (pr[0] + 74 * sg, pr[1]), (pr[0], pr[1] - 70 * sg)], (30, 30, 36, 255))
        if lit > 0:
            beams = Image.new("RGBA", st.size, (0, 0, 0, 0))
            bd = ImageDraw.Draw(beams)
            bd.ellipse(((pl[0] - 150 * sg) * K, (pl[1] - 150 * sg) * K, (pl[0] + 150 * sg) * K, (pl[1] + 150 * sg) * K), (255, 230, 150, int(120 * lit)))
            for k_ in range(2):       # the rotating beam (two arms)
                ang = t * 1.6 + k_ * math.pi
                end = P(lx + 5000 * math.cos(ang), gy + 40, lz + 5000 * math.sin(ang))
                if cam.depth((lx + 5000 * math.cos(ang), gy, lz + 5000 * math.sin(ang))) < 50:
                    continue
                dx, dy = end[0] - pl[0], end[1] - pl[1]
                nn = math.hypot(dx, dy) + 1e-6
                nx, ny = -dy / nn, dx / nn
                w0, w1 = 20 * sg, 420
                bd.polygon([((pl[0] + nx * w0) * K, (pl[1] + ny * w0) * K), ((pl[0] - nx * w0) * K, (pl[1] - ny * w0) * K),
                            ((end[0] - nx * w1) * K, (end[1] - ny * w1) * K), ((end[0] + nx * w1) * K, (end[1] + ny * w1) * K)],
                           (255, 235, 170, int(70 * lit)))
            st.alpha_composite(beams.filter(ImageFilter.GaussianBlur(14 * K)))
            d = ImageDraw.Draw(st)
            ell(d, pl[0], pl[1], 30 * sg, 30 * sg, (255, 255, 235, int(255 * lit)))
    if extra:
        extra(st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    fog = np.exp(-((yy - hy) / 120) ** 2)[..., None]
    a = a * (1 - 0.3 * fog) + np.array([80, 96, 140]) * 0.3 * fog
    vig = (0.5 + 0.6 * np.exp(-(((xx - 540) / 760) ** 2 + ((yy - 1000) / 1150) ** 2)))[..., None]
    a = a * vig
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "lighthouse"), exist_ok=True)
    shots = [render(PCam((-60, 60, 0), 1.25, 0.12, 900, 1500, W, H, 0.6), 0.3),
             render(PCam((900, 20, 0), 0.35, 0.18, 1400, 1500, W, H, 0.6), 0.3),
             render(PCam((FIN + 100, 120, 0), 0.9, 0.08, 1300, 1500, W, H, 0.6), 0.3, lit=1.0)]
    sheet = Image.new("RGB", (540 * 3, 960))
    for i, s in enumerate(shots):
        sheet.paste(s.convert("RGB").resize((540, 960), Image.LANCZOS), (540 * i, 0))
    p = os.path.join(here, "lighthouse", "bg.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
