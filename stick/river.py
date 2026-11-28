#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - 1. THE RIVER. LOOKING vs LEAPING. Night river, stepping stones.
LEAPING hops stone to stone from the first frame (CMU 01_01 forward jumps); LOOKING crouches to jump twice and
never goes (CMU 13_11 jump preparation, played forward and back), then sits on the bank.

    python3 stick/river.py --stills [t ...]   -> stick/river/stills.png
    python3 stick/river.py stick/river.mp4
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
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import glow_text  # noqa
from paths4 import draw_person, GROUND, HAPPY  # noqa

FPS, SR = 30, 44100
HOP, PREP = "001/01_01", "013/13_11"
H_A, H_B = 4.6, 6.2                # one forward jump, feet down at both ends
HOP_T = 0.82                       # on screen
SC = S * 1.45
STEP = 142.0                      # stone spacing; the jump travel is scaled to it
TRAV = STEP / (124 * SC)
LANES = [("LOOKING", 900), ("LEAPING", 1580)]
X0 = 100                           # hip on the near bank
NST = 5
STONES = [X0 + STEP * (k + 1) for k in range(NST)]
FAR = X0 + STEP * (NST + 1)        # far bank
T_GO = 0.15
T_LAND = [T_GO + HOP_T * (k + 1) - HOP_T * 0.35 for k in range(NST + 1)]   # feet touch down
T_SHORE = T_GO + HOP_T * (NST + 1)
DUR = T_SHORE + 1.6
NF = int(round(DUR * FPS))
_H0 = clip(HOP).pts(H_A, x0=0, floor=0, scale=1)["hip"][0]


def hop_pose(t, floor):
    if t < T_GO:
        k, ph = 0, 0.0
    elif t >= T_SHORE:
        k, ph = NST + 1, 0.0
    else:
        v = (t - T_GO) / HOP_T
        k, ph = int(v), v - int(v)
    ct = H_A + (H_B - H_A) * ph
    raw = clip(HOP).pts(ct, x0=0, floor=0, scale=1)["hip"][0] - _H0
    hx = X0 + k * STEP + raw * SC * TRAV
    p = clip(HOP).pts(ct, x0=0, floor=floor, scale=SC, x_lock=hx)
    if t >= T_SHORE:
        v = t - T_SHORE
        hp = clip(HAPPY).pts(0.9 + v % 1.6, x0=0, floor=floor, scale=SC, x_lock=hx + 30)
        p = blend(p, hp, smooth(clamp(v / 0.3)))
    return p


PREPS = [(0.9, 1.9), (2.5, 3.5)]   # crouch to jump... and back


def look_pose(t, floor):
    ct = 0.4 + (t % 1.0) * 0.3     # standing, small weight shifts (real capture)
    for a, b in PREPS:
        if a <= t < b:
            v = (t - a) / (b - a)
            ct = lerp(0.6, 1.62, math.sin(math.pi * v) ** 0.8)    # goes down into the jump... comes back up
    p = clip(PREP).pts(ct, x0=0, floor=floor, scale=SC, x_lock=X0 + 20)
    if t > 4.1:
        k = smooth(clamp((t - 4.1) / 0.5))
        p = blend(p, place(GROUND, (X0 - 40, floor - 4 * SC), 1, SC), k)
    return p


def water(d, fl, t):
    top = fl + 4
    d.rectangle((0, top * K, W * K, (top + 330) * K), (12, 26, 48, 255))
    for j in range(16):
        y = top + 16 + j * 19
        x = ((j * 137 + t * (40 + j * 6)) % (W + 200)) - 100
        line(d, [(x, y), (x + 60 + j * 3, y)], (70, 110, 160, 120), 2)
    # banks
    poly(d, [(0, fl), (X0 + 70, fl), (X0 + 110, fl + 330), (0, fl + 330)], (40, 46, 36, 255))
    poly(d, [(FAR - 60, fl), (W, fl), (W, fl + 330), (FAR - 100, fl + 330)], (40, 46, 36, 255))
    line(d, [(0, fl), (X0 + 70, fl)], (70, 110, 60, 255), 6)
    line(d, [(FAR - 60, fl), (W, fl)], (70, 110, 60, 255), 6)


