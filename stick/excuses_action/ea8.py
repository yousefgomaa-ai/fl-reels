#!/usr/bin/env python3
"""THE LAST DOMINO - 'Problems chase you. Until you face them.'  One hero in a red scarf runs through a night workshop while a wave of giant
dominoes topples right behind him. He is faster, then he is tired. He stops, turns, puts his hands up - and the wave runs backwards.
25 s, 60 fps, silent.

  python3 ea8.py stills [t ...]  |  python3 ea8.py motion  |  python3 ea8.py render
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
import ea5
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_in_out_sine, ease_out_cubic, lerp, hn, radial, col, text)
from ea3 import stand_pose, post, marker_words
from ea4 import flat_gait, blend_pose, pw_keys
from ea5 import stair_pose

DUR = 25.0
NF = int(DUR * FPS)
OUT_NAME = "domino_60fps.mp4"
QA = "qa8"
BONE = (236, 226, 204)

# ---- the course (world units; the hero runs towards +x)
X0RUN = -258.0
ST_X0, ST_DX, ST_DY, ST_N = 1130.0, 52.0, 34.0, 10
TOP = -ST_N * ST_DY
XE = ST_X0 + ST_N * ST_DX
SLR = 88.0
T = dict(stairs=5.0, top=8.4, stop=13.6, pant=14.0, turn=14.5, hands=15.0, rev=16.9, relax=18.4, card=21.6)
DOM_H, DOM_W = 250.0, 34.0


def pant(x, y, t, lean=0.62):
    p = stand_pose(x, y, lean + 0.05 * math.sin(t * 10), "knees", math.sin(t * 14))
    p["kind"] = "stand"
    return p


def run_pose(x0, y, t0, t, hip=62.0):
    return flat_gait(x0, y, 264.0 * (t - t0) / SLR, SLR, t, hip=hip, lift=30.0, lean=0.30)


XS = XE + 264.0 * (T["stop"] - T["top"]) + 8.0                                       # where he finally stops


def hero_pose(t):
    """pose in the hero's own (unmirrored) coordinates"""
    if t < T["stairs"]:
        return run_pose(X0RUN, 0.0, 0.0, t)
    if t < T["top"]:
        s = ST_N * (t - T["stairs"]) / (T["top"] - T["stairs"])
        g = stair_pose(ST_X0, 0.0, ST_DX, ST_DY, min(s, ST_N - 0.001), t, hip=54.0, lean=0.26)
        if t < T["stairs"] + 0.3:
            return blend_pose(run_pose(X0RUN, 0.0, 0.0, T["stairs"]), g, smoothstep((t - T["stairs"]) / 0.3), planted=False)
        return g
    if t < T["stop"]:
        g = run_pose(XE + 40.0, TOP, T["top"], t)
        if t < T["top"] + 0.3:
            endst = stair_pose(ST_X0, 0.0, ST_DX, ST_DY, ST_N - 0.001, t, hip=54.0, lean=0.26)
            return blend_pose(endst, g, smoothstep((t - T["top"]) / 0.3), planted=False)
        return g
    if t < T["pant"]:
        return blend_pose(run_pose(XE + 40.0, TOP, T["top"], T["stop"]), pant(XS, TOP, t), smoothstep((t - T["stop"]) / 0.4), planted=False)
    if t < T["hands"]:
        return pant(XS, TOP, t)
    up = stand_pose(XS, TOP, math.radians(-8), "victory", math.sin(t * 9), kind="stand")
    k = smoothstep((t - T["hands"]) / 0.45)
    if t < T["hands"] + 0.45:
        return blend_pose(pant(XS, TOP, t), up, k, planted=True)
    if t < T["relax"]:
        return up
    low = stand_pose(XS, TOP, math.radians(0), "shrug" if t < T["relax"] + 1.4 else "hang", math.sin(t * 4))
    return blend_pose(up, low, smoothstep((t - T["relax"]) / 0.6), planted=True)


def facing(t):
    f = 1.0 - 2.0 * smoothstep((t - T["turn"]) / 0.3)
    return f, XS * (1.0 - f)


