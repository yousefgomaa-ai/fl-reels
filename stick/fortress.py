#!/usr/bin/env python3
"""THE FORTRESS OF DISCIPLINE - portrait 1080x1920, ~30 s. The owner's reference idea, our own design: every figure white
(the hero with a red scarf), a speedster hero (afterimages, shock rings, speed streaks), a 3D camera.

A  MARCH     a horde of white stickmen (FEAR, DOUBT, EXCUSES ...) marches across a dark plain; one runner, DISCIPLINE, with a
             shield and a red scarf, runs ahead - then dashes at superhuman speed and skids to a stop.
B  THE WALL  he kneels and slams the ground: bricks burst up out of it, layer after layer; he leaps on top and the wall surges
             up under him while the horde piles against its foot (ANXIETY, APATHY, LAZINESS ...).
C  FORTRESS  the wall becomes a keep with two towers, crenellations and torches; the moon rises.
D  CANNON    a cannon rises on the keep; he points, fires; slow motion, the whole horde is blown away.
E  DAWN      sunrise, a second volley, the camera climbs to an aerial view of the fortress, fade.

Motion (all CMU): run 09_01, squat 13_29, jump 16_05, idle 79_73, point 18_11.

    python3 stick/fortress.py --stills [t ...]   -> stick/fortress/stills.png
    python3 stick/fortress.py stick/fortress.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import needwin as N  # noqa
import closer as C  # noqa
import porchlight as PL  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
import plank as PK  # noqa
from janitor import seg3, poly3  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from orbit3d import to_floor, shift3, blend3  # noqa
from biz import box  # noqa
from porchlight import P3s, loop_s, gblob, cam_at, RUN, RUN_A, RUN_P, RSTRIDE  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "fortress"
FPS = 30
SR = 44100
BOLD = N.BOLD
SPEED = 1.15

SQUAT, POINT, JUMPC, IDLE = "013/13_29", "018/18_11", "016/16_05", "079/79_73"
WHITE = (236, 238, 246)
CROWD = (188, 194, 212)
HERO_O = dict(body=(250, 250, 255))
SCARF = (226, 38, 52)

# ------------------------------------------------------------------ timeline (scene time, before SPEED)
T_JOG, T_DASH_END = 3.0, 5.2
T_BUILD = 6.0
T_JUMP = 8.0
T_SURGE0, T_SURGE1 = 8.4, 12.0
T_FORT0, T_FORT1 = 12.0, 17.0
T_CANNON = 20.0
T_FIRE = 23.2
T_FIRE2 = 28.2
T_AERIAL0 = 29.2
T_END = 34.2
VDUR = T_END
NF = int(round(VDUR / SPEED * FPS))

XW = 3600.0                      # the wall plane (the horde comes from -x)
Z0, Z1 = -820.0, 1020.0          # the wall's extent
HK = 690.0                       # keep height (the crowd is ~260 tall: the fortress towers over it)
HW = 480.0                       # curtain wall height
XB = XW + 1000.0                 # the back wall of the courtyard
BLAST = np.array([XW - 520.0, 30.0, 140.0])
BLAST2 = np.array([XW - 860.0, 30.0, 380.0])

# ================================================================ the white crowd (instanced, vectorised)
JN = ["head", "neck", "hip", "el", "hl", "er", "hr", "kl", "fl", "kr", "fr"]
BONES = [(1, 2, 15), (1, 3, 8), (3, 4, 7), (1, 5, 8), (5, 6, 7), (2, 7, 10), (7, 8, 8), (2, 9, 10), (9, 10, 8)]
NP = 28


def _poses():
    out = []
    for i in range(NP):
        p = P3s(RUN, RUN_A + RUN_P * i / NP, 0, 0, 0.0, 1.0)
        out.append(np.array([p[j] for j in JN], float))
    return np.array(out)


POSES = _poses()
RS = np.random.default_rng(7)
COLS, ROWS = 21, 22
NH = COLS * ROWS
_i = np.arange(NH)
_row, _col = _i // COLS, _i % COLS
_jx = RS.uniform(-8, 8, NH)
H_X0 = -400.0 - _row * 100.0 + _jx
H_Z = Z0 + 70 + _col * (Z1 - Z0 - 140) / (COLS - 1) + RS.uniform(-8, 8, NH) + (_row % 2) * 24
H_V = 360.0 + RS.uniform(-3, 3, NH)
H_PH = RS.uniform(0, 1, NH)
H_SC = RS.uniform(0.94, 1.04, NH)
H_STOP = XW - 300.0 - _row * 100.0 + _jx
H_SWAY = RS.uniform(0, 6.28, NH)
H_HD = RS.normal(0, 0.08, NH)

LABELS_A = ["SELF-DOUBT", "DOUBT", "WEAKNESS", "FEAR", "EXCUSES", "DOUBT", "FEAR", "SELF-SABOTAGE", "WEAKNESS", "EXCUSES"]
LABELS_B = ["ANXIETY", "APATHY", "LAZINESS", "NEGATIVITY", "DISTRACTION", "ENVY", "INSECURITY", "PROCRASTINATION", "DOUBT", "GIVING UP", "FEAR", "EXCUSES"]


def horde_pos(u):
    """x, z of every horde figure at scene time u (blocked by the wall, then blown away)"""
    x = np.minimum(H_X0 + H_V * u, H_STOP)
    z = H_Z + 5 * np.sin(u * 2.2 + H_SWAY)
    return x, z


def _blast_hits():
    out = []
    taken = np.zeros(NH, bool)
    for T0, B, R in ((T_FIRE, BLAST, 700.0), (T_FIRE2, BLAST2, 760.0)):
        x0 = np.minimum(H_X0 + H_V * T0, H_STOP)
        z0 = H_Z + 5 * np.sin(T0 * 2.2 + H_SWAY)
        d = np.hypot(x0 - B[0], z0 - B[2])
        hit = (d < R) & ~taken
        out.append((T0, B, R, hit, x0, z0, d))
        taken |= hit
    return out


HITS = _blast_hits()


def crowd_state(u, tau_list):
    x, z = horde_pos(u)
    y = np.zeros(NH)
    rot = np.zeros(NH)
    dead = np.zeros(NH, bool)
    for (T0, B, R, hit, x0, z0, d), tau in zip(HITS, tau_list):
        if tau <= 0:
            continue
        k = np.where(hit, 1 - d / R, 0)
        dx = np.where(hit, (x0 - B[0]) / np.maximum(d, 1), 0)
        dz = np.where(hit, (z0 - B[2]) / np.maximum(d, 1), 0)
        vx, vz = dx * (260 + 640 * k) + 120, dz * (260 + 640 * k)
        vy = 520 + 880 * k
        g = 1250.0
        tl = 2 * vy / g
        tt = np.minimum(tau, tl)
        xs = x0 + vx * tt
        zs = z0 + vz * tt
        ys = np.maximum(0, vy * tt - 0.5 * g * tt * tt)
        sgn = np.where(H_SWAY > 3.1, 1, -1)
        spin = (4 + 6 * H_PH) * tt * sgn
        land = tau >= tl
        r_ = np.where(land, np.pi / 2 * sgn, spin)
        # after landing the body slides a little further and lies still
        x = np.where(hit, xs, x)
        z = np.where(hit, zs, z)
        y = np.where(hit, ys, y)
        rot = np.where(hit, r_, rot)
        dead |= hit
    return x, y, z, rot, dead


def project(cam, pts):
    d = pts - cam.C
    zc = np.maximum(1.0, d @ cam.fw)
    sx = cam.W / 2 - cam.f * (d @ cam.r) / zc
    sy = cam.H * cam.cy - cam.f * (d @ cam.u) / zc
    return sx, sy, zc


def draw_crowd(st, cam, u, tau_list, fog_col, label_t=None, labels=LABELS_A, vis=None):
    d = ImageDraw.Draw(st)
    x, y, z, rot, dead = crowd_state(u, tau_list)
    if vis is not None:
        keep = vis
    else:
        keep = np.ones(NH, bool)
    ph = (H_PH + u * H_V / (RSTRIDE * H_SC)) % 1.0
    idx = (ph * NP).astype(int) % NP
    pts = POSES[idx] * H_SC[:, None, None]
    # rotate about the hip in the x-y plane (a thrown body tumbling)
    hip = pts[:, 2:3, :]
    rel = pts - hip
    ct, stt = np.cos(rot)[:, None], np.sin(rot)[:, None]
    rx = rel[..., 0] * ct - rel[..., 1] * stt
    ry = rel[..., 0] * stt + rel[..., 1] * ct
    pts = np.stack([rx, ry, rel[..., 2]], -1) + hip
    ch, sh = np.cos(H_HD)[:, None], np.sin(H_HD)[:, None]
    X = pts[..., 0] * ch - pts[..., 2] * sh + x[:, None]
    Z = pts[..., 0] * sh + pts[..., 2] * ch + z[:, None]
    Y = pts[..., 1] + y[:, None]
    P3 = np.stack([X, Y, Z], -1)
    sx, sy, zc = project(cam, P3.reshape(-1, 3))
    sx, sy, zc = sx.reshape(NH, -1), sy.reshape(NH, -1), zc.reshape(NH, -1)
    depth = zc[:, 2]
    order = np.argsort(-depth)
    fr = np.clip((depth - 1100) / 3600, 0, 0.82)
    out = (24, 26, 38)
    gp = np.stack([x, np.zeros(NH), z], -1)
    gx, gy, gz = project(cam, gp)
    for i in order:
        if not keep[i] or depth[i] < 120 or depth[i] > 7000:
            continue
        cx = sx[i, 2]
        if cx < -260 or cx > W + 260:
            continue
        sc = cam.f / depth[i]
        if y[i] < 4:
            sr = 26 * S * sc
            ell(d, gx[i], gy[i], sr, sr * 0.34, (10, 12, 22, 70))
        base = tuple(int(CROWD[c] * (1 - fr[i]) + fog_col[c] * fr[i]) for c in range(3))
        oc = tuple(int(out[c] * (1 - fr[i]) + fog_col[c] * fr[i]) for c in range(3))
        for a, b, r in BONES:
            w = max(1.5, r * S * 0.74 * sc * H_SC[i])
            seg = [(sx[i, a], sy[i, a]), (sx[i, b], sy[i, b])]
            line(d, seg, oc + (255,), w + 2.2)
            line(d, seg, base + (255,), w)
        hr = max(2.2, 30 * S * 0.7 * sc * H_SC[i])
        ell(d, sx[i, 0], sy[i, 0], hr + 1.3, hr + 1.3, oc + (255,))
        ell(d, sx[i, 0], sy[i, 0], hr, hr, base + (255,))
    # a few of them carry a name over their head
    if label_t is not None:
        f_cache = {}
        slot = int(label_t / 1.9)
        fa = smooth(prog(label_t % 1.9, 0, 0.3)) * (1 - smooth(prog(label_t % 1.9, 1.5, 1.9)))
        cand = [i for i in range(0, NH, 29) if not dead[i]]
        for n_, i in enumerate(cand):
            if depth[i] < 250 or depth[i] > 2600:
                continue
            cx, cy = sx[i, 0], sy[i, 0]
            if not (60 < cx < W - 60 and 200 < cy < H - 200):
                continue
            sc = cam.f / depth[i]
            size = int(clamp(24 * sc * 0.9, 14, 40))
            txt = labels[(n_ * 3 + slot) % len(labels)]
            f = f_cache.setdefault(size, font(BOLD, int(size * K)))
            tw = f.getlength(txt)
            ty = cy - (62 * sc * 1.0) - size
            ImageDraw.Draw(st).text((cx * K - tw / 2, ty * K), txt, font=f, fill=(244, 246, 255, int(235 * fa * (1 - fr[i]))))
    return x, y, z, dead


# ================================================================ the hero (speedster)
def hero_x(u):
    """where the hero's hip is on the ground plane"""
    if u < T_JOG:
        return 300.0 + 420.0 * u
    if u < T_DASH_END:
        return 300.0 + 420.0 * T_JOG + 1000.0 * (u - T_JOG)
    x1 = 300.0 + 420.0 * T_JOG + 1000.0 * (T_DASH_END - T_JOG)
    v = 1000.0
    dt = u - T_DASH_END
    return x1 + v * (1 - math.exp(-dt * 7)) / 7.0                      # the skid


