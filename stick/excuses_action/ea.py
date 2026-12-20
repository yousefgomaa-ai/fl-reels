#!/usr/bin/env python3
"""EXCUSES vs ACTION: CLIMB STAIRS - procedural 2D stickman short, pure render_frame(t). pycairo + numpy + cv2 + ffmpeg.
Video: 1080x1920, 60 fps, 40 s, H.264 yuv420p, no audio.  Channel watermark @Two_PathsStories bottom centre.
  python3 ea.py stills            # QA stills -> qa/
  python3 ea.py motion            # QA motion report
  python3 ea.py render            # 12 parts in parallel -> excuses_action_60fps.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

W, H, FPS, DUR = 1080, 1920, 60, 40.0
NF = int(DUR * FPS)
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "Liberation Sans"
for _f in ("Bebas Neue", "Oswald"):
    if subprocess.run(["fc-list", _f], capture_output=True, text=True).stdout.strip():
        FONT = _f
        break
CONDENSE = 0.80
WATERMARK = "@Two_PathsStories"

# palette
BG = (5, 5, 8)
WHITE = (245, 246, 250)
GOLD = (120, 255, 200)          # the accent of GROWTH: mint (not the usual gold)
SAND = (196, 176, 150)
CREAM = (244, 238, 224)
INK = (22, 20, 28)
RED = (255, 84, 70)
GREY = (120, 124, 134)

# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, a, b):
    return clamp((t - a) / (b - a))


def smoothstep(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_in_out_sine(x):
    return -(math.cos(math.pi * clamp(x)) - 1) / 2


def ease_out_cubic(x):
    return 1 - (1 - clamp(x)) ** 3


def ease_in_cubic(x):
    return clamp(x) ** 3


def lerp(a, b, k):
    return a + (b - a) * k


def hn(i):
    v = math.sin(i * 12.9898) * 43758.5453
    return v - math.floor(v)


# ------------------------------------------------------------------ rig
THIGH, SHIN, TORSO, NECK, UPPER, FORE, HEADR = 40.0, 40.0, 55.0, 7.0, 30.0, 28.0, 14.0
DX, DY, NSTEP = 36.0, 52.0, 16
X0 = {"E": -700.0, "A": 300.0}
Y0 = 0.0
HIP_H = 60.0


def ik2(root, target, l1, l2, prefer):
    """two-bone IK (law of cosines); the target is clamped to the reach. returns (mid, end)"""
    rx, ry = root
    dx, dy = target[0] - rx, target[1] - ry
    d = math.hypot(dx, dy)
    mx = (l1 + l2) * 0.9995
    if d > mx:
        dx, dy, d = dx * mx / d, dy * mx / d, mx
    if d < 1e-6:
        d = 1e-6
    ux, uy = dx / d, dy / d
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    px, py = -uy, ux
    cand = [(rx + ux * a + px * h, ry + uy * a + py * h), (rx + ux * a - px * h, ry + uy * a - py * h)]
    best = max(cand, key=lambda c: (c[0] - rx) * prefer[0] + (c[1] - ry) * prefer[1])
    return best, (rx + dx, ry + dy)


def tread(lane, i):
    """foot position on step i (the top tread). steps beyond NSTEP lie on the summit platform"""
    if i <= NSTEP:
        return (X0[lane] + (i + 0.5) * DX, Y0 - i * DY)
    return (X0[lane] + (NSTEP + 0.5) * DX + (i - NSTEP) * 20.0, Y0 - NSTEP * DY)


def stair_gait(lane, s, t, fat=0.0):
    """feet on steps n (rear) and n+1 (front); the rear foot swings to n+2. returns pose dict"""
    n = int(math.floor(s))
    c = s - n
    L_even = (n % 2 == 0)
    rear_i, front_i = n, n + 1
    e = ease_in_out_sine(prog(c, 0.08, 0.92))
    a, b = tread(lane, n), tread(lane, n + 2)
    lift = 34.0 * math.sin(math.pi * e)
    rear = (lerp(a[0], b[0], e), lerp(a[1], b[1], e) - lift)
    front = tread(lane, front_i)
    # even steps use the L foot
    if L_even:
        fL, fR = rear, front
        plL, plR = (c < 0.08 or c > 0.92), True
    else:
        fL, fR = front, rear
        plL, plR = True, (c < 0.08 or c > 0.92)
    mid = ((fL[0] + fR[0]) / 2, (fL[1] + fR[1]) / 2)
    bob = 3.0 * math.sin(2 * math.pi * c)
    pelvis = (mid[0], mid[1] - HIP_H + bob)
    ph = math.pi * s
    swing = math.sin(ph) * (1 if L_even else 1)
    return dict(pelvis=pelvis, fL=fL, fR=fR, plL=plL, plR=plR, lean=math.radians(14 + 18 * fat), swing=swing, c=c, land=(rear if True else None))


# ------------------------------------------------------------------ timelines (pure functions of t)
SLOW_AT, SLOW_K = 8.6, 0.35
T_TOP = SLOW_AT + (9.16 - SLOW_AT) / SLOW_K            # the moment ACTION touches the summit


def tau(t):
    return t if t < SLOW_AT else SLOW_AT + SLOW_K * (t - SLOW_AT)


S_KEYS = [(0.0, 0.0), (8.6, 14.5), (9.16, 16.0)]


def s_action(t):
    x = tau(t)
    for (t0, s0), (t1, s1) in zip(S_KEYS, S_KEYS[1:]):
        if x <= t1:
            k = (x - t0) / (t1 - t0)
            return lerp(s0, s1, k)
    return float(NSTEP)


def fatigue(t):
    return smoothstep((t - 2.5) / 5.0)


# EXCUSES: stand, climb to 3, sit, climb to 5, shrug, sit for good
E_PLAN = [(0.0, 1.4, "sit", 0), (1.4, 1.9, "tostand", 0), (1.9, 3.4, "climb", (0, 3)), (3.4, 3.8, "tosit", 3), (3.8, 5.4, "sit", 3),
          (5.4, 5.8, "tostand", 3), (5.8, 7.0, "shrug", 3), (7.0, 7.4, "tosit", 3), (7.4, 99.0, "sit", 3)]


def e_state(t):
    for t0, t1, kind, arg in E_PLAN:
        if t0 <= t < t1:
            return kind, arg, prog(t, t0, t1)
    return "sit", 3, 1.0


def rig_E(t):
    kind, arg, k = e_state(t)
    breath = math.sin(t * 2.2)
    slump = smoothstep((t - 6.5) / 3.0)
    if kind == "stand":
        g = stair_gait("E", 0.0, t)
        return dict(g, kind=kind, lean=math.radians(4), arms="hang", slump=0.0, breath=breath)
    if kind == "climb":
        s0, s1 = arg
        g = stair_gait("E", lerp(s0, s1, ease_in_out_sine(k)), t)
        return dict(g, kind=kind, arms="swing", slump=0.0, breath=breath)
    if kind == "shrug":
        g = stair_gait("E", float(arg), t)
        return dict(g, kind=kind, lean=math.radians(2), arms="shrug", slump=0.0, breath=breath)
    # sit on tread `arg`: pelvis on the tread, knees up, feet forward on the same tread
    st = float(arg)
    fx0, fy0 = tread("E", int(arg))
    seat = (fx0 - 6.0, fy0 - 9.0)
    ft_a, ft_b = (fx0 + 24.0, fy0), (fx0 + 28.0, fy0)
    sit = dict(pelvis=seat, fL=ft_a, fR=ft_b, plL=True, plR=True, lean=math.radians(18 + 50 * slump), swing=0.0, c=0.0, kind="sit", arms="knees", slump=slump, breath=breath)
    if kind == "sit":
        return sit
    base = stair_gait("E", st, t)
    base = dict(base, kind="stand", arms="hang", slump=0.0, breath=breath)
    kk = smoothstep(k)
    if kind == "tostand":
        kk = 1 - kk
    out = dict(sit)
    for key in ("pelvis", "fL", "fR"):
        out[key] = (lerp(base[key][0], sit[key][0], kk), lerp(base[key][1], sit[key][1], kk))
    out["lean"] = lerp(base["lean"], sit["lean"], kk)
    out["arms"] = "knees" if kk > 0.5 else "hang"
    out["plL"] = out["plR"] = False
    return out


T_VICT = T_TOP


def rig_A(t):
    s = s_action(t)
    fat = fatigue(t)
    g = stair_gait("A", min(s, NSTEP - 0.001), t, fat)
    arms = "swing"
    if t >= T_VICT - 0.25:
        k = smoothstep((t - (T_VICT - 0.25)) / 0.5)
        top = (tread("A", NSTEP + 1), tread("A", NSTEP + 2))
        mid = ((top[0][0] + top[1][0]) / 2, (top[0][1] + top[1][1]) / 2)
        g2 = dict(g, pelvis=(mid[0], mid[1] - HIP_H - 6), fL=top[0], fR=top[1], plL=True, plR=True, lean=math.radians(-4))
        for key in ("pelvis", "fL", "fR"):
            g[key] = (lerp(g[key][0], g2[key][0], k), lerp(g[key][1], g2[key][1], k))
        g["lean"] = lerp(g["lean"], g2["lean"], k)
        g["plL"] = g["plR"] = True
        arms = "victory" if k > 0.35 else "swing"
    # effort tremor, heavy breathing
    tr = fat * 1.6
    g["pelvis"] = (g["pelvis"][0] + tr * math.sin(t * 53.0), g["pelvis"][1] + tr * math.sin(t * 61.0) * 0.8 + 1.5 * fat * math.sin(t * 6.0))
    return dict(g, kind="climb", arms=arms, slump=0.0, breath=math.sin(t * (4 + 5 * fat)))


def surrender(t):
    return smoothstep((t - 5.8) / 2.4)


def cone_E(t):
    if t < 4.5:
        return 1.0
    if t < 8.0:
        fl = 0.5 + 0.5 * math.sin(t * 31.0) * math.sin(t * 17.0)
        return lerp(1.0, 0.25, prog(t, 4.5, 8.0)) * (0.55 + 0.45 * fl)
    return 0.0


def aura(t):
    a = 0.6 * smoothstep((t - 2.5) / 7.0)
    if t >= T_VICT:
        a = lerp(a, 1.0, smoothstep((t - T_VICT) / 0.8))
    return a


def day_of(t):
    keys = [(0.0, 1), (4.0, 40), (8.6, 220), (10.2, 365)]
    if t < 0.0:
        return 1
    for (t0, d0), (t1, d1) in zip(keys, keys[1:]):
        if t <= t1:
            return int(round(lerp(d0, d1, ease_in_out_sine(prog(t, t0, t1)) * 0.4 + prog(t, t0, t1) * 0.6)))
    return 365


def skill_E(t):
    return 0.30 * smoothstep((t - 1.0) / 3.0) - 0.07 * smoothstep((t - 14) / 10.0) * (t > 14)


def skill_A(t):
    return 0.03 + 0.97 * (s_action(t) / 36.0) ** 1.1


def overtake_time():
    for q in range(500, 3000):
        t = q / 100
        if skill_A(t) > skill_E(t) + 0.01:
            return t
    return 9.0


T_OVER = overtake_time()
SHAKES = [(8.0, 12.0), (T_TOP, 18.0)]

# ------------------------------------------------------------------ camera
CAM_KEYS = [  # (t, target, zoom, rot_deg, off_x, off_y)
    (0.0, "A", 2.9, 0, 80, -50), (0.9, "A", 2.7, 0, 80, -50), (1.4, "E", 3.1, 0, 60, -40), (2.4, "E", 3.1, 0, 60, -40),
    (3.2, "A", 2.6, 0, 80, -50), (4.8, "A", 2.7, 0, 80, -50), (5.6, "E", 3.0, -4, 60, -40), (8.2, "E", 3.4, -6, 60, -40),
    (8.9, "A", 2.7, 0, 80, -50), (T_TOP - 0.7, "A", 3.2, 0, 70, -60), (T_TOP + 0.3, "A", 3.4, 0, 20, -70),
    (T_TOP + 1.4, "wide2", 0.50, 0, 0, 0), (12.0, "wide2", 0.46, 0, 0, 0)]


def cam_target(name, t):
    if name == "wide":
        return (-260.0, -380.0)
    if name == "wide2":
        return (-150.0, -330.0)
    p = (rig_A(t) if name == "A" else rig_E(t))["pelvis"]
    return p


def camera(t):
    ks = CAM_KEYS
    i = 0
    while i < len(ks) - 2 and t >= ks[i + 1][0]:
        i += 1
    a, b = ks[i], ks[i + 1]
    k = ease_in_out_sine(prog(t, a[0], b[0]))
    pa, pb = cam_target(a[1], t), cam_target(b[1], t)
    cx = lerp(pa[0] + a[4], pb[0] + b[4], k)
    cy = lerp(pa[1] + a[5], pb[1] + b[5], k)
    z = math.exp(lerp(math.log(a[2]), math.log(b[2]), k))
    if a[1] != b[1] and a[1] in ("A", "E") and b[1] in ("A", "E"):        # cross-lane move: pull back so both lanes stay in the picture
        z *= 1.0 - 0.80 * math.sin(math.pi * k)
    rot = math.radians(lerp(a[3], b[3], k))
    # handheld drift + screen shake on the big hits
    cx += 3.0 / z * math.sin(t * 1.3) + 2.0 / z * math.sin(t * 2.9)
    cy += 3.0 / z * math.sin(t * 1.7 + 1.0)
    sx = sy = 0.0
    for te, amp in SHAKES:
        if t >= te:
            e = amp * math.exp(-(t - te) * 6.0)
            sx += e * math.sin((t - te) * 41.0 + te)
            sy += e * math.cos((t - te) * 37.0 + te * 2)
    return cx, cy, z, rot, sx, sy


def w2s(p, cam):
    cx, cy, z, rot, sx, sy = cam
    x, y = (p[0] - cx) * z, (p[1] - cy) * z
    c, s = math.cos(rot), math.sin(rot)
    return (W / 2 + x * c - y * s + sx, H / 2 + x * s + y * c + sy)


# ------------------------------------------------------------------ drawing helpers
def col(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def _capsule_path(ctx, p0, p1, r0, r1):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy) or 1e-6
    ux, uy = dx / d, dy / d
    px, py = -uy, ux
    ap = math.atan2(py, px)
    ctx.new_path()
    ctx.move_to(p0[0] + px * r0, p0[1] + py * r0)
    ctx.line_to(p1[0] + px * r1, p1[1] + py * r1)
    ctx.arc_negative(p1[0], p1[1], r1, ap, ap - math.pi)                 # the far cap bulges forward
    ctx.line_to(p0[0] - px * r0, p0[1] - py * r0)
    ctx.arc_negative(p0[0], p0[1], r0, ap + math.pi, ap)                 # the near cap bulges backward
    ctx.close_path()
    return px, py


def capsule(ctx, p0, p1, r0, r1, base, far=False, grad=True, outline=2.3):
    if outline:
        capsule(ctx, p0, p1, r0 + outline, r1 + outline, (12, 12, 18), False, False, 0.0)
    _capsule_path(ctx, p0, p1, r0, r1)
    c0 = shade(base, 0.72) if far else base
    if grad:
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        rr = max(r0, r1)
        g = cairo.LinearGradient(mx - 0.7 * rr, my - 0.7 * rr, mx + 0.7 * rr, my + 0.7 * rr)
        g.add_color_stop_rgb(0, *col(shade(c0, 1.10))[:3])
        g.add_color_stop_rgb(0.5, *col(c0)[:3])
        g.add_color_stop_rgb(1, *col(shade(c0, 0.62))[:3])
        ctx.set_source(g)
    else:
        ctx.set_source_rgb(*col(c0)[:3])
    ctx.fill()


def limb(ctx, pts, radii, base, far=False):
    """a whole limb (2-3 bones) drawn as ONE shape: all black outlines first, then the fills, so the joints have no seams, rings or holes"""
    segs = list(zip(pts[:-1], pts[1:], radii[:-1], radii[1:]))
    for a, b, ra, rb in segs:
        capsule(ctx, a, b, ra + 2.3, rb + 2.3, (12, 12, 18), False, False, 0.0)
    for a, b, ra, rb in segs:
        capsule(ctx, a, b, ra, rb, base, far, True, 0.0)


def disc(ctx, p, r, c, a=1.0, outline=0.0):
    if outline:
        disc(ctx, p, r + outline, (12, 12, 18), a)
    ctx.new_path()
    ctx.arc(p[0], p[1], r, 0, 2 * math.pi)
    ctx.set_source_rgba(*col(c, a))
    ctx.fill()


def radial(ctx, p, r, c, a, op=cairo.OPERATOR_ADD):
    g = cairo.RadialGradient(p[0], p[1], 0, p[0], p[1], r)
    g.add_color_stop_rgba(0, *col(c, a))
    g.add_color_stop_rgba(1, *col(c, 0.0))
    ctx.save()
    ctx.set_operator(op)
    ctx.set_source(g)
    ctx.arc(p[0], p[1], r, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def draw_char(ctx, r, who, t, tint=0.0, flat=None):
    """who: 'A' (gold headband, wide) or 'E' (dark cap, slim). r: rig pose dict. 28 % darker far limbs, tapered capsules"""
    wide = (1.2 if who == "A" else 0.92) * r.get("bulk", 1.0)
    body = r.get("skin") or ((245, 246, 250) if who == "A" else (206, 210, 220))
    body = tuple(int(lerp(body[i], GREY[i], tint)) for i in range(3))
    if flat:
        body = flat
    pel = r["pelvis"]
    lean = r["lean"]
    for ft_ in (() if flat else (r["fL"], r["fR"])):                  # contact shadow on the step
        ctx.save()
        ctx.translate(ft_[0] + 4, ft_[1] + 1)
        ctx.scale(1, 0.22)
        gsh = cairo.RadialGradient(0, 0, 0, 0, 0, 30)
        gsh.add_color_stop_rgba(0, 0, 0, 0, 0.55)
        gsh.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        ctx.set_source(gsh)
        ctx.arc(0, 0, 30, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
    sl = r.get("slump", 0.0)
    ang = lean
    N = (pel[0] + math.sin(ang) * TORSO, pel[1] - math.cos(ang) * TORSO)
    dirN = (math.sin(ang), -math.cos(ang))
    br = r.get("breath", 0.0)
    head_ang = ang + (0.35 * sl if r["kind"] == "sit" else 0.0) + 0.05 * br
    hdir = (math.sin(head_ang), -math.cos(head_ang))
    head = (N[0] + hdir[0] * (NECK + HEADR), N[1] + hdir[1] * (NECK + HEADR))
    sh = (N[0] - dirN[0] * 5, N[1] - dirN[1] * 5)
    prefer_leg = (1.0, 0.1)
    # legs: L is far, R is near
    kL, aL = ik2(pel, r["fL"], THIGH, SHIN, prefer_leg)
    kR, aR = ik2(pel, r["fR"], THIGH, SHIN, prefer_leg)
    if "kL" in r:
        kL, aL = r["kL"], r["fL"]
    if "kR" in r:
        kR, aR = r["kR"], r["fR"]
    # arm targets
    sw = r.get("swing", 0.0)
    mode = r.get("arms", "swing")
    if mode == "swing":
        hN = (sh[0] + 20 * sw + 6, sh[1] + 36)
        hF = (sh[0] - 20 * sw + 6, sh[1] + 36)
    elif mode == "hang":
        hN, hF = (sh[0] + 4, sh[1] + 52), (sh[0] - 2, sh[1] + 52)
    elif mode == "shrug":
        k = 0.5 + 0.5 * math.sin(t * 5.0)
        hN, hF = (sh[0] + 30, sh[1] + 12 - 8 * k), (sh[0] + 18, sh[1] + 16 - 8 * k)
    elif mode == "jump":
        hN, hF = (sh[0] + 30, sh[1] - 34), (sh[0] + 20, sh[1] - 38)
    elif mode == "given":
        hN, hF = r["hN"], r["hF"]
    elif mode == "victory":
        pump = 5 * math.sin(t * 9.0)
        hN, hF = (sh[0] + 26, sh[1] - 56 + pump), (sh[0] - 22, sh[1] - 58 - pump)
    else:  # knees: elbows on knees
        hN, hF = (kR[0] - 4, kR[1] - 6), (kL[0] - 8, kL[1] - 6)
    eN, hN = ik2(sh, hN, UPPER, FORE, (-0.4, 1.0))
    eF, hF = ik2(sh, hF, UPPER, FORE, (-0.4, 1.0))
    if "eN" in r:
        eN, hN = r["eN"], r["hN"]
    if "eF" in r:
        eF, hF = r["eF"], r["hF"]
    # far limbs first
    limb(ctx, [sh, eF, hF], [4.8 * wide, 3.8 * wide, 3.2 * wide], body, far=True)
    disc(ctx, hF, 4.2 * wide, shade(body, 0.72))
    limb(ctx, [pel, kL, aL, (aL[0] + 11, aL[1] + 1)], [7.6 * wide, 5.6 * wide, 4.0, 3.2], body, far=True)
    # torso (tapered, wider for ACTION), neck, head
    capsule(ctx, pel, N, 10.5 * wide, 9.0 * wide, body)
    capsule(ctx, N, (N[0] + dirN[0] * NECK, N[1] + dirN[1] * NECK), 4.2, 3.8, body)
    disc(ctx, head, HEADR, body, 1.0, 2.2)
    if not flat:
        # directional shadow on the head (lower right)
        ctx.save()
        ctx.new_path()
        ctx.arc(head[0], head[1], HEADR, 0, 2 * math.pi)
        ctx.clip()
        g = cairo.LinearGradient(head[0] - HEADR, head[1] - HEADR, head[0] + HEADR, head[1] + HEADR)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.20)
        g.add_color_stop_rgba(0.5, 0, 0, 0, 0.0)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.42)
        ctx.set_source(g)
        ctx.paint()
        ctx.restore()
    if who == "A":                                                 # the hero's red scarf: a knot at the neck and a tail that flutters behind him
        sc_col = flat or (226, 50, 52)
        base_pts = [(N[0] - 2, N[1] + 3)]
        for i in range(1, 8):
            f = i / 7.0
            base_pts.append((N[0] - 4 - 54 * f - 4 * math.sin(t * 9 - i), N[1] + 3 + 6 * f + 7 * math.sin(t * 12 - i * 0.9) * f))
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(len(base_pts) - 1):
            wd = 9.5 - 1.1 * i
            ctx.set_source_rgba(0.05, 0.02, 0.03, 1.0)
            ctx.set_line_width(wd + 2.4)
            ctx.move_to(*base_pts[i])
            ctx.line_to(*base_pts[i + 1])
            ctx.stroke()
            ctx.set_source_rgba(*col(sc_col, 1.0))
            ctx.set_line_width(wd)
            ctx.move_to(*base_pts[i])
            ctx.line_to(*base_pts[i + 1])
            ctx.stroke()
        disc(ctx, (N[0] - 1, N[1] + 3), 6.5, sc_col, 1.0, 1.6)
    else:                                                          # dark cap with a bill
        ctx.set_source_rgba(*col((38, 42, 58)))
        ctx.new_path()
        ctx.arc(head[0], head[1], HEADR + 0.8, math.radians(180), math.radians(360))
        ctx.close_path()
        ctx.fill()
        ctx.new_path()
        ctx.move_to(head[0] + 2, head[1] - 3)
        ctx.line_to(head[0] + HEADR + 11, head[1] - 1)
        ctx.line_to(head[0] + HEADR + 9, head[1] + 2)
        ctx.line_to(head[0] + 2, head[1] - 0.5)
        ctx.close_path()
        ctx.fill()
    # near limbs on top
    limb(ctx, [pel, kR, aR, (aR[0] + 11, aR[1] + 1)], [7.6 * wide, 5.6 * wide, 4.0, 3.2], body)
    limb(ctx, [sh, eN, hN], [4.8 * wide, 3.8 * wide, 3.2 * wide], body)
    if False:                                                      # (wristbands removed: the hero's only accessory is the red scarf)
        for e_, h_ in ((eN, hN), (eF, hF)):
            d = math.hypot(h_[0] - e_[0], h_[1] - e_[1]) or 1
            p0 = (h_[0] - (h_[0] - e_[0]) / d * 7, h_[1] - (h_[1] - e_[1]) / d * 7)
            ctx.set_source_rgba(*col(GOLD))
            ctx.set_line_width(7.0)
            ctx.move_to(*p0)
            ctx.line_to(h_[0] - (h_[0] - e_[0]) / d * 2, h_[1] - (h_[1] - e_[1]) / d * 2)
            ctx.stroke()
    disc(ctx, hN, 4.4 * wide, body, 1.0, 1.6)
    rim = (150, 255, 215) if who == "A" else (255, 170, 120)
    if not flat:
        radial(ctx, (N[0] + 6, N[1] + 6), 70, rim, 0.16 if who == "A" else 0.10)
    return dict(head=head, pel=pel, N=N, hands=(hN, hF), feet=(aL, aR))


# ------------------------------------------------------------------ world
def mix3(a, b, k):
    return [lerp(a[i], b[i], k) for i in range(3)]


def sky_and_city(ctx, t, cam):
    cx, cy, z, rot, sx, sy = cam
    alt = clamp(-cy / (NSTEP * DY))
    dawn = smoothstep((t - 9.5) / 2.5)
    k1, k2 = smoothstep(alt / 0.5), smoothstep((alt - 0.5) / 0.5)
    top = mix3(mix3((5, 5, 8), (8, 10, 26), k1), (2, 3, 10), k2)
    bot = mix3(mix3((34, 26, 38), (62, 74, 118), k1), (44, 28, 66), k2)
    top, bot = mix3(top, (34, 22, 50), dawn), mix3(bot, (214, 124, 66), dawn)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *[v / 255 for v in top])
    g.add_color_stop_rgb(1, *[v / 255 for v in bot])
    ctx.set_source(g)
    ctx.paint()
    sa = smoothstep((alt - 0.30) / 0.4) * (1 - 0.7 * dawn)
    if sa > 0.02:                                                   # stars appear as he climbs
        for i in range(140):
            px = (hn(i) * W - cx * z * 0.02) % W
            py = (hn(i + 300) * H * 0.9 - cy * z * 0.03) % H
            tw = 0.6 + 0.4 * math.sin(t * (1.5 + 3 * hn(i + 9)) + i)
            ctx.set_source_rgba(1, 1, 1, sa * tw * (0.3 + 0.7 * hn(i + 5)))
            ctx.arc(px, py, 0.8 + 1.6 * hn(i + 11), 0, 2 * math.pi)
            ctx.fill()
    ca = 1 - smoothstep((alt - 0.12) / 0.33)
    if ca > 0.02:                                                   # the city slides away below him
        ctx.push_group()
        for layer, (par, hmax, c0) in enumerate(((0.10, 520, (14, 15, 26)), (0.20, 380, (10, 11, 20)))):
            ctx.set_source_rgb(*[v / 255 for v in c0])
            x = -((cx * z * par) % 140) - 140
            i0 = int((cx * z * par) // 140)
            k = 0
            off = cy * z * 0.12 * (1 + layer)
            while x < W + 140:
                hh = 140 + hn(i0 + k + layer * 50) * hmax
                ww = 100 + hn(i0 + k * 3 + layer * 9) * 60
                top_ = H * 0.62 - hh - off
                ctx.rectangle(x, top_, ww, H * 2)
                ctx.fill()
                for wy in range(int(top_) + 14, int(H * 0.62 + 200 - off), 34):
                    for wx in range(int(x) + 12, int(x + ww) - 10, 24):
                        if hn(wx * 0.37 + wy * 1.91 + layer) < 0.20:
                            ctx.set_source_rgba(1.0, 0.82, 0.45, 0.5 + 0.2 * hn(wy))
                            ctx.rectangle(wx, wy, 8, 12)
                            ctx.fill()
                            ctx.set_source_rgb(*[v / 255 for v in c0])
                x += ww + 12 + 20 * hn(i0 + k)
                k += 1
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(ca)
    for i in range(46):                                            # drifting dust
        px = (hn(i) * W + t * (6 + 10 * hn(i + 1)) * 4 - cx * z * 0.05) % W
        py = (hn(i + 100) * H - t * 12 * (0.4 + hn(i + 2)) + cy * z * 0.04) % H
        ctx.set_source_rgba(1, 0.9, 0.7, 0.10 + 0.10 * hn(i + 7))
        ctx.arc(px, py, 1.5 + 2.0 * hn(i + 9), 0, 2 * math.pi)
        ctx.fill()


CLOUD_Y = -470.0


def cloud_sea(ctx, t, cam, front):
    """a sea of cloud at 900 units: behind the stairs it is the floor of the sky, in front it veils the lower steps"""
    alt = clamp(-cam[1] / (NSTEP * DY))
    a = smoothstep((alt - 0.22) / 0.25)
    if front:
        a *= 0.55
    if a < 0.02:
        return
    if not front:                                                   # the sheet that hides the city below the clouds
        g = cairo.LinearGradient(0, CLOUD_Y - 40, 0, CLOUD_Y + 700)
        g.add_color_stop_rgba(0, 0.74, 0.78, 0.92, 0.0)
        g.add_color_stop_rgba(0.10, 0.50, 0.55, 0.78, 0.92 * a)
        g.add_color_stop_rgba(1, 0.17, 0.19, 0.32, 0.97 * a)
        ctx.set_source(g)
        ctx.rectangle(-4000, CLOUD_Y - 40, 8000, 2400)
        ctx.fill()
    for i in range(34):
        x = -2800 + i * 190 + 60 * math.sin(t * 0.25 + i) + (0 if not front else 90)
        y = CLOUD_Y + (hn(i + (7 if front else 0)) - 0.5) * (70 if not front else 50) + (24 if front else 0)
        rr = 220 + 120 * hn(i + 31)
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1.0, 0.26)
        gg = cairo.RadialGradient(0, 0, 0, 0, 0, rr)
        gg.add_color_stop_rgba(0, 0.93, 0.95, 1.0, (0.34 if not front else 0.17) * a)
        gg.add_color_stop_rgba(1, 0.80, 0.85, 1.0, 0.0)
        ctx.set_source(gg)
        ctx.arc(0, 0, rr, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()


def _step_times():
    ts = []
    q = 0.0
    for i in range(NSTEP + 3):
        while s_action(q) < i + 1 and q < 60:
            q += 0.02
        ts.append(q)
    return ts


T_STEP = _step_times()


def draw_stairs(ctx, lane, t, lit):
    x0 = X0[lane]
    for i in range(0, NSTEP + 1):
        x, y = x0 + i * DX, Y0 - i * DY
        g = cairo.LinearGradient(x, y, x, y + 400)
        g.add_color_stop_rgb(0, *[v / 255 for v in (46, 50, 68)])
        g.add_color_stop_rgb(1, *[v / 255 for v in (14, 15, 22)])
        ctx.set_source(g)
        ctx.rectangle(x, y, DX + 0.6, 900)
        ctx.fill()
        glow = 0.0
        if lane == "A" and i < len(T_STEP) and t > T_STEP[i]:
            age = t - T_STEP[i]
            glow = 0.40 + 0.60 * math.exp(-age * 2.2)
        if glow > 0.01:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            gg = cairo.LinearGradient(x, y, x, y + 70)
            gg.add_color_stop_rgba(0, *col(GOLD, 0.34 * glow))
            gg.add_color_stop_rgba(1, *col(GOLD, 0.0))
            ctx.set_source(gg)
            ctx.rectangle(x, y, DX, 70)
            ctx.fill()
            ctx.restore()
            ctx.set_source_rgba(1.0, 0.82, 0.38, 0.55 + 0.45 * glow)
        else:
            ctx.set_source_rgba(0.50, 0.60, 0.86, 0.55) if lane == "E" else ctx.set_source_rgba(0.62, 0.66, 0.82, 0.5)
        ctx.set_line_width(3.4 if glow > 0.01 else 3.0)
        ctx.move_to(x, y)
        ctx.line_to(x + DX, y)
        ctx.stroke()
        ctx.set_source_rgba(0.05, 0.05, 0.08, 0.6)
        ctx.move_to(x, y)
        ctx.line_to(x, y + DY)
        ctx.stroke()
    # base slab and the summit platform
    ctx.set_source_rgb(0.07, 0.07, 0.10)
    ctx.rectangle(x0 - 600, Y0, 600, 900)
    ctx.fill()
    px, py = x0 + (NSTEP + 1) * DX, Y0 - NSTEP * DY
    ctx.set_source_rgb(0.20, 0.21, 0.30)
    ctx.rectangle(px, py, 220, 900)
    ctx.fill()
    ctx.set_source_rgba(1, 0.8, 0.3, 0.95 if lane == "A" else 0.4)
    ctx.set_line_width(4)
    ctx.move_to(px, py)
    ctx.line_to(px + 220, py)
    ctx.stroke()


def light_cone(ctx, who, rig, inten, color=None):
    color = color or ((150, 255, 215) if who == "A" else (255, 196, 140))
    if inten <= 0.01:
        return
    p = rig["pelvis"]
    top = (p[0], p[1] - 420)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    g = cairo.LinearGradient(top[0], top[1], top[0], p[1] + 80)
    g.add_color_stop_rgba(0, *col(color, 0.30 * inten))
    g.add_color_stop_rgba(1, *col(color, 0.05 * inten))
    ctx.set_source(g)
    ctx.move_to(top[0] - 14, top[1])
    ctx.line_to(top[0] + 14, top[1])
    ctx.line_to(p[0] + 150, p[1] + 90)
    ctx.line_to(p[0] - 150, p[1] + 90)
    ctx.close_path()
    ctx.fill()
    ctx.restore()
    radial(ctx, top, 46, (240, 255, 240) if who == "A" else (255, 232, 200), 0.9 * inten)


def particles(ctx, t, who, rig, parts):
    """sweat, embers, step dust, summit sparks: stateless (functions of t)"""
    pel = rig["pelvis"]
    head = parts["head"]
    if who == "A":
        f = fatigue(t)
        if f > 0.2:
            for i in range(14):
                t0 = 12.0 + i * 0.37 + (t // 6) * 0.0
                age = (t - 8.0 * 0 - (i * 0.37 + hn(i) * 0.2)) % 2.6
                if age < 0.9:
                    px = head[0] + (hn(i + 3) - 0.5) * 18 - age * 22
                    py = head[1] - 6 + age * 20 + 0.5 * 420 * age * age
                    ctx.set_source_rgba(0.75, 0.88, 1.0, 0.8 * (1 - age / 0.9) * f)
                    ctx.arc(px, py, 2.4, 0, 2 * math.pi)
                    ctx.fill()
        a = aura(t)
        if a > 0.25:                                               # red embers rising
            for i in range(34):
                ph = (t * (0.5 + 0.5 * hn(i)) + hn(i + 20)) % 1.0
                px = pel[0] + (hn(i + 40) - 0.5) * 170 + 24 * math.sin(t * 4 + i)
                py = pel[1] + 70 - ph * 300
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                ctx.set_source_rgba(1.0, 0.25 + 0.3 * (1 - ph), 0.1, (1 - ph) * a)
                ctx.arc(px, py, 2.2 + 2 * hn(i + 7), 0, 2 * math.pi)
                ctx.fill()
                ctx.restore()
        if t >= T_TOP:                                             # golden sparks at the summit
            age = t - T_TOP
            for i in range(60):
                ang = hn(i) * 2 * math.pi
                v = 120 + 380 * hn(i + 80)
                px = pel[0] + math.cos(ang) * v * age * 0.9
                py = pel[1] - 40 + math.sin(ang) * v * age * 0.9 + 0.5 * 600 * age * age
                al = max(0.0, 1 - age / 1.6)
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                ctx.set_source_rgba(1.0, 0.8, 0.3, al)
                ctx.arc(px, py, 3.0, 0, 2 * math.pi)
                ctx.fill()
                ctx.restore()
    # dust puffs where a foot lands
    if rig["kind"] in ("climb",) and who in ("A", "E") and rig.get("arms") != "victory":
        c = rig["c"]
        age = ((c - 0.92) % 1.0)
        if age < 0.3:
            n = int(math.floor(s_action(t))) if who == "A" else 0
            lf = rig["fL"] if (int(math.floor(s_action(t))) % 2 == 0) else rig["fR"]
            ctx.set_source_rgba(0.7, 0.7, 0.8, 0.30 * (1 - age / 0.3))
            ctx.arc(lf[0] - 4, lf[1] - 3, 6 + 28 * age, 0, 2 * math.pi)
            ctx.fill()


def draw_world(ctx, t, cam):
    cx, cy, z, rot, sx, sy = cam
    ctx.save()
    ctx.translate(W / 2 + sx, H / 2 + sy)
    ctx.rotate(rot)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    rE, rA = rig_E(t), rig_A(t)
    surr = surrender(t)
    cxE, cxA = X0["E"] + (NSTEP / 2) * DX, X0["A"] + (NSTEP / 2) * DX
    wa = smoothstep(clamp((cam[0] - cxE) / (cxA - cxE)))
    fin = 1 - smoothstep(prog(t, T_TOP + 0.3, T_TOP + 1.5))
    dim = {"E": 0.5 * wa * fin, "A": 0.5 * (1 - wa) * fin}
    cloud_sea(ctx, t, cam, False)
    # lane E
    draw_stairs(ctx, "E", t, True)
    light_cone(ctx, "E", rE, cone_E(t))
    pe = draw_char(ctx, rE, "E", t, tint=surr)
    particles(ctx, t, "E", rE, pe)
    # lane A
    draw_stairs(ctx, "A", t, True)
    px, py = X0["A"] + (NSTEP + 1) * DX + 110, Y0 - NSTEP * DY
    beacon = 0.35 + 0.65 * smoothstep((t - 8.0) / 24.0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    g = cairo.LinearGradient(px, py - 2200, px, py)
    g.add_color_stop_rgba(0, *col(GOLD, 0.0))
    g.add_color_stop_rgba(1, *col(GOLD, 0.22 * beacon))
    ctx.set_source(g)
    ctx.rectangle(px - 40, py - 2200, 80, 2200)
    ctx.fill()
    ctx.restore()
    radial(ctx, (px, py - 30), 260, GOLD, 0.55 * beacon)
    light_cone(ctx, "A", rA, 1.0)
    a = aura(t)
    if a > 0.02:
        radial(ctx, (rA["pelvis"][0], rA["pelvis"][1] - 30), 140 + 260 * a, (255, 40, 30), 0.55 * a)
        radial(ctx, (rA["pelvis"][0], rA["pelvis"][1] - 30), 70 + 100 * a, (255, 120, 60), 0.35 * a)
    pa = draw_char(ctx, rA, "A", t)
    particles(ctx, t, "A", rA, pa)
    cloud_sea(ctx, t, cam, True)
    # lane dimming, drawn last so it covers stairs and character of the unfocused lane
    for lane, d in dim.items():
        if d > 0.01:
            ctx.set_source_rgba(0.02, 0.02, 0.04, d)
            ctx.rectangle(X0[lane] - 700, -2600, NSTEP * DX + 1500, 3400)
            ctx.fill()
    ctx.restore()
    return pe, pa


# ------------------------------------------------------------------ post + UI
_VIG = None


def vignette():
    global _VIG
    if _VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
        _VIG = np.clip(1.05 - 0.55 * d ** 2, 0.35, 1.0)[..., None]
    return _VIG


def post(bgra, t):
    rgb = bgra[..., :3].astype(np.float32)
    small = cv2.resize(rgb, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    b = np.clip(small - 170.0, 0, None)
    b = cv2.GaussianBlur(b, (0, 0), 7)
    big = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
    k = 0.60 + 0.5 * aura(t)
    out = rgb + big * k
    out *= vignette()
    return np.clip(out, 0, 255).astype(np.uint8)


FACES = {"cond": (FONT, cairo.FONT_SLANT_NORMAL, CONDENSE), "mono": ("Liberation Mono", cairo.FONT_SLANT_NORMAL, 1.0),
         "serif": ("Liberation Serif", cairo.FONT_SLANT_ITALIC, 1.0), "serifu": ("Liberation Serif", cairo.FONT_SLANT_NORMAL, 1.0)}


def _setup(ctx, size, face):
    fam, slant, wf = FACES[face]
    ctx.select_font_face(fam, slant, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_matrix(cairo.Matrix(size * wf, 0, 0, size, 0, 0))


def text_w(ctx, s, size, face="cond", track=0.0):
    ctx.save()
    _setup(ctx, size, face)
    w = sum(ctx.text_extents(ch).x_advance for ch in s) + track * max(0, len(s) - 1) if track else ctx.text_extents(s).x_advance
    ctx.restore()
    return w


def text(ctx, s, x, y, size, color, alpha=1.0, anchor="c", stroke=True, face="cond", track=0.0):
    ctx.save()
    _setup(ctx, size, face)
    w = text_w(ctx, s, size, face, track)
    ox = x - w / 2 if anchor == "c" else x - w if anchor == "r" else x

    def draw(px, py, fn):
        if track:
            cx_ = px
            for ch in s:
                ctx.move_to(cx_, py)
                fn(ch)
                cx_ += ctx.text_extents(ch).x_advance + track
        else:
            ctx.move_to(px, py)
            fn(s)
    if stroke:
        ctx.set_source_rgba(0, 0, 0, 0.55 * alpha)
        draw(ox + size * 0.03, y + size * 0.04, ctx.show_text)
    ctx.set_source_rgba(*col(color, alpha))
    draw(ox, y, ctx.show_text)
    ctx.restore()
    return w


def rrect(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


BUBBLES = [  # (who, t0, t1, words (<= 4), index of the red word)
    ("E", 0.2, 1.9, ["NOT", "TODAY"], 1), ("A", 2.5, 3.7, ["JUST", "START"], 1), ("E", 4.0, 5.4, ["TOO", "TIRED"], 1),
    ("E", 6.0, 7.3, ["TOO", "HARD"], 1), ("A", 5.0, 6.3, ["ONE", "MORE"], 1)]


def bubble(ctx, who, t0, t1, words, red, t, cam, pe, pa):
    if not (t0 <= t <= t1):
        return
    head = (pe if who == "E" else pa)["head"]
    sp = w2s((head[0], head[1] - 36), cam)
    if not (120 < sp[0] < W - 120 and 330 < sp[1] < 1450):
        return
    z = cam[2]
    k = ease_out_cubic(prog(t, t0, t0 + 0.22)) * (1 - ease_in_cubic(prog(t, t1 - 0.2, t1)))
    if k < 0.02:
        return
    size = 64
    ws = [text_w(ctx, w_, size) for w_ in words]
    tw = sum(ws) + 22 * (len(words) - 1)
    bw, bh = tw + 56, size * 1.35
    bx, by = sp[0] - bw / 2, sp[1] - bh - 60 * min(1.0, z / 2.5)
    bx = clamp(bx, 30, W - bw - 30)
    by = clamp(by, 150, H - 400)
    ctx.save()
    ctx.translate(bx + bw / 2, by + bh / 2)
    ctx.scale(k, k)
    ctx.translate(-(bx + bw / 2), -(by + bh / 2))
    tx_ = clamp(sp[0], bx + 34, bx + bw - 34)
    ctx.new_path()
    ctx.move_to(tx_ - 16, by + bh - 2)
    ctx.line_to(sp[0] + 4, by + bh + 30)
    ctx.line_to(tx_ + 12, by + bh - 2)
    ctx.close_path()
    ctx.set_source_rgba(*col(CREAM, 0.97))
    ctx.fill_preserve()
    ctx.set_source_rgba(*col(INK, 1.0))
    ctx.set_line_width(4)
    ctx.stroke()
    rrect(ctx, bx, by, bw, bh, 26)
    ctx.set_source_rgba(*col(CREAM, 0.97))
    ctx.fill_preserve()
    ctx.set_source_rgba(*col(INK, 1.0))
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.new_path()
    ctx.move_to(tx_ - 13, by + bh - 2)
    ctx.line_to(tx_ + 9, by + bh - 2)
    ctx.set_source_rgba(*col(CREAM, 0.97))
    ctx.set_line_width(7)
    ctx.stroke()
    x = bx + 28
    for i, w_ in enumerate(words):
        text(ctx, w_, x, by + bh * 0.72, size, RED if i == red else INK, anchor="l", stroke=False)
        x += ws[i] + 22
    ctx.restore()


def ui(ctx, t, cam, pe, pa):
    # day counter
    if t >= 0.3:
        a = smoothstep(prog(t, 0.3, 0.8))
        d = day_of(t)
        w1, w2 = text_w(ctx, "DAY", 78), text_w(ctx, str(d), 128)
        x0 = W / 2 - (w1 + 22 + w2) / 2
        text(ctx, "DAY", x0, 232, 78, WHITE, 0.75 * a, anchor="l")
        text(ctx, str(d), x0 + w1 + 22, 240, 128, GOLD if t < T_TOP else WHITE, a, anchor="l")
    # name tags
    for who, nm, c in (("E", "EXCUSES", GREY), ("A", "ACTION", GOLD)):
        if 0.2 < t < T_TOP + 0.2 and not any(b_[0] == who and b_[1] <= t <= b_[2] for b_ in BUBBLES):
            head = (pe if who == "E" else pa)["head"]
            p = w2s((head[0], head[1] - 52), cam)
            if 40 < p[0] < W - 40 and 120 < p[1] < H - 300:
                text(ctx, nm, p[0], p[1], 46, c, 0.9 * smoothstep(prog(t, 0.2, 0.7)))
    for b in BUBBLES:
        bubble(ctx, *b, t, cam, pe, pa)
    # live skill graph
    if t > 1.0:
        gx, gy, gw, gh = 60, 1560, 960, 250
        rrect(ctx, gx, gy, gw, gh, 26)
        ctx.set_source_rgba(0.03, 0.03, 0.06, 0.78)
        ctx.fill()
        text(ctx, "SKILL", gx + 26, gy + 52, 40, WHITE, 0.7, anchor="l", stroke=False)
        n = 140
        for who, fn, c in (("E", skill_E, GREY), ("A", skill_A, GOLD)):
            ctx.new_path()
            tt0 = 1.0
            last = None
            for i in range(n + 1):
                tt = tt0 + (min(t, DUR) - tt0) * i / n
                x = gx + 30 + (gw - 60) * (tt - tt0) / (DUR - tt0)
                y = gy + gh - 28 - (gh - 90) * clamp(fn(tt) / 1.0)
                (ctx.move_to if i == 0 else ctx.line_to)(x, y)
                last = (x, y)
            ctx.set_source_rgba(*col(c, 0.95))
            ctx.set_line_width(6)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.stroke()
            if last:
                disc(ctx, last, 9, c)
        if t > T_OVER:                                              # the overtake: golden flash + pulse ring
            age = t - T_OVER
            x = gx + 30 + (gw - 60) * (T_OVER - 1.0) / (DUR - 1.0)
            y = gy + gh - 28 - (gh - 90) * skill_A(T_OVER)
            if age < 1.2:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                ctx.set_source_rgba(*col(GOLD, 0.8 * (1 - age / 1.2)))
                ctx.set_line_width(5)
                ctx.arc(x, y, 14 + 90 * ease_out_cubic(age / 1.2), 0, 2 * math.pi)
                ctx.stroke()
                ctx.restore()
    # ending
    if t > T_TOP + 0.9:
        k = ease_out_cubic(prog(t, T_TOP + 0.9, T_TOP + 1.5))
        wA, wW = text_w(ctx, "ACTION", 165), text_w(ctx, "WINS", 165)
        tot = wA + wW + 40
        text(ctx, "ACTION", W / 2 - tot / 2 + wA / 2, 640, 165, GOLD, k)
        text(ctx, "WINS", W / 2 + tot / 2 - wW / 2, 640, 165, RED, k)
        if t > T_TOP + 1.8:
            text(ctx, "FOLLOW FOR MORE", W / 2, 750, 84, WHITE, smoothstep(prog(t, T_TOP + 1.8, T_TOP + 2.3)))
    # channel watermark (mandatory): bottom centre
    text(ctx, WATERMARK, W / 2, 1892, 36, WHITE, 0.62, stroke=False)


def render_frame(t):
    """PURE: a function of the time only. returns BGR uint8 (H, W, 3)"""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    cam = camera(t)
    sky_and_city(ctx, t, cam)
    pe, pa = draw_world(ctx, t, cam)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    out = post(arr, t)
    # text/UI on top of the graded image (crisp)
    bgra = np.dstack([out, np.full((H, W), 255, np.uint8)])
    bgra = np.ascontiguousarray(bgra)
    s2 = cairo.ImageSurface.create_for_data(bgra, cairo.FORMAT_ARGB32, W, H, W * 4)
    c2 = cairo.Context(s2)
    c2.set_antialias(cairo.ANTIALIAS_BEST)
    # gold flash at the overtake and the summit
    fl = (max(0.0, 1 - (t - T_OVER) * 5) * 0.20 if t >= T_OVER else 0.0) + (max(0.0, 1 - (t - T_TOP) * 6) * 0.55 if t >= T_TOP else 0.0)
    if fl > 0.01:
        c2.set_source_rgba(1.0, 0.85, 0.4, min(0.8, fl))
        c2.paint()
    ui(c2, t, cam, pe, pa)
    s2.flush()
    res = np.ndarray((H, W, 4), np.uint8, s2.get_data())[..., :3].copy()
    fade = min(1.0, (DUR - t) / 0.4 + 0.0)
    return (res * fade).astype(np.uint8) if fade < 0.999 else res


# ------------------------------------------------------------------ jobs
def part_path(i):
    return os.path.join(HERE, "parts", f"part_{i:02d}.mp4")


def render_part(i):
    n_parts = 12
    per = NF // n_parts
    f0, f1 = i * per, (i + 1) * per if i < n_parts - 1 else NF
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), part_path(i)], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(render_frame(f / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return i


def motion_report():
    """QA phase 2: planted-foot slip, hand/pelvis frame-to-frame jumps"""
    out = []
    for who, fn in (("ACTION", rig_A), ("EXCUSES", rig_E)):
        prev = None
        slip = 0.0
        slip_n = 0
        jumps = []
        for f in range(int(1.0 * FPS), NF):
            t = f / FPS
            r = fn(t)
            cur = dict(p=r["pelvis"], L=r["fL"], R=r["fR"], pl=(r["plL"], r["plR"]))
            if prev:
                for k_, flag in (("L", 0), ("R", 1)):
                    if prev["pl"][flag] and cur["pl"][flag] and prev[k_][1] == cur[k_][1] or (prev["pl"][flag] and cur["pl"][flag] and abs(prev[k_][0] - cur[k_][0]) < 40):
                        d = math.hypot(cur[k_][0] - prev[k_][0], cur[k_][1] - prev[k_][1])
                        slip = max(slip, d) if d < 8 else slip
                        slip_n += 1 if d > 1.0 and d < 8 else 0
                dp = math.hypot(cur["p"][0] - prev["p"][0], cur["p"][1] - prev["p"][1])
                if dp > 14:
                    jumps.append((round(t, 2), round(dp, 1)))
            prev = cur
        out.append(f"{who}: max planted-foot drift/frame = {slip:.2f}px (frames with drift>1px: {slip_n}); pelvis jumps >14px/frame: {jumps[:12]}")
    # camera jumps
    mx = 0.0
    pc = None
    for f in range(NF):
        c = camera(f / FPS)
        if pc:
            mx = max(mx, abs(c[0] - pc[0]) * c[2], abs(c[1] - pc[1]) * c[2])
        pc = c
    out.append(f"camera: max per-frame pan {mx:.1f}px")
    s_ = "\n".join(out)
    print(s_)
    open(os.path.join(HERE, "qa", "motion_report.txt"), "w").write(s_)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.6, 2.2, 5.0, 8.5, 12.0, 17.0, 22.5, 25.5, 31.0, 34.9, 36.5, 39.0]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        for t, fr in zip(ts, frs):
            cv2.imwrite(os.path.join(HERE, "qa", f"qa_t{t:05.1f}.png"), fr)
        cw, ch = 360, 640
        cols = 6
        sheet = np.zeros((ch * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch:(j // cols + 1) * ch, (j % cols) * cw:(j % cols + 1) * cw] = im
        cv2.imwrite(os.path.join(HERE, "qa", "contact_sheet.png"), sheet)
        print("qa/contact_sheet.png")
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
        out = os.path.join(HERE, "excuses_action_60fps.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
