#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - 3. THE SEA. WAITING vs TRYING, spear fishing from a rock at night.
TRYING strikes from frame 0 (CMU 79_01: raise behind the head, strike down), misses, misses, a time-lapse of strikes,
the 20th comes up with a fish. WAITING holds the spear up and lets every fish swim by: "NOT YET." "NOT THIS ONE."

    python3 stick/sea.py --stills [t ...]   -> stick/sea/stills.png
    python3 stick/sea.py stick/sea.mp4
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
import race as R  # noqa
from compare import ell, line, rrect, poly, place, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import glow_text  # noqa
from paths4 import draw_person  # noqa

FPS, SR = 30, 44100
CHOP = "079/79_01"
C_A, C_B, C_HIT = 1.6, 3.5, 3.0       # raise behind the head -> strike -> hands at the bottom
SC = S * 1.4
LANES = [("WAITING", 860), ("TRYING", 1600)]
DEPTH = 200
X = 300                                # hip
EDGE = X + 70                          # rock edge; water beyond
SPEAR = 200
SLOW = [(0.1, 1.0), (1.15, 2.05), (2.2, 3.1)]
T_L0, T_L1 = 3.2, 4.8
LAST = (4.9, 5.8)
N_LAPSE = 8
DUR = 7.4
NF = int(round(DUR * FPS))


def strikes():
    out = list(SLOW)
    step = (T_L1 - T_L0) / N_LAPSE
    out += [(T_L0 + i * step, T_L0 + (i + 1) * step) for i in range(N_LAPSE)]
    return out + [LAST]


STR = strikes()


def hit_time(a, b):
    return a + (b - a) * (C_HIT - C_A) / (C_B - C_A)


def tries(t):
    n = sum(1 for a, b in STR[:3] if t >= hit_time(a, b))
    if t >= T_L0:
        n = 3 + int(16 * clamp((t - T_L0) / (T_L1 - T_L0)))
    if t >= hit_time(*LAST):
        n = 20
    return n


def thrower_ct(t):
    for a, b in STR:
        if a <= t < b:
            return C_A + (C_B - C_A) * (t - a) / (b - a)
    if t >= LAST[1]:        # pulls it up out of the water, then holds it high
        v = t - LAST[1]
        return lerp(C_B, 2.82, smooth(clamp(v / 0.7)))
    return C_A


def waiter_ct(t):
    return 3.62 + 0.05 * math.sin(t * 2.6)      # leans over the water, spear ready... never strikes


def spear_line(p):
    hx = (p["hl"][0] + p["hr"][0]) / 2
    hy = (p["hl"][1] + p["hr"][1]) / 2
    nx, ny = p["neck"]
    dx, dy = hx - nx, hy - ny
    L = math.hypot(dx, dy) or 1.0
    dx, dy = dx / L, dy / L
    z = SC / S
    return (hx - dx * 60 * z, hy - dy * 60 * z), (hx + dx * SPEAR * z, hy + dy * SPEAR * z), (dx, dy)


def spear(d, p):
    a, b, (dx, dy) = spear_line(p)
    line(d, [a, b], (170, 120, 70, 255), 7)
    nx_, ny_ = -dy, dx
    poly(d, [(b[0] + dx * 34, b[1] + dy * 34), (b[0] + nx_ * 9, b[1] + ny_ * 9), (b[0] - nx_ * 9, b[1] - ny_ * 9)], (210, 214, 224, 255))
    return b


def fish(d, x, y, s=1.0, f=1, col=(230, 140, 60)):
    ell(d, x, y, 34 * s, 14 * s, col + (255,))
    poly(d, [(x - f * 30 * s, y), (x - f * 54 * s, y - 16 * s), (x - f * 54 * s, y + 16 * s)], col + (255,))
    ell(d, x + f * 20 * s, y - 3 * s, 3.5 * s, 3.5 * s, (20, 20, 24, 255))


def water(d, fl, t):
    top = fl + 2
    for j in range(10):
        y0 = top + j * DEPTH / 10
        c = (int(lerp(30, 8, j / 9)), int(lerp(80, 20, j / 9)), int(lerp(140, 48, j / 9)))
        d.rectangle((0, y0 * K, W * K, (y0 + DEPTH / 10 + 1) * K), c + (255,))
    pts = [(x, top + 4 * math.sin(x / 40 + t * 4)) for x in range(0, W + 20, 20)]
    line(d, pts, (150, 200, 245, 255), 4)
    for j in range(7):
        y = top + 12 + j * 24
        w_ = 70 - j * 5 + 14 * math.sin(t * 6 + j)
        line(d, [(860 - w_, y), (860 + w_, y)], (240, 236, 200, 130 - j * 12), 4)
    # the rock he stands on
    poly(d, [(0, fl), (EDGE, fl), (EDGE + 30, fl + 80), (EDGE + 10, fl + DEPTH), (0, fl + DEPTH)], (64, 64, 74, 255))
    line(d, [(0, fl), (EDGE, fl)], (100, 100, 112, 255), 6)