X_STOP = hero_x(T_DASH_END + 3)
HZ = 80.0


def wall_top(u):
    """top of the curtain wall: every slam lifts one layer (it eases up), then the surge"""
    if u < T_BUILD + 0.35:
        return 0.0
    t = u - T_BUILD - 0.35
    n = int(t / 0.55)
    f = smooth(prog(t - n * 0.55, 0.0, 0.3))
    base = min(n + f, 3.0) * 38.0
    if u < T_SURGE0:
        return base
    return lerp(base, HW, smooth(prog(u, T_SURGE0, T_SURGE1)))


def keep_top(u):
    return lerp(wall_top(u), HK, smooth(prog(u, T_SURGE0 + 0.4, T_SURGE1 + 0.8))) if u > T_SURGE0 else wall_top(u)


def hero_pose(u):
    """-> pose dict (world), heading, expression"""
    xh = hero_x(u)
    if u < T_DASH_END:
        d = xh
        ph = (d / (RSTRIDE * 1.08)) % 1.0
        p = P3s(RUN, RUN_A + ph * RUN_P, xh, HZ, 0.0, 1.08)
        return p, 0.0
    if u < T_BUILD:
        # the skid: a deep crouch carrying him on
        k = smooth(prog(u, T_DASH_END, T_BUILD))
        run = P3s(RUN, RUN_A + 0.2 * RUN_P, xh, HZ, 0.0, 1.08)
        sq = P3s(SQUAT, 32.6, xh, HZ, 0.0, 1.08)
        return N.blendp_(run, sq, k), 0.0
    if u < T_JUMP:
        # kneeling slams: the squat loop sped up, one slam per cycle
        tt = (u - T_BUILD) * 1.9
        p = loop_s(SQUAT, 31.9, 34.4, tt, X_STOP, HZ, 0.0, 1.08)
        return p, 0.0
    # leaps on top of the wall and stays there
    k = prog(u, T_JUMP, T_JUMP + 0.95)
    top = keep_top(u)
    if k < 1:
        p = P3s(JUMPC, lerp(0.95, 1.85, k), lerp(X_STOP, XW - 5, smooth(k)), HZ, 0.0, 1.08)
        p = shift3(p, 0, top * smooth(prog(u, T_JUMP + 0.35, T_JUMP + 0.95)), 0)
        return p, 0.0
    if u < T_FORT0 + 3.8:                      # he keeps slamming on the roof: every slam raises the next part of the fortress
        tt = (u - (T_JUMP + 0.95)) * 1.9
        p = loop_s(SQUAT, 31.9, 34.4, tt, XW - 5, HZ, math.pi, 1.08)
        return shift3(p, 0, top, 0), math.pi
    pt = prog(u, T_CANNON + 1.0, T_FIRE - 0.5)
    if u >= T_CANNON + 1.0:
        p = P3s(POINT, lerp(2.2, 3.4, 0.5 + 0.5 * math.sin(u * 2)), XW - 5, HZ, math.pi, 1.08)
        return shift3(p, 0, top, 0), math.pi
    p = loop_s(IDLE, 0.3, 2.5, u, XW - 5, HZ, math.pi * (1 - smooth(prog(u, T_JUMP + 1.0, T_JUMP + 1.6))), 1.08)
    return shift3(p, 0, top, 0), math.pi


