#!/usr/bin/env python3
"""THE TOURNAMENT in 3D: the same fights as fight.py (scripts, bracket, flashbacks, sound) but the fighters are
posed from the capture's 3D joints and the camera ORBITS the ring while they box; on the final knockout it swings
all the way around.

    python3 stick/box3d.py --stills [t ...]   -> stick/fight/stills3d.png
    python3 stick/box3d.py stick/tournament.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fight as F  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
import track as T  # noqa
from compare import ell, line, rrect, poly, K, W, H  # noqa
from perfect_wave import clamp, font, lerp, prog, smooth, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import text  # noqa
from tryagain2 import clip  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, shift3, to_floor, Cam  # noqa

FPS = 30
Z = 2.0
FLY = 1560
RING = 330
PITCH = 0.22


def hd(f):
    return 0.0 if f == 1 else math.pi


def stance(s, x, f, ph=0.0):
    return pose3(F.STANCE, 0.2 + (s + ph) % 1.6, (x, 0.0), hd(f), S)


def fwd(f):
    return np.array([1.0 if f == 1 else -1.0, 0.0, 0.0])


def ko3(s, t0, x, f):
    u = clamp((s - t0) / 0.6)
    return pose3(F.KO, lerp(0.7, 1.45, u), (x - f * 60 * u, 0.0), hd(f), S)


def fighter_pose(sc, side, s):
    x = F.XL if side == "L" else F.XR
    f = 1 if side == "L" else -1
    nm = sc[side]
    p = stance(s, x, f, 0.0 if side == "L" else 0.7)
    expr = "determined" if nm == "YOU" else ("smug" if nm in ("EGO", "TALENT") else "happy")
    for t0, who, kind in sc["ev"]:
        if who != side:
            continue
        if kind == "dance" and t0 - 0.1 <= s < t0 + 1.6:
            q = pose3(F.DANCE, lerp(0.5, 3.4, clamp((s - t0) / 1.6)), (x - f * 20, 0.0), hd(f), S)
            p = blend3(p, q, smooth(clamp((s - t0 + 0.1) / 0.2)) * (1 - smooth(clamp((s - t0 - 1.45) / 0.15))))
        elif isinstance(kind, tuple) and t0 - 0.08 <= s < t0 + F.PDUR + 0.12:
            a, i, b = F.punch_kind(kind)
            q = pose3(F.STANCE, a + (b - a) * clamp((s - t0) / F.PDUR), (x + f * 25, 0.0), hd(f), S)
            p = blend3(p, q, smooth(clamp((s - t0 + 0.08) / 0.1)) * (1 - smooth(clamp((s - t0 - F.PDUR) / 0.12))))
    for ti, who, kind in F.impacts(sc):
        if who != side and 0 <= s - ti < 0.35:
            k = math.sin(math.pi * (s - ti) / 0.35) * (1.6 if kind[0] == "P" else 1.0)
            p = {j: q - fwd(f) * 34 * k * (1.3 if j in ("head", "neck") else 0.5) for j, q in p.items()}
            expr = "shocked"
    if "fall" in sc and side == "L" and s >= sc["fall"] - 0.05:
        t1 = sc["fall"]
        up0, up1 = sc["up"]
        T1 = t1 + 0.5
        xx = F.XL + 70
        q = pose3(F.TRIP, lerp(0.62, 1.18, clamp((s - (t1 - 0.05)) / 0.55)), (xx, 0.0), hd(-1), S)
        if s >= T1 - 0.08:
            dv = pose3(F.DIVE, lerp(3.3, 3.95, clamp((s - T1) / 0.45)), (xx, 0.0), hd(1), S)
            q = blend3(q, dv, smooth(clamp((s - T1 + 0.08) / 0.16)))
        if s > t1 + 0.3:
            k = smooth(clamp((s - t1 - 0.3) / 0.3)) * (1 - smooth(clamp((s - up0 - 0.2) / 0.3)))
            q = to_floor(q, k)
        if s >= up0 - 0.1:
            g = pose3(F.GETUP, lerp(1.7, 4.6, clamp((s - up0) / (up1 - up0))), (xx, 0.0), hd(1), S)
            q = blend3(q, g, smooth(clamp((s - up0 + 0.1) / 0.25)))
        p = blend3(q, p, smooth(clamp((s - up1 + 0.1) / 0.3))) if s >= up1 - 0.1 else q
        if s < up1:
            expr = "shocked" if s < t1 + 0.6 else "cry"
    if "tired" in sc and side == "R":
        r3 = sc["rounds"][2][0]
        if sc["tired"] <= s < r3 + 0.4:
            q = pose3(F.TIRED, 1.0 + (s - sc["tired"]) * 0.8, (x, 0.0), hd(f), S)
            p = blend3(p, q, smooth(clamp((s - sc["tired"]) / 0.3)) * (1 - smooth(clamp((s - r3 - 0.1) / 0.3))))
        if s >= sc["tired"]:
            expr = "tired"
    tk = F.ko_time(sc)
    if side == sc["ko"] and s >= tk:
        p = blend3(p, ko3(s, tk, F.XR - 50, f), smooth(clamp((s - tk) / 0.1)))
        expr = "shocked"
    if side != sc["ko"] and s >= tk + 0.9 and sc is F.SCRIPTS["final"]:
        p = blend3(p, pose3(F.JOY, 0.9 + (s - tk - 0.9) % 1.6, (x, 0.0), 0.0, S), smooth(clamp((s - tk - 0.9) / 0.3)))
        expr = "happy"
    if nm == "EGO" and any(k == "dance" and t0 <= s < t0 + 1.6 for t0, w, k in sc["ev"]):
        expr = "smug"
    return p, expr, f


def scene_at(t):
    if t < F.SEMI2[0]:
        return "semi1", max(0.0, t - F.SEMI1[0])
    if t < F.FB[0]:
        return "semi2", t - F.SEMI2[0]
    return "final", t - F.FINAL[0]


def yaw_at(t):
    y = 0.75 * math.sin(0.42 * t)
    if t >= F.FINAL[0]:
        tk = F.FINAL[0] + F.ko_time(F.SCRIPTS["final"]) + 0.2
        y += 2 * math.pi * smooth(clamp((t - tk) / 2.4))
    return y


def cam_at(t):
    return Cam(yaw_at(t), PITCH, Z, 0.0, FLY, W)


_BG = {}


def backdrop(yaw):
    if "crowd" not in _BG:
        w, h = 2600, 520
        im = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(3)
        for row in range(10):
            y = 30 + row * 50
            for x in np.arange(0, w, 30):
                sh = int(22 + row * 3 + rng.uniform(-6, 6))
                ell(d, x + rng.uniform(-6, 6) + (15 if row % 2 else 0), y, 12, 13, (sh, sh, sh + 10, 255))
                if rng.uniform() < 0.04:
                    ell(d, x, y - 6, 4, 4, (255, 250, 230, 255))
        _BG["crowd"] = im
    st = Image.new("RGBA", (W * K, H * K), (6, 7, 14, 255))
    cr = _BG["crowd"]
    off = int(((yaw * 900) % 2600) * K)
    for k_ in (-1, 0, 1):
        st.alpha_composite(cr, (k_ * cr.size[0] - off, int(560 * K)))
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).polygon([((W / 2 - 90) * K, 0), ((W / 2 + 90) * K, 0), ((W / 2 + 560) * K, FLY * K), ((W / 2 - 560) * K, FLY * K)],
                              (255, 240, 210, 36))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    return st


CORN = [(-RING, -RING), (RING, -RING), (RING, RING), (-RING, RING)]


def ring_parts(cam):
    """floor + back/front rope sides as draw closures"""
    P = lambda x, y, z: cam.pt(np.array([x, y, z]))   # noqa
    sides = []
    for i in range(4):
        (x0, z0), (x1, z1) = CORN[i], CORN[(i + 1) % 4]
        dep = cam.depth(np.array([(x0 + x1) / 2, 0, (z0 + z1) / 2]))
        sides.append((dep, (x0, z0, x1, z1)))

    def floor(d):
        for dep, (x0, z0, x1, z1) in sides:       # apron skirt (the near sides show)
            if dep < 0:
                poly(d, [P(x0, 0, z0), P(x1, 0, z1), P(x1, -80, z1), P(x0, -80, z0)], (30, 32, 50, 255))
        poly(d, [P(x, 0, z) for x, z in CORN], (170, 176, 196, 255))

    def ropes(d, front):
        for dep, (x0, z0, x1, z1) in sides:
            if (dep < 0) != front:
                continue
            for k, y in enumerate((100, 170, 240)):
                line(d, [P(x0, y, z0), P(x1, y, z1)], ((220, 60, 60) if k == 1 else (240, 240, 245)) + (235,), 5)
        for x, z in CORN:
            dep = cam.depth(np.array([x, 0, z]))
            if (dep < 0) == front:
                a, b = P(x, -80, z), P(x, 270, z)
                line(d, [a, b], (200, 200, 210, 255), 12)
    return floor, ropes


def frame(t):
    if F.FB[0] <= t < F.FB[0] + F.FB[1]:
        return F.frame(t)
    cam = cam_at(t)
    st = backdrop(cam.yaw)
    d = ImageDraw.Draw(st)
    scene, s = scene_at(t)
    sc = F.SCRIPTS[scene]
    FS = F.SCRIPTS["final"]
    t1, (up0, up1), t3 = FS["fall"], FS["up"], F.ko_time(FS)
    laugh = []
    if scene == "final" and t1 + 0.9 <= s < up0 + 0.3:
        laugh = F.laughers(st, s)
    floor, ropes = ring_parts(cam)
    d = ImageDraw.Draw(st)
    floor(d)
    ropes(d, False)
    fs = {}
    if t < F.SEMI1[0]:
        fs = {"YOU": (stance(t, F.XL, 1), "determined", 1), "EGO": (stance(t, F.XR, -1, 0.7), "smug", -1)}
        hits = []
    else:
        for side in ("L", "R"):
            p, e, f = fighter_pose(sc, side, s)
            fs[sc[side]] = (p, e, f)
        hits = [ti for ti, w, k in F.impacts(sc)]
    order = sorted(fs.items(), key=lambda kv: -cam.depth(kv[1][0]["hip"]))
    for nm, (p, e, f) in order:
        gx, gy = cam.pt(np.array([p["hip"][0], 0.0, p["hip"][2]]))
        ell(d, gx, gy + 4, 70 * Z, 14 * Z, (0, 0, 0, 90))
    scr = {}
    for nm, (p, e, f) in order:
        sp = cam.pose(p)
        heading = hd(f)
        F.fighter(st, nm, sp, e, cam.facing(heading), t)
        scr[nm] = sp
    d = ImageDraw.Draw(st)
    ropes(d, True)
    ix, iy = cam.pt(np.array([0.0, 230.0, 0.0]))
    for ti in hits:
        tau = s - ti
        if 0 <= tau < 0.25:
            for k in range(12):
                a = k * math.pi / 6
                r1, r2 = 30 + 260 * tau, 70 + 380 * tau
                line(d, [(ix + r1 * math.cos(a), iy + r1 * math.sin(a)), (ix + r2 * math.cos(a), iy + r2 * math.sin(a))],
                     (255, 240, 180, int(255 * (1 - tau / 0.25))), 7)
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    for nm, sp in scr.items():
        hx, hy = sp["head"]
        PW.spaced(dd, hx, hy - 96, F.NAMES.get(nm, nm), font("Inter-SemiBold.otf", 30),
                  ((246, 200, 90) if nm == "YOU" else (220, 224, 236)) + (255,), 4)
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    F.bracket(st2, t)
    if t < F.HOOK:
        text(im, W / 2, 560, "4 FIGHTERS.", 96, a=smooth(prog(t, 0.2, 0.5)))
        text(im, W / 2, 670, "1 BELT.", 96, col=GOLD, a=smooth(prog(t, 0.6, 0.9)))
    elif scene == "semi1" and 2.0 <= s < 3.7 and "EGO" in scr:
        R.bubble(st2, s, 2.1, 3.6, "LOOK AT ME!", scr["EGO"]["head"][0] + 60, scr["EGO"]["head"][1] - 60, 36)
    elif scene == "final":
        for r0, lab in FS["rounds"]:
            if r0 <= s < r0 + 0.9:
                text(im, W / 2, 600, lab + ("  FINAL" if r0 == 0 else ""), 96, col=GOLD,
                     a=smooth(prog(s, r0, r0 + 0.15)) * (1 - smooth(prog(s, r0 + 0.7, r0 + 0.9))))
        if t1 + 0.9 <= s < up0 + 0.3:
            for i, p in enumerate(laugh):
                hx, hy = p["head"]
                PW.spaced(dd, hx, hy - 80 + 8 * math.sin(s * 14 + i), "HAHAHA", font("InterDisplay-Bold.otf", 38), (255, 255, 255, 255), 2)
            R.bubble(st2, s, t1 + 1.0, up0, "TOO EASY.", scr["TALENT"]["head"][0] + 40, scr["TALENT"]["head"][1] - 60, 36)
        if up1 - 0.3 <= s < up1 + 0.9:
            text(im, W / 2, 600, "HE GOT UP.", 96, col=GOLD, a=smooth(prog(s, up1 - 0.3, up1)) * (1 - smooth(prog(s, up1 + 0.6, up1 + 0.9))))
        if s >= t3 + 1.2:
            text(im, W / 2, 560, "TALENT STARTS FIGHTS.", 70, a=smooth(prog(s, t3 + 1.2, t3 + 1.5)))
            text(im, W / 2, 660, "DISCIPLINE ENDS THEM.", 70, col=GOLD, a=smooth(prog(s, t3 + 1.9, t3 + 2.2)))
        if s >= t3 + 0.9:
            rng = np.random.default_rng(int(t * 10) % 7)
            dc = ImageDraw.Draw(st2)
            for _ in range(90):
                x, y0 = rng.uniform(0, W), rng.uniform(-200, 0)
                y = y0 + ((s - t3 - 0.9) * rng.uniform(300, 600)) % (H + 200)
                dc.rectangle((x * K, y * K, (x + 10) * K, (y + 5) * K), fill=[(246, 200, 90), (230, 70, 60), (255, 255, 255)][int(x) % 3] + (255,))
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    for ti in hits:
        if 0 <= s - ti < 0.12:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(90 * (1 - (s - ti) / 0.12)))))
    for edge in (F.SEMI2[0], F.FINAL[0]):
        if abs(t - edge) < 0.12:
            im = whip(im, 1 - abs(t - edge) / 0.12)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i * F.SPEED / FPS).tobytes()


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 3.0, 5.0, 7.4, 9.8, 12.0, 16.0, 17.6, 19.8, 24.0, 28.0, 31.0, 33.0, 35.0]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (240 * cols, 427 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((240, 427), Image.LANCZOS), ((j % cols) * 240, (j // cols) * 427))
        p = os.path.join(here, "fight", "stills3d.png")
        sheet.save(p)
        print(p, round(F.DUR / F.SPEED, 1))
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, F.audio())
    NF = int(round(F.DUR / F.SPEED * FPS))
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
