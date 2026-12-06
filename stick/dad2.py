#!/usr/bin/env python3
"""WHICH DAD DID YOU HAVE? Split screen, the same son, the same mistakes, two dads.
TOP (cold, rain, blue): the dad yells - the son shrinks - a brick wall grows between them - TRUST falls to 0.
BOTTOM (warm, gold): the dad kneels, asks, helps - TRUST climbs to 100.
AGE 6 the window, AGE 12 the F, AGE 17 the car. YEARS LATER each son became his father. BE THE DAD YOU NEEDED.
Motion (CMU): quarrel gestures 18_10 / arguing 80_48 (the yelling dad), kneel + comfort 23_03, sit with the face in
the hands 22_03, scared idle 79_73, sit on a stool 13_04, walk 07_01.

    python3 stick/dad2.py --stills [t ...]   -> stick/dad2/stills.png
    python3 stick/dad2.py stick/which-dad.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lift2  # noqa   (the thick glossy body: lift2.figure2)
import perfect_wave as PW  # noqa
import race as R  # noqa
from compare import ell, line, poly, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from failfast import whip  # noqa
from orbit3d import pose3, blend3, PCam  # noqa

FPS, SR = 30, 44100
SPEED = 1.1
YELL, ARGUE, KNEEL, CRY, SCARED, SIT, WALK = ("018/18_10", "080/80_48", "023/23_03", "022/22_03", "079/79_73", "013/13_04",
                                             "007/07_01")
HI5_KID, HI5_DAD = "020/20_11", "021/21_11"     # a real two-person high five
PH = 930                         # panel height; the strip between the panels is 60 px
TOP_Y, BOT_Y = 0, PH + 60
RIGHT, LEFT = 0.0, math.pi       # headings

COLD_DAD, WARM_DAD, SON, OLD = (150, 160, 182), (246, 232, 206), (238, 238, 244), (120, 120, 128)
RED = (226, 70, 64)

# ------------------------------------------------------------------ the story (story seconds)
SCENES = [   # name, start, age label, the son's quote in the strip, son scale
    ("six", 0.0, "AGE 6", "\"DAD... I BROKE THE WINDOW.\"", 0.62),
    ("twelve", 8.0, "AGE 12", "\"DAD... I GOT AN F.\"", 0.8),
    ("seventeen", 15.5, "AGE 17", "\"DAD... I CRASHED THE CAR.\"", 0.96),
    ("later", 23.0, "YEARS LATER", "", 0.62),
]
END = 30.2
DUR = 33.2
TRUST = {"top": [(0, 100), (2.6, 100), (3.4, 72), (9.8, 70), (10.6, 44), (16.8, 42), (17.6, 18), (24.0, 16), (25.0, 0)],
         "bot": [(0, 100), (0.6, 84), (2.6, 84), (3.6, 100), (8.2, 100), (8.6, 82), (12.8, 86), (13.4, 100), (15.8, 100),
                 (16.2, 80), (19.5, 84), (20.8, 100), (30, 100)]}
CAPS = {   # panel -> (from, text)
    "top": [(0.0, "TWO DADS."), (4.4, "DAD BROKE HIS HEART."), (8.0, ""), (11.2, "SO HE STOPPED\nSHOWING HIM THINGS."), (15.5, ""),
            (18.6, "HE STOPPED\nTALKING TO HIM."), (23.0, ""), (25.6, "HE BECAME\nHIS FATHER.")],
    "bot": [(0.0, "SAME SON."), (4.4, "DAD ASKED\nIF HE WAS OK."), (8.0, ""), (10.8, "THEY STUDIED\nTOGETHER."), (13.0, "NEXT TIME: B+."),
            (15.5, ""), (18.8, "HE TOLD HIM\nEVERYTHING."), (23.0, ""), (25.6, "HE BECAME\nHIS FATHER.")],
}
BUBBLES = {
    "top": [(2.3, 4.2, "WHAT DID YOU DO?!", "dad"), (9.6, 11.2, "USELESS!", "dad"), (17.0, 18.6, "MY CAR!!", "dad"),
            (23.6, 25.4, "WHAT DID YOU DO?!", "son")],
    "bot": [(2.3, 4.2, "ARE YOU OK?", "dad"), (9.6, 10.8, "LET'S FIX IT.", "dad"),
            (17.0, 18.8, "THE CAR CAN BE FIXED.\nYOU CAN'T.", "dad"), (23.6, 25.4, "ARE YOU OK?", "son")],
}
CUTS = [s[1] for s in SCENES[1:]]
BRICKS = [9.9, 10.5, 11.1, 11.7, 17.4, 17.9, 18.4, 18.9, 19.4, 19.9] + [24.0 + 0.42 * j for j in range(14)]   # a row drops in


def scene_at(s):
    return [sc for sc in SCENES if s >= sc[1]][-1]


def interp(keys, s):
    xs, ys = zip(*keys)
    return float(np.interp(s, xs, ys))


# ------------------------------------------------------------------ poses
def floor(p):
    low = min(p["fl"][1], p["fr"][1])
    return {j: v - np.array([0, low - 2, 0]) for j, v in p.items()}


def at(name, t, x, heading, sc, t0=None, t1=None):
    if t0 is not None:
        t = t0 + (t % (t1 - t0)) if t1 else t0 + t
    return floor(pose3(name, t, (x, 0.0), heading, S * sc))


def idle(x, heading, sc, s, off=0.0):
    return at(SCARED, 0.6 + ((s + off) * 0.8) % 2.4, x, heading, sc)


def mix(a, b, k):
    return blend3(a, b, smooth(clamp(k)))


from tryagain2 import clip as _clip  # noqa
from mocap import SEG  # noqa
_PAIR_ORG = None


_ORGS = {}


def pose_shared(name, t, pos, heading, scale, pair=None, tref=0.0):
    """like pose3, but both people of a two-person take keep their real recorded positions"""
    pair = pair or (CRY, KNEEL)
    c = _clip(name)
    key = (pair, tref)
    if key not in _ORGS:
        a_, b_ = _clip(pair[0]), _clip(pair[1])
        _ORGS[key] = (a_.J["hip"][int(a_.frame(tref))] + b_.J["hip"][int(b_.frame(tref))]) / 2
    _PAIR_ORG = _ORGS[key]
    f = c.frame(t)
    i = int(f)
    a = f - i
    J = {k: c.J[k][i] * (1 - a) + c.J[k][i + 1] * a for k in c.J}
    loc = lambda v: np.array([v[0], v[1], v[2]])  # noqa  (a shared axis for both)

    def d(a_, b_):
        v = loc(J[b_] - J[a_])
        n = np.linalg.norm(v)
        return v / n if n > 1e-6 else np.array([0.0, 1.0, 0.0])
    k = c.px * scale
    off = loc(J["hip"] - _PAIR_ORG) * k
    hip = np.array([off[0], (J["hip"][1] - c.ground) * k, off[2]])
    P = {"hip": hip}
    P["neck"] = hip + d("hip", "neck") * SEG["neck"] * scale
    P["head"] = P["neck"] + d("neck", "headtop") * SEG["head"] * scale
    for sd in "lr":
        P["e" + sd] = P["neck"] + d("sh" + sd, "e" + sd) * SEG["el"] * scale
        P["h" + sd] = P["e" + sd] + d("e" + sd, "h" + sd) * SEG["hl"] * scale
        P["k" + sd] = hip + d("hip" + sd, "k" + sd) * SEG["kl"] * scale
        P["f" + sd] = P["k" + sd] + d("k" + sd, "f" + sd) * SEG["fl"] * scale
    ch, sh = math.cos(heading), math.sin(heading)
    return {kk: np.array([pos[0] + v[0] * ch - v[2] * sh, v[1], pos[1] + v[0] * sh + v[2] * ch]) for kk, v in P.items()}


PAIR_POS, PAIR_HEAD = (-50.0, 0.0), -2.2


def pair17(u, ks):
    """the son sits, face in his hands; the dad walks in, kneels by him, they stand and hold each other"""
    tp = min(6.05, 0.3 + max(0.0, u - 2.2) * 0.95)
    son = pose_shared(CRY, tp, PAIR_POS, PAIR_HEAD, S * ks)
    dad = pose_shared(KNEEL, tp, PAIR_POS, PAIR_HEAD, S)
    if u < 2.2:                                   # walking in from the right
        x0 = 170.0
        x1 = dad["hip"][0]
        k = smooth(clamp((u - 0.5) / 1.6))
        wx = lerp(x0, x1, k)
        walk = at(WALK, 0.3 + (u * 1.1) % 1.2, wx, LEFT, 1.0) if 0.5 < u < 2.1 else idle(lerp(x0, x1, k), LEFT, 1.0, u, 0.7)
        dad = mix(walk, dad, (u - 1.9) / 0.3)
    return son, dad, tp


def cast(panel, s):
    """-> list of (name, pose, body colour, scale, facing, expression) for one panel at story time s"""
    nm, t0, _, _, ks = scene_at(s)
    u = s - t0
    out = []
    DX, KX = 150.0, -150.0         # dad on the right, son on the left
    if nm in ("six", "twelve", "seventeen"):
        if panel == "top":
            dad = idle(DX, LEFT, 1.0, s)
            kid = idle(KX, RIGHT, ks, s, 1.3)
            yell = {"six": 2.3, "twelve": 9.6 - 8.0, "seventeen": 17.0 - 15.5}[nm]
            yend = yell + 2.1
            if nm == "seventeen":         # the dad goes to the car first, hands on the head
                dad = at(YELL, 4.2 + clamp((u - 0.8) / 2.0) * 0.6, DX + 40, RIGHT, 1.0)
                if u > yell:
                    dad = mix(dad, at(ARGUE, 5.9 + min(1.6, u - yell), DX + 40, LEFT, 1.0), (u - yell) / 0.3)
            elif u > yell:
                clip_, a = (YELL, 10.4) if nm == "six" else (ARGUE, 5.9)
                dad = mix(dad, at(clip_, a + min(1.7, (u - yell) * 0.9), DX, LEFT, 1.0), (u - yell) / 0.3)
            if u > yend:                  # then he turns his back on him
                dad = mix(dad, idle(DX + (40 if nm == "seventeen" else 0), RIGHT, 1.0, s), (u - yend) / 0.35)
            if u > yell + 0.2:            # the son shrinks: hides his face
                kid = mix(kid, at(CRY, 1.4 + ((u - yell) * 0.7) % 2.6, KX, RIGHT, ks), (u - yell - 0.2) / 0.4)
            w0 = yend + 0.2               # ... gets up, walks away to the corner, sits alone with his back to him
            if u > w0:
                k = smooth(clamp((u - w0) / 1.3))
                wx = lerp(KX, KX - 105, k)
                walk = at(WALK, 0.3 + ((u - w0) * 1.2) % 1.2, wx, LEFT, ks)
                kid = mix(kid, walk, (u - w0) / 0.3)
                if u > w0 + 1.2:
                    kid = mix(kid, at(CRY, 1.4 + ((u - w0) * 0.5) % 2.6, KX - 105, LEFT, ks), (u - w0 - 1.2) / 0.4)
            yelling = yell <= u < yend
            dcol = tuple(int(lerp(c, r, 0.75 * smooth(clamp((u - yell) / 0.3)) * (1 - smooth(clamp((u - yend) / 0.5)))))
                         for c, r in zip(COLD_DAD, RED))
            out += [("dad", dad, dcol, 1.0, -1 if u < yend else 1, "angry" if yelling else "cold"),
                    ("kid", kid, SON, ks, 1 if u < w0 else -1, "cry" if u > yell + 0.2 else "worried")]
        else:
            dad = idle(DX, LEFT, 1.0, s, 0.7)
            kid = idle(KX, RIGHT, ks, s, 1.9)
            care = {"six": 1.8, "twelve": 1.6, "seventeen": 1.5}[nm]
            if nm == "twelve":            # side by side on stools, then the B+ and a real high five (CMU 20_11 + 21_11)
                if u > care:
                    k = (u - care) / 0.5
                    dad = mix(dad, at(SIT, 5.0 + (u % 1.0) * 0.3, 60, math.pi / 2, 1.0), k)
                    kid = mix(kid, at(SIT, 5.0 + (u % 1.0) * 0.3, KX - 20, -math.pi / 2, ks), k)
                if u > 5.0:
                    tp = 0.55 + 0.5 * smooth(clamp((u - 5.0) / 0.55))
                    tp = tp if u < 5.9 else 1.05 - 0.04 * math.sin((u - 5.9) * 3)
                    hk = pose_shared(HI5_KID, tp, (-50.0, 0.0), 0.0, S * ks, (HI5_KID, HI5_DAD), 1.0)
                    hd = pose_shared(HI5_DAD, tp, (-50.0, 0.0), 0.0, S, (HI5_KID, HI5_DAD), 1.0)
                    kid = mix(kid, floor(hk), (u - 5.0) / 0.35)
                    dad = mix(dad, floor(hd), (u - 5.0) / 0.35)
                out += [("dad", dad, WARM_DAD, 1.0, -1, "happy" if u > 5.3 else "warm"),
                        ("kid", kid, SON, ks, 1, "happy" if u > 5.0 else "worried")]
            elif nm == "seventeen":
                son, dad, tp = pair17(u, ks)
                out += [("dad", dad, WARM_DAD, 1.0, -1, "warm"), ("kid", son, SON, ks, 1, "happy" if tp > 4.8 else "cry")]
            else:
                if u > care:                # walks in, kneels to his level
                    kx_ = KX + 175
                    dad = mix(dad, at(KNEEL, min(3.9, 0.3 + (u - care) * 0.9), kx_, LEFT, 1.0), (u - care) / 0.5)
                out += [("dad", dad, WARM_DAD, 1.0, -1, "warm"),
                        ("kid", kid, SON, ks, 1, "happy" if u > care + 2.6 else "worried")]
    else:                                  # years later: the son is the dad now; the old dad watches from the back
        GX, NX, OX = 40.0, -190.0, -320.0
        old = {j: v + np.array([0, 0, 260.0]) for j, v in idle(OX, RIGHT, 0.98, s, 0.4).items()}
        kid = idle(NX, RIGHT, 0.62, s, 1.1)
        if panel == "top":
            son = idle(GX, LEFT, 1.0, s, 2.0)
            if u > 0.6:
                son = mix(son, at(YELL, 10.4 + min(1.7, (u - 0.6) * 0.9), GX, LEFT, 1.0), (u - 0.6) / 0.3)
                kid = mix(kid, at(CRY, 1.4 + ((u - 0.6) * 0.7) % 2.6, NX, RIGHT, 0.62), (u - 0.8) / 0.4)
            if u > 3.0:                    # and turns his back, like his father did
                son = mix(son, idle(GX, RIGHT, 1.0, s, 2.0), (u - 3.0) / 0.35)
            red = 0.75 * smooth(clamp((u - 0.6) / 0.3)) * (1 - smooth(clamp((u - 3.0) / 0.5)))
            scol = tuple(int(lerp(c, r, red)) for c, r in zip(SON, RED))
            out += [("old", old, OLD, 0.98, 1, "cold"), ("son", son, scol, 1.0, -1 if u < 3.0 else 1, "angry" if 0.6 < u < 3.0 else "cold"),
                    ("kid", kid, SON, 0.62, 1, "cry" if u > 0.8 else "worried")]
        else:
            son = idle(GX, LEFT, 1.0, s, 2.0)
            if u > 0.6:
                son = mix(son, at(KNEEL, min(3.9, 0.3 + (u - 0.6) * 0.9), GX, LEFT, 1.0), (u - 0.6) / 0.5)
            if u > 3.0:                    # the boy walks into his arms
                k = smooth(clamp((u - 3.0) / 1.3))
                kx = lerp(NX, -55.0, k)
                kid = mix(kid, at(WALK, 0.3 + ((u - 3.0) * 1.3) % 1.2, kx, RIGHT, 0.62), (u - 3.0) / 0.3)
                if u > 4.2:
                    kid = mix(kid, idle(-55.0, RIGHT, 0.62, s, 1.1), (u - 4.2) / 0.3)
            out += [("old", old, (226, 214, 190), 0.98, 1, "happy" if u > 3.0 else "warm"), ("son", son, SON, 1.0, -1, "warm"),
                    ("kid", kid, SON, 0.62, 1, "happy" if u > 3.0 else "worried")]
    return out


# ------------------------------------------------------------------ clothes (drawn over the thick glossy body)
OUTFITS = {   # role/panel -> shirt, pants, sleeve ('long'/'short'), extra
    ("dad", "top"): ((46, 52, 66), (30, 32, 40), "long", "tie"),
    ("dad", "bot"): ((214, 150, 70), (60, 80, 118), "long", "knit"),
    ("kid", "top"): ((74, 128, 214), (44, 52, 72), "short", None),
    ("kid", "bot"): ((74, 128, 214), (44, 52, 72), "short", None),
    ("son", "top"): ((46, 52, 66), (30, 32, 40), "long", "tie"),
    ("son", "bot"): ((214, 150, 70), (60, 80, 118), "long", "knit"),
    ("old", "top"): ((40, 44, 54), (26, 28, 34), "long", None),
    ("old", "bot"): ((180, 120, 60), (52, 66, 96), "long", None),
}


def dress(st, sp, s_, light, outfit, alpha=1.0, teen=False):
    import lift2 as L2
    shirt, pants, sleeve, extra = outfit
    if teen:
        sleeve = "long"
    pad = 80 * s_
    xs = [p[0] for p in sp.values()]
    ys = [p[1] for p in sp.values()]
    x0, y0 = int(min(xs) - pad), int(min(ys) - pad)
    x1, y1 = int(max(xs) + pad), int(max(ys) + pad)
    w2, h2 = (x1 - x0) * K, (y1 - y0) * K
    if w2 < 8 or h2 < 8:
        return

    def Q(p):
        return ((p[0] - x0) * K, (p[1] - y0) * K)
    k = s_ * K
    lw = 16.2 * k
    layers = []
    pm = Image.new("L", (w2, h2), 0)                # pants
    pd = ImageDraw.Draw(pm)
    for kn, ft in (("kl", "fl"), ("kr", "fr")):
        L2._cap(pd, Q, sp["hip"], sp[kn], lw, lw)
        fx = (sp[kn][0] * 0.12 + sp[ft][0] * 0.88, sp[kn][1] * 0.12 + sp[ft][1] * 0.88)
        L2._cap(pd, Q, sp[kn], fx, lw, lw * 1.05)
    L2._cap(pd, Q, sp["hip"], (sp["hip"][0] * 0.8 + sp["neck"][0] * 0.2, sp["hip"][1] * 0.8 + sp["neck"][1] * 0.2), 18 * k, 18 * k)
    layers.append((pm, pants))
    sm = Image.new("L", (w2, h2), 0)                # shirt
    sd = ImageDraw.Draw(sm)
    L2._cap(sd, Q, sp["neck"], (sp["hip"][0] * 0.9 + sp["neck"][0] * 0.1, sp["hip"][1] * 0.9 + sp["neck"][1] * 0.1), 18.5 * k, 18 * k)
    for el, hd in (("el", "hl"), ("er", "hr")):
        L2._cap(sd, Q, sp["neck"], sp[el], lw, lw)
        if sleeve == "long":
            wr = (sp[el][0] * 0.15 + sp[hd][0] * 0.85, sp[el][1] * 0.15 + sp[hd][1] * 0.85)
            L2._cap(sd, Q, sp[el], wr, lw, lw)
    layers.append((sm, shirt))
    out = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    lx, ly = light
    for m, col in layers:
        a = np.asarray(m, np.float32) / 255
        dd = 8 * s_ * K
        away = np.roll(np.roll(a, int(lx * dd), 1), int(ly * dd), 0)
        toward = np.roll(np.roll(a, int(-lx * dd), 1), int(-ly * dd), 0)
        sh = np.asarray(Image.fromarray((a * (1 - away) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5 * s_ * K)), np.float32)[..., None] / 255
        rm = np.asarray(Image.fromarray((a * (1 - toward) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5 * s_ * K)), np.float32)[..., None] / 255
        yy = np.linspace(0, 1, h2, dtype=np.float32)[:, None, None]
        c = np.array(col, np.float32)[None, None, :] * (1.08 - 0.16 * yy)
        c = c * (1 - 0.5 * sh) + 40 * rm
        rgb = Image.fromarray(np.clip(c * np.ones((h2, w2, 1), np.float32), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        rgb.putalpha(m)
        o = Image.new("RGBA", m.size, (14, 14, 18, 255))
        o.putalpha(m.filter(ImageFilter.MaxFilter(int(2.2 * s_ * K) * 2 + 1)))
        o.alpha_composite(rgb)
        out.alpha_composite(o)
    d = ImageDraw.Draw(out)
    nx, ny = Q(sp["neck"])
    hx, hy = Q(sp["hip"])
    if extra == "tie":                               # a red tie down the chest
        L_ = 0.42
        tx, ty = nx + (hx - nx) * L_, ny + (hy - ny) * L_
        w_ = 7 * k
        d.polygon([(nx - w_ * 0.8, ny + 4 * k), (nx + w_ * 0.8, ny + 4 * k), (tx + w_, ty), (tx, ty + w_ * 1.6), (tx - w_, ty)],
                  fill=(170, 30, 36, 255), outline=(14, 14, 18, 255))
    if extra == "knit":                              # knit ribs at the hem
        for j in range(3):
            u = 0.78 + j * 0.05
            cx, cy = nx + (hx - nx) * u, ny + (hy - ny) * u
            d.line([(cx - 15 * k, cy), (cx + 15 * k, cy)], fill=tuple(int(v * 0.7) for v in shirt) + (255,), width=max(1, int(2 * k)))
    if alpha < 0.999:
        out.putalpha(out.split()[3].point(lambda v: int(v * alpha)))
    st.alpha_composite(out, (x0 * K, y0 * K))


def flush(st, sp, hr, amt):
    """an angry red flush on the head + a vein"""
    if amt <= 0.02:
        return
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    hx, hy = sp["head"]
    ImageDraw.Draw(g).ellipse(((hx - hr) * K, (hy - hr) * K, (hx + hr) * K, (hy + hr) * K), fill=(230, 40, 40, int(150 * amt)))
    st.alpha_composite(g)
    d = ImageDraw.Draw(st)
    vx, vy = hx - hr * 0.45, hy - hr * 0.55
    for a in (0.3, 1.9, 3.5):
        line(d, [(vx, vy), (vx + hr * 0.18 * math.cos(a), vy + hr * 0.18 * math.sin(a))], (150, 0, 10, int(255 * amt)), 3)


# ------------------------------------------------------------------ drawing helpers
def cam_for(s, which="top"):
    nm, t0, _, _, _ = scene_at(s)
    u = s - t0
    push = 1 - 0.07 * smooth(clamp(u / 6.5))
    tx, ty = 20.0, 100.0
    for b0, b1, txt, who in BUBBLES[which]:          # a quick punch-in on every key line
        if b0 <= s < b1 + 0.6:
            k = smooth(clamp((s - b0) / 0.25)) * (1 - smooth(clamp((s - b1) / 0.6)))
            push *= 1 - 0.16 * k
            ty += 25 * k
    if which == "bot" and nm == "seventeen":         # in close on the embrace
        k = smooth(clamp((u - 4.0) / 1.5))
        push *= 1 - 0.18 * k
        tx = lerp(tx, -60, k)
        ty += 20 * k
    return PCam((tx, ty, 0), 0.0, 0.03, 1050 * push, 1500, W, PH, 0.6)


def face(d, sp, z, facing, expr, t, hr):
    hx, hy = sp["head"]
    cx, cy = hx + facing * hr * 0.28, hy + hr * 0.08
    ink = (18, 18, 24, 255)
    ex = [cx - hr * 0.3, cx + hr * 0.3]
    ey = cy - hr * 0.12
    er = hr * 0.1
    if expr == "cry":                              # eyes shut, tears
        for x in ex:
            line(d, [(x - er * 1.3, ey), (x + er * 1.3, ey + er * 0.4)], ink, max(2, int(2.2 * z)))
        for k, x in enumerate(ex):
            ph = (t * 1.3 + k * 0.5) % 1.0
            ell(d, x, ey + hr * (0.2 + 0.7 * ph), hr * 0.07, hr * 0.11, (140, 200, 255, int(255 * (1 - ph))))
        d.arc(((cx - hr * 0.22) * K, (cy + hr * 0.22) * K, (cx + hr * 0.22) * K, (cy + hr * 0.5) * K), 200, 340, fill=ink,
              width=int(2.4 * z * K))
        return
    for x in ex:
        ell(d, x, ey, er, er * 1.25, ink)
        ell(d, x + er * 0.35, ey - er * 0.4, er * 0.35, er * 0.35, (255, 255, 255, 230))
    if expr == "angry":                            # brows down, mouth wide open
        for k, x in enumerate(ex):
            sgn = 1 if k == 0 else -1
            line(d, [(x - er * 1.8, ey - er * (2.6 + sgn * 0.9)), (x + er * 1.8, ey - er * (2.6 - sgn * 0.9))], ink, max(2, int(2.6 * z)))
        mo = 0.6 + 0.4 * abs(math.sin(t * 14))
        ell(d, cx, cy + hr * 0.38, hr * 0.26, hr * 0.2 * mo, (90, 20, 26, 255))
        return
    if expr == "worried":
        for k, x in enumerate(ex):
            sgn = 1 if k == 0 else -1
            line(d, [(x - er * 1.6, ey - er * (2.2 - sgn * 0.6)), (x + er * 1.6, ey - er * (2.2 + sgn * 0.6))], ink, max(2, int(2 * z)))
        d.arc(((cx - hr * 0.16) * K, (cy + hr * 0.3) * K, (cx + hr * 0.16) * K, (cy + hr * 0.5) * K), 200, 340, fill=ink,
              width=int(2.2 * z * K))
        return
    if expr in ("warm", "happy"):
        d.arc(((cx - hr * 0.26) * K, (cy + hr * 0.05) * K, (cx + hr * 0.26) * K, (cy + hr * 0.42) * K), 20, 160, fill=ink,
              width=int(2.6 * z * K))
        if expr == "happy":
            for x in ex:
                ell(d, x, ey + hr * 0.32, hr * 0.1, hr * 0.06, (255, 150, 150, 110))
        return
    line(d, [(cx - hr * 0.18, cy + hr * 0.36), (cx + hr * 0.18, cy + hr * 0.36)], ink, max(2, int(2.4 * z)))     # cold


_BG = {}


def room(warm):
    """the panel background: back wall, the window, a floor; cached per mood"""
    key = "w" if warm else "c"
    if key in _BG:
        return _BG[key]
    yy, xx = np.mgrid[0:PH, 0:W].astype(np.float32)
    fl = 700
    if warm:
        wall = np.array([58, 38, 22], np.float32)
        glow = np.exp(-(((xx - 700) / 520) ** 2 + ((yy - 400) / 420) ** 2))[..., None]
        a = wall * (0.55 + 0.9 * glow) + np.array([80, 50, 14]) * glow
        a[yy >= fl] = (np.array([36, 24, 14]) * (1 + 0.6 * np.exp(-((xx[yy >= fl] - 540) / 500) ** 2))[:, None])
    else:
        wall = np.array([16, 24, 46], np.float32)
        glow = np.exp(-(((xx - 830) / 420) ** 2 + ((yy - 370) / 360) ** 2))[..., None]
        a = wall * (0.7 + 0.6 * glow) + np.array([10, 20, 46]) * glow
        a[yy >= fl] = (np.array([10, 14, 26]) * (1 + 0.5 * np.exp(-((xx[yy >= fl] - 540) / 500) ** 2))[:, None])
    a[(yy >= fl - 2) & (yy < fl + 2)] *= 1.6
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    # the window (right side of the wall)
    wx0, wy0, wx1, wy1 = 720, 250, 940, 500
    sky = (255, 196, 120) if warm else (40, 62, 120)
    d.rectangle((wx0, wy0, wx1, wy1), fill=sky + (255,))
    if warm:                                       # sunset glow in the glass
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((wx0 - 160, wy0 - 160, wx1 + 160, wy1 + 160), fill=(255, 170, 80, 80))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(60)))
        rays = Image.new("RGBA", im.size, (0, 0, 0, 0))
        rd = ImageDraw.Draw(rays)
        for k in range(5):                         # light rays falling on the floor
            x0 = wx0 + k * 50
            rd.polygon([(x0, wy1), (x0 + 30, wy1), (x0 - 340 + k * 40, fl + 200), (x0 - 420 + k * 40, fl + 200)], fill=(255, 200, 120, 22))
        im.alpha_composite(rays.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im)
    frame_c = (96, 64, 40, 255) if warm else (52, 60, 86, 255)
    d.rectangle((wx0, wy0, wx1, wy1), outline=frame_c, width=12)
    d.line(((wx0 + wx1) / 2, wy0, (wx0 + wx1) / 2, wy1), fill=frame_c, width=8)
    d.line((wx0, (wy0 + wy1) / 2, wx1, (wy0 + wy1) / 2), fill=frame_c, width=8)
    d.rectangle((wx0 - 20, wy1, wx1 + 20, wy1 + 16), fill=frame_c)
    # a lamp on the left, a picture frame
    lc = (255, 210, 140) if warm else (120, 140, 190)
    d.rectangle((110, 290, 250, 400), outline=frame_c, width=8)
    if warm:
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((50, 450, 250, 630), fill=lc + (90,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(im)
    d.line((150, fl, 150, 540), fill=(30, 22, 16, 255) if warm else (24, 28, 40, 255), width=8)
    d.polygon([(110, 540), (190, 540), (170, 490), (130, 490)], fill=lc + (255,))
    _BG[key] = im.resize((W * K, PH * K), Image.BILINEAR)
    return _BG[key]


def rain(st, t):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for k in range(70):
        x = rng.uniform(0, W)
        sp_ = rng.uniform(900, 1400)
        y = (rng.uniform(0, PH) + t * sp_) % (PH + 80) - 40
        if 720 < x < 940 and 250 < y < 500:        # brighter through the window
            a = 170
        else:
            a = 55
        line(d, [(x, y), (x - 8, y + 34)], (170, 190, 230, a), 2)


def dust_motes(st, t):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(9)
    for k in range(40):
        x = (rng.uniform(0, W) + 20 * math.sin(t * 0.6 + k)) % W
        y = (rng.uniform(0, PH) - t * rng.uniform(8, 20)) % PH
        r = rng.uniform(1.5, 3.5)
        ell(d, x, y, r, r, (255, 220, 160, int(120 + 80 * math.sin(t * 2 + k))))


def window_crack(st, amt, t_since, warm):
    """the ball goes through the window: a star of cracks + shards falling"""
    if amt <= 0:
        return
    d = ImageDraw.Draw(st)
    cx, cy = 830, 360
    rng = np.random.default_rng(4)
    col = (230, 240, 255, 230) if not warm else (255, 250, 235, 230)
    for k in range(11):
        a = k / 11 * 2 * math.pi + rng.uniform(-0.2, 0.2)
        L = rng.uniform(60, 130) * amt
        pts = [(cx, cy)]
        for j in range(1, 4):
            pts.append((cx + math.cos(a) * L * j / 3 + rng.uniform(-6, 6), cy + math.sin(a) * L * j / 3 + rng.uniform(-6, 6)))
        line(d, pts, col, 3)
    ell(d, cx, cy, 14, 14, col)
    if 0 <= t_since < 1.4:                         # shards
        for k in range(14):
            vx, vy = rng.uniform(-260, 120), rng.uniform(-200, 40)
            x = cx + vx * t_since
            y = cy + vy * t_since + 900 * t_since ** 2
            if y < 700:
                r = rng.uniform(5, 11)
                poly(d, [(x, y - r), (x + r * 0.7, y + r * 0.4), (x - r * 0.6, y + r * 0.5)], (220, 235, 255, 220))
    if t_since < 0.12:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(((cx - 150) * K, (cy - 150) * K, (cx + 150) * K, (cy + 150) * K), fill=(255, 255, 255, 170))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * K)))


def ball(st, u):
    """the ball flies from the boy to the window (0 -> 0.45 s)"""
    if not (0 <= u < 0.45):
        return
    k = u / 0.45
    x = lerp(260, 830, k)
    y = lerp(640, 360, k) - 120 * math.sin(math.pi * k)
    d = ImageDraw.Draw(st)
    ell(d, x, y, 18, 18, (12, 12, 16, 255))
    ell(d, x, y, 15, 15, (240, 90, 60, 255))
    line(d, [(x - 15, y), (x + 15, y)], (255, 220, 200, 255), 2)


def card(st, x, y, grade, a, rot, col):
    """a test paper with a big grade (a floating label, never held)"""
    if a <= 0:
        return
    w_, h_ = 110, 140
    im = Image.new("RGBA", (w_ * K, h_ * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w_ * K - 1, h_ * K - 1), 10 * K, fill=(250, 248, 240, 255), outline=(20, 20, 24, 255), width=3 * K)
    for k in range(4):
        d.line((14 * K, (90 + k * 12) * K, (w_ - 14) * K, (90 + k * 12) * K), fill=(170, 170, 180, 255), width=2 * K)
    f = font("InterDisplay-Bold.otf", (58 if len(grade) < 2 else 48) * K)
    tw = f.getlength(grade)
    d.text(((w_ * K - tw) / 2, 12 * K), grade, font=f, fill=col + (255,))
    im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
    if a < 1:
        im.putalpha(im.split()[3].point(lambda v: int(v * a)))
    st.alpha_composite(im, (int(x * K - im.width / 2), int(y * K - im.height / 2)))


def car(st, cam, x, smoke, t, warm):
    d = ImageDraw.Draw(st)
    P = lambda a, b: cam.pt((x + a, b, 30))  # noqa
    body = (70, 84, 110, 255) if not warm else (150, 70, 52, 255)
    pts = [P(-210, 18), P(210, 18), P(210, 70), P(150, 80), P(90, 125), P(-80, 125), P(-140, 80), P(-210, 74)]
    poly(d, pts, body)
    line(d, pts + [pts[0]], (12, 12, 16, 255), 4)
    poly(d, [P(80, 82), P(70, 116), P(-10, 116), P(-10, 82)], (150, 190, 230, 255))
    poly(d, [P(-24, 82), P(-24, 116), P(-74, 116), P(-118, 82)], (150, 190, 230, 255))
    for wx in (-130, 130):
        c = P(wx, 18)
        r = 30 * cam.scale_at((x + wx, 18, 30))
        ell(d, c[0], c[1], r, r, (14, 14, 18, 255))
        ell(d, c[0], c[1], r * 0.45, r * 0.45, (150, 150, 160, 255))
    fr = P(210, 50)                                 # the crushed front
    poly(d, [P(210, 30), P(190, 50), P(212, 66), P(196, 74)], (40, 40, 46, 255))
    if smoke > 0:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for k in range(7):
            ph = (t * 0.5 + k / 7) % 1.0
            sx = fr[0] + 30 * math.sin(k * 2 + t) + 40 * ph
            sy = fr[1] - ph * 260
            r = 30 + 60 * ph
            gd.ellipse(((sx - r) * K, (sy - r) * K, (sx + r) * K, (sy + r) * K), fill=(150, 150, 160, int(110 * (1 - ph) * smoke)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * K)))


def wall(st, cam, x, rows, base_rows=0):
    """bricks between them; `rows` may be fractional: the newest row drops in"""
    d = ImageDraw.Draw(st)
    bw, bh = 34.0, 17.0
    full = int(rows)
    frac = rows - full
    for r in range(full + (1 if frac > 0 else 0)):
        drop = 0.0 if r < full else (1 - smooth(frac)) * 160
        y0 = r * bh + drop
        for c in range(2):
            off = (r % 2) * bw * 0.5
            xa = x - bw + c * bw - off * 0.0 + (r % 2) * 8
            p0, p1 = cam.pt((xa, y0, 0)), cam.pt((xa + bw - 2, y0 + bh - 2, 0))
            shade = 0.85 + 0.15 * ((r * 7 + c * 3) % 5) / 4
            col = tuple(int(v * shade) for v in (120, 62, 48)) + (255,)
            d.rectangle((min(p0[0], p1[0]) * K, min(p0[1], p1[1]) * K, max(p0[0], p1[0]) * K, max(p0[1], p1[1]) * K), fill=col,
                        outline=(30, 16, 14, 255), width=2 * K)


def bricks_at(s):
    """rows of the top wall: grows at 12 and 17; a new wall in 'later'"""
    rows = 0.0
    for k, b in enumerate(BRICKS[:10]):
        rows += clamp((s - b) / 0.3)
    return rows


def caption(im, y, txt, a, warm):
    if a <= 0:
        return
    d = ImageDraw.Draw(im)
    lines = txt.split("\n")
    for k, ln in enumerate(lines):
        PW.spaced(d, W / 2, y + k * 66, ln, font("InterDisplay-Bold.otf", 56), (255, 255, 255, int(255 * a)), 3)


def bubble(lay, txt, x, y, k, warm):
    if k <= 0.02:
        return
    lines = txt.split("\n")
    size = 46
    f = font("InterDisplay-Bold.otf", int(size * K * k))
    tw = max(f.getlength(ln) for ln in lines)
    bw, bh = tw + 40 * K * k, (size * 1.25 * len(lines) + 26) * K * k
    x = min(W - 30 - bw / K / 2, max(30 + bw / K / 2, x))
    d = ImageDraw.Draw(lay)
    x0, y0 = x * K - bw / 2, y * K - bh
    fill = (255, 246, 228, 250) if warm else (255, 255, 255, 250)
    ink = (20, 20, 26, 255)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], int(16 * K * k), fill=fill, outline=ink, width=int(4 * K))
    d.polygon([(x * K - 14 * K * k, y0 + bh - 3), (x * K + 14 * K * k, y0 + bh - 3), (x * K, y0 + bh + 22 * K * k)], fill=fill, outline=ink)
    col = (200, 30, 30, 255) if not warm else (150, 80, 10, 255)
    for j, ln in enumerate(lines):
        lw_ = f.getlength(ln)
        d.text((x * K - lw_ / 2, y0 + (13 + j * size * 1.25) * K * k), ln, font=f, fill=col)


def meter(im, y, val, warm):
    d = ImageDraw.Draw(im)
    x0, w_ = 60, 300
    PW.spaced(d, x0 + 70, y, "TRUST", font("Inter-SemiBold.otf", 26), (230, 230, 240, 220), 5)
    PW.spaced(d, x0 + w_ - 20, y - 8, f"{int(round(val))}", font("InterDisplay-Bold.otf", 44),
              ((255, 214, 120, 255) if warm else (255, 120, 110, 255)), 2)
    d.rounded_rectangle((x0, y + 46, x0 + w_, y + 62), 8, fill=(0, 0, 0, 140), outline=(255, 255, 255, 60), width=2)
    c = (255, 196, 90, 255) if warm else (230, 70, 64, 255)
    if val > 1:
        d.rounded_rectangle((x0 + 3, y + 49, x0 + 3 + (w_ - 6) * val / 100, y + 59), 5, fill=c)


# ------------------------------------------------------------------ one panel
def panel(which, s):
    warm = which == "bot"
    cam = cam_for(s, which)
    st = Image.new("RGBA", (W * K, PH * K), (0, 0, 0, 255))
    st.alpha_composite(room(warm))
    nm, t0, _, _, ks = scene_at(s)
    u = s - t0
    if warm:
        dust_motes(st, s)
    else:
        rain(st, s)
    # window: cracked during AGE 6 (the ball at 0.0)
    if nm == "six":
        ball(st, u)
        window_crack(st, smooth(clamp((u - 0.45) / 0.12)), u - 0.45, warm)
    # props
    if nm == "seventeen":
        car(st, cam, 300, 1.0, s, warm)
        if warm:
            son_, _, _ = pair17(u, ks)
            d = ImageDraw.Draw(st)
            hx_, hy_ = son_["hip"][0], max(10.0, son_["hip"][1] - 10)
            for zz in (-30, 30):
                line(d, [cam.pt((hx_ - 80, hy_, zz)), cam.pt((hx_ + 70, hy_, zz))], (40, 24, 14, 255), 26)
                line(d, [cam.pt((hx_ - 78, hy_, zz)), cam.pt((hx_ + 68, hy_, zz))], (176, 122, 70, 255), 20)
            for o in (-66, 56):
                line(d, [cam.pt((hx_ + o, hy_, 0)), cam.pt((hx_ + o, 0, 0))], (40, 24, 14, 255), 15)
                line(d, [cam.pt((hx_ + o, hy_, 0)), cam.pt((hx_ + o, 0, 0))], (150, 100, 56, 255), 10)
    if nm == "twelve" and warm and u > 1.6:            # the study table
        d = ImageDraw.Draw(st)
        a, b = cam.pt((-140, 70, 40)), cam.pt((20, 70, 40))
        line(d, [a, b], (90, 58, 34, 255), 14)
        for xx in (-130, 10):
            line(d, [cam.pt((xx, 70, 40)), cam.pt((xx, 0, 40))], (70, 44, 26, 255), 10)
        for role, pp, *_ in cast("bot", s):          # stools under the two sitters
            if role in ("dad", "kid"):
                hx_, hy_ = pp["hip"][0], max(10.0, pp["hip"][1] - 8)
                line(d, [cam.pt((hx_ - 40, hy_, 10)), cam.pt((hx_ + 40, hy_, 10))], (40, 24, 14, 255), 22)
                line(d, [cam.pt((hx_ - 38, hy_, 10)), cam.pt((hx_ + 38, hy_, 10))], (176, 122, 70, 255), 16)
                for o in (-30, 30):
                    line(d, [cam.pt((hx_ + o, hy_, 10)), cam.pt((hx_ + o * 1.25, 0, 10))], (40, 24, 14, 255), 13)
                    line(d, [cam.pt((hx_ + o, hy_, 10)), cam.pt((hx_ + o * 1.25, 0, 10))], (150, 100, 56, 255), 9)
        bk = cam.pt((-60, 78, 40))
        poly(d, [(bk[0] - 40, bk[1]), (bk[0] + 40, bk[1]), (bk[0] + 34, bk[1] - 12), (bk[0] - 34, bk[1] - 12)], (80, 120, 200, 255))
    if not warm:
        rows = bricks_at(s) if nm != "later" else sum(clamp((s - (24.0 + 0.42 * j)) / 0.3) for j in range(14))
        if rows > 0:
            wall(st, cam, -10 if nm != "later" else -55, rows)
    # glow behind the warm pair
    if warm and u > 1.6:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        c = cam.pt((-60, 90, 0))
        r = 300 * smooth(clamp((u - 1.6) / 1.0))
        ImageDraw.Draw(g).ellipse(((c[0] - r) * K, (c[1] - r * 0.8) * K, (c[0] + r) * K, (c[1] + r * 0.8) * K), fill=(255, 190, 100, 70))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
    if warm and nm == "later" and s > END - 2.4:     # the payoff: the warm home fills with gold
        k = smooth(clamp((s - (END - 2.4)) / 2.0))
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        c = cam.pt((-120, 110, 0))
        for j in range(14):                                # soft rays
            ang = j / 14 * 2 * math.pi + s * 0.25
            L = 900 * k
            gd.polygon([(c[0] * K, c[1] * K), ((c[0] + math.cos(ang - 0.07) * L) * K, (c[1] + math.sin(ang - 0.07) * L) * K),
                        ((c[0] + math.cos(ang + 0.07) * L) * K, (c[1] + math.sin(ang + 0.07) * L) * K)], fill=(255, 210, 120, int(40 * k)))
        r = 520 * k
        gd.ellipse(((c[0] - r) * K, (c[1] - r * 0.8) * K, (c[0] + r) * K, (c[1] + r * 0.8) * K), fill=(255, 200, 110, int(90 * k)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40 * K)))
    heads = {}
    people = cast(which, s)
    for role, p, col, sc, fc, expr in sorted(people, key=lambda q: q[0] != "old"):
        sp = cam.pose(p)
        z = cam.scale_at(p["hip"])
        hm = 1.25 if role == "kid" else 1.0
        sh_ = ImageDraw.Draw(st)                      # contact shadow
        fx = (sp["fl"][0] + sp["fr"][0]) / 2
        fy = max(sp["fl"][1], sp["fr"][1])
        ell(sh_, fx, fy + 4, 70 * z * sc, 10 * z, (0, 0, 0, 120))
        alpha = 0.55 if role == "old" else 1.0
        light = (0.5, -0.85) if warm else (-0.5, -0.85)
        skin = (238, 238, 244) if role != "old" else ((150, 150, 158) if not warm else (226, 214, 190))
        lift2.figure2(st, sp, S * z * sc, light=light, body=skin, alpha=alpha, head=hm)
        dress(st, sp, S * z * sc, light, OUTFITS[(role, which)], alpha, teen=(role == "kid" and sc > 0.9))
        hr = 36 * S * z * sc * hm
        redness = 0.0 if col in (SON, WARM_DAD, COLD_DAD, OLD) else clamp((col[0] - col[2]) / 160)
        if expr == "angry" or redness > 0:
            flush(st, sp, hr, max(redness, 0.8 if expr == "angry" else 0))
        face(ImageDraw.Draw(st), sp, z * sc, fc, expr, s, hr)
        heads[role] = (sp["head"][0], sp["head"][1] - hr)
    # the F card (age 12): pops at the boy; top: slapped to the floor; bottom: flips to B+
    if nm == "twelve":
        kx, ky = heads["kid"]
        if not warm:
            if u < 1.8:
                card(st, kx + 90, ky + 30, "F", smooth(clamp((u - 0.2) / 0.2)), 8, (210, 30, 30))
            else:
                v = u - 1.8
                fx_ = lerp(kx + 90, kx + 220, smooth(clamp(v / 0.5)))
                fy_ = lerp(ky + 30, cam.pt((0, 0, 0))[1] - 30, clamp(v / 0.5) ** 2)
                card(st, fx_, fy_, "F", 1.0, 8 + 80 * smooth(clamp(v / 0.5)), (210, 30, 30))
        else:
            g = "F" if u < 5.0 else "B+"
            flip = abs(math.cos(math.pi * clamp((u - 4.8) / 0.4))) if 4.8 < u < 5.2 else 1.0
            card(st, cam.pt((-30, 150, 40))[0] + (-150 if u > 5.0 else 0), cam.pt((-30, 150, 40))[1] - 40 - (170 if u > 5.0 else 0) * smooth(clamp((u - 5.0) / 0.3)), g, flip * smooth(clamp((u - 0.2) / 0.2)), -6,
                 (210, 30, 30) if g == "F" else (30, 150, 60))
            if 5.0 <= u < 6.2:                        # sparkle on the B+
                d = ImageDraw.Draw(st)
                cx, cy = cam.pt((-30, 150, 40))
                cx -= 150
                cy -= 40 + 170 * smooth(clamp((u - 5.0) / 0.3))
                for k in range(8):
                    a = k * math.pi / 4 + u
                    r0, r1 = 80 + 60 * (u - 5), 100 + 90 * (u - 5)
                    line(d, [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
                         (255, 230, 140, int(255 * (1.2 - (u - 5)))), 4)
    # bubbles (2x layer)
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    for b0, b1, txt, who in BUBBLES[which]:
        if b0 <= s < b1:
            k = min(1.0, (s - b0) / 0.12) * (1 - smooth(clamp((s - b1 + 0.15) / 0.15)))
            k = k * (1 + 0.12 * math.sin(math.pi * min(1.0, (s - b0) / 0.2)))
            who_ = who if who in heads else "dad"
            if who_ in heads:
                hx, hy = heads[who_]
                bubble(lay, txt, hx, hy - 24, k, warm)
    st.alpha_composite(lay)
    im = st.resize((W, PH), Image.LANCZOS)
    # caption + meter
    caps = [c for c in CAPS[which] if s >= c[0]]
    if caps and s < END:
        c0, txt = caps[-1]
        caption(im, 70, txt, smooth(prog(s, c0, c0 + 0.25)), warm)
    if s < END:
        meter(im, PH - 110, interp(TRUST[which], s), warm)
    # shake on the yell
    if not warm:
        for b0, b1, txt, who in BUBBLES["top"]:
            if 0 <= s - b0 < 0.35:
                a_ = 1 - (s - b0) / 0.35
                im = Image.fromarray(np.roll(np.asarray(im), (int(8 * a_ * math.sin(s * 90)), int(8 * a_ * math.cos(s * 70))), axis=(0, 1)))
    return im


_yy, _xx = np.mgrid[0:PH, 0:W].astype(np.float32)
VIG = np.clip(0.35 + 0.8 * np.exp(-(((_xx - 540) / 640) ** 2 + ((_yy - 470) / 560) ** 2)), 0, 1)[..., None]


def grade(im, warm, dim):
    a = np.asarray(im.convert("RGB"), np.float32)
    small = Image.fromarray(np.clip((a - 160) * 2.0, 0, 255).astype(np.uint8)).resize((W // 4, PH // 4), Image.BILINEAR)
    a = a + np.asarray(small.filter(ImageFilter.GaussianBlur(6)).resize((W, PH), Image.BILINEAR), np.float32) * 0.45
    a *= VIG
    a = a * (1 - dim)
    return a


def frame_story(s):
    nm, t0, age, quote, _ = scene_at(s)
    endk = smooth(clamp((s - END) / 0.6))
    top = grade(panel("top", s), False, 0.65 * endk)
    bot = grade(panel("bot", s), True, 0.25 * endk)
    a = np.zeros((H, W, 3), np.float32)
    a[TOP_Y:TOP_Y + PH] = top
    a[BOT_Y:BOT_Y + PH] = bot
    a += np.random.default_rng(int(s * 30) % 7).normal(0, 3.2, (H, W))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    # the strip: the age + the son's words
    d.rectangle((0, PH, W, PH + 60), fill=(8, 8, 10, 255))
    d.line((0, PH, W, PH), fill=(255, 214, 120, 120), width=2)
    d.line((0, PH + 59, W, PH + 59), fill=(255, 214, 120, 120), width=2)
    u = s - t0
    if s < END:
        if nm == "six" and u < 1.6:
            PW.spaced(d, W / 2, PH + 12, "SAME SON. SAME MISTAKES.", font("InterDisplay-Bold.otf", 34), (255, 255, 255, 255), 4)
        else:
            lab = f"{age}   {quote}" if quote else age
            PW.spaced(d, W / 2, PH + 12, lab, font("InterDisplay-Bold.otf", 34), (255, 214, 120, int(255 * smooth(prog(u, 0, 0.2)))), 3)
    # the ending
    if s >= END:
        v = s - END
        text(im, W / 2, 820, "BE THE DAD", 110, a=smooth(prog(v, 0.2, 0.5)))
        text(im, W / 2, 960, "YOU NEEDED.", 110, col=GOLD, a=smooth(prog(v, 0.6, 0.9)))
    # whip-pan on every new age
    for c in CUTS:
        if abs(s - c) < 0.1:
            im = whip(im, 1 - abs(s - c) / 0.1)
    return np.asarray(im.convert("RGB"))


# ------------------------------------------------------------------ render + audio
VDUR = DUR / SPEED
NF = int(round(VDUR * FPS))
MUSIC, MUSIC_AT = "Touching Moments Four - Melody.mp3", 0.0


def render(i):
    return frame_story(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, MUSIC_AT, VDUR), 0.0, 0.9, fin=0.3, fout=1.0)
    # glass
    at = 0.45 / SPEED
    mix_in(out, noise(0.8, 21, lo=1500, hi=12000)[:int(0.8 * SR)] * env(int(0.8 * SR), 0.001, 0.5), at, 0.5, 0.0)
    for k in range(8):
        mix_in(out, tone(2600 + 400 * k, 0.25, (1, 2.1), a=0.001, d=0.2), at + 0.04 + k * 0.05, 0.05, 0.0)
    # the yells: a low thump; the warm moments: a soft chime
    for b0, b1, txt, who in BUBBLES["top"]:
        mix_in(out, tone(55, 0.5, (1, 0.5), a=0.002, d=0.4), b0 / SPEED, 0.55, 0.0)
    for b0, b1, txt, who in BUBBLES["bot"]:
        for j, f0 in enumerate((880, 1320, 1760)):
            mix_in(out, tone(f0, 0.9, (1,), a=0.01, d=0.8), b0 / SPEED + j * 0.08, 0.06, 0.0)
    for b in BRICKS:                               # every brick row lands
        mix_in(out, tone(90, 0.2, (1, 2.3), a=0.001, d=0.15), (b + 0.3) / SPEED, 0.3, 0.0)
        mix_in(out, noise(0.15, int(b * 10), lo=200, hi=3000)[:int(0.15 * SR)] * env(int(0.15 * SR), 0.001, 0.1), (b + 0.3) / SPEED, 0.15, 0.0)
    for c in CUTS:                                 # whoosh into each age
        w_ = noise(0.3, 7, lo=400, hi=5000)[:int(0.3 * SR)] * np.linspace(0, 1, int(0.3 * SR)) ** 2
        mix_in(out, w_, c / SPEED - 0.25, 0.18, 0.0)
    for k in range(3):                             # the F slap, the B+ chime
        pass
    mix_in(out, noise(0.12, 5, lo=300, hi=5000)[:int(0.12 * SR)] * env(int(0.12 * SR), 0.001, 0.08), (8.0 + 1.8) / SPEED, 0.3, 0.0)
    for j, f0 in enumerate((1047, 1319, 1568, 2093)):
        mix_in(out, tone(f0, 0.8, (1,), a=0.005, d=0.7), (8.0 + 5.0) / SPEED + j * 0.07, 0.08, 0.0)
    tt = np.arange(n) / SR
    out *= np.clip((VDUR - tt) / 1.0, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "dad2"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 3.2, 5.5, 10.0, 13.6, 17.6, 20.0, 25.4, 28.0, 31.5]
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * math.ceil(len(ts) / cols)))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame_story(t)).resize((270, 480), Image.LANCZOS), ((j % cols) * 270, (j // cols) * 480))
        p = os.path.join(here, "dad2", "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "23",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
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
