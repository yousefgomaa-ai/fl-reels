#!/usr/bin/env python3
"""YOU'RE CLOSER THAN YOU THINK - 5 truths, portrait 1080x1920, ~50 s. Our own design for the owner's reference idea.

1  WHEN YOU ARE ABOUT TO GIVE UP / THINK ABOUT HOW FAR YOU HAVE COME - a tired climber stops near the top of a
   moonlit low-poly mountain; the camera cranes out: a glowing trail all the way up from the valley; the summit is close.
2  DISCIPLINE IS: DOING IT MOTIVATED / DOING IT UNMOTIVATED - split: the same morning (stretch, jumping jacks, squats,
   shower, study) in sunshine at full speed vs. on a grey rainy dawn, slow and tired - but done.
3  WHAT PEOPLE DON'T SEE / WHAT PEOPLE SEE - a dancer alone on a dark stage under one bulb: falls, gets up (FALLS 1->99);
   the lights blaze, the curtain opens, the theatre cheers, he bows.
4  THIS IS NOT FAILURE / THIS IS - split, night stadium: shot after shot over the bar vs. a guy next to the balls who
   never kicks (ATTEMPTS 0).
5  EXPECTATION / REALITY - split: walk up, lift the trophy vs. a wall that rises, a pull-up, a leap, a ladder - and
   the same trophy at the top. YOU'RE CLOSER / THAN YOU THINK.

Motion (all CMU): slope walk 74_18, sad 79_71, stretch + yawn 141_13, jumping jacks + squats 14_06, washing 79_90,
typing 79_85, dance 93_03, trip 104_13 + 90_16, get up 140_01, bow 141_26, kick 10_01, waiting 141_20, shrug 141_21,
walk 07_01, joy 79_69, scared 79_73, hang + pull-up 01_12, running leap 49_04, ladder 14_33.

    python3 stick/closer.py --stills [t ...]   -> stick/closer/stills.png
    python3 stick/closer.py stick/closer.mp4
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
import plank as PK  # noqa
import biz as BZ  # noqa
import janitor as JN  # noqa
import tryagain2 as TA  # noqa
from biz import figure3, box, sky, P3, walk3, run3, loop3, blendp  # noqa
from janitor import clip_poly, seg3, poly3  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text, SERIF_B  # noqa
from orbit3d import blend3, shift3, to_floor, PCam  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "closer"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
FPS, SR = 30, 44100
HW, HH = W, H // 2                      # a half panel
WHITE3 = (236, 238, 244)

SLOPE_W, SAD, STRETCH, JACKS, WASH, TYPE = "074/74_18", "079/79_71", "141/141_13", "014/14_06", "079/79_90", "079/79_85"
DANCE, TRIP, DIVE, GETUP, BOW, KICK = "093/93_03", "104/104_13", "090/90_16", "140/140_01", "141/141_26", "010/10_01"
WAIT, SHRUG, WALK, JOY, IDLE, HANG = "141/141_20", "141/141_21", "007/07_01", "079/79_69", "079/79_73", "001/01_12"
JUMP, LADDER = "049/49_04", "014/14_33"

# ---------------------------------------------------------------- panels: each half is its own canvas + camera
_DIMMODS = (PK, BZ, JN)


def set_dims(w, h):
    """plank/biz/janitor helpers size their glow layers from module W/H - point them at the current panel"""
    for m in _DIMMODS:
        m.W, m.H = w, h


_VIG = {}


def grade(im, s, warm=0.0, cool=0.0, bloom=0.4):
    w, h = im.size
    if (w, h) not in _VIG:
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        _VIG[(w, h)] = (1 - 0.32 * np.clip(r - 0.35, 0, 1) ** 1.6)[..., None]
    a = np.asarray(im.convert("RGB"), np.float32) * _VIG[(w, h)]
    a = a + np.array([12, 4, -10]) * warm + np.array([-10, 0, 14]) * cool
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), bloom, thr=180).astype(np.float32)
    rng = np.random.default_rng(int(s * 30) % 997 + w)
    a += rng.normal(0, 4, (h // 2, w // 2, 1)).repeat(2, 0).repeat(2, 1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


def panel(w, h, s, fn, **g):
    set_dims(w, h)
    st = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 255))
    extra = fn(st, w, h)
    im = grade(st.resize((w, h), Image.LANCZOS), s, **g)
    set_dims(W, H)
    return im, extra


def faded(im, a, fn):
    if a <= 0.01:
        return
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(g))
    if a < 0.99:
        g.putalpha(g.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(g)


def overlay(im, rgba):
    im.alpha_composite(Image.new("RGBA", im.size, rgba))


def glow(st, cam, p3, r, col, a, blur=30):
    """a soft light pool / glow around a 3D point, on the panel's own size"""
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    c = cam.pt(p3)
    rr_ = r * cam.scale_at(p3) * K / 4
    ImageDraw.Draw(g).ellipse((c[0] * K / 4 - rr_, c[1] * K / 4 - rr_ * 0.6, c[0] * K / 4 + rr_, c[1] * K / 4 + rr_ * 0.6), fill=col + (int(255 * a),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur * K / 4)).resize(st.size, Image.BILINEAR))


def floor_pool(st, cam, x, z, r, col, a, y=0.0, blur=24):
    """a light pool lying on the floor (a projected circle, blurred)"""
    g = Image.new("RGBA", (st.size[0] // 4, st.size[1] // 4), (0, 0, 0, 0))
    pts = []
    for t in np.linspace(0, 2 * math.pi, 40):
        q = (x + r * math.cos(t), y + 0.5, z + r * math.sin(t))
        if cam.depth(q) < 30:
            return
        c = cam.pt(q)
        pts.append((c[0] * K / 4, c[1] * K / 4))
    ImageDraw.Draw(g).polygon(pts, fill=col + (int(255 * a),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur * K / 4)).resize(st.size, Image.BILINEAR))


def label(im, cx, y, txt, a=1.0, size=40, col=(255, 255, 255)):
    """the panel label: spaced caps with a soft shadow and a short gold rule under it"""
    def fn(d):
        f = font(BOLD, size)
        PW.spaced(d, cx + 2, y + 3, txt, f, (0, 0, 0, 170), 6)
        w = PW.spaced(d, cx, y, txt, f, col + (255,), 6)
        d.rectangle((cx - 40, y + size * 1.3, cx + 40, y + size * 1.3 + 4), fill=GOLD + (255,))
        return w
    faded(im, a, fn)


def ttext(im, x, y, txt, size=72, col=(246, 240, 226), a=1.0):
    """money.text, but really faded (and skipped when invisible)"""
    faded(im, clamp(a), lambda d: (PW.spaced(d, x + 3, y + 4, txt, font(SERIF_B, size), (0, 0, 0, 150), 4),
                                   PW.spaced(d, x, y, txt, font(SERIF_B, size), col + (255,), 4)))


def counter(im, x, y, title, val, a=1.0, col=GOLD, pop=0.0):
    def fn(d):
        d.rounded_rectangle((x - 150, y - 12, x + 150, y + 118), 22, fill=(10, 10, 16, 200))
        PW.spaced(d, x, y, title, font(SEMI, 24), (230, 230, 236, 255), 6)
        PW.spaced(d, x, y + 28, val, font(BOLD, int(70 * (1 + 0.3 * pop))), col + (255,), 3)
    faded(im, a, fn)


def snow(st, w, h, s, n=140, a=170, wind=60, seed=3, size=2.2):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x0, y0, sp = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(40, 110)
        r = rng.uniform(0.6, 1.0) * size
        x = (x0 + s * wind + 20 * math.sin(s * 1.3 + y0)) % w
        y = (y0 + s * sp) % h
        ell(d, x, y, r, r, (240, 244, 255, int(a * rng.uniform(0.4, 1))))


def rain(st, w, h, s, n=180, a=90):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 40))
    for _ in range(n):
        x, y = rng.uniform(-80, w), rng.uniform(0, h)
        line(d, [(x, y), (x + 9, y + 42)], (170, 190, 230, a), 2)


# ---------------------------------------------------------------- motion helpers
_RX = {}


def rootx(name, ct, key="hip"):
    kk = (name, round(ct, 3), key)
    if kk not in _RX:
        _RX[kk] = TA.clip(name).pts(ct, x0=0, floor=0, scale=1)[key][0] * S
    return _RX[kk]


def moving(name, ct, ct0, x0, z, hd, y=0.0):
    """a clip that travels: the hip follows the capture's own forward path from ct0"""
    dx = rootx(name, ct) - rootx(name, ct0)
    c, s_ = math.cos(hd), math.sin(hd)
    return shift3(P3(name, ct, x0 + dx * c, z + dx * s_, hd), 0, y, 0)


def hang_anchor(p, hx, hy):
    hand = p["hl"] if p["hl"][1] > p["hr"][1] else p["hr"]
    return shift3(p, hx - hand[0], hy - hand[1], 0)


# ladder (leaning, like the capture) with hands/feet pinned to the rungs
L_A, L_B = 2.1, 5.2
SLOPE, A_OFF = 0.465, 53.3
RUNG = 38.5
LAD_W = 30.0