def splash(d, x, y, tau, col=(180, 210, 240)):
    if 0 <= tau < 0.5:
        rr = np.random.default_rng(int(x * 10 + y))
        for _ in range(12):
            vx, vy = rr.uniform(-200, 200), rr.uniform(-420, -160)
            px, py = x + vx * tau, y + vy * tau + 1300 * tau * tau
            if py < y + 10:
                ell(d, px, py, 4, 4, col + (int(230 * (1 - tau / 0.5)),))


def fish_school(d, fl, t, seed, skip_near=None):
    rr = np.random.default_rng(seed)
    for k in range(4):
        sp = rr.uniform(90, 170)
        y = fl + 50 + rr.uniform(0, 110)
        x = ((rr.uniform(0, W) + t * sp) % (W - EDGE + 200)) + EDGE - 60
        fish(d, x, y, rr.uniform(0.8, 1.1), 1, (220, 130, 60) if k % 2 else (200, 170, 80))


def frame(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), (7, 10, 22, 255))
    rng = np.random.default_rng(5)
    for _ in range(70):
        ell(d, rng.uniform(0, W), rng.uniform(0, H), 1.6, 1.6, (200, 210, 240, 120))
    ell(d, 860, 150, 46, 46, (236, 232, 210, 255))
    for idx, (lab, fl) in enumerate(LANES):
        water(d, fl, t)
        fish_school(d, fl, t, 3 + idx)
    # WAITING
    fl = LANES[0][1]
    p = clip(CHOP).pts(waiter_ct(t), x0=0, floor=fl, scale=SC, x_lock=X)
    if t > 6.0:        # gives up: lowers it
        q = clip(CHOP).pts(3.9, x0=0, floor=fl, scale=SC, x_lock=X)
        p = blend(p, q, smooth(clamp((t - 6.0) / 0.6)))
    spear(d, p)
    draw_person(st, p, "OVERTHINKER", SC, "sad" if t > 5.8 else "nervous", t, None, facing=1)
    # a fish swims right under him, twice
    for t0 in (1.3, 3.8):
        v = t - t0
        if 0 <= v < 1.6:
            fish(d, lerp(EDGE - 20, W + 80, v / 1.6), fl + 70, 1.2, 1, (240, 150, 60))
    # TRYING
    fl = LANES[1][1]
    q = clip(CHOP).pts(thrower_ct(t), x0=0, floor=fl, scale=SC, x_lock=X)
    d = ImageDraw.Draw(st)
    tip = spear(d, q)
    for i, (a, b) in enumerate(STR):
        ht = hit_time(a, b)
        sx, sy = spear_line(clip(CHOP).pts(C_HIT, x0=0, floor=fl, scale=SC, x_lock=X))[1][0], fl
        splash(d, sx, fl, t - ht)
        if i < len(STR) - 1 and 0 <= t - ht < 0.6:      # the fish darts away
            v = t - ht
            fish(d, sx + 40 + 500 * v, fl + 70 + 40 * v, 1.0, 1, (220, 130, 60))
    if t >= hit_time(*LAST):     # on the spear
        a, b, (dx, dy) = spear_line(q)
        fish(d, b[0] - dx * 10, b[1] - dy * 10 + 6 * math.sin(t * 30), 1.25, 1, (255, 170, 60))
    draw_person(st, q, "DOER", SC, "happy" if t >= LAST[1] + 0.2 else "determined", t, None, facing=1)
    img.alpha_composite(st.resize((W, H), Image.LANCZOS))
    if T_L0 <= t < T_L1 and int(t * 14) % 2 == 0:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle((0, LANES[0][1] + 60, W, H), (255, 255, 255, 22))
        img.alpha_composite(ov)
    dd = ImageDraw.Draw(img)
    for idx, (lab, fl) in enumerate(LANES):
        PW.spaced(dd, 300, fl - 540, lab, font("InterDisplay-Bold.otf", 52), ((150, 190, 240) if idx == 0 else (246, 200, 90)) + (255,), 6)
        PW.spaced(dd, 790, fl - 580, "TRIES", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    glow_text(img, 790, LANES[0][1] - 550, "0", 84, (200, 204, 214))
    n = tries(t)
    glow_text(img, 790, LANES[1][1] - 550, str(n), 84, GOLD if t >= hit_time(*LAST) else (246, 246, 250))
    R.bubble(img, t, 1.4, 2.8, "NOT YET.", 230, (LANES[0][1] - 400) / 2, size=34)
    R.bubble(img, t, 3.9, 5.4, "NOT THIS ONE.", 230, (LANES[0][1] - 400) / 2, size=34)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track("Undaunted.mp3", 40.0, DUR), 0.0, 1.2, fin=0.02, fout=0.6)
    for a, b in STR:
        mix_in(out, noise(0.3, 5, lo=300, hi=6000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.003, 0.2), hit_time(a, b), 0.3, 0.0)
    for i, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.6, (1, 2), a=0.002, d=0.5), hit_time(*LAST) + 0.4 + i * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "sea"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 0.6, 0.75, 2.0, 4.0, 5.5, 6.8]
        sheet = Image.new("RGB", (300 * len(ts), 533))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((300, 533), Image.LANCZOS), (j * 300, 0))
        p = os.path.join(here, "sea", "stills.png")
        sheet.save(p)
        print(p, DUR)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)


if __name__ == "__main__":
    main()
