#!/usr/bin/env python3
"""THE ROOFTOP ARENA - look test. A boxing ring on top of a skyscraper at night: the city below, neon ropes,
LED billboards on the towers around, searchlights, low smoke, a wet glossy floor, a perspective orbit camera.
    python3 stick/rooftop.py -> stick/rooftop/look.png
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import font, lerp, smooth, clamp  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from orbit3d import pose3, PCam  # noqa

RING = 330
DECK = 60                      # the ring floor is this high above the roof
FIGHTERS = {   # name: (shorts/gloves colour, accent)
    "EGO": ((200, 40, 50), "shades"),
    "LAZINESS": ((120, 120, 130), "cap"),
    "MOTIVATION": ((240, 140, 40), "band"),
    "TALENT": ((40, 170, 190), "crown"),
    "DISCIPLINE": ((235, 235, 240), "scarf"),
    "OBSESSION": ((120, 20, 30), "eyes"),
}
NEON = {"EGO": (255, 60, 70), "DISCIPLINE": (80, 170, 255), "OBSESSION": (200, 30, 60)}


def glow_layer(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


# ---------------------------------------------------------------- the city (screen-space layers, parallax with the yaw)
_CITY = {}


def city_strip(seed, n, hmin, hmax, wmin, wmax, col, win_p, width=4000):
    key = (seed, n)
    if key in _CITY:
        return _CITY[key]
    rng = np.random.default_rng(seed)
    hgt = int(hmax + 40)
    im = Image.new("RGBA", (width * K, hgt * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 0
    while x < width:
        w = rng.uniform(wmin, wmax)
        h = rng.uniform(hmin, hmax)
        d.rectangle((x * K, (hgt - h) * K, (x + w) * K, hgt * K), col + (255,))
        if rng.uniform() < 0.25:     # antenna with a red light
            ax = x + w / 2
            d.line([(ax * K, (hgt - h) * K), (ax * K, (hgt - h - 30) * K)], fill=col + (255,), width=2 * K)
            ell(d, ax, hgt - h - 30, 2.5, 2.5, (255, 60, 60, 255))
        for wy in np.arange(hgt - h + 8, hgt - 4, 11):
            for wx in np.arange(x + 4, x + w - 4, 9):
                if rng.uniform() < win_p:
                    c = [(255, 214, 140), (200, 220, 255), (255, 240, 200)][int(rng.uniform(0, 3))]
                    d.rectangle((wx * K, wy * K, (wx + 4) * K, (wy + 5) * K), c + (int(rng.uniform(120, 255)),))
        x += w + rng.uniform(2, 14)
    _CITY[key] = im
    return im


def sky_and_city(st, cam, t):
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    k = np.linspace(0, 1, a.shape[0])[:, None, None]
    a[:] = np.array([4, 6, 18]) * (1 - k) + np.array([40, 28, 70]) * k
    st.alpha_composite(Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for _ in range(80):
        ell(d, rng.uniform(0, W), rng.uniform(0, 700), 1.3, 1.3, (230, 230, 255, int(rng.uniform(50, 180))))
    hy = cam.pt((0, -1400, 9000))[1]          # the street level far away = the horizon of the city
    # searchlights
    g = glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    for i, (bx, ph) in enumerate(((180, 0.0), (520, 1.7), (900, 3.1))):
        a_ = 0.5 * math.sin(t * 0.6 + ph)
        L = 1600
        tx, ty = bx + L * math.sin(a_), hy - L * math.cos(a_)
        nx, ny = math.cos(a_) * 40, math.sin(a_) * 40
        gd.polygon([(bx * K, hy * K), ((tx - nx) * K, (ty - ny) * K), ((tx + nx) * K, (ty + ny) * K)], (170, 190, 255, 40))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * K)))
    # three layers of towers, the nearest ones lower in frame (we are high up)
    off = cam.yaw * 900
    for j, (seed, hmin, hmax, wmin, wmax, col, wp, par, dy) in enumerate((
            (1, 120, 380, 40, 110, (22, 20, 44), 0.18, 0.3, -40),
            (2, 160, 460, 60, 150, (16, 14, 32), 0.25, 0.55, 60),
            (3, 200, 560, 90, 200, (10, 9, 22), 0.32, 0.9, 190))):
        strip = city_strip(seed, j, hmin, hmax, wmin, wmax, col, wp)
        ox = int(((off * par) % 2000) * K)
        y0 = int((hy + dy - strip.size[1] / K) * K)
        for kx in (-1, 0, 1):
            st.alpha_composite(strip, (kx * 2000 * K - ox, y0))
    # the streets far below (seen past the roof edge)
    rng = np.random.default_rng(12)
    g = glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    for k in range(-14, 15):
        for (a_, b_) in (((k * 400, -1400, -4000), (k * 400, -1400, 9000)), ((-6000, -1400, k * 400 + 2000), (6000, -1400, k * 400 + 2000))):
            pa, pb = cam.pt(a_), cam.pt(b_)
            gd.line([(pa[0] * K, pa[1] * K), (pb[0] * K, pb[1] * K)], fill=(255, 150, 70, 90), width=int(3 * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    d = ImageDraw.Draw(st)
    for _ in range(900):
        x, z = rng.uniform(-6000, 6000), rng.uniform(-3000, 9000)
        sx, sy = cam.pt((x, -1400, z))
        if 0 < sx < W and sy > hy:
            c = [(255, 200, 120), (255, 120, 80), (200, 220, 255)][int(rng.uniform(0, 3))]
            ell(d, sx, sy, 1.8, 1.8, c + (int(rng.uniform(80, 230)),))
    # haze over the street glow
    g = glow_layer(st.size)
    ImageDraw.Draw(g).rectangle((0, (hy + 40) * K, W * K, (hy + 260) * K), (255, 120, 80, 70))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))


def billboards(st, cam, t, score="0 - 0", who="EGO"):
    """two LED screens on towers behind the ring"""
    d = ImageDraw.Draw(st)
    for k, (x, z, txt) in enumerate(((-900, 2200, who), (1100, 2600, score))):
        if cam.depth((x, 700, z)) < 200:        # behind the camera during an orbit
            continue
        sx, sy = cam.pt((x, 700, z))
        sz = cam.scale_at((x, 700, z))
        if sz < 0.05:
            continue
        w, h = 520 * sz, 260 * sz
        if sx + w < -50 or sx - w > W + 50:
            continue
        rrect(d, (sx - w / 2 - 10 * sz, sy - h / 2 - 10 * sz, sx + w / 2 + 10 * sz, sy + h / 2 + 10 * sz), 6, (20, 20, 26, 255))
        col = NEON.get(who, (255, 200, 80)) if k == 0 else (255, 214, 90)
        g = glow_layer(st.size)
        gd = ImageDraw.Draw(g)
        gd.rectangle(((sx - w / 2) * K, (sy - h / 2) * K, (sx + w / 2) * K, (sy + h / 2) * K), tuple(int(c * 0.35) for c in col) + (255,))
        PW.spaced(gd, sx * K, (sy - 90 * sz) * K, txt, font("InterDisplay-Bold.otf", int(150 * sz * K)), col + (255,), int(8 * sz * K))
        for yy in np.arange(sy - h / 2, sy + h / 2, 4):         # LED scanlines
            gd.line([((sx - w / 2) * K, yy * K), ((sx + w / 2) * K, yy * K)], fill=(0, 0, 0, 90), width=K)
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10 * K)))
        st.alpha_composite(g)
        d = ImageDraw.Draw(st)


# ---------------------------------------------------------------- the rooftop + the ring
def cube(d, cam, x0, x1, y0, y1, z0, z1, col):
    C = cam.C
    P = cam.pt
    faces = [([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 1.0)]
    if C[2] < z0:
        faces.append(([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 0.7))
    if C[2] > z1:
        faces.append(([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0.7))
    if C[0] < x0:
        faces.append(([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], 0.55))
    if C[0] > x1:
        faces.append(([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], 0.55))
    for pts, k in faces:
        poly(d, [P(p) for p in pts], tuple(int(c * k) for c in col) + (255,))


def ring(st, cam, t, neon=(255, 60, 70), front=False):
    d = ImageDraw.Draw(st)
    P = cam.pt
    corners = [(-RING, -RING), (RING, -RING), (RING, RING), (-RING, RING)]
    if not front:
        # the roof (concrete, wet), its edge, the ring platform
        E = 820
        poly(d, [P((-E, 0, -E)), P((E, 0, -E)), P((E, 0, E)), P((-E, 0, E))], (26, 26, 34, 255))
        for x in range(-E, E + 1, 164):
            line(d, [P((x, 0, -E)), P((x, 0, E))], (34, 34, 44, 255), 2)
            line(d, [P((-E, 0, x)), P((E, 0, x))], (34, 34, 44, 255), 2)
        cE = [(-E, -E), (E, -E), (E, E), (-E, E)]
        for i in range(4):          # the roof edge: a parapet with a light strip
            (x0, z0), (x1, z1) = cE[i], cE[(i + 1) % 4]
            line(d, [P((x0, 30, z0)), P((x1, 30, z1))], (60, 60, 74, 255), 6)
            line(d, [P((x0, 34, z0)), P((x1, 34, z1))], (255, 200, 120, 200), 2)
            for k in range(0, 9):
                xx, zz = x0 + (x1 - x0) * k / 8, z0 + (z1 - z0) * k / 8
                line(d, [P((xx, 0, zz)), P((xx, 30, zz))], (60, 60, 74, 255), 3)
        cube(d, cam, -RING - 30, RING + 30, 0, DECK, -RING - 30, RING + 30, (24, 24, 30))
        # the canvas: dark and glossy, the neon reflected in it
        poly(d, [P((x, DECK, z)) for x, z in corners], (34, 34, 46, 255))
        g = glow_layer(st.size)
        gd = ImageDraw.Draw(g)
        for x, z in corners:
            a, b = P((x, DECK, z)), P((x * 0.55, DECK, z * 0.55))
            gd.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=neon + (90,), width=int(22 * K))
        gd.polygon([(P((x * 0.98, DECK, z * 0.98))[0] * K, P((x * 0.98, DECK, z * 0.98))[1] * K) for x, z in corners], outline=neon + (160,),
                   width=int(6 * K))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10 * K)))
        # LED strip on the platform skirt
        d = ImageDraw.Draw(st)
        for i in range(4):
            (x0, z0), (x1, z1) = corners[i], corners[(i + 1) % 4]
            mid = ((x0 + x1) / 2, DECK / 2, (z0 + z1) / 2)
            if cam.depth(mid) < cam.depth((0, 0, 0)):
                line(d, [P((x0 * 1.09, DECK * 0.5, z0 * 1.09)), P((x1 * 1.09, DECK * 0.5, z1 * 1.09))], neon + (255,), 4)
    # posts + neon ropes, back half or front half
    g = glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    d = ImageDraw.Draw(st)
    for i in range(4):
        (x0, z0), (x1, z1) = corners[i], corners[(i + 1) % 4]
        mid = ((x0 + x1) / 2, DECK, (z0 + z1) / 2)
        near = cam.depth(mid) < cam.depth((0, DECK, 0))
        if near != front:
            continue
        for y in (DECK + 80, DECK + 150, DECK + 220):
            a, b = P((x0, y, z0)), P((x1, y, z1))
            gd.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=neon + (255,), width=int(14 * K))
            line(d, [a, b], (255, 240, 240, 255), 3)
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(8 * K)))
    d = ImageDraw.Draw(st)
    for x, z in corners:
        near = cam.depth((x, DECK, z)) < cam.depth((0, DECK, 0))
        if near == front and cam.depth((x, DECK, z)) > 420:      # a post right at the lens would block the shot
            cube(d, cam, x - 12, x + 12, DECK, DECK + 240, z - 12, z + 12, (40, 40, 50))
            a = P((x, DECK + 240, z))
            ell(d, a[0], a[1], 9, 9, neon + (255,))


def smoke(st, cam, t):
    g = glow_layer(st.size)
    gd = ImageDraw.Draw(g)
    rng = np.random.default_rng(7)
    for k in range(14):
        x = rng.uniform(-RING, RING) + 40 * math.sin(t * 0.3 + k)
        z = rng.uniform(-RING, RING)
        sx, sy = cam.pt((x, DECK + 10, z))
        r = rng.uniform(90, 180) * cam.scale_at((x, DECK, z))
        gd.ellipse(((sx - r * 1.6) * K, (sy - r * 0.35) * K, (sx + r * 1.6) * K, (sy + r * 0.35) * K), (200, 200, 230, 26))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * K)))


def fighter(st, cam, nm, p, expr, f, t, aura=0.0, body=None, halo=0.0):
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"]) * 1.0
    z = sc / S
    col, acc = FIGHTERS[nm]
    if aura > 0:      # tall flame shards rising from the floor behind him
        g = glow_layer(st.size)
        gd = ImageDraw.Draw(g)
        ac = NEON.get(nm, col)
        hx, hy = sp["hip"]
        fy = max(sp["fl"][1], sp["fr"][1]) + 6 * z
        rng = np.random.default_rng(int(t * 24))
        for k in range(34):
            u = rng.uniform(-1, 1)
            bx = hx + u * 95 * z
            L = rng.uniform(140, 420) * z * (1 - 0.55 * abs(u))
            w_ = rng.uniform(5, 13) * z
            c_ = [ac, tuple(min(255, int(c * 0.6 + 110)) for c in ac), (255, 255, 255)][int(rng.uniform(0, 3)) if rng.uniform() < 0.8 else 2]
            gd.polygon([((bx - w_) * K, fy * K), ((bx + w_) * K, fy * K), ((bx + rng.uniform(-6, 6) * z) * K, (fy - L) * K)],
                       c_ + (int(200 * aura),))
        g2 = g.filter(ImageFilter.GaussianBlur(10 * K))
        st.alpha_composite(g2)
        st.alpha_composite(g2)
        st.alpha_composite(g)
    if halo > 0:      # a soft white halo around the head
        g = glow_layer(st.size)
        hx_, hy_ = sp["head"]
        ImageDraw.Draw(g).ellipse(((hx_ - 60 * z) * K, (hy_ - 60 * z) * K, (hx_ + 60 * z) * K, (hy_ + 60 * z) * K), (255, 255, 255, int(110 * halo)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 * K)))
    figure(st, sp, sc, light=(0.4, -0.9), **({"body": body} if body else {}))
    d = ImageDraw.Draw(st)
    hx, hy = sp["hip"]
    nx, ny = sp["neck"]
    # shorts
    # boxing shorts that follow the thighs: a short tube down each leg + a waistband
    for kk in ("kl", "kr"):
        kx, ky = sp[kk]
        ex, ey = hx + (kx - hx) * 0.55, hy + (ky - hy) * 0.55
        line(d, [(hx, hy - 4 * z), (ex, ey)], col + (255,), 34 * z)
        ell(d, ex, ey, 17 * z, 17 * z, col + (255,))
        line(d, [(ex - (ky - hy) * 0.0, ey), (ex, ey)], col + (255,), 2)
    ell(d, hx, hy - 4 * z, 20 * z, 14 * z, col + (255,))
    line(d, [(hx - 18 * z, hy - 14 * z), (hx + 18 * z, hy - 14 * z)], (255, 255, 255, 255), 5 * z)
    face(d, sp, expr, f, t)
    hdx, hdy = sp["head"]
    if acc == "shades":
        rrect(d, (hdx - 4 * z - (34 * z if f < 0 else 0), hdy - 10 * z, hdx + (30 * z if f > 0 else 4 * z), hdy + 2 * z), 4, (8, 8, 10, 255))
        d.arc(((nx - 16 * z) * K, (ny - 6 * z) * K, (nx + 16 * z) * K, (ny + 18 * z) * K), 0, 180, fill=GOLD + (255,), width=int(4 * z * K))
    elif acc == "cap":
        d.pieslice(((hdx - 32 * z) * K, (hdy - 36 * z) * K, (hdx + 32 * z) * K, (hdy + 16 * z) * K), 180, 360, fill=col + (255,))
        line(d, [(hdx, hdy - 8 * z), (hdx - f * 50 * z, hdy - 2 * z)], col + (255,), 7 * z)
    elif acc == "band":
        line(d, [(hdx - 30 * z, hdy - 14 * z), (hdx + 30 * z, hdy - 18 * z)], col + (255,), 8 * z)
        line(d, [(hdx - f * 28 * z, hdy - 14 * z), (hdx - f * 52 * z, hdy - 2 * z)], col + (255,), 5 * z)
    elif acc == "crown":
        poly(d, [(hdx - 20 * z, hdy - 26 * z), (hdx - 20 * z, hdy - 46 * z), (hdx - 8 * z, hdy - 34 * z), (hdx, hdy - 50 * z),
                 (hdx + 8 * z, hdy - 34 * z), (hdx + 20 * z, hdy - 46 * z), (hdx + 20 * z, hdy - 26 * z)], GOLD + (255,))
    elif acc == "scarf":
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    elif acc == "eyes":
        for s_ in (-1, 1):
            ell(d, hdx + f * 7 * z + s_ * 11 * z, hdy + 1 * z, 5 * z, 5 * z, (255, 30, 40, 255))
    for s_ in ("hl", "hr"):     # gloves
        gx, gy = sp[s_]
        ell(d, gx, gy, 16 * z, 16 * z, col + (255,))
        ell(d, gx - 5 * z, gy - 5 * z, 5 * z, 4 * z, (255, 255, 255, 120))
    return sp, sc


def post(im):
    a = np.asarray(im.convert("RGB"), np.float32)
    small = Image.fromarray(np.clip((a - 140) * 2.0, 0, 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    a = a + np.asarray(small.filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR), np.float32) * 0.6
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a *= np.clip(0.4 + 0.75 * np.exp(-(((xx - 540) / 760) ** 2 + ((yy - 1000) / 1100) ** 2)), 0, 1)[..., None]
    a += np.random.default_rng(1).normal(0, 5, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def look(cam, t, pair=("EGO", "DISCIPLINE"), aura=(1.0, 0.0), score="3 - 0"):
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    sky_and_city(st, cam, t)
    billboards(st, cam, t, score, pair[0])
    ring(st, cam, t, NEON.get(pair[0], (255, 60, 70)))
    smoke(st, cam, t)
    ps = []
    for i, nm in enumerate(pair):
        x = -95 if i == 0 else 95
        f = 1 if i == 0 else -1
        p = pose3("013/13_17", 0.2 + (t + i * 0.7) % 1.6, (x, 0.0), 0.0 if f == 1 else math.pi, S)
        p = {j: q + np.array([0, DECK, 0]) for j, q in p.items()}
        ps.append((cam.depth(p["hip"]), nm, p, f, aura[i]))
    for _, nm, p, f, au in sorted(ps, key=lambda x: -x[0]):
        fighter(st, cam, nm, p, "smug" if nm == "EGO" else "determined", cam.facing(0.0 if f == 1 else math.pi), t, au)
    ring(st, cam, t, NEON.get(pair[0], (255, 60, 70)), front=True)
    im = post(st.resize((W, H), Image.LANCZOS))
    d = ImageDraw.Draw(im)
    for _, nm, p, f, au in ps:
        sp = cam.pose(p)
        hx, hy = sp["head"]
        tw = 26 * len(nm) + 30
        d.rounded_rectangle((hx - tw / 2, hy - 150, hx + tw / 2, hy - 104), 10, fill=(10, 10, 16, 230), outline=NEON.get(nm, (255, 255, 255)) + (255,), width=3)
        PW.spaced(d, hx, hy - 144, nm, font("InterDisplay-Bold.otf", 30), (255, 255, 255, 255), 3)
    PW.spaced(d, W / 2, 1640, score, font("InterDisplay-Bold.otf", 120), (255, 255, 255, 255), 8)
    PW.spaced(d, W / 2, 1790, "100% POWER.", font("InterDisplay-Bold.otf", 52), (255, 90, 90, 255), 6)
    return im


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "rooftop"), exist_ok=True)
    a = look(PCam((0, DECK + 120, 0), 0.35, 0.2, 1350, 1500, W, H, 0.5), 1.0)
    b = look(PCam((0, DECK + 130, 0), -0.6, 0.08, 900, 1500, W, H, 0.5), 2.3, aura=(1.0, 0.8))
    sheet = Image.new("RGB", (1080, 960))
    sheet.paste(a.convert("RGB").resize((540, 960), Image.LANCZOS), (0, 0))
    sheet.paste(b.convert("RGB").resize((540, 960), Image.LANCZOS), (540, 0))
    p = os.path.join(here, "rooftop", "look.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