def _raw_climb(tt, lz0):
    L = L_B - L_A
    n, tau = int(tt // L), tt % L
    rise = P3(LADDER, L_B, 0, 0, math.pi / 2)["hip"][1] - P3(LADDER, L_A, 0, 0, math.pi / 2)["hip"][1]
    p = P3(LADDER, L_A + tau, 0, 0, math.pi / 2)
    if tau < 0.2 and n > 0:
        p = blend3(shift3(P3(LADDER, L_B - 0.2 + tau, 0, 0, math.pi / 2), 0, -rise, 0), p, smooth(tau / 0.2))
    p = shift3(p, 0, n * rise, 0)
    return shift3(p, 0, 0, lz0 - A_OFF + SLOPE * p["hip"][1])


def ik2(root, mid, end, target):
    l1, l2 = np.linalg.norm(mid - root), np.linalg.norm(end - mid)
    v = target - root
    dd = float(np.clip(np.linalg.norm(v), abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3))
    dr = v / (np.linalg.norm(v) + 1e-9)
    pole = (mid - root) - dr * float(np.dot(mid - root, dr))
    pole = pole / (np.linalg.norm(pole) + 1e-9)
    a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    return root + dr * a + pole * h, root + dr * dd


def climb_pose(tt, lz0):
    p = _raw_climb(tt, lz0)
    q = dict(p)
    dt = 0.05
    pa, pb = _raw_climb(max(0.0, tt - dt), lz0), _raw_climb(tt + dt, lz0)
    for end, mid, root, off in (("fl", "kl", "hip", 8.0), ("fr", "kr", "hip", 8.0), ("hl", "el", "neck", 0.0), ("hr", "er", "neck", 0.0)):
        vel = np.linalg.norm(pb[end] - pa[end]) / (2 * dt)
        w_ = smooth(clamp((60.0 - vel) / 30.0))
        ry = round((p[end][1] - off) / RUNG) * RUNG + off
        lx = float(np.clip(p[end][0], -LAD_W + 6, LAD_W - 6))
        tgt = np.array([lx, ry, lz0 + SLOPE * (ry - off) - (6 if off else 4)])
        q[mid], q[end] = ik2(p[root], p[mid], p[end], p[end] + (tgt - p[end]) * w_)
    return q


# ================================================================ 1  THE MOUNTAIN
S1_DUR = 9.2
PEAK, RAD = 3000.0, 5600.0
LIGHT = np.array([-0.55, 0.75, -0.38])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def th0(x, z):
    r = math.hypot(x, z)
    f = max(0.0, 1 - r / RAD)
    return PEAK * f ** 1.35 + (150 * math.sin(x / 420 + 0.7) * math.cos(z / 510) + 70 * math.sin((x - z) / 230)) * min(1.0, f * 3)


def _trail0():
    pts = []
    N = 200
    for i in range(N + 1):
        f = i / N
        r = RAD * 0.97 * (1 - f * 0.9)
        a = -math.pi / 2 + 0.5 * math.sin(f * math.pi * 6.5) * (1 - f * 0.6)
        x, z = r * math.cos(a), r * math.sin(a)
        pts.append(np.array([x, th0(x, z) + 8, z]))
    return pts


_T0 = _trail0()
_E = _T0[-1]
_gx = (th0(_E[0] + 5, _E[2]) - th0(_E[0] - 5, _E[2])) / 10
_gz = (th0(_E[0], _E[2] + 5) - th0(_E[0], _E[2] - 5)) / 10
_g = math.hypot(_gx, _gz)
_ct = min(0.99, 0.252 / _g)
_up = np.array([_gx / _g, _gz / _g])
_pp = np.array([-_up[1], _up[0]])
_dir = _up * _ct + _pp * math.sqrt(1 - _ct * _ct)        # a traverse that climbs at exactly the capture's slope
CL_HD = math.atan2(_dir[1], _dir[0])
TRAV = 700.0
CL = np.array([_E[0] + _dir[0] * TRAV, _E[1] + 0.252 * TRAV, _E[2] + _dir[1] * TRAV])


def th(x, z):
    """the mountain, with his path carved into the face near the top (a shelf at the capture's slope)"""
    h = th0(x, z)
    rx, rz = x - CL[0], z - CL[2]
    along = rx * _dir[0] + rz * _dir[1]
    acr = -rx * _dir[1] + rz * _dir[0]
    if -TRAV - 300 < along < 500 and abs(acr) < 420:
        shelf = CL[1] - 8 + 0.252 * along
        w_ = smooth(clamp((420 - abs(acr)) / 260)) * smooth(clamp((along + TRAV + 300) / 300)) * smooth(clamp((500 - along) / 200))
        h = lerp(h, shelf, w_)
    return h


_GRID = None


def _tri_list(xs, zs, skip=None):
    out = []
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if skip and skip(cx, cz):
                continue
            corners = [np.array([xs[i + di], 0.0, zs[j + dj]]) for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1))]
            for c in corners:
                c[1] = th(c[0], c[2])
            for tri in ((corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])):
                n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                n = n / (np.linalg.norm(n) + 1e-9)
                if n[1] < 0:
                    n = -n
                sh = 0.32 + 0.68 * max(0.0, float(n @ LIGHT))
                rock = n[1] < 0.72
                base = np.array((92, 98, 120)) if rock else np.array((205, 216, 238))
                col = base * sh + np.array((10, 16, 40)) * (1 - sh)
                out.append((tri, tuple(int(v) for v in np.clip(col, 0, 255)), (tri[0] + tri[1] + tri[2]) / 3))
    return out


PATCH = 900.0


def mountain_mesh():
    global _GRID
    if _GRID is None:
        xs = np.linspace(-7200, 7200, 37)
        inpatch = lambda x, z: abs(x - CL[0]) < PATCH - 200 and abs(z - CL[2]) < PATCH - 200   # noqa
        coarse = _tri_list(xs, xs, inpatch)
        fx = np.linspace(CL[0] - PATCH, CL[0] + PATCH, 31)
        fz = np.linspace(CL[2] - PATCH, CL[2] + PATCH, 31)
        _GRID = coarse + _tri_list(fx, fz)
    return _GRID


TRAIL = _T0 + [np.array([_E[0] + _dir[0] * d_, 0, _E[2] + _dir[1] * d_]) for d_ in np.linspace(20, TRAV, 24)]
TRAIL = [np.array([p[0], th(p[0], p[2]) + 8, p[2]]) for p in TRAIL]
LOOP_T0, LOOP_T1, LOOP_DX, LOOP_RISE = 1.55, 2.35, 159.7, 40.3
CLIMB_RATE = 0.55
T_STOP = 2.7