def hero_real(t):
    p = hero_pose(t)
    fac, off = facing(t)
    return (fac * p["pelvis"][0] + off, p["pelvis"][1])


def ground_at(x):
    if x < ST_X0:
        return 0.0
    if x < XE:
        return -(x - ST_X0) / ST_DX * ST_DY
    return TOP


# ---- the domino wave
def _front_pre(t):
    """front of the wave (x of the next domino to tip). Before the stop it trails the hero by a gap."""
    gap = pw_keys([(0.0, 360.0), (T["stop"], 400.0)], min(t, T["stop"]))
    return hero_pose(min(t, T["stop"]))["pelvis"][0] - gap


_F0 = _front_pre(0.0)
_FS = _front_pre(T["stop"])


def front(t):
    if t <= 0.0:
        return _F0 + 264.0 * t
    if t <= T["stop"]:
        return _front_pre(t)
    s = t - T["stop"]
    return _FS + 40.0 * s + 118.5 * (1.0 - math.exp(-s / 0.5))


def _spaced():
    """x of every domino (index 0 = first to fall, last = the one that lands on his hands). Spacing opens up near the end"""
    xl = XS - 205.0
    xs = [xl]
    j = 0
    while xs[-1] > -1500.0:
        d = 90.0 + 100.0 * ease_in_out_sine(clamp(1.0 - j / 7.0))
        xs.append(xs[-1] - d)
        j += 1
    return xs[::-1]


XD = _spaced()
ND = len(XD)


def _tau(x):
    lo, hi = -14.0, 24.0
    for _ in range(46):
        mid = 0.5 * (lo + hi)
        if front(mid) < x:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


TAU = [_tau(x) for x in XD]
CATCH = math.radians(43.0)
LAST_DUR = 0.9


def rest_angle(i):
    if i == ND - 1:
        return CATCH
    return math.asin(clamp((XD[i + 1] - XD[i] - DOM_W) / DOM_H, 0.0, 0.95))


def lane(i):
    j = ND - 1 - i
    return 74.0 * ease_in_out_sine(clamp(j / 7.0))


def dom_angle(i, te, t):
    dur = (TAU[i + 1] - TAU[i]) if i < ND - 1 else LAST_DUR
    u = clamp((te - TAU[i]) / max(dur, 0.12))
    th = rest_angle(i) * (u * u * (0.5 + 0.5 * u))
    if i == ND - 1 and u >= 1.0 and T["hands"] < t < T["rev"]:
        th += math.radians(0.7) * math.sin(t * 46.0)
    return th


def te_of(t):
    if t < T["rev"]:
        return t
    s = t - T["rev"]
    return T["rev"] - (1.4 * s + 3.0 * s * s)


def fallen(t):
    te = te_of(t)
    return int(999 * clamp((front(te) + 1500.0) / (XD[-1] + 1500.0)))


