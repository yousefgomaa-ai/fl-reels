#!/usr/bin/env python3
"""Candidate character looks for the next reels (the owner does not like the 'tubes'). Same mocap poses, four different bodies.

    python3 stick/stylefig.py   -> stick/stylefig/looks.png
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import biz as BZ  # noqa
import plank as PK  # noqa
import perfect_wave as PW  # noqa
from compare import ell, line, poly, K  # noqa
from perfect_wave import clamp, font  # noqa
from money_chars import S  # noqa
from porchlight import P3s, loop_s, walk_s, run_s, cam_at  # noqa
import needwin as N  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = (22, 22, 30)
SKIN = (244, 244, 248)


def tint(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def tube(d, a, b, wa, wb, col, outline=None, ow=2.2, round_end=True):
    """a tapered limb between two screen points (width wa at a, wb at b), optionally outlined"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / n, dx / n

    def shape(ex):
        pts = [(a[0] + nx * (wa / 2 + ex), a[1] + ny * (wa / 2 + ex)), (b[0] + nx * (wb / 2 + ex), b[1] + ny * (wb / 2 + ex)),
               (b[0] - nx * (wb / 2 + ex), b[1] - ny * (wb / 2 + ex)), (a[0] - nx * (wa / 2 + ex), a[1] - ny * (wa / 2 + ex))]
        return pts
    for ex, c in ((ow, outline), (0.0, col)):
        if c is None:
            continue
        poly(d, shape(ex), c + (255,))
        if round_end:
            ell(d, a[0], a[1], wa / 2 + ex, wa / 2 + ex, c + (255,))
            ell(d, b[0], b[1], wb / 2 + ex, wb / 2 + ex, c + (255,))