def climber_pose(u):
    """slow uphill walk (looped slope capture), then he stops and sags"""
    tt = min(u, T_STOP) * CLIMB_RATE
    L = LOOP_T1 - LOOP_T0
    n, tau = int(tt // L), tt % L
    ct = LOOP_T0 + tau
    dist = n * LOOP_DX + rootx(SLOPE_W, ct) - rootx(SLOPE_W, LOOP_T0)
    tt_end = T_STOP * CLIMB_RATE
    n_e, tau_e = int(tt_end // L), tt_end % L
    d_end = n_e * LOOP_DX + rootx(SLOPE_W, LOOP_T0 + tau_e) - rootx(SLOPE_W, LOOP_T0)
    c, s_ = math.cos(CL_HD), math.sin(CL_HD)
    back = dist - d_end
    y_hip0 = P3(SLOPE_W, LOOP_T0, 0, 0, 0.0)["hip"][1]
    p = P3(SLOPE_W, ct, CL[0] + back * c, CL[2] + back * s_, CL_HD)
    y_end = P3(SLOPE_W, LOOP_T0 + tau_e, 0, 0, 0.0)
    p = shift3(p, 0, CL[1] - 8 + (n - n_e) * LOOP_RISE - min(y_end['fl'][1], y_end['fr'][1]), 0)
    if tau < 0.12 and n > 0:
        q = P3(SLOPE_W, LOOP_T1 - 0.12 + tau, 0, 0, CL_HD)
        q = shift3(q, p["hip"][0] - q["hip"][0], p["hip"][1] - q["hip"][1] - (P3(SLOPE_W, ct, 0, 0, 0.0)["hip"][1] - P3(SLOPE_W, LOOP_T1 - 0.12 + tau, 0, 0, 0.0)["hip"][1]) - LOOP_RISE * 0, p["hip"][2] - q["hip"][2])
        p = blend3(q, p, smooth(tau / 0.12))
    if u > T_STOP - 0.2:
        sad = P3(SAD, 1.0 + (u - T_STOP) * 0.5, p["hip"][0], p["hip"][2], CL_HD)
        sad = shift3(sad, 0, p["fl"][1] * 0.5 + p["fr"][1] * 0.5 - min(sad["fl"][1], sad["fr"][1]) + 0, 0)
        p = blendp(p, sad, smooth(clamp((u - T_STOP + 0.2) / 0.5)))
    return p


def s1_draw(st, w, h, u):
    pc = climber_pose(u)
    hip = pc["hip"]
    k = smooth(prog(u, 4.0, 8.6))
    kd = k ** 1.6
    close_t, wide_t = hip + np.array([0, 40, 0]), np.array([0.0, PEAK * 0.5, -800])
    tgt = close_t * (1 - k) + wide_t * k
    yaw = lerp(-CL_HD - 0.55, 0.28, k)
    pit = lerp(-0.04, 0.16, k)
    dist = math.exp(lerp(math.log(720), math.log(13500), kd))
    cam = PCam(tuple(tgt), yaw, pit, dist, 1500, w, h, lerp(0.56, 0.52, k))
    # sky, stars, moon, the far range
    sky(st, (6, 10, 26), (44, 56, 92), stars=True, seed=5)
    d = ImageDraw.Draw(st)
    mx, my = w * 0.74, h * 0.16
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    for r_, al in ((260, 40), (150, 70)):
        gd.ellipse(((mx - r_) * K, (my - r_) * K, (mx + r_) * K, (my + r_) * K), fill=(200, 215, 255, al))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(st)
    ell(d, mx, my, 70, 70, (240, 244, 255, 255))
    ell(d, mx + 18, my - 10, 14, 14, (220, 226, 240, 255))
    ell(d, mx - 22, my + 16, 9, 9, (222, 228, 242, 255))
    for layer, (col, amp, base_y, sp) in enumerate((((30, 38, 66), 140, 0.47, 0.3), ((38, 48, 80), 90, 0.53, 0.6))):
        pts = [(0, h)]
        off = yaw * 400 * sp
        for xx in range(0, w + 41, 40):
            yy = h * base_y + amp * (0.5 * math.sin((xx + off) / 90 + layer) + 0.3 * math.sin((xx + off) / 37) + 0.2 * math.sin((xx + off) / 15))
            yy += (1 - k) * h * 0.25
            pts.append((xx, yy))
        pts.append((w, h))
        poly(d, pts, col + (255,))
    # the mountain, far to near
    tris = mountain_mesh()
    order = sorted(tris, key=lambda t: -cam.depth(t[2]))
    fog = (44, 56, 92)
    for tri, col, cen in order:
        dep = cam.depth(cen)
        if dep < -200:
            continue
        f = clamp((dep - 6000) / 30000) * 0.55
        c = tuple(int(lerp(a, b, f)) for a, b in zip(col, fog))
        poly3(d, cam, [tuple(v) for v in tri], c + (255,))
    # his footprints in the snow behind him
    a_r = 1 - smooth(prog(u, 4.6, 5.6))
    if a_r > 0.01:
        c_, s_ = math.cos(CL_HD), math.sin(CL_HD)
        lat = np.array([-s_, 0, c_])
        fw = np.array([c_, 0.0, s_])
        for j in range(16):
            p0 = CL - fw * (60 + j * 70) + lat * (12 if j % 2 else -12)
            p0 = np.array([p0[0], th(p0[0], p0[2]) + 1, p0[2]])
            if cam.depth(p0) > 60:
                c0 = cam.pt(p0)
                r = 9 * cam.scale_at(p0)
                ell(d, c0[0], c0[1], r * 1.6, r * 0.6, (140, 152, 190, int(220 * a_r)))
    # the trail he climbed - it draws itself back down to the valley
    rev = smooth(prog(u, 4.4, 8.2))
    if rev > 0:
        n = len(TRAIL)
        i0 = int((n - 1) * (1 - rev))
        pts2 = [cam.pt(p) for p in TRAIL[i0:] if cam.depth(p) > 50]
        if len(pts2) > 1:
            gl = Image.new("RGBA", st.size, (0, 0, 0, 0))
            gd = ImageDraw.Draw(gl)
            gd.line([(x * K, y * K) for x, y in pts2], fill=(255, 190, 80, 200), width=int(16 * K))
            st.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10 * K)))
            d = ImageDraw.Draw(st)
            d.line([(x * K, y * K) for x, y in pts2], fill=(255, 236, 170, 255), width=int(4 * K))
    # the summit: a flag and a beacon
    top = np.array([0.0, th(0, 0), 0.0])
    seg3(d, cam, top, top + np.array([0, 160, 0]), (60, 60, 70, 255), 5)
    fl = [top + np.array([0, 160, 0]), top + np.array([110, 135, 0]), top + np.array([0, 110, 0])]
    poly3(d, cam, [tuple(v) for v in fl], (230, 60, 60, 255))
    if int(u * 3) % 2 == 0 and k > 0.45:
        glow(st, cam, tuple(top + np.array([0, 170, 0])), 110, (255, 80, 80), 0.5, 10)
    d = ImageDraw.Draw(st)
    sp, q = figure3(st, cam, pc, CL_HD, WHITE3, None, "tired" if u > 1.0 else "determined", shadow=k < 0.2)
    snow(st, w, h, u, 160 if k < 0.5 else 90, 190, 70, 3, 2.6)
    return {"cam": cam, "sp": sp, "rev": rev}


def s1(s):
    im, ex = panel(W, H, s, lambda st, w, h: s1_draw(st, w, h, s), cool=0.6)
    a1 = smooth(prog(s, 0.5, 0.9)) * (1 - smooth(prog(s, 3.9, 4.3)))
    ttext(im, W / 2, 300, "WHEN YOU ARE", 76, a=a1)
    ttext(im, W / 2, 395, "ABOUT TO GIVE UP", 84, col=GOLD, a=a1)
    a2 = smooth(prog(s, 4.6, 5.0)) * (1 - smooth(prog(s, S1_DUR - 0.3, S1_DUR)))
    ttext(im, W / 2, 300, "THINK ABOUT HOW FAR", 72, a=a2)
    ttext(im, W / 2, 395, "YOU HAVE COME", 84, col=GOLD, a=a2)
    if ex["rev"] > 0:
        m = int(8612 * ex["rev"])
        counter(im, W / 2, 1560, "CLIMBED", f"{m:,} m", smooth(prog(s, 4.4, 4.8)) * (1 - smooth(prog(s, S1_DUR - 0.3, S1_DUR))))
    if s > 7.2:
        cam = ex["cam"]
        tp = cam.pt((0, th(0, 0) + 260, 0))
        faded(im, smooth(prog(s, 7.2, 7.6)) * (1 - smooth(prog(s, S1_DUR - 0.3, S1_DUR))),
              lambda d: PW.spaced(d, tp[0], tp[1] - 40, "236 m LEFT", font(BOLD, 40), (255, 120, 110, 255), 4))
    return im


# ================================================================ 2  DISCIPLINE (split)
S2_DUR = 11.0
ACT_T = 2.2
ACTS = [  # (clip, a, b, station x, z, heading)
    (STRETCH, 0.3, 2.7, -470, -20, -math.pi / 2),
    (JACKS, 0.6, 4.0, 0, -30, -math.pi / 2),
    (JACKS, 9.0, 12.8, 0, -30, -0.35),
    (WASH, 3.0, 8.0, 470, 120, -math.pi / 2),
    (TYPE, 1.5, 7.0, 880, 60, 0.0),
]


