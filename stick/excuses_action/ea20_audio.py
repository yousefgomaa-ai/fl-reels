#!/usr/bin/env python3
"""sound for 90 DAYS: synthesized effects + two Kevin MacLeod tracks. writes ninety_days_audio.wav (stereo 44.1k) and muxes it onto the video"""
import math
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SR = 44100
DUR = 140.0


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / max(d, 1e-4))


def tone(f, dur, harm=(1.0,), a=0.004, d=0.2, sweep=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    fr = f * (sweep / f) ** (t / dur) if sweep else np.full(n, f)
    ph = 2 * np.pi * np.cumsum(fr) / SR
    return sum(h * np.sin(ph * (i + 1)) for i, h in enumerate(harm)) * env(n, a, d)


def filt(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if hi:
        g /= 1 + (f / hi) ** 4
    if lo:
        g *= 1 - 1 / (1 + (f / lo) ** 4)
    return np.fft.irfft(X * g, len(x))


def noise(dur, seed, lo=None, hi=None):
    r = np.random.default_rng(seed)
    x = filt(r.standard_normal(int(dur * SR)), lo, hi)
    return x / (np.abs(x).max() + 1e-9)


def add(buf, sig, at_, g=1.0, pan=0.0):
    i = int(at_ * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    if i < 0:
        sig, i = sig[-i:], 0
    sig = sig[: len(buf) - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i:i + len(sig), 0] += sig * g * l * 1.41
    buf[i:i + len(sig), 1] += sig * g * r * 1.41


def thud(buf, t, g=0.9):
    add(buf, tone(95, 0.4, (1, 0.5), a=0.002, d=0.12, sweep=38), t, g)
    add(buf, noise(0.25, int(t * 100) % 999, None, 500) * env(int(0.25 * SR), 0.002, 0.07), t, g * 0.7)


def boom(buf, t, g=1.0):
    add(buf, tone(60, 1.2, (1, 0.6, 0.2), a=0.003, d=0.5, sweep=28), t, g)
    add(buf, noise(1.0, int(t * 77) % 999, None, 900) * env(int(SR), 0.003, 0.3), t, g * 0.8)


def click(buf, t, f=1900, g=0.5):
    add(buf, tone(f, 0.05, (1, 0.5), a=0.001, d=0.012), t, g)


def swish(buf, t, dur=0.5, g=0.35, pan=0.0):
    n = int(dur * SR)
    e = np.sin(np.linspace(0, math.pi, n)) ** 2
    add(buf, noise(dur, int(t * 31) % 999, 900, 7000) * e, t, g, pan)


def chime(buf, t, f, g=0.3, pan=0.0):
    add(buf, tone(f, 0.9, (1, 0.45, 0.2, 0.08), a=0.003, d=0.45), t, g, pan)


def buzz(buf, t, g=0.4):
    n = int(0.22 * SR)
    sig = (np.sign(np.sin(2 * np.pi * 150 * np.arange(n) / SR)) * 0.4 + tone(310, 0.22, (1, 0.5), a=0.002, d=0.5)) * np.minimum(1, np.arange(n) / 200) * np.exp(-np.arange(n) / (0.2 * SR))
    add(buf, sig, t, g)


def tick(buf, t, g=0.35, f=1300):
    add(buf, tone(f, 0.04, (1, 0.6), a=0.001, d=0.01), t, g)


def audio():
    n = int(DUR * SR)
    fx = np.zeros((n, 2))
    thud(fx, 0.35, 0.7)                                                                 # the two stamps
    thud(fx, 2.0, 0.7)
    swish(fx, 7.6, 0.5, 0.2)
    boom(fx, 10.0, 0.3)
    for k, t0 in enumerate((14.2, 15.4, 16.5, 17.3, 18.0, 18.6, 19.1, 19.5)):          # the phone buzzes: few, soft, getting closer together
        buzz(fx, t0, 0.18 + 0.01 * k)
    thud(fx, 25.2, 0.35)                                                                # the phone drops in the box
    thud(fx, 25.9, 0.6)                                                                 # the lid
    click(fx, 26.25, 1500, 0.5)
    chime(fx, 29.6, 1760, 0.25)
    chime(fx, 29.9, 2349, 0.25)
    chime(fx, 31.7, 1318, 0.25)
    thud(fx, 35.4, 0.3)                                                                 # the ball
    thud(fx, 38.3, 0.3)
    chime(fx, 43.6, 1046.5, 0.2)
    for k in range(5):                                                                  # the calendar pages
        swish(fx, 50.2 + k * 0.7, 0.35, 0.12)
    thud(fx, 59.0, 0.5)
    thud(fx, 60.7, 0.5)
    add(fx, noise(1.6, 5, None, 160) * np.linspace(0.0, 1.0, int(1.6 * SR)) ** 2, 62.0, 0.5)
    boom(fx, 63.6, 0.9)
    for i in range(36):                                                                 # one soft chime per brick, rising
        t0 = 66.0 + (76.8 - 1.0 - 66.0) * i / 36 + 0.2
        f = 523.25 * 2 ** (((i * 2) % 14) / 12.0)
        chime(fx, t0, f, 0.10, ((i % 5) - 2) * 0.3)
    chime(fx, 80.4, 1568, 0.3)
    swish(fx, 88.6, 1.0, 0.25)
    click(fx, 93.0, 1100, 0.5)
    for k in range(6):
        add(fx, tone(1700 + (k % 2) * 200, 0.09, (1, 0.5), a=0.002, d=0.08), 100.1 + k * 0.25, 0.25)
    chime(fx, 121.0, 1046.5, 0.3)
    chime(fx, 121.25, 1318.5, 0.3)
    chime(fx, 121.5, 1568, 0.35)
    swish(fx, 130.4, 1.2, 0.2)
    for q, f in enumerate((392.0, 493.9, 587.3, 784.0)):
        chime(fx, 134.0 + q * 0.12, f, 0.2)
    fx /= max(1.0, np.abs(fx).max() / 0.7)
    return fx


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def main():
    vid = os.path.join(HERE, "ninety_days_v2_silent.mp4")
    out = os.path.join(HERE, "ninety_days_v2.mp4")
    fx_path = os.path.join(HERE, "ninety_days_v2_fx.wav")
    write_wav(fx_path, audio())
    m1 = os.path.join(ROOT, "study", "music", "Immersed.mp3")
    m2 = os.path.join(ROOT, "study", "music", "Touching Moments Four - Melody.mp3")
    fc = ("[1:a]atrim=0:126,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=2,afade=t=out:st=121:d=5,volume=0.50[a1];"
          "[2:a]atrim=0:18.5,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=4,afade=t=out:st=15.5:d=3,adelay=122000|122000,volume=0.65[a2];"
          "[a1][a2][3:a]amix=inputs=3:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5[a]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", m1, "-i", m2, "-i", fx_path, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(out)


if __name__ == "__main__":
    main()
