#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - 2. THE REPS. EXCUSES vs REPS. Night park, a street lamp.
REPS squats from frame 0 (CMU 13_29 deep squats): 3 slow reps, a time-lapse to 99, the last one -> 100 at sunrise.
EXCUSES sits down on a step stool (CMU 13_04), chin on the phone: "MONDAY." ... "NEXT MONDAY."

    python3 stick/squat.py --stills [t ...]   -> stick/squat/stills.png
    python3 stick/squat.py stick/squat.mp4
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
from paths4 import draw_person, HAPPY  # noqa

FPS, SR = 30, 44100
SQ, SIT = "013/13_29", "013/13_04"
Q_A, Q_B = 31.9, 34.4              # one deep squat, standing at both ends
SC = S * 1.45
LANES = [("EXCUSES", 900), ("REPS", 1580)]
X = 470
SLOW = [(0.1, 1.0), (1.1, 2.0), (2.1, 3.0)]        # reps 1-3
T_L0, T_L1 = 3.05, 4.9                             # time-lapse 3 -> 99
LAST = (4.95, 5.95)                                # rep 100
DUR = 7.3
NF = int(round(DUR * FPS))


def reps(t):
    n = sum(1 for a, b in SLOW if t >= a + (b - a) * 0.75)
    if t >= T_L0:
        n = 3 + int(96 * clamp((t - T_L0) / (T_L1 - T_L0)))
    if t >= LAST[0] + (LAST[1] - LAST[0]) * 0.75:
        n = 100
    return n


def rep_phase(t):
    for a, b in SLOW + [LAST]:
        if a <= t < b:
            return (t - a) / (b - a)
    if T_L0 <= t < T_L1:
        return ((t - T_L0) / 0.19) % 1.0
    return 0.0


def reps_pose(t, fl):
    ct = Q_A + (Q_B - Q_A) * rep_phase(t)
    p = clip(SQ).pts(ct, x0=0, floor=fl, scale=SC, x_lock=X)
    if t >= LAST[1]:
        v = t - LAST[1]
        p = blend(p, clip(HAPPY).pts(0.9 + v % 1.6, x0=0, floor=fl, scale=SC, x_lock=X), smooth(clamp(v / 0.3)))
    return p


def excuse_pose(t, fl):
    ct = 2.0 + min(t, 1.4) * 1.3 if t < 1.4 else 3.8 + (t - 1.4) * 0.6
    return clip(SIT).pts(ct, x0=0, floor=fl, scale=SC, x_lock=X)


def dawn(t):
    return smooth(clamp((t - LAST[1] + 0.4) / 0.9))


def frame(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    k = dawn(t)
    # sky (night; the REPS half turns to sunrise at 100)
    for j in range(24):
        y0 = j * H / 24
        night = (7, 10, 22)
        sun = (int(lerp(40, 250, j / 23)), int(lerp(30, 150, j / 23)), int(lerp(70, 90, j / 23)))
        a = k if y0 > (LANES[0][1] + 40) else 0.0
        c = tuple(int(lerp(night[i], sun[i], a)) for i in range(3))
        d.rectangle((0, y0 * K, W * K, (y0 + H / 24 + 1) * K), c + (255,))
    rng = np.random.default_rng(5)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        if y < LANES[0][1] or k < 0.5:
            ell(d, x, y, 1.6, 1.6, (200, 210, 240, 120))
    ell(d, 860, 150, 46, 46, (236, 232, 210, 255))
    if k > 0:
        ell(d, 860, LANES[1][1] - 20 - 140 * k, 70, 70, (255, 214, 120, int(255 * k)))
    for idx, (lab, fl) in enumerate(LANES):
        # street lamp + its pool of light
        lx = 820
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((lx - 330) * K, (fl - 330) * K, (lx + 330) * K, (fl + 40) * K), (255, 220, 150, 26))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
        d = ImageDraw.Draw(st)
        line(d, [(lx + 120, fl), (lx + 120, fl - 420), (lx + 60, fl - 440)], (60, 64, 76, 255), 8)
        ell(d, lx + 56, fl - 432, 18, 10, (255, 236, 190, 255))
        d.rectangle((0, fl * K, W * K, (fl + 70) * K), (36, 40, 34, 255))
        line(d, [(0, fl), (W, fl)], (70, 120, 60, 255), 8)
    # EXCUSES: step stool + phone
    fl = LANES[0][1]
    p = excuse_pose(t, fl)
    sy = p["hip"][1] + 14 * SC / S
    if sy < fl - 20:
        rrect(d, (X - 70, sy, X + 50, fl), 6, (110, 76, 50, 255))
    expr = "tired"
    draw_person(st, p, "LAZY", SC, expr, t, "phone" if t > 1.0 else None)
    # REPS
    fl = LANES[1][1]
    q = reps_pose(t, fl)
    draw_person(st, q, "DOER", SC, "happy" if t >= LAST[1] else "determined", t, None)
    d = ImageDraw.Draw(st)
    if T_L0 <= t < LAST[1]:        # sweat
        hx, hy = q["head"]
        for j in range(4):
            tau = (t * 2.3 + j * 0.25) % 1.0
            ell(d, hx + (-30 + 20 * j), hy + 10 + 140 * tau, 4, 6, (150, 200, 250, int(220 * (1 - tau))))
    img.alpha_composite(st.resize((W, H), Image.LANCZOS))
    if T_L0 <= t < T_L1 and int(t * 14) % 2 == 0:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle((0, LANES[0][1] + 40, W, H), (255, 255, 255, 22))
        img.alpha_composite(ov)
    dd = ImageDraw.Draw(img)
    for idx, (lab, fl) in enumerate(LANES):
        PW.spaced(dd, 300, fl - 560, lab, font("InterDisplay-Bold.otf", 52), ((200, 204, 214) if idx == 0 else (246, 200, 90)) + (255,), 6)
        PW.spaced(dd, 790, fl - 600, "REPS", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    glow_text(img, 790, LANES[0][1] - 570, "0", 84, (200, 204, 214))
    n = reps(t)
    glow_text(img, 790, LANES[1][1] - 570, str(n), 84, GOLD if n >= 100 else (246, 246, 250))
    R.bubble(img, t, 1.4, 2.9, "MONDAY.", 230, (LANES[0][1] - 400) / 2, size=34)
    R.bubble(img, t, 4.3, 6.0, "NEXT MONDAY.", 230, (LANES[0][1] - 400) / 2, size=34)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track("Undaunted.mp3", 20.0, DUR), 0.0, 1.2, fin=0.02, fout=0.6)
    for a, b in SLOW + [LAST]:
        mix_in(out, tone(90, 0.25, (1, 0.5), a=0.002, d=0.12), a + (b - a) * 0.75, 0.25, 0.0)
    for j in range(16):
        mix_in(out, tone(1200 + 40 * j, 0.08, (1,), a=0.001, d=0.05), T_L0 + j * (T_L1 - T_L0) / 16, 0.04, 0.0)
    for i, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.6, (1, 2), a=0.002, d=0.5), LAST[1] - 0.2 + i * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "squat"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 0.6, 2.0, 3.6, 4.6, 5.5, 6.6]
        sheet = Image.new("RGB", (300 * len(ts), 533))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((300, 533), Image.LANCZOS), (j * 300, 0))
        p = os.path.join(here, "squat", "stills.png")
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