def scarf(st, cam, q, u, wind=-1.0, col=SCARF):
    d = ImageDraw.Draw(st)
    n0 = q["neck"] + np.array([0.0, 3.0, 0.0])
    pts = []
    L = 9
    for i in range(1, L + 1):
        pts.append(n0 + np.array([wind * 15.0 * i, 4.8 * i * math.sin(u * 12 - i * 0.7) * 0.9 + 2.0 * i, 0.0]))
    z = cam.scale_at(n0)
    P = [cam.pt(n0)] + [cam.pt(p) for p in pts]
    line(d, P, (90, 10, 22, 255), 10.5 * z + 2)
    line(d, P, col + (255,), 8.0 * z)
    line(d, [(a[0], a[1] - 2.0 * z) for a in P[:6]], (255, 130, 140, 220), 2.2 * z)


def shield(st, cam, q, u):
    d = ImageDraw.Draw(st)
    h = q["hl"] + np.array([0, 4, 22.0])
    c = cam.pt(h)
    z = cam.scale_at(h)
    r = 40 * z
    ell(d, c[0], c[1], r + 3 * z, r + 3 * z, (28, 30, 44, 255))
    ell(d, c[0], c[1], r, r, (214, 218, 232, 255))
    ell(d, c[0], c[1], r * 0.8, r * 0.8, (240, 242, 250, 255))
    ell(d, c[0], c[1], r * 0.28, r * 0.28, (150, 154, 172, 255))
    line(d, [(c[0] - r * 0.8, c[1]), (c[0] + r * 0.8, c[1])], (200, 204, 220, 255), 2 * z)
    line(d, [(c[0], c[1] - r * 0.8), (c[0], c[1] + r * 0.8)], (200, 204, 220, 255), 2 * z)


def blob_shadow(st, cam, x, y, z, rx, rz, a=0.5):
    """a soft contact shadow lying on a surface at height y"""
    d = ImageDraw.Draw(st)
    for k_, al in ((1.0, 0.35), (0.72, 0.45), (0.45, 0.55)):
        pts = [cam.pt((x + math.cos(t) * rx * k_, y + 1.0, z + math.sin(t) * rz * k_)) for t in np.linspace(0, 2 * math.pi, 28)]
        poly(d, pts, (6, 8, 14, int(255 * a * al)))


def draw_hero(st, cam, u, wind=-1.0, glow=1.0):
    p, hd = hero_pose(u)
    on_top = u >= T_JUMP
    y_sh = keep_top(u) * smooth(prog(u, T_JUMP + 0.35, T_JUMP + 0.95)) if on_top else 0.0
    if on_top:
        fx = (q_x := float(p['fl'][0]) * 0.5 + float(p['fr'][0]) * 0.5)
        blob_shadow(st, cam, fx, y_sh, float(p['hip'][2]), 52, 30, 0.8)
    sp, q = N.figure_c(st, cam, p, hd, HERO_O, "determined", 1.08, floor_y=(1.0 if on_top else None))
    scarf(st, cam, q, u, wind)
    if u < T_BUILD + 1.0:
        shield(st, cam, q, u)
    return sp, q, p, hd


def afterimages(st, cam, u, a=1.0, n=5, dt=0.04):
    """speed echoes: the hero's earlier poses, fading"""
    if a <= 0.02:
        return
    for k in range(n, 0, -1):
        uu = u - dt * k
        if uu < 0:
            continue
        lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
        p, hd = hero_pose(uu)
        N.figure_c(lay, cam, p, hd, dict(body=(190, 215, 255)), "determined", 1.08, shadow=False, floor_y=None, eyes=False)
        al = a * 0.5 * (1 - k / (n + 1)) ** 1.4
        lay.putalpha(lay.split()[3].point(lambda v, al=al: int(v * al)))
        st.alpha_composite(lay)


def streaks(st, cam, u, a):
    if a <= 0.02:
        return
    d = ImageDraw.Draw(st)
    rg = np.random.default_rng(int(u * 40))
    hx = hero_x(u)
    for j in range(22):
        z = HZ + rg.uniform(-120, 160)
        y = rg.uniform(10, 300)
        x0 = hx - rg.uniform(40, 120)
        L = rg.uniform(250, 900) * a
        A = cam.pt((x0, y, z))
        B = cam.pt((x0 - L, y, z))
        line(d, [A, B], (230, 240, 255, int(rg.uniform(70, 190) * a)), rg.uniform(1.5, 4.5) * cam.scale_at((x0, y, z)) * 1.2)


def ring(st, cam, c3, t, dur, rmax, col=(255, 255, 255), w=7.0, a=1.0):
    """a shock ring on the ground, expanding"""
    if not (0 <= t < dur):
        return
    k = t / dur
    r = rmax * (1 - (1 - k) ** 2.4)
    d = ImageDraw.Draw(st)
    pts = [cam.pt((c3[0] + math.cos(a_) * r, c3[1] + 3, c3[2] + math.sin(a_) * r)) for a_ in np.linspace(0, 2 * math.pi, 48)]
    line(d, pts + [pts[0]], col + (int(255 * (1 - k) * a),), w * (1 - k * 0.7) * cam.scale_at(c3))


def dust(st, cam, c3, t, dur, n=16, seed=0, spread=160, a=1.0):
    if not (0 <= t < dur):
        return
    k = t / dur
    rg = np.random.default_rng(seed)
    d = ImageDraw.Draw(st)
    for j in range(n):
        ang = rg.uniform(0, 2 * math.pi)
        sp = rg.uniform(0.4, 1.0) * spread
        p = (c3[0] + math.cos(ang) * sp * k, c3[1] + 14 + rg.uniform(0, 40) * k + 30 * k, c3[2] + math.sin(ang) * sp * k * 0.6)
        c = cam.pt(p)
        z = cam.scale_at(p)
        r = rg.uniform(14, 34) * z * (0.6 + k)
        ell(d, c[0], c[1], r, r * 0.8, (170, 176, 192, int(120 * (1 - k) * a)))


