#!/usr/bin/env python3
"""TEMPLATE for a new Two Paths reel. Copy it with `python3 stick/produce.py new <name>` and edit the STORY block.

Four archetypes stand on a dark stage. A counter climbs. At their times, three of them break (each with a real CMU
clip). The hero stays. A payoff, then the two-line ending. Everything you normally change is in the STORY block.

    python3 stick/<name>.py --stills [t ...]   -> stick/<name>/stills.png
    python3 stick/<name>.py stick/<name>.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lift2  # noqa  (the stage, the classic thick glossy stick body, the red scarf)
import rooftop as RT  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
import brand  # noqa  (channel name at the top: every reel)
from compare import ell, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face  # noqa
from money import put, track, text  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
FACE = -math.pi / 2              # heading that faces the camera

# =============================================================== STORY (edit this block)
NAME = os.path.splitext(os.path.basename(__file__))[0]
TITLE = "EGO vs FEAR vs ??? vs ANGER: Who Stays? 🔥 #shorts"
COMMENT = "Which one are you? 👇"
MUSIC, MUSIC_AT = "The Escalation.mp3", 290.0          # track in study/music + where in it to start
SPEED = 1.15                                          # applied at render (constitution rule 6)
DUR = 22.0                                            # story seconds
CHARS = {   # name: x position, body colour, label colour
    "FEAR": (-345.0, (170, 130, 245), (190, 160, 255)),
    "EGO": (-115.0, (245, 205, 70), (255, 214, 90)),
    "???": (115.0, (34, 34, 42), (200, 200, 210)),
    "ANGER": (345.0, (240, 85, 70), (255, 110, 90)),
}
HERO = "???"
IDLE = ("079/79_73", 0.5, 2.0)                        # clip, loop start, loop length
BREAK = {   # who breaks, when (story s), with which clip (name, t0, t1), the face
    "EGO": (6.0, ("090/90_18", 0.7, 1.45), "shocked"),
    "FEAR": (11.0, ("079/79_71", 0.5, 2.5), "sad"),
    "ANGER": (16.0, ("079/79_74", 0.5, 2.5), "angry"),
}
COUNTER = ("DAY", 1, 30)                              # label, from, to (climbs over the story)
LINES = [(0.0, "4 START. 1 STAYS."), (5.0, "EGO NEEDS AN AUDIENCE."), (10.0, "FEAR QUITS FIRST."),
         (15.0, "ANGER BURNS OUT."), (18.5, "??? JUST STAYS.")]
SHOTS = [(0.0, "wide"), (4.5, "EGO"), (9.5, "FEAR"), (14.5, "ANGER"), (18.5, "???")]   # a new picture every 5 s
END = 19.5
ENDING = ("THEY QUIT LOUD.", "HE STAYED QUIET.")
# =============================================================== end of STORY


def counter(s):
    lab, a, b = COUNTER
    return f"{lab} {int(lerp(a, b, clamp(s / END)))}"


def shot(s):
    return [sh for t0, sh in SHOTS if s >= t0][-1]


def camera(s):
    sh = shot(s)
    t0 = [t0 for t0, x in SHOTS if s >= t0][-1]
    if sh == "wide":
        tgt, dist = (0.0, 175, 0.0), 1600
    else:
        tgt, dist = (CHARS[sh][0], 190, 0.0), 620
    dist *= 1 - 0.06 * smooth(clamp((s - t0) / 4))     # slow push-in on every shot
    return PCam(tgt, 0.0, 0.12, dist, 1500, W, H, 0.52)


def pose_of(nm, s):
    x = CHARS[nm][0]
    clip_, a, L = IDLE
    p = pose3(clip_, a + (s * 1.0 + x * 0.003) % L, (x, 0.0), FACE, S)
    expr = "determined" if nm == HERO else "neutral"
    if nm in BREAK and s >= BREAK[nm][0]:
        tb, (c2, t0, t1), expr = BREAK[nm]
        q = pose3(c2, min(t1, t0 + (s - tb)), (x, 0.0), FACE, S)
        p = blend3(p, q, smooth(clamp((s - tb) / 0.2)))
    low = min(p["fl"][1], p["fr"][1])
    p = {j: v - np.array([0, low - 4, 0]) for j, v in p.items()}
    return p, expr


def frame_story(s):
    return np.asarray(brand.tag(Image.fromarray(_frame(s)).convert("RGBA")).convert("RGB"))


def _frame(s):
    cam = camera(s)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    lift2.stage(st, cam, s)
    heads = {}
    for nm in sorted(CHARS, key=lambda n: -cam.depth((CHARS[n][0], 0, 0))):
        p, expr = pose_of(nm, s)
        if min(cam.depth(v) for v in p.values()) < 160:
            continue
        lift2.spot(st, cam, CHARS[nm][0], 1.0 if nm == HERO or nm not in BREAK or s < BREAK[nm][0] else 0.3)
        sp = cam.pose(p)
        z = cam.scale_at(p["hip"])
        lift2.figure2(st, sp, S * z, light=(0.4, -0.9), body=CHARS[nm][1])
        d = ImageDraw.Draw(st)
        if nm == HERO:
            hx, hy = sp["head"]
            for s_ in (-1, 1):
                ell(d, hx + s_ * 9 * z, hy + 2 * z, 4.5 * z, 5.5 * z, (245, 245, 250, 255))
            lift2.scarf(st, sp, z, s)
        else:
            face(d, sp, expr, 1, s)
        heads[nm] = sp["head"]
    im = RT.post(st.resize((W, H), Image.LANCZOS))
    d = ImageDraw.Draw(im)
    if s < END:                                    # HUD: counter + the one-line label
        d.rounded_rectangle((W / 2 - 170, 90, W / 2 + 170, 210), 22, fill=(10, 10, 16, 230), outline=(255, 255, 255, 60), width=2)
        PW.spaced(d, W / 2, 104, counter(s), font("InterDisplay-Bold.otf", 76), (255, 255, 255, 255), 4)
        t0, ln = [(t0, l) for t0, l in LINES if s >= t0][-1]
        PW.spaced(d, W / 2, 250, ln, font("InterDisplay-Bold.otf", 46), (255, 255, 255, int(255 * smooth(prog(s, t0, t0 + 0.2)))), 4)
    else:                                          # payoff + the two-line ending
        v = s - END
        text(im, W / 2, 230, ENDING[0], 100, a=smooth(prog(v, 0.1, 0.4)))
        text(im, W / 2, 360, ENDING[1], 76, col=GOLD, a=smooth(prog(v, 0.8, 1.1)))
    for t0, _ in SHOTS[1:]:                        # whip-pan on every cut
        if abs(s - t0) < 0.1:
            im = whip(im, 1 - abs(s - t0) / 0.1)
    return np.asarray(im.convert("RGB"))


VDUR = DUR / SPEED
NF = int(round(VDUR * FPS))


def render(i):
    return frame_story(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR), 0.0, 1.0, fin=0.05, fout=0.8)
    for nm, (tb, _, _) in BREAK.items():           # a hit on every break
        at = tb / SPEED
        mix_in(out, noise(0.6, 5, lo=60, hi=6000)[:int(0.6 * SR)] * env(int(0.6 * SR), 0.002, 0.5), at, 0.6, 0.0)
        mix_in(out, tone(50, 0.6, (1, 0.5), a=0.001, d=0.5), at, 0.6, 0.0)
    for t0, _ in SHOTS[1:]:                        # a whoosh on every cut
        mix_in(out, noise(0.25, 3, lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2, t0 / SPEED - 0.2, 0.2, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 3.0, 6.3, 8.0, 11.3, 13.0, 16.3, 18.8, 20.0, 21.5]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "24",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(3) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
