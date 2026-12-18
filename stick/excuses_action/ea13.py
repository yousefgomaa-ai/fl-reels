#!/usr/bin/env python3
"""THE ESCALATOR STOPS (3D set) - 'Easy rides end. Built stairs stay.'   17 s, 60 fps, silent.

The same beats as ea12 (same rig, same timing) but the set is a real perspective 3D scene like the reference: a concrete hall with a blue
carpet, a concrete wall that is cut into glowing numbered steps, an escalator that fails and reverses. The stickmen are flat characters
standing in the 3D set. Swapped against the reference: the escalator is the far lane (upper-left), the stairs the near lane (lower-right).

  python3 ea13.py stills [t ...]  |  python3 ea13.py motion  |  python3 ea13.py render
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

import ea
import ea3
import ea12
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_out_cubic, lerp, hn, radial, col, text, text_w, rrect)
from ea3 import post

DUR = ea12.DUR
NF = ea12.NF
OUT_NAME = "escalator3d_60fps.mp4"
QA = "qa13"
DX, DY, N, M, TOP, XE, DELTA = ea12.DX, ea12.DY, ea12.N, ea12.M, ea12.TOP, ea12.XE, ea12.DELTA
V_HW, V_TAL = 0.0, 330.0                    # lane centres (the escalator is the FAR lane)
HW_W, ES_W = 98.0, 100.0
LIGHT = np.array([-0.35, -0.55, 0.75])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


# ===================================================================================================== a tiny perspective camera
class Cam:
    def __init__(self, target, dist, az=40.0, el=27.0, F=1750.0):
        a, e = math.radians(az), math.radians(el)
        self.f = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), -math.sin(e)])
        self.pos = np.array(target, float) - dist * self.f
        r = np.cross(self.f, np.array([0.0, 0.0, 1.0]))
        self.r = r / np.linalg.norm(r)
        self.up = np.cross(self.r, self.f)
        self.F = F

    def proj(self, p):
        d = np.asarray(p, float) - self.pos
        z = float(d @ self.f)
        z = max(z, 1.0)
        return (W / 2 + self.F * float(d @ self.r) / z, H / 2 - self.F * float(d @ self.up) / z, z)


def shade(base, n, amb=0.42, k=0.62):
    n = np.asarray(n, float)
    n = n / np.linalg.norm(n)
    i = amb + k * max(0.0, float(n @ LIGHT))
    return tuple(clamp(c * i, 0.0, 1.0) for c in base)


class Scene:
    def __init__(self, cam):
        self.cam = cam
        self.items = []

    def poly(self, pts, color, alpha=1.0, extra=None, depth=None):
        P = [self.cam.proj(p) for p in pts]
        d = depth if depth is not None else sum(q[2] for q in P) / len(P)

        def fn(ctx, P=P, color=color, alpha=alpha, extra=extra):
            ctx.new_path()
            ctx.move_to(P[0][0], P[0][1])
            for q in P[1:]:
                ctx.line_to(q[0], q[1])
            ctx.close_path()
            ctx.set_source_rgba(*color, alpha)
            if extra:
                ctx.fill_preserve()
                ctx.save()
                ctx.clip()
                extra(ctx, P)
                ctx.restore()
            else:
                ctx.fill()
        self.items.append((d, fn))

    def line(self, a, b, color, width, alpha=1.0, add=False):
        pa, pb = self.cam.proj(a), self.cam.proj(b)
        d = (pa[2] + pb[2]) / 2
        w = width * self.cam.F / d

        def fn(ctx):
            ctx.save()
            if add:
                ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(*color, alpha)
            ctx.set_line_width(max(1.0, w))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(pa[0], pa[1])
            ctx.line_to(pb[0], pb[1])
            ctx.stroke()
            ctx.restore()
        self.items.append((d, fn))

    def glow(self, p, radius, rgb, a):
        q = self.cam.proj(p)
        r = radius * self.cam.F / q[2]

        def fn(ctx):
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (q[0], q[1]), r, rgb, a)
            ctx.restore()
        self.items.append((q[2] - 1.0, fn))

    def box(self, u0, u1, v0, v1, h0, h1, base, faces=("t", "n", "e"), extra=None):
        """faces visible from the camera: t = top, n = near (-v), e = end (-u)"""
        if "t" in faces:
            self.poly([(u0, v0, h1), (u1, v0, h1), (u1, v1, h1), (u0, v1, h1)], shade(base, (0, 0, 1)), extra=extra)
        if "n" in faces:
            self.poly([(u0, v0, h0), (u1, v0, h0), (u1, v0, h1), (u0, v0, h1)], shade(base, (0, -1, 0)), extra=extra)
        if "e" in faces:
            self.poly([(u0, v0, h0), (u0, v1, h0), (u0, v1, h1), (u0, v0, h1)], shade(base, (-1, 0, 0)), extra=extra)

    def draw(self, ctx):
        for d, fn in sorted(self.items, key=lambda it: -it[0]):
            fn(ctx)


def concrete(seed, dark=0.10):
    def fn(ctx, P):
        xs = [q[0] for q in P]
        ys = [q[1] for q in P]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        for q in range(18):
            ctx.set_source_rgba(0, 0, 0, dark * (0.4 + hn(q + seed)))
            ctx.arc(lerp(x0, x1, hn(q * 3 + seed)), lerp(y0, y1, hn(q * 5 + seed + 1)), (x1 - x0) * (0.03 + 0.07 * hn(q + seed + 7)), 0, 2 * math.pi)
            ctx.fill()
    return fn


# ===================================================================================================== the set
def build_scene(t, cam, dT=3000.0):
    S = Scene(cam)
    # floor: a big blue-grey carpet
    S.poly([(-1500, -1300, 0), (2600, -1300, 0), (2600, 1300, 0), (-1500, 1300, 0)], (0.13, 0.165, 0.27), depth=9000.0)
    # the back wall of the hall: vertical concrete panels, and a left wall
    for k in range(-8, 18):
        u0 = k * 150.0
        sh = 0.17 + 0.08 * hn(k + 3)
        S.poly([(u0, 640, 0), (u0 + 148, 640, 0), (u0 + 148, 640, 2600), (u0, 640, 2600)], (sh, sh * 1.02, sh * 1.06), depth=8000.0 - u0 * 0.01)
    for k in range(-6, 12):
        v0 = k * 150.0
        sh = 0.14 + 0.07 * hn(k + 11)
        S.poly([(-1000, v0, 0), (-1000, v0 + 148, 0), (-1000, v0 + 148, 2600), (-1000, v0, 2600)], (sh, sh * 1.02, sh * 1.06), depth=8100.0)
    # the upper platform: a big concrete block the stairs and the escalator both reach
    S.box(XE, 2400, -420, 640, 0, -TOP, (0.40, 0.40, 0.41), faces=("t", "n", "e"), extra=concrete(5, 0.10))
    ex_ = XE + 300.0                                                                      # an EXIT sign above the goal
    S.poly([(XE + 60, 560, -TOP + 360), (XE + 300, 560, -TOP + 360), (XE + 300, 560, -TOP + 430), (XE + 60, 560, -TOP + 430)], (0.02, 0.18, 0.08), depth=7000.0)
    S.glow((XE + 180, 540, -TOP + 395), 150, (70, 255, 140), 0.45)
    # ------------------------------------------------------------------ the stairs (NEAR lane)
    z0 = (V_HW - HW_W)
    z1 = (V_HW + HW_W)
    S.poly([(0, z0, 0), (XE, z0, -TOP), (XE, z0, -TOP - 56), (86, z0, 0)], (0.16, 0.17, 0.19), extra=concrete(9, 0.12))
    for pu in (230.0, 560.0):
        hh = pu * M - 56
        S.box(pu - 18, pu + 18, V_HW - 50, V_HW + 50, 0, hh, (0.12, 0.12, 0.14), faces=("n", "e"))
    for k in range(1, N + 1):
        age = t - ea12.strike_t(k - 1)
        if age < 0:
            continue
        a = ease_out_cubic(clamp(age / 0.35))
        hk = k * DY - (1 - a) * 40.0
        u0, u1 = k * DX, (k + 1) * DX
        top = (0.85, 0.74, 0.55)
        hot = 1.0 + 0.8 * max(0.0, 1 - age / 0.8)
        S.poly([(u0, z0, hk), (u1, z0, hk), (u1, z1, hk), (u0, z1, hk)], tuple(clamp(c * 0.9 * (0.85 + 0.15 * hot), 0, 1) for c in top), alpha=a)
        S.poly([(u0, z0, hk - DY), (u0, z1, hk - DY), (u0, z1, hk), (u0, z0, hk)], (0.34, 0.27, 0.20), alpha=a)
        S.poly([(u0, z0, hk - DY), (u1, z0, hk - DY), (u1, z0, hk), (u0, z0, hk)], (0.26, 0.21, 0.17), alpha=a)
        S.line((u0, z0, hk), (u1, z0, hk), (1.0, 0.86, 0.5), 3.0, 0.95 * a, add=True)
        S.line((u0, z0, hk), (u0, z1, hk), (1.0, 0.86, 0.5), 2.4, 0.70 * a, add=True)
        S.glow(((u0 + u1) / 2, V_HW, hk + 6), 70, (255, 205, 110), 0.30 * hot * a)
        q = cam.proj((u0 + 4, z0, hk - DY * 0.45))
        sc = cam.F / q[2]

        def num(ctx, q=q, sc=sc, k=k, a=a):
            text(ctx, str(k), q[0] + 12 * sc, q[1], 14 * sc * 1.2, (60, 42, 28), 0.85 * a, face="mono", stroke=False)
        S.items.append((q[2] - 0.5, num))
    # ------------------------------------------------------------------ the escalator (FAR lane): a real one
    e0, e1 = V_TAL - ES_W, V_TAL + ES_W
    red = ea12.esc_state(t)
    off = ea12.esc_x(t) + DELTA
    st = (1.0, 0.18, 0.12) if red else (0.30, 1.0, 0.55)
    blink = (0.55 + 0.45 * math.sin(t * 9.0)) if red and t < 10.0 else 1.0
    dFAR, dNEAR = dT + 14.0, dT - 14.0                                                # far parts behind TALENT, near parts in front of him
    TH = 78.0                                                                         # truss depth under the treads
    SK = 34.0                                                                         # black skirt beside the treads
    GL = 98.0                                                                         # glass balustrade height

    def slope(u):
        return u * M

    # the truss body (near side), a glossy black steel box with a thin light line
    S.poly([(0, e0, 0), (XE, e0, -TOP), (XE, e0, -TOP - TH), (TH / M * 0 + 119, e0, 0)], (0.06, 0.065, 0.08), depth=dNEAR + 2.0)
    S.line((0, e0, -4), (XE, e0, -TOP - 4), (0.55, 0.62, 0.72), 1.6, 0.55)
    # the far side body, behind the treads
    S.poly([(0, e1, 0), (XE, e1, -TOP), (XE, e1, -TOP - TH), (119, e1, 0)], (0.04, 0.045, 0.06), depth=dFAR + 6.0)
    # comb plates (yellow) at the foot and at the head, flat landings
    S.poly([(-70, e0, 1), (0, e0, 1), (0, e1, 1), (-70, e1, 1)], (0.34, 0.31, 0.22), depth=dFAR + 4.0)
    S.poly([(XE, e0, -TOP + 1), (XE + 70, e0, -TOP + 1), (XE + 70, e1, -TOP + 1), (XE, e1, -TOP + 1)], (0.34, 0.31, 0.22), depth=dFAR + 4.0)
    for (ua, hh) in ((-6, 2.0), (XE + 6, -TOP + 2.0)):
        S.line((ua, e0, hh), (ua, e1, hh), (1.0, 0.82, 0.25), 4.0, 0.95)
    # the treads travelling with the belt: ridged tops, a dark riser lip and the yellow edge
    ph = off % DX
    for k in range(-1, int(XE / DX) + 2):
        ua = k * DX + ph
        ub = ua + DX - 5
        if ua < 0 or ub > XE:
            continue
        lt = 0.34 if k % 2 == 0 else 0.26
        S.poly([(ua, e0 + 8, slope(ua)), (ub, e0 + 8, slope(ub)), (ub, e1 - 8, slope(ub)), (ua, e1 - 8, slope(ua))], (lt, lt * 1.04, lt * 1.12), depth=dFAR)
        S.poly([(ua, e0 + 8, slope(ua) - 14), (ua, e1 - 8, slope(ua) - 14), (ua, e1 - 8, slope(ua)), (ua, e0 + 8, slope(ua))], (0.07, 0.07, 0.09), depth=dFAR - 0.5)
        S.line((ua, e0 + 8, slope(ua)), (ua, e1 - 8, slope(ua)), (1.0, 0.82, 0.25), 3.4, 0.95)
        for gi in range(1, 6):                                                        # grooves along the travel direction
            vv = e0 + 8 + (e1 - e0 - 16) * gi / 6.0
            S.line((ua + 4, vv, slope(ua + 4)), (ub - 2, vv, slope(ub - 2)), (0.05, 0.05, 0.07), 1.4, 0.7)
    # the glass balustrades with their frames (far one behind TALENT, near one in front of him)
    for (vv, dd, a_) in ((e1, dFAR - 1.0, 0.12), (e0, dNEAR, 0.16)):
        S.poly([(0, vv, 0), (XE, vv, -TOP), (XE, vv, -TOP + GL), (0, vv, GL)], (0.55, 0.75, 0.92), alpha=a_, depth=dd)
        for pu in range(0, int(XE) + 1, 104):
            S.line((pu, vv, slope(pu)), (pu, vv, slope(pu) + GL), (0.62, 0.7, 0.8), 1.6, 0.55 if vv == e0 else 0.35)
        S.line((0, vv, slope(0) + SK), (XE, vv, slope(XE) + SK), (0.05, 0.05, 0.06), 6.0, 1.0)
        S.line((0, vv, slope(0) + 1), (XE, vv, slope(XE) + 1), (0.02, 0.02, 0.03), 3.0, 1.0)
    # the status light strip on the near skirt (green while it runs, red when it fails)
    S.line((0, e0, slope(0) + 16), (XE, e0, slope(XE) + 16), st, 4.2, 0.95 * blink, add=True)
    S.line((0, e0, slope(0) + 16), (XE, e0, slope(XE) + 16), st, 12.0, 0.14 * blink, add=True)
    # the handrails: thick rubber, curling down at both ends, with a highlight sliding along them
    for (vv, dd) in ((e1, dFAR - 2.0), (e0, dNEAR - 1.0)):
        pts = []
        for k_ in range(0, 9):                                                         # the foot curl
            uu = -64.0 + k_ * 8.0
            pts.append((uu, vv, GL + 6 - 0.9 * max(0.0, -uu) * 0.7 - (64.0 + uu) * -0.0 * 0))
        pts = [(-64.0 + 8.0 * k_, vv, slope(0) + GL - 38.0 * (1 - (k_ / 8.0)) ** 2) for k_ in range(0, 9)]
        pts += [(u_, vv, slope(u_) + GL) for u_ in range(8, int(XE), 64)]
        pts += [(XE + 8.0 * k_, vv, slope(XE) + GL - 38.0 * (k_ / 8.0) ** 2) for k_ in range(0, 9)]
        for p0_, p1_ in zip(pts, pts[1:]):
            S.line(p0_, p1_, (0.02, 0.02, 0.03), 11.0, 1.0)
        for p0_, p1_ in zip(pts, pts[1:]):
            S.line((p0_[0], p0_[1], p0_[2] + 3), (p1_[0], p1_[1], p1_[2] + 3), (0.4, 0.45, 0.52), 1.8, 0.5)
        for q_ in range(7):
            ua = ((q_ * 140.0 + off) % XE)
            S.line((ua, vv, slope(ua) + GL + 3), (ua + 26, vv, slope(ua + 26) + GL + 3), (0.9, 0.95, 1.0), 2.4, 0.6)
    # a pillar holding the middle of it, and the lights at its foot and head
    S.box(XE * 0.5 - 22, XE * 0.5 + 22, V_TAL - 26, V_TAL + 26, 0, slope(XE * 0.5) - TH, (0.07, 0.07, 0.09), faces=("n", "e"))
    S.glow((-30, V_TAL, 12), 230, tuple(int(c * 255) for c in st), (0.55 if red else 0.40) * (0.7 + 0.3 * blink))
    if red and t < 15.0:
        S.glow((XE + 20, V_TAL, -TOP + 110), 170, (255, 40, 30), 0.55 * (0.5 + 0.5 * math.sin(t * 8.0)))
    S.glow((300, V_HW - 200, 2), 520, (120, 160, 255), 0.16)
    S.glow((XE * 0.6, V_TAL, 2), 500, (120, 160, 255), 0.10)
    # warm light from above on the wall + the stairs
    S.glow((XE * 0.35, V_HW, 500), 420, (255, 214, 150), 0.10)
    # ------------------------------------------------------------------ the concrete wall that is cut into steps
    c = ea12.step_c(t)
    cw = min(c, float(N))
    hgt = 70.0 + 450.0 * (1.0 - clamp(c / (N + 1.0))) ** 1.15
    ln = 120.0 + 170.0 * (1.0 - clamp(c / (N + 1.0)))
    xw = ea12.PEL0X + 138.0 + DX * cw
    last = ea12.strike_t(N + 1)
    if t < last + 0.05:
        b0 = xw * M if xw < XE else -TOP
        u1w = xw + ln
        b1 = u1w * M if u1w < XE else -TOP
        top_h = b0 + hgt
        vw0, vw1 = V_HW - 62, V_HW + 62

        def stones(ctx, P):
            xs = [p[0] for p in P]
            ys = [p[1] for p in P]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            ctx.set_line_width(1.5)
            rows = max(2, int((y1 - y0) / 26))
            for r_ in range(rows):
                for c_ in range(3):
                    g_ = 0.30 + 0.30 * hn(r_ * 3 + c_ + int(c) * 5)
                    ctx.set_source_rgba(g_, g_ * 0.92, g_ * 0.78, 1.0)
                    ctx.rectangle(lerp(x0, x1, c_ / 3.0) + 1, lerp(y0, y1, r_ / rows) + 1, (x1 - x0) / 3 - 2, (y1 - y0) / rows - 2)
                    ctx.fill()
        S.poly([(xw, vw0, b0), (xw, vw1, b0), (xw, vw1, top_h), (xw, vw0, top_h)], (0.45, 0.40, 0.34), extra=stones)
        S.poly([(xw, vw0, b0), (u1w, vw0, b1), (u1w, vw0, top_h), (xw, vw0, top_h)], shade((0.56, 0.56, 0.54), (0, -1, 0)), extra=concrete(21, 0.16))
        S.poly([(xw, vw0, top_h), (u1w, vw0, top_h), (u1w, vw1, top_h), (xw, vw1, top_h)], shade((0.62, 0.62, 0.6), (0, 0, 1)), extra=concrete(31, 0.10))
    return S


# ===================================================================================================== characters in the set
def char_matrix(cam, u, v, h):
    """screen position of a world point, plus the screen basis of the lane's +u axis and +h axis (for a flat character)"""
    p0 = cam.proj((u, v, h))
    pu = cam.proj((u + 10.0, v, h))
    ph = cam.proj((u, v, h + 10.0))
    return p0, ((pu[0] - p0[0]) / 10.0, (pu[1] - p0[1]) / 10.0), ((ph[0] - p0[0]) / 10.0, (ph[1] - p0[1]) / 10.0)