# ================================================================ the world: sky, plain, wall, fortress
def sky_cols(u):
    k = smooth(prog(u, T_FIRE2 - 3.0, T_AERIAL0 + 2))
    top = tuple(int(lerp(a, b, k)) for a, b in zip((7, 9, 20), (44, 40, 78)))
    bot = tuple(int(lerp(a, b, k)) for a, b in zip((22, 26, 42), (190, 100, 80)))
    return top, bot


def sky_bg(st, cam, u):
    top, bot = sky_cols(u)
    w, h = st.size
    hz = cam.H * cam.cy - cam.f * (-(0.0 - cam.C[1] * 0 - 0)) * 0     # horizon estimate below
    # horizon: where the ground plane vanishes (pitch-dependent)
    pitch_y = cam.H * cam.cy + cam.f * float(cam.fw[1]) / max(1e-3, math.sqrt(1 - cam.fw[1] ** 2)) * 1.0
    hy = float(np.clip(pitch_y, 120, H - 100))
    g = np.linspace(0, 1, 64)[:, None, None]
    arr = (np.array(top, np.float32) * (1 - g) + np.array(bot, np.float32) * g).astype(np.uint8)
    img = Image.fromarray(np.broadcast_to(arr, (64, 8, 3)).copy()).convert("RGBA").resize((w, int(hy * K) + 4), Image.BILINEAR)
    st.paste(img, (0, 0))
    d = ImageDraw.Draw(st)
    d.rectangle((0, int(hy * K), w, h), fill=(16, 18, 26, 255))
    return hy


def moon(st, cam, u, hy):
    rise = smooth(prog(u, 9.0, 17.0))
    a = smooth(prog(u, 8.5, 10.0)) * (1 - 0.75 * smooth(prog(u, T_FIRE2 - 2, T_AERIAL0 + 2)))
    if a < 0.02:
        return
    p3 = (XW - 900, lerp(80, 1050, rise), 5200)
    c = cam.pt(p3)
    z = cam.scale_at(p3)
    if cam.depth(p3) < 100:
        return
    gblob(st, cam, p3, 520, (190, 205, 255), 0.35 * a)
    d = ImageDraw.Draw(st)
    ell(d, c[0], c[1], 66 * z * 0.52, 66 * z * 0.52, (246, 248, 255, int(255 * a)))


