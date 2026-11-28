#!/usr/bin/env python3
"""THE GOLD WAS BEHIND THE ROCK - Lazy, Overthinker, Doer. One tunnel each, the camera digs along with one at a time.
Real motion capture (CMU): digging (79_04), the pick on the rock (79_01 chopping), walk, upset, joy. Night.

    python3 stick/gold4.py --stills [t ...]   # -> stick/gold/stills.png
    python3 stick/gold4.py stick/gold-behind-the-rock.mp4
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
import hq  # noqa
from compare import ell, line, rrect, poly, figure, place, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import face, outfit, S, GOLD  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip, blend  # noqa
from failfast import whip  # noqa

FPS, SR = 30, 44100
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
STAND = PW.STAND
DIG, CHOP, WALK, UPSET, HAPPY = "079/79_04", "079/79_01", "007/07_01", "079/79_74", "079/79_69"
DIG_A, DIG_B, DIG_SCOOP = 2.02, 3.2, 2.72          # one shovel cycle, the scoop moment
CHOP_A, CHOP_B, CHOP_HIT = 2.4, 3.3, 2.96          # one pick swing, the strike
STEP = 95                                         # tunnel gained per shovel
ROCK_X = 1480
GOLD_X = ROCK_X + 300
PX_M = 40.0
SC = S * 1.0
SCARF = (214, 44, 44)
COL = {"LAZY": (120, 128, 140), "OVERTHINKER": (70, 130, 200), "DOER": None}

# ---------------------------------------------------------------- the three stories (local time)
SEG = [("LAZY", 4.4), ("OVERTHINKER", 6.4), ("DOER", 9.4)]
T0 = {}
_t = 0.0
for _n, _d in SEG:
    T0[_n] = _t
    _t += _d
T_WIDE = _t
DUR = T_WIDE + 3.6
NF = int(round(DUR * FPS))
DIG_DUR = 1.0                                     # one shovel cycle on screen
CHOP_DUR = 0.95
START = {"LAZY": 380, "OVERTHINKER": ROCK_X - 3 * STEP, "DOER": ROCK_X - 3 * STEP}
DIGS = {"LAZY": 2, "OVERTHINKER": 3, "DOER": 3}
HITS_SHOWN = 3
T_LAPSE = 0.9                                     # time-lapse of the hits in between
HITS_TOTAL = 31


def plan(who):
    """list of (kind, start, dur): local timeline of one person"""
    out, t = [], 0.0
    for k in range(DIGS[who]):
        out.append(("dig", t, DIG_DUR))
        t += DIG_DUR
    if who == "LAZY":
        out.append(("sit", t, SEG[0][1] - t))
        return out
    if who == "OVERTHINKER":
        for k in range(2):
            out.append(("chop", t, CHOP_DUR))
            t += CHOP_DUR
        out.append(("quit", t, SEG[1][1] - t))
        return out
    for k in range(HITS_SHOWN):
        out.append(("chop", t, CHOP_DUR))
        t += CHOP_DUR
    out.append(("lapse", t, T_LAPSE))
    t += T_LAPSE
    out.append(("chop", t, CHOP_DUR))       # the last one breaks it
    t += CHOP_DUR
    out.append(("gold", t, SEG[2][1] - t))
    return out


PLAN = {n: plan(n) for n, _ in SEG}


def stage_of(who, u):
    for i, (kind, a, d) in enumerate(PLAN[who]):
        if a <= u < a + d or i == len(PLAN[who]) - 1:
            return i, kind, u - a, d
    return 0, "dig", 0.0, DIG_DUR


def front_of(who, u):
    """how far the tunnel goes"""
    n = sum(1 for kind, a, d in PLAN[who] if kind == "dig" and u >= a + d * (DIG_SCOOP - DIG_A) / (DIG_B - DIG_A))
    f = START[who] + n * STEP
    if who != "LAZY":
        f = min(f, ROCK_X)
    return f


def chops_done(who, u):
    hits = [a + d * (CHOP_HIT - CHOP_A) / (CHOP_B - CHOP_A) for kind, a, d in PLAN[who] if kind == "chop"]
    n = sum(1 for h in hits if u >= h)
    if who == "DOER":
        lapse = [(a, d) for kind, a, d in PLAN[who] if kind == "lapse"][0]
        if u >= lapse[0]:
            n = HITS_SHOWN + int((HITS_TOTAL - 1 - HITS_SHOWN) * clamp((u - lapse[0]) / lapse[1]))
        if n >= HITS_SHOWN + 1 and u >= hits[-1]:
            n = HITS_TOTAL
    return n, hits


def rock_broken(who, u):
    if who != "DOER":
        return 0.0
    n, hits = chops_done(who, u)
    return smooth(clamp((u - hits[-1]) / 0.5)) if u >= hits[-1] else 0.0


def hip_x(who, u):
    i, kind, v, d = stage_of(who, u)
    f = front_of(who, u)
    if kind in ("chop", "lapse"):
        return ROCK_X - 70
    if kind == "dig":
        return front_of(who, PLAN[who][i][1] - 1e-3) - 85 if i else START[who] - 85
    if kind == "quit":
        k = smooth(clamp((v - 1.4) / (d - 1.4)))
        return lerp(ROCK_X - 70, ROCK_X - 560, k)
    if kind == "gold":
        return lerp(ROCK_X - 70, GOLD_X - 120, smooth(clamp((v - 0.2) / 1.0)))
    return f - 130


def pose_of(who, u, floor_y, sc, X):
    """joint dict in screen space. X: world->screen x function"""
    i, kind, v, d = stage_of(who, u)
    hx = X(hip_x(who, u))
    if kind == "dig":
        ct = DIG_A + (DIG_B - DIG_A) * clamp(v / d)
        return clip(DIG).pts(ct, x0=0, floor=floor_y, scale=sc, x_lock=hx), "dig"
    if kind in ("chop", "lapse"):
        ph = clamp(v / d) if kind == "chop" else (v * 3.2) % 1.0
        ct = CHOP_A + (CHOP_B - CHOP_A) * ph
        return clip(CHOP).pts(ct, x0=0, floor=floor_y, scale=sc, x_lock=hx), "pick"
    if kind == "sit":
        k = smooth(clamp(v / 0.5))
        GROUND = {"head": (-6, -142), "neck": (-8, -102), "el": (18, -62), "hl": (36, -84), "er": (12, -56),
                  "hr": (30, -80), "kl": (42, -34), "fl": (84, -2), "kr": (38, -30), "fr": (80, 0)}
        sitp = place(GROUND, (hx - 40, floor_y - 4 * sc), 1, sc)
        last = clip(DIG).pts(DIG_B, x0=0, floor=floor_y, scale=sc, x_lock=hx)
        return blend(last, sitp, k), ("phone" if k > 0.6 else None)
    if kind == "quit":
        if v < 1.4:      # upset at the rock
            ct = 2.2 + v
            return clip(UPSET).pts(ct, x0=0, floor=floor_y, scale=sc, x_lock=hx), None
        ct = 0.3 + ((v - 1.4) * 1.1) % 1.2
        return clip(WALK).pts(ct, x0=0, floor=floor_y, scale=sc, x_lock=hx, facing=-1), None
    # gold: walks to it, then joy
    if v < 1.2:
        ct = 0.3 + (v * 1.1) % 1.2
        return clip(WALK).pts(ct, x0=0, floor=floor_y, scale=sc, x_lock=hx), None
    return clip(HAPPY).pts(0.9 + (v - 1.2) % 1.6, x0=0, floor=floor_y, scale=sc, x_lock=hx), None


# ---------------------------------------------------------------- drawing one tunnel
def earth(d, cam, size, surface=True):
    w, h = size
    z, cx, cy = cam
    def Y(y):
        return h * 0.6 + (y - cy) * z
    sy = Y(-760)
    d.rectangle((0, 0, w * K, h * K), (6, 8, 16, 255))
    if surface and sy > -40:
        d.rectangle((0, 0, w * K, max(0, sy) * K), (10, 14, 30, 255))
        d.rectangle((0, sy * K, w * K, (sy + 14 * z) * K), (34, 64, 40, 255))
    top = max(0.0, sy + 14 * z)
    for j in range(12):    # layered earth, darker deeper (night)
        y0 = top + (h - top) * j / 12
        y1 = top + (h - top) * (j + 1) / 12
        c = (int(lerp(46, 26, j / 11)), int(lerp(34, 20, j / 11)), int(lerp(30, 20, j / 11)))
        d.rectangle((0, y0 * K, w * K, y1 * K + 1), c + (255,))


def tunnel(st, d, who, u, cam, size, labels=True):
    w, h = size
    z, cx, cy = cam
    def X(x):
        return w / 2 + (x - cx) * z
    def Y(y):
        return h * 0.6 + (y - cy) * z
    rng = np.random.default_rng(3)
    for _ in range(int(160 * w / 1080)):     # pebbles
        x, y = rng.uniform(-200, 2600), rng.uniform(-700, 400)
        ell(d, X(x), Y(y), 5 * z, 3.5 * z, (62, 48, 40, 255))
    f = front_of(who, u)
    broken = rock_broken(who, u)
    # the dug tunnel
    poly(d, [(X(-200), Y(-330)), (X(f - 10), Y(-330)), (X(f + 14), Y(-200)), (X(f), Y(-60)), (X(f - 12), Y(0)),
             (X(-200), Y(0))], (18, 14, 14, 255))
    for bx in range(0, int(f) - 80, 300):      # beams
        rrect(d, (X(bx) - 9 * z, Y(-330), X(bx) + 9 * z, Y(0)), 2, (90, 64, 40, 255))
        rrect(d, (X(bx) - 40 * z, Y(-330), X(bx) + 40 * z, Y(-312)), 2, (100, 72, 46, 255))
    # the gold pocket behind the rock
    if broken > 0:
        poly(d, [(X(ROCK_X - 20), Y(-330)), (X(GOLD_X + 140), Y(-340)), (X(GOLD_X + 170), Y(0)), (X(ROCK_X - 20), Y(0))],
             (22, 16, 12, 255))
        for k_ in range(26):
            r_ = np.random.default_rng(40 + k_)
            gx, gy = GOLD_X + r_.uniform(-60, 120), -10 - r_.uniform(0, 70) * (1 - abs(r_.uniform(-1, 1)))
            rr = r_.uniform(10, 18) * z
            poly(d, [(X(gx) - rr, Y(gy)), (X(gx) - rr * 0.4, Y(gy) - rr * 0.8), (X(gx) + rr * 0.6, Y(gy) - rr * 0.7),
                     (X(gx) + rr, Y(gy)), (X(gx), Y(gy) + rr * 0.6)], (255, 200, 60, 255), outline=(120, 80, 20, 255), w=1.5)
    # the rock (whole, cracked, then in pieces)
    if who != "LAZY" and f >= ROCK_X:      # the rock only shows once the tunnel reaches it
        n, hits = chops_done(who, u)
        rock = [(ROCK_X, -330), (ROCK_X + 60, -360), (ROCK_X + 200, -350), (ROCK_X + 240, -200), (ROCK_X + 220, 20),
                (ROCK_X + 20, 20), (ROCK_X - 10, -120)]
        if broken < 0.05:
            poly(d, [(X(x), Y(y)) for x, y in rock], (104, 104, 114, 255), outline=(40, 40, 46, 255), w=3)
            ncrack = min(6, n // 4 + (1 if n else 0)) if who == "DOER" else min(1, n)
            cr = np.random.default_rng(7)
            for c_ in range(ncrack):
                x0, y0 = ROCK_X + 10, -180 + cr.uniform(-80, 80)
                pts = [(X(x0), Y(y0))]
                for s_ in range(4):
                    x0 += cr.uniform(25, 50)
                    y0 += cr.uniform(-40, 40)
                    pts.append((X(x0), Y(y0)))
                line(d, pts, (34, 34, 40, 255), 3 * z)
        else:
            cr = np.random.default_rng(9)
            for c_ in range(14):
                vx, vy = cr.uniform(-260, 160), cr.uniform(-360, -80)
                tt = min(broken, 1.0) * 0.8
                x = ROCK_X + 60 + cr.uniform(0, 160) + vx * tt
                y = min(-20 - cr.uniform(0, 20), -200 + cr.uniform(-100, 100) + vy * tt + 900 * tt * tt)
                r = cr.uniform(20, 46) * z
                poly(d, [(X(x) - r, Y(y)), (X(x), Y(y) - r * 0.8), (X(x) + r, Y(y)), (X(x), Y(y) + r * 0.7)],
                     (104, 104, 114, 255), outline=(40, 40, 46, 255), w=2)
    # the lantern near the digger (warm pool of light)
    hx = hip_x(who, u)
    lx = hx - 200
    glow = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(((X(lx) - 420 * z) * K, (Y(-330) - 120 * z) * K, (X(lx) + 420 * z) * K, (Y(0) + 160 * z) * K),
                                 (255, 190, 110, 60))
    if broken > 0:
        ImageDraw.Draw(glow).ellipse(((X(GOLD_X) - 420 * z) * K, (Y(-300)) * K, (X(GOLD_X) + 420 * z) * K, (Y(60)) * K),
                                     (255, 210, 90, int(130 * broken)))
    st.alpha_composite(glow.filter(ImageFilter.GaussianBlur(50 * K * max(0.4, z))))
    d = ImageDraw.Draw(st)
    line(d, [(X(lx), Y(-312)), (X(lx), Y(-280))], (30, 30, 34, 255), 3)
    rrect(d, (X(lx) - 12 * z, Y(-280), X(lx) + 12 * z, Y(-248)), 4, (255, 210, 120, 255))
    # the person
    sc = SC * z
    p, extra = pose_of(who, u, Y(0), sc, X)
    figure(st, p, sc, light=(0.4, -0.9))
    dd = ImageDraw.Draw(st)
    f_ = 1 if p["head"][0] >= p["neck"][0] else -1
    if COL[who]:
        outfit(dd, p, COL[who], f_, legs=False)
    i, kind, v, d_ = stage_of(who, u)
    expr = "determined"
    if who == "LAZY":
        expr = "tired"
    if who == "OVERTHINKER" and kind == "quit":
        expr = "sad"
    if who == "DOER" and kind == "gold":
        expr = "happy"
    face(dd, p, expr, f_, u)
    hx_, hy_ = p["head"]
    if who == "LAZY":
        line(dd, [(hx_ - 20 * z, hy_ - 30 * z), (hx_ + 22 * z, hy_ - 34 * z)], (90, 96, 108, 255), 10 * z)
    if who == "DOER":
        nx, ny = p["neck"]
        ell(dd, nx, ny + 2, 21 * z, 11 * z, SCARF + (255,))
        poly(dd, [(nx, ny), (nx - f_ * 44 * z, ny + 26 * z), (nx - f_ * 30 * z, ny + 40 * z)], SCARF + (255,))
    # tools
    if extra in ("dig", "pick"):
        a, b = p["hl"], p["hr"]
        lead, back = (a, b) if a[1] > b[1] else (b, a)
        dx, dy = lead[0] - back[0], lead[1] - back[1]
        L = math.hypot(dx, dy) or 1.0
        dx, dy = dx / L, dy / L
        tip = (lead[0] + dx * (95 if extra == "pick" else 70) * z, lead[1] + dy * (95 if extra == "pick" else 70) * z)
        line(dd, [(back[0] - dx * 20 * z, back[1] - dy * 20 * z), tip], (160, 112, 66, 255), 6 * z)
        if extra == "pick":
            nx_, ny_ = -dy, dx
            line(dd, [(tip[0] - nx_ * 34 * z, tip[1] - ny_ * 34 * z), (tip[0] + nx_ * 34 * z, tip[1] + ny_ * 34 * z)],
                 (190, 194, 204, 255), 7 * z)
        else:
            poly(dd, [(tip[0] - 16 * z, tip[1]), (tip[0] + 16 * z, tip[1]), (tip[0] + 12 * z, tip[1] + 26 * z), (tip[0] - 12 * z, tip[1] + 26 * z)],
                 (180, 184, 194, 255))
    if extra == "phone":
        q = p["hr"]
        rrect(dd, (q[0] - 8 * z, q[1] - 26 * z, q[0] + 10 * z, q[1] + 4 * z), 3, (20, 20, 26, 255))
        rrect(dd, (q[0] - 5 * z, q[1] - 22 * z, q[0] + 7 * z, q[1]), 2, (140, 190, 255, 255))
    # dirt + sparks
    for kind_, a, d0 in PLAN[who]:
        if kind_ == "dig":
            tc = a + d0 * (DIG_SCOOP - DIG_A) / (DIG_B - DIG_A)
            col_ = (118, 84, 54)
        elif kind_ == "chop":
            tc = a + d0 * (CHOP_HIT - CHOP_A) / (CHOP_B - CHOP_A)
            col_ = (255, 220, 120)
        else:
            continue
        tau = u - tc
        if 0 <= tau < 0.6:
            rr = np.random.default_rng(int(tc * 100))
            x0 = (f if kind_ == "dig" else ROCK_X) - 10
            for _ in range(12):
                vx, vy = rr.uniform(-320, -60), rr.uniform(-380, 40)
                x, y = x0 + vx * tau, -120 + vy * tau + 900 * tau * tau
                if y < 0:
                    ell(dd, X(x), Y(y), 5 * z, 4 * z, col_ + (int(255 * (1 - tau / 0.6)),))
    return p


def flatten(st, size):
    return st.resize(size, Image.LANCZOS)


def follow_cam(who, u):
    hx = hip_x(who, u)
    i, kind, v, d = stage_of(who, u)
    z = 1.55
    lead = 170
    if kind == "gold":
        k = smooth(clamp(v / 1.2))
        return (lerp(1.55, 1.35, k), lerp(hx + lead, GOLD_X - 40, k), -150)
    if who == "OVERTHINKER" and kind == "quit":
        return (1.45, lerp(ROCK_X - 70 + lead, hx + 60, smooth(clamp((v - 1.2) / 1.0))), -150)
    return (z, hx + lead, -150)


def frame(t):
    if t < T_WIDE:
        who = [n for n, _ in SEG if T0[n] <= t][-1]
        u = t - T0[who]
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        d = ImageDraw.Draw(st)
        cam = follow_cam(who, u)
        earth(d, cam, (W, H))
        p = tunnel(st, d, who, u, cam, (W, H))
        im = flatten(st, (W, H))
        dd = ImageDraw.Draw(im)
        col = (246, 200, 90) if who == "DOER" else ((150, 190, 240) if who == "OVERTHINKER" else (200, 204, 214))
        PW.spaced(dd, W / 2, 60, who, font("InterDisplay-Bold.otf", 76), col + (255,), 8)
        n, hits = chops_done(who, u)
        if n and who != "LAZY":
            PW.spaced(dd, W / 2, 170, "HITS", font("Inter-SemiBold.otf", 28), (190, 196, 214, 255), 6)
            PW.spaced(dd, W / 2, 206, str(n), font("InterDisplay-Bold.otf", 96), (GOLD if n >= HITS_TOTAL else (246, 246, 250)) + (255,), 2)
        else:
            m = (front_of(who, u) - 0) / PX_M
            PW.spaced(dd, W / 2, 170, "DUG", font("Inter-SemiBold.otf", 28), (190, 196, 214, 255), 6)
            PW.spaced(dd, W / 2, 206, f"{int(m)} M", font("InterDisplay-Bold.otf", 96), (246, 246, 250, 255), 2)
        i, kind, v, d_ = stage_of(who, u)
        bub = None
        if who == "LAZY" and kind == "sit" and v > 0.3:
            bub = ("TOO HARD.", v, 0.3)
        if who == "OVERTHINKER" and kind == "quit" and v < 1.5:
            bub = ("IT'S IMPOSSIBLE.", v, 0.0)
        if bub:
            import race as R
            R.bubble(im, bub[1], bub[2], 99, bub[0], min(W - 230, p["head"][0] + 120), p["head"][1] - 70, size=34)
        if who == "DOER" and kind == "gold":
            a = hq.pop(v, 0.15, 0.25)
            text(im, W / 2, 420, "GOLD.", int(130 * max(0.3, min(1, a))), col=GOLD)
        for n_, _ in SEG[1:]:
            if abs(t - T0[n_]) < 0.12:
                im = whip(im, 1 - abs(t - T0[n_]) / 0.12)
        if who == "DOER":
            lapse = [(a, d0) for k_, a, d0 in PLAN["DOER"] if k_ == "lapse"][0]
            if lapse[0] <= u < lapse[0] + lapse[1] and int(u * 14) % 2 == 0:
                im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 30)))
        if who == "DOER" and kind == "gold" and v < 0.3:
            im.alpha_composite(Image.new("RGBA", im.size, (255, 220, 140, int(120 * (1 - v / 0.3)))))
        return np.asarray(im.convert("RGB"))
    # the wide shot: three tunnels, the gold behind the rock in each
    v = t - T_WIDE
    img = Image.new("RGBA", (W, H), (4, 5, 10, 255))
    bh = 470
    for j, (who, dur) in enumerate(SEG):
        st = Image.new("RGBA", (W * K, bh * K), (0, 0, 0, 255))
        d = ImageDraw.Draw(st)
        cam = (0.42, 1250, -230)
        earth(d, cam, (W, bh), surface=False)
        # everyone's gold is there, just behind the rock: show it (faint for those who stopped)
        u_end = dur - 0.01
        tunnel(st, d, who, u_end, cam, (W, bh))
        if who != "DOER":
            dd = ImageDraw.Draw(st)
            X = lambda x: W / 2 + (x - cam[1]) * cam[0]   # noqa
            Y = lambda y: bh * 0.6 + (y - cam[2]) * cam[0]   # noqa
            a = int(255 * smooth(clamp((v - 0.6) / 0.5)))
            for k_ in range(18):
                r_ = np.random.default_rng(40 + k_)
                gx, gy = GOLD_X + r_.uniform(-60, 120), -10 - r_.uniform(0, 70)
                rr = r_.uniform(10, 18) * cam[0]
                poly(dd, [(X(gx) - rr, Y(gy)), (X(gx), Y(gy) - rr), (X(gx) + rr, Y(gy)), (X(gx), Y(gy) + rr * 0.6)],
                     (255, 200, 60, a))
        pn = st.resize((W, bh), Image.LANCZOS)
        y0 = 420 + j * (bh + 20)
        img.alpha_composite(pn, (0, y0))
        dd = ImageDraw.Draw(img)
        col = (246, 200, 90) if who == "DOER" else ((150, 190, 240) if who == "OVERTHINKER" else (200, 204, 214))
        PW.spaced(dd, 110, y0 + 14, who, font("Inter-SemiBold.otf", 28), col + (255,), 5)
    k = smooth(clamp(v / 0.4))
    text(img, W / 2, 170, "THE GOLD WAS", 84, a=smooth(prog(v, 0.9, 1.2)))
    text(img, W / 2, 280, "BEHIND THE ROCK.", 84, col=GOLD, a=smooth(prog(v, 1.3, 1.6)))
    if v < 0.12:
        img = whip(img, 1 - v / 0.12)
    return np.asarray(img.convert("RGB"))


def render(i):
    acc = None
    for k_ in range(2):
        f = frame((i + k_ / 4) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


MUSIC = "Crossing the Chasm.mp3"


def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 1.5, fin=0.05, fout=1.0)
    for who, _ in SEG:
        for kind, a, d in PLAN[who]:
            if kind == "dig":
                at = T0[who] + a + d * (DIG_SCOOP - DIG_A) / (DIG_B - DIG_A)
                mix_in(out, noise(0.2, 3, lo=120, hi=1500)[:int(0.2 * SR)] * env(int(0.2 * SR), 0.002, 0.08), at, 0.35, 0.0)
            if kind == "chop":
                at = T0[who] + a + d * (CHOP_HIT - CHOP_A) / (CHOP_B - CHOP_A)
                mix_in(out, tone(1900, 0.5, (1, 0.5, 0.3), a=0.001, d=0.16), at, 0.12, 0.0)
                mix_in(out, tone(240, 0.2, (1, 0.4), a=0.001, d=0.06), at, 0.2, 0.0)
            if kind == "lapse":
                for j in range(12):
                    mix_in(out, tone(1900, 0.2, (1, 0.5), a=0.001, d=0.08), T0[who] + a + j * d / 12, 0.06, 0.0)
        if who != SEG[0][0]:
            mix_in(out, noise(0.3, 9, lo=500, hi=7000)[:int(0.3 * SR)] * env(int(0.3 * SR), 0.15, 0.1), T0[who] - 0.15, 0.15, 0.0)
    g = [a for kind, a, d in PLAN["DOER"] if kind == "gold"][0] + T0["DOER"]
    mix_in(out, noise(0.9, 4, lo=60, hi=3000)[:int(0.9 * SR)] * env(int(0.9 * SR), 0.002, 0.6), g - CHOP_DUR * 0.3, 0.6, 0.0)
    for i, m in enumerate((72, 76, 79, 84, 88, 91)):
        mix_in(out, tone(440 * 2 ** ((m - 69) / 12), 0.6, (1, 2), a=0.002, d=0.5), g + 0.1 + i * 0.07, 0.08, 0.0)
    mix_in(out, tone(55, 1.0, (1, 2), a=0.002, d=0.9), T_WIDE + 1.3, 0.5, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((DUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "gold"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 1.6, 3.4, 5.0, 7.2, 8.4, 9.6, 11.4, 13.6, 15.2, 16.4, 17.6, 19.2, 21.5]
        cols = 7
        rows = math.ceil(len(ts) / cols)
        sheet = Image.new("RGB", (220 * cols, 391 * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((220, 391), Image.LANCZOS), ((j % cols) * 220, (j // cols) * 391))
        p = os.path.join(here, "gold", "stills.png")
        sheet.save(p)
        print(p, round(DUR, 1), T0)
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out],
                         stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
