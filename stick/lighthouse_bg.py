#!/usr/bin/env python3
"""The sea for "Who Reaches The Lighthouse?": NIGHT (moon, glowing teal sea), a 3D water plane (y = 0), the start beach, big orange marker buoys,
the rock island with 3 steps and the lighthouse (a dark silhouette until it is reached), the moon and its silver road.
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
SHORE = 0.0              # the beach ends here; the water starts
PIER_Y = 0
FIN = 4000               # the island's first step (200 m = 4000 units)
CLIFF = (1880, 2480)     # the leap of faith: 12 carved steps up from x0, the platform, the drop at x1
CLIFF_H = 324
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


def clip_poly(cam, pts3, near=40.0):
    """clip a 3D polygon to the part in front of the camera, return screen points"""
    out = []
    n = len(pts3)
    for i in range(n):
        a, b = np.asarray(pts3[i], float), np.asarray(pts3[(i + 1) % n], float)
        da, db = cam.depth(a) - near, cam.depth(b) - near
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            out.append(a + (b - a) * (da / (da - db)))
    return [cam.pt(p) for p in out]


# NIGHT: moonlit, violet-navy sky, glowing (bioluminescent) teal sea
SKY_TOP, SKY_MID, SKY_LOW = np.array([6, 6, 22]), np.array([26, 22, 66]), np.array([70, 66, 130])
SEA_FAR, SEA_NEAR = np.array([40, 44, 96]), np.array([3, 22, 34])
SUN_DIR = np.array([1.0, 0.0, 0.28])     # the moon
SAND = (128, 128, 152)
GLOW = (110, 240, 220)


def cliff(d, cam):
    x0, x1 = CLIFF
    if not (vis(cam, (x0, 0, 0), 30) or vis(cam, (x1, 0, 0), 30)):
        return
    zz = ZW + 200
    n = 12
    run = (x1 - 120 - x0) / n
    rise = CLIFF_H / n
    for i in range(n):
        cuboid(d, cam, x0 + i * run, x1, -30, (i + 1) * rise, -zz, zz, (66 + i * 2, 62 + i * 2, 80 + i * 2), edge=(150, 160, 200, 255))
    # the drop: a dark rock face down to the water + a glowing rim
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    if cam.C[0] > x1:
        poly(d, [P(x1, CLIFF_H, -zz), P(x1, CLIFF_H, zz), P(x1, -10, zz), P(x1, -10, -zz)], (34, 32, 46, 255))
    line(d, [P(x1, CLIFF_H, -zz), P(x1, CLIFF_H, zz)], (190, 200, 240, 255), 4)
    # a little flag on the edge
    for z_ in (-zz + 40, zz - 40):
        b_, t_ = P(x1 - 20, CLIFF_H, z_), P(x1 - 20, CLIFF_H + 200, z_)
        sc = cam.scale_at((x1, CLIFF_H + 200, z_))
        line(d, [b_, t_], (200, 200, 210, 255), max(2, 4 * sc))
        poly(d, [t_, (t_[0] + 50 * sc, t_[1] + 14 * sc), (t_[0], t_[1] + 30 * sc)], (255, 120, 40, 255))


def render(cam, t=0.0, lit=0.0, extra=None, under=None, sun=0.2):
    """Sunset look. lit: 0 = the lighthouse is dark, 1 = its lamp is on. sun = the sun's elevation (radians).
    under(st): drawn after the water, before the beach/island. extra(st): on top."""
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    hy = horizon_y(cam)
    dusk = 1.0
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    yy = np.arange(a.shape[0])[:, None] * 4.0 + np.zeros((1, a.shape[1]))
    ks = np.clip(1 - (hy - yy) / 900, 0, 1)[..., None]
    top, mid, low = SKY_TOP, SKY_MID, SKY_LOW
    sky = np.where(ks < 0.6, top * (1 - ks / 0.6) + mid * (ks / 0.6), mid * (1 - (ks - 0.6) / 0.4) + low * ((ks - 0.6) / 0.4))
    kw = np.clip((yy - hy) / 700, 0, 1)[..., None] ** 0.6
    sea = SEA_FAR * (1 - kw) + SEA_NEAR * kw
    if lit > 0:
        sky = sky + np.array([40, 30, 10]) * lit * ks
        sea = sea + np.array([30, 24, 8]) * lit * (1 - kw)
    a[:] = np.where(yy[..., None] < hy, sky, sea)
    st.alpha_composite(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    # clouds: long soft streaks lit from below
    cl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cl)
    for j in range(14):
        th, el = rng.uniform(-1.2, 1.4), rng.uniform(0.04, 0.32)
        p = far_pt(cam, np.array([math.cos(th), 0, math.sin(th)]), el)
        if p:
            w_, h_ = rng.uniform(160, 380), rng.uniform(10, 22)
            c_ = (90, 96, 150) if el < 0.15 else (50, 50, 96)
            cd.ellipse(((p[0] - w_) * K, (p[1] - h_) * K, (p[0] + w_) * K, (p[1] + h_) * K), c_ + (110,))
    st.alpha_composite(cl.filter(ImageFilter.GaussianBlur(8 * K)))
    d = ImageDraw.Draw(st)
    # the sun + its golden road on the water
    sp_ = far_pt(cam, SUN_DIR, sun)
    sh_ = far_pt(cam, SUN_DIR, 0.0)
    glow = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    if sh_:
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse((sh_[0] - 380, sh_[1] - 230, sh_[0] + 380, sh_[1] + 90), (170, 180, 255, 110))
        st.alpha_composite(halo.filter(ImageFilter.GaussianBlur(70)).resize(st.size, Image.BILINEAR))
        for j in range(110):
            yy_ = sh_[1] + 4 + (H - sh_[1]) * (j / 110) ** 1.7
            w_ = (10 + 260 * (j / 110) ** 1.3) * rng.uniform(0.3, 1.0)
            xx_ = sh_[0] + 18 * math.sin(t * 2.2 + j * 0.7)
            gd.line([((xx_ - w_) * K, yy_ * K), ((xx_ + w_) * K, yy_ * K)], fill=(220, 226, 255, int(rng.uniform(50, 150))), width=int(3 * K))
    st.alpha_composite(glow.filter(ImageFilter.GaussianBlur(3 * K)))
    d = ImageDraw.Draw(st)
    if sp_ and sh_ and hy > 2:
        r_ = 78
        disc = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(disc).ellipse(((sp_[0] - r_) * K, (sp_[1] - r_) * K, (sp_[0] + r_) * K, (sp_[1] + r_) * K), (240, 242, 252, 255))
        dd_ = ImageDraw.Draw(disc)
        for (ox, oy, rr) in ((-22, -14, 15), (24, 18, 11), (8, -30, 8)):
            dd_.ellipse(((sp_[0] + ox - rr) * K, (sp_[1] + oy - rr) * K, (sp_[0] + ox + rr) * K, (sp_[1] + oy + rr) * K), (214, 218, 234, 255))
        disc = disc.crop((0, 0, st.size[0], int(hy * K)))      # it sinks under the horizon
        st.alpha_composite(disc, (0, 0))
        d = ImageDraw.Draw(st)
    # stars come out after the lamp is on
    if True:
        for _ in range(170):
            th, el = rng.uniform(-math.pi, math.pi), rng.uniform(0.15, 0.9)
            p = far_pt(cam, np.array([math.cos(th), 0, math.sin(th)]), el)
            if p and p[1] < hy - 4:
                ell(d, p[0], p[1], 1.5, 1.5, (230, 230, 255, int(rng.uniform(60, 220) * (0.6 + 0.4 * math.sin(t * 3 + th * 9)))))
    # wave crests: little curved strokes anchored in the world, drifting
    rip = Image.new("RGBA", st.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rip)
    for j in range(420):
        x, z = rng.uniform(-300, 5200), rng.uniform(-1600, 1800)
        x += 40 * math.sin(t * 0.8 + j)
        v = (x, 0, z)
        if not vis(cam, v, 80):
            continue
        sx, sy = cam.pt(v)
        if not (-50 < sx < W + 50 and hy < sy < H + 20):
            continue
        L = rng.uniform(25, 70) * cam.scale_at(v)
        rd.arc(((sx - L) * K, (sy - L * 0.35) * K, (sx + L) * K, (sy + L * 0.35) * K), 200, 340,
               fill=GLOW + (int(rng.uniform(40, 130)),), width=max(2, int(2.5 * K)))
    st.alpha_composite(rip.filter(ImageFilter.GaussianBlur(1.6 * K)))
    st.alpha_composite(rip)
    d = ImageDraw.Draw(st)
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    # big orange marker buoys: 150 / 50 M left
    for m in (25, 75):
        x = m * FIN / 100
        for z in (-ZW - 90, ZW + 90):
            v = (x, 0, z)
            if not vis(cam, v, 80):
                continue
            sx, sy = cam.pt(v)
            sc = cam.scale_at(v)
            if not (-80 < sx < W + 80):
                continue
            bob = 4 * math.sin(t * 2 + x) * sc
            ell(d, sx, sy + bob, 46 * sc, 16 * sc, (20, 60, 80, 120))
            poly(d, [(sx - 34 * sc, sy + bob), (sx + 34 * sc, sy + bob), (sx + 22 * sc, sy - 70 * sc + bob), (sx - 22 * sc, sy - 70 * sc + bob)], (255, 120, 40, 255))
            ell(d, sx, sy - 70 * sc + bob, 22 * sc, 8 * sc, (255, 160, 80, 255))
            line(d, [(sx, sy - 70 * sc + bob), (sx, sy - 120 * sc + bob)], (60, 50, 50, 255), max(2, 4 * sc))
            on = 0.5 + 0.5 * math.sin(t * 5 + x * 0.01)
            ell(d, sx, sy - 124 * sc + bob, 16 * sc, 16 * sc, (255, 60, 40, int(90 * on)))
            ell(d, sx, sy - 124 * sc + bob, 7 * sc, 7 * sc, (255, 150, 120, int(100 + 155 * on)))
            if sc > 0.3:
                PW.spaced(d, sx * K, (sy - 56 * sc + bob) * K, f"{200 - 2 * m}", font("InterDisplay-Bold.otf", max(8, int(30 * sc * K))), (255, 255, 255, 255), 1)
    if under:
        under(st)
        d = ImageDraw.Draw(st)
    # the beach: sand from the shoreline (x = 0) back, a foam line, a few rocks
    sand = clip_poly(cam, [(-3000, 1, -3000), (SHORE, 1, -3000), (SHORE, 1, 3000), (-3000, 1, 3000)])
    if len(sand) >= 3:
        poly(d, sand, SAND + (255,))
        wet = clip_poly(cam, [(SHORE - 70, 1.5, -3000), (SHORE, 1.5, -3000), (SHORE, 1.5, 3000), (SHORE - 70, 1.5, 3000)])
        if len(wet) >= 3:
            poly(d, wet, (86, 90, 114, 255))
        fx = SHORE + 10 * math.sin(t * 1.5)
        fl = [P(fx + 8 * math.sin(z * 0.01 + t), 2, z) for z in range(-1800, 1801, 60) if vis(cam, (fx, 2, z), 40)]
        if len(fl) > 1:
            line(d, fl, GLOW + (230,), 6)
        for (rx, rz) in ((-420, -760), (-260, 820), (-900, 300)):
            if vis(cam, (rx, 0, rz), 60):
                cuboid(d, cam, rx - 40, rx + 40, 0, 50, rz - 50, rz + 50, (60, 60, 76))
    # the leap of faith: a high rock across the course, carved steps up the back, a sheer drop in front
    cliff(d, cam)
    # the island: rock + 3 steps + the lighthouse (a silhouette against the sunset until it is lit)
    ROCK = (44, 42, 56)
    if vis(cam, (FIN, 0, 0), 30):
        cuboid(d, cam, FIN + 3 * STEP[1], FIN + 900, -30, TOP_Y, -ZW - 260, ZW + 260, ROCK)
        for i in range(3):
            cuboid(d, cam, FIN + i * STEP[1], FIN + 3 * STEP[1], -30, (i + 1) * STEP[0], -ZW - 60, ZW + 60, (70, 68, 84), edge=(150, 160, 200, 255))
        lx, lz = LH
        n = 10
        for i in range(n):
            ya, yb = TOP_Y + i * (LH_H - TOP_Y) / n, TOP_Y + (i + 1) * (LH_H - TOP_Y) / n
            ra, rb = lerp(110, 70, i / n), lerp(110, 70, (i + 1) / n)
            col = (236, 232, 222) if (i // 2) % 2 == 0 else (40, 60, 92)     # white / navy bands
            col = tuple(int(c * (0.6 + 0.4 * lit)) for c in col)
            pa, pb = P(lx, ya, lz), P(lx, yb, lz)
            sa, sb = ra * cam.scale_at((lx, ya, lz)), rb * cam.scale_at((lx, yb, lz))
            poly(d, [(pa[0] - sa, pa[1]), (pa[0] + sa, pa[1]), (pb[0] + sb, pb[1]), (pb[0] - sb, pb[1])], col + (255,))
            poly(d, [(pa[0] - sa, pa[1]), (pa[0] - sa * 0.35, pa[1]), (pb[0] - sb * 0.35, pb[1]), (pb[0] - sb, pb[1])], shade(col, 0.7))
        gy = LH_H
        pg = P(lx, gy, lz)
        sg = cam.scale_at((lx, gy, lz))
        rrect(d, (pg[0] - 100 * sg, pg[1] - 14 * sg, pg[0] + 100 * sg, pg[1] + 6 * sg), 3, (40, 30, 40, 255))
        pl = P(lx, gy + 60, lz)
        lamp = tuple(int(lerp(c0, c1, lit)) for c0, c1 in zip((70, 56, 70), (255, 240, 180)))
        rrect(d, (pl[0] - 58 * sg, pl[1] - 50 * sg, pl[0] + 58 * sg, pl[1] + 44 * sg), 4, lamp + (255,))
        for k_ in (-1, 0, 1):
            line(d, [(pl[0] + k_ * 30 * sg, pl[1] - 50 * sg), (pl[0] + k_ * 30 * sg, pl[1] + 44 * sg)], (40, 30, 40, 255), max(2, 5 * sg))
        pr = P(lx, gy + 110, lz)
        poly(d, [(pr[0] - 74 * sg, pr[1]), (pr[0] + 74 * sg, pr[1]), (pr[0], pr[1] - 70 * sg)], (200, 60, 50, 255))
        if lit > 0:
            beams = Image.new("RGBA", st.size, (0, 0, 0, 0))
            bd = ImageDraw.Draw(beams)
            bd.ellipse(((pl[0] - 150 * sg) * K, (pl[1] - 150 * sg) * K, (pl[0] + 150 * sg) * K, (pl[1] + 150 * sg) * K), (255, 240, 190, int(140 * lit)))
            for k_ in range(2):
                ang = t * 1.6 + k_ * math.pi
                far = (lx + 5000 * math.cos(ang), gy + 40, lz + 5000 * math.sin(ang))
                if cam.depth(far) < 50:
                    continue
                end = P(*far)
                dx, dy = end[0] - pl[0], end[1] - pl[1]
                nn = math.hypot(dx, dy) + 1e-6
                nx, ny = -dy / nn, dx / nn
                w0, w1 = 20 * sg, 420
                bd.polygon([((pl[0] + nx * w0) * K, (pl[1] + ny * w0) * K), ((pl[0] - nx * w0) * K, (pl[1] - ny * w0) * K),
                            ((end[0] - nx * w1) * K, (end[1] - ny * w1) * K), ((end[0] + nx * w1) * K, (end[1] + ny * w1) * K)],
                           (255, 244, 200, int(80 * lit)))
            st.alpha_composite(beams.filter(ImageFilter.GaussianBlur(14 * K)))
            d = ImageDraw.Draw(st)
            ell(d, pl[0], pl[1], 30 * sg, 30 * sg, (255, 255, 240, int(255 * lit)))
    if extra:
        extra(st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    haze = np.exp(-((yy - hy) / 110) ** 2)[..., None]
    a = a * (1 - 0.3 * haze) + np.array([90, 100, 160]) * 0.3 * haze
    vig = (0.6 + 0.5 * np.exp(-(((xx - 540) / 800) ** 2 + ((yy - 1000) / 1200) ** 2)))[..., None]
    a = a * vig
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "lighthouse"), exist_ok=True)
    shots = [render(PCam((-60, 60, 0), 1.25, 0.12, 900, 1500, W, H, 0.6), 0.3),
             render(PCam((900, 20, 0), 0.35, 0.18, 900, 1500, W, H, 0.6), 0.3),
             render(PCam((FIN + 100, 120, 0), 0.9, 0.08, 1300, 1500, W, H, 0.6), 0.3, lit=1.0)]
    sheet = Image.new("RGB", (540 * 3, 960))
    for i, s in enumerate(shots):
        sheet.paste(s.convert("RGB").resize((540, 960), Image.LANCZOS), (540 * i, 0))
    p = os.path.join(here, "lighthouse", "bg.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
