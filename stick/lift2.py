#!/usr/bin/env python3
"""WHO IS ??? in the reference's style: a dark stage, overhead spotlights, wooden platforms, the camera straight on
and close (one big lifter at a time), thick outlines. Same story and motion as lift.py; only the look changes.
    python3 stick/lift2.py --stills [t ...]   -> stick/lift/stills2.png
    python3 stick/lift2.py stick/who-is-it.mp4
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lift as L  # noqa
import rooftop as RT  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, lerp, smooth  # noqa

_BG = {}


def stage(st, cam, t):
    """flat dark stage: back wall with soft vertical bands, grey spotlight cones from the top, a dark floor"""
    if "bg" not in _BG:
        a = np.zeros((H, W, 3), np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        a[:] = 18
        a += 10 * np.cos(xx / 70.0)[..., None] * (yy < 1180)[..., None] * 0.6          # curtain folds
        a *= (0.55 + 0.45 * np.exp(-((xx - 540) / 620) ** 2))[..., None]
        floor = yy >= 1180
        a[floor] = (12 + 10 * np.exp(-((yy[floor] - 1180) / 300))).reshape(-1, 1)
        a[(yy >= 1176) & (yy < 1184)] = 34
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for cx in (130, 400, 680, 950):           # spotlight cones
            gd.polygon([(cx - 30, 0), (cx + 30, 0), (cx + 190, 1180), (cx - 190, 1180)], fill=(150, 150, 165, 38))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(26)))
        _BG["bg"] = im.resize((W * K, H * K), Image.BILINEAR)
    st.alpha_composite(_BG["bg"])


def no_bb(*a, **k):
    pass


def platforms(st, cam, s):
    d = ImageDraw.Draw(st)
    for nm in L.ORDER:
        x = L.LIFTERS[nm][0]
        P = cam.pt
        pts_top = [P((x - 105, 8, -75)), P((x + 105, 8, -75)), P((x + 105, 8, 75)), P((x - 105, 8, 75))]
        front = [P((x - 105, 8, -75)), P((x + 105, 8, -75)), P((x + 105, -4, -75)), P((x - 105, -4, -75))]
        poly(d, front, (44, 30, 22, 255))
        poly(d, pts_top, (92, 64, 44, 255))
        for k in range(1, 5):                      # planks
            zz = -75 + k * 30
            line(d, [P((x - 105, 8, zz)), P((x + 105, 8, zz))], (70, 48, 32, 255), 2)
        line(d, pts_top + [pts_top[0]], (8, 8, 10, 255), 4)
        line(d, front + [front[0]], (8, 8, 10, 255), 4)


def spot(st, cam, x, amt, col=(255, 245, 230)):
    if amt <= 0:
        return
    q = 4
    g = Image.new("RGBA", (st.size[0] // q, st.size[1] // q), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    bx, by = cam.pt((x, 0, 0))
    sz = cam.scale_at((x, 0, 0))
    k = K / q
    gd.polygon([((bx - 40 * sz) * k, 0), ((bx + 40 * sz) * k, 0), ((bx + 200 * sz) * k, by * k), ((bx - 200 * sz) * k, by * k)],
               col + (int(34 * min(1.5, amt)),))
    gd.ellipse(((bx - 200 * sz) * k, (by - 34 * sz) * k, (bx + 200 * sz) * k, (by + 34 * sz) * k), col + (int(60 * min(1.5, amt)),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * k)).resize(st.size, Image.BILINEAR))


def haze(st, cam, t):
    pass


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = np.clip(0.35 + 0.8 * np.exp(-(((_xx - 540) / 620) ** 2 + ((_yy - 950) / 900) ** 2)), 0, 1)[..., None]


def post(im):
    a = np.asarray(im.convert("RGB"), np.float32)
    small = Image.fromarray(np.clip((a - 170) * 2.0, 0, 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    a = a + np.asarray(small.filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BILINEAR), np.float32) * 0.35
    a *= VIG
    a += np.random.default_rng(1).normal(0, 3, a.shape[:2])[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def shot_target(sh, s):
    """straight-on, close: one lifter fills the frame"""
    if sh == "wide":
        return (0.0, 175, 0.0), 1600, 0.0
    if sh == "end":
        return (L.LIFTERS["???"][0], 200, 0.0), 560, 0.0
    if isinstance(sh, tuple):
        xs = [L.LIFTERS[n][0] for n in sh]
        return (sum(xs) / 2, 185, 0.0), 900, 0.0
    return (L.LIFTERS[sh][0], 200, 0.0), 520, 0.0


# swap the look in
L.RT.sky_and_city = stage
L.RT.billboards = no_bb
L.RT.smoke = haze
L.RT.post = post
L.roof = platforms
L.spotlight = spot
L.shot_target = shot_target
_cam = L.camera


def camera(s):
    cam, shake = _cam(s)
    from orbit3d import PCam
    # keep the camera straight on, a touch above; only a gentle 3/4 drift (plates read as discs)
    tgt = tuple(cam.C + cam.fw * 0)  # unused
    return cam, shake


L.camera = camera

# ---- a plate falls from above onto each sleeve (replaces the round light-blue flash) ----
FALL = 0.36            # seconds of free fall before the slam
_NOW = [0.0]
_fs = L.frame_story


def frame_story(s):
    _NOW[0] = s
    return _fs(s)


def drop_plate(st, cam, x, y, z, tau):
    if not (-FALL <= tau < 0.3):
        return
    w = L.wstep(_NOW[0] - tau)                    # the weight once this plate is on
    n = 1 + int((w - 60) / 35)
    k = n - 1
    while k > 0 and 0.6 + k * 0.07 > 0.97:
        k -= 1
    r = 50 - 3 * k
    sz = cam.scale_at((x, y, z))
    d = ImageDraw.Draw(st)
    for side in (-1, 1):
        xp = x + side * (0.6 + k * 0.07) * 130
        if tau < 0:                               # falling (gravity): motion-blur ghosts trail above it
            u = (tau + FALL) / FALL
            fy = lambda uu: y + 300 * (1 - uu * uu)          # noqa
            for gk, ga in ((3, 40), (2, 70), (1, 110)):
                uu = max(0.0, u - gk * 0.06)
                g = RT.glow_layer(st.size)
                L.plate(ImageDraw.Draw(g), cam, xp, fy(uu), z, r, 8, (44, 116, 245), side)
                arr = np.asarray(g).copy()
                arr[..., 3] = (arr[..., 3].astype(np.float32) * ga / 255).astype(np.uint8)
                st.alpha_composite(Image.fromarray(arr))
            L.plate(d, cam, xp, fy(u), z, r, 8, (44, 116, 245), side)
        else:                                     # the slam: a flat shockwave ring on the sleeve + sparks
            a = 1 - tau / 0.3
            cx, cy = cam.pt((xp, y, z))
            g = RT.glow_layer(st.size)
            gd = ImageDraw.Draw(g)
            if tau < 0.12:                        # the plate's rim flashes white for a beat
                rim = L._ring(cam, xp, y, z, r * 1.02)
                gd.line([(px_ * K, py_ * K) for px_, py_ in rim + [rim[0]]], fill=(255, 255, 255, int(255 * (1 - tau / 0.12))),
                        width=int(5 * sz * K))
            rng = np.random.default_rng(abs(int(xp)) + 7)
            for q in range(12):                   # hot sparks out of the contact
                ang = rng.uniform(-math.pi, 0)
                sp_ = rng.uniform(140, 320)
                px = cx + math.cos(ang) * sp_ * tau * sz
                py = cy + (math.sin(ang) * sp_ * tau + 900 * tau * tau) * sz
                L_ = 14 * sz * a
                gd.line([(px * K, py * K), ((px - math.cos(ang) * L_) * K, (py - math.sin(ang) * L_) * K)],
                        fill=(255, 220, 150, int(255 * a)), width=int(3 * K))
            st.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * K)))
            st.alpha_composite(g)


def scarf(st, sp, z, t):
    """???'s red scarf: a wrap round the neck and two tails fluttering out to the side"""
    d = ImageDraw.Draw(st)
    nx, ny = sp["neck"]
    hx, hy = sp["head"]
    cx, cy = nx, ny + 4 * z
    red, dark = (215, 30, 38, 255), (120, 10, 18, 255)
    for k, (ln, ph) in enumerate(((125, 0.0), (100, 1.3))):
        pts_t, pts_b = [], []
        for j in range(13):
            v = j / 12
            px = cx + 10 * z + v * ln * z
            wave = (10 + 16 * v) * z * math.sin(t * 11 - v * 7 + ph)
            py = cy + 6 * z + v * (40 + 14 * k) * z + wave
            wdt = (13 - 4 * v) * z
            pts_t.append((px, py - wdt / 2))
            pts_b.append((px, py + wdt / 2))
        poly(d, pts_t + pts_b[::-1], (dark if k else red))
        line(d, pts_t + pts_b[::-1] + [pts_t[0]], (12, 8, 10, 255), 3)
        for j in (11, 12):                        # frayed ends
            line(d, [pts_t[j], (pts_t[j][0] + 9 * z, pts_t[j][1] + 3 * z)], dark, 2)
    ell(d, cx, cy, 19 * z, 9 * z, (12, 8, 10, 255))
    ell(d, cx, cy, 16.5 * z, 6.5 * z, red)
    line(d, [(cx - 16 * z, cy - 1 * z), (cx + 14 * z, cy - 4 * z)], (255, 120, 120, 200), 2)