def draw(st, cam, p, hd, spec, style, expr="neutral", k=1.0, extras=()):
    """draw one character in one of the looks: 'line', 'cartoon', 'hose', 'flat'"""
    d = ImageDraw.Draw(st)
    q = BZ.full(p, hd)
    f = np.array([math.cos(hd), 0.0, math.sin(hd)])
    lat = np.array([-math.sin(hd), 0.0, math.cos(hd)])
    P = lambda key: np.array(cam.pt(q[key]))   # noqa
    sc = lambda key: cam.scale_at(q[key])      # noqa
    shirt, pants = spec["shirt"], spec["pants"]
    prims = []

    # ----- look parameters
    if style == "line":                         # a thin classic stickman: white limbs with a dark outline, a coloured shirt, dark shoes
        arm_w, leg_w, ol, head_s, hand_r, shoe = 5.0, 7.0, OUT, 1.0, 4.0, True
    elif style == "cartoon":                    # a clothed cartoon: short sleeves, trousers with cuffs, big shoes, bigger head
        arm_w, leg_w, ol, head_s, hand_r, shoe = 9.5, 11.5, OUT, 1.25, 6.0, True
    elif style == "hose":                       # rubber-hose: smooth tapered limbs, white gloves, round shoes, a pear body
        arm_w, leg_w, ol, head_s, hand_r, shoe = 7.5, 9.0, OUT, 1.15, 8.0, True
    else:                                       # flat vector: no outlines, tapered, clean
        arm_w, leg_w, ol, head_s, hand_r, shoe = 8.5, 10.5, None, 1.1, 5.0, True
    ps = S * k

    def w_(base, key):
        return base * ps * sc(key) * 0.95

    # ----- legs (trousers), shoes
    for s_ in "lr":
        hip, kn, ft, to = "hip", "k" + s_, "f" + s_, "t" + s_
        dep = cam.depth((q[kn] + q[ft]) / 2)
        prims.append((dep, "leg", s_))
    for s_ in "lr":
        dep = cam.depth((q["e" + s_] + q["h" + s_]) / 2)
        prims.append((dep, "arm", s_))
    prims.append((cam.depth((q["neck"] + q["hip"]) / 2), "torso", None))
    prims.append((cam.depth(q["head"]) + 4, "head", None))
    prims.sort(key=lambda t: -t[0])

    for dep, kind, s_ in prims:
        if kind == "leg":
            a, b, c = np.array(cam.pt(q["hip"])), P("k" + s_), P("f" + s_)
            wk = w_(leg_w, "k" + s_)
            lc = pants
            if style == "line":
                tube(d, a, b, wk * 0.9, wk * 0.8, lc, ol, 2.0)
                tube(d, b, c, wk * 0.8, wk * 0.62, lc, ol, 2.0)
            elif style == "cartoon":
                tube(d, a, b, wk * 1.05, wk * 0.95, lc, ol, 2.4)
                tube(d, b, c, wk * 0.95, wk * 0.9, lc, ol, 2.4)
                cuff = tint(lc, 1.25)
                tube(d, c + (b - c) * 0.1, c, wk * 1.0, wk * 1.0, cuff, ol, 2.0, round_end=False)
            elif style == "hose":
                tube(d, a, b, wk * 0.8, wk * 0.7, SKIN, ol, 2.6)
                tube(d, b, c, wk * 0.7, wk * 0.62, SKIN, ol, 2.6)
                ell(d, c[0], c[1], wk * 0.5, wk * 0.5, tint(pants, 1.0) + (255,))        # sock/cuff
            else:
                tube(d, a, b, wk * 1.0, wk * 0.85, lc, None)
                tube(d, b, c, wk * 0.85, wk * 0.7, tint(lc, 0.92), None)
            if shoe:                                           # the shoe points the way he faces
                fx = np.array(cam.pt(q[to if to in q else "f" + s_]))
                tip = np.array(cam.pt(q["f" + s_] + f * 20 * ps))
                sw = wk * (0.75 if style == "line" else 1.0)
                sc_col = (36, 36, 44) if style in ("line", "cartoon") else ((236, 236, 242) if style == "hose" else tint(pants, 0.6))
                tube(d, c, tip, sw * 1.0, sw * 0.8, sc_col, ol if ol else None, 2.0)
        elif kind == "arm":
            sh = np.array(cam.pt(q["sl" if s_ == "l" else "sr"]))
            e, h = P("e" + s_), P("h" + s_)
            wa = w_(arm_w, "e" + s_)
            if style == "line":
                tube(d, sh, e, wa, wa * 0.9, SKIN, ol, 2.0)
                tube(d, e, h, wa * 0.9, wa * 0.8, SKIN, ol, 2.0)
                ell(d, h[0], h[1], wa * 0.65, wa * 0.65, SKIN + (255,), ol + (255,), 1.6)
            elif style == "cartoon":
                mid = sh + (e - sh) * 0.62                      # the short sleeve ends on the upper arm
                tube(d, sh, e, wa * 1.05, wa * 0.9, SKIN, ol, 2.2)
                tube(d, e, h, wa * 0.9, wa * 0.8, SKIN, ol, 2.2)
                tube(d, sh, mid, wa * 1.25, wa * 1.2, shirt, ol, 2.2, round_end=False)
                ell(d, h[0], h[1], wa * 0.8, wa * 0.8, SKIN + (255,), ol + (255,), 2.0)
            elif style == "hose":
                tube(d, sh, e, wa, wa * 0.85, SKIN, ol, 2.6)
                tube(d, e, h, wa * 0.85, wa * 0.78, SKIN, ol, 2.6)
                ell(d, h[0], h[1], wa * 0.95, wa * 0.95, (255, 255, 255, 255), ol + (255,), 2.2)         # a white glove
                ell(d, h[0] - wa * 0.2, h[1] - wa * 0.25, wa * 0.25, wa * 0.25, (255, 255, 255, 255))
            else:
                tube(d, sh, e, wa * 1.0, wa * 0.85, tint(shirt, 1.0), None)
                tube(d, e, h, wa * 0.85, wa * 0.7, SKIN, None)
                ell(d, h[0], h[1], wa * 0.6, wa * 0.6, SKIN + (255,))
        elif kind == "torso":
            sl, sr = P("sl"), P("sr")
            hl3 = np.array(cam.pt(q["hip"] - lat * 10 * ps)); hr3 = np.array(cam.pt(q["hip"] + lat * 10 * ps))
            neck = np.array(cam.pt(q["neck"]))
            hipc = np.array(cam.pt(q["hip"]))
            tw = w_(15 if style == "line" else 20, "neck")
            if style in ("line", "flat"):
                poly(d, [tuple(sl), tuple(sr), tuple(hr3 + (hipc - neck) * 0.02), tuple(hl3)], shirt + (255,), (ol + (255,)) if ol else None, 2.0)
                tube(d, neck, hipc, tw, tw * 0.85, shirt, ol, 2.0, round_end=False) if style == "line" else None
            elif style == "cartoon":
                tube(d, neck + (hipc - neck) * 0.05, hipc, tw * 1.35, tw * 1.1, shirt, ol, 2.4)
                # a collar and the belt
                tube(d, hipc + (neck - hipc) * 0.08, hipc, tw * 1.12, tw * 1.12, (46, 40, 36), None, 0, round_end=False)
            else:                                   # hose: a pear-shaped body
                tube(d, neck + (hipc - neck) * 0.05, hipc, tw * 1.05, tw * 1.55, shirt, ol, 2.6)
        else:                                       # head
            hp = np.array(cam.pt(q["head"]))
            R = 30 * S * cam.scale_at(q["head"]) * head_s * k
            if style in ('cartoon', 'hose', 'line'):                  # a neck: the head must not float above the shoulders
                nk = np.array(cam.pt(q['neck']))
                tube(d, nk, hp, R * 0.46, R * 0.4, SKIN, ol, 2.2, round_end=False)
            if ol:
                ell(d, hp[0], hp[1], R + 2.4, R + 2.4, ol + (255,))
            ell(d, hp[0], hp[1], R, R, SKIN + (255,))
            if style in ("cartoon", "hose"):
                ell(d, hp[0] - R * 0.35, hp[1] - R * 0.4, R * 0.3, R * 0.22, (255, 255, 255, 140))
            if style == "flat":
                ell(d, hp[0] + R * 0.3, hp[1] + R * 0.3, R * 0.6, R * 0.6, (214, 218, 230, 90))
            BZ.face_bits(d, cam, q, hd, expr, 30 * S * head_s * k)
            for fn in extras:
                fn(d, cam, q, hd, hp, R, ps)


