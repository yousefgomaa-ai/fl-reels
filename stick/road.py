#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - 5. THE ROAD. WAITING vs WALKING. The same long road to the same mountain.
WALKING walks from frame 0 (CMU 07_01) - posts and trees pass, days and nights fly by (DAYS 0 -> 365), the mountain
grows; at 365 he is on the summit at sunrise. WAITING sits by the road on his suitcase (CMU 13_04), phone, rain:
"WHEN I'M READY." ... "MAYBE NEXT YEAR." - the mountain never gets closer.

    python3 stick/road.py --stills [t ...]   -> stick/road/stills.png
    python3 stick/road.py stick/road.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, rrect, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import glow_text, whip  # noqa
from paths4 import draw_person, HAPPY  # noqa

FPS, SR = 30, 44100
WALK, SIT = "007/07_01", "013/13_04"
SC = S * 1.35
LANES = [("WAITING", 880), ("WALKING", 1600)]
X = 380
RATE = 1.15
SPEED = 190 * RATE * SC                # ground speed of the walk, px/s
T_TOP = 5.9
DUR = 7.6
NF = int(round(DUR * FPS))


def days(t):
    return min(365, int(365 * (clamp(t / T_TOP) ** 1.3)))


def sky_col(t, lane):
    if lane == 0:
        return (7, 10, 22)
    if t >= T_TOP:
        return (230, 140, 90)
    ph = (t * 2.2) % 1.0                 # day / night flying by
    a = 0.5 + 0.5 * math.cos(ph * 2 * math.pi)
    return (int(lerp(8, 70, a)), int(lerp(11, 110, a)), int(lerp(24, 170, a)))


def mountain(d, fl, s, cx=780, col=(40, 44, 64), snow=True):
    h = 120 * s
    poly(d, [(cx - 260 * s, fl - 60), (cx, fl - 60 - h * 2.2), (cx + 260 * s, fl - 60)], col + (255,))
    if snow:
        poly(d, [(cx - 60 * s, fl - 60 - h * 1.7), (cx, fl - 60 - h * 2.2), (cx + 60 * s, fl - 60 - h * 1.7)], (230, 234, 244, 255))


def lane_bg(d, idx, fl, t):
    c = sky_col(t, idx)
    d.rectangle((0, (fl - 640) * K, W * K, (fl + 40) * K), c + (255,))
    rng = np.random.default_rng(5 + idx)
    if idx == 0 or (0.5 + 0.5 * math.cos(((t * 2.2) % 1.0) * 2 * math.pi)) < 0.5:
        for _ in range(40):
            ell(d, rng.uniform(0, W), fl - 640 + rng.uniform(0, 520), 1.5, 1.5, (200, 210, 240, 120))
    s = 0.35 if idx == 0 else lerp(0.35, 1.5, smooth(clamp(t / T_TOP)))
    mountain(d, fl, s)
    # road
    d.rectangle((0, (fl - 60) * K, W * K, (fl + 40) * K), (40, 42, 46, 255))
    off = 0.0 if idx == 0 else (t * SPEED)
    for k in range(-1, 14):
        x = k * 120 - (off % 120)
        line(d, [(x, fl - 10), (x + 60, fl - 10)], (220, 210, 150, 200), 5)
    for k in range(-1, 5):                # posts / trees passing by
        x = k * 330 - (off * 1.4 % 330)
        line(d, [(x, fl - 60), (x, fl - 230)], (70, 60, 50, 255), 10)
        ell(d, x, fl - 260, 60, 50, (30, 70, 46, 255))
    d.rectangle((0, (fl + 40) * K, W * K, (fl + 70) * K), (24, 30, 26, 255))


def rain(d, fl, t):
    if t < 3.0:
        return
    a = smooth(clamp((t - 3.0) / 0.6))
    rng = np.random.default_rng(int(t * 30))
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(fl - 640, fl)
        line(d, [(x, y), (x - 8, y + 30)], (150, 170, 210, int(140 * a)), 2)


def summit(st, d, fl, v):
    for j in range(20):
        y0 = fl - 640 + j * 36
        c = (int(lerp(40, 245, j / 19)), int(lerp(30, 150, j / 19)), int(lerp(80, 96, j / 19)))
        d.rectangle((0, y0 * K, W * K, (y0 + 37) * K), c + (255,))
    ell(d, 830, fl - 250, 110, 110, (255, 220, 140, 255))
    for k in range(3):
        poly(d, [(k * 420 - 200, fl + 70), (k * 420 + 60, fl - 120 - 30 * k), (k * 420 + 320, fl + 70)], (120, 80, 90, 255))
    poly(d, [(80, fl + 70), (X + 20, fl - 40), (W - 120, fl + 70)], (60, 46, 56, 255))
    line(d, [(X + 140, fl - 40), (X + 140, fl - 300)], (220, 220, 230, 255), 5)
    poly(d, [(X + 140, fl - 300), (X + 230, fl - 278), (X + 140, fl - 256)], (214, 44, 44, 255))