_lf = L.lifter


def lifter(st, cam, nm, p, expr, t, *a, **k):
    sp, sc = _lf(st, cam, nm, p, expr, t, *a, **k)
    if nm == "???" and sc:
        scarf(st, sp, sc / L.S, t)
    return sp, sc


_camf = L.camera


def camera2(s):
    cam, shake = _camf(s)
    for a_ in L.ADDS:                             # a short kick on each slam
        if 0 <= s - a_ < 0.12:
            shake = max(shake, 0.5 * (1 - (s - a_) / 0.12))
    return cam, shake


L.lifter = lifter


# ---- athletic bodies instead of plain sticks: a V-shaped torso, tapered muscular limbs, shoulders, an oval head ----
import compare as C  # noqa


def _cap(md, Q, a, b, ra, rb):
    (ax, ay), (bx, by) = Q(a), Q(b)
    dx, dy = bx - ax, by - ay
    n = math.hypot(dx, dy) or 1.0
    px, py = -dy / n, dx / n
    md.polygon([(ax + px * ra, ay + py * ra), (bx + px * rb, by + py * rb), (bx - px * rb, by - py * rb), (ax - px * ra, ay - py * ra)], fill=255)
    md.ellipse([ax - ra, ay - ra, ax + ra, ay + ra], fill=255)
    md.ellipse([bx - rb, by - rb, bx + rb, by + rb], fill=255)