def bedroom(st, cam, s, sunny):
    sky(st, (20, 20, 30), (20, 20, 30), stars=False)
    d = ImageDraw.Draw(st)
    wall = (120, 92, 84) if sunny else (52, 58, 80)
    floor = (110, 76, 56) if sunny else (46, 40, 46)
    poly3(d, cam, [(-1500, 0, -900), (1500, 0, -900), (1500, 0, 320), (-1500, 0, 320)], floor + (255,))
    for zz in np.arange(-860, 320, 100):
        seg3(d, cam, np.array([-1500, 0.5, zz]), np.array([1500, 0.5, zz]), tuple(int(v * 0.85) for v in floor) + (255,), 2)
    poly3(d, cam, [(-1500, 0, 320), (1500, 0, 320), (1500, 900, 320), (-1500, 900, 320)], wall + (255,))
    # window
    wx0, wx1, wy0, wy1 = -170, 230, 200, 480
    out = (18, 26, 58) if sunny else (22, 26, 38)
    poly3(d, cam, [(wx0, wy0, 318), (wx1, wy0, 318), (wx1, wy1, 318), (wx0, wy1, 318)], out + (255,))
    rng2 = np.random.default_rng(6)
    for _ in range(9):           # the city at night outside
        bx, bh = rng2.uniform(wx0, wx1 - 40), rng2.uniform(40, 150)
        poly3(d, cam, [(bx, wy0, 317), (bx + 46, wy0, 317), (bx + 46, wy0 + bh, 317), (bx, wy0 + bh, 317)], (12, 16, 30, 255))
        for k in range(3):
            if rng2.uniform() < 0.6:
                c = cam.pt((bx + 12 + 12 * (k % 2), wy0 + 15 + 30 * k, 316))
                r = 3 * cam.scale_at((bx, wy0, 316))
                ell(d, c[0], c[1], r, r, (255, 210, 130, 255))
    if sunny:                    # a clear night: moon + stars
        for _ in range(14):
            c = cam.pt((rng2.uniform(wx0, wx1), rng2.uniform(wy0 + 160, wy1), 316))
            ell(d, c[0], c[1], 1.6, 1.6, (230, 235, 255, 255))
        c = cam.pt((150, 420, 317))
        r = 24 * cam.scale_at((150, 420, 317))
        ell(d, c[0], c[1], r, r, (240, 244, 255, 255))
    else:
        rng = np.random.default_rng(int(s * 30))
        for _ in range(30):
            xx, yy = rng.uniform(wx0, wx1), rng.uniform(wy0, wy1 - 30)
            line(d, [cam.pt((xx, yy + 30, 316)), cam.pt((xx + 5, yy, 316))], (150, 165, 200, 255), 2)
    for xx in (wx0, (wx0 + wx1) / 2, wx1):
        seg3(d, cam, np.array([xx, wy0, 315]), np.array([xx, wy1, 315]), (245, 245, 248, 255), 6)
    for yy in (wy0, (wy0 + wy1) / 2, wy1):
        seg3(d, cam, np.array([wx0, yy, 315]), np.array([wx1, yy, 315]), (245, 245, 248, 255), 6)
    # clock
    c = cam.pt((30, 640, 317))
    r = 50 * cam.scale_at((30, 640, 317))
    ell(d, c[0], c[1], r, r, (250, 250, 250, 255))
    d.ellipse(((c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K), outline=(40, 40, 46, 255), width=int(4 * K))
    hrs = 6 + 1.5 * s / S2_DUR
    for ang, L_, wd in ((hrs / 12 * 2 * math.pi, 0.5, 5), ((hrs % 1) * 2 * math.pi, 0.8, 3)):
        line(d, [c, (c[0] + math.sin(ang) * r * L_, c[1] - math.cos(ang) * r * L_)], (30, 30, 36, 255), wd)
    # bed, mat, shower, desk
    box(d, cam, -760, -330, 0, 55, 40, 300, (110, 80, 60))
    box(d, cam, -760, -330, 55, 95, 40, 300, (200, 196, 210) if sunny else (110, 116, 140))
    box(d, cam, -740, -620, 95, 125, 180, 290, (220, 216, 228) if sunny else (130, 136, 160))
    # bedside lamp
    box(d, cam, -300, -220, 0, 80, 200, 280, (90, 66, 50))
    seg3(d, cam, np.array([-260, 80, 240]), np.array([-260, 170, 240]), (60, 60, 60, 255), 4)
    box(d, cam, -295, -225, 170, 215, 205, 275, (255, 220, 160) if sunny else (80, 76, 70))
    poly3(d, cam, [(-200, 0.6, -110), (200, 0.6, -110), (200, 0.6, 90), (-200, 0.6, 90)], (120, 80, 170, 255))
    seg3(d, cam, np.array([470, 0, 300]), np.array([470, 420, 300]), (190, 190, 200, 255), 6)
    seg3(d, cam, np.array([470, 420, 300]), np.array([470, 420, 220]), (190, 190, 200, 255), 6)
    box(d, cam, 960, 1070, 0, 125, -40, 200, (150, 110, 80))
    box(d, cam, 975, 990, 125, 205, 20, 140, (40, 44, 52))
    c = cam.pt((970, 170, 80))
    glow(st, cam, (960, 170, 80), 140, (170, 210, 255), 0.35 if sunny else 0.5, 18)
    d = ImageDraw.Draw(st)
    if sunny:      # warm lamps on: a cosy night
        glow(st, cam, (-260, 190, 240), 260, (255, 200, 130), 0.45, 26)
        floor_pool(st, cam, -100, 60, 700, (255, 200, 140), 0.28)
        glow(st, cam, (40, 700, 300), 420, (255, 210, 150), 0.18, 40)
    else:          # lights off, the moonless rainy window is the only light
        q = [cam.pt(p) for p in ((wx0, wy1, 310), (wx1, wy1, 310), (wx1 + 300, 0.6, -260), (wx0 + 300, 0.6, -260))]
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).polygon([(x * K, y * K) for x, y in q], fill=(120, 140, 200, 40))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20 * K)))


def shower_front(st, cam, s, on, sunny):
    d = ImageDraw.Draw(st)
    if on:
        rng = np.random.default_rng(int(s * 50))
        for _ in range(40):
            x, z = rng.uniform(400, 540), rng.uniform(60, 280)
            y = rng.uniform(0, 400)
            line(d, [cam.pt((x, y + 40, z)), cam.pt((x, y, z))], (190, 220, 255, 200), 2)
    q = clip_poly([np.array(p, float) for p in ((340, 0, -10), (600, 0, -10), (600, 460, -10), (340, 460, -10))], cam)
    if len(q) >= 3:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).polygon([(x * K, y * K) for x, y in q], fill=(200, 230, 255, 46))
        st.alpha_composite(g)
    d = ImageDraw.Draw(st)
    for xx in (340, 600):
        seg3(d, cam, np.array([xx, 0, -10]), np.array([xx, 460, -10]), (210, 220, 235, 255), 4)
    seg3(d, cam, np.array([340, 460, -10]), np.array([600, 460, -10]), (210, 220, 235, 255), 4)


def s2_draw(st, w, h, s, motivated):
    i = min(len(ACTS) - 1, int(s // ACT_T))
    u = s - i * ACT_T
    clip_, a, b, x, z, hd = ACTS[i]
    rate = 1.3 if motivated else 0.7
    ct = min(b, a + u * rate)
    p = P3(clip_, ct, x, z, hd)
    tx = {0: -380, 1: 0, 2: 0, 3: 470, 4: 820}[i]
    cam = PCam((tx, 150, 40), 0.06 if motivated else -0.06, 0.06, 900, 1500, w, h, 0.53)
    bedroom(st, cam, s, motivated)
    expr = "happy" if motivated else "tired"
    sp, q = figure3(st, cam, p, hd, WHITE3, None, expr)
    if i == 3:
        shower_front(st, cam, s, True, motivated)
    if not motivated:
        overlay(st, (20, 30, 60, 50))
    return {"i": i}


def s2(s):
    top, ex = panel(HW, HH, s, lambda st, w, h: s2_draw(st, w, h, s, True), warm=0.5)
    bot, _ = panel(HW, HH, s, lambda st, w, h: s2_draw(st, w, h, s, False), cool=0.8, bloom=0.2)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(top, (0, 0))
    im.paste(bot, (0, HH))
    a = smooth(prog(s, 0.1, 0.4))
    label(im, W / 2, 110, "DOING IT MOTIVATED", a)
    label(im, W / 2, HH + 72, "DOING IT UNMOTIVATED", a)
    divider(im, "DISCIPLINE IS:", a)
    return im


def divider(im, txt, a):
    def fn(d):
        d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,))
        f = font(BOLD, 40)
        tw = PW.spaced(d, -9999, 0, txt, f, (0, 0, 0, 0), 6)
        d.rounded_rectangle((W / 2 - tw / 2 - 40, HH - 40, W / 2 + tw / 2 + 40, HH + 40), 40, fill=(14, 14, 20, 255), outline=GOLD + (255,), width=4)
        PW.spaced(d, W / 2, HH - 24, txt, f, (255, 255, 255, 255), 6)
    faded(im, a, fn)


# ================================================================ 3  THE STAGE
S3_DUR = 9.6
S3_B = 5.2          # the lights come on