def frame(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), (6, 8, 16, 255))
    # WAITING
    fl = LANES[0][1]
    lane_bg(d, 0, fl, t)
    ct = 2.0 + min(t, 1.4) * 1.3 if t < 1.4 else 3.8 + (t - 1.4) * 0.5
    p = clip(SIT).pts(ct, x0=0, floor=fl, scale=SC, x_lock=X)
    lift = (fl - 66) - (p["hip"][1] + 10 * SC / S)
    if t > 0.9:
        p = {j: (x, y + lift * smooth(clamp((t - 0.9) / 0.4)) * 0) for j, (x, y) in p.items()}
    if t > 0.5:      # the suitcase he sits on, under his hips
        sy = p["hip"][1] + 14 * SC / S
        rrect(d, (X - 90, sy, X + 40, fl - 4), 8, (120, 70, 50, 255))
        rrect(d, (X - 45, sy - 14, X - 5, sy), 4, (60, 40, 30, 255))
    else:
        sy = clip(SIT).pts(4.0, x0=0, floor=fl, scale=SC, x_lock=X)["hip"][1] + 14 * SC / S
        rrect(d, (X - 90, sy, X + 40, fl - 4), 8, (120, 70, 50, 255))
        rrect(d, (X - 45, sy - 14, X - 5, sy), 4, (60, 40, 30, 255))
    draw_person(st, p, "OVERTHINKER", SC, "sad" if t > 3.4 else "nervous", t, "phone" if t > 1.4 else None, facing=1)
    d = ImageDraw.Draw(st)
    rain(d, fl, t)
    # WALKING
    fl = LANES[1][1]
    if t < T_TOP:
        lane_bg(d, 1, fl, t)
        q = clip(WALK).pts(0.3 + (t * RATE) % 1.2, x0=0, floor=fl, scale=SC, x_lock=X)
        draw_person(st, q, "DOER", SC, "determined", t, None, facing=1)
    else:
        v = t - T_TOP
        summit(st, d, fl, v)
        sfl = fl - 40
        q = clip(HAPPY).pts(0.9 + v % 1.6, x0=0, floor=sfl, scale=SC, x_lock=X + 20)
        draw_person(st, q, "DOER", SC, "happy", t, None, facing=1)
    img.alpha_composite(st.resize((W, H), Image.LANCZOS))
    if abs(t - T_TOP) < 0.12:
        top = img.crop((0, 0, W, LANES[0][1] + 120))
        img = whip(img, 1 - abs(t - T_TOP) / 0.12)
        img.paste(top, (0, 0))
    dd = ImageDraw.Draw(img)
    for idx, (lab, fl) in enumerate(LANES):
        PW.spaced(dd, 290, fl - 590, lab, font("InterDisplay-Bold.otf", 50), ((150, 190, 240) if idx == 0 else (246, 200, 90)) + (255,), 6)
        PW.spaced(dd, 820, fl - 630, "DAYS", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    glow_text(img, 820, LANES[0][1] - 600, str(days(t)), 84, (200, 204, 214))
    glow_text(img, 820, LANES[1][1] - 600, str(days(t)), 84, GOLD if t >= T_TOP else (246, 246, 250))
    R.bubble(img, t, 1.4, 2.9, "WHEN I'M READY.", 260, (LANES[0][1] - 380) / 2, size=32)
    R.bubble(img, t, 4.4, 6.0, "MAYBE NEXT YEAR.", 260, (LANES[0][1] - 380) / 2, size=32)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track("Crossing the Chasm.mp3", 30.0, DUR), 0.0, 1.2, fin=0.02, fout=0.6)
    r = noise(DUR - 3.0, 11, lo=1500, hi=9000)
    mix_in(out, r[:int((DUR - 3.0) * SR)] * np.clip(np.arange(int((DUR - 3.0) * SR)) / SR / 0.6, 0, 1), 3.0, 0.05, 0.0)
    mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), T_TOP - 0.15, 0.15, 0.0)
    for i, m in enumerate((72, 76, 79, 84, 88)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.7, (1, 2), a=0.002, d=0.6), T_TOP + 0.05 + i * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "road"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.0, 2.2, 3.6, 5.0, 6.2, 7.2]
        sheet = Image.new("RGB", (300 * len(ts), 533))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((300, 533), Image.LANCZOS), (j * 300, 0))
        p = os.path.join(here, "road", "stills.png")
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