def stone(d, x, fl, lit):
    ell(d, x, fl + 18, 58, 22, (40, 40, 48, 255))
    ell(d, x, fl + 6, 60, 18, (120, 122, 132, 255) if not lit else (150, 152, 162, 255))


def splash(d, x, fl, tau):
    if 0 <= tau < 0.45:
        rr = np.random.default_rng(int(x))
        for _ in range(10):
            vx, vy = rr.uniform(-160, 160), rr.uniform(-380, -160)
            px, py = x + vx * tau, fl + 4 + vy * tau + 1300 * tau * tau
            if py < fl + 20:
                ell(d, px, py, 4, 4, (180, 210, 240, int(230 * (1 - tau / 0.45))))


def frame(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), (7, 10, 22, 255))
    rng = np.random.default_rng(5)
    for _ in range(70):
        ell(d, rng.uniform(0, W), rng.uniform(0, H), 1.6, 1.6, (200, 210, 240, 120))
    ell(d, 860, 150, 46, 46, (236, 232, 210, 255))
    landed = 0
    for idx, (lab, fl) in enumerate(LANES):
        water(d, fl, t)
        for k, sx in enumerate(STONES):
            lit = idx == 1 and t >= T_LAND[k]
            stone(d, sx, fl, lit)
        if idx == 1:
            for k in range(NST + 1):
                splash(d, X0 + STEP * (k + 1), fl, t - T_LAND[k])
            landed = sum(1 for k in range(NST + 1) if t >= T_LAND[k])
    # people
    p = look_pose(t, LANES[0][1])
    sat = t > 4.4
    draw_person(st, p, "OVERTHINKER", SC, "sad" if sat else "nervous" if t > 0.8 else "determined", t, None)
    q = hop_pose(t, LANES[1][1])
    draw_person(st, q, "DOER", SC, "happy" if t >= T_SHORE else "determined", t, None)
    img.alpha_composite(st.resize((W, H), Image.LANCZOS))
    dd = ImageDraw.Draw(img)
    for idx, (lab, fl) in enumerate(LANES):
        y = fl - 560
        PW.spaced(dd, 300, y, lab, font("InterDisplay-Bold.otf", 52), ((150, 190, 240) if idx == 0 else (246, 200, 90)) + (255,), 6)
    PW.spaced(dd, 790, LANES[0][1] - 600, "STONES", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    PW.spaced(dd, 790, LANES[1][1] - 600, "STONES", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    glow_text(img, 790, LANES[0][1] - 570, "0", 84, (200, 204, 214))
    n = min(landed, NST)
    glow_text(img, 790, LANES[1][1] - 570, "ACROSS" if landed > NST else str(n), 84 if landed <= NST else 60,
              GOLD if landed > NST else (246, 246, 250))
    R.bubble(img, t, 3.0, 4.6, "WHAT IF I FALL?", 230, (LANES[0][1] - 400) / 2, size=32)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track("Undaunted.mp3", 0.0, DUR), 0.0, 1.2, fin=0.02, fout=0.6)
    for k in range(NST + 1):
        mix_in(out, noise(0.25, 7 + k, lo=300, hi=5000)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.003, 0.15), T_LAND[k], 0.35, 0.0)
        mix_in(out, tone(500 + 60 * k, 0.3, (1, 2), a=0.002, d=0.2), T_LAND[k], 0.05, 0.0)
    for i, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.6, (1, 2), a=0.002, d=0.5), T_SHORE - 0.3 + i * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "river"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 0.5, 1.4, 2.4, 3.6, 5.0, 6.3]
        sheet = Image.new("RGB", (300 * len(ts), 533))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((300, 533), Image.LANCZOS), (j * 300, 0))
        p = os.path.join(here, "river", "stills.png")
        sheet.save(p)
        print(p, round(DUR, 2))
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
