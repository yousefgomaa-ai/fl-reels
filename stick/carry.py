#!/usr/bin/env python3
"""CARRY IT FOR HIM vs LET HIM CARRY IT - who is strong at 50? Two paths, top and bottom, big figures, a night street.
AGE 6 -> 50. The son's load grows: SCHOOL, BOOKS, COLLEGE $, BILLS, RENT.
PATH 1: dad carries it all for him (his walk sinks into a heavy trudge). At 25: "HERE. IT'S YOURS NOW." - the pile
flies onto the son, he falls flat under it. "I CAN'T."
PATH 2: the son carries his own; at 16 "TOO HEAVY." - dad points "PICK IT UP." - he squats and picks it up.
Last 2 s (the payoff + the point): AGE 50. Path 1: the son still under the pile, the old dad can't lift it.
Path 2: the son takes his old dad's bag onto his own pile and walks on.
DON'T CARRY IT FOR HIM. / TEACH HIM TO CARRY IT.

Motion (all CMU): walk 07_01, heavy walk 91_14, point 18_11, squat 13_29, fall on face 90_16, lie 140_01, sad 79_71,
idle 79_73.

    python3 stick/carry.py --stills [t ...]   -> stick/carry/stills.png   (t = video seconds)
    python3 stick/carry.py stick/carry-it.mp4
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
import hq  # noqa
import brand  # noqa
import money_chars as MC  # noqa
from compare import ell, line, poly, rrect, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD, face, outfit  # noqa
from money import put, track, text  # noqa
from tryagain2 import clip  # noqa

FPS, SR = 30, 44100
SPEED = 1.0
HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "carry"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
TITLE = "Carry It For Him vs Let Him Carry It: Who's Strong at 50? 🎒 #shorts"

WALK, WALK_A, WALK_P = "007/07_01", 0.3, 1.2
HEAVY, HV_A, HV_B = "091/91_14", 4.0, 7.3
POINT, SQUAT, DIVE, SAD, IDLE = "018/18_11", "013/13_29", "090/90_16", "079/79_71", "079/79_73"
DAD_COL, SON_COL = (64, 84, 150), (226, 118, 52)
RED = (235, 70, 60)

# ---------------------------------------------------------------- the story clock (story s)
AGES = [(0.0, 6), (2.6, 9), (5.2, 13), (7.0, 16), (10.5, 20), (12.4, 25), (16.0, 25), (17.8, 50), (99, 50)]
ITEMS = [("SCHOOL", 6), ("BOOKS", 9), ("COLLEGE $", 16), ("BILLS", 20), ("RENT", 24)]
B_DROP0, B_POINT, B_SQ0, B_SQ1 = 6.2, 7.0, 7.7, 8.9        # path 2: TOO HEAVY. / PICK IT UP. / squat, pick up
A_STOP, A_HAND0, A_HAND1, A_FALL = 12.6, 13.2, 13.8, 13.9   # path 1: the hand-over at 25
A_LIE = A_FALL + 0.55
B_GIVE0, B_GIVE1 = 18.1, 18.7                              # path 2 at 50: dad's bag onto the son's pile
END_T = 18.8                                               # the two lines (the last 2 s)
STORY_END = 20.8


def age_at(s):
    ks = np.array(AGES, float)
    return float(np.interp(s, ks[:, 0], ks[:, 1]))


def stage_of(a):
    if a < 18:
        return "SCHOOL"
    if a < 23:
        return "COLLEGE"
    if a < 30:
        return "FIRST JOB"
    return "OLD AGE"


def items_at(s):
    a = age_at(s)
    out = []
    for nm, at in ITEMS:
        if a >= at - 0.01:
            t_in = float(np.interp(at, [k[1] for k in AGES[:7]], [k[0] for k in AGES[:7]]))
            out.append((nm, smooth(clamp((s - t_in) / 0.35))))
    return out


def son_r(s):
    return float(np.interp(age_at(s), [6, 9, 13, 16, 20], [0.6, 0.7, 0.85, 0.97, 1.02]))


def oldness(s):
    return smooth(prog(s, 16.2, 17.9))


# ---------------------------------------------------------------- panels
PANEL_H = 960
FLOOR = 840            # floor y inside a panel
DAD_X, SON_X = 290.0, 660.0
SC = S * 1.5           # base figure scale


def scroll(panel, s):
    """how far the street has moved (px) - path 1 stops at the hand-over, path 2 stops for the drop"""
    if panel == 0:
        return 150 * min(s, A_STOP) + (0 if s < A_STOP else 0)
    t = s
    v = 150 * min(t, B_DROP0)
    if t > B_SQ1:
        v += 150 * (t - B_SQ1)
    return v


# ---------------------------------------------------------------- poses (2D, panel coordinates)
_SPD = {}


def nat_speed(name, a, b, sc):
    """the clip's own walking speed in px/s at scale sc"""
    k = (name, round(sc, 3))
    if k not in _SPD:
        c = clip(name)
        x0 = c.pts(a, x0=0, floor=0, scale=sc)["hip"][0]
        x1 = c.pts(b, x0=0, floor=0, scale=sc)["hip"][0]
        _SPD[k] = abs(x1 - x0) / (b - a)
    return _SPD[k]


