#!/usr/bin/env python3
"""THE SHADOW - 'Fear only grows when you stop.'  One hero in a red scarf, one giant shadow. 25 s, 60 fps, silent.

The sun is low in front of him, so his own shadow is cast far behind him. Every time he stops (a wall, a stair, the edge) the shadow peels off
the ground, stands up and towers over him; every time he moves it shrinks. At the end he turns, walks INTO it, and it shrinks to an ant.

  python3 ea7.py stills [t ...]  |  python3 ea7.py motion  |  python3 ea7.py render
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
import ea5
from ea import (W, H, FPS, HERE, GOLD, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text, text_w)
from ea3 import stand_pose, post, marker_words
from ea4 import flat_gait, ladder_pose, blend_pose, clamp_reach, pw_keys, RUNG
from ea5 import stair_pose, mantle

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "shadow_60fps.mp4"
INK = (8, 6, 10)

# ---- the course (world units; the hero always runs towards +x, towards the sun)
X0RUN = -258.0
WX = 700.0                                    # the wall
N_RUNG = 7
LEDGE = -(N_RUNG + 0.7) * RUNG                # top of the wall: -338.8
ST_X0, ST_DX, ST_DY, ST_N = 1170.0, 52.0, 34.0, 14
TOP = LEDGE - ST_N * ST_DY                    # the summit
SLR, SLW = 88.0, 46.0
T = dict(stop1=3.4, climb=5.6, mantle=8.0, toprun=8.6, stop2=10.0, stairs=11.6, walkedge=15.2, still=16.4, turn1=16.8, toward=17.1, endwalk=21.0, turn2=22.2)
LCAST = 1.8                                   # how long the low sun throws the shadow


def pant(x, y, t, lean=0.62):
    p = stand_pose(x, y, lean + 0.05 * math.sin(t * 10), "knees", math.sin(t * 14))
    p["kind"] = "stand"
    return p


def run_pose(x0, y, t0, t, hip=62.0):
    return flat_gait(x0, y, 264.0 * (t - t0) / SLR, SLR, t, hip=hip, lift=30.0, lean=0.30)


def hero_pose(t):
    """pose in the hero's own (unmirrored) coordinates"""
    if t < T["stop1"]:
        return run_pose(X0RUN, 0.0, 0.0, t)
    if t < T["stop1"] + 0.4:
        return blend_pose(run_pose(X0RUN, 0.0, 0.0, T["stop1"]), pant(655.0, 0.0, t), smoothstep((t - T["stop1"]) / 0.4), planted=False)
    if t < T["climb"]:
        return pant(655.0, 0.0, t)
    if t < T["mantle"]:
        s = pw_keys([(T["climb"], 0.0), (T["mantle"], float(N_RUNG))], t)
        fat = smoothstep((t - 4.0) / 5.0)
        g = ladder_pose(WX, s, t, fat, 0.8 * fat)
        if t < T["climb"] + 0.3:
            return blend_pose(pant(655.0, 0.0, t), g, smoothstep((t - T["climb"]) / 0.3), planted=False)
        return g
    if t < T["toprun"]:
        g = ladder_pose(WX, float(N_RUNG), t, 0.6, 0.5)
        return mantle(g, WX, LEDGE, (t - T["mantle"]) / (T["toprun"] - T["mantle"]), t)
    if t < T["stop2"]:
        g = run_pose(WX + 70.0, LEDGE, T["toprun"], t)
        stand0 = stand_pose(WX + 70.0, LEDGE, math.radians(-3), "hang", math.sin(t * 6))
        return blend_pose(stand0, g, smoothstep((t - T["toprun"]) / 0.3), planted=(t > T["toprun"] + 0.3))
    if t < T["stop2"] + 0.4:
        return blend_pose(run_pose(WX + 70.0, LEDGE, T["toprun"], T["stop2"]), pant(ST_X0 - 25.0, LEDGE, t), smoothstep((t - T["stop2"]) / 0.4), planted=False)
    if t < T["stairs"]:
        return pant(ST_X0 - 25.0, LEDGE, t)
    if t < T["walkedge"]:
        s = ST_N * (t - T["stairs"]) / (T["walkedge"] - T["stairs"])
        g = stair_pose(ST_X0, LEDGE, ST_DX, ST_DY, min(s, ST_N - 0.001), t, hip=54.0, lean=0.26)
        if t < T["stairs"] + 0.3:
            return blend_pose(pant(ST_X0 - 25.0, LEDGE, t), g, smoothstep((t - T["stairs"]) / 0.3), planted=False)
        return g
    xe = ST_X0 + ST_N * ST_DX
    if t < T["still"]:
        g = flat_gait(xe, TOP, (t - T["walkedge"]) * 2.2, SLW, t, hip=72.0, lift=12.0, lean=0.12)
        if t < T["walkedge"] + 0.3:
            endst = stair_pose(ST_X0, LEDGE, ST_DX, ST_DY, ST_N - 0.001, t, hip=54.0, lean=0.26)
            return blend_pose(endst, g, smoothstep((t - T["walkedge"]) / 0.3), planted=False)
        return g
    xw = _XW
    if t < T["toward"]:
        p = stand_pose(xw, TOP, math.radians(-6), "hang", math.sin(t * 12))
        return p
    if t < T["endwalk"]:
        s = (t - T["toward"]) * 1.0
        g = flat_gait(xw, TOP, s, SLW, t, hip=72.0, lift=10.0, lean=0.06)
        st = stand_pose(xw, TOP, math.radians(-6), "hang", math.sin(t * 6))
        return blend_pose(st, g, smoothstep((t - T["toward"]) / 0.3), planted=(t > T["toward"] + 0.3))
    return stand_pose(_XEND, TOP, math.radians(0), "hang", math.sin(t * 3))