def trip_pose(u, x, z):
    q = P3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), x, z, math.pi)
    if u >= 0.42:
        dv = P3(DIVE, lerp(3.3, 3.95, clamp((u - 0.5) / 0.45)), x, z, 0.0)
        q = blend3(q, dv, smooth(clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


DHD = -math.pi / 2 + 0.25


def dancer(u):
    """practice in the dark: dance, fall, (cut) get up, dance, fall; then the show: dance, bow"""
    if u < 1.0:
        return P3(DANCE, 0.5 + u * 1.2, 0, 0, DHD), "determined"
    if u < 2.4:
        v = u - 1.0
        p = trip_pose(v, -40, 0)
        if v < 0.12:
            p = blendp(P3(DANCE, 1.7, 0, 0, DHD), p, smooth(v / 0.12))
        return p, "shocked" if v < 0.9 else "cry"
    if u < 4.0:
        v = u - 2.4
        g = to_floor(P3(GETUP, lerp(1.7, 4.6, clamp(v / 1.5)), -40, 0, 0.0), 1.0)
        return blendp(trip_pose(1.0, -40, 0), g, smooth(clamp(v / 0.2))), "determined"
    if u < 4.5:
        return blendp(to_floor(P3(GETUP, 4.6, -40, 0, 0.0), 1.0), P3(DANCE, 2.0 + (u - 4.0) * 1.2, 0, 0, DHD), smooth(clamp((u - 4.0) / 0.15))), "determined"
    if u < S3_B:
        v = u - 4.5
        p = trip_pose(v, -40, 0)
        if v < 0.12:
            p = blendp(P3(DANCE, 2.6, 0, 0, DHD), p, smooth(v / 0.12))
        return p, "shocked" if v < 0.6 else "cry"
    v = u - S3_B
    if v < 2.7:
        return P3(DANCE, 0.5 + v * 0.95, 0, 0, DHD), "laugh"
    w_ = v - 2.7
    p = P3(BOW, 1.35 + w_ * 0.85, 0, 0, -math.pi / 2)
    return blendp(P3(DANCE, 0.5 + 2.7 * 0.95, 0, 0, DHD), p, smooth(clamp(w_ / 0.2))), "happy"


def curtain(d, cam, x0, x1, z, lit):
    for k in range(int((x1 - x0) // 50)):
        xa = x0 + k * 50
        col = ((150, 20, 30) if k % 2 else (190, 34, 44)) if lit else ((50, 8, 14) if k % 2 else (66, 12, 20))
        poly3(d, cam, [(xa, 0, z), (xa + 50, 0, z), (xa + 50, 900, z), (xa, 900, z)], col + (255,))


def s3_draw(st, w, h, u):
    p, ex = dancer(u)
    lit = u >= S3_B
    kb = smooth(prog(u, S3_B, S3_B + 1.6))
    cam = PCam((0, lerp(150, 200, kb), lerp(0, -330, kb)), lerp(0.22, 0.05, kb) + 0.03 * math.sin(u * 0.5), lerp(0.04, 0.12, kb),
               lerp(860, 1500, kb), 1500, w, h, lerp(0.55, 0.47, kb))
    sky(st, (6, 6, 10), (12, 10, 16), stars=False)
    d = ImageDraw.Draw(st)
    if lit:      # the backdrop behind the opening curtain
        poly3(d, cam, [(-900, 0, 470), (900, 0, 470), (900, 900, 470), (-900, 900, 470)], (24, 30, 70, 255))
        rng = np.random.default_rng(4)
        for _ in range(60):
            xx, yy = rng.uniform(-850, 850), rng.uniform(250, 880)
            c = cam.pt((xx, yy, 468))
            r = rng.uniform(2, 6) * cam.scale_at((xx, yy, 468))
            ell(d, c[0], c[1], r, r, (255, 230, 160, 255))
    # the stage floor
    fl = (150, 100, 60) if lit else (40, 30, 26)
    poly3(d, cam, [(-1000, 0, -320), (1000, 0, -320), (1000, 0, 480), (-1000, 0, 480)], fl + (255,))
    for xx in np.arange(-1000, 1001, 90):
        seg3(d, cam, np.array([xx, 0.5, -320]), np.array([xx, 0.5, 480]), tuple(int(v * 0.8) for v in fl) + (255,), 2)
    poly3(d, cam, [(-1000, 0, -320), (1000, 0, -320), (1000, -160, -320), (-1000, -160, -320)], ((70, 40, 30) if lit else (20, 14, 12)) + (255,))
    op = smooth(prog(u, S3_B + 0.1, S3_B + 1.0)) if lit else 0.0
    curtain(d, cam, -1000, -1000 + 1000 * (1 - op) + 60, 440, lit)
    curtain(d, cam, 1000 - 1000 * (1 - op) - 60, 1000, 440, lit)
    if not lit:      # one bare bulb
        bx = (0, 560, 60)
        seg3(d, cam, np.array([0, 900, 60]), np.array(bx), (30, 30, 30, 255), 3)
        c = cam.pt(bx)
        r = 14 * cam.scale_at(bx)
        ell(d, c[0], c[1], r, r, (255, 230, 170, 255))
        glow(st, cam, bx, 90, (255, 220, 150), 0.5, 14)
        floor_pool(st, cam, 0, 40, 380, (255, 210, 150), 0.3)
    else:
        for sx in (-700, 700):     # spotlights from the rig, meeting on him
            g = Image.new("RGBA", st.size, (0, 0, 0, 0))
            a_ = cam.pt((sx, 1100, -200))
            l_, r_ = cam.pt((p["hip"][0] - 160, 0, 0)), cam.pt((p["hip"][0] + 160, 0, 0))
            ImageDraw.Draw(g).polygon([(a_[0] * K - 30, a_[1] * K), (a_[0] * K + 30, a_[1] * K), (r_[0] * K, r_[1] * K), (l_[0] * K, l_[1] * K)], fill=(255, 240, 200, 60))
            st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * K)))
        floor_pool(st, cam, p['hip'][0], 0, 420, (255, 236, 190), 0.45)
        d = ImageDraw.Draw(st)
        for xx in np.arange(-900, 901, 150):    # footlights
            c = cam.pt((xx, 4, -300))
            r = 8 * cam.scale_at((xx, 4, -300))
            ell(d, c[0], c[1], r * 1.4, r, (255, 230, 160, 255))
    sp, q = figure3(st, cam, p, DHD, WHITE3, None, ex)
    if lit:          # the audience, waving, in front of the stage
        d = ImageDraw.Draw(st)
        rng = np.random.default_rng(7)
        for row in range(5):
            zz = -520 - row * 170
            yy = -150 - row * 30
            for j in range(16):
                xx = -1050 + j * 140 + (row % 2) * 70 + rng.uniform(-20, 20)
                c = cam.pt((xx, yy + 150, zz))
                z_ = cam.scale_at((xx, yy, zz))
                if cam.depth((xx, yy, zz)) < 60:
                    continue
                ph = rng.uniform(0, 6)
                if rng.uniform() < 0.6:
                    for sgn in (-1, 1):
                        ang = sgn * (0.3 + 0.35 * math.sin(u * 9 + ph))
                        line(d, [(c[0] + sgn * 26 * z_, c[1] + 40 * z_), (c[0] + sgn * 26 * z_ + math.sin(ang) * 90 * z_, c[1] + 40 * z_ - math.cos(ang) * 90 * z_)], (18, 16, 22, 255), 14 * z_)
                ell(d, c[0], c[1] + 100 * z_, 60 * z_, 60 * z_, (16, 14, 20, 255))
                ell(d, c[0], c[1], 32 * z_, 32 * z_, (22, 20, 28, 255))
        rng = np.random.default_rng(int(u * 2))
        for j in range(90):        # confetti
            r0 = np.random.default_rng(j)
            x0, y0, sp_ = r0.uniform(0, w), r0.uniform(-h, 0), r0.uniform(160, 320)
            yy = (y0 + (u - S3_B) * sp_) % (h + 100)
            xx = x0 + 30 * math.sin(u * 3 + j)
            col = [(255, 210, 80), (255, 90, 110), (110, 200, 255), (160, 255, 150)][j % 4]
            ang = u * 6 + j
            dx, dy = math.cos(ang) * 9, math.sin(ang) * 4
            line(d, [(xx - dx, yy - dy), (xx + dx, yy + dy)], col + (255,), 6)
    return {"lit": lit}


S3_FALLS = [(1.6, 1), (2.45, 37), (4.95, 99)]


def s3(s):
    im, ex = panel(W, H, s, lambda st, w, h: s3_draw(st, w, h, s), warm=0.5 if s >= S3_B else 0.0)
    if s < S3_B:
        label(im, W / 2, 200, "WHAT PEOPLE DON'T SEE", smooth(prog(s, 0.1, 0.4)) * (1 - smooth(prog(s, S3_B - 0.2, S3_B))), 46)
        n = 0
        pop = 0.0
        for t, v in S3_FALLS:
            if s >= t:
                n = v
                pop = max(0.0, 1 - (s - t) / 0.2)
        if n:
            counter(im, W / 2, 1600, "FALLS", str(n), 1.0, (255, 110, 100), pop)
    else:
        label(im, W / 2, 200, "WHAT PEOPLE SEE", smooth(prog(s, S3_B + 0.1, S3_B + 0.4)), 46)
        if s < S3_B + 0.25:
            overlay(im, (255, 250, 230, int(220 * (1 - (s - S3_B) / 0.25))))
    return im


# ================================================================ 4  THE PITCH (split)
S4_DUR = 9.4
ATT = 3.1                       # one attempt
GOAL_Z, POST_X, BAR_Y = 1500.0, 585.0, 390.0
SPOT = np.array([0.0, 0.0, 0.0])
K_CT0, K_HIT, K_CT1 = 4.2, 4.99, 5.75
K_X0 = None


def kick_pose(ct):
    return moving(KICK, ct, K_CT0, KX0, KZ0, math.pi / 2)


def _kick_setup():
    """start the run-up so that the kicking foot meets the ball on the spot"""
    p = moving(KICK, K_HIT, K_CT0, 0.0, 0.0, math.pi / 2)
    return SPOT[0] - p["fr"][0], SPOT[2] - p["fr"][2] - 6


KX0, KZ0 = _kick_setup()
TARGETS = [((140, 480, GOAL_Z), (190, 40, GOAL_Z + 700)),        # over the bar
           ((POST_X - 10, 230, GOAL_Z), (760, 0, GOAL_Z - 450)),  # off the post
           ((880, 150, GOAL_Z), (1100, 0, GOAL_Z + 500))]          # wide


def ball_at(u, j):
    """ball position for attempt j at local time u"""
    t_hit = (K_HIT - K_CT0) + 0.35
    if u < t_hit:
        return np.array([SPOT[0], 22.0, SPOT[2]])
    v = u - t_hit
    (tx, ty, tz), (ex, ey, ez) = TARGETS[j]
    T1 = 0.55
    if v < T1:
        f = v / T1
        return np.array([lerp(SPOT[0], tx, f), 22 + lerp(0, ty - 22, f) + 260 * 4 * f * (1 - f) * (1 if j == 0 else 0.4), lerp(SPOT[2], tz, f)])
    f = min(1.0, (v - T1) / 0.9)
    return np.array([lerp(tx, ex, f), max(22.0, lerp(ty, ey, f) + 120 * 4 * f * (1 - f) * (1 if j != 1 else 0.3)), lerp(tz, ez, f)])


def football_ball(st, cam, p3):
    d = ImageDraw.Draw(st)
    sh = cam.pt((p3[0], 0.5, p3[2]))
    zs = cam.scale_at((p3[0], 0, p3[2]))
    ell(d, sh[0], sh[1], 26 * zs, 9 * zs, (0, 0, 0, 90))
    c = cam.pt(tuple(p3))
    r = 22 * cam.scale_at(tuple(p3))
    ell(d, c[0], c[1], r + 1.5, r + 1.5, (30, 30, 36, 255))
    ell(d, c[0], c[1], r, r, (248, 248, 250, 255))
    for a in (0.3, 2.4, 4.4):
        ell(d, c[0] + math.cos(a) * r * 0.5, c[1] + math.sin(a) * r * 0.5, r * 0.28, r * 0.28, (40, 40, 46, 255))


def pitch(st, cam, s):
    sky(st, (4, 6, 16), (16, 22, 40), stars=True, seed=9)
    d = ImageDraw.Draw(st)
    # stands behind the goal, full of tiny lit faces
    poly3(d, cam, [(-3000, 0, GOAL_Z + 900), (3000, 0, GOAL_Z + 900), (3000, 900, GOAL_Z + 1700), (-3000, 900, GOAL_Z + 1700)], (26, 28, 40, 255))
    rng = np.random.default_rng(2)
    for _ in range(420):
        x, f = rng.uniform(-2900, 2900), rng.uniform(0.05, 0.95)
        q = (x, 900 * f, GOAL_Z + 900 + 800 * f)
        c = cam.pt(q)
        r = 7 * cam.scale_at(q)
        ell(d, c[0], c[1], r, r, [(200, 60, 60), (220, 220, 230), (60, 90, 200), (230, 200, 90)][int(x) % 4] + (200,))
    # the pitch: mown stripes + lines
    for k in range(-6, 8):
        z0 = k * 320
        poly3(d, cam, [(-3000, 0, z0), (3000, 0, z0), (3000, 0, z0 + 320), (-3000, 0, z0 + 320)], ((40, 120, 52) if k % 2 else (48, 136, 60)) + (255,))
    W_ = (235, 240, 235, 255)
    for a_, b_ in (((-2600, GOAL_Z), (2600, GOAL_Z)), ((-1300, GOAL_Z), (-1300, GOAL_Z - 1300)), ((1300, GOAL_Z), (1300, GOAL_Z - 1300)),
                   ((-1300, GOAL_Z - 1300), (1300, GOAL_Z - 1300)), ((-500, GOAL_Z), (-500, GOAL_Z - 450)), ((500, GOAL_Z), (500, GOAL_Z - 450)),
                   ((-500, GOAL_Z - 450), (500, GOAL_Z - 450))):
        seg3(d, cam, np.array([a_[0], 0.5, a_[1]]), np.array([b_[0], 0.5, b_[1]]), W_, 4)
    c = cam.pt((0, 0.5, SPOT[2]))
    ell(d, c[0], c[1], 10 * cam.scale_at((0, 0, SPOT[2])), 4 * cam.scale_at((0, 0, SPOT[2])), W_)
    # the goal + net
    for gx in np.linspace(-POST_X, POST_X, 15):
        seg3(d, cam, np.array([gx, BAR_Y, GOAL_Z]), np.array([gx, 0, GOAL_Z + 260]), (200, 205, 210, 150), 1)
    for gy in np.linspace(0, BAR_Y, 8):
        seg3(d, cam, np.array([-POST_X, gy, GOAL_Z + 260 * (1 - gy / BAR_Y)]), np.array([POST_X, gy, GOAL_Z + 260 * (1 - gy / BAR_Y)]), (200, 205, 210, 150), 1)
    for gx in (-POST_X, POST_X):
        seg3(d, cam, np.array([gx, 0, GOAL_Z]), np.array([gx, BAR_Y, GOAL_Z]), (250, 250, 250, 255), 9)
    seg3(d, cam, np.array([-POST_X, BAR_Y, GOAL_Z]), np.array([POST_X, BAR_Y, GOAL_Z]), (250, 250, 250, 255), 9)
    # floodlights
    for fx in (-2600, 2600):
        top = (fx, 1500, GOAL_Z + 1100)
        seg3(d, cam, np.array([fx, 0, GOAL_Z + 1100]), np.array(top), (60, 62, 70, 255), 10)
        glow(st, cam, top, 260, (255, 250, 230), 0.45, 14)
        d = ImageDraw.Draw(st)
        c = cam.pt(top)
        r = 40 * cam.scale_at(top)
        rrect(d, (c[0] - r, c[1] - r * 0.6, c[0] + r, c[1] + r * 0.6), 4, (255, 252, 240, 255))


BALL_ROW = [(-20 + 110 * j, 160 - 30 * (j % 2)) for j in range(6)]


def s4_draw(st, w, h, s, trying):
    cam = PCam((80, 210, 700), 0.16, 0.06, 1750, 1500, w, h, 0.58)
    pitch(st, cam, s)
    if trying:
        j = min(2, int(s // ATT))
        u = s - j * ATT
        ct = K_CT0 + clamp((u - 0.35) / 1.0) * 0 + max(0.0, min(K_CT1, K_CT0 + (u - 0.35))) - K_CT0 + K_CT0 if u > 0.35 else K_CT0
        ct = min(K_CT1, K_CT0 + max(0.0, u - 0.35))
        p = kick_pose(ct)
        ex = "determined"
        if u > 0.35 + (K_CT1 - K_CT0) - 0.1:
            v = u - (0.35 + K_CT1 - K_CT0 - 0.1)
            sad = P3(SAD, 1.0 + v * 0.6, p["hip"][0], p["hip"][2], math.pi / 2 - 0.9)
            p = blendp(p, sad, smooth(clamp(v / 0.35)))
            ex = "angry" if v < 0.8 else "sad"
        sp, q = figure3(st, cam, p, math.pi / 2, WHITE3, None, ex)
        football_ball(st, cam, ball_at(u, j))
    else:
        for bx, bz in BALL_ROW:
            football_ball(st, cam, np.array([bx, 22.0, bz]))
        hd = -math.pi / 2 + 0.6
        p = loop3(WAIT, 0.5, 6.0, s, -150, 150, hd)
        for t0 in (2.6, 6.4):
            if t0 <= s < t0 + 1.4:
                v = s - t0
                p = blendp(p, P3(SHRUG, 0.5 + v * 0.8, -150, 150, hd), smooth(clamp(v / 0.2)) * (1 - smooth(clamp((v - 1.2) / 0.2))))
        sp, q = figure3(st, cam, p, hd, WHITE3, None, "neutral" if int(s) % 3 else "tired")
    return {}


def s4(s):
    top, _ = panel(HW, HH, s, lambda st, w, h: s4_draw(st, w, h, s, True), bloom=0.5)
    bot, _ = panel(HW, HH, s, lambda st, w, h: s4_draw(st, w, h, s, False), bloom=0.5)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(top, (0, 0))
    im.paste(bot, (0, HH))
    a = smooth(prog(s, 0.1, 0.4))
    label(im, W / 2, 110, "THIS IS NOT FAILURE", a)
    label(im, W / 2, HH + 72, "THIS IS", a, 46, (255, 120, 110))
    n = sum(1 for j in range(3) if s > j * ATT + 2.0)
    pop = max([max(0.0, 1 - (s - (j * ATT + 2.0)) / 0.2) for j in range(3) if s > j * ATT + 2.0] + [0.0])
    if n:
        counter(im, W - 190, 740, "MISSED", str(n), 1.0, (255, 120, 110), pop)
    counter(im, W - 190, HH + 740, "SHOTS", "0", a, (200, 200, 210))
    faded(im, a, lambda d: d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,)))
    return im


# ================================================================ 5  EXPECTATION / REALITY (split)
S5_DUR = 12.4
END_T = 10.2                 # the closing line comes in
SAND, SAND_D = (150, 140, 176), (100, 92, 130)
WALL_X, WALL_H = 120.0, 300.0
GAP_X0 = WALL_X + 420.0        # end of the wall block
LAD_X = None


def trophy(st, cam, base, glow_a=0.6):
    """a gold cup standing on `base` (bottom centre)"""
    d = ImageDraw.Draw(st)
    z = cam.scale_at(tuple(base))
    c = cam.pt(tuple(base))
    gl = (255, 200, 80)
    if glow_a > 0:
        glow(st, cam, tuple(base + np.array([0, 55, 0])), 75, (255, 220, 120), glow_a * 0.55, 10)
        d = ImageDraw.Draw(st)
    rrect(d, (c[0] - 22 * z, c[1] - 12 * z, c[0] + 22 * z, c[1]), 3, (150, 110, 40, 255))
    rrect(d, (c[0] - 6 * z, c[1] - 40 * z, c[0] + 6 * z, c[1] - 10 * z), 2, (220, 170, 60, 255))
    d.chord(((c[0] - 32 * z) * K, (c[1] - 100 * z) * K, (c[0] + 32 * z) * K, (c[1] - 30 * z) * K), 0, 180, fill=gl + (255,))
    rrect(d, (c[0] - 32 * z, c[1] - 92 * z, c[0] + 32 * z, c[1] - 64 * z), 2, gl + (255,))
    for sx in (-1, 1):
        d.arc(((c[0] + sx * 32 * z - 12 * z) * K, (c[1] - 90 * z) * K, (c[0] + sx * 32 * z + 12 * z) * K, (c[1] - 62 * z) * K),
              -90 if sx > 0 else 90, 90 if sx > 0 else 270, fill=(220, 170, 60, 255), width=int(5 * z * K) + 1)


def cup(st, cam, p, ped_top, s, t_grab):
    """the cup sits on the pedestal until he takes it; then it is in his higher hand"""
    k = smooth(prog(s, t_grab, t_grab + 0.35)) if p is not None else 0.0
    if k <= 0:
        trophy(st, cam, ped_top, 0.6 + 0.3 * math.sin(s * 4))
        return
    hand = p["hl"] if p["hl"][1] > p["hr"][1] else p["hr"]
    trophy(st, cam, ped_top * (1 - k) + (hand + np.array([0, -8, 0])) * k, 0.8)


def dream_world(st, cam, s):
    sky(st, (6, 10, 30), (52, 40, 90), stars=True, seed=11)
    d = ImageDraw.Draw(st)
    w, h = st.size[0] / K, st.size[1] / K
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    mx, my = w * 0.8, h * 0.2
    gd.ellipse(((mx - 150) * K, (my - 150) * K, (mx + 150) * K, (my + 150) * K), fill=(190, 205, 255, 60))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(st)
    ell(d, mx, my, 46, 46, (240, 244, 255, 255))
    rng = np.random.default_rng(3)
    for _ in range(7):          # soft clouds
        x, y, r = rng.uniform(-2000, 2400), rng.uniform(700, 1400), rng.uniform(80, 180)
        for k in range(4):
            q = (x + k * r * 0.9 + 20 * math.sin(s * 0.3), y + (k % 2) * r * 0.3, 2400)
            c = cam.pt(q)
            rr_ = r * cam.scale_at(q)
            ell(d, c[0], c[1], rr_, rr_ * 0.75, (70, 72, 110, 255))


def block(d, cam, x0, x1, y0, y1, z0=-220, z1=220):
    box(d, cam, x0, x1, y0, y1, z0, z1, SAND)
    seg3(d, cam, np.array([x0, y1, z0]), np.array([x1, y1, z0]), (200, 210, 255, 255), 3)


# --- expectation: a short flat walk, a pedestal, the cup
E_PED = 260.0


E_ARR = 1.8


def exp_pose(u):
    arr = E_ARR
    wx = min(E_PED - 85, E_PED - 85 - (arr - u) * 182)
    if u < arr:
        return walk3(wx, wx, 0, 0.0), "happy", False
    v = u - arr
    p = loop3(JOY, 0.9, 2.5, v, E_PED - 85, 0, -math.pi / 2 + 0.6)
    p = blendp(walk3(wx, wx, 0, 0.0), p, smooth(clamp(v / 0.3)))
    return p, "laugh", True


def s5_exp(st, w, h, s):
    p, ex, done = exp_pose(s)
    cam = PCam((60, 170, 0), -0.08, 0.06, 1100, 1500, w, h, 0.56)
    dream_world(st, cam, s)
    d = ImageDraw.Draw(st)
    block(d, cam, -900, 700, -400, 0)
    box(d, cam, E_PED - 40, E_PED + 40, 0, 120, -40, 40, (200, 200, 220))
    figure3(st, cam, p, 0.0 if not done else -math.pi / 2 + 0.6, WHITE3, None, ex)
    cup(st, cam, p, np.array([E_PED, 120.0, 0.0]), s, E_ARR + 0.25)
    if done:
        rng = np.random.default_rng(int(s * 8))
        d = ImageDraw.Draw(st)
        for _ in range(16):
            q = (E_PED - 150 + rng.uniform(-260, 260), rng.uniform(150, 520), rng.uniform(-80, 80))
            c = cam.pt(q)
            r = rng.uniform(3, 8) * cam.scale_at(q)
            ell(d, c[0], c[1], r, r, (255, 230, 120, 230))


# --- reality: the wall rises; pull-up; a leap over a gap; a ladder; the same cup at the top
R_WALK, R_RISE = 1.0, 0.7
R_HANG0 = R_WALK + R_RISE + 0.35        # he reaches up for the edge
R_HANG1 = R_HANG0 + 1.7                 # pull-up done -> cut
R_KNEEL1 = R_HANG1 + 1.0
R_RUN1 = R_KNEEL1 + 0.35
LJ_C0, LJ_TO, LJ_LA, LJ_END = 0.95, 1.32, 1.82, 2.0
RG = 1.25
R_LEAP_T = (LJ_TO - LJ_C0) / RG + (LJ_LA - LJ_TO) + (LJ_END - LJ_LA) / RG
R_LEAP1 = R_RUN1 + R_LEAP_T
R_LAD0 = R_LEAP1 + 0.25
R_LAD1 = R_LAD0 + 2.3
TOWER_H = 170.0
RV = BZ.RSTRIDE / BZ.RUN_P


def leap_ct(v):
    t1 = (LJ_TO - LJ_C0) / RG
    t2 = LJ_LA - LJ_TO
    if v < t1:
        return LJ_C0 + v * RG
    if v < t1 + t2:
        return LJ_TO + (v - t1)
    return min(LJ_END, LJ_LA + (v - t1 - t2) * RG)


KNEEL_X = WALL_X + 70
RUN_X0 = KNEEL_X
LEAP_X0 = RUN_X0 + RV * (R_RUN1 - R_KNEEL1)
LEAP_LAND = LEAP_X0 + rootx(JUMP, LJ_END) - rootx(JUMP, LJ_C0)
GAP0 = LEAP_X0 + rootx(JUMP, 1.30, "fl") - rootx(JUMP, LJ_C0) + 14
GAP1 = LEAP_X0 + rootx(JUMP, 1.80, "fr") - rootx(JUMP, LJ_C0) - 22
TOWER_X0 = GAP1
TOWER_X1 = GAP1 + 700
LAD_X = LEAP_LAND + 120
LZ_R = -230.0 - SLOPE * TOWER_H * 0 - 40      # ladder plane (front face of the tower is z = -220)


def real_pose(u):
    if u < R_WALK + R_RISE:
        wx = min(WALL_X - 140, WALL_X - 140 - (R_WALK - u) * 182)
        if u < R_WALK:
            return walk3(wx, wx, 0, 0.0), "happy", 0.0
        v = u - R_WALK
        return blendp(walk3(wx, wx, 0, 0.0), loop3(IDLE, 0.3, 2.5, v, WALL_X - 140, 0, 0.0), smooth(clamp(v / 0.25))), "shocked", 0.0
    if u < R_HANG1:
        v = u - R_HANG0
        lx, ly = WALL_X - 6, WALL_H + 4
        hp = hang_anchor(P3(HANG, 22.3 + max(0.0, v) * 0.9, lx, 0, 0.0), lx, ly) if v < 0.7 else \
            hang_anchor(P3(HANG, lerp(4.6, 5.5, clamp((v - 0.7) / 1.0)), lx, 0, 0.0), lx, ly)
        if v < 0.25:
            st_ = loop3(IDLE, 0.3, 2.5, u - R_WALK, WALL_X - 140, 0, 0.0)
            hp = blendp(st_, hp, smooth(clamp((v + 0.35) / 0.6)))
        return hp, "determined", 0.0
    if u < R_KNEEL1:
        v = u - R_HANG1
        return shift3(to_floor(P3(GETUP, lerp(2.95, 4.6, v / 1.0), KNEEL_X, 0, 0.0), 1.0), 0, WALL_H, 0), "determined", 0.0
    if u < R_RUN1:
        xx = RUN_X0 + RV * (u - R_KNEEL1)
        g = shift3(to_floor(P3(GETUP, 4.6, KNEEL_X, 0, 0.0), 1.0), 0, WALL_H, 0)
        return blendp(g, shift3(run3(xx, xx, 0, 0.0), 0, WALL_H, 0), smooth(clamp((u - R_KNEEL1) / 0.2))), "determined", 0.0
    if u < R_LAD0:
        v = u - R_RUN1
        ct = leap_ct(v)
        p = shift3(P3(JUMP, ct, LEAP_X0 + rootx(JUMP, ct) - rootx(JUMP, LJ_C0), 0, 0.0), 0, WALL_H, 0)
        if v < 0.1:
            xx = RUN_X0 + RV * (u - R_KNEEL1)
            p = blendp(shift3(run3(xx, xx, 0, 0.0), 0, WALL_H, 0), p, smooth(v / 0.1))
        return p, "shocked" if 0.3 < v < 0.8 else "determined", 0.0
    if u < R_LAD1:
        v = u - R_LAD0
        p = shift3(climb_pose(0.4 + v * 2.6, LZ_R), LAD_X, WALL_H, 0)
        return p, "determined", 1.0
    v = u - R_LAD1
    top = WALL_H + TOWER_H
    wx = min(LAD_X + 120, LAD_X + 20 + 182 * v)
    if v < 0.55:
        return shift3(walk3(wx, wx, 0, 0.0), 0, top, 0), "determined", 2.0
    j = loop3(JOY, 0.9, 2.5, v - 0.55, LAD_X + 120, 0, -math.pi / 2 + 0.4)
    p = blendp(shift3(walk3(wx, wx, 0, 0.0), 0, top, 0), shift3(j, 0, top, 0), smooth(clamp((v - 0.55) / 0.3)))
    return p, "laugh", 2.0


def s5_real(st, w, h, s):
    p, ex, phase = real_pose(s)
    hip = p["hip"]
    ty = clamp(hip[1] - 120, 0, 600)
    cam = PCam((hip[0] + 140, 170 + ty, 0), -0.12, 0.06, 1250, 1500, w, h, 0.56)
    if R_HANG1 <= s < R_RUN1:            # cut: a closer angle as he gets up on top of the wall
        cam = PCam((KNEEL_X + 60, WALL_H + 110, 0), 0.5, 0.16, 780, 1500, w, h, 0.55)
    elif s >= R_LAD1:                    # cut: up on the tower, the cup
        cam = PCam((LAD_X + 150, WALL_H + TOWER_H + 150, 0), -0.18, 0.08, 850, 1500, w, h, 0.56)
    dream_world(st, cam, s)
    d = ImageDraw.Draw(st)
    block(d, cam, -900, WALL_X, -400, 0)
    rise = smooth(prog(s, R_WALK, R_WALK + R_RISE))
    block(d, cam, WALL_X, GAP0, -400, WALL_H * rise)
    if rise > 0 and rise < 1:
        rng = np.random.default_rng(int(s * 20))
        for _ in range(14):
            q = (WALL_X + rng.uniform(0, GAP0 - WALL_X), rng.uniform(0, 60), -230)
            c = cam.pt(q)
            r = rng.uniform(10, 30) * cam.scale_at(q)
            ell(d, c[0], c[1], r, r, (240, 210, 170, 160))
    block(d, cam, TOWER_X0, TOWER_X1, -400, WALL_H)
    block(d, cam, TOWER_X0 + 80, TOWER_X1, WALL_H, WALL_H + TOWER_H)
    # the ladder up the tower
    for xx in (-LAD_W, LAD_W):
        seg3(d, cam, np.array([LAD_X + xx, WALL_H, LZ_R]), np.array([LAD_X + xx, WALL_H + TOWER_H + 40, LZ_R + SLOPE * (TOWER_H + 40)]), (120, 90, 60, 255), 7)
    for y in np.arange(RUNG, TOWER_H + 20, RUNG):
        seg3(d, cam, np.array([LAD_X - LAD_W, WALL_H + y, LZ_R + SLOPE * y]), np.array([LAD_X + LAD_W, WALL_H + y, LZ_R + SLOPE * y]), (140, 106, 70, 255), 5)
    box(d, cam, LAD_X + 170, LAD_X + 230, WALL_H + TOWER_H, WALL_H + TOWER_H + 120, -30, 30, (200, 200, 220))
    hd = math.pi / 2 if phase == 1.0 else (0.0 if (phase == 2.0 and s < R_LAD1 + 0.7) else (-math.pi / 2 + 0.4 if phase == 2.0 else 0.0))
    figure3(st, cam, p, hd, WHITE3, None, ex, shadow=phase != 1.0 and s < R_HANG0)
    cup(st, cam, p if phase == 2.0 else None, np.array([LAD_X + 200, WALL_H + TOWER_H + 120, 0.0]), s, R_LAD1 + 0.75)
    return {}


def s5(s):
    top, _ = panel(HW, HH, s, lambda st, w, h: s5_exp(st, w, h, s), cool=0.3)
    bot, _ = panel(HW, HH, s, lambda st, w, h: s5_real(st, w, h, s), cool=0.3)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(top, (0, 0))
    im.paste(bot, (0, HH))
    a = smooth(prog(s, 0.1, 0.4)) * (1 - smooth(prog(s, END_T - 0.3, END_T)))
    label(im, W / 2, 110, "EXPECTATION", a, 46)
    label(im, W / 2, HH + 72, "REALITY", a, 46)
    faded(im, 1.0, lambda d: d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,)))
    if s > END_T:
        k = smooth(prog(s, END_T, END_T + 0.4))
        g = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rectangle((0, HH - 190, W, HH + 190), fill=(10, 10, 16, int(215 * k)))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(20)))
        ttext(im, W / 2, HH - 120, "YOU'RE CLOSER", 92, a=k)
        ttext(im, W / 2, HH + 10, "THAN YOU THINK.", 92, col=GOLD, a=smooth(prog(s, END_T + 0.5, END_T + 0.9)))
    if s > S5_DUR - 0.5:
        overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S5_DUR - 0.5, S5_DUR)))))
    return im


