#!/usr/bin/env python3
"""THE HEAVY BAG - 'You are not slow. You are carrying too much.'  One hero in a red scarf climbs a snow mountain under a huge pack.
Three stone weights (DOUBT, COMPARISON, REGRET) are lashed to it. At each camp he cuts one loose, it rolls back down the slope, and he climbs
lighter and faster. 25 s, 60 fps, silent.

  python3 ea9.py stills [t ...]  |  python3 ea9.py motion  |  python3 ea9.py render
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
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post, marker_words
from ea4 import flat_gait, blend_pose, clamp_reach, pw_keys

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "heavybag_60fps.mp4"
QA = "qa9"

# ---- the mountain path: (x_from, x_to, slope)
SEG = [(-3000.0, 430.0, 0.20), (430.0, 700.0, 0.0), (700.0, 1230.0, 0.28), (1230.0, 1500.0, 0.0), (1500.0, 2150.0, 0.36), (2150.0, 2450.0, 0.0),
       (2450.0, 2900.0, 0.10), (2900.0, 6000.0, 0.0)]
X0 = -120.0
SL = 62.0
# camps: (arrive and stop, resume, the moment the rope is cut)
HOLDS = [(5.5, 7.0, 5.9), (11.5, 13.0, 11.9), (17.3, 18.9, 17.7)]
XK = [(0.0, X0), (5.0, 430.0), (5.5, 560.0), (7.0, 560.0), (7.6, 700.0), (11.0, 1230.0), (11.5, 1360.0), (13.0, 1360.0), (13.6, 1500.0), (16.8, 2150.0), (17.3, 2280.0),
      (18.9, 2280.0), (21.4, 2900.0), (30.0, 2900.0)]
T_END = 21.4
ITEMS = [("DOUBT", 88.0), ("COMPARISON", 26.0), ("REGRET", -36.0)]                    # name, slot along the back
R_ITEM = 40.0


def ground_at(x):
    y = 0.0
    for a, b, m in SEG:
        if x <= a:
            break
        y -= m * (min(x, b) - a)
        if x < b:
            break
    return y


def xh(t):
    return pw_keys(XK, t)


def weight(t):
    w = 90.0
    for _, _, ts in HOLDS:
        w -= 30.0 * smoothstep((t - ts) / 0.35)
    return w


def walk_pose(t):
    w = weight(t)
    run = t > HOLDS[2][1]
    lean = 0.14 + 0.42 * w / 90.0
    p = flat_gait(X0, 0.0, (xh(t) - X0) / SL, SL, t, hip=64.0 if run else 60.0, lift=26.0 if run else 18.0, lean=lean, ysw=ground_at)
    p["arms"] = "hang" if w > 45 else "swing"
    return clamp_reach(p, 78.0)


def camp_pose(i, t):
    t0, t1, ts = HOLDS[i]
    x = xh(t0)
    k = smoothstep((t - ts) / 0.35)
    lean = lerp(0.56 - 0.14 * i, -0.10, k)
    if t > ts + 0.9:
        lean = lerp(-0.10, 0.12, smoothstep((t - ts - 0.9) / 0.5))
    p = stand_pose(x, ground_at(x), lean, "hang" if t < ts else "shrug", math.sin(t * (14 if t < ts else 6)))
    return p


def hero_pose(t):
    if t >= T_END - 0.2:
        x = xh(T_END)
        up = stand_pose(x, ground_at(x), math.radians(-6), "victory", math.sin(t * 7))
        return blend_pose(walk_pose(T_END - 0.2), up, smoothstep((t - (T_END - 0.2)) / 0.5), planted=(t > T_END + 0.35))
    for i, (t0, t1, ts) in enumerate(HOLDS):
        a, b = t0 - 0.25, t1 + 0.4
        if a <= t < b:
            k = min(smoothstep((t - a) / 0.45), 1.0 - smoothstep((t - t1) / 0.4))
            st = camp_pose(i, t)
            if k >= 0.999:
                return st
            return blend_pose(walk_pose(t), st, k, planted=False)
    return walk_pose(t)


def hero_real(t):
    p = hero_pose(t)
    return p["pelvis"]


# ---- the pack
def torso_frame(pose):
    ang = pose["lean"]
    up = (math.sin(ang), -math.cos(ang))
    back = (-math.cos(ang), -math.sin(ang))
    return pose["pelvis"], up, back


def at(frame, u, v):
    pel, up, back = frame
    return (pel[0] + up[0] * u + back[0] * v, pel[1] + up[1] * u + back[1] * v)


def bag_scale(t):
    return 0.40 + 0.60 * weight(t) / 90.0


def item_pos(i, pose, t):
    fr = torso_frame(pose)
    B = bag_scale(t)
    sway = 3.0 * math.sin(t * 5.0 + i)
    return at(fr, ITEMS[i][1], 22.0 + 56.0 * B + R_ITEM * 0.85 + sway)


def draw_rock(ctx, name, r, seed, ang, glow=0.0):
    pts = []
    n = 9
    for j in range(n):
        a = 2 * math.pi * j / n + 0.3
        rr = r * (0.86 + 0.28 * hn(seed * 13 + j))
        pts.append((math.cos(a) * rr, math.sin(a) * rr))
    ctx.save()
    ctx.rotate(ang)
    for j in range(n):
        p0, p1 = pts[j], pts[(j + 1) % n]
        mid = math.atan2((p0[1] + p1[1]) / 2, (p0[0] + p1[0]) / 2)
        lit = 0.5 + 0.5 * math.cos(mid - (-2.2 - ang))
        c = 0.20 + 0.34 * lit
        ctx.set_source_rgb(c * 0.95, c, c * 1.12)
        ctx.move_to(0, 0)
        ctx.line_to(*p0)
        ctx.line_to(*p1)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(0.03, 0.04, 0.07, 0.95)
    ctx.set_line_width(2.4)
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.stroke()
    ctx.restore()
    # the name, on a small tag
    ctx.set_source_rgba(0.05, 0.05, 0.09, 0.88)
    tw = len(name) * 8.6 + 16
    ea_rr = (-tw / 2, -11.0, tw, 22.0)
    ctx.rectangle(*ea_rr)
    ctx.fill()
    text(ctx, name, 0, 1, 15, CREAM, 1.0, face="cond", stroke=False, track=1.5)
    if glow > 0:
        radial(ctx, (0, 0), r * 2.2, (255, 255, 255), 0.45 * glow)


def draw_pack(ctx, pose, t):
    fr = torso_frame(pose)
    B = bag_scale(t)
    u0, u1, v0, v1 = -8.0, -8.0 + 118.0 * B, 6.0, 6.0 + 60.0 * B
    corners = [at(fr, u0, v0), at(fr, u1, v0), at(fr, u1, v1), at(fr, u0, v1)]
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgb(0.52, 0.40, 0.26)
    ctx.move_to(*corners[0])
    for c_ in corners[1:]:
        ctx.line_to(*c_)
    ctx.close_path()
    ctx.fill_preserve()
    ctx.set_line_width(14.0 * B + 4)                                              # rounded canvas corners
    ctx.stroke()
    ctx.set_source_rgba(0.96, 0.86, 0.66, 0.55)                                   # rim light from the moon
    ctx.set_line_width(2.6)
    ctx.move_to(*corners[0])
    for c_ in corners[1:]:
        ctx.line_to(*c_)
    ctx.close_path()
    ctx.stroke()
    roll = [at(fr, u1 + 4.0 * B, v0 - 6.0 * B), at(fr, u1 + 4.0 * B, v1 + 6.0 * B)]   # a bedroll across the top
    ctx.set_source_rgb(0.30, 0.38, 0.46)
    ctx.set_line_width(20.0 * B + 2)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*roll[0])
    ctx.line_to(*roll[1])
    ctx.stroke()
    # lid and a seam, so it reads as a pack
    lid = [at(fr, u1 - 34.0 * B, v0), at(fr, u1, v0), at(fr, u1, v1), at(fr, u1 - 34.0 * B, v1)]
    ctx.set_source_rgb(0.40, 0.30, 0.20)
    ctx.move_to(*lid[0])
    for c_ in lid[1:]:
        ctx.line_to(*c_)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.15, 0.10, 0.08)
    ctx.set_line_width(3.0)
    a, b = at(fr, u0 + 20.0 * B, v0 + 10), at(fr, u1 - 40.0 * B, v0 + 10)
    ctx.move_to(*a)
    ctx.line_to(*b)
    ctx.stroke()
    # ropes to the weights still on the pack
    for i in range(3):
        ts = HOLDS[i][2]
        if t < ts:
            ip = item_pos(i, pose, t)
            anchor = at(fr, ITEMS[i][1], 6.0 + 60.0 * B)
            ctx.set_source_rgb(0.80, 0.70, 0.50)
            ctx.set_line_width(3.0)
            ctx.move_to(*anchor)
            ctx.line_to(*ip)
            ctx.stroke()


def draw_attached(ctx, pose, t):
    for i in range(3):
        if t < HOLDS[i][2]:
            ip = item_pos(i, pose, t)
            ctx.save()
            ctx.translate(*ip)
            radial(ctx, (0, 0), 120, (0, 0, 0), 0.0)
            draw_rock(ctx, ITEMS[i][0], R_ITEM, i + 1, 0.15 * math.sin(t * 3.0 + i))
            ctx.restore()


def draw_straps(ctx, pose):
    fr = torso_frame(pose)
    pel, up, back = fr
    front = (-back[0], -back[1])
    sh = at(fr, 52.0, 0.0)
    ctx.set_source_rgb(0.22, 0.14, 0.10)
    ctx.set_line_width(5.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(sh[0] + front[0] * 5, sh[1] + front[1] * 5)
    ctx.line_to(pel[0] + up[0] * 8 + front[0] * 8, pel[1] + up[1] * 8 + front[1] * 8)
    ctx.stroke()
    ctx.move_to(pel[0] + up[0] * 8 + front[0] * 9, pel[1] + up[1] * 8 + front[1] * 9)
    ctx.line_to(pel[0] + up[0] * 8 - front[0] * 9, pel[1] + up[1] * 8 - front[1] * 9)
    ctx.stroke()


# ---- the rolling weights
def roll_state(i, t):
    """world position and angle of a cut weight (None if still attached)"""
    ts = HOLDS[i][2]
    if t < ts:
        return None
    p0 = hero_pose(ts)
    ip = item_pos(i, p0, ts)
    s = t - ts
    x = ip[0] - 70.0 * s - 0.5 * 230.0 * s * s
    gy = ground_at(x) - R_ITEM * 0.85
    fall = ease_out_cubic(clamp(s / 0.38))
    hop = 16.0 * abs(math.sin(7.0 * s)) * math.exp(-s * 0.7) * smoothstep(s / 0.5)
    y = lerp(ip[1], gy, fall) - hop
    ang = (x - ip[0]) / (R_ITEM * 0.85)
    return x, y, ang, s


def draw_rolling(ctx, t):
    for i in range(3):
        st = roll_state(i, t)
        if st is None:
            continue
        x, y, ang, s = st
        for k in range(1, 9):                                                    # snow thrown up behind it
            s2 = s - 0.045 * k
            if s2 < 0.38:
                continue
            x2 = roll_state(i, HOLDS[i][2] + s2)
            if x2 is None:
                continue
            ctx.set_source_rgba(0.95, 0.97, 1.0, 0.30 * (1 - k / 9.0))
            ctx.arc(x2[0] + 10 * k, x2[1] + 22 - 3 * k, 5 + 3 * k, 0, 2 * math.pi)
            ctx.fill()
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(ang)
        draw_rock(ctx, ITEMS[i][0], R_ITEM, i + 1, 0.0)
        ctx.restore()
        # snap flash at the moment of the cut
        fl = 1.0 - clamp(s / 0.25)
        if fl > 0:
            radial(ctx, (x, y), 130, (255, 240, 200), 0.55 * fl)


# ---- the world
def mountains(ctx, t, cam):
    cx, cy, z = cam
    sun = smoothstep((t - 21.3) / 1.8)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.025, 0.04, 0.10)
    g.add_color_stop_rgb(0.55, 0.06, 0.09, 0.18)
    g.add_color_stop_rgb(1, 0.10, 0.14, 0.24)
    ctx.set_source(g)
    ctx.paint()
    for i in range(70):                                                          # stars
        ctx.set_source_rgba(1, 1, 1, (0.2 + 0.5 * hn(i + 5)) * (1 - 0.8 * sun))
        ctx.arc(hn(i) * W, hn(i + 50) * H * 0.5, 0.9 + 1.1 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()
    mx, my = W * 0.80 - cx * 0.01, H * 0.15
    radial(ctx, (mx, my), 340, (170, 200, 255), 0.30 * (1 - sun))
    ctx.set_source_rgba(0.93, 0.95, 1.0, 1.0 - 0.7 * sun)
    ctx.arc(mx, my, 62, 0, 2 * math.pi)
    ctx.fill()
    horizon = H * 0.58
    for layer, (par, base, hgt, shade, snow) in enumerate(((0.05, 0.60, 520, 0.0, 0.0), (0.11, 0.66, 470, 0.1, 0.1), (0.2, 0.74, 420, 0.2, 0.3), (0.34, 0.84, 380, 0.3, 0.5))):
        off = cx * z * par
        yb = H * base - cy * z * par * 0.5
        step = 150.0
        i0 = int(off // step) - 2
        n = int(W / step) + 6
        pts = []
        for j in range(n):
            gi = i0 + j
            h_ = hgt * (0.35 + 0.65 * hn(gi * 3 + layer * 71)) * (1.0 if gi % 2 == 0 else 0.55)
            pts.append((gi * step - off, yb - h_))
        c_ = lambda k, a=1.0: (lerp(0.07, 0.18, shade) * k * a, lerp(0.10, 0.22, shade) * k * a, lerp(0.20, 0.34, shade) * k * a)
        ctx.set_source_rgb(*c_(1.0))
        ctx.move_to(pts[0][0], H)
        for p in pts:
            ctx.line_to(*p)
        ctx.line_to(pts[-1][0], H)
        ctx.close_path()
        ctx.fill()
        for (a, b, c3) in zip(pts, pts[1:], pts[2:]):                            # facets: a lit and a shaded side to every peak
            if a[1] > b[1] < c3[1]:
                ctx.set_source_rgb(*c_(1.30))
                ctx.move_to(*a)
                ctx.line_to(*b)
                ctx.line_to(b[0], yb + 40)
                ctx.close_path()
                ctx.fill()
                ctx.set_source_rgb(*c_(0.72))
                ctx.move_to(*b)
                ctx.line_to(*c3)
                ctx.line_to(b[0], yb + 40)
                ctx.close_path()
                ctx.fill()
                if snow > 0:
                    sh_ = (yb - b[1]) * 0.30
                    ctx.set_source_rgba(0.88, 0.93, 1.0, 0.85)
                    ctx.move_to(*b)
                    ctx.line_to(b[0] - (a[0] - b[0]) * -0.0 - sh_ * 0.7, b[1] + sh_)
                    ctx.line_to(b[0] - sh_ * 0.2, b[1] + sh_ * 0.7)
                    ctx.line_to(b[0] + sh_ * 0.3, b[1] + sh_)
                    ctx.line_to(b[0] + sh_ * 0.7, b[1] + sh_ * 0.8)
                    ctx.close_path()
                    ctx.fill()
        if layer == 0 and sun > 0:                                               # first light behind the far range
            radial(ctx, (W * 0.55, yb - 130), 520, (255, 190, 120), 0.55 * sun)


def world(ctx, t, cam):
    cx, cy, z = cam
    xl, xr = cx - W / (2 * z) - 60.0, cx + W / (2 * z) + 60.0
    # the snow slope
    xs = [xl]
    for a, b, m in SEG:
        for x in (a, b):
            if xl < x < xr:
                xs.append(x)
    xs.append(xr)
    xs = sorted(set(xs))
    yb = 3000.0
    ctx.move_to(xs[0], yb)
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.line_to(xs[-1], yb)
    ctx.close_path()
    g = cairo.LinearGradient(0, cy - 400, 0, cy + 900)
    g.add_color_stop_rgb(0, 0.82, 0.88, 0.97)
    g.add_color_stop_rgb(0.28, 0.55, 0.64, 0.80)
    g.add_color_stop_rgb(0.6, 0.20, 0.27, 0.43)
    g.add_color_stop_rgb(1, 0.07, 0.10, 0.18)
    ctx.set_source(g)
    ctx.fill()
    # rock outcrops under the snow lip: low-poly facets
    for x in range(int(xl // 90) * 90, int(xr) + 90, 90):
        gy = ground_at(x)
        k = hn(x // 90 + 17)
        ctx.set_source_rgba(0.06, 0.09, 0.16, 0.55)
        ctx.move_to(x, gy + 26)
        ctx.line_to(x + 40, gy + 26 + 70 * k)
        ctx.line_to(x + 90, gy + 26)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.95)                                     # the lit lip of the snow
    ctx.set_line_width(3.4)
    ctx.move_to(xs[0], ground_at(xs[0]))
    for x in xs:
        ctx.line_to(x, ground_at(x))
    ctx.stroke()
    # pines near the path
    for gi in range(int(xl // 260) - 1, int(xr // 260) + 2):
        if hn(gi * 5 + 3) < 0.55 and gi * 260 + 130 < 2500:
            px = gi * 260 + 60 * hn(gi)
            ctx.set_source_rgb(0.03, 0.06, 0.10)
            hh = 120 + 90 * hn(gi + 4)
            for q in range(3):
                w_ = 52 - q * 12
                ctx.move_to(px - w_, ground_at(px) + 6 - q * hh * 0.28)
                ctx.line_to(px, ground_at(px) - hh * (0.55 + 0.2 * q))
                ctx.line_to(px + w_, ground_at(px) + 6 - q * hh * 0.28)
                ctx.close_path()
                ctx.fill()
    # the camps: a cairn and a small red flag
    for cxm in (565.0, 1365.0, 2300.0, 2900.0):
        gy = ground_at(cxm)
        ctx.set_source_rgb(0.38, 0.40, 0.46)
        for q, (w_, h_) in enumerate(((46, 16), (34, 14), (22, 12))):
            ctx.rectangle(cxm - w_ / 2, gy - 16 - sum(hh for _, hh in ((46, 16), (34, 14), (22, 12))[:q]) + 2, w_, h_)
            ctx.fill()
        ctx.set_source_rgb(0.22, 0.14, 0.10)
        ctx.set_line_width(3)
        ctx.move_to(cxm, gy - 40)
        ctx.line_to(cxm, gy - 128)
        ctx.stroke()
        wv = 5 * math.sin(t * 5 + cxm)
        ctx.set_source_rgb(*[c / 255 for c in RED])
        ctx.move_to(cxm, gy - 128)
        ctx.line_to(cxm + 40, gy - 118 + wv)
        ctx.line_to(cxm, gy - 100)
        ctx.close_path()
        ctx.fill()


def snow(ctx, t, cam):
    cx, cy, z = cam
    wind = 1.0 - 0.85 * smoothstep((t - 17.0) / 3.5)
    for i in range(100):
        d = 0.35 + 0.65 * hn(i + 3)                                              # depth: big flakes are close and fast
        sp = (60 + 260 * d) * (0.35 + 0.65 * wind)
        x = (hn(i) * (W + 400) - t * sp - cx * z * 0.25 * d) % (W + 400) - 200
        y = (hn(i + 90) * (H + 200) + t * (70 + 120 * d) + 20 * math.sin(t * 1.3 + i)) % (H + 200) - 100
        r_ = 1.2 + 3.4 * d
        ctx.set_source_rgba(1, 1, 1, (0.30 + 0.5 * d) * (0.35 + 0.65 * wind))
        ctx.arc(x, y, r_, 0, 2 * math.pi)
        ctx.fill()
        if d > 0.8 and wind > 0.4:
            ctx.set_line_width(r_ * 0.8)
            ctx.move_to(x, y)
            ctx.line_to(x + 16 * wind, y - 3)
            ctx.stroke()


def cam_of(t):
    hx, hy = hero_real(t)
    keys = [(0.0, 1.95, 110, -110), (21.0, 1.95, 110, -110), (23.4, 1.0, 150, -330), (25.0, 1.0, 150, -330)]
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    z = math.exp(lerp(math.log(a[1]), math.log(b[1]), k))
    return (hx + lerp(a[2], b[2], k), hy + lerp(a[3], b[3], k), z)


def shake(t):
    sx = sy = 0.0
    for tt, amp in [(h[2], 7.0) for h in HOLDS] + [(T_END, 5.0)]:
        if t >= tt and t - tt < 1.5:
            e = amp * math.exp(-(t - tt) * 6.0)
            sx += e * math.sin((t - tt) * 41.0)
            sy += e * math.cos((t - tt) * 37.0)
    return sx, sy


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = cam_of(t)
    cx, cy, z = cam
    sx, sy = shake(t)
    mountains(ctx, t, cam)
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world(ctx, t, cam)
    pose = hero_pose(t)
    draw_attached(ctx, pose, t)
    draw_pack(ctx, pose, t)
    radial(ctx, (pose["pelvis"][0] + 20, pose["pelvis"][1] - 30), 150, (200, 220, 255), 0.14)
    ea.draw_char(ctx, pose, "A", t)
    draw_straps(ctx, pose)
    draw_rolling(ctx, t)
    # snow kicked up by the boots
    ctx.restore()
    snow(ctx, t, cam)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    w = int(round(weight(t)))
    a = smoothstep(prog(t, 0.2, 0.6))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "WEIGHT", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{w}", 84, 242, 84, RED if w > 60 else CREAM, a, anchor="l", face="mono")
    wnum = text_w(c2, f"{w}", 84, "mono")
    text(c2, "KG", 84 + wnum + 14, 242, 34, SAND, 0.9 * a, anchor="l", face="mono", track=4, stroke=False)
    if t > 22.4:
        k = ease_out_cubic(prog(t, 22.4, 23.0))
        marker_words(c2, ["YOU'RE", "NOT", "SLOW"], 2, W / 2, 360, 88, k)
        marker_words(c2, ["YOU'RE", "CARRYING", "TOO", "MUCH"], 3, W / 2, 468, 76, ease_out_cubic(prog(t, 23.0, 23.6)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts9", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts9"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    prev, slip, st_, jumps, worst, wt = None, 0.0, 0.0, [], 0.0, 0.0
    for f in range(NF):
        t = f / FPS
        r = hero_pose(t)
        cur = dict(p=r["pelvis"], L=r["fL"], R=r["fR"], pl=(r["plL"], r["plR"]))
        for k_ in ("fL", "fR"):
            d_ = math.hypot(r[k_][0] - r["pelvis"][0], r[k_][1] - r["pelvis"][1])
            if d_ > worst:
                worst, wt = d_, t
        if prev:
            for kk, fl in (("L", 0), ("R", 1)):
                if prev["pl"][fl] and cur["pl"][fl]:
                    d = math.hypot(cur[kk][0] - prev[kk][0], cur[kk][1] - prev[kk][1])
                    if d < 8 and d > slip:
                        slip, st_ = d, t
            dp = math.hypot(cur["p"][0] - prev["p"][0], cur["p"][1] - prev["p"][1])
            if dp > 14:
                jumps.append((round(t, 2), round(dp, 1)))
        prev = cur
    s = f"hero: planted-foot drift max {slip:.2f}px/frame (at {st_:.2f}s) | pelvis jumps >14px/frame: {jumps[:10]} | max foot reach {worst:.0f} at {wt:.2f}s (limit 80)"
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 2.5, 5.0, 5.8, 6.2, 6.8, 9.0, 11.4, 12.2, 15.0, 17.2, 18.0, 19.5, 21.0, 21.8, 22.8, 23.6, 24.6]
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
        motion_report()
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts9", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