_XW = flat_gait(ST_X0 + ST_N * ST_DX, TOP, (T["still"] - T["walkedge"]) * 2.2, SLW, 0.0, hip=72.0, lift=12.0, lean=0.12)["pelvis"][0]
_XEND = flat_gait(_XW, TOP, (T["endwalk"] - T["toward"]) * 1.0, SLW, 0.0, hip=72.0, lift=10.0, lean=0.06)["pelvis"][0]


def facing(t):
    """x_real = fac * x_pose + off.  He turns round at the edge (to face the shadow) and turns back at the end (to face the sun)."""
    f1 = 1.0 - 2.0 * smoothstep((t - T["turn1"]) / 0.3)
    a1 = _XW
    fac1, off1 = f1, a1 * (1.0 - f1)
    f2 = 1.0 - 2.0 * smoothstep((t - T["turn2"]) / 0.3)
    a2 = -_XEND + 2.0 * a1                                # where he stands (real x) when he turns back
    return f2 * fac1, f2 * off1 + a2 * (1.0 - f2)


def real_x(x, t):
    fac, off = facing(t)
    return fac * x + off


def hero_real(t):
    p = hero_pose(t)
    return (real_x(p["pelvis"][0], t), p["pelvis"][1])


def ground_at(x):
    if x < WX:
        return 0.0
    if x < ST_X0:
        return LEDGE
    if x < ST_X0 + ST_N * ST_DX:
        return LEDGE - (x - ST_X0) / ST_DX * ST_DY
    return TOP


# ---- fear, the shadow's size, and where the shadow stands
FEAR_KEYS = [(0.0, 100.0), (3.4, 70.0), (5.6, 200.0), (8.0, 170.0), (10.0, 150.0), (11.6, 260.0), (15.2, 230.0), (16.8, 300.0), (17.1, 300.0)]


def fear(t):
    if t >= T["toward"]:
        k = clamp((t - T["toward"]) / (T["endwalk"] - T["toward"]))
        return 300.0 * (1.0 - ease_in_out_sine(k)) ** 1.4
    return pw_keys(FEAR_KEYS, t)


def shadow_size(t):
    return 0.05 + fear(t) / 100.0 * 0.95


def shadow_up(t):
    """0 = lying on the ground behind him, 1 = standing up"""
    return smoothstep((t - T["stop1"]) / 0.9)


def shadow_xc(t):
    tt = min(t, T["still"])
    return hero_real(tt)[0] - (110.0 + 55.0 * shadow_size(tt))


