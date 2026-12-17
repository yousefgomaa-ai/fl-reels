#!/usr/bin/env python3
"""SLOW & STEADY WINS - a dark minimalist stick-figure anthology (the "stick-figure video generator" master prompt).

One video, three 10-12 s micro-stories, one theme (slow and steady beats fast and frantic), a 0.5 s fade to black between
them, no part numbers, no subtitles, no faces, big off-white capsule figures with a dark outline, one dark bass-heavy track.

  1. PATIENCE vs RUSH   (shared 2-character canvas)  a night river of stepping stones: RUSH hops and slips in, PATIENCE
                        tests every stone and reaches the far bank, arms high.
  2. DAILY vs BURST     (2-panel split-screen)       two night tracks, a DAY counter: BURST sprints and collapses on his
                        knees, DAILY keeps the same pace and breaks the light-barrier, arms high.
  3. TODAY              (single-character journey)   one figure carves a step a day into a dark cliff (DAY 1 -> 30, fast
                        forward); the camera pulls back to the whole staircase to the summit and a golden sunrise.

Real capture: run 09_01, walk 07_01, forward jump 16_05, banana slip 90_17, joy 79_69, idle 79_73, digging 79_04.

    python3 stick/slowsteady.py --stills [t ...]   -> stick/slowsteady/stills.png
    python3 stick/slowsteady.py stick/slowsteady.mp4 [--silent]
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
import brand  # noqa
import track as T  # noqa
import growth as G  # noqa
from compare import ell, line, poly, figure, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S  # noqa
from money import put, track  # noqa
from orbit3d import pose3, blend3, PCam  # noqa
from football import glow_at  # noqa

FPS, SR = 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
MUSIC = "Hitman.mp3"
RUN, JUMP, SLIP, WALK, JOY, IDLE, DIG = T.RUN, "016/16_05", "090/90_17", "007/07_01", "079/79_69", "079/79_73", "079/79_04"
GETUP = "140/140_01"
RUN_A, RUN_P, RUN_STRIDE, WALK_STRIDE = T.RUN_A, T.RUN_P, G.RUN_STRIDE, G.WALK_STRIDE

WHITE, OUTL = (236, 238, 242), (14, 14, 18)
AMBER, CYAN, CRIM = (255, 159, 28), (56, 189, 248), (239, 68, 68)

STARTS = (0.0, 11.5, 23.0)
DUR = 34.0
NF = int(round(DUR * FPS))
FADE = 0.25


def warp(u, k, a=2.5, b=8.0):
    """fast-forward in the middle beat: story time runs k times faster between a and b (video seconds)"""
    if u < a:
        return u
    if u < b:
        return a + (u - a) * k
    return a + (b - a) * k + (u - b)


def which(t):
    i = 2 if t >= STARTS[2] else (1 if t >= STARTS[1] else 0)
    return i, t - STARTS[i], (STARTS[i + 1] if i < 2 else DUR) - STARTS[i]


# ---------------------------------------------------------------- shared helpers
def P3(name, t, x, z, h=0.0):
    return pose3(name, t, (x, z), h, S)


def idle(s, x, z, y=0.0, h=0.0):
    return G.grounded(P3(IDLE, 0.6 + (s * 0.5) % 2.0, x, z, h), y)


def run_pose(x, z, dist, y=0.0, h=0.0):
    p = G.loop(RUN, RUN_A, RUN_P, dist / RUN_STRIDE * RUN_P + 0.13, (x, z), h, 0.08)
    return G.grounded(p, y)


def walk_pose(x, z, dist, y=0.0, h=0.0):
    return G.grounded(G.loop(WALK, 0.3, 1.2, dist / WALK_STRIDE * 1.2, (x, z), h), y)


def hands_to(p, targets):
    q = dict(p)
    for h, tgt in targets.items():
        e = "el" if h == "hl" else "er"
        q[e], q[h] = G.ik2(q["neck"], q[e], q[h], np.asarray(tgt, float))
    return q


def crouch(p, drop):
    """lower the hips, the feet stay planted (the knees fold): collapsing"""
    q = dict(p)
    for j in ("hip", "neck", "head", "el", "er", "hl", "hr"):
        q[j] = p[j] - np.array([0.0, drop, 0.0])
    for f, k in (("fl", "kl"), ("fr", "kr")):
        q[k], q[f] = G.ik2(q["hip"], p[k], p[f], p[f])
    return q


def hero(st, cam, p, alpha=1.0, cut=None, outline=True):
    """a big off-white capsule figure with a dark outline and a grey rim: no face"""
    sp = cam.pose(p)
    sc = S * cam.scale_at(p["hip"])
    xs = [v[0] for v in sp.values()]
    ys = [v[1] for v in sp.values()]
    pad = 90 * sc + 30
    bb = (int(max(0, min(xs) - pad) * K), int(max(0, min(ys) - pad) * K), int(min(W, max(xs) + pad) * K), int(min(H, max(ys) + pad) * K))
    if bb[2] - bb[0] < 8 or bb[3] - bb[1] < 8:
        return sp, sc
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(lay)
    if outline:
        for a_, b_ in G.BONES:
            line(od, [sp[a_], sp[b_]], OUTL + (255,), 30 * sc * 1.1 + 10)
        ell(od, sp["head"][0], sp["head"][1], 35.5 * sc * 1.1 + 5.5, 35.5 * sc * 1.1 + 5.5, OUTL + (255,))
    for a_, b_ in G.BONES:
        line(od, [sp[a_], sp[b_]], (150, 154, 166, 255), 30 * sc * 1.1)
    figure(lay, sp, sc * 1.1, light=(0.5, -0.85), body=WHITE)
    if cut is not None:
        lay.paste((0, 0, 0, 0), (0, int(cut * K), W * K, H * K))
    if alpha < 1.0:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    st.alpha_composite(lay.crop(bb), (bb[0], bb[1]))
    return sp, sc


def vgrad(st, top, bot, y0=0.0, y1=None, power=1.0):
    y1 = H if y1 is None else y1
    h = max(2, int((y1 - y0) / 4))
    a = np.zeros((h, W // 4, 3), np.float32)
    k = (np.linspace(0, 1, h)[:, None, None]) ** power
    a[:] = np.array(top, np.float32) * (1 - k) + np.array(bot, np.float32) * k
    im = Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize((W * K, int((y1 - y0) * K)), Image.BILINEAR)
    st.alpha_composite(im, (0, int(y0 * K)))


def lerp3(a, b, k):
    return tuple(int(lerp(u, v, k)) for u, v in zip(a, b))


def Pt(cam, x, y, z):
    return cam.pt(np.array([x, y, z], float))


def ring(cam, cx, cz, rx, rz, y, n=48):
    return [Pt(cam, cx + rx * math.cos(2 * math.pi * i / n), y, cz + rz * math.sin(2 * math.pi * i / n)) for i in range(n)]


class Ov:
    """a transparent layer for everything translucent (drawing RGBA straight onto the frame would punch holes in it)"""

    def __init__(self, st):
        self.st = st
        self.im = Image.new("RGBA", st.size, (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def flush(self):
        self.st.alpha_composite(self.im)


_R = np.random.default_rng(9)
STARS = [(_R.uniform(0, W), _R.uniform(0, 520), _R.uniform(0.7, 2.2), _R.uniform(70, 210)) for _ in range(140)]


def stars(st, k=1.0):
    o = Ov(st)
    for x, y, r, al in STARS:
        ell(o.d, x, y, r, r, (220, 230, 255, int(al * k)))
    o.flush()


# ================================================================= STORY 1: PATIENCE vs RUSH (a river of stepping stones)
ST_X = [260.0 + 200 * i for i in range(5)]
BANK_L, BANK_R = 100.0, 1230.0
TOP_Y = 22.0
Z_R, Z_P = -45.0, 45.0
WALK_V = 170.0
HOP_T = (2.5, 3.1, 3.7)
HOP_X = (20.0, 260.0, 460.0, 660.0)
SLIP_T = 4.25
FALL_T = 4.75
TRIUMPH = 13.5          # story time of the payoff (video u = 8.0)


def _route():
    pts = [-100.0] + ST_X + [1340.0]
    segs, t = [], 2.6
    for a, b in zip(pts[:-1], pts[1:]):
        dur = abs(b - a) / WALK_V
        segs.append((t, t + dur, a, b))
        t += dur
        if b != pts[-1]:
            segs.append((t, t + 0.5, b, b))
            t += 0.5
    return segs, t


PAT_SEGS, PAT_END = _route()


def pat_pose(tau):
    z = Z_P
    if tau < PAT_SEGS[0][0]:
        return idle(tau, -100.0, z, TOP_Y)
    if tau >= PAT_END:
        return G.grounded(P3(JOY, 0.9 + ((tau - PAT_END) * 1.0) % 1.6, 1340.0, z, 0.0), TOP_Y)
    for t0, t1, a, b in PAT_SEGS:
        if tau < t1:
            if a == b:
                return idle(tau, a, z, TOP_Y)
            x = lerp(a, b, (tau - t0) / (t1 - t0))
            w = smooth(min((tau - t0) / 0.18, (t1 - tau) / 0.18, 1.0))
            return blend3(idle(tau, x, z, TOP_Y), walk_pose(x, z, x + 100.0, TOP_Y), w)
    return idle(tau, 1340.0, z, TOP_Y)


def rush_state(tau):
    """-> pose, in_water"""
    z = Z_R
    if tau < HOP_T[0]:
        return idle(tau, HOP_X[0], z, TOP_Y), False
    if tau < SLIP_T:
        i = max(j for j in range(3) if tau >= HOP_T[j])
        p = G.jump_pose(tau - HOP_T[i], 0.55, HOP_X[i], HOP_X[i + 1], TOP_Y, TOP_Y, 58.0)
        return G.shift(p, dz=z), False
    k = clamp((tau - SLIP_T) / 1.1)
    x = HOP_X[3] + 40 * smooth(k)
    p = P3(SLIP, lerp(2.7, 3.85, k), x, z, 0.0)
    y = TOP_Y - 6 - 165 * smooth(clamp((tau - FALL_T) / 0.45))
    p = G.grounded(p, y)
    if tau < SLIP_T + 1.3:
        return p, tau > FALL_T
    q = idle(tau, x, z, -128.0)
    q = hands_to(q, {"hl": (x - 6, q["head"][1] + 22, z), "hr": (x + 14, q["head"][1] + 26, z)})
    return blend3(p, q, smooth(clamp((tau - SLIP_T - 1.3) / 0.45))), True


def s1_camera(u):
    tau = warp(u, 2.0)
    rx = rush_state(tau)[0]["hip"][0]
    px = pat_pose(tau)["hip"][0]
    w = smooth(prog(tau, 4.6, 6.2))
    tx = lerp(rx + 110, px + 70, w)
    zoom = lerp(2.7, 2.5, w)
    if u > 8.0:
        k = smooth(prog(u, 8.0, 9.4))
        tx = lerp(tx, 1010.0, k)
        zoom = lerp(zoom, 1.45, k)
    return PCam((tx, 95.0, 0.0), 0.0, 0.07, 5000.0 / zoom, 5000.0, W, H, 0.6)


def s1_world(st, cam, tau, u):
    """a flat 2.5D side view: sky + moon, far ridges, a far shore, the river (a thin band of water and a cut-away front),
    two rock banks and five stepping stones"""
    d = ImageDraw.Draw(st)
    vgrad(st, (4, 6, 14), (24, 44, 70), 0, H * 0.55, 1.3)
    stars(st)
    mx, my = W * 0.26, H * 0.12
    glow_at(st, [(mx, my)], 460, (120, 190, 240), 70, blur=1.0)
    glow_at(st, [(mx, my)], 170, (210, 236, 250), 150, blur=0.8)
    ell(d, mx, my, 112, 112, (226, 240, 250, 255))
    for ox, oy, r in ((-30, -14, 20), (34, 18, 28), (6, 40, 14)):
        ell(d, mx + ox, my + oy, r, r, (200, 220, 236, 255))
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    px = cam.C[0]
    for layer, (col, amp, hh) in enumerate((((30, 46, 72), 150, 120), ((16, 26, 44), 90, 60))):
        pts = [(-20, hy + 8)]
        for xx in range(-20, W + 41, 16):
            wx = xx + px * 0.03 * (layer + 1)
            pts.append((xx, hy - hh - amp * (0.5 + 0.5 * math.sin(wx / (300.0 - 90 * layer) + layer * 2)) * 0.6))
        pts.append((W + 40, hy + 8))
        poly(d, pts, col + (255,))
    G.soften(st, 1.6)
    d = ImageDraw.Draw(st)
    zf, zb = -420.0, 800.0
    far = Pt(cam, 0, 0, zb)[1]
    poly(d, [(-10, hy), (W + 10, hy), (W + 10, far), (-10, far)], (10, 16, 26, 255))        # the far shore
    poly(d, [(-10, far - 6), (W + 10, far - 6), (W + 10, far + 2), (-10, far + 2)], (40, 70, 96, 255))
    # the water: a thin lit band, then the cut-away front (a dark teal block)
    nz = 8
    for j in range(nz):
        za, zb_ = lerp(zb, zf, j / nz), lerp(zb, zf, (j + 1) / nz)
        col = lerp3((34, 78, 104), (8, 30, 46), (j / nz) ** 0.8)
        poly(d, [Pt(cam, BANK_L - 30, 0, za), Pt(cam, BANK_R + 30, 0, za), Pt(cam, BANK_R + 30, 0, zb_ - 0.5), Pt(cam, BANK_L - 30, 0, zb_ - 0.5)], col + (255,))
    nf = 8
    for j in range(nf):
        ya, yb = lerp(0, -700, j / nf), lerp(0, -700, (j + 1) / nf)
        col = lerp3((8, 34, 52), (3, 10, 18), (j / nf) ** 0.8)
        poly(d, [Pt(cam, BANK_L - 30, ya, zf), Pt(cam, BANK_R + 30, ya, zf), Pt(cam, BANK_R + 30, yb - 0.5, zf), Pt(cam, BANK_L - 30, yb - 0.5, zf)], col + (255,))
    glow_at(st, [(mx, far + 60), (mx, far + 120)], 140, (130, 200, 240), 60, blur=1.0)
    # the two banks: dark rock with a cyan rim
    for x0, x1 in ((-30000.0, BANK_L), (BANK_R, 30000.0)):
        poly(d, [Pt(cam, x0, TOP_Y, zf), Pt(cam, x1, TOP_Y, zf), Pt(cam, x1, TOP_Y, zb), Pt(cam, x0, TOP_Y, zb)], (40, 48, 62, 255))
        poly(d, [Pt(cam, x0, TOP_Y, zf), Pt(cam, x1, TOP_Y, zf), Pt(cam, x1, -700, zf), Pt(cam, x0, -700, zf)], (16, 18, 28, 255))
    o = Ov(st)
    for x0, x1 in ((-30000.0, BANK_L), (BANK_R, 30000.0)):
        line(o.d, [Pt(cam, x0, TOP_Y, zf), Pt(cam, x1, TOP_Y, zf)], (110, 190, 235, 200), max(2, 5 * cam.scale_at(np.array([0, 0, 0]))))
    o.flush()
    d = ImageDraw.Draw(st)
    for xc in ST_X:                                              # stepping stones: a lit slab
        poly(d, ring(cam, xc, 0, 100, 80, TOP_Y - 4), (30, 36, 48, 255))
        poly(d, [Pt(cam, xc - 100, -6, -80), Pt(cam, xc + 100, -6, -80), Pt(cam, xc + 100, TOP_Y, -80), Pt(cam, xc - 100, TOP_Y, -80)], (60, 70, 90, 255))
        poly(d, [Pt(cam, xc - 100, -6, -80), Pt(cam, xc + 100, -6, -80), Pt(cam, xc + 100, 4, -80), Pt(cam, xc - 100, 4, -80)], (36, 44, 58, 255))
        poly(d, ring(cam, xc, 0, 100, 80, TOP_Y), (110, 126, 150, 255))
        poly(d, ring(cam, xc, 0, 84, 64, TOP_Y + 1), (130, 148, 172, 255))
    G.soften(st, 0.0) if False else None


def s1_fx(st, cam, tau, u):
    o = Ov(st)
    d = o.d
    for i, xc in enumerate(ST_X):
        for j in range(2):
            ph = (tau * 0.5 + j * 0.5 + i * 0.21) % 1.0
            line(d, ring(cam, xc, 0, 104 + 90 * ph, 84 + 120 * ph, 1.0, 36) + [Pt(cam, xc + 104 + 90 * ph, 1.0, 0)], (170, 220, 245, int(120 * (1 - ph))), max(2, 4 * cam.scale_at(np.array([xc, 0, 0]))))
    u_ = tau - FALL_T
    if 0 <= u_ < 1.3:
        x = HOP_X[3] + 36
        rng = np.random.default_rng(4)
        for _ in range(60):
            a = rng.uniform(0.35, math.pi - 0.35)
            v = rng.uniform(260, 700)
            qx = x + math.cos(a) * v * u_ * 0.7 * rng.choice([-1, 1])
            qy = math.sin(a) * v * u_ - 1300 * u_ * u_
            if qy < 0:
                continue
            c = Pt(cam, qx, qy, Z_R + rng.uniform(-30, 30))
            r = rng.uniform(2.5, 6.5) * cam.scale_at(np.array([qx, qy, 0]))
            ell(d, c[0], c[1], r, r, (210, 240, 255, int(240 * (1 - u_ / 1.3))))
        for j in range(3):
            ph = clamp(u_ / 1.3 - j * 0.12)
            line(d, ring(cam, x, Z_R, 40 + 260 * ph, 22 + 120 * ph, 1.2, 40) + [Pt(cam, x + 40 + 260 * ph, 1.2, Z_R)], (190, 230, 250, int(200 * (1 - ph))), max(2, 5 * cam.scale_at(np.array([x, 0, 0]))))
    o.flush()


def s1_frame(u, st):
    tau = warp(u, 2.0)
    cam = s1_camera(u)
    s1_world(st, cam, tau, u)
    ps = pat_pose(tau)
    rp, wet = rush_state(tau)
    cut = Pt(cam, rp["hip"][0], 2.0, Z_R)[1] if wet else None
    sp_r, sc = hero(st, cam, rp, cut=cut)
    s1_fx(st, cam, tau, u)
    sp_p, _ = hero(st, cam, ps)
    return cam, {"RUSH": sp_r["head"], "PATIENCE": sp_p["head"]}, tau


# ================================================================= STORY 2: DAILY vs BURST (two night tracks, split screen)
Z2 = 0.0
RUN0, FIN_U = 2.2, 9.8
V_D = 220.0
XF = V_D * (FIN_U - RUN0)
V_B, TAU_B = 520.0, 1.1
COLLAPSE_U = 5.6


def x_burst(u):
    t = clamp((u - RUN0), 0.0, COLLAPSE_U - RUN0)
    return V_B * TAU_B * (1 - math.exp(-t / TAU_B))


def x_daily(u):
    return V_D * clamp(u - RUN0, 0.0, FIN_U - RUN0) + 40 * smooth(clamp((u - FIN_U) / 0.8))


def daily_pose(u):
    x = x_daily(u)
    if u < RUN0:
        return idle(u, 0.0, Z2, 0.0)
    if u < FIN_U + 0.5:
        w = smooth(clamp((u - RUN0) / 0.3))
        return blend3(idle(u, x, Z2, 0.0), run_pose(x, Z2, x + 60, 0.0), w)
    k = smooth(clamp((u - FIN_U - 0.5) / 0.5))
    j = G.grounded(P3(JOY, 0.9 + ((u - FIN_U - 0.5) * 1.0) % 1.6, x, Z2, 0.0), 0.0)
    return blend3(run_pose(x, Z2, x + 60, 0.0), j, k)


def burst_pose(u):
    x = x_burst(u)
    if u < RUN0:
        return idle(u, 0.0, Z2, 0.0)
    r = blend3(idle(u, x, Z2, 0.0), run_pose(x, Z2, x + 60, 0.0), smooth(clamp((u - RUN0) / 0.3)))
    if u < 5.0:
        return r
    k = smooth(clamp((u - 5.0) / 1.1))
    g = G.grounded(P3(GETUP, 3.9, x, Z2, math.pi), 0.0)
    if u >= 6.3:
        w = smooth(clamp((u - 6.3) / 0.5))
        g2 = hands_to(g, {"hl": (g["head"][0] + 10, g["head"][1] + 12, Z2), "hr": (g["head"][0] - 8, g["head"][1] + 18, Z2)})
        g = blend3(g, g2, w)
    return blend3(r, g, k)


def _panel_cam(x, cyf):
    return PCam((x + 110.0, 105.0, 0.0), 0.0, 0.22, 3000.0 / 2.35, 3000.0, W, H, cyf)


def s2_panel(st, cam, u, x, tint, accent, fin):
    d = ImageDraw.Draw(st)
    vgrad(st, lerp3((6, 6, 10), tint, 0.25), lerp3((10, 10, 14), tint, 0.7), 0, H, 1.3)
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    o = Ov(st)
    for lx in (0.14, 0.5, 0.86):
        gx = W * lx - (x * 0.05) % 60
        poly(o.d, [(gx - 8, 0), (gx + 8, 0), (gx + 210, hy + 40), (gx - 210, hy + 40)], accent + (34,))
        glow_at(st, [(gx, 6)], 150, accent, 110, blur=1.0)
    o.flush()
    G.soften(st, 1.2)
    d = ImageDraw.Draw(st)
    poly(d, [(-10, hy + 6), (W + 10, hy + 6), (W + 10, hy - 54), (-10, hy - 30)], (8, 8, 12, 255))
    zs = [-700.0, -300.0, -120.0, 0.0, 140.0, 320.0, 700.0, 1600.0, 5000.0, 30000.0]
    for a, b in zip(zs[:-1], zs[1:]):
        k = clamp((math.log(max(a, -600) + 700) - 3.0) / 6.0)
        poly(d, [Pt(cam, -30000, 0, a), Pt(cam, 30000, 0, a), Pt(cam, 30000, 0, b + 0.5), Pt(cam, -30000, 0, b + 0.5)], lerp3((26, 28, 36), (44, 46, 60), k) + (255,))
    o = Ov(st)
    for zl in (-260.0, 0.0, 260.0):
        line(o.d, [Pt(cam, x - 3000, 0.5, zl), Pt(cam, x + 3000, 0.5, zl)], (230, 232, 240, 110), max(2, 5 * cam.scale_at(np.array([x, 0, zl]))))
    for xx in np.arange(math.floor((x - 900) / 150) * 150, x + 1500, 150):
        a, b = Pt(cam, xx, 0.5, -300), Pt(cam, xx, 0.5, 300)
        line(o.d, [a, b], (230, 232, 240, 60), max(1.5, 3 * cam.scale_at(np.array([xx, 0, 0]))))
    if fin:
        xb = XF + 80
        k = 1.0 - smooth(clamp((u - FIN_U) / 0.35))
        if k > 0:
            poly(o.d, [Pt(cam, xb, 0, -300), Pt(cam, xb, 0, 300), Pt(cam, xb, 330, 300), Pt(cam, xb, 330, -300)], accent + (int(70 * k),))
            line(o.d, [Pt(cam, xb, 150, -300), Pt(cam, xb, 150, 300)], accent + (int(255 * k),), max(3, 7 * cam.scale_at(np.array([xb, 0, 0]))))
        for zl in (-300, 300):
            line(o.d, [Pt(cam, xb, 0, zl), Pt(cam, xb, 340, zl)], (230, 232, 240, 255), max(3, 8 * cam.scale_at(np.array([xb, 0, 0]))))
    o.flush()
    if fin and u >= FIN_U:
        xb = XF + 80
        glow_at(st, [Pt(cam, xb, 150, 0)], 300 * cam.scale_at(np.array([xb, 0, 0])), accent, int(200 * max(0.0, 1 - (u - FIN_U) / 0.8)), blur=0.8)


def s2_frame(u, st):
    # two renders (one per panel), then stacked
    out = Image.new("RGBA", st.size, (0, 0, 0, 255))
    heads = {}
    for name, pose_fn, xfn, cyf, tint, accent, fin in (("BURST", burst_pose, x_burst, 0.31, (60, 14, 18), CRIM, False),
                                                       ("DAILY", daily_pose, x_daily, 0.80, (64, 40, 10), AMBER, True)):
        pan = Image.new("RGBA", st.size, (0, 0, 0, 255))
        x = xfn(u)
        cam = _panel_cam(x, cyf)
        s2_panel(pan, cam, u, x, tint, accent, fin)
        p = pose_fn(u)
        if name == "BURST" and u >= 5.0:
            for gk in (0.10, 0.20):
                pass
        elif name == "BURST" and RUN0 < u < 5.0:                # ghosted speed trails
            for g_, a_ in ((0.05, 0.45), (0.10, 0.25), (0.15, 0.12)):
                hero(pan, cam, burst_pose(u - g_), alpha=a_, outline=False)
        sp, sc = hero(pan, cam, p)
        heads[name] = sp["head"]
        # sparks / dust at the feet
        d = ImageDraw.Draw(pan)
        if name == "BURST" and 5.4 <= u < 6.4:
            for j in range(14):
                rng = np.random.default_rng(j)
                t_ = u - 5.4
                c = Pt(cam, x - 20 - rng.uniform(0, 120) * t_ * 2, 10 + rng.uniform(0, 60) * t_, Z2)
                ell(d, c[0], c[1], 6 * sc, 5 * sc, lerp3((120, 118, 128), (40, 42, 52), t_) + (255,))
        y0, y1 = (0, H // 2) if name == "BURST" else (H // 2, H)
        out.alpha_composite(pan.crop((0, y0 * K, W * K, y1 * K)), (0, y0 * K))
    d = ImageDraw.Draw(out)
    line(d, [(0, H / 2), (W, H / 2)], (230, 232, 240, 230), 5)
    return None, heads, warp(u, 1.0), out


# ================================================================= STORY 3: TODAY (one step a day into a dark cliff)
STEP_RUN, STEP_RISE, N_DAYS = 110.0, 50.0, 30
K3 = 4.0
P3_DAY = 22.0 / (N_DAYS - 1)                                 # story seconds per day in the fast-forward
ZH = 0.0
DIG_A, DIG_L, HITS = 3.52, 2.21, (0.2, 1.3)


def day_of(tau):
    """-> (day index, phase 0..1 inside the day)"""
    if tau < 2.5:
        return 0, tau / 2.5
    d = 1 + int((tau - 2.5) / P3_DAY)
    if d >= N_DAYS:
        return N_DAYS, 0.0
    return d, ((tau - 2.5) % P3_DAY) / P3_DAY


def tread_x(i):
    return STEP_RUN * i


def tread_y(i):
    return STEP_RISE * i


def dig_phase(tau):
    return tau if tau < 2.5 else 2.5 + (tau - 2.5) * 2.9


def slope_pose(p, tan):
    """feet lifted onto a slope with a two-bone IK"""
    q = dict(p)
    hx = p["hip"][0]
    for f, k in (("fl", "kl"), ("fr", "kr")):
        tgt = p[f] + np.array([0.0, tan * (p[f][0] - hx), 0.0])
        q[k], q[f] = G.ik2(p["hip"], p[k], p[f], tgt)
    return q


CARVE = 0.62


def hero3_pose(tau):
    d, ph = day_of(tau)
    summit_x = tread_x(N_DAYS) + 60.0
    if d >= N_DAYS:
        t = tau - (2.5 + (N_DAYS - 1) * P3_DAY)
        p = idle(tau, summit_x, ZH, tread_y(N_DAYS))
        k = smooth(clamp((t - 0.6) / 0.6))
        hips = (p["hip"][0] - 4, p["hip"][1] + 4)
        q = hands_to(p, {"hl": (hips[0] + 24, hips[1] + 6, ZH + 14), "hr": (hips[0] + 24, hips[1] + 6, ZH - 14)})
        return blend3(p, q, k)
    x0 = tread_x(d) + 24.0
    y0 = tread_y(d)
    if ph < CARVE:
        a = dig_phase(tau)
        p = G.loop(DIG, DIG_A, DIG_L, a, (x0, ZH), 0.0, 0.2)
        return G.grounded(p, y0)
    k = (ph - CARVE) / (1 - CARVE)
    x = lerp(x0, x0 + STEP_RUN, k)
    y = lerp(y0, y0 + STEP_RISE, k)
    p = walk_pose(x, ZH, (x - x0) + 40 * d, y)
    return G.grounded(slope_pose(p, STEP_RISE / STEP_RUN), y)


def hit_w(tau):
    d, ph = day_of(tau)
    if d >= N_DAYS or ph >= CARVE:
        return 0.0
    a = dig_phase(tau) % DIG_L
    w = 0.0
    for h in HITS:
        w = max(w, smooth(clamp((a - (h - 0.12)) / 0.12)) * (1 - smooth(clamp((a - (h + 0.22)) / 0.12))))
    return w


def pick_geom(tau, p):
    h = (p["hl"][:2] + p["hr"][:2]) / 2
    e = (p["el"][:2] + p["er"][:2]) / 2
    v = h - e
    v = v / max(1e-3, np.linalg.norm(v))
    L = 105.0
    w = hit_w(tau)
    if w > 0:
        d, _ = day_of(tau)
        tgt = np.array([tread_x(d) + 24.0 + 78.0, tread_y(d) + 2.0])
        a = tgt - h
        dist = np.linalg.norm(a)
        a = a / max(1e-3, dist)
        v = v * (1 - w) + a * w
        v = v / max(1e-3, np.linalg.norm(v))
        L = lerp(105.0, max(40.0, dist - 6), w)
    return h, h + v * L


def strike_times():
    """story times when the pick lands (for sparks and sound)"""
    out = []
    tau, dt = 0.0, 1 / 120
    prev = 0.0
    last = 0.0
    while tau < 2.5 + (N_DAYS - 1) * P3_DAY:
        w = hit_w(tau)
        if w > 0.9 and prev <= 0.9:
            out.append(tau)
        prev = w
        tau += dt
    return out


def s3_camera(u):
    tau = warp(u, K3)
    p = hero3_pose(tau)
    tx, ty = p["hip"][0] + 90, p["hip"][1] + 70
    zoom = 2.1
    if u > 8.0:
        k = smooth(prog(u, 8.0, 11.0))
        zoom = math.exp(lerp(math.log(2.1), math.log(0.27), k))
        tx = lerp(tx, 1750.0, k)
        ty = lerp(ty, 780.0, k)
    return PCam((tx, ty, 0.0), 0.0, 0.05, 3600.0 / zoom, 3600.0, W, H, 0.55), tau


def cliff_polys(n_carved):
    """the rock mass: the smooth slope above, the carved zig-zag staircase up to n_carved steps"""
    pts = [(tread_x(0) - 3000.0, -1500.0), (tread_x(0) - 3000.0, 0.0), (tread_x(0), 0.0)]
    for i in range(N_DAYS):
        if i < n_carved:
            pts += [(tread_x(i), tread_y(i)), (tread_x(i) + STEP_RUN, tread_y(i)), (tread_x(i) + STEP_RUN, tread_y(i + 1))]
        else:
            pts += [(tread_x(i), tread_y(i)), (tread_x(i + 1), tread_y(i + 1))]
    pts += [(tread_x(N_DAYS), tread_y(N_DAYS)), (tread_x(N_DAYS) + 1600.0, tread_y(N_DAYS)), (tread_x(N_DAYS) + 1600.0, -1500.0)]
    return pts


def s3_frame(u, st):
    cam, tau = s3_camera(u)
    dawn = smooth(prog(u, 7.6, 10.6))
    d = ImageDraw.Draw(st)
    vgrad(st, lerp3((4, 5, 12), (24, 22, 62), dawn), lerp3((18, 22, 34), (255, 168, 60), dawn), 0, H, 1.6)
    stars(st, 1 - dawn)
    sy = lerp(H * 0.56, H * 0.30, dawn)
    glow_at(st, [(W * 0.74, sy)], 520, (255, 200, 110), int(170 * dawn), blur=1.0)
    ell(d, W * 0.74, sy, 120 * dawn + 4, 120 * dawn + 4, (255, 236, 180, int(255 * dawn)))
    hy = cam.pt(np.array([0, 0, 40000.0]))[1]
    px = cam.C[0]
    for layer, (col, amp, hh) in enumerate((((30, 34, 54), 110, 90), ((18, 20, 32), 70, 40))):
        col = lerp3(col, (120, 70, 80), dawn * 0.7) if layer == 0 else lerp3(col, (60, 36, 40), dawn * 0.6)
        pts = [(-20, hy + 6)]
        for xx in range(-20, W + 41, 16):
            wx = xx + px * 0.03 * (layer + 1)
            pts.append((xx, hy - hh - amp * (0.5 + 0.5 * math.sin(wx / (300.0 - 90 * layer) + layer))))
        pts.append((W + 40, hy + 6))
        poly(d, pts, col + (255,))
    G.soften(st, 1.4)
    d = ImageDraw.Draw(st)
    day, ph = day_of(tau)
    n_carved = min(N_DAYS, day + (1 if (ph >= 0.55 and day < N_DAYS) else 0)) if day < N_DAYS else N_DAYS
    pts = [cam.pt(np.array([x, y, 0.0])) for x, y in cliff_polys(n_carved)]
    poly(d, pts, lerp3((40, 44, 58), (74, 56, 56), dawn * 0.6) + (255,))
    o = Ov(st)
    rim = lerp3((120, 150, 190), (255, 200, 110), dawn)
    for i in range(min(n_carved, N_DAYS)):
        line(o.d, [Pt(cam, tread_x(i), tread_y(i), 0), Pt(cam, tread_x(i) + STEP_RUN, tread_y(i), 0)], rim + (240,), max(2, 6 * cam.scale_at(np.array([tread_x(i), tread_y(i), 0]))))
    line(o.d, [Pt(cam, tread_x(n_carved), tread_y(n_carved), 0), Pt(cam, tread_x(N_DAYS), tread_y(N_DAYS), 0), Pt(cam, tread_x(N_DAYS) + 1600, tread_y(N_DAYS), 0)], lerp3((90, 110, 140), rim, 0.5) + (210,), max(2, 5 * cam.scale_at(np.array([0, 0, 0]))))
    rng = np.random.default_rng(7)
    for _ in range(170):
        x, y = rng.uniform(-1800, 3600), rng.uniform(-1000, 1700)
        if y < STEP_RISE / STEP_RUN * x - 60 or x > tread_x(N_DAYS):
            ln = rng.uniform(50, 190)
            line(o.d, [Pt(cam, x, y, 0), Pt(cam, x + ln, y + rng.uniform(-40, 40), 0)], (18, 20, 28, 200), max(1.5, 4 * cam.scale_at(np.array([x, y, 0]))))
    o.flush()
    d = ImageDraw.Draw(st)
    p = hero3_pose(tau)
    sp, sc = hero(st, cam, p)
    if hit_w(tau) > 0.01 or (day_of(tau)[0] < N_DAYS and day_of(tau)[1] < CARVE):
        h, tip = pick_geom(tau, p)
        a, b = cam.pt(np.array([h[0], h[1], ZH])), cam.pt(np.array([tip[0], tip[1], ZH]))
        line(d, [a, b], (20, 16, 14, 255), max(3, 17 * sc))
        line(d, [a, b], (150, 108, 70, 255), max(2, 10 * sc))
        v = np.array([b[0] - a[0], b[1] - a[1]])
        v = v / max(1e-3, np.linalg.norm(v))
        n = np.array([-v[1], v[0]])
        line(d, [(b[0] - n[0] * 36 * sc, b[1] - n[1] * 36 * sc), (b[0] + n[0] * 36 * sc, b[1] + n[1] * 36 * sc)], (20, 18, 20, 255), max(3, 15 * sc))
        line(d, [(b[0] - n[0] * 34 * sc, b[1] - n[1] * 34 * sc), (b[0] + n[0] * 34 * sc, b[1] + n[1] * 34 * sc)], (170, 176, 188, 255), max(2, 9 * sc))
    # sparks at every strike
    for t0 in STRIKES:
        e = tau - t0
        if 0 <= e < 0.22:
            dd, _ = day_of(t0)
            gx, gy = tread_x(dd) + 24 + 78, tread_y(dd) + 4
            c0 = Pt(cam, gx, gy, 0)
            glow_at(st, [c0], 70 * cam.scale_at(np.array([gx, gy, 0])), AMBER, int(230 * (1 - e / 0.22)), blur=0.6)
            r2 = np.random.default_rng(int(t0 * 100))
            for _ in range(16):
                a_ = r2.uniform(0.3, math.pi - 0.3)
                v_ = r2.uniform(150, 420)
                qx = gx + math.cos(a_) * v_ * e * r2.choice([-1, 1])
                qy = gy + math.sin(a_) * v_ * e - 900 * e * e
                c = Pt(cam, qx, qy, 0)
                rr = r2.uniform(1.5, 3.4) * cam.scale_at(np.array([qx, qy, 0]))
                ell(d, c[0], c[1], rr, rr, (255, 210, 120, int(255 * (1 - e / 0.22))))
    return cam, {"TODAY": sp["head"]}, tau


STRIKES = strike_times()


# ================================================================= the frame
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (0.55 + 0.5 * np.exp(-(((_xx - W / 2) / (W * 0.8)) ** 2 + ((_yy - H * 0.55) / (H * 0.62)) ** 2)))[..., None]


def scene(t):
    i, u, dur = which(t)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    if i == 0:
        cam, heads, tau = s1_frame(u, st)
    elif i == 1:
        _, heads, tau, st = s2_frame(u, st)
    else:
        cam, heads, tau = s3_frame(u, st)
    im = st.resize((W, H), Image.LANCZOS)
    a = np.asarray(im.convert("RGB"), np.float32) * VIG
    a = hq.bloom(np.clip(a, 0, 255).astype(np.uint8), 0.40, thr=175)
    return Image.fromarray(a).convert("RGBA"), heads, i, u, dur


def pill(im, cx, cy, text, col=(255, 255, 255), size=42):
    f = font(BOLD, size)
    d = ImageDraw.Draw(im)
    bb = d.textbbox((0, 0), text, font=f)
    w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 28
    x0 = clamp(cx - w / 2, 16, W - w - 16)
    d.rounded_rectangle((x0, cy - h / 2, x0 + w, cy + h / 2), 24, fill=(10, 10, 14, 225), outline=col + (255,), width=3)
    d.text((x0 + 20 - bb[0], cy - h / 2 + 14 - bb[1]), text, font=f, fill=(255, 255, 255, 255))


def label(im, x, y, text, col=(255, 255, 255), size=34):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    PW.spaced(ImageDraw.Draw(sh), x, y + 2, text, font(BOLD, size), (0, 0, 0, 230), 4)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    PW.spaced(ImageDraw.Draw(im), x, y, text, font(BOLD, size), col + (255,), 4)


def overlay(im, heads, i, u, dur):
    d = ImageDraw.Draw(im)
    if i == 0:
        tau = warp(u, 2.0)
        for nm in ("RUSH", "PATIENCE"):
            hx, hy = heads[nm]
            if 40 < hx < W - 40 and 120 < hy < H - 120 and not (nm == "RUSH" and tau > FALL_T + 0.3 and False):
                label(im, hx, hy - 100, nm, (255, 255, 255), 34)
        if 6.8 <= tau < 8.6:
            hx, hy = heads["PATIENCE"]
            pill(im, hx, hy - 190, "NOT YET.", (255, 255, 255))
        if tau >= 9.5 and tau < 11.0 and False:
            pass
    elif i == 1:
        for nm, (x, y0) in (("BURST", (60, 100)), ("DAILY", (60, 1012))):
            col = CRIM if nm == "BURST" else AMBER
            d.text((x, y0), nm, font=font(BOLD, 40), fill=(255, 255, 255, 255))
            bx0, bx1, by = 60, 620, y0 + 66
            d.rounded_rectangle((bx0, by, bx1, by + 14), 7, fill=(40, 42, 50, 220))
            frac = (x_burst(u) if nm == "BURST" else min(x_daily(u), XF)) / XF
            if frac > 0.004:
                d.rounded_rectangle((bx0, by, bx0 + (bx1 - bx0) * clamp(frac), by + 14), 7, fill=col + (255,))
            d.ellipse((bx1 - 7, by - 2, bx1 + 11, by + 16), outline=(255, 255, 255, 255), width=3)
        day = 1 + int(10 * clamp((u - 2.5) / 5.5)) if u < 8.0 else 10
        if u >= 2.5:
            pill(im, W / 2, H / 2, f"DAY {min(day, 10)}", (255, 255, 255), 40)
        if 5.9 <= u < 7.4:
            hx, hy = heads["BURST"]
            pill(im, hx, hy - 150, "TOO HARD.", CRIM, 38)
    else:
        day, ph = day_of(warp(u, K3))
        if u >= 0.0 and u < 8.4:
            hx, hy = heads["TODAY"]
            label(im, hx, hy - 100, "TODAY", (255, 255, 255), 34)
        shown = min(N_DAYS, day + 1) if day < N_DAYS else N_DAYS
        if u < 8.0:
            pill(im, W / 2, 160, f"DAY {shown}", (255, 255, 255), 42)
        if u > 9.2:
            al = smooth(prog(u, 9.2, 9.9))
            label(im, W / 2, 190, "ONE STEP A DAY.", (255, 214, 120), 62)
    # the black fade between the micro-stories
    f = 0.0
    if u < FADE:
        f = 1 - u / FADE if i > 0 else max(0.0, 1 - u / FADE)
    if u > dur - FADE and i < 2:
        f = (u - (dur - FADE)) / FADE
    if i == 2 and u > dur - FADE:
        f = (u - (dur - FADE)) / FADE
    if f > 0:
        im.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, int(255 * clamp(f)))))
    return im


def frame(t):
    ia, _, _, _, _ = scene(max(0.0, t - 1 / 120))
    ib, heads, i, u, dur = scene(t + 1 / 120)
    a = np.asarray(ia.convert("RGB"), np.float32)
    b = np.asarray(ib.convert("RGB"), np.float32)
    im = Image.fromarray(((a + b) / 2).astype(np.uint8)).convert("RGBA")
    im = overlay(im, heads, i, u, dur)
    return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


# ================================================================= sound
def audio():
    n = int(DUR * SR)
    out = np.zeros((n, 2))
    put(out, track(MUSIC, 0.0, DUR), 0.0, 0.6, fin=0.3, fout=1.4)
    tt = np.arange(n) / SR

    def burst(at, dur, lo, hi, g, seed):
        m = int(dur * SR)
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:m] * env(m, 0.003, dur * 0.85), at, g, 0.0)

    def thud(at, f=58, g=0.6, d=0.35):
        mix_in(out, tone(f, d + 0.1, (1, 2), a=0.002, d=d), at, g, 0.0)

    def v1(tau):
        return STARTS[0] + (2.5 + (tau - 2.5) / 2.0 if tau > 2.5 else tau)
    # story 1: hops, soft steps, the splash, the payoff
    for tau in (HOP_T[0] + 0.55, HOP_T[1] + 0.55, HOP_T[2] + 0.55):
        thud(v1(tau), 90, 0.35, 0.15)
    for t0, t1, a, b in PAT_SEGS:
        if a != b:
            thud(v1(t1), 74, 0.22, 0.12)
    burst(v1(FALL_T), 0.9, 200, 5000, 0.8, 11)
    thud(v1(FALL_T), 48, 0.8)
    thud(STARTS[0] + 8.0, 44, 0.9, 0.7)
    # story 2: the cadence, the collapse, the barrier
    t = RUN0
    while t < COLLAPSE_U:
        thud(STARTS[1] + t, 80, 0.16, 0.1)
        t += 0.55 * math.exp((t - RUN0) / (TAU_B * 1.7))
    t = RUN0
    while t < FIN_U:
        thud(STARTS[1] + t, 70, 0.12, 0.1)
        t += 0.62
    thud(STARTS[1] + COLLAPSE_U + 0.4, 46, 0.8, 0.5)
    burst(STARTS[1] + COLLAPSE_U + 0.4, 0.5, 100, 1200, 0.5, 21)
    burst(STARTS[1] + FIN_U, 0.6, 1500, 9000, 0.5, 22)
    thud(STARTS[1] + FIN_U, 44, 0.9, 0.7)
    # story 3: the chisel and the steps, the riser, the sunrise
    for t0 in STRIKES:
        at = STARTS[2] + (2.5 + (t0 - 2.5) / K3 if t0 > 2.5 else t0)
        burst(at, 0.12, 2500, 8000, 0.32, int(t0 * 50))
        thud(at, 120, 0.12, 0.08)
    burst(STARTS[2] + 8.0, 3.2, 300, 6000, 0.30, 31)
    thud(STARTS[2] + 8.2, 40, 0.9, 1.4)
    for a in STARTS[1:]:                                           # a soft swell into each fade
        burst(a - 0.5, 0.5, 100, 1800, 0.25, int(a))
    out *= np.clip((DUR - tt) / 1.2, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, "slowsteady"), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [0.5, 2.8, 4.6, 6.0, 8.2, 10.4,
                                                  12.2, 14.5, 16.8, 18.6, 20.4, 22.0,
                                                  23.6, 25.5, 27.0, 29.0, 31.0, 33.0]
        cols = 6
        rows = math.ceil(len(ts) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (tw * cols, th * rows))
        for j, t in enumerate(ts):
            sheet.paste(Image.fromarray(frame(t)).resize((tw, th), Image.LANCZOS), ((j % cols) * tw, (j // cols) * th))
        p = os.path.join(HERE, "slowsteady", "stills.png")
        sheet.save(p)
        print(p, "duration", DUR)
        return
    out = sys.argv[1]
    silent = "--silent" in sys.argv
    wav = out + ".wav"
    if not silent:
        write_wav(wav, audio())
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    cmd += ([] if silent else ["-i", wav])
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
    cmd += ([] if silent else ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest"])
    cmd += ["-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for b in pool.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    if not silent:
        os.remove(wav)
    print(out)
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), CC BY 4.0')


if __name__ == "__main__":
    main()