def add_character(S, ctx_holder, pose, who, u_off, v, t, grip=None):
    cam = S.cam
    px, py = pose["pelvis"]
    u, h = px + u_off, -py
    p0, bu, bh = char_matrix(cam, u, v, h)
    m = cairo.Matrix(xx=bu[0], yx=bu[1], xy=-bh[0], yy=-bh[1])
    info = {}

    def fn(ctx):
        # a soft contact shadow on the step or the floor
        fx = max(pose["fL"][0], pose["fR"][0]) + u_off
        fh = -max(pose["fL"][1], pose["fR"][1])
        sp = cam.proj((fx, v, fh))
        sc = cam.F / sp[2]
        ctx.save()
        ctx.translate(sp[0], sp[1])
        ctx.scale(1.0, 0.32)
        radial(ctx, (0, 0), 60 * sc, (0, 0, 0), 0.45, op=cairo.OPERATOR_OVER)
        ctx.restore()
        ctx.save()
        ctx.translate(p0[0], p0[1])
        ctx.transform(m)
        ctx.translate(-px, -py)
        radial(ctx, (px + 20, py - 30), 130, (230, 240, 255) if who == "E" else (255, 215, 160), 0.10)
        parts = ea.draw_char(ctx, pose, who, t)
        if grip is not None:
            ea12.draw_hammer(ctx, grip)
        ctx.restore()
        hx, hy = parts["head"]
        info["head"] = (p0[0] + m.transform_point(hx - px, hy - py)[0], p0[1] + m.transform_point(hx - px, hy - py)[1])
    S.items.append((p0[2] - 3.0, fn))
    return info