def figure2(layer, pts, s, light=(-0.6, -0.8), body=C.BODY, alpha=1.0, blur=0.0, **_):
    hr = 30 * s
    xs = [p[0] for p in pts.values()]
    ys = [p[1] for p in pts.values()]
    pad = hr + 40 * s + 20
    x0, y0 = int(min(xs) - pad), int(min(ys) - pad)
    x1, y1 = int(max(xs) + pad), int(max(ys) + pad)
    w2, h2 = (x1 - x0) * K, (y1 - y0) * K
    if w2 <= 4 or h2 <= 4:
        return
    m = Image.new("L", (w2, h2), 0)
    md = ImageDraw.Draw(m)

    def Q(p):
        return ((p[0] - x0) * K, (p[1] - y0) * K)
    k = s * K
    lw = 15 * k                                  # half-width: a thick, even limb (the reference look, a bit stronger)
    for b0, b1 in (("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr")):
        _cap(md, Q, pts[b0], pts[b1], lw, lw)
    _cap(md, Q, pts["neck"], pts["hip"], 16.5 * k, 16.5 * k)
    (nx, ny), (hx, hy) = Q(pts["neck"]), Q(pts["hip"])
    (qx, qy) = Q(pts["head"])
    hr2 = 36 * s
    hm = Image.new("L", (w2, h2), 0)
    ImageDraw.Draw(hm).ellipse([qx - hr2 * K, qy - hr2 * K, qx + hr2 * K, qy + hr2 * K], fill=255)
    def shade(m):
        a = np.asarray(m, np.float32) / 255
        dd = 9 * s * K
        lx, ly = light
        toward = C._shift(a, -lx * dd, -ly * dd)
        away = C._shift(a, lx * dd, ly * dd)
        shadow = Image.fromarray((a * (1 - away) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5 * s * K))
        rim = Image.fromarray((a * (1 - toward) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5 * s * K))
        sh = np.asarray(shadow, np.float32)[..., None] / 255
        rm = np.asarray(rim, np.float32)[..., None] / 255
        yy = np.linspace(0, 1, h2, dtype=np.float32)[:, None, None]
        col = np.array(body, np.float32)[None, None, :] * (1.06 - 0.18 * yy)
        col = col * (1 - 0.55 * sh) + 44 * rm
        rgb = np.clip(col * np.ones((h2, w2, 1), np.float32), 0, 255).astype(np.uint8)
        fig = Image.fromarray(rgb, "RGB").convert("RGBA")
        fig.putalpha(m)
        o = Image.new("RGBA", m.size, C.INK + (255,))
        o.putalpha(m.filter(ImageFilter.MaxFilter(int(2.4 * s * K) * 2 + 1)))
        o.alpha_composite(fig)
        return o
    o = shade(m)
    o.alpha_composite(shade(hm))
    g = Image.new("RGBA", m.size, (0, 0, 0, 0))   # glossy highlight on the head
    gx, gy = qx + hr2 * 0.38 * K, qy - hr2 * 0.42 * K
    ImageDraw.Draw(g).ellipse([gx - hr2 * 0.3 * K, gy - hr2 * 0.22 * K, gx + hr2 * 0.3 * K, gy + hr2 * 0.22 * K], fill=(255, 255, 255, 140))
    o.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * k)))
    if blur > 0:
        o = o.filter(ImageFilter.GaussianBlur(blur * K))
    if alpha < 0.999:
        o.putalpha(o.split()[3].point(lambda v: int(v * alpha)))
    layer.alpha_composite(o, (x0 * K, y0 * K))