# ---- world
def sky(ctx, t, cam):
    dawn = smoothstep((t - 22.0) / 2.5)
    g = cairo.LinearGradient(0, 0, 0, H)
    top = [lerp(a, b, dawn) / 255 for a, b in zip((30, 12, 42), (86, 52, 92))]
    mid = [lerp(a, b, dawn) / 255 for a, b in zip((206, 82, 58), (240, 140, 110))]
    bot = [lerp(a, b, dawn) / 255 for a, b in zip((255, 172, 92), (255, 214, 150))]
    g.add_color_stop_rgb(0, *top)
    g.add_color_stop_rgb(0.55, *mid)
    g.add_color_stop_rgb(1, *bot)
    ctx.set_source(g)
    ctx.paint()
    cx, cy, z = cam[0], cam[1], cam[2]
    sx, sy = W * 0.80 - cx * 0.01, H * (0.47 - 0.07 * dawn) - cy * z * 0.02
    radial(ctx, (sx, sy), 760, (255, 150, 70), 0.55)
    ctx.set_source_rgba(1.0, 0.93, 0.70, 1.0)
    ctx.arc(sx, sy, 230, 0, 2 * math.pi)
    ctx.fill()
    # power pylons and their sagging cables: flat dark silhouettes, two depths
    for layer, (par, base, size, shade) in enumerate(((0.07, 0.60, 0.8, 0.30), (0.16, 0.70, 1.2, 0.12))):
        c0 = (shade * 0.8 + 0.01, shade * 0.4 + 0.01, shade * 0.5 + 0.02)
        ctx.set_source_rgb(*c0)
        ctx.set_line_width(5 * size)
        off = cx * z * par
        k0 = int(off // 700)
        x = -(off % 700) - 700
        ground = H * base - cy * z * par * 0.6
        pts = []
        while x < W + 900:
            pts.append(x)
            h_ = 460 * size
            ctx.move_to(x - 60 * size, ground)
            ctx.line_to(x, ground - h_)
            ctx.line_to(x + 60 * size, ground)
            ctx.stroke()
            for j in range(4):
                yy = ground - h_ * (0.12 + 0.2 * j)
                ctx.move_to(x - 56 * size * (1 - 0.22 * j), yy)
                ctx.line_to(x + 56 * size * (1 - 0.22 * j), yy - 18 * size)
                ctx.stroke()
            ctx.move_to(x - 120 * size, ground - h_ * 0.97)
            ctx.line_to(x + 120 * size, ground - h_ * 0.97)
            ctx.stroke()
            x += 700
        for a_, b_ in zip(pts, pts[1:]):
            for dxo in (-120, 0, 120):
                ctx.set_line_width(2.2 * size)
                ctx.move_to(a_ + dxo * size, ground - 460 * size * 0.97)
                ctx.curve_to(a_ + dxo * size + 200, ground - 460 * size * 0.97 + 120 * size, b_ + dxo * size - 200, ground - 460 * size * 0.97 + 120 * size, b_ + dxo * size, ground - 460 * size * 0.97)
                ctx.stroke()
        ctx.set_line_width(5 * size)
    for i in range(46):                                                         # dust motes in the low sun
        px = (hn(i) * W + t * (10 + 18 * hn(i + 2)) - cx * z * 0.05) % W
        py = (hn(i + 100) * H * 0.8 + 40 * math.sin(t * 0.6 + i)) % H
        ctx.set_source_rgba(1.0, 0.9, 0.7, 0.10 + 0.14 * hn(i + 7))
        ctx.arc(px, py, 1.6 + 2.0 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def block(ctx, x0, x1, y0, y1, top_col=(255, 214, 170), lit=False):
    g = cairo.LinearGradient(0, y0, 0, y1)
    if lit:
        g.add_color_stop_rgb(0, 0.78, 0.42, 0.30)
        g.add_color_stop_rgb(0.25, 0.46, 0.22, 0.20)
        g.add_color_stop_rgb(1, 0.10, 0.05, 0.07)
    else:
        g.add_color_stop_rgb(0, 0.14, 0.09, 0.12)
        g.add_color_stop_rgb(1, 0.03, 0.02, 0.04)
    ctx.set_source(g)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()
    ctx.set_source_rgba(*col(top_col, 0.85))
    ctx.set_line_width(3.2)
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y0)
    ctx.stroke()


def world(ctx, t, cam):
    # the road, the wall, the platform, the stairs, the summit
    block(ctx, -2400, WX, 0.0, 900, lit=True)
    ctx.set_source_rgba(1.0, 0.92, 0.80, 0.55)                                    # dashed centre line
    for xx in range(-2400, int(WX) - 30, 140):
        ctx.rectangle(xx, 8, 70, 4)
        ctx.fill()
    block(ctx, WX, ST_X0, LEDGE, 900)
    for j in range(0, N_RUNG + 2):                                               # holds on the wall, lit when he has passed them
        yy = ea5.ry(j)
        ctx.set_source_rgb(0.62, 0.50, 0.44)
        ctx.arc(WX - 4, yy, 6.5, 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgba(0.9, 0.2, 0.15, 0.9)                                      # hazard stripes along the wall's top edge
    for q in range(0, 9):
        ctx.move_to(WX + q * 48, LEDGE)
        ctx.line_to(WX + q * 48 + 24, LEDGE)
        ctx.line_to(WX + q * 48 + 12, LEDGE + 18)
        ctx.line_to(WX + q * 48 - 12, LEDGE + 18)
        ctx.close_path()
        ctx.fill()
    for i in range(ST_N):
        x, y = ST_X0 + i * ST_DX, LEDGE - i * ST_DY
        block(ctx, x, x + ST_DX + 0.6, y - ST_DY, 900)
    xe = ST_X0 + ST_N * ST_DX
    block(ctx, xe, xe + 360.0, TOP, 900 + 0.0)
    # beyond the edge: a long drop into haze
    g = cairo.LinearGradient(0, TOP, 0, TOP + 900)
    g.add_color_stop_rgba(0, 0.2, 0.08, 0.12, 0.0)
    g.add_color_stop_rgba(1, 0.2, 0.08, 0.12, 0.9)
    ctx.set_source(g)
    ctx.rectangle(xe + 360.0, TOP, 2400, 1000)
    ctx.fill()


def shadow_draw(ctx, t):
    """the shadow: the hero's own silhouette, either thrown flat along the ground by the low sun or standing up behind him"""
    S = shadow_size(t)
    if S < 0.07:
        return
    lag = 0.18
    tl = max(0.0, t - lag)
    pose = hero_pose(tl)
    fac, off = facing(tl)
    u = shadow_up(t)
    g_hero = max(pose["fL"][1], pose["fR"][1]) + 3.0
    xs = real_x(pose["pelvis"][0], tl)
    xc = shadow_xc(t)
    g_up = ground_at(xc)
    gp = g_hero                                                                    # the ground the hero's pose stands on
    # cast: x' = x + L (y - gp), y' = gp + 0.18 (gp - y);  upright: x' = xc + S (x - xs), y' = g_up + S (y - gp)
    xx_c, xy_c, x0_c = 1.0, LCAST, -LCAST * gp
    yy_c, y0_c = -0.32, 1.32 * gp
    xx_u, xy_u, x0_u = S, 0.0, xc - S * xs
    yy_u, y0_u = S, g_up - S * gp
    m = cairo.Matrix(xx=lerp(xx_c, xx_u, u), yx=0.0, xy=lerp(xy_c, xy_u, u), yy=lerp(yy_c, yy_u, u), x0=lerp(x0_c, x0_u, u), y0=lerp(y0_c, y0_u, u))
    ctx.save()
    ctx.transform(m)
    ctx.transform(cairo.Matrix(xx=fac, yx=0, xy=0, yy=1, x0=off, y0=0))
    ea.draw_char(ctx, pose, "A", tl, flat=INK)
    ctx.restore()


def cam_of(t):
    hx, hy = hero_real(t)
    keys = [(0.0, 2.1, -130, -50), (3.2, 2.1, -130, -50), (4.4, 1.4, -170, -150), (8.0, 1.3, -150, -190), (8.8, 1.5, -110, -110), (10.0, 1.5, -110, -110),
            (10.8, 1.25, -170, -190), (15.0, 1.2, -180, -230), (16.4, 1.2, -200, -240), (17.3, 1.2, -200, -240), (20.4, 1.8, -120, -110), (22.0, 3.3, 0, -60), (25.0, 3.3, 0, -50)]
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    z = math.exp(lerp(math.log(a[1]), math.log(b[1]), k))
    dx = lerp(a[2], b[2], k)
    dy = lerp(a[3], b[3], k)
    return (hx + dx, hy + dy, z)


def shake(t):
    sx = sy = 0.0
    for te, amp in ((T["stop1"], 6.0), (T["stop2"], 6.0), (T["still"], 8.0), (T["endwalk"], 10.0)):
        if t >= te:
            e = amp * math.exp(-(t - te) * 6.0)
            sx += e * math.sin((t - te) * 41.0)
            sy += e * math.cos((t - te) * 37.0)
    return sx, sy


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, z = cam_of(t)
    sx, sy = shake(t)
    sky(ctx, t, (cx, cy, z))
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world(ctx, t, (cx, cy, z))
    shadow_draw(ctx, t)
    pose = hero_pose(t)
    fac, off = facing(t)
    ctx.save()
    ctx.transform(cairo.Matrix(xx=fac, yx=0, xy=0, yy=1, x0=off, y0=0))
    radial(ctx, (pose["pelvis"][0] + 40, pose["pelvis"][1] - 30), 150, (255, 190, 120), 0.16)
    parts = ea.draw_char(ctx, pose, "A", t)
    ctx.restore()
    # dust at the hard stops and when the shadow dissolves
    for ts_, pos_x, pos_y in ((T["stop1"], 640.0, 0.0), (T["stop2"], ST_X0 - 25.0, LEDGE)):
        age = t - ts_
        if 0 <= age < 0.8:
            for j in range(8):
                ctx.set_source_rgba(0.9, 0.78, 0.65, 0.35 * (1 - age / 0.8))
                ctx.arc(pos_x - 30 * age * (j + 1) / 3 + 5 * j, pos_y - 4 - 14 * age, 6 + 24 * age, 0, 2 * math.pi)
                ctx.fill()
    if T["endwalk"] - 1.0 < t < T["endwalk"] + 1.6:                               # the last of the shadow turns into light
        age = t - (T["endwalk"] - 1.0)
        xc = shadow_xc(t)
        gy = ground_at(xc)
        for j in range(46):
            ang = -math.pi * hn(j) * 0.95 - 0.1
            v = 60 + 220 * hn(j + 5)
            px = xc + math.cos(ang) * v * age * 0.7
            py = gy - 10 + math.sin(ang) * v * age + 0.5 * 500 * age * age * 0.2
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            ctx.set_source_rgba(1.0, 0.85, 0.5, max(0.0, 1 - age / 2.6))
            ctx.arc(px, py, 2.4, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    # HUD: FEAR (top left)
    F = fear(t)
    a = smoothstep(prog(t, 0.2, 0.6))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "FEAR", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{int(round(F))}%", 84, 242, 84, CREAM if F < 1 else (RED if F > 150 else CREAM), a, anchor="l", face="mono")
    if t > 22.8:
        k = ease_out_cubic(prog(t, 22.8, 23.4))
        marker_words(c2, ["FEAR", "ONLY", "GROWS"], 2, W / 2, 360, 92, k)
        marker_words(c2, ["WHEN", "YOU", "STOP"], 2, W / 2, 470, 92, ease_out_cubic(prog(t, 23.4, 24.0)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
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
    os.makedirs(os.path.join(HERE, "qa7"), exist_ok=True)
    open(os.path.join(HERE, "qa7", "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa7"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 2.0, 3.6, 4.6, 6.5, 8.3, 9.4, 10.6, 12.5, 14.5, 16.0, 17.6, 19.0, 20.6, 21.8, 23.5]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, "qa7", f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, "qa7", "contact_sheet.png"), sheet)
        print("qa7/contact_sheet.png")
    elif mode == "motion":
        motion_report()
    elif mode == "render":
        with Pool(4) as pool:
            for i in pool.imap_unordered(render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
