#!/usr/bin/env python3
"""Look test for the hurdles race (not the final engine): the track race frame + rain, a wet track with the
floodlights reflected, hurdles with words, new names, a cold grade.  python3 stick/hurdle_mock.py -> stick/hurdles/look.png"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import track as T  # noqa
from compare import line, rrect, ell, K, W, H  # noqa
from perfect_wave import font  # noqa
import perfect_wave as PW  # noqa

NAMES = {"LUCK": "COMFORT", "TALENT": "DOUBT", "MOTIVATION": "FEAR", "EGO": "EXCUSES", "DISCIPLINE": "COURAGE"}
WORDS = ["REJECTION", "FAILURE", "DOUBT"]
_sp = PW.spaced


def spaced(d, x, y, s, f, col, sp=0):
    return _sp(d, x, y, NAMES.get(s, s), f, col, sp)


T.PW.spaced = spaced
_stadium = T.stadium


def stadium(st, d, s, c):
    top = _stadium(st, d, s, c)
    z = c[2]
    d = ImageDraw.Draw(st)
    # wet track: darker, glossy, floodlights reflected as long streaks
    ov = Image.new("RGBA", st.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rectangle((0, top * K, W * K, H * K), (10, 16, 40, 110))
    for i in range(-2, 4):
        sx = 540 + (i * 900 - (c[0] * 0.15) % 900) * 0.6
        od.rectangle(((sx - 30) * K, top * K, (sx + 30) * K, (top + 700) * K), (200, 220, 255, 50))
    st.alpha_composite(ov.filter(ImageFilter.GaussianBlur(14 * K)))
    d = ImageDraw.Draw(st)
    # hurdles in every lane, every 900 px
    x0 = int((c[0] - 800 / z) // 900) * 900
    for wx in range(x0, int(c[0] + 800 / z) + 900, 900):
        if wx < 600:
            continue
        word = WORDS[(wx // 900) % 3]
        for lane in range(5):
            cxs, gy = T.to_screen(wx + lane * 30, lane * T.LANE_GAP, c)
            k = 0.84 + 0.05 * lane
            hw, hh, bh = 70 * z * k, 100 * z * k, 30 * z * k
            for sx in (cxs - hw + 8 * z, cxs + hw - 8 * z):
                line(d, [(sx, gy), (sx, gy - hh)], (200, 200, 210, 255), 5 * z)
                line(d, [(sx - 14 * z, gy), (sx + 14 * z, gy)], (200, 200, 210, 255), 5 * z)
            rrect(d, (cxs - hw, gy - hh - bh, cxs + hw, gy - hh), 4, (240, 240, 244, 255))
            for j in range(4):
                if j % 2 == 0:
                    rrect(d, (cxs - hw + j * hw / 2, gy - hh - bh, cxs - hw + (j + 1) * hw / 2, gy - hh), 2, (214, 40, 40, 255))
            if lane == 4:
                PW.spaced(d, cxs * K, (gy - hh - bh - 46 * z) * K, word,
                          font("InterDisplay-Bold.otf", int(28 * z * K)), (255, 214, 120, 255), 3 * K)
    return top


T.stadium = stadium


def rain(im, seed):
    rng = np.random.default_rng(seed)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(420):
        x, y = rng.uniform(-100, W), rng.uniform(0, H)
        L = rng.uniform(30, 70)
        d.line([(x, y), (x + L * 0.25, y + L)], fill=(190, 210, 255, int(rng.uniform(60, 130))), width=2)
    im.alpha_composite(ov)
    a = np.asarray(im.convert("RGB"), np.float32)
    a = a * np.array([0.86, 0.94, 1.08]) + np.array([0, 4, 14])     # cold grade
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "hurdles"), exist_ok=True)
    ts = [T.video_of(4.2), T.video_of(T.S_HIT + 0.35), T.video_of(T.S_LAUGH0 + 0.6)]
    ims = [rain(Image.fromarray(T.frame(t)).convert("RGBA"), j) for j, t in enumerate(ts)]
    sheet = Image.new("RGB", (540 * 3, 960))
    for j, im in enumerate(ims):
        sheet.paste(im.convert("RGB").resize((540, 960), Image.LANCZOS), (j * 540, 0))
    p = os.path.join(here, "hurdles", "look.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