def plain(st, cam, u):
    d = ImageDraw.Draw(st)
    cx = cam.C[0]
    gcol = (40, 46, 66)
    poly3(d, cam, [(cx - 9000, 0, -4500), (cx + 9000, 0, -4500), (cx + 9000, 0, 6500), (cx - 9000, 0, 6500)], gcol + (255,))
    # a paved parade ground: faint lines give the floor a readable perspective
    gl = (58, 66, 92, 255)
    x0 = int((cx - 4200) // 240) * 240
    for xx in range(x0, int(cx + 5200), 240):
        seg3(d, cam, np.array([xx, 0.3, -1500]), np.array([xx, 0.3, 2200]), gl, 1.6)
    for zz in range(-1440, 2200, 240):
        seg3(d, cam, np.array([x0, 0.3, zz]), np.array([cx + 5200, 0.3, zz]), gl, 1.6)
    rg = np.random.default_rng(3)
    for i in range(160):                              # scattered stones
        x, z = rg.uniform(-2400, 6200), rg.uniform(-1300, 1900)
        if abs(x - cx) > 4200:
            continue
        c = cam.pt((x, 0, z))
        zz = cam.scale_at((x, 0, z))
        r = rg.uniform(8, 26) * zz
        ell(d, c[0], c[1], r, r * 0.42, (30, 34, 50, 255))
        ell(d, c[0], c[1] - r * 0.12, r * 0.82, r * 0.3, (64, 70, 96, 255))
    gblob(st, cam, (cam.C[0] + 1700 * cam.fw[0], 20, cam.C[2] + 1700 * cam.fw[2]), 2600, (96, 112, 170), 0.2, 0.14)


def motes(st, cam, u, a=1.0):
    d = ImageDraw.Draw(st)
    rg = np.random.default_rng(21)
    for j in range(110):
        x0, y0, z0 = rg.uniform(-1500, 6200), rg.uniform(60, 700), rg.uniform(-900, 1500)
        sp = rg.uniform(30, 90)
        p = (x0 + sp * u, y0 + 25 * math.sin(u * 0.8 + j), z0)
        if cam.depth(p) < 150:
            continue
        c = cam.pt(p)
        z = cam.scale_at(p)
        ell(d, c[0], c[1], 3.4 * z, 3.4 * z, (214, 222, 240, int(110 * a * (0.5 + 0.5 * math.sin(u + j)))))


def brick_box(d, cam, x0, x1, y0, y1, z0, z1, col, seams=True, bh=38.0, bw=95.0):
    box(d, cam, x0, x1, y0, y1, z0, z1, col)
    if not seams:
        return
    # mortar lines on the face towards the horde (x0 side) and on the front face
    face_x = x0 if cam.C[0] < x0 else x1
    n = max(1, int((y1 - y0) / bh))
    for r in range(1, n + 1):
        yy = y0 + r * bh
        if yy >= y1:
            break
        seg3(d, cam, np.array([face_x, yy, z0]), np.array([face_x, yy, z1]), tuple(int(c * 0.55) for c in col) + (255,), 1.6)
    zs = np.arange(z0 + bw * 0.5, z1, bw)
    for r in range(n):
        ya, yb = y0 + r * bh, min(y1, y0 + (r + 1) * bh)
        off = (bw * 0.5) if r % 2 else 0.0
        for zz in np.arange(z0 + off + bw * 0.5, z1, bw)[:60]:
            seg3(d, cam, np.array([face_x, ya, zz]), np.array([face_x, yb, zz]), tuple(int(c * 0.6) for c in col) + (255,), 1.4)


STONE = (150, 154, 174)
KEEP = (170, 174, 194)
TOWER = (160, 164, 184)
CREN = (192, 196, 212)


def crenel(d, cam, x0, x1, ytop, z0, z1, col, n=None, bw=46.0, gap=36.0):
    zz = z0
    i = 0
    while zz < z1 - bw:
        box(d, cam, x0, x1, ytop, ytop + 38, zz, zz + bw, col)
        zz += bw + gap
        i += 1


def torch(st, cam, p3, u, a=1.0):
    if a < 0.02:
        return
    d = ImageDraw.Draw(st)
    seg3(d, cam, np.array(p3), np.array(p3) + np.array([0, 34, 0]), (66, 52, 44, 255), 5)
    c = cam.pt(np.array(p3) + np.array([0, 40, 0]))
    z = cam.scale_at(p3)
    fl = 1 + 0.18 * math.sin(u * 17 + p3[2] * 0.1)
    gblob(st, cam, np.array(p3) + np.array([0, 40, 0]), 170 * fl, (255, 160, 70), 0.5 * a)
    for col, sc in (((255, 140, 40), 1.0), ((255, 214, 90), 0.62), ((255, 250, 210), 0.3)):
        poly(d, [(c[0] - 6 * z * sc, c[1] + 4 * z), (c[0] - 2 * z * sc, c[1] - 14 * z * sc * fl), (c[0] + 1 * z, c[1] - 24 * z * sc * fl), (c[0] + 4 * z * sc, c[1] - 12 * z * sc * fl), (c[0] + 6 * z * sc, c[1] + 4 * z)], col + (int(255 * a),))


def merlons(B, x0, x1, y, z0, z1, h=44, dep=30, w=50, gap=40, ends=False):
    """battlements: small blocks around the OUTER edge of a flat top (the middle stays an open platform)"""
    zz = z0 + 6
    while zz + w <= z1:
        B.append((x0, x0 + dep, y, y + h, zz, zz + w, CREN, False))
        B.append((x1 - dep, x1, y, y + h, zz, zz + w, CREN, False))
        zz += w + gap
    if ends:
        xx = x0 + dep + gap * 0.6
        while xx + w <= x1 - dep:
            B.append((xx, xx + w, y, y + h, z0, z0 + dep, CREN, False))
            B.append((xx, xx + w, y, y + h, z1 - dep, z1, CREN, False))
            xx += w + gap


def merlons_x(B, x0, x1, y, z0, z1, h=40, dep=26, w=50, gap=40):
    xx = x0 + 6
    while xx + w <= x1:
        B.append((xx, xx + w, y, y + h, z0, z0 + dep, CREN, False))
        B.append((xx, xx + w, y, y + h, z1 - dep, z1, CREN, False))
        xx += w + gap


def fortress(st, cam, u):
    d = ImageDraw.Draw(st)
    wt = wall_top(u)
    kt = keep_top(u)
    if wt < 2:
        return
    thick = lerp(120, 200, smooth(prog(u, T_SURGE0, T_SURGE1)))
    xa, xb = XW - thick / 2, XW + thick / 2
    kz0, kz1 = -140.0, 360.0
    B = []            # (x0, x1, y0, y1, z0, z1, colour, seams)
    if smooth(prog(u, T_FORT0 + 0.6, T_FORT0 + 3.2)) > 0.02:
        poly3(d, cam, [(xb, 0.5, Z0), (XB, 0.5, Z0), (XB, 0.5, Z1), (xb, 0.5, Z1)], (46, 50, 66, 255))
        for ix in range(1, 6):
            seg3(d, cam, np.array([xb + ix * (XB - xb) / 6, 0.8, Z0]), np.array([xb + ix * (XB - xb) / 6, 0.8, Z1]), (62, 66, 84, 255), 2)
    B.append((xa, xb, 0, wt, Z0, kz0, STONE, True))
    B.append((xa, xb, 0, wt, kz1, Z1, STONE, True))
    B.append((xa, xb, 0, wt, kz0, kz1, STONE, True))
    if kt > wt + 2:
        B.append((xa - 60, xb + 60, 0, kt, kz0, kz1, KEEP, True))
    f_k = smooth(prog(u, T_FORT0, T_FORT1))
    towers = []
    if f_k > 0.02:
        for zc in (Z0 - 40, Z1 - 160):
            ht = HW + 260 * smooth(prog(u, T_FORT0, T_FORT0 + 2.2))
            B.append((XW - 160, XW + 160, 0, ht, zc - 40, zc + 240, TOWER, True))
            towers.append((zc, ht))
            if smooth(prog(u, T_FORT0 + 2.0, T_FORT0 + 3.0)) > 0.05:
                merlons(B, XW - 160, XW + 160, ht, zc - 40, zc + 240, ends=True)
        if smooth(prog(u, T_FORT0 + 1.2, T_FORT0 + 2.6)) > 0.05:
            merlons(B, xa, xb, wt, Z0 + 170, kz0 - 10)
            merlons(B, xa, xb, wt, kz1 + 10, Z1 - 170)
            merlons(B, xa - 60, xb + 60, kt, kz0, kz1, h=52, dep=34, ends=True)
    enc = smooth(prog(u, T_FORT0 + 0.6, T_FORT0 + 3.2))
    if enc > 0.02:
        he = HW * enc
        B.append((xb, XB, 0, he, Z0, Z0 + 120, STONE, True))
        B.append((xb, XB, 0, he, Z1 - 120, Z1, STONE, True))
        B.append((XB - 120, XB, 0, he, Z0 + 120, Z1 - 120, STONE, True))
        for zc in (Z0 - 40, Z1 - 160):
            ht = (HW + 260) * enc
            B.append((XB - 160, XB + 160, 0, ht, zc - 40, zc + 240, TOWER, True))
            if enc > 0.95:
                merlons(B, XB - 160, XB + 160, ht, zc - 40, zc + 240, ends=True)
        if enc > 0.95:
            merlons_x(B, xb + 180, XB - 180, he, Z0, Z0 + 120)
            merlons_x(B, xb + 180, XB - 180, he, Z1 - 120, Z1)
            merlons(B, XB - 120, XB, he, Z0 + 260, Z1 - 260, dep=28)
    # grounding: a dark contact band on the floor along both faces of the wall and the keep
    gs = smooth(prog(wt, 6, 40))
    if gs > 0.02:
        d2 = ImageDraw.Draw(st)
        for (x0_, x1_) in ((xa - 70, xa), (xb, xb + 70)):
            poly3(d2, cam, [(x0_, 0.7, Z0), (x1_, 0.7, Z0), (x1_, 0.7, Z1), (x0_, 0.7, Z1)], (6, 8, 14, int(150 * gs)))
        if kt > wt + 2:
            poly3(d2, cam, [(xa - 130, 0.8, kz0), (xa - 60, 0.8, kz0), (xa - 60, 0.8, kz1), (xa - 130, 0.8, kz1)], (6, 8, 14, int(150 * gs)))
    cen = lambda t: np.array([(t[0] + t[1]) / 2, (t[2] + t[3]) / 2, (t[4] + t[5]) / 2])   # noqa
    B.sort(key=lambda t: -cam.depth(cen(t)))
    for t in B:
        x0, x1, y0, y1, z0, z1, col, seams = t
        if seams:
            brick_box(d, cam, x0, x1, y0, y1, z0, z1, col, bh=50.0 if y1 > 260 else 38.0, bw=110.0)
        else:
            box(d, cam, x0, x1, y0, y1, z0, z1, col)
    if f_k > 0.02:
        fa = smooth(prog(u, T_FORT0 + 2.8, T_FORT0 + 3.8))
        if fa > 0.05:                                    # a gate in the keep and red banners on the towers and the keep
            fxg = xa - 62
            arch = [(fxg, 0, 100), (fxg, 150, 100)] + [(fxg, 150 + 62 * math.sin(a_), 160 - 60 * math.cos(a_)) for a_ in np.linspace(0, math.pi, 14)] + [(fxg, 150, 220), (fxg, 0, 220)]
            poly(d, [cam.pt(p_) for p_ in arch], (58, 40, 30, 255))
            for zz_ in (130, 160, 190):
                seg3(d, cam, np.array([fxg - 0.5, 0, zz_]), np.array([fxg - 0.5, 190 if zz_ == 160 else 170, zz_]), (36, 24, 18, 255), 2.2)
            poly(d, [cam.pt(p_) for p_ in arch] + [cam.pt(arch[0])], (36, 24, 18, 0), (190, 194, 212, 255), 3)
            for (fx, fy, fz) in [(xa - 20, kt + 44, 100)] + [(XW, ht0 + 44, zc0 + 100) for zc0, ht0 in towers]:
                seg3(d, cam, np.array([fx, fy, fz]), np.array([fx, fy + 150, fz]), (70, 60, 56, 255), 5)
                P = [cam.pt((fx - 6 - 11 * i, fy + 150 - 8 - 3.5 * i + 6 * math.sin(u * 5 - i * 0.8), fz)) for i in range(0, 8)]
                P2 = [cam.pt((fx - 6 - 11 * i, fy + 150 - 62 + 3 * i + 6 * math.sin(u * 5 - i * 0.8), fz)) for i in range(0, 8)]
                poly(d, P + P2[::-1], (214, 38, 52, 255))
        for zz in (-40, 90, 220):                       # arrow slits on the keep
            if kt > 120:
                poly3(d, cam, [(xa - 61, kt * 0.55, zz), (xa - 61, kt * 0.55, zz + 16), (xa - 61, kt * 0.55 + 56, zz + 16), (xa - 61, kt * 0.55 + 56, zz)], (22, 24, 34, 255))
        ta = smooth(prog(u, T_FORT0 + 2.6, T_FORT0 + 3.6))
        for zz in (-120, 130, 340):
            torch(st, cam, (xa - 62, kt - 6, zz), u, ta)
        for zz in (-560, -300, 560, 800):
            torch(st, cam, (xa - 4, wt - 6, zz), u, ta)
        for zc, ht in towers:
            torch(st, cam, (XW - 134, ht - 6, zc + 40), u, ta)


def bricks_burst(st, cam, u):
    """the slams: bricks burst out of the ground, a ring, a flash"""
    d = ImageDraw.Draw(st)
    for n in range(0, 14):
        t0 = T_BUILD + 0.35 + 0.55 * n
        if t0 > T_SURGE0 - 0.05:
            break
        t = u - t0
        if not (0 <= t < 0.55):
            continue
        k = t / 0.55
        rg = np.random.default_rng(100 + n)
        ring(st, cam, (XW + 40, 0, 60), t, 0.5, 520, (235, 240, 255), 8.0, 0.9)
        gblob(st, cam, (XW + 40, 60, 60), 360, (210, 225, 255), 0.4 * (1 - k))
        for j in range(18):
            a = rg.uniform(0, 2 * math.pi)
            sp = rg.uniform(140, 360)
            p = (XW + math.cos(a) * sp * k, 20 + 200 * k - 380 * k * k * rg.uniform(0.6, 1.2) + rg.uniform(0, 30), 60 + math.sin(a) * sp * k * 1.2)
            if p[1] < 2:
                continue
            blob_shadow(st, cam, p[0], 0.8, p[2], 10, 7, 0.4)
            c = cam.pt(p)
            z = cam.scale_at(p)
            r = rg.uniform(9, 16) * z
            rrect(d, (c[0] - r, c[1] - r * 0.6, c[0] + r, c[1] + r * 0.6), 2, (176, 180, 196, int(255 * (1 - k * 0.6))))


def cannon(st, cam, u, recoil_t):
    """a cannon rising on the keep: a thick barrel on a wheeled carriage, aimed at the horde"""
    a = smooth(prog(u, T_CANNON, T_CANNON + 1.4))
    if a < 0.02:
        return
    d = ImageDraw.Draw(st)
    kt = HK
    rise = (1 - a) * 220
    rec = 36 * recoil_t
    br = np.array([XW + 60 + rec, kt + 55 - rise, 255.0])
    mz = np.array([XW - 250 + rec * 0.4, kt + 120 - rise, 255.0])
    z1 = cam.scale_at(br)
    blob_shadow(st, cam, XW - 70 + rec * 0.6, kt - rise * 0.0, 255.0, 150, 62, 0.7 * a)
    PK.capsule(d, cam.pt(br), cam.pt(mz), 24 * z1, (64, 66, 82), (14, 14, 22))
    PK.capsule(d, cam.pt(br + np.array([-20, 8, 0])), cam.pt(mz + np.array([60, 4, 0])), 28 * z1, (44, 46, 60), (14, 14, 22))
    for sgn in (-1, 1):                                  # wheels
        wc = br + np.array([-60 + rec, -30, sgn * 34])
        c = cam.pt(wc)
        r = 44 * cam.scale_at(wc)
        ell(d, c[0], c[1], r, r, (30, 22, 18, 255))
        ell(d, c[0], c[1], r * 0.82, r * 0.82, (96, 64, 40, 255))
        for sp in range(8):
            ang = sp * math.pi / 4 + 0.2
            line(d, [(c[0], c[1]), (c[0] + math.cos(ang) * r * 0.8, c[1] + math.sin(ang) * r * 0.8)], (40, 26, 18, 255), 3 * cam.scale_at(wc) * 0.5)
        ell(d, c[0], c[1], r * 0.14, r * 0.14, (160, 160, 170, 255))
    return mz


# ================================================================ explosion, smoke, fire
def tau_of(u, T0):
    s = u - T0
    if s <= 0:
        return 0.0
    return 0.34 * s if s < 1.2 else 0.408 + (s - 1.2)


def explosion(st, cam, u, T0, B):
    tau = tau_of(u, T0)
    if tau <= 0 or tau > 3.4:
        return
    k = clamp(tau / 1.6)
    flash = max(0.0, 1 - tau / 0.35)
    gblob(st, cam, B + np.array([0, 60, 0]), 380 + 700 * k, (255, 150, 50), 0.85 * (1 - k * 0.7))
    gblob(st, cam, B + np.array([0, 90, 0]), 240 + 330 * k, (255, 224, 140), 0.9 * (1 - k * 0.8))
    gblob(st, cam, B + np.array([0, 110, 0]), 150 + 160 * k, (255, 255, 240), 0.95 * flash)
    ring(st, cam, B, tau, 1.2, 1500, (255, 236, 200), 14.0, 1.0)
    ring(st, cam, B, tau - 0.12, 1.2, 1050, (255, 190, 120), 9.0, 0.8)
    d = ImageDraw.Draw(st)
    rg = np.random.default_rng(int(T0 * 10))
    for j in range(60):                                  # sparks
        a = rg.uniform(0, 2 * math.pi)
        e = rg.uniform(0.2, 1.0)
        sp = rg.uniform(300, 1100)
        p = B + np.array([math.cos(a) * sp * tau, 60 + e * 900 * tau - 900 * tau * tau, math.sin(a) * sp * tau * 0.8])
        if p[1] < 0:
            continue
        p2 = B + np.array([math.cos(a) * sp * (tau - 0.05), 60 + e * 900 * (tau - 0.05) - 900 * (tau - 0.05) ** 2, math.sin(a) * sp * (tau - 0.05) * 0.8])
        line(d, [cam.pt(p), cam.pt(p2)], (255, int(rg.uniform(170, 240)), 90, int(255 * (1 - k))), 2.6 * cam.scale_at(p))
    # smoke columns
    for j in range(14):
        a = rg.uniform(0, 2 * math.pi)
        sp = rg.uniform(40, 260)
        p = B + np.array([math.cos(a) * sp * (0.4 + k), 80 + (160 + 260 * rg.uniform()) * min(1.0, tau * 0.7), math.sin(a) * sp * (0.4 + k)])
        gblob(st, cam, p, 140 + 200 * k, (84, 82, 94), 0.2 * (1 - 0.45 * k) * (0.6 + 0.4 * rg.uniform()))


def smoke_trail(st, cam, u, T0, B, a=1.0):
    s = u - T0
    if s < 1.5:
        return
    for j in range(10):
        rg = np.random.default_rng(300 + j)
        p = B + np.array([rg.uniform(-150, 150), 120 + 40 * (s - 1.5) + 60 * j, rg.uniform(-100, 100)])
        gblob(st, cam, p, 200 + 14 * j, (76, 74, 84), 0.14 * a)


def muzzle(st, cam, u, mz, T0):
    s = u - T0
    if not (-0.02 < s < 0.5):
        return
    k = clamp(s / 0.5)
    gblob(st, cam, mz, 330 * (1 - 0.5 * k), (255, 200, 110), 0.95 * (1 - k))
    gblob(st, cam, mz, 150, (255, 250, 220), 1.0 * (1 - k))


# ================================================================ cameras
def shake(u, t0, dur, amp):
    if not (t0 <= u < t0 + dur):
        return np.zeros(3)
    k = 1 - (u - t0) / dur
    return np.array([math.sin(u * 91) * amp * k, math.cos(u * 77) * amp * k * 0.8, math.sin(u * 63) * amp * k * 0.5])


def camera(u, w, h):
    if u < 2.0:                        # low, right at the horde, then a whip to the hero
        k = smooth(prog(u, 1.0, 2.0))
        hx = 300.0 + 420.0 * u
        tgt = np.array([lerp(-1100 + 340 * u, hx + 140, k), lerp(100, 125, k), lerp(160, 40, k)])
        return cam_at(tuple(tgt), lerp(0.22, -0.3, k), 0.03, lerp(560, 860, k), w, h, 0.56)
    if u < T_BUILD:
        xh = hero_x(u)
        dash = smooth(prog(u, T_JOG, T_JOG + 0.4)) * (1 - smooth(prog(u, T_DASH_END, T_DASH_END + 0.6)))
        tgt = np.array([xh + lerp(140, 200, dash), 130, 40])
        return cam_at(tuple(tgt), -0.3 + 0.05 * math.sin(u * 0.6), 0.03, lerp(860, 1250, dash), w, h, 0.56)
    if u < T_JUMP + 1.2:
        k = smooth(prog(u, T_BUILD, T_JUMP + 1.0))
        tgt = np.array([lerp(X_STOP + 160, XW - 260, k), lerp(130, 190, k), lerp(60, 120, k)]) + shake(u, T_BUILD + 0.35, 6.0, 16.0)
        return cam_at(tuple(tgt), lerp(-0.5, -0.62, k), lerp(0.05, 0.12, k), lerp(820, 1100, k), w, h, 0.56)
    if u < T_FORT0 + 1.5:                                       # the wall surges: climb with him, then pull out over the horde
        k = smooth(prog(u, T_JUMP + 1.2, T_FORT0 + 1.5))
        tgt = np.array([XW - 200 - 20 * k, lerp(190, 470, k), lerp(120, 180, k)]) + shake(u % 0.6 + T_JUMP + 1.0, T_JUMP + 1.0, 0.25, 9.0)
        return cam_at(tuple(tgt), lerp(-0.62, 0.5, k), lerp(0.12, 0.24, k), lerp(1100, 2500, k), w, h, 0.46)
    if u < T_CANNON:                                            # the reveal: the whole fortress over the horde
        k = smooth(prog(u, T_FORT0 + 1.5, T_CANNON))
        tgt = np.array([XW - 200, lerp(470, 520, k), lerp(180, 120, k)])
        return cam_at(tuple(tgt), lerp(0.5, 0.36, k), 0.24, lerp(2500, 2100, k), w, h, 0.46)
    if u < T_FIRE - 0.3:                                        # up and over the keep, to the hero and the cannon (high: nothing to cut through)
        k = smooth(prog(u, T_CANNON, T_FIRE - 0.3))
        tgt = np.array([lerp(XW - 200, XW - 60, k), lerp(520, 720, k), lerp(120, 180, k)])
        return cam_at(tuple(tgt), lerp(0.36, -0.3, k), lerp(0.24, 0.42, k), lerp(2100, 1250, k), w, h, 0.56)
    if u < T_FIRE2 - 1.2:
        k = smooth(prog(u, T_FIRE + 0.2, T_FIRE + 3.2))
        tgt = np.array([lerp(XW - 60, XW - 560, k), lerp(720, 220, k), lerp(180, 150, k)]) + shake(u, T_FIRE, 1.2, 26.0)
        return cam_at(tuple(tgt), lerp(-0.3, 0.45, k), lerp(0.42, 0.3, k), lerp(1250, 2300, k), w, h, 0.56)
    if u < T_AERIAL0:
        k = smooth(prog(u, T_FIRE2 - 1.2, T_AERIAL0))
        tgt = np.array([XW - 480, lerp(220, 120, k), 150.0]) + shake(u, T_FIRE2, 1.0, 22.0)
        return cam_at(tuple(tgt), lerp(0.45, 0.3, k), lerp(0.3, 0.5, k), lerp(2300, 2100, k), w, h, 0.55)
    k = smooth(prog(u, T_AERIAL0, T_END))
    tgt = np.array([lerp(XW - 200, XW + 400, k), lerp(120, 0, k), 100.0])
    return cam_at(tuple(tgt), lerp(0.3, 0.9, k), lerp(0.5, 0.95, k), lerp(2100, 3300, k), w, h, 0.5)


# ================================================================ the frame
def world(st, w, h, u):
    cam = camera(u, w, h)
    hy = sky_bg(st, cam, u)
    moon(st, cam, u, hy)
    plain(st, cam, u)
    motes(st, cam, u)
    top, bot = sky_cols(u)
    fog = tuple(int(lerp(c, 24, 0.25)) for c in bot)
    tau_list = (tau_of(u, T_FIRE), tau_of(u, T_FIRE2))
    # who the camera can see: always draw, labels while the horde is alive and close
    label_on = (u < T_FIRE + 0.2) and (u < 5.6 or 9.5 < u < T_FIRE)
    labels = LABELS_A if u < 9.5 else LABELS_B
    # the order: back to front. Fortress behind the horde when the camera is on the horde side
    hero_front = False
    fortress(st, cam, u)
    xs, ys, zs, dead = draw_crowd(st, cam, u, tau_list, fog, label_t=(u if label_on else None), labels=labels)
    if u > T_BUILD - 0.2:
        bricks_burst(st, cam, u)
    # the hero
    ghost = (smooth(prog(u, T_JOG - 0.1, T_JOG + 0.2)) * (1 - smooth(prog(u, T_DASH_END, T_DASH_END + 0.6)))) if u < T_BUILD else 0.0
    if u < T_BUILD:
        afterimages(st, cam, u, ghost, 5, 0.04)
        streaks(st, cam, u, ghost)
        gblob(st, cam, (hero_x(u), 150, HZ), 260, (200, 220, 255), 0.18 + 0.2 * ghost)
    wind = -1.0 if u < T_JUMP + 1.5 else 1.0
    draw_hero(st, cam, u, wind)
    if T_JOG - 0.1 < u < T_JOG + 0.9:
        ring(st, cam, (hero_x(T_JOG), 0, HZ), u - T_JOG, 0.8, 520, (235, 242, 255), 9.0)
    if T_DASH_END < u < T_DASH_END + 1.0:
        dust(st, cam, (hero_x(u) - 40, 0, HZ), u - T_DASH_END, 1.0, 22, 5, 360)
        ring(st, cam, (hero_x(u), 0, HZ), u - T_DASH_END, 0.8, 600, (235, 242, 255), 9.0)
    # the slams on the roof: a ring, a flash and a burst of bricks, every 0.6 s while the fortress rises
    for n_ in range(12):
        t0 = T_JUMP + 1.0 + 0.6 * n_
        if t0 > T_FORT0 + 3.6:
            break
        if 0 <= u - t0 < 0.5:
            yk = keep_top(t0)
            ring(st, cam, (XW, yk, 100), u - t0, 0.5, 380, (235, 240, 255), 7.0, 0.9)
            gblob(st, cam, (XW, yk + 40, 100), 300, (210, 225, 255), 0.35 * (1 - (u - t0) / 0.5))
    # the cannon
    rec = max(0.0, 1 - (u - T_FIRE) / 0.5) if u >= T_FIRE else 0.0
    rec2 = max(0.0, 1 - (u - T_FIRE2) / 0.5) if u >= T_FIRE2 else 0.0
    mz = cannon(st, cam, u, max(rec, rec2))
    if mz is not None:
        muzzle(st, cam, u, mz, T_FIRE)
        muzzle(st, cam, u, mz, T_FIRE2)
    explosion(st, cam, u, T_FIRE, BLAST)
    explosion(st, cam, u, T_FIRE2, BLAST2)
    smoke_trail(st, cam, u, T_FIRE, BLAST)
    if u > T_FIRE2 + 1.0:
        smoke_trail(st, cam, u, T_FIRE2, BLAST2, 0.9)
    # a warm glow over everything once the sun comes
    gl = smooth(prog(u, T_FIRE2 - 2.5, T_AERIAL0 + 2))
    if gl > 0.02:
        gblob(st, cam, (XW - 2600, 40, 4500), 3200, (255, 150, 90), 0.36 * gl, 0.3)
    return {"cam": cam}


def frame_im(u):
    def draw(st, w, h):
        return world(st, w, h, u)
    cool = 0.45 * (1 - smooth(prog(u, T_FIRE2 - 2, T_AERIAL0)))
    im, ex = C.panel(W, H, u, draw, cool=cool, warm=0.35 * smooth(prog(u, T_FIRE2 - 2, T_AERIAL0 + 1)))
    # whip/flash on the big beats
    if T_FIRE - 0.02 < u < T_FIRE + 0.3:
        C.overlay(im, (255, 238, 210, int(210 * (1 - (u - T_FIRE) / 0.28))))
    if T_FIRE2 - 0.02 < u < T_FIRE2 + 0.25:
        C.overlay(im, (255, 238, 210, int(190 * (1 - (u - T_FIRE2) / 0.23))))
    if u < 0.35:
        C.overlay(im, (0, 0, 0, int(255 * (1 - u / 0.35))))
    # the ending line, over the dark aerial view
    a = smooth(prog(u, T_END - 2.6, T_END - 2.0))
    if a > 0.02:
        PL.narr(im, u, T_END - 2.6, T_END + 0.2, "DISCIPLINE BUILDS THE WALL.", "EXCUSES CAN'T CLIMB IT.", 330, 58, 58)
    if u > T_END - 1.0:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(u, T_END - 1.0, T_END)))))
    return im, ex