L.figure = figure2


# ---- the tremble: fast, uneven shaking of every part (not one smooth sway), growing with the strain ----
def _jit(s, seed):
    return (math.sin(s * 71 + seed) * 0.5 + math.sin(s * 113 + seed * 2.3) * 0.3 + math.sin(s * 167 + seed * 3.7) * 0.2)


def hold2(nm, s, x):
    st_ = L.strain(nm, s)
    A = (1.0 + 11.0 * st_ ** 1.4) if nm != "???" else 0.5
    sd = x * 0.013
    p = L.pose3(L.SQ, 31.9 + 0.5 * st_, (x, 0.0), L.FACE, L.S)
    low = min(p["fl"][1], p["fr"][1])
    p = {j: q - np.array([0, low - 4, 0]) for j, q in p.items()}
    for j, dx in (("kl", -24), ("fl", -30), ("kr", 24), ("fr", 30)):
        p[j] = p[j] + np.array([dx * L.S, 0, 0])
    for j, sg in (("kl", 1), ("kr", -1)):          # knees knock in and out
        p[j] = p[j] + np.array([sg * 0.7 * A * _jit(s, sd + 5 + sg), 0.25 * A * _jit(s, sd + 9 + sg), 0])
    p["hip"] = p["hip"] + np.array([0.35 * A * _jit(s, sd + 1), 0.3 * A * _jit(s, sd + 2), 0])
    hip = p["hip"]
    tx = A * _jit(s, sd + 3)
    neck = hip + np.array([0.5 * tx, 104 * L.S + 0.4 * A * _jit(s, sd + 4), 0])
    p["neck"] = neck
    p["head"] = neck + np.array([0.6 * tx + 0.4 * A * _jit(s, sd + 6), 44 * L.S + 0.3 * A * _jit(s, sd + 7), -4])
    up_ = 128 * L.S * (1 - 0.12 * st_)
    by = 1.0 * A * _jit(s, sd + 8)                 # the bar bobs up and down
    bar_y = neck[1] + up_ + by
    tr = tx
    for side, sx in (("l", -1), ("r", 1)):
        hand = np.array([x + sx * 52 * L.S + tr, bar_y + sx * 0.5 * A * _jit(s, sd + 10), -6.0])
        p["h" + side] = hand
        e2 = L.ik((neck[0], -neck[1]), (hand[0], -hand[1]), 68 * L.S, 66 * L.S, -sx)
        p["e" + side] = np.array([e2[0] + sx * 0.6 * A * _jit(s, sd + 12 + sx), -e2[1], -3.0])
    return p, bar_y, tr


L.hold = hold2
L.camera = camera2


L.frame_story = frame_story
L.flash = drop_plate
_au = L.audio


def audio():
    out = _au()
    for a_ in L.ADDS:                             # a whoosh as each plate falls
        n = int(FALL * L.SR)
        at = L.v_of(a_ - FALL)
        w = L.noise(FALL, 3, lo=300, hi=4000)[:n] * np.linspace(0, 1, n) ** 2
        L.mix_in(out, w, at, 0.18, 0.0)
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


L.audio = audio


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.8, 3.0, 5.0, 8.0, 10.9, 14.8, 16.4, 21.5, 24.0, 27.7, 31.0, 35.5]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(L.frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "lift", "stills2.png")
        sheet.save(p)
        print(p)
        return
    sys.argv = [sys.argv[0], sys.argv[1]]
    L.main()


if __name__ == "__main__":
    main()
