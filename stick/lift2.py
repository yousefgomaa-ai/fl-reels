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
