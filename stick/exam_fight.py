#!/usr/bin/env python3
"""TALENT vs EGO vs LUCK vs DISCIPLINE: THE EXAM. Starts in the ring (DISCIPLINE goes down), "30 DAYS EARLIER...":
4 students, one exam. Every time one of them loses in real life we cut to the 3D orbit ring where a rival knocks him
out: TALENT drops EGO (selfies), DISCIPLINE drops LUCK ("I'LL JUST GUESS."), TALENT drops DISCIPLINE (a failed practice
test, the opening shot) - he gets up, grinds, and in the final TALENT runs out of gas. F, F, B, A+.
(Based on phone.py.) OLD NOTES: THE REAL OPPONENT. 4 students, 30 days to the exam. Every time one picks up the phone the room flashes into a
ring and PHONE fights him (the 3D orbit ring of box3d). EGO (selfie), LUCK ("I'LL JUST GUESS."), TALENT ("5 MINUTES
ONLY.") are knocked out. DISCIPLINE is knocked down at 2 AM, gets up, locks the phone in the drawer, and knocks
PHONE out. Exam day: F, F, F, A+.  YOUR REAL OPPONENT / IS IN YOUR POCKET.
Motion: sitting 13_04 + typing 79_85 / phone 79_80 upper bodies, sad 79_71; the ring uses fight.py's capture.

    python3 stick/phone.py --stills [t ...]   -> stick/phone/stills.png
    python3 stick/phone.py stick/real-opponent.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import box3d as B  # noqa
import fight as F  # noqa
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, rrect, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, to_floor, Cam  # noqa

FPS, SR = 30, 44100
SPEED = 1.25
SIT, TYPE, SCROLL, SAD = "013/13_04", "079/79_85", "079/79_80", "079/79_71"
NAMES = {"YOU": "DISCIPLINE"}
SCOL = {"EGO": (140, 80, 200), "LUCK": (70, 175, 95), "TALENT": (222, 178, 60), "YOU": None}
WHO = ["EGO", "LUCK", "TALENT", "YOU"]

# ---------------------------------------------------------------- timeline (story time)
SEG = [("ring:HOOK", 2.5), ("hook", 1.3),
       ("room:EGO:scroll", 1.0), ("ring:EGO", 3.0),
       ("room:LUCK:scroll", 1.0), ("ring:LUCK", 3.0),
       ("room:TALENT:scroll", 1.0), ("room:YOU:type", 1.3), ("ring:YOU1", 5.2), ("room:YOU:drawer", 1.3), ("ring:YOU2", 4.4),
       ("exam", 2.6), ("end", 2.8)]
T0 = []
_t = 0.0
for _n, _d in SEG:
    T0.append(_t)
    _t += _d
DUR = _t
NF = int(round(DUR / SPEED * FPS))
_I = {n: T0[j] for j, (n, _) in enumerate(SEG)}
DAYS = [(0.0, 30), (_I["room:EGO:scroll"], 30), (_I["room:LUCK:scroll"], 22), (_I["room:TALENT:scroll"], 15),
        (_I["room:YOU:type"], 11), (_I["room:YOU:drawer"], 9), (_I["ring:YOU2"], 1), (_I["exam"], 1), (_I["exam"] + 0.3, 0)]


def seg_at(t):
    i = max(j for j in range(len(SEG)) if T0[j] <= t) if t < DUR else len(SEG) - 1
    return i, SEG[i][0], t - T0[i]


def days_left(t):
    xs, ys = zip(*DAYS)
    return int(round(np.interp(t, xs, ys)))


# ---------------------------------------------------------------- the ring fights
def ring_script(name):
    if name == "EGO":         # TALENT drops EGO
        return {"L": "TALENT", "R": "EGO", "ev": [(0.1, "R", "dance"), (1.4, "L", ("J", 0)), (1.8, "L", ("J", 2)), (2.2, "L", ("P", 0))],
                "ko": "R", "len": 3.0}
    if name == "LUCK":        # DISCIPLINE drops LUCK
        return {"L": "YOU", "R": "LUCK", "ev": [(0.2, "R", ("J", 2)), (0.6, "L", ("J", 0)), (1.0, "R", ("J", 3)), (1.4, "L", ("J", 1)),
                                                (1.8, "L", ("J", 4)), (2.2, "L", ("P", 1))], "ko": "R", "len": 3.0}
    if name in ("HOOK", "YOU1"):   # TALENT drops DISCIPLINE (the opening shot)
        return {"L": "YOU", "R": "TALENT", "ev": [(0.2, "L", ("J", 0)), (0.5, "R", ("J", 2)), (0.85, "R", ("P", 1))],
                "fall": 0.85 + F.PDUR * 0.7, "up": (0.85 + F.PDUR * 0.7 + 2.0, 0.85 + F.PDUR * 0.7 + 3.2), "ko": None, "len": 5.2}
    return {"L": "YOU", "R": "TALENT", "ev": [(0.2, "R", ("J", 1)), (0.6, "L", ("J", 0)), (1.0, "R", ("J", 3)), (1.4, "L", ("J", 2)),
                                               (1.8, "L", ("J", 1)), (2.2, "L", ("J", 4)), (2.6, "L", ("P", 2))],
            "ko": "R", "tiredR": (1.3, 9.0), "joy": True, "len": 4.4}


RINGS = {k: ring_script(k) for k in ("HOOK", "EGO", "LUCK", "YOU1", "YOU2")}


def ko_t(sc):
    if not sc.get("ko"):
        return 99.0
    return [ti for ti, who, k in F.impacts(sc) if who != sc["ko"]][-1]


def ring_pose(sc, side, s):
    x = F.XL if side == "L" else F.XR
    f = 1 if side == "L" else -1
    nm = sc[side]
    p = B.stance(s, x, f, 0.0 if side == "L" else 0.7)
    expr = "determined" if nm in ("YOU", "PHONE") else ("smug" if nm in ("EGO", "TALENT") else "happy")
    for t0, who, kind in sc["ev"]:
        if who != side:
            continue
        if kind == "dance" and t0 - 0.1 <= s < t0 + 1.3:
            q = pose3(F.DANCE, lerp(0.5, 3.0, clamp((s - t0) / 1.3)), (x - f * 20, 0.0), B.hd(f), S)
            p = blend3(p, q, smooth(clamp((s - t0 + 0.1) / 0.2)) * (1 - smooth(clamp((s - t0 - 1.15) / 0.15))))
            expr = "smug"
        elif isinstance(kind, tuple) and t0 - 0.08 <= s < t0 + F.PDUR + 0.12:
            a, i, b = F.punch_kind(kind)
            q = pose3(F.STANCE, a + (b - a) * clamp((s - t0) / F.PDUR), (x + f * 25, 0.0), B.hd(f), S)
            p = blend3(p, q, smooth(clamp((s - t0 + 0.08) / 0.1)) * (1 - smooth(clamp((s - t0 - F.PDUR) / 0.12))))
    for ti, who, kind in F.impacts(sc):
        if who != side and 0 <= s - ti < 0.35:
            k = math.sin(math.pi * (s - ti) / 0.35) * (1.6 if kind[0] == "P" else 1.0)
            p = {j: q - B.fwd(f) * 34 * k * (1.3 if j in ("head", "neck") else 0.5) for j, q in p.items()}
            expr = "shocked"
    if "tiredR" in sc and side == "R" and sc["tiredR"][0] <= s < ko_t(sc):
        q = pose3(F.TIRED, 1.0 + (s - sc["tiredR"][0]) * 0.8, (x, 0.0), B.hd(f), S)
        p = blend3(p, q, smooth(clamp((s - sc["tiredR"][0]) / 0.3)) * 0.85)
        expr = "tired"
    if "tiredL" in sc and side == "L" and sc["tiredL"][0] <= s:
        q = pose3(F.TIRED, 1.0 + (s - sc["tiredL"][0]) * 0.8, (x, 0.0), B.hd(f), S)
        p = blend3(p, q, smooth(clamp((s - sc["tiredL"][0]) / 0.3)))
        expr = "tired"
    if "fall" in sc and side == "L" and s >= sc["fall"] - 0.05:
        t1 = sc["fall"]
        up0, up1 = sc["up"]
        xx = F.XL + 70
        q = pose3(F.TRIP, lerp(0.62, 1.18, clamp((s - (t1 - 0.05)) / 0.55)), (xx, 0.0), B.hd(-1), S)
        if s >= t1 + 0.42:
            dv = pose3(F.DIVE, lerp(3.3, 3.95, clamp((s - t1 - 0.5) / 0.45)), (xx, 0.0), B.hd(1), S)
            q = blend3(q, dv, smooth(clamp((s - t1 - 0.42) / 0.16)))
        if s > t1 + 0.3:
            q = to_floor(q, smooth(clamp((s - t1 - 0.3) / 0.3)) * (1 - smooth(clamp((s - up0 - 0.2) / 0.3))))
        if s >= up0 - 0.1:
            g = pose3(F.GETUP, lerp(1.7, 4.6, clamp((s - up0) / (up1 - up0))), (xx, 0.0), B.hd(1), S)
            q = blend3(q, g, smooth(clamp((s - up0 + 0.1) / 0.25)))
        p = blend3(q, p, smooth(clamp((s - up1 + 0.1) / 0.3))) if s >= up1 - 0.1 else q
        if s < up1:
            expr = "shocked" if s < t1 + 0.6 else "cry"
    tk = ko_t(sc)
    if side == sc.get("ko") and s >= tk:
        p = blend3(p, B.ko3(s, tk, x - f * 30, f), smooth(clamp((s - tk) / 0.1)))
        expr = "shocked"
    if sc.get("joy") and side != sc["ko"] and s >= tk + 0.7:
        p = blend3(p, pose3(F.JOY, 0.9 + (s - tk - 0.7) % 1.6, (x, 0.0), 0.0, S), smooth(clamp((s - tk - 0.7) / 0.3)))
        expr = "happy"
    return p, expr, f


def draw_phone_fighter(st, sp, f):
    figure(st, sp, B.Z * S, light=(0.4, -0.9), body=(40, 42, 50))
    d = ImageDraw.Draw(st)
    hx, hy = sp["head"]
    z = B.Z
    rrect(d, (hx - 26 * z, hy - 44 * z, hx + 26 * z, hy + 44 * z), 10, (16, 16, 20, 255))
    rrect(d, (hx - 21 * z, hy - 37 * z, hx + 21 * z, hy + 37 * z), 7, (90, 170, 255, 255))
    for k in range(4):     # app icons
        for j in range(3):
            rrect(d, (hx - 17 * z + j * 12 * z, hy - 30 * z + k * 14 * z, hx - 9 * z + j * 12 * z, hy - 22 * z + k * 14 * z), 2,
                  [(255, 80, 120), (255, 200, 60), (120, 230, 120)][(k + j) % 3] + (255,))
    for side in ("hl", "hr"):
        ell(d, sp[side][0], sp[side][1], 15 * z, 15 * z, (30, 30, 36, 255))


def ring_frame(name, s, t):
    sc = RINGS[name]
    yaw = 0.7 * math.sin(0.5 * t)
    if sc.get("joy"):
        yaw += 2 * math.pi * smooth(clamp((s - ko_t(sc) - 0.2) / 2.2))
    cam = Cam(yaw, B.PITCH, B.Z, 0.0, B.FLY, W)
    st = B.backdrop(yaw)
    floor, ropes = B.ring_parts(cam)
    d = ImageDraw.Draw(st)
    laugh = []
    if "fall" in sc and sc["fall"] + 0.8 <= s < sc["up"][0] + 0.3:
        laugh = F.laughers(st, s)
    floor(d)
    ropes(d, False)
    fs = {}
    for side in ("L", "R"):
        p, e, f = ring_pose(sc, side, s)
        fs[sc[side]] = (p, e, f)
    order = sorted(fs.items(), key=lambda kv: -cam.depth(kv[1][0]["hip"]))
    d = ImageDraw.Draw(st)
    for nm, (p, e, f) in order:
        gx, gy = cam.pt(np.array([p["hip"][0], 0.0, p["hip"][2]]))
        ell(d, gx, gy + 4, 70 * B.Z, 14 * B.Z, (0, 0, 0, 90))
    scr = {}
    for nm, (p, e, f) in order:
        sp = cam.pose(p)
        if nm == "PHONE":
            draw_phone_fighter(st, sp, cam.facing(B.hd(f)))
        else:
            F.fighter(st, nm, sp, e, cam.facing(B.hd(f)), t)
        scr[nm] = sp
    d = ImageDraw.Draw(st)
    ropes(d, True)
    ix, iy = cam.pt(np.array([0.0, 230.0, 0.0]))
    hits = [ti for ti, w, k in F.impacts(sc)]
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
        PW.spaced(dd, hx, hy - (130 if nm == "PHONE" else 96), NAMES.get(nm, nm), font("InterDisplay-Bold.otf", 34),
                  ((246, 200, 90) if nm == "YOU" else (120, 190, 255) if nm == "PHONE" else (220, 224, 236)) + (255,), 4)
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    if laugh:
        for i, p in enumerate(laugh):
            hx, hy = p["head"]
            PW.spaced(dd, hx, hy - 80 + 8 * math.sin(s * 14 + i), "HAHAHA", font("InterDisplay-Bold.otf", 38), (255, 255, 255, 255), 2)
    if "fall" in sc:
        up1 = sc["up"][1]
        if up1 - 0.3 <= s < up1 + 1.0:
            text(im, W / 2, 560, "HE GOT UP.", 96, col=GOLD, a=smooth(prog(s, up1 - 0.3, up1)) * (1 - smooth(prog(s, up1 + 0.7, up1 + 1.0))))
    tk = ko_t(sc)
    if s >= tk + 0.1 and sc.get("ko") and not sc.get("joy"):
        text(im, W / 2, 560, "K.O.", 140, col=(230, 70, 60), a=smooth(prog(s, tk + 0.1, tk + 0.3)))
    if sc.get("joy") and s >= tk + 0.6:
        text(im, W / 2, 560, "K.O.", 140, col=GOLD, a=smooth(prog(s, tk + 0.6, tk + 0.9)))
    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    for ti in hits:
        if 0 <= s - ti < 0.12:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(90 * (1 - (s - ti) / 0.12)))))
    return im


# ---------------------------------------------------------------- the study rooms
def seated(upper, ct_u, ct_sit, x, floor, sc, f=1):
    """legs from the sitting capture, upper body (neck/head/arms) from another capture, joined at the hip"""
    lo = clip(SIT).pts(ct_sit, x0=0, floor=floor, scale=sc, x_lock=x, facing=f)
    if upper is None:
        return lo
    up = clip(upper).pts(ct_u, x0=0, floor=floor, scale=sc, x_lock=x, facing=f)
    dx, dy = lo["hip"][0] - up["hip"][0], lo["hip"][1] - up["hip"][1]
    out = dict(lo)
    for j in ("neck", "head", "el", "hl", "er", "hr"):
        out[j] = (up[j][0] + dx, up[j][1] + dy)
    return out


def student(st, nm, p, sc, expr, t, f=1):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    if SCOL[nm]:
        outfit(d, p, SCOL[nm], f, legs=False)
    face(d, p, expr, f, t)
    z = sc / S
    if nm == "YOU":
        nx, ny = p["neck"]
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    if nm == "EGO" and expr != "tired":
        hx, hy = p["head"]
        rrect(d, (hx - 4 * z, hy - 10 * z, hx + 30 * z, hy + 2 * z), 4, (12, 12, 16, 255))


def phone_in_hand(st, p, sc, glow=True):
    z = sc / S
    q = p["hr"] if p["hr"][0] > p["hl"][0] else p["hl"]
    d = ImageDraw.Draw(st)
    if glow:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((q[0] - 140 * z) * K, (q[1] - 140 * z) * K, (q[0] + 140 * z) * K, (q[1] + 100 * z) * K), (90, 170, 255, 70))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
        d = ImageDraw.Draw(st)
    rrect(d, (q[0] - 8 * z, q[1] - 30 * z, q[0] + 10 * z, q[1] + 2 * z), 3, (16, 16, 20, 255))
    rrect(d, (q[0] - 5 * z, q[1] - 26 * z, q[0] + 7 * z, q[1] - 2 * z), 2, (120, 190, 255, 255))


def desk(d, x0, floor, z, laptop=True, lamp=True, drawer=0.0):
    x1 = x0 + 260 * z
    ty = floor - 150 * z
    rrect(d, (x0, ty, x1, ty + 16 * z), 4, (120, 84, 54, 255))
    line(d, [(x1 - 14 * z, ty + 16 * z), (x1 - 14 * z, floor)], (100, 70, 46, 255), 8 * z)
    rrect(d, (x0 + 60 * z, ty + 16 * z, x1 - 20 * z, ty + 70 * z), 4, (104, 72, 48, 255))   # drawer
    if drawer > 0:
        ox = 60 * z * drawer
        rrect(d, (x0 + 60 * z - ox, ty + 22 * z, x0 + 150 * z - ox, ty + 64 * z), 3, (130, 92, 60, 255))
    ell(d, x0 + 160 * z, ty + 44 * z, 6 * z, 4 * z, (220, 190, 110, 255))
    if laptop:
        rrect(d, (x0 + 20 * z, ty - 6 * z, x0 + 120 * z, ty), 2, (70, 74, 86, 255))
        poly(d, [(x0 + 30 * z, ty - 6 * z), (x0 + 50 * z, ty - 86 * z), (x0 + 56 * z, ty - 86 * z), (x0 + 38 * z, ty - 6 * z)], (60, 64, 76, 255))
    if lamp:
        line(d, [(x1 - 50 * z, ty), (x1 - 50 * z, ty - 120 * z), (x1 - 100 * z, ty - 150 * z)], (40, 40, 46, 255), 5 * z)
        poly(d, [(x1 - 130 * z, ty - 140 * z), (x1 - 80 * z, ty - 172 * z), (x1 - 70 * z, ty - 148 * z)], (230, 200, 120, 255))


def clock_txt(name, s, dur):
    if name.startswith("room:TALENT:scroll"):
        h = int(lerp(23, 28, smooth(clamp((s - 0.5) / 1.1)))) % 24
        return f"{h:02d}:{int(s * 97) % 60:02d}"
    if name.startswith("room:YOU:type"):
        return "02:00"
    if name.startswith("room:YOU:drawer"):
        return f"{(5 + int(s * 9)) % 24:02d}:{int(s * 371) % 60:02d}" if s > 0.9 else "02:14"
    return {"EGO": "23:41", "LUCK": "00:30", "TALENT": "04:03"}.get(name.split(":")[1], "")


def room_frame(name, s, t):
    _, nm, mode = name.split(":")
    z = 2.0
    sc = S * z
    fl = 1500
    st = Image.new("RGBA", (W * K, H * K), (12, 12, 20, 255))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, fl * K), (22, 22, 34, 255))
    rrect(d, (80, 300, 380, 640), 6, (50, 44, 40, 255))           # window
    d.rectangle((96 * K, 316 * K, 364 * K, 624 * K), (8, 12, 30, 255))
    ell(d, 300, 400, 26, 26, (236, 232, 210, 255))
    ell(d, 780, 360, 90, 90, (230, 230, 236, 255))                # wall clock
    ell(d, 780, 360, 80, 80, (30, 30, 40, 255))
    d.rectangle((0, fl * K, W * K, H * K), (40, 34, 30, 255))
    x = 330
    desk(d, x + 130, fl, z)
    if mode == "type":     # the graded practice test on the desk
        rrect(d, (x + 260, fl - 150 * z - 70, x + 330, fl - 150 * z - 2), 3, (248, 248, 242, 255))
        PW.spaced(d, (x + 295) * K, (fl - 150 * z - 66) * K, "F", font("InterDisplay-Bold.otf", 52 * K), (220, 40, 40, 255), 0)
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((x + 200) * K, (fl - 600) * K, (x + 900) * K, (fl + 60) * K), (255, 210, 140, 40))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
    d = ImageDraw.Draw(st)
    rrect(d, (x - 90, fl - 110 * z * 0.62, x + 60, fl), 6, (70, 50, 40, 255))   # chair
    expr = "determined"
    ph = False
    if mode in ("scroll", "scroll2"):
        p = seated(SCROLL, 2.0 + (s * 0.6) % 4.0, 6.9 + s * 0.2, x, fl, sc)
        ph = True
        expr = "happy" if nm in ("EGO", "LUCK") else "smug"
        if nm == "TALENT" and s > 1.1:
            expr = "tired"
    elif mode == "sleep":
        p = seated(SAD, 2.6, 6.9, x, fl, sc)
        expr = "tired"
    elif mode == "type":
        p = seated(SAD, 1.2 + s * 1.2, 6.9, x, fl, sc)      # the practice test came back: F
        expr = "sad"
    else:   # drawer: the phone goes in, then he studies (time-lapse)
        p = seated(TYPE, 1.5 + (s * 1.6) % 4.5, 6.9, x, fl, sc)
    # the student's paper
    student(st, nm, p, sc, expr, t)
    if ph:
        phone_in_hand(st, p, sc)
    if mode == "sleep":    # phone glowing on the desk
        d = ImageDraw.Draw(st)
        rrect(d, (x + 330, fl - 150 * z - 6, x + 380, fl - 150 * z), 2, (120, 190, 255, 255))
    if False:
        d = ImageDraw.Draw(st)
        k = smooth(clamp(s / 0.5))
        q = p["hr"]
        px, py = lerp(q[0], x + 130 + 105 * z, k), lerp(q[1], fl - 150 * z + 40 * z, k) - 80 * math.sin(math.pi * k)
        rrect(d, (px - 9, py - 16, px + 9, py + 16), 3, (16, 16, 20, 255))
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    PW.spaced(dd, 780, 340, clock_txt(name, s, 0), font("InterDisplay-Bold.otf", 40), (240, 240, 245, 255), 2)
    PW.spaced(dd, W / 2, 760, NAMES.get(nm, nm), font("InterDisplay-Bold.otf", 46), ((246, 200, 90) if nm == "YOU" else (220, 224, 236)) + (255,), 6)
    st2 = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    hx, hy = p["head"]
    bub = {"EGO": "JUST ONE SELFIE.", "LUCK": "I'LL JUST GUESS.", "TALENT": "I GET IT FAST."}

    if mode == "drawer":
        a = smooth(prog(s, 0.1, 0.3))
        if int(s * 14) % 2 == 0:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 18)))

    im.alpha_composite(st2.resize((W, H), Image.LANCZOS))
    return im


# ---------------------------------------------------------------- the row of desks (hook) and the exam
def row_frame(t, exam=False, s=0.0):
    z = 1.12
    sc = S * z
    fl = 1180
    st = Image.new("RGBA", (W * K, H * K), (12, 12, 20, 255))
    d = ImageDraw.Draw(st)
    d.rectangle((0, 0, W * K, fl * K), (20, 20, 32, 255) if not exam else (40, 40, 52, 255))
    d.rectangle((0, fl * K, W * K, H * K), (40, 34, 30, 255))
    ps = []
    for i, nm in enumerate(WHO):
        x = 70 + i * 262
        desk(d, x + 30, fl, z * 0.8, laptop=not exam, lamp=not exam)
        if exam:
            p = seated(None, 0, 6.9, x, fl, sc)
        else:
            p = seated(TYPE, 1.5 + (t * 1.2 + i * 0.7) % 4.5, 6.9, x, fl, sc)
        student(st, nm, p, sc, ("happy" if (exam and nm == "YOU" and s > 1.6) else "sad" if (exam and s > 1.6) else "determined"), t)
        d = ImageDraw.Draw(st)
        ps.append((nm, x, p))
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    for nm, x, p in ps:
        PW.spaced(dd, x + 40, p["head"][1] - 70, NAMES.get(nm, nm), font("Inter-SemiBold.otf", 24),
                  ((246, 200, 90) if nm == "YOU" else (220, 224, 236)) + (255,), 3)
    if exam:
        for i, (nm, x, p) in enumerate(ps):
            grade = {"YOU": "A+", "TALENT": "B"}.get(nm, "F")
            col = (40, 170, 80) if nm == "YOU" else ((230, 160, 40) if nm == "TALENT" else (220, 40, 40))
            t0 = 0.6 + 0.3 * i
            if s >= t0:
                k = min(1.0, 0.4 + 0.6 * smooth(clamp((s - t0) / 0.15))) * (1 + 0.25 * (1 - smooth(clamp((s - t0) / 0.2))))
                bx, by = x + 40, p["head"][1] - 190
                w_ = 90 * k
                dd = ImageDraw.Draw(im)
                dd.rounded_rectangle((bx - w_, by - w_ * 0.8, bx + w_, by + w_ * 0.8), int(16 * k), fill=(255, 255, 255, 245),
                                     outline=col + (255,), width=int(8 * k))
                f_ = font("InterDisplay-Bold.otf", int(90 * k))
                tw = dd.textlength(grade, font=f_)
                dd.text((bx - tw / 2, by - 56 * k), grade, font=f_, fill=col + (255,))
        text(im, W / 2, 300, "EXAM DAY.", 100, a=smooth(prog(s, 0.0, 0.3)))
    else:
        text(im, W / 2, 330, "30 DAYS.", 100, a=smooth(prog(t, 0.1, 0.4)))
        text(im, W / 2, 450, "1 EXAM.", 100, col=GOLD, a=smooth(prog(t, 0.6, 0.9)))
    return im


def frame(t):
    i, name, s = seg_at(t)
    if name == "end":
        im = Image.new("RGBA", (W, H), (4, 5, 10, 255))
        text(im, W / 2, 820, "TALENT STARTS FIGHTS.", 80, a=smooth(prog(s, 0.1, 0.4)))
        text(im, W / 2, 940, "DISCIPLINE ENDS THEM.", 80, col=GOLD, a=smooth(prog(s, 0.7, 1.0)))
    elif name == "hook":
        im = row_frame(t)
    elif name == "exam":
        im = row_frame(t, True, s)
    elif name == "ring:HOOK":
        sc = RINGS["HOOK"]
        fz = sc["fall"] + 0.55
        im = ring_frame("HOOK", min(s, fz), min(t, fz))
        if s >= fz:
            a = np.asarray(im.convert("RGB"), np.float32)
            g = a.mean(axis=2, keepdims=True)
            im = Image.fromarray(np.clip(g * 0.75 + a * 0.15, 0, 255).astype(np.uint8)).convert("RGBA")
            text(im, W / 2, 600, "30 DAYS EARLIER...", 84, a=smooth(prog(s, fz, fz + 0.2)))
    elif name.startswith("ring:"):
        im = ring_frame(name.split(":")[1], s, t)
    else:
        im = room_frame(name, s, t)
        a = np.asarray(im.convert("RGB"), np.float32)
        g = a.mean(axis=2, keepdims=True)
        a = (g * 0.55 + a * 0.45) * np.array([0.82, 0.92, 1.12])
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
        cap = {"room:EGO:scroll": "SELFIES.", "room:LUCK:scroll": "GUESSING.", "room:TALENT:scroll": "NEVER PRACTICES.",
               "room:YOU:type": "PRACTICE TEST: F.", "room:YOU:drawer": "AGAIN. EVERY NIGHT."}[name]
        text(im, W / 2, 1580, cap, 84, col=(GOLD if name == "room:YOU:drawer" else (246, 240, 226)), a=smooth(prog(s, 0.05, 0.2)))
    dd = ImageDraw.Draw(im)
    if name not in ("end", "ring:HOOK"):
        PW.spaced(dd, 940, 40, "DAYS LEFT", font("Inter-SemiBold.otf", 24), (200, 206, 224, 255), 4)
        dl = days_left(t)
        PW.spaced(dd, 940, 70, str(dl), font("InterDisplay-Bold.otf", 96), ((230, 70, 60) if dl <= 3 else (246, 246, 250)) + (255,), 2)
    # ring flashes: white + a bell
    for j in range(1, len(SEG)):
        e = T0[j]
        if SEG[j][0].startswith("ring:") or SEG[j - 1][0].startswith("ring:"):
            if 0 <= t - e < 0.15:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(220 * (1 - (t - e) / 0.15)))))
        elif abs(t - e) < 0.1:
            im = whip(im, 1 - abs(t - e) / 0.1)
    return np.asarray(im.convert("RGB"))


def render(i):
    return frame(i * SPEED / FPS).tobytes()


MUSIC, HIT = "Rynos Theme.mp3", 53.0


def audio():
    vd = DUR / SPEED
    n = int(vd * SR)
    out = np.zeros((n, 2))
    iy = [j for j, (nm, _) in enumerate(SEG) if nm == "ring:YOU2"][0]
    ko2 = (T0[iy] + ko_t(RINGS["YOU2"])) / SPEED
    put(out, track(MUSIC, HIT - ko2, vd), 0.0, 1.1, fin=0.02, fout=1.0)
    for j, (nm, d_) in enumerate(SEG):
        if nm.startswith("ring:"):
            at = T0[j] / SPEED
            mix_in(out, tone(1400, 0.8, (1, 2.7, 5.4), a=0.002, d=0.6), at, 0.12, 0.0)
            sc = RINGS[nm.split(":")[1]]
            for ti, who, kind in F.impacts(sc):
                th = (T0[j] + ti) / SPEED
                mix_in(out, noise(0.2, 3 + int(th * 10), lo=80, hi=2500)[:int(0.2 * SR)] * env(int(0.2 * SR), 0.001, 0.08), th,
                       0.9 if kind[0] == "P" else 0.5, 0.0)
            if "fall" in sc:
                l0 = (T0[j] + sc["fall"] + 0.8) / SPEED
                for k in range(14):
                    mix_in(out, noise(0.12, 30 + k, lo=400, hi=2400)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.01, 0.06), l0 + k * 0.11, 0.12, 0.0)
    ie = [j for j, (nm, _) in enumerate(SEG) if nm == "exam"][0]
    for i in range(4):
        mix_in(out, tone(180 if i < 3 else 880, 0.4, (1, 2), a=0.002, d=0.3), (T0[ie] + 0.6 + 0.3 * i) / SPEED, 0.2, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((vd - tt) / 0.5, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "examfight"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.8, 3.0, 5.6, 6.6, 7.8, 10.4, 13.0, 15.8, 17.6, 18.6, 21.0, 23.6, 26.8,
                                                  28.0, 30.2, 32.3, 34.6, 36.0]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (270 * cols, 480 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "examfight", "stills.png")
        sheet.save(p)
        print(p, "story", round(DUR, 1), "video", round(DUR / SPEED, 1), list(zip([s for s, _ in SEG], [round(x, 1) for x in T0])))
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
