#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - 4. THE RING. STAYED DOWN vs GOT UP. Night arena, one spotlight per ring.
Both box LIFE (CMU 13_17 boxing; LIFE is the same capture mirrored). LIFE's straight right lands, both go down
(CMU 104_13 trip + 90_16 fall on the face, as in the track race). STAYED DOWN stays there: "I'M DONE."
GOT UP gets up (CMU 140_01), goes down and up again (time-lapse, GOT UP 1 -> 9), the 10th time he lands his own
right and LIFE goes down on its back (CMU 90_18).

    python3 stick/ring.py --stills [t ...]   -> stick/ring/stills.png
    python3 stick/ring.py stick/ring.mp4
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
from compare import ell, line, rrect, poly, place, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import glow_text  # noqa
from paths4 import draw_person, HAPPY  # noqa
from track import TRIP, DIVE, GETUP  # noqa

FPS, SR = 30, 44100
BOX, KO = "013/13_17", "090/90_18"
SC = S * 1.35
LANES = [("STAYED DOWN", 880), ("GOT UP", 1600)]
X, XL = 300, 640                     # me, LIFE (hips)
T_HIT = 1.25                         # LIFE's right lands (its clip time 3.25)
T_DOWN = T_HIT + 0.95
UP = (2.5, 3.5)                      # gets up
T_L0, T_L1 = 3.9, 4.9                # time-lapse: down and up again, 1 -> 9
MY_HIT = 5.35                        # his right lands (clip 5.3)
DUR = 7.6
NF = int(round(DUR * FPS))


def boxing(t, ct0, hx, fl, facing=1):
    return clip(BOX).pts(ct0 + t, x0=0, floor=fl, scale=SC, x_lock=hx, facing=facing)


def fall(t, hx, fl):
    """trip + fall on the face from T_HIT; None before"""
    if t < T_HIT - 0.05:
        return None
    T1 = T_HIT + 0.5
    u = clamp((t - (T_HIT - 0.05)) / 0.55)
    p = clip(TRIP).pts(lerp(0.62, 1.18, u), x0=0, floor=fl, scale=SC, x_lock=hx)
    if t >= T1 - 0.08:
        u2 = clamp((t - T1) / 0.45)
        dv = clip(DIVE).pts(lerp(3.3, 3.95, u2), x0=0, floor=fl, scale=SC, x_lock=hx, facing=-1)
        p = blend(p, dv, smooth(clamp((t - T1 + 0.08) / 0.16)))
    if t > T_HIT + 0.3:
        low = max(y for _, y in p.values()) + 9 * SC / S
        k = smooth(clamp((t - T_HIT - 0.3) / 0.3))
        p = {j: (x, y + (fl - low) * k) for j, (x, y) in p.items()}
    return p


def me_pose(who, t, fl):
    stand = boxing(t, 2.0, X, fl)
    f = fall(t, X, fl)
    if f is None:
        return stand, "determined"
    p = blend(stand, f, smooth(clamp((t - T_HIT + 0.05) / 0.12)))
    if who == "STAYED DOWN" or t < UP[0] - 0.1:
        return p, ("sad" if who == "STAYED DOWN" and t > T_DOWN else "determined")
    uu = clamp((t - UP[0]) / (UP[1] - UP[0]))
    g = clip(GETUP).pts(lerp(1.7, 4.6, uu), x0=0, floor=fl, scale=SC, x_lock=X, facing=-1)
    p = blend(p, g, smooth(clamp((t - UP[0] + 0.1) / 0.25)))
    if t >= UP[1] - 0.1:
        ct = 3.6 + (t - UP[1])                    # boxing again...
        if t >= MY_HIT - 0.35:
            ct = 5.0 + (t - (MY_HIT - 0.35)) * 0.85   # ...his straight right (clip 5.0 -> 5.3 extends)
        p = blend(p, clip(BOX).pts(ct, x0=0, floor=fl, scale=SC, x_lock=X), smooth(clamp((t - UP[1] + 0.1) / 0.25)))
    if t >= MY_HIT + 0.5:
        v = t - MY_HIT - 0.5
        p = blend(p, clip(HAPPY).pts(0.9 + v % 1.6, x0=0, floor=fl, scale=SC, x_lock=X), smooth(clamp(v / 0.3)))
        return p, "happy"
    return p, "determined"


def life_pose(who, t, fl):
    p = boxing(t, 2.0, XL, fl, facing=-1)       # its clip 3.25 (a long right) lands at T_HIT
    if who == "GOT UP" and t >= MY_HIT - 0.05:
        u = clamp((t - MY_HIT + 0.05) / 0.6)
        ko = clip(KO).pts(lerp(0.7, 1.45, u), x0=0, floor=fl, scale=SC, x_lock=XL + 40 * u, facing=1)
        ko = {j: (2 * XL - x if False else x, y) for j, (x, y) in ko.items()}
        p = blend(p, ko, smooth(clamp((t - MY_HIT + 0.05) / 0.12)))
    return p


def draw_life(st, p, t, down):
    figure(st, p, SC, light=(0.4, -0.9))
    dd = ImageDraw.Draw(st)
    f_ = -1
    outfit(dd, p, (60, 30, 36), f_, legs=False)
    face(dd, p, "sad" if down else "determined", f_, t)
    hx, hy = p["head"]
    for side in ("hl", "hr"):
        ell(dd, p[side][0], p[side][1], 15 * SC / S, 15 * SC / S, (150, 30, 40, 255))
    return hx, hy


def gloves(st, p):
    dd = ImageDraw.Draw(st)
    for side in ("hl", "hr"):
        ell(dd, p[side][0], p[side][1], 15 * SC / S, 15 * SC / S, (200, 40, 40, 255))


