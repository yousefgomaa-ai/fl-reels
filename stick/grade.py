#!/usr/bin/env python3
"""WHAT HAPPENED WHEN YOU SHOWED YOUR DAD A BAD GRADE? Two lives, one first F. Night, inside the house.
Top: DAD SAYS "YOU'RE USELESS." - the boy learns to hide (SECRETS 1 -> 47 -> 300). Bottom: DAD SAYS "SHOW ME." -
they sit at the desk under the lamp (SECRETS 0); at 17 he runs in with an A: "WE DID IT!"
Ages 8 / 13 / 17 - the boy grows. All motion is CMU capture: walk 07_01, scared 79_73, sad 79_71, quarrel 18_10,
angry walk 17_01, deep squat 13_29, sitting 13_04, run 09_01, joy 79_69.

    python3 stick/grade.py --stills [t ...]   -> stick/grade/stills.png
    python3 stick/grade.py stick/bad-grade.mp4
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
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import glow_text, whip  # noqa
from track import RUN, RUN_A, RUN_P, STRIDE  # noqa

FPS, SR = 30, 44100
WALK, SCARED, SAD, YELL, STORM, SQ, SIT, JOY = ("007/07_01", "079/79_73", "079/79_71", "018/18_10", "017/17_01",
                                               "013/13_29", "013/13_04", "079/79_69")
SC = S * 1.3
POINT = "018/18_11"     # steps in and points at him
AGES = [("AGE 8", 7.6, 0.72), ("AGE 13", 5.6, 0.84), ("AGE 17", 6.6, 0.96)]
A0 = []
_t = 0.0
for _a in AGES:
    A0.append(_t)
    _t += _a[1]
T_END = _t
DUR = T_END + 3.2
NF = int(round(DUR * FPS))
LANES = [("\"YOU'RE USELESS.\"", 880), ("\"SHOW ME.\"", 1600)]
KX = 330          # where the boy stops
DX = 720          # dad
DESK = (500, 640)
SHIRT, DADC = (232, 140, 48), (60, 70, 86)


def age_at(t):
    i = max(j for j in range(3) if A0[j] <= t) if t < T_END else 2
    return i, t - A0[i]


def secrets(t):
    i, s = age_at(t)
    if t >= T_END:
        return 300
    if i == 0:
        return 1 if s >= 6.2 else 0
    if i == 1:
        return 1 + int(46 * smooth(clamp((s - 2.0) / 3.0)))
    return 47 + int(253 * smooth(clamp((s - 2.6) / 3.6)))


# ---------------------------------------------------------------- poses
def walk_in(s, t_end, fl, sc, x1=KX):
    x = lerp(-60, x1, clamp(s / t_end))
    return clip(WALK).pts(0.3 + (s * 1.1) % 1.2, x0=0, floor=fl, scale=sc, x_lock=x)


def stand(name, ct, x, fl, sc, f=1):
    return clip(name).pts(ct, x0=0, floor=fl, scale=sc, x_lock=x, facing=f)


def sit(ct, x, fl, sc, f=1):
    return clip(SIT).pts(ct, x0=0, floor=fl, scale=sc, x_lock=x, facing=f)


def seat_y(p, sc):
    return p["hip"][1] + 14 * sc / S


def kid_pose(lane, i, s, fl, sc):
    """pose, expression, paper ('show' / 'hide' / 'A' / None), facing"""
    if i == 0:
        if s < 1.6:
            return walk_in(s, 1.6, fl, sc), "nervous", "hide", 1
        if lane == 0:
            if s < 3.0:
                return stand(SCARED, 0.3 + (s - 1.6) * 0.6, KX, fl, sc), "nervous", "show", 1
            if s < 4.8:
                return stand(SCARED, 3.7 + (s - 3.0), KX, fl, sc), "shocked", "show", 1
            p = blend(stand(SCARED, 5.5, KX, fl, sc), stand(SAD, 0.7 + (s - 4.8) * 0.9, KX, fl, sc), smooth(clamp((s - 4.8) / 0.4)))
            return p, "sad", ("show" if s < 6.0 else "hide"), 1
        if s < 5.2:
            return stand(SCARED, 0.3 + (s - 1.6) * 0.5, KX, fl, sc), ("nervous" if s < 4.0 else "neutral"), "show", 1
        return sit(4.0 + (s - 5.2) * 0.5, DESK[0] - 90, fl, sc), "determined", "desk", 1
    if i == 1:
        if lane == 0:
            if s < 1.6:
                return walk_in(s, 1.6, fl, sc), "nervous", "show", 1
            if s < 2.4:
                return stand(SCARED, 0.6 + (s - 1.6), KX, fl, sc), "nervous", "hide", 1
            x = lerp(KX, W + 80, clamp((s - 2.4) / 2.6))
            return clip(WALK).pts(0.3 + (s * 1.1) % 1.2, x0=0, floor=fl, scale=sc, x_lock=x), "sad", "hide", 1
        if s < 1.6:
            return walk_in(s, 1.6, fl, sc), "nervous", "hide", 1
        if s < 4.0:
            return stand(SCARED, 0.3 + (s - 1.6) * 0.5, KX, fl, sc), "nervous", "show", 1
        return sit(4.0 + (s - 4.0) * 0.5, DESK[0] - 90, fl, sc), "determined", "desk", 1
    if lane == 0:
        if s < 1.4:
            return walk_in(s, 1.4, fl, sc), "neutral", "hide", 1
        if s < 3.7:
            return stand(SCARED, 0.3 + (s - 1.4) * 0.4, KX, fl, sc), "neutral", "hide", 1
        x = lerp(KX, W + 80, clamp((s - 3.7) / 2.6))
        return clip(WALK).pts(0.3 + (s * 1.1) % 1.2, x0=0, floor=fl, scale=sc, x_lock=x), "sad", "hide", 1
    if s < 1.2:          # runs in with the A
        x = lerp(-80, KX, clamp(s / 1.2))
        ph = (x / (STRIDE * sc / S)) % 1.0
        return clip(RUN).pts(RUN_A + ph * RUN_P, x0=0, floor=fl, scale=sc, x_lock=x), "happy", "A", 1
    p = stand(JOY, 0.9 + (s - 1.2) % 1.6, KX, fl, sc)
    return p, "happy", "A", 1


def dad_pose(lane, i, s, fl):
    """pose, expression, facing, seat (x, y) or None"""
    sc = SC
    if i == 0:
        if lane == 0:
            if s < 2.9:
                return stand(YELL, 0.2 + s * 0.3, DX, fl, sc, -1), "neutral", -1, None
            if s < 4.9:
                return stand(POINT, 1.8 + (s - 2.9) * 1.1, DX, fl, sc, -1), "angry", -1, None
            x = lerp(DX, W + 140, clamp((s - 4.9) / 1.6))
            return clip(STORM).pts(0.3 + (s - 4.9) * 1.1, x0=0, floor=fl, scale=sc, x_lock=x), "angry", 1, None
        if s < 2.9:
            return stand(YELL, 0.2 + s * 0.3, DESK[1] + 90, fl, sc, -1), "neutral", -1, None
        # sits down at the desk and pulls up a chair for him
        p = sit(lerp(2.0, 4.0, smooth(clamp((s - 2.9) / 1.2))) if s < 5.2 else 4.0 + (s - 5.2) * 0.5, DESK[1] + 90, fl, sc, -1)
        return p, "happy", -1, (DESK[1] + 90, seat_y(p, sc))
    if lane == 0:      # on the couch with the phone, never looks up
        p = sit(4.5 + s * 0.4, DX + 40, fl, sc, -1)
        return p, ("tired" if i == 1 else "neutral"), -1, (DX + 40, seat_y(p, sc))
    if i == 1:
        p = sit(4.0 + s * 0.5, DESK[1] + 90, fl, sc, -1)
        return p, ("neutral" if s < 2.8 else "happy"), -1, (DESK[1] + 90, seat_y(p, sc))
    if s < 1.3:
        p = sit(4.0 + s * 0.5, DESK[1] + 90, fl, sc, -1)
        return p, "neutral", -1, (DESK[1] + 90, seat_y(p, sc))
    if s < 2.3:
        p = sit(lerp(8.1, 9.2, (s - 1.3)), DESK[1] + 90, fl, sc, -1)
        return p, "happy", -1, (DESK[1] + 90, seat_y(sit(5.0, DESK[1] + 90, fl, sc, -1), sc))
    p = stand(JOY, 0.4 + (s - 2.3) % 1.6, DESK[1] + 90, fl, sc, -1)
    return p, "happy", -1, (DESK[1] + 90, seat_y(sit(5.0, DESK[1] + 90, fl, sc, -1), sc))


# ---------------------------------------------------------------- drawing
def person(st, p, sc, col, expr, t, f, dad=False):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    outfit(d, p, col, f, legs=False)
    face(d, p, expr, f, t)
    if dad:
        hx, hy = p["head"]
        line(d, [(hx + f * 2 - 9, hy + 13), (hx + f * 2 + 11, hy + 13)], (40, 34, 30, 255), 5)   # moustache
        poly(d, [(hx - 26, hy - 14), (hx - 10, hy - 30), (hx + 16, hy - 30), (hx + 26, hy - 16), (hx + 4, hy - 24)],
             (60, 46, 36, 255))


def paper(d, p, kind, sc):
    if kind in (None, "desk"):
        return
    z = sc / S
    if kind == "hide":
        q = p["hl"] if p["hl"][0] < p["hr"][0] else p["hr"]       # the back hand, behind him
        rrect(d, (q[0] - 18 * z, q[1] - 26 * z, q[0] + 18 * z, q[1] + 18 * z), 3, (220, 220, 214, 255))
        return
    q = p["hr"] if p["hr"][0] > p["hl"][0] else p["hl"]
    if kind == "A":
        q = p["hr"] if p["hr"][1] < p["hl"][1] else p["hl"]
    x0, y0 = q[0] - 10 * z, q[1] - 70 * z
    rrect(d, (x0, y0, x0 + 56 * z, y0 + 72 * z), 4, (248, 248, 242, 255))
    for k in range(3):
        line(d, [(x0 + 8 * z, y0 + (40 + 10 * k) * z), (x0 + 48 * z, y0 + (40 + 10 * k) * z)], (170, 170, 180, 255), 2)
    f = font("InterDisplay-Bold.otf", int(36 * z * K))
    d.text(((x0 + 15 * z) * K, (y0 + 2 * z) * K), "A" if kind == "A" else "F", font=f,
           fill=((40, 170, 80) if kind == "A" else (220, 40, 40)) + (255,))


def room(st, lane, fl, i, s):
    d = ImageDraw.Draw(st)
    warm = lane == 1
    wall = (34, 30, 40) if warm else (18, 22, 36)
    d.rectangle((0, (fl - 600) * K, W * K, fl * K), wall + (255,))
    d.rectangle((0, fl * K, W * K, (fl + 70) * K), ((86, 60, 42) if warm else (42, 40, 46)) + (255,))
    for x in range(0, W, 90):
        line(d, [(x, fl), (x, fl + 70)], (0, 0, 0, 60), 2)
    # window with the moon
    rrect(d, (860, fl - 470, 1020, fl - 280), 6, (60, 50, 44, 255))
    d.rectangle((872 * K, (fl - 458) * K, 1008 * K, (fl - 292) * K), (10, 14, 32, 255))
    ell(d, 960, fl - 410, 20, 20, (236, 232, 210, 255))
    line(d, [(940, fl - 458), (940, fl - 292)], (60, 50, 44, 255), 6)
    # front door on the left
    rrect(d, (10, fl - 330, 130, fl), 4, (70, 52, 40, 255))
    ell(d, 112, fl - 160, 5, 5, (220, 190, 110, 255))
    if warm:   # desk + lamp
        x0, x1 = DESK
        rrect(d, (x0, fl - 150, x1, fl - 130), 4, (120, 84, 54, 255))
        line(d, [(x0 + 12, fl - 130), (x0 + 12, fl)], (100, 70, 46, 255), 8)
        line(d, [(x1 - 12, fl - 130), (x1 - 12, fl)], (100, 70, 46, 255), 8)
        rrect(d, (x0 + 30, fl - 166, x0 + 100, fl - 150), 2, (220, 220, 210, 255))
        line(d, [(x1 - 40, fl - 150), (x1 - 40, fl - 240), (x1 - 80, fl - 260)], (40, 40, 46, 255), 5)
        poly(d, [(x1 - 110, fl - 250), (x1 - 60, fl - 280), (x1 - 50, fl - 256)], (230, 200, 120, 255))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((x1 - 420) * K, (fl - 420) * K, (x1 + 260) * K, (fl + 60) * K), (255, 200, 120, 46))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
    else:      # couch with the TV glow
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((DX - 260) * K, (fl - 360) * K, (DX + 300) * K, (fl + 40) * K), (110, 150, 230, 30))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))


def couch(d, x, y, fl):
    rrect(d, (x - 110, y, x + 110, fl - 4), 10, (70, 74, 96, 255))
    rrect(d, (x + 60, y - 110, x + 130, fl - 4), 12, (60, 64, 86, 255))


def chair(d, x, y, fl):
    rrect(d, (x - 34, y, x + 34, y + 12), 3, (110, 78, 50, 255))
    line(d, [(x - 28, y + 12), (x - 28, fl)], (100, 70, 46, 255), 6)
    line(d, [(x + 28, y + 12), (x + 28, fl)], (100, 70, 46, 255), 6)


def frame(t):
    img = Image.new("RGBA", (W, H), (4, 5, 10, 255))
    if t >= T_END:
        v = t - T_END
        text(img, W / 2, 800, "A BAD GRADE IS", 86, a=smooth(prog(v, 0.1, 0.4)))
        text(img, W / 2, 910, "ONE BAD DAY.", 86, a=smooth(prog(v, 0.3, 0.6)))
        text(img, W / 2, 1060, "SIT NEXT TO HIM.", 86, col=GOLD, a=smooth(prog(v, 1.0, 1.3)))
        if v < 0.12:
            img = whip(img, 1 - v / 0.12)
        return np.asarray(img.convert("RGB"))
    i, s = age_at(t)
    ksc = SC * AGES[i][2]
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    for lane, (lab, fl) in enumerate(LANES):
        room(st, lane, fl, i, s)
        d = ImageDraw.Draw(st)
        dp, dex, df, seat = dad_pose(lane, i, s, fl)
        kp, kex, pk, kf = kid_pose(lane, i, s, fl, ksc)
        if seat:
            if lane == 0:
                couch(d, seat[0], seat[1], fl)
            else:
                chair(d, seat[0], seat[1], fl)
        if pk == "desk":
            chair(d, DESK[0] - 90, seat_y(kp, ksc), fl)
        if pk == "hide":
            paper(d, kp, "hide", ksc)
        person(st, dp, SC, DADC, dex, t, df, dad=True)
        d = ImageDraw.Draw(st)
        if lane == 0 and seat:   # the phone
            q = dp["hl"]
            rrect(d, (q[0] - 10, q[1] - 26, q[0] + 8, q[1] + 4), 3, (20, 20, 26, 255))
            rrect(d, (q[0] - 7, q[1] - 22, q[0] + 5, q[1]), 2, (140, 190, 255, 255))
        person(st, kp, ksc, SHIRT, kex, t, kf)
        d = ImageDraw.Draw(st)
        if pk in ("show", "A"):
            paper(d, kp, pk, ksc)
        if pk == "desk":     # the test on the desk between them
            rrect(d, (DESK[0] + 40, fl - 160, DESK[0] + 96, fl - 150), 2, (248, 248, 242, 255))
        # speech
        kh, dh = kp["head"], dp["head"]
        B = []
        if i == 0:
            B.append((1.7, 2.9, "I FAILED.", kh))
            B.append((3.0, 4.6, "YOU'RE USELESS." if lane == 0 else "OKAY. SHOW ME.", dh))
        if i == 1 and lane == 1:
            B.append((1.7, 2.9, "I FAILED AGAIN.", kh))
            B.append((2.9, 4.1, "SHOW ME.", dh))
        if i == 2 and lane == 0:
            B.append((1.0, 2.4, "HOW WAS SCHOOL?", dh))
            B.append((2.5, 3.6, "FINE.", kh))
        if i == 2 and lane == 1:
            B.append((1.3, 3.2, "WE DID IT!", kh))
        for a, b, txt, h in B:
            R.bubble(st, s, a, b, txt, min(W - 200, max(200, h[0])), h[1] - 50, size=34)
    im = st.resize((W, H), Image.LANCZOS)
    img.alpha_composite(im)
    dd = ImageDraw.Draw(img)
    for lane, (lab, fl) in enumerate(LANES):
        PW.spaced(dd, 250, fl - 650, "DAD SAYS", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5, )
        PW.spaced(dd, 250, fl - 616, lab, font("InterDisplay-Bold.otf", 40), ((150, 190, 240) if lane == 0 else (246, 200, 90)) + (255,), 3)
        PW.spaced(dd, 880, fl - 650, "SECRETS", font("Inter-SemiBold.otf", 24), (190, 196, 214, 255), 5)
        n = secrets(t) if lane == 0 else 0
        glow_text(img, 880, fl - 622, str(n), 72, (240, 90, 80) if (lane == 0 and n) else (200, 204, 214))
    dd = ImageDraw.Draw(img)
    PW.spaced(dd, W / 2, 70, AGES[i][0], font("InterDisplay-Bold.otf", 72), (246, 246, 250, 255), 6)
    for j in (1, 2):
        if abs(t - A0[j]) < 0.12:
            img = whip(img, 1 - abs(t - A0[j]) / 0.12)
    return np.asarray(img.convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


MUSIC = "Bittersweet.mp3"


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 1.3, fin=0.05, fout=1.0)
    mix_in(out, noise(0.4, 2, lo=60, hi=1200)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.002, 0.25), A0[0] + 6.2, 0.4, 0.0)   # door
    for j in (1, 2):
        mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), A0[j] - 0.15, 0.12, 0.0)
    for k_, m in enumerate((72, 76, 79, 84)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.6, (1, 2), a=0.002, d=0.5), A0[2] + 1.3 + k_ * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "grade"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.8, 2.2, 3.8, 5.6, 7.0, 9.6, 11.6, 14.6, 16.8, 19.2, 21.5]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "grade", "stills.png")
        sheet.save(p)
        print(p, round(DUR, 1), A0)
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
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