def loopP(name, a, b, tt, x, fl, sc, f=1, O=0.25):
    T = b - a
    L = T - O
    tau = tt % L
    c = clip(name)
    p = c.pts(a + tau, floor=fl, scale=sc, x_lock=x, facing=f)
    if tau < O:
        q = c.pts(a + L + tau, floor=fl, scale=sc, x_lock=x, facing=f)
        p = blendp(q, p, smooth(tau / O))
    return p


def blendp(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return {j: (lerp(a[j][0], b[j][0], k), lerp(a[j][1], b[j][1], k)) for j in a}


def walk(dist, x, fl, sc, f=1):
    stride = 216.0 * sc / S
    return clip(WALK).pts(WALK_A + ((dist / stride) % 1.0) * WALK_P, floor=fl, scale=sc, x_lock=x, facing=f)


def heavy(dist, x, fl, sc, f=1):
    v = nat_speed(HEAVY, HV_A, HV_B, sc)
    return loopP(HEAVY, HV_A, HV_B, dist / max(v, 1), x, fl, sc, f)


def mover(dist, x, fl, sc, load):
    """walks light, or trudges under a heavy load (blend by load 0..1)"""
    if load <= 0:
        return walk(dist, x, fl, sc)
    if load >= 1:
        return heavy(dist, x, fl, sc)
    return blendp(walk(dist, x, fl, sc), heavy(dist, x, fl, sc), load)


def lie_pose(x, fl, sc):
    p = clip(DIVE).pts(3.95, floor=fl, scale=sc, x_lock=x, facing=-1)
    low = max(y for _, y in p.values()) + 9 * sc / S
    return {j: (px, py + fl - low) for j, (px, py) in p.items()}


# ---------------------------------------------------------------- the load
def item_h(nm, r):
    return {"SCHOOL": 74, "BOOKS": 34, "COLLEGE $": 52, "BILLS": 32, "RENT": 56, "DAD'S": 40}[nm] * r


def draw_item(d, nm, cx, by, r, a=1.0, tag=True):
    """an item standing on (cx, by) bottom-centre"""
    A = int(255 * a)
    h = item_h(nm, r)
    w = 78 * r
    if nm == "SCHOOL":
        rrect(d, (cx - w / 2, by - h, cx + w / 2, by), 14 * r, (200, 40, 40, A), outline=(90, 10, 10, A), w=3 * r)
        rrect(d, (cx - w / 2 + 10 * r, by - h * 0.45, cx + w / 2 - 10 * r, by - 8 * r), 8 * r, (170, 30, 30, A))
    elif nm == "BOOKS":
        for j, col in enumerate(((60, 120, 220), (240, 200, 60), (70, 170, 90))):
            y0 = by - (j + 1) * h / 3
            rrect(d, (cx - w / 2 + j * 4 * r, y0, cx + w / 2 - (2 - j) * 4 * r, y0 + h / 3 - 1), 3 * r, col + (A,))
    elif nm == "COLLEGE $":
        ell(d, cx, by - h * 0.45, w * 0.48, h * 0.48, (220, 170, 60, A))
        poly(d, [(cx - 12 * r, by - h * 0.9), (cx + 12 * r, by - h * 0.9), (cx, by - h * 1.05)], (190, 140, 40, A))
        PW.spaced(d, cx * K, (by - h * 0.7) * K, "$", font(BOLD, max(6, int(34 * r * K))), (90, 60, 10, A), 0)
    elif nm == "BILLS":
        for j in range(3):
            y0 = by - (j + 1) * h / 3
            rrect(d, (cx - w / 2 + j * 3 * r, y0, cx + w / 2 - j * 3 * r, y0 + h / 3 - 2), 2 * r, (240, 240, 236, A), outline=(150, 150, 150, A), w=1.5 * r)
            line(d, [(cx - w / 2 + j * 3 * r, y0), (cx, y0 + h / 6), (cx + w / 2 - j * 3 * r, y0)], (150, 150, 150, A), 1.5 * r)
    elif nm == "RENT":
        rrect(d, (cx - w * 0.4, by - h * 0.62, cx + w * 0.4, by), 3 * r, (235, 230, 220, A))
        poly(d, [(cx - w * 0.52, by - h * 0.6), (cx, by - h), (cx + w * 0.52, by - h * 0.6)], (200, 60, 50, A))
        rrect(d, (cx - 8 * r, by - h * 0.32, cx + 8 * r, by), 2 * r, (120, 80, 50, A))
    elif nm == "DAD'S":
        rrect(d, (cx - w * 0.45, by - h * 0.8, cx + w * 0.45, by), 6 * r, (120, 78, 46, A), outline=(60, 36, 20, A), w=3 * r)
        line(d, [(cx - 12 * r, by - h * 0.8), (cx - 12 * r, by - h), (cx + 12 * r, by - h), (cx + 12 * r, by - h * 0.8)], (60, 36, 20, A), 4 * r)
    if tag and a > 0.5:
        f = font(BOLD, max(6, int(19 * K * max(r, 0.75))))
        tw = f.getlength(nm) / K + 12
        tx, ty = cx + w / 2 + 6, by - h / 2 - 12
        rrect(d, (tx, ty, tx + tw, ty + 24 * max(r, 0.75)), 6, (12, 12, 18, int(220 * a)), outline=(255, 255, 255, int(120 * a)), w=1.5)
        d.text(((tx + 6) * K, (ty + 3) * K), nm, font=f, fill=(255, 255, 255, A))


def draw_stack(d, items, cx, by, r, sway=0.0, tag=True):
    y = by
    for k, (nm, a) in enumerate(items):
        if a <= 0:
            continue
        off = sway * k * k * 1.6
        yy = y - (1 - a) * 160
        draw_item(d, nm, cx + off, yy, r, a, tag)
        y -= item_h(nm, r)
    return y


def back_base(p, r, f=1):
    """bottom-centre of the load on a walker's back"""
    nx, ny = p["neck"]
    hx, hy = p["hip"]
    return (lerp(nx, hx, 0.5) - f * 40 * r, hy + 6 * r)


def lie_base(p, r):
    xs = [p[j][0] for j in ("neck", "hip")]
    return (sum(xs) / 2 + 10 * r, min(p[j][1] for j in ("neck", "hip")) - 6 * r)


# ---------------------------------------------------------------- background (one street, per panel)
def street(st, oy, sc_px, s, warm):
    d = ImageDraw.Draw(st)
    top = (8, 12, 30) if not warm else (14, 12, 28)
    bot = (26, 34, 64)
    n = 12
    for i in range(n):
        y0, y1 = oy + PANEL_H * i / n, oy + PANEL_H * (i + 1) / n
        k = i / n
        col = tuple(int(lerp(a, b, k)) for a, b in zip(top, bot))
        poly(d, [(0, y0), (W, y0), (W, y1), (0, y1)], col + (255,))
    rng = np.random.default_rng(3)
    for _ in range(50):
        x, y = rng.uniform(0, W), rng.uniform(0, FLOOR * 0.55)
        ell(d, x, oy + y, 1.3, 1.3, (220, 230, 255, int(rng.uniform(60, 180))))
    ell(d, 880, oy + 150, 34, 34, (236, 240, 252, 255))
    # houses (parallax 0.45)
    off = sc_px * 0.45
    for k in range(-1, 9):
        idx = k + int(off // 260)
        x = k * 260 - (off % 260)
        rr = np.random.default_rng(idx % 97 + 7)
        hgt = rr.uniform(220, 330)
        wid = rr.uniform(170, 230)
        y1 = oy + FLOOR - 40
        col = (30 + int(rr.uniform(0, 12)), 32 + int(rr.uniform(0, 12)), 54 + int(rr.uniform(0, 14)))
        poly(d, [(x, y1), (x, y1 - hgt), (x + wid / 2, y1 - hgt - 70), (x + wid, y1 - hgt), (x + wid, y1)], col + (255,))
        for wx in range(2):
            for wy in range(2):
                lit = rr.uniform() < 0.6
                bx, byy = x + 30 + wx * (wid - 90), y1 - hgt + 40 + wy * 90
                rrect(d, (bx, byy, bx + 34, byy + 40), 3, ((250, 210, 120) if lit else (40, 44, 70)) + (255,))
    # trees + lamps (parallax 0.8)
    off = sc_px * 0.8
    for k in range(-1, 6):
        idx = k + int(off // 340)
        x = k * 340 - (off % 340) + 120
        y1 = oy + FLOOR - 20
        if idx % 2 == 0:
            line(d, [(x, y1), (x, y1 - 230)], (40, 34, 30, 255), 12)
            for j, (dx, dy, rr_) in enumerate(((0, -270, 80), (-50, -230, 60), (50, -230, 60))):
                ell(d, x + dx, y1 + dy, rr_, rr_ * 0.9, (20, 48 + j * 6, 34, 255))
        else:
            line(d, [(x, y1), (x, y1 - 320)], (60, 62, 76, 255), 7)
            ell(d, x, y1 - 324, 14, 10, (255, 236, 180, 255))
    # sidewalk
    poly(d, [(0, oy + FLOOR), (W, oy + FLOOR), (W, oy + PANEL_H), (0, oy + PANEL_H)], (34, 34, 44, 255))
    line(d, [(0, oy + FLOOR), (W, oy + FLOOR)], (120, 122, 150, 255), 4)
    for k in range(-1, 12):
        x = k * 120 - (sc_px % 120)
        line(d, [(x, oy + FLOOR + 4), (x - 40, oy + PANEL_H)], (44, 44, 56, 255), 3)


def lamp_glows(st, oy, sc_px):
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    off = sc_px * 0.8
    for k in range(-1, 6):
        idx = k + int(off // 340)
        if idx % 2 == 0:
            continue
        x = k * 340 - (off % 340) + 120
        y = oy + FLOOR - 344
        gd.ellipse(((x - 120) * q, (y - 100) * q, (x + 120) * q, (y + 120) * q), (255, 220, 150, 70))
        gd.polygon([((x - 14) * q, y * q), ((x + 14) * q, y * q), ((x + 140) * q, (oy + FLOOR) * q), ((x - 140) * q, (oy + FLOOR) * q)], (255, 220, 150, 26))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(18 * q)).resize(st.size, Image.BILINEAR))


# ---------------------------------------------------------------- characters
def draw_char(st, p, sc, col, expr, f, t, label, old=0.0):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    MC.S = sc
    outfit(d, p, col, f, legs=False)
    MC.S = S
    z = sc / S
    Rr = 60
    lay = Image.new("RGBA", (2 * Rr * K, 2 * Rr * K), (0, 0, 0, 0))
    face(ImageDraw.Draw(lay), {"head": (Rr, Rr), "neck": (Rr, Rr + 40)}, expr, f, t)
    n = max(2, int(2 * Rr * K * z))
    lay = lay.resize((n, n), Image.LANCZOS)
    hx, hy = p["head"]
    st.paste(lay, (int((hx - Rr * z) * K), int((hy - Rr * z) * K)), lay)
    d = ImageDraw.Draw(st)
    if label == "DAD":       # hair: dark -> white with age
        hc = tuple(int(lerp(a, b, old)) for a, b in zip((40, 30, 26), (235, 235, 240)))
        d.arc(((hx - 31 * z) * K, (hy - 33 * z) * K, (hx + 31 * z) * K, (hy + 29 * z) * K), 190, 350, fill=hc + (255,), width=int(9 * z * K))
    PW.spaced(d, hx * K, (hy - 70 * z) * K, label, font(BOLD, int(26 * K)), (255, 255, 255, 230), 3 * K)


# ---------------------------------------------------------------- path 1: carry it for him
def path1(st, oy, s):
    sc_px = scroll(0, s)
    street(st, oy, sc_px, s, False)
    lamp_glows(st, oy, sc_px)
    d = ImageDraw.Draw(st)
    fl = oy + FLOOR
    items = items_at(s)
    n = len(items)
    rs = son_r(s)
    old = oldness(s)
    load = smooth(clamp((n - 2) / 2.0))
    dsc, ssc = SC * (1.05 - 0.05 * old), SC * rs
    # DAD
    if s < A_STOP:
        dp = mover(sc_px, DAD_X, fl, dsc, load)
        dexp = "tired" if n >= 3 else "determined"
    elif s < A_HAND1 + 0.4:
        dp = blendp(mover(sc_px, DAD_X, fl, dsc, load), clip(POINT).pts(2.4, floor=fl, scale=dsc, x_lock=DAD_X), smooth(prog(s, A_STOP, A_STOP + 0.3)))
        dexp = "tired"
    elif s < 17.9:
        dp = blendp(clip(POINT).pts(2.4, floor=fl, scale=dsc, x_lock=DAD_X), clip(SAD).pts(0.5 + ((s - A_HAND1) * 0.8) % 1.8, floor=fl, scale=dsc, x_lock=DAD_X),
                    smooth(prog(s, A_HAND1 + 0.4, A_HAND1 + 0.8)))
        dexp = "sad"
    else:      # AGE 50: the old dad tries to lift the pile - and can't
        u = s - 17.9
        sq = clip(SQUAT)
        tt = 32.3 + (0.5 - 0.5 * math.cos(u * 3.2)) * 1.0
        dp = sq.pts(tt, floor=fl, scale=dsc, x_lock=SON_X - 150 * ssc / S)
        dexp = "nervous"
    # SON
    if s < A_STOP:
        sp = walk(sc_px, SON_X, fl, ssc)
        sexp = "happy"
    elif s < A_FALL:
        sp = blendp(walk(sc_px, SON_X, fl, ssc), clip(IDLE).pts(1.0, floor=fl, scale=ssc, x_lock=SON_X), smooth(prog(s, A_STOP, A_STOP + 0.3)))
        sexp = "neutral" if s < A_HAND1 else "shocked"
        if s > A_HAND1 + 0.2:     # buckles
            k = smooth(prog(s, A_HAND1 + 0.2, A_FALL))
            sp = {j: (x, y + (fl - y) * 0.12 * k) for j, (x, y) in sp.items()}
    elif s < A_LIE:
        u = (s - A_FALL) / (A_LIE - A_FALL)
        a = clip(DIVE).pts(lerp(3.3, 3.95, u), floor=fl, scale=ssc, x_lock=SON_X, facing=-1)
        sp = blendp(clip(IDLE).pts(1.0, floor=fl, scale=ssc, x_lock=SON_X), a, smooth(clamp(u * 3)))
        low = max(y for _, y in sp.values()) + 9 * ssc / S
        kk = smooth(u)
        sp = {j: (x, y + (fl - low) * kk) for j, (x, y) in sp.items()}
        sexp = "shocked"
    else:
        sp = lie_pose(SON_X, fl, ssc)
        sexp = "cry"
    # the load
    if s < A_HAND0:
        bx, by = back_base(dp, dsc / S)
        sw = 2.2 * math.sin(sc_px / 60)
        draw_char(st, sp, ssc, SON_COL, sexp, 1, s, "SON")
        draw_stack(d, items, bx, by, dsc / S * 0.95, sw)
        draw_char(st, dp, dsc, DAD_COL, dexp, 1, s, "DAD", old)
        ImageDraw.Draw(st)
    else:
        u = smooth(clamp((s - A_HAND0) / (A_HAND1 - A_HAND0)))
        a_ = back_base(dp, dsc / S)
        b_ = back_base(sp, ssc / S) if s < A_FALL else lie_base(sp, ssc / S)
        bx, by = lerp(a_[0], b_[0], u), lerp(a_[1], b_[1], u) - 260 * u * (1 - u)
        draw_char(st, dp, dsc, DAD_COL, dexp, 1, s, "DAD", old)
        draw_char(st, sp, ssc, SON_COL, sexp, 1, s, "SON")
        shake_ = 3 * math.sin(s * 40) if s > 17.9 else 0
        draw_stack(ImageDraw.Draw(st), items, bx + shake_, by, ssc / S * 0.95 if u > 0.5 else dsc / S * 0.95, 0.0)
    return sp, dp, ssc, dsc


# ---------------------------------------------------------------- path 2: let him carry it
def path2(st, oy, s):
    sc_px = scroll(1, s)
    street(st, oy, sc_px, s, True)
    lamp_glows(st, oy, sc_px)
    fl = oy + FLOOR
    items = items_at(s)
    rs = son_r(s)
    old = oldness(s)
    dsc, ssc = SC * (1.05 - 0.05 * old), SC * rs
    load = smooth(clamp((len(items) - 3) / 2.0)) * (1 - smooth(clamp((age_at(s) - 20) / 3)))     # he gets strong
    # DAD (his own small WORK bag)
    if s < B_DROP0:
        dp = walk(sc_px, DAD_X, fl, dsc)
        dexp = "happy"
    elif s < B_SQ1:
        dp = blendp(walk(sc_px, DAD_X, fl, dsc), clip(POINT).pts(2.0 + ((s - B_POINT) * 0.6) % 0.8, floor=fl, scale=dsc, x_lock=DAD_X),
                    smooth(prog(s, B_POINT - 0.3, B_POINT)))
        if s > B_SQ1 - 0.3:
            dp = blendp(dp, walk(sc_px, DAD_X, fl, dsc), smooth(prog(s, B_SQ1 - 0.3, B_SQ1)))
        dexp = "determined"
    else:
        dp = blendp(walk(sc_px, DAD_X, fl, dsc), heavy(sc_px, DAD_X, fl, dsc), old)     # old age: a slow stoop
        dexp = "happy"
    # SON
    if s < B_DROP0:
        sp = mover(sc_px, SON_X, fl, ssc, load)
        sexp = "determined"
    elif s < B_SQ0:
        sp = blendp(mover(sc_px, SON_X, fl, ssc, load), clip(IDLE).pts(1.0 + (s - B_DROP0) * 0.6, floor=fl, scale=ssc, x_lock=SON_X),
                    smooth(prog(s, B_DROP0, B_DROP0 + 0.3)))
        sexp = "tired"
    elif s < B_SQ1:
        u = (s - B_SQ0) / (B_SQ1 - B_SQ0)
        sq = clip(SQUAT).pts(lerp(31.9, 34.4, u), floor=fl, scale=ssc, x_lock=SON_X)
        sp = blendp(clip(IDLE).pts(1.0 + (s - B_DROP0) * 0.6, floor=fl, scale=ssc, x_lock=SON_X), sq, smooth(clamp(u * 5)))
        sexp = "determined"
    else:
        sp = blendp(clip(SQUAT).pts(34.4, floor=fl, scale=ssc, x_lock=SON_X), mover(sc_px, SON_X, fl, ssc, load), smooth(prog(s, B_SQ1, B_SQ1 + 0.3)))
        sexp = "determined" if s < 17.9 else "happy"
    # the dad's own bag
    dad_bag = [("DAD'S", 1.0)]
    give = smooth(clamp((s - B_GIVE0) / (B_GIVE1 - B_GIVE0)))
    draw_char(st, dp, dsc, DAD_COL, dexp, 1, s, "DAD", old)
    d = ImageDraw.Draw(st)
    if give <= 0:
        a_ = back_base(dp, dsc / S)
        draw_stack(d, dad_bag, a_[0], a_[1], dsc / S * 0.85, 0, tag=False)
    draw_char(st, sp, ssc, SON_COL, sexp, 1, s, "SON")
    d = ImageDraw.Draw(st)
    # the son's load: on his back, on the ground (TOO HEAVY.), back up again
    r = ssc / S * 0.95
    bb = back_base(sp, ssc / S)
    ground = (SON_X - 150 * ssc / S, fl)
    if B_DROP0 + 0.2 <= s < B_SQ0 + 0.9:
        k = smooth(prog(s, B_DROP0 + 0.2, B_DROP0 + 0.6))
        bx, by = lerp(bb[0], ground[0], k), lerp(bb[1], ground[1], k)
    elif B_SQ0 + 0.9 <= s < B_SQ1 + 0.1:
        k = smooth(prog(s, B_SQ0 + 0.9, B_SQ1 + 0.1))
        bx, by = lerp(ground[0], bb[0], k), lerp(ground[1], bb[1], k) - 40 * k * (1 - k)
    else:
        bx, by = bb
    top = draw_stack(d, items, bx, by, r, 2.0 * math.sin(sc_px / 60) * (1 - smooth(clamp((age_at(s) - 20) / 3))))
    if give > 0:      # AGE 50: dad's bag flies onto the top of his pile
        a_ = back_base(dp, dsc / S)
        gx, gy = lerp(a_[0], bx, give), lerp(a_[1], top, give) - 200 * give * (1 - give)
        draw_stack(d, dad_bag, gx, gy, lerp(dsc / S * 0.85, r, give), 0)
    return sp, dp, ssc, dsc


# ---------------------------------------------------------------- frame
def frame_story(s):
    s = min(s, STORY_END - 0.01)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    sp1, dp1, ssc1, dsc1 = path1(st, 0, s)
    sp2, dp2, ssc2, dsc2 = path2(st, PANEL_H, s)
    # bubbles
    R.bubble(st, s, A_STOP + 0.1, A_HAND1 + 0.3, "HERE. IT'S YOURS NOW.", dp1["head"][0] + 60, dp1["head"][1] - 110, 36)
    R.bubble(st, s, A_LIE + 0.1, 16.0, "I CAN'T.", sp1["head"][0] + 40, sp1["head"][1] - 70, 40)
    R.bubble(st, s, B_DROP0 + 0.1, B_POINT, "TOO HEAVY.", sp2["head"][0] + 30, sp2["head"][1] - 130, 38)
    R.bubble(st, s, B_POINT, B_SQ0 + 0.6, "PICK IT UP.", dp2["head"][0] + 40, dp2["head"][1] - 110, 38)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32)
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.35, thr=190)
    im = Image.fromarray(a).convert("RGBA")
    d = ImageDraw.Draw(im)
    # panel labels + divider + AGE pill
    for oy, txt, col in ((0, "PATH 1: CARRY IT FOR HIM", (255, 150, 140)), (PANEL_H, "PATH 2: LET HIM CARRY IT", GOLD)):
        y = oy + (78 if oy == 0 else 60)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        PW.spaced(ImageDraw.Draw(sh), W / 2, y + 3, txt, font(BOLD, 48), (0, 0, 0, 200), 3)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
        PW.spaced(d, W / 2, y, txt, font(BOLD, 48), col + (255,), 3)
    d.rectangle((0, PANEL_H - 3, W, PANEL_H + 3), fill=(10, 10, 14, 255))
    a_ = age_at(s)
    lab = f"AGE {int(round(a_))} · {stage_of(a_)}"
    f = font(BOLD, 36)
    w = f.getlength(lab) + 60
    pop = 1 + 0.12 * max([max(0.0, 1 - abs(s - t) / 0.2) for t, _ in AGES[:8]])
    d.rounded_rectangle((W / 2 - w / 2 * pop, PANEL_H - 34 * pop, W / 2 + w / 2 * pop, PANEL_H + 34 * pop), int(34 * pop), fill=(14, 14, 20, 245),
                        outline=GOLD + (255,), width=3)
    PW.spaced(d, W / 2, PANEL_H - 22 * pop, lab, font(BOLD, int(36 * pop)), (255, 238, 200, 255), 2)
    if 16.0 <= s < 17.9:      # the years fly by
        PW.spaced(d, W - 110, PANEL_H - 100, "▶▶", font(BOLD, 56), (255, 255, 255, 200 if int(s * 4) % 2 else 80), 0)
    # the ending: the payoff + the point (last 2 s)
    if s >= END_T:
        k1 = smooth(prog(s, END_T, END_T + 0.25))
        k2 = smooth(prog(s, END_T + 0.55, END_T + 0.8))
        d.rounded_rectangle((50, PANEL_H + 44, W - 50, PANEL_H + 250), 28, fill=(8, 8, 12, int(225 * k1)))
        text(im, W / 2, PANEL_H + 66, "DON'T CARRY IT FOR HIM.", 58, a=k1)
        text(im, W / 2, PANEL_H + 152, "TEACH HIM TO CARRY IT.", 62, col=GOLD, a=k2)
    if 17.75 <= s < 17.95:     # flash on AGE 50
        im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(110 * (1 - abs(s - 17.85) / 0.1)))))
    return im