def ring(st, d, fl, lit):
    # spotlight cone + canvas + ropes
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).polygon([((W / 2 - 60) * K, (fl - 620) * K), ((W / 2 + 60) * K, (fl - 620) * K),
                               ((W / 2 + 420) * K, fl * K), ((W / 2 - 420) * K, fl * K)], (255, 240, 210, 26 + int(20 * lit)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * K)))
    d = ImageDraw.Draw(st)
    poly(d, [(40, fl), (W - 40, fl), (W, fl + 60), (0, fl + 60)], (150, 160, 180, 255))
    d.rectangle((0, (fl + 60) * K, W * K, (fl + 90) * K), (30, 34, 50, 255))
    for k, y in enumerate((fl - 90, fl - 170, fl - 250)):
        line(d, [(60, y), (W - 60, y)], ((220, 60, 60) if k == 1 else (240, 240, 245)) + (200,), 5)
    for x in (60, W - 60):
        rrect(d, (x - 10, fl - 280, x + 10, fl + 4), 4, (200, 200, 210, 255))


def got_up(t):
    if t < UP[1]:
        return 0
    if t < T_L0:
        return 1
    if t < T_L1:
        return 1 + int(8 * (t - T_L0) / (T_L1 - T_L0))
    return 9 if t < MY_HIT else 10


def frame(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, H * K), (7, 8, 16, 255))
    rng = np.random.default_rng(4)
    for idx, (lab, fl) in enumerate(LANES):
        for x in range(0, W, 22):          # crowd silhouettes
            sh = int(rng.uniform(18, 34))
            ell(d, x + rng.uniform(-5, 5), fl - 330 + rng.uniform(-10, 10), 9, 10, (sh, sh, sh + 8, 255))
            if rng.uniform() < 0.06:
                ell(d, x, fl - 336, 3, 3, (255, 250, 230, 255))
        ring(st, d, fl, 1.0 if (idx == 1 and t > MY_HIT) else 0.0)
        d = ImageDraw.Draw(st)
        lp = life_pose(lab, t, fl)
        down = lab == "GOT UP" and t >= MY_HIT
        draw_life(st, lp, t, down)
        d = ImageDraw.Draw(st)
        if not (down and t > MY_HIT + 0.3):
            PW.spaced(d, lp["head"][0] * K, (lp["head"][1] - 70) * K, "LIFE", font("InterDisplay-Bold.otf", 30 * K), (230, 90, 90, 255), 4 * K)
        p, expr = me_pose(lab, t, fl)
        draw_person(st, p, "OVERTHINKER" if idx == 0 else "DOER", SC, expr, t, None, facing=1)
        gloves(st, p)
        d = ImageDraw.Draw(st)
        for th in ([T_HIT] + ([MY_HIT] if idx == 1 else [])):
            tau = t - th
            if 0 <= tau < 0.25:
                x0 = (X + XL) / 2 + (0 if th == T_HIT else 60)
                for k in range(10):
                    a = k * math.pi / 5
                    r1, r2 = 30 + 200 * tau, 60 + 300 * tau
                    line(d, [(x0 + r1 * math.cos(a), fl - 300 + r1 * math.sin(a)), (x0 + r2 * math.cos(a), fl - 300 + r2 * math.sin(a))],
                         (255, 240, 180, int(255 * (1 - tau / 0.25))), 5)
    img.alpha_composite(st.resize((W, H), Image.LANCZOS))
    if T_L0 <= t < T_L1 and int(t * 14) % 2 == 0:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle((0, LANES[0][1] + 100, W, H), (255, 255, 255, 22))
        img.alpha_composite(ov)
    dd = ImageDraw.Draw(img)
    for idx, (lab, fl) in enumerate(LANES):
        PW.spaced(dd, 300, fl - 560, lab, font("InterDisplay-Bold.otf", 48), ((150, 190, 240) if idx == 0 else (246, 200, 90)) + (255,), 5)
        PW.spaced(dd, 830, fl - 600, "GOT UP", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
    glow_text(img, 830, LANES[0][1] - 570, "0", 84, (200, 204, 214))
    n = got_up(t)
    glow_text(img, 830, LANES[1][1] - 570, str(n), 84, GOLD if n >= 10 else (246, 246, 250))
    R.bubble(img, t, 3.0, 4.6, "I'M DONE.", 300, (LANES[0][1] - 380) / 2, size=34)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track("The Escalation.mp3", 60.0, DUR), 0.0, 1.2, fin=0.02, fout=0.6)
    for th in (T_HIT, MY_HIT):
        mix_in(out, noise(0.25, 3, lo=80, hi=2500)[:int(0.25 * SR)] * env(int(0.25 * SR), 0.001, 0.12), th, 0.6, 0.0)
    mix_in(out, tone(60, 0.4, (1, 0.5), a=0.002, d=0.2), T_DOWN - 0.3, 0.5, 0.0)
    for j in range(8):
        mix_in(out, tone(60, 0.2, (1, 0.5), a=0.002, d=0.1), T_L0 + j * 0.125, 0.25, 0.0)
    mix_in(out, tone(1400, 1.2, (1, 2.7, 5.4), a=0.002, d=1.0), MY_HIT + 0.4, 0.15, 0.0)   # the bell
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.4, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "ring"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.25, 2.3, 3.2, 4.4, 5.4, 6.8]
        sheet = Image.new("RGB", (300 * len(ts), 533))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((300, 533), Image.LANCZOS), (j * 300, 0))
        p = os.path.join(here, "ring", "stills.png")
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