def frame(t):
    u = t
    im, _ = frame_im(u)
    return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def bed(a, b, g, lo, hi, seed=1):
        L = b - a
        w = noise(L, seed, lo=lo, hi=hi)[:int(L * SR)]
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.4 * SR), 0, 1)
        mix_in(out, w, a, g, 0.0)
    put(out, track("The Escalation.mp3", 8.0, T_FIRE + 1.0), 0.0, 0.8, fin=0.4, fout=0.5)
    put(out, track("Eternal Hope.mp3", 20.0, VDUR - T_FIRE + 0.4), T_FIRE + 0.8, 0.85, fin=0.8, fout=1.6)
    # the horde: stomping, a dull rumble
    for k in range(int(T_FIRE / 0.3)):
        mix_in(out, tone(62 + 4 * (k % 3), 0.2, (1, 0.5), a=0.003, d=0.16), 0.15 + 0.3 * k, 0.5 * (1 - 0.6 * smooth(prog(0.3 * k, 0, 3.0)) * 0), 0.0)
    bed(0.0, T_FIRE, 0.12, 80, 500, 3)
    # the dash: a whoosh and a boom, the skid
    burst(T_JOG - 0.1, 0.8, 300, 7000, 0.7, 11)
    mix_in(out, tone(46, 0.7, (1, 0.5), a=0.003, d=0.5), T_JOG, 0.9, 0.0)
    burst(T_DASH_END, 0.9, 200, 5000, 0.6, 12)
    # the slams
    for n_ in range(10):
        t0 = T_BUILD + 0.35 + 0.55 * n_
        if t0 > T_SURGE0:
            break
        burst(t0, 0.3, 40, 900, 1.0, 20 + n_)
        mix_in(out, tone(52, 0.35, (1, 0.5), a=0.003, d=0.26), t0, 0.8, 0.0)
    for n_ in range(10):
        t0 = T_JUMP + 1.0 + 0.6 * n_
        if t0 > T_FORT0 + 3.6:
            break
        burst(t0, 0.3, 40, 900, 0.9, 80 + n_)
        mix_in(out, tone(50, 0.3, (1, 0.5), a=0.003, d=0.22), t0, 0.7, 0.0)
    # the surge: stone grinding up, a rising tone
    bed(T_SURGE0, T_FORT1, 0.35, 60, 800, 31)
    mix_in(out, tone(80, T_SURGE1 - T_SURGE0, (1, 0.5), a=0.4, d=0.5) * 0.25, T_SURGE0, 0.5, 0.0)
    # torches
    bed(T_FORT0 + 2.6, T_FIRE, 0.1, 1200, 5000, 32)
    # the cannon: heavy
    for T0, big in ((T_FIRE, 1.0), (T_FIRE2, 0.85)):
        burst(T0, 0.9, 30, 600, 1.2 * big, int(T0))
        burst(T0 + 0.02, 0.5, 1000, 8000, 0.7 * big, int(T0) + 1)
        mix_in(out, tone(38, 1.4, (1, 0.5), a=0.003, d=1.1), T0, 1.2 * big, 0.0)
        burst(T0 + 0.3, 1.8, 40, 400, 0.9 * big, int(T0) + 2)
    for t0 in (T_FIRE + 1.2, T_FIRE + 1.6, T_FIRE + 2.0):
        burst(t0, 0.3, 60, 1500, 0.3, int(t0 * 7))
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [round(x * (VDUR - 0.1) / 27, 1) for x in range(28)]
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
        print(p, "video", round(VDUR, 1), "s")
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-b:v", "9000k",
                          "-maxrate", "12000k", "-bufsize", "16000k", "-pix_fmt", "yuv420p",
                          "-af", f"atempo={SPEED},loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)
    print('Credit: Music: "The Escalation", "Eternal Hope" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