# ================================================================ timeline, sound, render
SEGS = [(s1, S1_DUR), (s2, S2_DUR), (s4, S4_DUR), (s5, S5_DUR)]
SPEED = 1.2                      # the whole reel plays 20% faster
SEG_T = []
_t = 0.0
for _f, _d in SEGS:
    SEG_T.append(_t)
    _t += _d
VDUR_S = _t                      # story time
VDUR = VDUR_S / SPEED            # video time
NF = int(round(VDUR * FPS))


def frame(t):
    t = t * SPEED
    for (f, dur), t0 in zip(SEGS, SEG_T):
        if t < t0 + dur or f is s5:
            im = f(t - t0)
            if t - t0 < 0.15 and t0 > 0:          # a quick white flash between truths
                overlay(im, (255, 255, 255, int(200 * (1 - (t - t0) / 0.15))))
            return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


MUSIC = ("Eternal Hope.mp3", 70.0, 0.85)


def audio():
    """effects are placed in story time and mapped to video time (V); the music plays at its normal speed"""
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))
    put(out, track(MUSIC[0], MUSIC[1], VDUR + 1), 0.0, MUSIC[2], fin=0.6, fout=1.5)

    def V(x):
        return x / SPEED

    def burst(at, dur, lo, hi, g, seed):
        dur = dur / SPEED
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), V(at), g, 0.0)

    def tn(f, d_, at, g):
        mix_in(out, tone(f, d_, (1, 0.5, 0.3), a=0.003, d=d_ * 0.8), V(at), g, 0.0)
    L1 = V(S1_DUR)
    w_ = noise(L1, 1, lo=200, hi=1500)[:int(L1 * SR)]
    mix_in(out, w_ * (0.6 + 0.4 * np.sin(np.arange(len(w_)) / SR * 0.9)), 0.0, 0.25, 0.0)          # mountain wind
    t2, t4, t5 = SEG_T[1], SEG_T[2], SEG_T[3]
    for k in range(3):
        mix_in(out, tone(1320, 0.09, (1,), a=0.002, d=0.05), V(t2 + 0.1 + 0.18 * k), 0.25, 0.0)            # the alarm
    for k in range(int(S2_DUR * 2)):
        burst(t2 + k * 0.5, 0.02, 3000, 8000, 0.12, 300 + k)                                               # the clock
    burst(t2 + 3 * ACT_T, ACT_T, 1500, 9000, 0.25, 41)                                                     # shower
    for j in range(3):
        hit = t4 + j * ATT + (K_HIT - K_CT0) + 0.35
        burst(hit, 0.12, 80, 2000, 0.9, 500 + j)
        burst(hit + 0.02, 0.5, 600, 5000, 0.2, 510 + j)
        if j == 1:
            tn(880, 0.6, hit + 0.55, 0.3)                                                                    # the post
    burst(t5 + R_WALK, R_RISE + 0.2, 30, 400, 0.9, 600)                                                    # the wall rises
    burst(t5 + R_HANG0 + 0.3, 0.2, 60, 1200, 0.6, 602)
    burst(t5 + R_LEAP1 - 0.2, 0.3, 50, 1500, 0.7, 601)
    for f_, dt in ((523, 0.0), (659, 0.1), (784, 0.2), (1046, 0.3)):
        tn(f_, 1.8, t5 + E_ARR + 0.25 + dt, 0.15)                                                             # expectation: the cup
        tn(f_, 1.8, t5 + R_LAD1 + 0.75 + dt, 0.22)                                                            # reality: the cup
    for t0 in SEG_T[1:]:
        w2 = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w2, V(t0) - 0.2, 0.15, 0.0)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(x * VDUR / 20, 1) for x in range(21)]
        cols = 7
        cw, ch = 270, 480
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s, segments start at", [round(x / SPEED, 1) for x in SEG_T])
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[0][:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