# ---------- accessories
def glasses(d, cam, q, hd, hp, R, ps):
    fwd = np.array([math.cos(hd), 0.0, math.sin(hd)])
    side = -float(np.dot(fwd, cam.r))
    for sg in (-1, 1):
        cx = hp[0] + R * (0.15 + 0.35 * sg * (1 - abs(side)))
        ell(d, cx, hp[1] - R * 0.05, R * 0.36, R * 0.3, (255, 255, 255, 60), (24, 24, 30, 255), 2.2)
    line(d, [(hp[0] - R * 0.2, hp[1] - R * 0.05), (hp[0] + R * 0.5, hp[1] - R * 0.05)], (24, 24, 30, 255), 2.0)


def mustache(d, cam, q, hd, hp, R, ps):
    fwd = np.array([math.cos(hd), 0.0, math.sin(hd)])
    side = -float(np.dot(fwd, cam.r))
    ox = R * 0.45 * side
    poly(d, [(hp[0] + ox - R * 0.35, hp[1] + R * 0.35), (hp[0] + ox, hp[1] + R * 0.25), (hp[0] + ox + R * 0.35, hp[1] + R * 0.35), (hp[0] + ox, hp[1] + R * 0.5)], (50, 36, 30, 255))


def cap(d, cam, q, hd, hp, R, ps):
    d.chord(((hp[0] - R * 1.05) * K, (hp[1] - R * 1.0) * K, (hp[0] + R * 1.05) * K, (hp[1] + R * 0.6) * K), 180, 360, fill=(220, 70, 60, 255))


def sheet():
    os.makedirs(os.path.join(HERE, "stylefig"), exist_ok=True)
    cw, ch = 540, 640
    styles = [("line", "A  thin line"), ("cartoon", "B  clothed cartoon"), ("hose", "C  rubber hose"), ("flat", "D  flat vector")]
    dad = dict(shirt=(166, 66, 74), pants=(54, 58, 76))
    boy = dict(shirt=(70, 140, 196), pants=(86, 90, 110))
    poses = [("stand", 0), ("walk", 1), ("kneel", 2)]
    out = Image.new("RGB", (cw * 3, ch * 4), (30, 32, 40))
    for r, (st_, name) in enumerate(styles):
        for c_, (pn, ci) in enumerate(poses):
            st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 255))
            dd = ImageDraw.Draw(st)
            # a soft room
            for yy in range(0, ch, 4):
                g = int(214 - 30 * yy / ch)
                dd.rectangle((0, yy * K, cw * K, (yy + 4) * K), fill=(g, g + 4, g + 14, 255))
            dd.rectangle((0, int(ch * 0.74) * K, cw * K, ch * K), fill=(150, 124, 96, 255))
            cam = cam_at((0, 125, 0), -0.25, 0.05, 1000, cw, ch, 0.56)
            if pn == "stand":
                pd = loop_s("079/79_73", 0.3, 2.5, 0.6, -90, 0, -math.pi / 2 + 0.25, 1.0)
                draw(st, cam, pd, -math.pi / 2 + 0.25, dad, st_, "happy", 1.0, extras=(glasses, mustache))
                pb = loop_s("079/79_73", 0.3, 2.5, 1.0, 90, 0, -math.pi / 2 + 0.25, 0.68)
                draw(st, cam, pb, -math.pi / 2 + 0.25, boy, st_, "happy", 0.68, extras=(cap,))
            elif pn == "walk":
                pd = walk_s(260, -60, 0, 0.0, 1.0)
                draw(st, cam, pd, 0.0, dad, st_, "neutral", 1.0, extras=(glasses, mustache))
                pb = run_s(190, 120, 0, 0.0, 0.68)
                draw(st, cam, pb, 0.0, boy, st_, "determined", 0.68, extras=(cap,))
            else:
                pd = N.blendp_(loop_s("079/79_73", 0.3, 2.5, 0.6, -70, 0, 0.0, 1.0), P3s("023/23_03", 2.4, -70, 0, 0.0, 1.0), 1.0)
                draw(st, cam, pd, 0.0, dad, st_, "happy", 1.0, extras=(glasses, mustache))
                pb = loop_s("079/79_71", 1.0, 3.2, 0.8, 90, 0, math.pi, 0.68)
                draw(st, cam, pb, math.pi, boy, st_, "sad", 0.68, extras=(cap,))
            im = st.resize((cw, ch), Image.LANCZOS).convert("RGB")
            ImageDraw.Draw(im).text((14, 12), name if c_ == 0 else "", fill=(255, 255, 255), font=font(N.BOLD, 34))
            out.paste(im, (c_ * cw, r * ch))
    p = os.path.join(HERE, "stylefig", "looks.png")
    out.resize((cw * 3 * 2 // 3, ch * 4 * 2 // 3), Image.LANCZOS).save(p)
    print(p)


if __name__ == "__main__":
    sheet()