def debris3d(S, t):
    cam = S.cam
    for i in range(0, N + 2):
        ts = ea12.strike_t(i)
        age = t - ts
        if not (0 <= age < 1.0):
            continue
        cw = min(float(i), float(N))
        xw = ea12.PEL0X + 138.0 + DX * cw
        b0 = xw * M if xw < XE else -TOP
        n = 26 if i == N + 1 else 12
        for q in range(n):
            vu = -(30 + 200 * hn(q + i * 7))
            vv = (hn(q * 7 + i) - 0.5) * 260
            vh = 160 + 320 * hn(q * 3 + i * 11)
            u = xw + 10 + vu * age
            v = V_HW + (hn(q + 3) - 0.5) * 80 + vv * age
            h = b0 + 40 + 40 * hn(q + 5) + vh * age - 0.5 * 1000 * age * age
            if h < 0:
                continue
            p = cam.proj((u, v, h))
            sz = (9 + 17 * hn(q + i)) * cam.F / p[2]
            g_ = 0.40 + 0.35 * hn(q + 9)

            def fn(ctx, p=p, sz=sz, g_=g_, age=age, q=q):
                ctx.save()
                ctx.translate(p[0], p[1])
                ctx.rotate(age * (4 + 8 * hn(q + 2)) * (1 if q % 2 else -1))
                ctx.set_source_rgba(g_, g_, g_ * 0.95, 1.0 - age)
                ctx.rectangle(-sz / 2, -sz / 2, sz, sz * 0.8)
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - age))
                ctx.rectangle(-sz / 2, -sz / 2, sz, max(1.5, sz * 0.12))
                ctx.fill()
                ctx.restore()
            S.items.append((p[2] - 6.0, fn))
        if age < 0.5:
            q0 = cam.proj((xw, V_HW, b0 + 50))
            r_ = (18 + 160 * age / 0.5) * cam.F / q0[2]

            def ring(ctx, q0=q0, r_=r_, age=age):
                ctx.save()
                ctx.set_source_rgba(1.0, 0.95, 0.8, 0.9 * (1 - age / 0.5))
                ctx.set_line_width(4 * (1 - age / 0.5))
                ctx.save()
                ctx.translate(q0[0], q0[1])
                ctx.scale(1.0, 0.62)
                ctx.arc(0, 0, r_, 0, 2 * math.pi)
                ctx.restore()
                ctx.stroke()
                ctx.set_operator(cairo.OPERATOR_ADD)
                radial(ctx, (q0[0], q0[1]), 130 * cam.F / q0[2], ea12.GOLD2, 0.9 * (1 - age / 0.35) if age < 0.35 else 0.0)
                ctx.restore()
            S.items.append((q0[2] - 7.0, ring))
        q1 = cam.proj((xw, V_HW, b0 + 50))
        rr = (26 + 60 * age) * cam.F / q1[2]

        def puff(ctx, q1=q1, rr=rr, age=age):
            ctx.set_source_rgba(0.75, 0.75, 0.72, 0.30 * (1 - age))
            ctx.arc(q1[0], q1[1], rr, 0, 2 * math.pi)
            ctx.fill()
        S.items.append((q1[2] - 6.5, puff))


