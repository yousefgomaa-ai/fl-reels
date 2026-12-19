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
DUR = 180.0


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
    # hook: two stamps, the calendar flips, a heartbeat of determination
    thud(fx, 0.35, 1.0)
    thud(fx, 2.0, 1.0)
    swish(fx, 8.3, 0.5)
    for b in range(11):
        tick(fx, 3.0 + b * 0.7, 0.18, 900)
    boom(fx, 10.0, 0.5)
    # the phone: buzzes grow, struggle, lock, key
    for k in range(18):
        buzz(fx, 14.5 + k * 0.55, 0.28 + 0.02 * k)
    for k in range(14):
        thud(fx, 24.8 + k * 0.55, 0.45)
    swish(fx, 32.5, 0.5)
    click(fx, 33.6, 1500, 0.8)
    click(fx, 33.75, 900, 0.8)
    chime(fx, 36.6, 1760, 0.4)
    chime(fx, 36.9, 2349, 0.4)
    # the friends: murmur, the curtain, the classmate, flashcards, calendar, high five
    r = np.random.default_rng(7)
    for k in range(10):
        add(fx, noise(0.4, 400 + k, 300, 2500) * env(int(0.4 * SR), 0.05, 0.15), 49.6 + 0.35 * k, 0.12, r.uniform(-0.5, 0.5))
    swish(fx, 53.2, 0.8)
    for k in range(12):
        click(fx, 58.2 + k * 0.25, 600, 0.12)
    for k in range(30):
        swish(fx, 62.0 + k * 0.15, 0.12, 0.18, r.uniform(-0.6, 0.6))
    for k in range(10):
        swish(fx, 66.0 + k * 0.18, 0.25, 0.22)
    chime(fx, 70.3, 1318, 0.4)
    chime(fx, 70.45, 1760, 0.4)
    # the wall: pushes, throws, rumble, the burst, the bricks
    for tt in (77.2, 80.4):
        thud(fx, tt, 0.9)
    for k in range(8):
        thud(fx, 75.0 + k * 0.4, 0.25)
    add(fx, noise(2.2, 5, None, 160) * np.linspace(0.0, 1.0, int(2.2 * SR)) ** 2, 83.0, 0.8)
    boom(fx, 85.2, 1.2)
    for i in range(36):
        t0 = 88.0 + (106.0 - 1.5 - 88.0) * i / 36 + 0.3
        f = 523.25 * 2 ** (((i * 2) % 14) / 12.0)
        chime(fx, t0, f, 0.18, ((i % 5) - 2) * 0.3)
        swish(fx, t0 - 0.28, 0.26, 0.10, ((i % 5) - 2) * 0.3)
    for k in range(10):
        click(fx, 106.5 + k * 0.5, 500, 0.15)
    chime(fx, 111.0, 1568, 0.5)
    # the night: the clock, the books, the lamp, the alarm
    for k in range(30):
        tick(fx, 112.0 + k * 0.5, 0.3 if k % 2 == 0 else 0.2, 1400 if k % 2 == 0 else 1100)
    swish(fx, 118.5, 1.4, 0.4)
    for k in range(8):
        thud(fx, 118.7 + k * 0.2, 0.3)
    click(fx, 127.6, 1100, 0.9)
    add(fx, noise(3.0, 9, None, 700) * 0.08, 130.0, 1.0)
    for k in range(8):
        add(fx, tone(1700 + (k % 2) * 200, 0.09, (1, 0.5), a=0.002, d=0.08), 136.7 + k * 0.2, 0.45)
    # exam hall: a loud clock, scratching pens, the board's ding
    for k in range(40):
        tick(fx, 142.0 + k * 0.5, 0.3)
    for k in range(40):
        add(fx, noise(0.25, 900 + k, 2500, 9000) * env(int(0.25 * SR), 0.02, 0.06), 146.0 + k * 0.35, 0.1, r.uniform(-0.8, 0.8))
    chime(fx, 161.0, 1046.5, 0.5)
    chime(fx, 161.25, 1318.5, 0.5)
    chime(fx, 161.5, 1568, 0.55)
    # the twist: the slide, then a soft final chord
    swish(fx, 171.0, 1.4, 0.35)
    for q, f in enumerate((392.0, 493.9, 587.3, 784.0)):
        chime(fx, 175.0 + q * 0.12, f, 0.28)
    fx /= max(1.0, np.abs(fx).max() / 0.8)
    return fx


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def main():
    vid = os.path.join(HERE, "ninety_days_silent.mp4")
    out = os.path.join(HERE, "ninety_days.mp4")
    fx_path = os.path.join(HERE, "ninety_days_fx.wav")
    write_wav(fx_path, audio())
    m1 = os.path.join(ROOT, "study", "music", "Immersed.mp3")
    m2 = os.path.join(ROOT, "study", "music", "Touching Moments Four - Melody.mp3")
    fc = ("[1:a]atrim=0:165,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=2,afade=t=out:st=160:d=5,volume=0.50[a1];"
          "[2:a]atrim=0:21,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=4,afade=t=out:st=18:d=3,adelay=160000|160000,volume=0.65[a2];"
          "[a1][a2][3:a]amix=inputs=3:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5[a]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", m1, "-i", m2, "-i", fx_path, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print(out)


if __name__ == "__main__":
    main()