VDUR = STORY_END / SPEED
NF = int(round(VDUR * FPS))


def frame(t):
    return np.asarray(brand.tag(frame_story(t * SPEED)).convert("RGB"))


def render(i):
    acc = None
    for k in range(2):
        f = frame((i + k / 2) / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return (acc / 2).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- sound
MUSIC, MUSIC_AT = "Touching Moments Four - Melody.mp3", 0.0


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR + 0.5), 0.0, 0.9, fin=0.02, fout=1.2)

    def V(s):
        return s / SPEED
    for nm, at in ITEMS:      # each new load lands with a thump
        t_in = float(np.interp(at, [k[1] for k in AGES[:7]], [k[0] for k in AGES[:7]]))
        if t_in > 0.1:
            mix_in(out, tone(80, 0.3, (1, 2), a=0.002, d=0.2), V(t_in + 0.3), 0.5, 0.0)
            mix_in(out, noise(0.15, int(at), lo=80, hi=1200)[:int(0.15 * SR)] * env(int(0.15 * SR), 0.002, 0.08), V(t_in + 0.3), 0.5, 0.0)
    mix_in(out, noise(0.4, 3, lo=40, hi=900)[:int(0.4 * SR)] * env(int(0.4 * SR), 0.002, 0.25), V(B_DROP0 + 0.6), 0.6, 0.0)
    mix_in(out, noise(0.6, 4, lo=40, hi=900)[:int(0.6 * SR)] * env(int(0.6 * SR), 0.002, 0.4), V(A_LIE), 1.0, 0.0)
    mix_in(out, tone(45, 0.8, (1, 2), a=0.002, d=0.6), V(A_LIE), 0.8, 0.0)
    for k in range(8):        # the years fly: clock ticks
        mix_in(out, noise(0.03, 50 + k, lo=2000, hi=8000)[:int(0.03 * SR)] * env(int(0.03 * SR), 0.001, 0.02), V(16.0 + k * 0.24), 0.3, 0.0)
    mix_in(out, tone(523, 1.6, (1, 0.5, 0.25), a=0.01, d=1.2) * 0.35, V(END_T), 0.5, 0.0)      # a warm chord under the lines
    mix_in(out, tone(659, 1.6, (1, 0.5), a=0.01, d=1.2) * 0.25, V(END_T + 0.05), 0.5, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 0.6, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.0, 1.5, 3.5, 5.6, 6.6, 7.4, 8.3, 9.6, 11.5, 12.9, 13.6, 14.4, 15.4,
                                                   16.8, 17.6, 18.3, 18.8, 19.4, 20.0, 20.6]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            fr = Image.fromarray(frame(t)).resize((270, 480), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, 460), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