# ===================================================================================================== camera + frame
def world_of(pose, u_off, v):
    return np.array([pose["pelvis"][0] + u_off, v, -pose["pelvis"][1]])


def cam_of(t, pa, pt):
    A = world_of(pa, 0.0, V_HW)
    T = world_of(pt, DELTA, V_TAL)
    tgt = T * 0.40 + A * 0.60 + np.array([0.0, 0.0, 100.0])
    base = Cam(tgt, 1400.0)
    sep = A - T
    sx = abs(float(sep @ base.r))
    sy = abs(float(sep @ base.up))
    depth = max(1050.0, base.F * (sx + 330.0) / 900.0, base.F * (sy + 330.0) / 1500.0)
    k = smoothstep((t - 15.5) / 1.4)
    tgt2 = np.array([lerp(tgt[0], 470.0, k), lerp(tgt[1], 90.0, k), lerp(tgt[2], 260.0, k)])
    return Cam(tgt2, lerp(depth, 2050.0, k))


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    pa, grip = ea12.hero_pose(t)
    pt = ea12.talent_pose(t)
    cam = cam_of(t, pa, pt)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.02, 0.02, 0.03)
    g.add_color_stop_rgb(1, 0.05, 0.06, 0.09)
    ctx.set_source(g)
    ctx.paint()
    dT = cam.proj(world_of(pt, DELTA, V_TAL))[2]
    S = build_scene(t, cam, dT)
    info_t = add_character(S, None, pt, "E", DELTA, V_TAL, t)
    info_a = add_character(S, None, pa, "A", 0.0, V_HW, t, grip=grip)
    debris3d(S, t)
    S.draw(ctx)
    # a darker corner glow like the reference
    radial(ctx, (W * 0.15, H * 0.05), 900, (0, 0, 0), 0.0)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    for nm, inf in (("TALENT", info_t), ("HARD WORK", info_a)):
        if "head" in inf:
            sx, sy = inf["head"]
            if 40 < sx < W - 40 and 150 < sy < H - 160:
                text(c2, nm, sx, sy - 36, 24, CREAM, 0.92, face="mono", track=5)
    n = ea12.built(t)
    a = smoothstep(prog(t, 0.1, 0.5))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "STEP", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{n}", 84, 242, 84, CREAM if n >= N else (255, 205, 110), a, anchor="l", face="mono")
    text(c2, f"/{N}", 84 + text_w(c2, f"{n}", 84, "mono") + 10, 242, 34, SAND, 0.9 * a, anchor="l", face="mono", track=4, stroke=False)
    if t > 14.3:
        ea3.old_lines(c2, "EASY RIDES END.", "BUILT STAIRS STAY.", ease_out_cubic(prog(t, 14.3, 14.8)), ease_out_cubic(prog(t, 15.5, 16.0)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts13", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts13"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.1, 1.4, 3.5, 6.0, 8.5, 10.3, 12.0, 13.8, 14.8, 15.6, 16.2, 16.8]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, QA, f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, QA, "contact_sheet.png"), sheet)
        print(f"{QA}/contact_sheet.png")
    elif mode == "motion":
        ea12.motion_report()
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts13", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