# ---- world
def wall(ctx, t, cam):
    cx, cy, z = cam
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.045, 0.06, 0.12)
    g.add_color_stop_rgb(0.6, 0.085, 0.09, 0.16)
    g.add_color_stop_rgb(1, 0.05, 0.045, 0.09)
    ctx.set_source(g)
    ctx.paint()
    # tall arched windows with cold moon shafts (far layer)
    par = 0.22
    off = cx * z * par
    sp = 620.0
    x = -(off % sp) - sp
    while x < W + sp:
        wy = H * 0.12 - cy * z * par * 0.5
        ctx.set_source_rgb(0.15, 0.20, 0.34)
        ctx.rectangle(x, wy + 120, 230, 560)
        ctx.arc(x + 115, wy + 120, 115, math.pi, 2 * math.pi)
        ctx.fill()
        ctx.set_source_rgb(0.04, 0.05, 0.09)
        for q in range(1, 3):
            ctx.rectangle(x + q * 76 - 3, wy + 20, 6, 660)
            ctx.fill()
        ctx.rectangle(x, wy + 330, 230, 6)
        ctx.fill()
        shaft = cairo.LinearGradient(x + 115, wy + 200, x - 260, wy + 1500)
        shaft.add_color_stop_rgba(0, 0.55, 0.68, 0.95, 0.20)
        shaft.add_color_stop_rgba(1, 0.55, 0.68, 0.95, 0.0)
        ctx.set_source(shaft)
        ctx.move_to(x + 20, wy + 200)
        ctx.line_to(x + 210, wy + 200)
        ctx.line_to(x - 140, wy + 1500)
        ctx.line_to(x - 420, wy + 1500)
        ctx.close_path()
        ctx.fill()
        x += sp
    # shelves of wooden blocks (mid layer)
    par = 0.45
    off = cx * z * par
    for row, (by, size) in enumerate(((0.52, 1.0), (0.64, 1.25))):
        yb = H * by - cy * z * par * 0.5
        ctx.set_source_rgb(0.05, 0.045, 0.075)
        ctx.rectangle(-40, yb, W + 80, 14)
        ctx.fill()
        xx = -(off % 900) - 900
        i0 = int(off // 900)
        n = 0
        while xx < W + 100:
            sd = i0 + n + row * 31
            for k in range(5):
                bw = (30 + 46 * hn(sd * 7 + k)) * size
                bh = (40 + 90 * hn(sd * 11 + k + 3)) * size
                ctx.set_source_rgb(0.065 + 0.03 * hn(sd + k), 0.055 + 0.02 * hn(sd + 2 * k), 0.09)
                ctx.rectangle(xx + k * 52 * size * 1.3, yb - bh, bw, bh)
                ctx.fill()
            xx += 180 * size
            n += 1
    # hanging lamps and their light cones
    par = 0.8
    off = cx * z * par
    sp = 760.0
    x = -(off % sp) - sp
    i0 = int(off // sp)
    n = 0
    while x < W + sp:
        sw = math.sin(t * 0.9 + (i0 + n) * 1.7) * 14
        ly = H * 0.10 - cy * z * par * 0.35
        ctx.set_source_rgb(0.03, 0.03, 0.05)
        ctx.set_line_width(3)
        ctx.move_to(x + 100, -20)
        ctx.line_to(x + 100 + sw, ly)
        ctx.stroke()
        ctx.move_to(x + 70 + sw, ly + 40)
        ctx.line_to(x + 100 + sw, ly)
        ctx.line_to(x + 130 + sw, ly + 40)
        ctx.close_path()
        ctx.fill()
        radial(ctx, (x + 100 + sw, ly + 44), 380, (255, 190, 110), 0.20)
        ctx.set_source_rgba(1.0, 0.86, 0.6, 1.0)
        ctx.arc(x + 100 + sw, ly + 44, 9, 0, 2 * math.pi)
        ctx.fill()
        x += sp
        n += 1
    for i in range(40):
        px = (hn(i) * W + t * (6 + 10 * hn(i + 2)) - cx * z * 0.08) % W
        py = (hn(i + 100) * H + 30 * math.sin(t * 0.5 + i)) % H
        ctx.set_source_rgba(1.0, 0.9, 0.7, 0.08 + 0.12 * hn(i + 7))
        ctx.arc(px, py, 1.4 + 1.8 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


def crate(ctx, x0, x1, y0, y1, plank=True):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgb(0, 0.30, 0.20, 0.17)
    g.add_color_stop_rgb(0.25, 0.14, 0.10, 0.10)
    g.add_color_stop_rgb(1, 0.035, 0.03, 0.05)
    ctx.set_source(g)
    ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
    ctx.fill()
    ctx.set_source_rgba(*col((255, 206, 150), 0.85))
    ctx.set_line_width(3.2)
    ctx.move_to(x0, y0)
    ctx.line_to(x1, y0)
    ctx.stroke()
    if plank:
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.set_line_width(2)
        xx = x0 - (x0 % 180.0) + 180.0
        while xx < x1:
            ctx.move_to(xx, y0 + 4)
            ctx.line_to(xx - 18, y0 + 160)
            ctx.stroke()
            xx += 180.0


def world(ctx, t, cam):
    crate(ctx, -3400, ST_X0, 0.0, 900)
    for i in range(ST_N):
        x, y = ST_X0 + i * ST_DX, -i * ST_DY
        crate(ctx, x, x + ST_DX + 0.6, y - ST_DY, 900, plank=False)
        ctx.set_source_rgba(0, 0, 0, 0.45)
        ctx.rectangle(x, y - ST_DY + 4, 3, 40)
        ctx.fill()
    crate(ctx, XE, XE + 2600, TOP, 900)


def domino(ctx, i, t):
    te = te_of(t)
    th = dom_angle(i, te, t)
    px = XD[i]
    py = ground_at(px) - lane(i)
    if th < 0.002 and abs(px - hero_real(t)[0]) > 2400:
        pass
    # contact shadow (it lengthens as the domino lies down)
    ctx.save()
    ctx.translate(px, py)
    sh = ctx.get_matrix()
    ctx.restore()
    ctx.save()
    ctx.translate(px - 8, py + 2)
    ctx.scale(1.0, 0.16)
    radial(ctx, (0, 0), 90 + 90 * math.sin(th), (0, 0, 0), 0.5)
    ctx.restore()
    ctx.save()
    ctx.translate(px, py)
    ctx.rotate(th)
    d = clamp(1.0 - lane(i) / 74.0)
    sh_ = 0.55 + 0.45 * d                                                         # the far ones sit a little deeper in the dark
    g = cairo.LinearGradient(-DOM_W, 0, 0, 0)
    g.add_color_stop_rgb(0, BONE[0] / 255 * sh_ * 0.82, BONE[1] / 255 * sh_ * 0.82, BONE[2] / 255 * sh_ * 0.86)
    g.add_color_stop_rgb(1, BONE[0] / 255 * sh_, BONE[1] / 255 * sh_, BONE[2] / 255 * sh_)
    ctx.set_source(g)
    ea.rrect_path(ctx, -DOM_W, -DOM_H, DOM_W, DOM_H, 5) if hasattr(ea, "rrect_path") else ctx.rectangle(-DOM_W, -DOM_H, DOM_W, DOM_H)
    ctx.fill()
    ctx.set_source_rgba(0.04, 0.03, 0.06, 0.9)
    ctx.set_line_width(2.2)
    ctx.rectangle(-DOM_W, -DOM_H, DOM_W, DOM_H)
    ctx.stroke()
    ctx.move_to(-DOM_W + 4, -DOM_H * 0.5)
    ctx.line_to(-4, -DOM_H * 0.5)
    ctx.stroke()
    pip = RED if i == ND - 1 else (20, 16, 28)
    ctx.set_source_rgb(*[c / 255 for c in pip])
    for k in range(3):
        ctx.arc(-DOM_W / 2, -DOM_H * 0.5 - 40 - k * 44, 6.5, 0, 2 * math.pi)
        ctx.fill()
    for k in range(2):
        ctx.arc(-DOM_W / 2, -DOM_H * 0.5 + 40 + k * 44, 6.5, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def cam_of(t):
    hx, hy = hero_real(t)
    keys = [(0.0, 1.15, -240, -170), (4.6, 1.15, -240, -170), (6.5, 1.15, -250, -230), (13.0, 1.15, -250, -230), (14.6, 1.45, -130, -190), (15.9, 1.65, -120, -190),
            (16.9, 1.65, -120, -190), (18.5, 1.1, -90, -230), (21.0, 1.05, 90, -230), (21.8, 1.25, 80, -140), (25.0, 1.25, 80, -140)]
    i = 0
    while i < len(keys) - 2 and t >= keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    z = math.exp(lerp(math.log(a[1]), math.log(b[1]), k))
    return (hx + lerp(a[2], b[2], k), hy + lerp(a[3], b[3], k) - 120.0, z)


def shake(t):
    sx = sy = 0.0
    te = TAU[-1] + 0.55
    for tt, amp in ((te, 14.0), (T["stairs"], 4.0), (T["top"], 4.0), (T["stop"], 7.0)):
        if t >= tt and t - tt < 2:
            e = amp * math.exp(-(t - tt) * 6.0)
            sx += e * math.sin((t - tt) * 41.0)
            sy += e * math.cos((t - tt) * 37.0)
    return sx, sy


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cx, cy, z = cam_of(t)
    sx, sy = shake(t)
    wall(ctx, t, (cx, cy, z))
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    world(ctx, t, (cx, cy, z))
    lo, hi = cx - W / (2 * z) - 400.0, cx + W / (2 * z) + 400.0
    for i in range(ND):                                                           # far lane first, near lane last
        if lo < XD[i] < hi and lane(i) > 20.0:
            domino(ctx, i, t)
    pose = hero_pose(t)
    fac, off = facing(t)
    for i in range(ND):
        if lo < XD[i] < hi and lane(i) <= 20.0:
            domino(ctx, i, t)
    ctx.save()
    ctx.transform(cairo.Matrix(xx=fac, yx=0, xy=0, yy=1, x0=off, y0=0))
    radial(ctx, (pose["pelvis"][0] + 40, pose["pelvis"][1] - 30), 150, (255, 190, 120), 0.16)
    ea.draw_char(ctx, pose, "A", t)
    ctx.restore()
    # dust when the last domino lands on his hands
    age = t - (TAU[-1] + 0.55)
    if 0 <= age < 0.9:
        for j in range(10):
            ctx.set_source_rgba(0.9, 0.82, 0.7, 0.4 * (1 - age / 0.9))
            ctx.arc(XD[-1] - 20 - 26 * age * (j + 1) / 3, TOP - 6 - 10 * age, 6 + 24 * age, 0, 2 * math.pi)
            ctx.fill()
    ctx.restore()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, 0.75, None, t)
    bgra = np.ascontiguousarray(np.dstack([out, np.full((H, W), 255, np.uint8)]))
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    n = fallen(t)
    a = smoothstep(prog(t, 0.2, 0.6))
    c2.set_source_rgba(*col(RED, a))
    c2.rectangle(60, 140, 7, 112)
    c2.fill()
    text(c2, "DOMINOES BEHIND", 86, 168, 30, SAND, 0.95 * a, anchor="l", face="mono", track=7, stroke=False)
    text(c2, f"{n}", 84, 242, 84, RED if n > 600 else CREAM, a, anchor="l", face="mono")
    if t > T["card"]:
        k = ease_out_cubic(prog(t, T["card"], T["card"] + 0.6))
        marker_words(c2, ["PROBLEMS", "CHASE", "YOU"], 1, W / 2, 360, 92, k)
        marker_words(c2, ["UNTIL", "YOU", "FACE", "THEM"], 2, W / 2, 470, 92, ease_out_cubic(prog(t, T["card"] + 0.6, T["card"] + 1.2)))
    text(c2, ea.WATERMARK, W / 2, 74, 30, CREAM, 0.80, face="mono", track=5)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    k = min(1.0, (DUR - t) / 0.4)
    return (res * clamp(k)).astype(np.uint8) if k < 0.999 else res


# ---- jobs
def part_path(i):
    return os.path.join(HERE, "parts8", f"part_{i:02d}.mp4")


def render_part(i):
    per = NF // 12
    f0, f1 = i * per, ((i + 1) * per if i < 11 else NF)
    os.makedirs(os.path.join(HERE, "parts8"), exist_ok=True)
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
    s += f" | catch at {TAU[-1]:.2f}s, {ND} dominoes"
    print(s)
    os.makedirs(os.path.join(HERE, QA), exist_ok=True)
    open(os.path.join(HERE, QA, "motion_report.txt"), "w").write(s)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, QA), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.3, 2.0, 4.0, 5.6, 7.0, 9.0, 11.0, 13.0, 14.2, 15.0, 15.7, 16.4, 17.4, 18.0, 19.0, 20.0, 21.0, 23.0]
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
        lst = os.path.join(HERE, "parts8", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
