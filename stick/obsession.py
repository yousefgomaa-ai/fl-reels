#!/usr/bin/env python3
"""TALENT WON ONCE. OBSESSION WON BACK. - portrait 1080x1920, ~24 s. The owner's reference idea ("When Discipline Becomes
Obsession"), our own design: a mirror-flat salt lake at night (water an inch deep: moon, stars, torches and runners all
reflected), LED lane lights, torch-lit crowds. Built on the new fx.py toolkit (additive light, bloom, god rays, reflections,
heat haze, shockwaves, chromatic aberration, spring camera shake, speed ramps).

1 RACE       DISCIPLINE (teal scarf) vs TALENT (gold headband) and two others. Talent breaks the tape.
2 DEFEAT     Discipline kneels in the water, head down.
3 TRAINING   DAY 1 ... 365: up a salt ridge at dawn, lifting a slab, running a stair of stone, running into a storm.
4 BURN       fire ignites around him, the shockwave, the label turns red: OBSESSION.
5 REMATCH    same line, same rivals; he rockets past Talent, the tape explodes, 9.22.
END          TALENT WON THE FIRST RACE. / OBSESSION WON THE LAST.

    python3 stick/obsession.py --stills [t ...]   -> stick/obsession/stills.png
    python3 stick/obsession.py stick/obsession.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx  # noqa
import borrowed as B  # noqa
import needwin as N  # noqa
import twodads as T  # noqa
import perfect_wave as PW  # noqa
import brand  # noqa
from compare import K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, write_wav  # noqa
from money_chars import GOLD  # noqa
from money import put, track  # noqa
from orbit3d import shift3, blend3  # noqa
from porchlight import P3s, run_s, walk_s, loop_s, cam_at  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "obsession"
FPS, SR, SPEED = 30, 44100, 1.0
BOLD = N.BOLD
IDLE, KNEEL, JOY, SADC = "079/79_73", "023/23_03", "079/79_69", "079/79_71"
JOYC = "079/79_69"

WHITE = (240, 242, 248)
GREY = (150, 156, 176)
DISC, TALENT = dict(body=WHITE), dict(body=(236, 234, 224))
OTH = [dict(body=(120, 128, 150)), dict(body=(104, 112, 134))]

# ------------------------------------------------------------------ the film's clock: video seconds -> scene seconds (speed ramps)
SC_D = [8.2, 2.8, 8.0, 3.0, 10.0]               # race, defeat, training (4 x ~1.85), burn, rematch, end card
SC_T = [sum(SC_D[:i]) for i in range(len(SC_D))]
VDUR = sum(SC_D)
NF = int(round(VDUR / SPEED * FPS))
MS_END = [SC_T[2], SC_T[4], VDUR]            # the three micro-stories end here (fade to black)


# ================================================================== sky, water, props
_STARS = np.random.default_rng(7)
STAR_X, STAR_Y, STAR_B = _STARS.uniform(0, W, 520), _STARS.uniform(0, 1, 520), _STARS.uniform(0.3, 1.0, 520)


def horizon(cam):
    far = cam.C + np.array([cam.fw[0], 0.0, cam.fw[2]]) / max(1e-6, math.hypot(cam.fw[0], cam.fw[2])) * 1e6
    return cam.pt(far)[1]


def make_sky(hy, t, top=(4, 6, 18), mid=(20, 30, 62), low=(70, 52, 70), moon=None, stars=1.0, glow=(255, 190, 130)):
    """the sky above row hy as a (hy, W, 3) float array; below it the water base"""
    a = np.zeros((H, W, 3), np.float32)
    hy = int(clamp(hy, 80, H - 200))
    yy = np.linspace(0, 1, hy, dtype=np.float32)[:, None, None]
    c0, c1, c2 = (np.array(c, np.float32)[None, None, :] for c in (top, mid, low))
    k1 = np.clip(yy * 1.6, 0, 1)
    k2 = np.clip((yy - 0.55) / 0.45, 0, 1) ** 1.6
    a[:hy] = c0 * (1 - k1) + c1 * k1
    a[:hy] = a[:hy] * (1 - k2) + c2 * k2
    if stars > 0:
        tw = 0.65 + 0.35 * np.sin(t * 3.0 + np.arange(len(STAR_X)))
        for x, y, b, w_ in zip(STAR_X, STAR_Y, STAR_B, tw):
            yi = int(y * hy * 0.85)
            xi = int(x) % W
            v = 255 * b * w_ * stars
            a[yi, xi] += v
            if b > 0.75:
                a[yi, max(0, xi - 1):xi + 2] += v * 0.5
                a[max(0, yi - 1):yi + 2, xi] += v * 0.5
    a[hy:] = np.array((3, 5, 12), np.float32)
    return a, hy


def mountains(a, hy, t, cols=((14, 20, 44), (8, 12, 30)), amp=(150, 90)):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for k, (col, am) in enumerate(zip(cols, amp)):
        pts = [(0, hy)]
        for x in range(0, W + 40, 40):
            pts.append((x, hy - am * (0.5 + 0.28 * math.sin(x * 0.0042 + k * 2.3) + 0.16 * math.sin(x * 0.011 + k * 3) + 0.08 * math.sin(x * 0.027 + k))))
        pts.append((W, hy))
        d.polygon(pts, fill=col)
    return np.asarray(im, np.float32)


def moon(add, a, x, y, r, t, strength=1.0):
    add.glow(x, y, r * 3.4, (120, 150, 255), 0.55 * strength)
    add.glow(x, y, r * 1.8, (200, 220, 255), 0.7 * strength)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(236, 240, 252))
    for cx, cy, cr in ((-0.3, -0.2, 0.22), (0.25, 0.1, 0.17), (-0.1, 0.35, 0.13), (0.35, -0.35, 0.1)):
        d.ellipse((x + cx * r - cr * r, y + cy * r - cr * r, x + cx * r + cr * r, y + cy * r + cr * r), fill=(206, 212, 232))
    return np.asarray(im, np.float32)


def ripple_rows(refl, hy, t, amp=5.0):
    """thin water: shift each row of the reflection sideways by a travelling wave"""
    out = refl.copy()
    h = refl.shape[0]
    ys = np.arange(hy, h)
    for y in ys:
        k = (y - hy) / 260.0
        sh = int(round(amp * min(1.0, 0.25 + k) * math.sin(y * 0.09 + t * 4.2) + 0.5 * amp * math.sin(y * 0.31 - t * 6.0)))
        if sh:
            out[y] = np.roll(refl[y], sh, axis=0)
    return out


def water(a, hy, t, k=0.62, rip=5.0):
    """the sky and the far mountains mirrored into the shallow water below the horizon"""
    n = min(H - hy, hy)
    src = a[hy - n:hy][::-1].copy()
    src = fx.gblur(src, 3.5)
    out = a.copy()
    yy = np.arange(n, dtype=np.float32)[:, None, None]
    wgt = np.clip(k * (0.35 + 0.65 * np.exp(-yy / 700.0)), 0, 1)
    base = a[hy:hy + n]
    mirrored = ripple_rows(np.concatenate([np.zeros((hy, W, 3), np.float32), src]), hy, t, rip)[hy:hy + n]
    out[hy:hy + n] = base * (1 - wgt) + mirrored * wgt
    return out


# ================================================================== world (torches, crowd, lights) drawn at 1x onto an RGBA layer
def lerpc(a, b, t):
    return tuple(int(lerp(a[i], b[i], t)) for i in range(3))


def crowd(layer, cam, x0, x1, z, rows, t, cheer, seed, col=(6, 8, 18), rim=(255, 150, 70), side=1.0):
    """dark silhouettes of the crowd behind the torches (cheap: heads + shoulders + arms)"""
    d = ImageDraw.Draw(layer)
    rg = np.random.default_rng(seed)
    for r in range(rows):
        zz = z + r * 55
        n = int((x1 - x0) / 46)
        for i in range(n):
            x = x0 + i * 46 + rg.uniform(-14, 14)
            hgt = 150 + rg.uniform(-14, 14)
            c = cam.pt((x, hgt, zz))
            b = cam.pt((x, 0, zz))
            s = cam.scale_at((x, 0, zz))
            if c[0] < -60 or c[0] > W + 60:
                continue
            hr = 17 * s
            up = max(0.0, math.sin(t * (4.0 + rg.uniform(0, 2)) + i)) * cheer
            col2 = lerpc(col, (10, 13, 28), r / max(1, rows))
            d.ellipse((c[0] - hr, c[1] - hr, c[0] + hr, c[1] + hr), fill=col2)
            d.polygon([(c[0] - 34 * s, b[1] - 80 * s), (c[0] + 34 * s, b[1] - 80 * s), (c[0] + 30 * s, c[1] + hr), (c[0] - 30 * s, c[1] + hr)], fill=col2)
            for sg in (-1, 1):
                ax = c[0] + sg * 36 * s
                ay = c[1] + hr + (24 - 140 * up) * s
                d.line([(c[0] + sg * 26 * s, c[1] + hr + 14 * s), (ax, ay)], fill=col2, width=max(2, int(11 * s)))
            if up > 0.5 and rg.uniform() < 0.25:
                d.ellipse((c[0] - 3, c[1] - hr - 4, c[0] + 3, c[1] - hr + 2), fill=rim)


def torch_posts(add, d, cam, xs, z, t, flip=False, power=1.0, seed=0, hgt=330):
    """torch posts (a pole and a flame); the flames are light that ADDS. flip draws the mirror image in the water"""
    sg = -1.0 if flip else 1.0
    for j, x in enumerate(xs):
        b = cam.pt((x, 0, z))
        top = cam.pt((x, hgt * sg, z))
        s = cam.scale_at((x, 0, z))
        if top[0] < -300 or top[0] > W + 300:
            continue
        if d is not None:
            d.line([b, top], fill=(26, 20, 22), width=max(2, int(9 * s)))
        fl = 0.85 + 0.15 * math.sin(t * 17 + j * 2.1) + 0.08 * math.sin(t * 31 + j)
        a = (0.45 if flip else 1.0) * power
        add.glow(top[0], top[1], 62 * s * fl, (255, 120, 40), 0.32 * a)
        add.glow(top[0], top[1] - 12 * s * sg, 22 * s * fl, (255, 220, 140), 0.75 * a)
        if not flip:
            add.glow(top[0], b[1], 260 * s, (255, 150, 70), 0.10 * power, )
            fx.fire_sprites(add, top[0], top[1] + 8 * s, t + j * 0.37, n=9, width=20 * s, height=80 * s, rate=2.2, seed=j + seed, power=0.55 * power)


def lane_leds(add, cam, x0, x1, zs, t, pulse=0.0):
    """LED lane lights set into the lake floor: lines of teal light that also reflect"""
    for z in zs:
        for x in np.arange(x0, x1, 60):
            p = cam.pt((x, 1, z))
            s = cam.scale_at((x, 0, z))
            if -80 < p[0] < W + 80:
                a = 0.5 + 0.5 * pulse
                add.glow(p[0], p[1], 7 * s + 3, (60, 230, 220), 0.45 * a)


def finish_line(add, cam, x, t, power=1.0):
    for z in np.arange(-180, 190, 26):
        p = cam.pt((x, 1, z))
        s = cam.scale_at((x, 0, z))
        add.glow(p[0], p[1], 16 * s + 6, (255, 236, 170), 0.9 * power)


# ================================================================== runners
def crouch_pose(x, z, k=1.0):
    """the 'set' position: a real run frame, lowered, the torso pitched forward over bent knees (feet stay put)"""
    p = P3s(N.RUN if hasattr(N, "RUN") else "009/09_01", 0.0, x, z, 0.0, k)
    return p


def runner_pose(dist, x, z, k=1.0):
    return run_s(dist, x, z, 0.0, k)


def draw_runner(layer_cam, st, p, spec, expr, k, flip=False):
    q = p
    if flip:
        q = {j: np.array([v[0], -v[1], v[2]]) for j, v in p.items()}
    return B.fig(st, layer_cam, q, -0.35, spec, expr, k, None)


def scarf(d, cam, q, t, col=(40, 220, 200), flip=False):
    """a flowing scarf from the neck, drawn as a ribbon of segments that trail behind"""
    n = q["neck"]
    pts = []
    for i in range(8):
        a = i / 7
        pts.append(np.array([n[0] - 40 * a * 1.6 - 6 * a, (n[1] - 6 + 9 * math.sin(t * 14 - i * 0.9) * a) * (-1 if flip else 1), n[2] + 5 * math.sin(t * 9 + i)]))
    sp = [cam_pt(cam, p) for p in pts]
    for i in range(len(sp) - 1):
        d.line([sp[i], sp[i + 1]], fill=col + (255,), width=max(3, int(12 * (1 - i / 9) * cam.scale_at(pts[i]) * 1.2)))


def cam_pt(cam, p):
    x, y = cam.pt(p)
    return (x * K, y * K)


def headband(d, cam, q, col=(250, 200, 70), flip=False):
    h = q["head"]
    s = cam.scale_at(h)
    c = cam.pt(np.array([h[0], h[1] * (-1 if flip else 1) + (0 if flip else 2), h[2]]))
    r = 30 * s
    d.line([((c[0] - r) * K, (c[1] - 4) * K), ((c[0] + r) * K, (c[1] - 4) * K)], fill=col + (255,), width=int(8 * s * K + 3))
    for i in range(3):
        d.line([((c[0] - r) * K, (c[1] - 4) * K), ((c[0] - r - (20 + 14 * i) * s) * K, (c[1] + (6 + 10 * i) * s) * K)], fill=col + (255,), width=int(5 * s * K + 2))


# ================================================================== the night flats: one compositor for every night scene
def layer1x():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def paste_rgba(a, layer, gain=1.0):
    """alpha-composite an RGBA PIL layer (1x) onto a float frame"""
    arr = np.asarray(layer, np.float32)
    al = arr[..., 3:4] / 255.0 * gain
    return a * (1 - al) + arr[..., :3] * al


TRACK_TOP, TRACK_NEAR = (64, 26, 34), (108, 42, 50)          # our own colour: deep maroon track (the reference is blue-grey)


def stands(lay, cam, cx, t, cheer, seed=12):
    """a tiered stadium wall full of people (back to front), lit grey with a rim of light"""
    d = ImageDraw.Draw(lay)
    rg = np.random.default_rng(seed)
    wall = [cam.pt((cx - 4000, 0, 330)), cam.pt((cx + 5000, 0, 330)), cam.pt((cx + 5000, 70, 330)), cam.pt((cx - 4000, 70, 330))]
    for r in range(9, -1, -1):
        zz, y0 = 420 + r * 62, 40 + r * 62
        sh = 1 - r / 12.0
        n = int(2600 / 44)
        for i in range(n):
            x = cx - 1300 + i * 44 + rg.uniform(-12, 12) + (r % 2) * 22
            c = cam.pt((x, y0 + 118, zz))
            if c[0] < -40 or c[0] > W + 40:
                continue
            s_ = cam.scale_at((x, 0, zz))
            hr = 17 * s_
            b = cam.pt((x, y0, zz))
            v = int((9 + rg.uniform(0, 14)) * (0.5 + 0.5 * sh))
            col = (v, v + 3, v + 10, 255)
            up = max(0.0, math.sin(t * (4.0 + rg.uniform(0, 2.5)) + i * 1.3)) * cheer
            d.polygon([(c[0] - 32 * s_, b[1]), (c[0] + 32 * s_, b[1]), (c[0] + 26 * s_, c[1] + hr), (c[0] - 26 * s_, c[1] + hr)], fill=col)
            d.ellipse((c[0] - hr, c[1] - hr, c[0] + hr, c[1] + hr), fill=tuple(min(255, q + 8) for q in col[:3]) + (255,))
            if up > 0.35:
                for sg in (-1, 1):
                    d.line([(c[0] + sg * 24 * s_, c[1] + hr + 12 * s_), (c[0] + sg * 38 * s_, c[1] - hr - 60 * up * s_)], fill=col, width=max(2, int(9 * s_)))
    d.polygon(wall, fill=(6, 7, 12, 255))
    ad = [cam.pt((cx - 4000, 12, 322)), cam.pt((cx + 5000, 12, 322)), cam.pt((cx + 5000, 48, 322)), cam.pt((cx - 4000, 48, 322))]
    d.polygon(ad, fill=(10, 14, 20, 255))
    d.line([ad[3], ad[2]], fill=(70, 225, 255, 255), width=3)


def ground(a, cam, hy, cx, open_, t, add=None):
    """a glossy near-black floor; lane lines are thin NEON (light that adds), seams stream past, pools of light under the lamps"""
    top, near = ((6, 8, 12), (20, 24, 32)) if not open_ else ((54, 44, 58), (92, 76, 86))
    yy = np.linspace(0, 1, H - hy, dtype=np.float32)[:, None, None] ** 0.8
    a[hy:] = np.array(top, np.float32) * (1 - yy) + np.array(near, np.float32) * yy
    lay = layer1x()
    d = ImageDraw.Draw(lay)
    x0, x1 = cx - 2200, cx + 3200

    def P(x, z):
        q = cam.pt((x, 0, z))
        return (q[0], q[1])
    for k in range(int(x0 // 120), int(x1 // 120) + 1):
        x = k * 120
        d.polygon([P(x, -320), P(x + 3, -320), P(x + 3, 320), P(x, 320)], fill=(0, 0, 0, 70 if not open_ else 50))
    zs = (-280, -140, 0, 140, 280) if not open_ else (-200, 200)
    col = NEON[0]
    for z in zs:
        w = 4.0 if not open_ else 5.0
        d.polygon([P(x0, z - w), P(x1, z - w), P(x1, z + w), P(x0, z + w)], fill=((236, 250, 255, 235) if not open_ else (236, 236, 242, 235)))
        if add is not None and not open_:
            for x in np.arange(int(x0 // 36) * 36, x1, 36):
                q = cam.pt((x, 1, z))
                if -80 < q[0] < W + 80:
                    add.glow(q[0], q[1], 4.5 * cam.scale_at((x, 0, z)) + 2.5, col, 0.5)
    if open_:
        for xk in range(int(x0 // 140), int(x1 // 140) + 1):
            d.polygon([P(xk * 140, -4), P(xk * 140 + 70, -4), P(xk * 140 + 70, 4), P(xk * 140, 4)], fill=(255, 210, 90, 220))
    else:
        for xx in (0, FIN_X):
            d.polygon([P(xx, -280), P(xx + 14, -280), P(xx + 14, 280), P(xx + 8 if False else xx, 280)], fill=(255, 255, 255, 255))
    return paste_rgba(a, lay)


from compare import figure as figure2d  # noqa
from money_chars import face as face2d  # noqa


def compose_flats(t, cam, runners, hero=None, extra=None, sky_kw=None, cheer=0.0, moon_pos=(250, 0.42), flames=True, rip=5.0, leds=True, finish=None, xr=None, power=1.0, orb=(105, (236, 240, 252), (110, 140, 255)), post_runners=None, props=None, crowd_on=True, torches=True):
    """runners: list of dict(p=pose, spec=, expr=, k=, scarf=, band=). stadium (crowd_on) or open road. returns (frame float, add buffer used, info)"""
    open_ = not crowd_on
    hy = horizon(cam)
    if open_:
        a, hy = make_sky(hy, t, **(sky_kw or {}))
        mx, my = moon_pos[0], hy * moon_pos[1]
        a = mountains(a, hy, t)
    else:
        a, hy = make_sky(hy, t, top=(4, 5, 12), mid=(12, 14, 30), low=(26, 26, 44), stars=0.0)
        mx, my = 0, 0
    add = fx.Add()
    if open_:
        a = _moon_disc(a, mx, my, orb[0], orb[1])
        add.glow(mx, my, orb[0] * 3.1, orb[2], 0.55)
        add.glow(mx, my, orb[0] * 1.6, tuple(min(255, c + 70) for c in orb[2]), 0.7)
    cx = float(cam.C[0])
    a = ground(a, cam, int(hy), cx, open_, t, add)
    if not open_:
        lay = layer1x()
        stands(lay, cam, cx, t, cheer)
        a = paste_rgba(a, lay)
        for x in np.arange(int((cx - 2400) // 520) * 520, cx + 3000, 520):          # stadium floodlights
            p = cam.pt((x, 760, 760))
            sc = cam.scale_at((x, 0, 760))
            add.glow(p[0], p[1], 16 * sc * 2, (255, 255, 255), 0.8 * power)
            fp = cam.pt((x, 0, 40))
            add.glow(fp[0], fp[1], 520 * cam.scale_at((x, 0, 40)), NEON[0], 0.16 * power)
    if finish is not None and open_:
        finish_line(add, cam, finish, t)
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(st)
    if props:
        props(st, None, cam, add)
    heads = []
    for r in sorted(runners, key=lambda r: -cam.depth(r["p"]["hip"])):
        p_ = r["p"]
        pts2 = {kk: cam.pt(vv) for kk, vv in p_.items()}
        s_ = cam.scale_at(p_["hip"]) * 0.95 * r["k"]
        fl_, fr_ = cam.pt((p_["fl"][0], 0, p_["fl"][2])), cam.pt((p_["fr"][0], 0, p_["fr"][2]))
        sx, sy = (fl_[0] + fr_[0]) / 2, (fl_[1] + fr_[1]) / 2 + 4
        for kk, al in ((1.0, 55), (0.62, 70)):                      # contact shadow
            d2.ellipse(((sx - 95 * s_ * kk) * K, (sy - 12 * s_ * kk) * K, (sx + 95 * s_ * kk) * K, (sy + 12 * s_ * kk) * K), fill=(0, 0, 0, al))
        figure2d(st, pts2, s_, body=r["spec"]["body"])
        sp, q = {"head": pts2["head"]}, p_
        if r.get("scarf"):
            scarf(d2, cam, r["p"], t)
        if r.get("band"):
            headband(d2, cam, r["p"])
        heads.append((r.get("label"), sp["head"], r))
    fg = np.asarray(st.resize((W, H), Image.LANCZOS), np.float32)
    a = a * (1 - fg[..., 3:4] / 255.0) + fg[..., :3] * (fg[..., 3:4] / 255.0)
    if extra:
        extra(add, a)
    return a, add, dict(hy=hy, heads=heads, moon=(mx, my))


def _moon_disc(a, x, y, r, col=(236, 240, 252)):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    for cx, cy, cr in ((-0.3, -0.2, 0.22), (0.25, 0.1, 0.17), (-0.1, 0.35, 0.13), (0.35, -0.35, 0.1)):
        d.ellipse((x + cx * r - cr * r, y + cy * r - cr * r, x + cx * r + cr * r, y + cy * r + cr * r), fill=(206, 212, 232))
    return np.asarray(im, np.float32)


def finish_post(a, add, info, t, shake_xy=(0, 0), chroma=0.0, bloomk=0.45, god=0.0, tint=(1.0, 1.0, 1.0), exposure=1.05, seed=0):
    a = add.apply(a, 1.0)
    a = fx.bloom(a, thr=205, r=22, k=bloomk)
    if god > 0:
        a = fx.godrays(a, info["moon"], k=god)
    a = fx.chroma(a, chroma)
    a = fx.grade(a, exposure=exposure, contrast=1.1, sat=1.1, tint=tint, vig=0.5, grain=4.0, seed=seed)
    a = fx.roll(a, *shake_xy)
    return a


# ================================================================== scenes
TEAL, RED, FLAME = (40, 220, 200), (255, 64, 40), (255, 150, 50)
DAWN = dict(top=(26, 30, 74), mid=(130, 84, 112), low=(255, 176, 104), stars=0.25)
STORM = dict(top=(6, 8, 14), mid=(24, 28, 40), low=(70, 80, 96), stars=0.0)
SUN = (140, (255, 214, 140), (255, 140, 60))
NOORB = (1, (0, 0, 0), (0, 0, 0))
FIN_X = 5200.0
NEON = [(70, 225, 255)]


def fcam(x, yaw=-0.42, pit=0.07, dist=1050.0, y=110.0, z=0.0, cy=0.56):
    return cam_at((x, y, z), yaw, pit, dist, W, H, cy)


def runner(p, spec, expr="determined", k=1.0, **kw):
    return dict(p=p, spec=spec, expr=expr, k=k, **kw)


def dday(u, shot_t):
    """camera flashes in the crowd: random white pops (additive)"""
    return


def pops(add, t, n=26, seed=5, y0=0.50, y1=0.62, power=1.0):
    rg = np.random.default_rng(seed)
    for j in range(n):
        ph = (t * 2.6 + rg.uniform()) % 1.0
        if ph < 0.07:
            x, y = rg.uniform(40, W - 40), rg.uniform(y0, y1) * H
            add.glow(x, y, 46, (255, 255, 255), 1.4 * power * (1 - ph / 0.07))


def tape(st, cam, t, broken, t_break):
    d = ImageDraw.Draw(st)
    a, b = cam.pt((FIN_X, 64, -180)), cam.pt((FIN_X, 64, 180))
    if not broken:
        d.line([(a[0] * K, a[1] * K), (b[0] * K, b[1] * K)], fill=(250, 250, 255, 255), width=int(7 * cam.scale_at((FIN_X, 64, 0)) * K))
    else:
        age = t - t_break
        for sgn, end in ((-1, a), (1, b)):
            fall = min(1.0, age * 2.2)
            m = (end[0] + (-sgn) * 0, end[1] + 140 * fall * cam.scale_at((FIN_X, 0, 0)))
            mid = cam.pt((FIN_X + 50 * min(1, age * 3), 64, sgn * 90))
            d.line([(end[0] * K, end[1] * K), (mid[0] * K, (mid[1] + 60 * fall) * K), (m[0] * K, m[1] * K)], fill=(250, 250, 255, 255), width=int(6 * cam.scale_at((FIN_X, 0, 0)) * K))
    for z in (-180, 180):
        b0, b1 = cam.pt((FIN_X, 0, z)), cam.pt((FIN_X, 150, z))
        d.line([(b0[0] * K, b0[1] * K), (b1[0] * K, b1[1] * K)], fill=(60, 64, 84, 255), width=int(12 * cam.scale_at((FIN_X, 0, z)) * K))


def rings(st, cam, x, z, age, n=3, col=(200, 220, 255)):
    lay = Image.new("RGBA", st.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i in range(n):
        a = age - i * 0.22
        if a < 0:
            continue
        r = 60 + 230 * a
        al = int(150 * max(0.0, 1 - a / 1.2))
        pts = [cam.pt((x + math.cos(q) * r, 1, z + math.sin(q) * r * 0.9)) for q in np.linspace(0, 2 * math.pi, 40)]
        d.line([(p[0] * K, p[1] * K) for p in pts] + [(pts[0][0] * K, pts[0][1] * K)], fill=col + (al,), width=5)
    st.alpha_composite(lay)


def finish(t, a, add, info, evs=(), chroma=0.0, tint=(1, 1, 1), exp=1.05, flash=0.0, bloomk=0.45):
    sh = fx.shake(t, evs)
    a = finish_post(a, add, info, t, shake_xy=sh, chroma=chroma, tint=tint, exposure=exp, bloomk=bloomk, seed=int(t * 30))
    if flash > 0:
        a = np.clip(a + flash * 255, 0, 255)
    return a


# ---- scene 0: the race
def race_x(r):
    xt = 825 * r + 300 * smooth(prog(r, 3.4, 5.2))
    xd = 840 * r
    return xt, xd, 762 * r, 725 * r


def celebrate(x, z, age, k=1.0):
    """arms thrown high, a little bounce: a real standing pose (mocap joy) with both arms overridden straight up"""
    p = P3s(JOYC, 1.4, x, z, 0.0, k)
    p = shift3(p, 0.0, 7 * abs(math.sin(age * 7.0)), 0.0)
    n = np.array(p["neck"])
    pump = 6 * math.sin(age * 9.0)
    p["el"], p["hl"] = n + np.array([16, 44 + pump, 22]), n + np.array([38, 92 + pump, 30])
    p["er"], p["hr"] = n + np.array([-14, 46 - pump, -22]), n + np.array([-34, 94 - pump, -30])
    return p


def t_break1():
    return next(q / 100 for q in range(100, 900) if race_x(q / 100)[0] >= FIN_X)


def s_race(u):
    NEON[0] = (70, 225, 255)
    r = fx.ramp(u, [(0, 0), (6.4, 6.4), (8.2, 7.2)])
    xt, xd, xa, xb = race_x(r)
    tb = t_break1()
    broken = r > tb
    age = max(0.0, r - tb)
    pos = 2 if xt > xd else 1
    if broken:                                    # Talent slows and celebrates, arms high
        xt = FIN_X + 40 + 230 * (1 - math.exp(-age * 2.4))
    cx = min(max(xt, xd), FIN_X + 300) + 40
    cam = fcam(cx - 90, yaw=-0.55 - 0.1 * smooth(prog(u, 0, 8.2)), dist=600 - 60 * smooth(prog(u, 5.4, 8.2)), y=95)
    pt_ = run_s(xt, xt, 210, 0.0)
    if broken:
        pt_ = N.blend3(pt_, celebrate(xt, 210, age), smooth(prog(age, 0.0, 0.4)))
    rs = [runner(pt_, TALENT, band=True, label="TALENT"),
          runner(run_s(xd, xd, 70, 0.0), DISC, scarf=True, label="DISCIPLINE"),
          runner(run_s(xa, xa, -70, 0.0), OTH[0]), runner(run_s(xb, xb, -210, 0.0), OTH[1])]
    a, add, info = compose_flats(r, cam, rs, cheer=0.4 + 0.6 * smooth(prog(r, 4.6, 6.0)), finish=FIN_X, props=lambda st, rf, c, ad: tape(st, c, r, broken, tb))
    pops(add, r, y0=0.22, y1=0.42, power=0.4 + 0.8 * smooth(prog(r, 4.4, 6.2)))
    if broken:
        fb = cam.pt((FIN_X, 70, 0))
        fx.sparks(add, fb[0], fb[1], r, tb, n=60, speed=700, seed=3)
    a = finish(r, a, add, info, [(tb, 26)], chroma=1.0 + 3.0 * max(0.0, 1 - abs(r - tb) * 2.5), flash=0.5 * max(0.0, 1 - age * 6) if broken else 0.0)
    if broken and age < 0.65:
        fb = cam.pt((FIN_X, 70, 0))
        a = fx.shock(a, fb[0], fb[1], age * 1400, width=80, amp=30 * max(0.0, 1 - age * 1.6))
    return a, info, dict(pos=pos)


# ---- scene 1: defeat
def s_defeat(u):
    NEON[0] = (70, 225, 255)
    x0 = FIN_X + 260
    k = smooth(prog(u, 0.0, 1.0))
    p = P3s(KNEEL, 0.15 + 0.9 * k, x0, 0.0, 0.0, 1.0)
    cam = fcam(x0 + 40, yaw=-0.55, pit=0.05 - 0.03 * k, dist=600 - 100 * smooth(prog(u, 0, 2.8)), y=70)
    rs = [runner(p, DISC, expr="sad", scarf=False, label="DISCIPLINE")]
    ps = [lambda st, rf, c, ad: rings(st, c, x0, 0.0, max(0.0, u - 0.8))]
    a, add, info = compose_flats(u + 7.0, cam, rs, cheer=1.0, finish=FIN_X, props=lambda st, rf, c, ad: tape(st, c, 9, True, 4.0), power=0.8)
    pops(add, u * 1.7, n=30, y0=0.22, y1=0.42, power=0.8)
    a = finish(u, a, add, info, [], chroma=1.5, tint=(0.82, 0.9, 1.1), exp=0.95)
    a = a * np.array([0.82, 0.88, 1.0], np.float32)
    return a, info, {}


# ---- scene 2: training (four shots, 1.85 s each)
DAYS = [1, 45, 200, 365]


def rain(add, t, power=1.0, n=140, seed=9, wind=0.35):
    rg = np.random.default_rng(seed)
    for j in range(n):
        ph = (t * 1.9 * rg.uniform(0.8, 1.2) + rg.uniform()) % 1.0
        x = (rg.uniform(-200, W + 200) - ph * 520 * wind * 2) % (W + 200) - 60
        y = ph * (H + 200) - 100
        add.streak(x + 38 * wind * 2, y - 120, x, y, (170, 190, 230), 2.4, 0.5 * power)


def box3(st, cam, x0, x1, y0, y1, z0, z1, top, front, side=None):
    d = ImageDraw.Draw(st)
    def P(x, y, z):
        q = cam.pt((x, y, z))
        return (q[0] * K, q[1] * K)
    d.polygon([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], fill=top + (255,))
    d.polygon([P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0), P(x1, y0, z0)], fill=front + (255,))
    d.polygon([P(x0, y0, z0), P(x0, y1, z0), P(x0, y1, z1), P(x0, y0, z1)], fill=(side or front) + (255,))


def slab(st, cam, p, t):
    hl, hr = p["hl"], p["hr"]
    m = (np.array(hl) + np.array(hr)) / 2
    box3(st, cam, m[0] - 12, m[0] + 12, m[1] - 8, m[1] + 30, m[2] - 110, m[2] + 110, (170, 166, 158), (92, 90, 96))


def s_train(u):
    sh, v = min(3, int(u // 2.0)), u - 2.0 * min(3, int(u // 2.0))
    day = 1 + 364 * smooth(prog(u, 0.0, 8.0)) ** 1.4
    if sh == 0:
        x = 760 * v + 100
        cam = fcam(x + 60, yaw=-0.25, pit=0.06, dist=560, y=95)
        rs = [runner(run_s(x, x, 0, 0.0), DISC, scarf=True, expr="tired")]
        a, add, info = compose_flats(v, cam, rs, sky_kw=DAWN, orb=SUN, moon_pos=(300, 0.80), leds=False, crowd_on=False, torches=False, rip=2.5)
        for i in range(4):
            f_ = cam.pt((x - 40 * i - 30, 0, 0))
            fx.dust(add, f_[0], f_[1], v, 0.0, life=9, n=6, spread=90, a=0.12)
        add.glow(300, info["hy"] * 0.8, 520, (255, 150, 70), 0.32)
        tint, exp = (1.12, 1.0, 0.9), 1.05
    elif sh == 1:
        p = loop_s(LIFT, 1.0, 5.0, v * 1.4, 0, 0, -0.5, 1.0)
        cam = fcam(0, yaw=-0.1, pit=0.05, dist=520, y=105)
        rs = [runner(p, DISC, scarf=True, expr="tired")]
        a, add, info = compose_flats(v, cam, rs, sky_kw=DAWN, orb=SUN, moon_pos=(780, 0.80), leds=False, crowd_on=False, torches=False, rip=2.0,
                                    props=lambda st, rf, c, ad: slab(st, c, p, v))
        tint, exp = (1.1, 1.0, 0.92), 1.05
    elif sh == 2:
        x = 430 * v
        X = 250 + x
        yy = sum(24 * smooth(prog(X, 400 + 80 * i - 40, 400 + 80 * i)) for i in range(6))
        p = shift3(run_s(x, X, 0, 0.0), 0.0, yy, 0.0)
        cam = fcam(X + 70, yaw=-0.2, pit=0.10, dist=640, y=100 + yy)
        steps = lambda st, rf, c, ad: [box3(st, c, 400 + 80 * i, 480 + 80 * i, 0, 24 * (i + 1), -110, 110, (112, 118, 146), (62, 66, 92), (50, 54, 78)) for i in range(5, -1, -1)]
        rs = [runner(p, DISC, scarf=True, expr="tired")]
        a, add, info = compose_flats(v, cam, rs, sky_kw=DAWN, orb=SUN, moon_pos=(160, 0.78), leds=False, crowd_on=False, torches=False, rip=2.0, props=steps)
        tint, exp = (1.1, 1.0, 0.92), 1.05
    else:
        x = 760 * v + 100
        cam = fcam(x + 70, yaw=-0.25, pit=0.05, dist=580, y=95)
        rs = [runner(run_s(x, x, 0, 0.0), DISC, scarf=True, expr="determined")]
        a, add, info = compose_flats(v, cam, rs, sky_kw=STORM, orb=NOORB, moon_pos=(300, 0.5), leds=False, crowd_on=False, torches=False, rip=6.0)
        rain(add, v, 1.0)
        for i in range(3):
            f_ = cam.pt((x - 50 * i, 0, 0))
            fx.dust(add, f_[0], f_[1], v, 0.0, life=9, n=5, spread=80, a=0.10, col=(160, 180, 220))
        fl = max(0.0, 1 - abs(v - 0.9) * 8) + max(0.0, 1 - abs(v - 1.15) * 12)
        tint, exp = (0.9, 0.98, 1.1), 1.0
        a = a + fl * 90
    a = finish(v, a, add, info, [], chroma=1.0, tint=tint, exp=exp)
    return a, info, dict(day=int(round(day)), shot=sh)


# ---- scene 3: the burn
def s_burn(u):
    NEON[0] = (255, 70, 40) if u > 1.0 else (70, 225, 255)
    ig = 1.0
    k = smooth(prog(u, ig, ig + 0.7))
    p = loop_s(UPSET, 0.2, 2.4, u, 0, 0, -0.9, 1.0)
    cam = fcam(0, yaw=-0.30, pit=0.03, dist=640 - 120 * smooth(prog(u, 0, 3.2)), y=100 + 20 * k)
    rs = [runner(p, DISC, scarf=True, expr="determined", label="OBSESSION" if u > ig + 0.2 else "DISCIPLINE")]

    def fire(ad, a_):
        if u < ig:
            return
        b = cam.pt(p["hip"])
        fl = cam.pt((p["hip"][0], 0, p["hip"][2]))
        s = cam.scale_at(p["hip"])
        fx.fire_sprites(ad, fl[0], fl[1], u, n=80, width=150 * s * k, height=520 * s, rate=1.5, seed=4, power=0.42 * k)
        fx.fire_sprites(ad, b[0], b[1] + 60 * s, u, n=24, width=60 * s * k, height=300 * s, rate=1.9, seed=8, power=0.3 * k)
        fx.sparks(ad, fl[0], fl[1], u, ig, n=90, speed=900, life=1.4, seed=6, col=(255, 160, 70))
        ad.glow(b[0], b[1], 520 * s * k, (255, 70, 20), 0.12 * k)
    a, add, info = compose_flats(u, cam, rs, sky_kw=DAWN if False else {}, cheer=0.0, extra=fire, power=0.7)
    if u >= ig:
        fl = cam.pt(p["hip"])
        a = fx.heat(a, (int(fl[0] - 260), int(fl[1] - 560), int(fl[0] + 260), int(fl[1] + 280)), amp=7.0, t=u)
        if u - ig < 0.7:
            a = fx.shock(a, fl[0], fl[1], (u - ig) * 2000, width=120, amp=44 * (1 - (u - ig) / 0.7))
    pre = smooth(prog(u, 0.3, ig))
    a = finish(u, a, add, info, [(ig, 38)], chroma=8.0 * max(0.0, 1 - abs(u - ig) * 3), tint=(1.0 + 0.1 * k, 1.0 - 0.06 * k, 1.0 - 0.1 * k), flash=0.9 * max(0.0, 1 - (u - ig) * 9) if u >= ig else 0.0, bloomk=0.55)
    return a, info, dict(ig=ig)


# ---- scene 4: the rematch
def s_rematch(u):
    NEON[0] = (255, 70, 40)
    GO = 1.5
    r = fx.ramp(max(0.0, u - GO), RM_KEYS)
    xt = 875 * r
    xh = 750 * r + 55 * r * r
    xa, xb = 712 * r, 675 * r
    # standing on the line, then a real sprint: idle blends into the run over 0.35 s
    def pose(x, z, spec_r):
        st = P3s(IDLE, 1.0 + 0.2 * u, 0.0 + x, z, 0.0, 1.0)
        if r <= 0:
            return st
        return N.blend3(st, run_s(x, x, z, 0.0), smooth(prog(r, 0.0, 0.3)))
    broken = xh >= FIN_X
    age = max(0.0, u - TB_T)
    ph = pose(xh, 70, 0)
    if broken:                                     # Obsession slows and throws both arms high
        xh = FIN_X + 40 + 230 * (1 - math.exp(-age * 2.4))
        ph = N.blend3(run_s(xh, xh, 70, 0.0), celebrate(xh, 70, age), smooth(prog(age, 0.0, 0.4)))
    pt_ = pose(xt, 210, 0)
    if xt > FIN_X - 40:                            # Talent stops, hands drop: he lost
        xs_ = FIN_X - 40 + 120 * (1 - math.exp(-(xt - FIN_X + 40) / 120))
        pt_ = N.blend3(run_s(xs_, xs_, 210, 0.0), P3s(SADC, 0.6 + 0.3 * u, xs_, 210, 0.0, 1.0), smooth(prog(xt - FIN_X + 40, 0, 160)))
    cam = fcam(min(max(xt, xh), FIN_X + 300) + 40, yaw=-0.55 - 0.08 * smooth(prog(u, 0, 1.4)) + 0.25 * smooth(prog(u, 6.0, 9.0)), dist=600 - 60 * smooth(prog(u, 5.0, 8.0)), pit=0.07, y=95)
    rs = [runner(pt_, TALENT, band=True, label="TALENT"),
          runner(ph, DISC, scarf=True, label="OBSESSION"),
          runner(pose(xa, -70, 0), OTH[0]), runner(pose(xb, -210, 0), OTH[1])]
    a, add, info = compose_flats(u, cam, rs, cheer=1.0, finish=FIN_X, props=lambda st, rf, c, ad: tape(st, c, u, broken, TB_T), power=1.0)
    pops(add, u, y0=0.22, y1=0.42, power=1.0)
    h = rs[1]["p"]
    fl = cam.pt((h["hip"][0], 0, h["hip"][2]))
    b = cam.pt(h["hip"])
    s = cam.scale_at(h["hip"])
    pw = 0.55 + 0.45 * smooth(prog(r, 0.0, 0.5))
    for i in range(6):
        q = cam.pt((h["hip"][0] - 70 * i, 0, h["hip"][2]))
        fx.fire_sprites(add, q[0], q[1], u + i * 0.1, n=24, width=60 * s, height=(380 - 40 * i) * s, rate=1.8, seed=20 + i, power=0.7 * pw * (1 - i * 0.13))
    fx.fire_sprites(add, b[0], b[1], u, n=30, width=60 * s, height=420 * s, rate=2.0, seed=31, power=0.5 * pw)
    add.glow(b[0], b[1], 420 * s, (255, 90, 30), 0.18 * pw)
    if u > GO:
        gl = cam.pt((0, 0, 0))
    a = fx.heat(a, (int(b[0] - 300), int(b[1] - 500), int(b[0] + 300), int(b[1] + 260)), amp=4.0, t=u)
    if broken:
        fb = cam.pt((FIN_X, 70, 0))
        fx.sparks(add, fb[0], fb[1], u, TB_T, n=90, speed=900, life=1.4, seed=11)
        fx.sparks(add, fb[0], fb[1], u, TB_T, n=60, speed=500, life=1.4, seed=12, col=(255, 90, 40))
    evs = [(GO, 16), (TB_T, 36)]
    a = finish(u, a, add, info, evs, chroma=2.0 + 7 * max(0.0, 1 - abs(u - TB_T) * 4), tint=(1.06, 1.0, 0.94), bloomk=0.55,
               flash=(0.9 * max(0.0, 1 - (u - TB_T) * 8) if u >= TB_T else 0.0) + (0.5 * max(0.0, 1 - (u - GO) * 9) if u >= GO else 0.0))
    if broken:
        fb = cam.pt((FIN_X, 70, 0))
        if u - TB_T < 0.6:
            a = fx.shock(a, fb[0], fb[1], (u - TB_T) * 2200, width=110, amp=40 * (1 - (u - TB_T) / 0.6))
    timer = 9.22 * min(1.0, r / TIMER_R)
    return a, info, dict(timer=timer, go=u > GO, done=broken)


# the rematch timeline, solved once: when Obsession (xh) reaches the finish line
RM_KEYS = [(0, 0), (4.4, 4.4), (8.5, 6.2)]


def _solve():
    GO = 1.5
    for i in range(3000):
        u = GO + i / 300
        r = fx.ramp(max(0.0, u - GO), RM_KEYS)
        if 750 * r + 55 * r * r >= FIN_X:
            return u, r
    return GO + 4.1, 3.8


TB_T, TIMER_R = _solve()


# ---- scene 5: the end card
def s_end(u):
    a = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    a += np.array((8, 8, 14), np.float32) * (1 - yy) + np.array((50, 10, 8), np.float32) * yy ** 2
    add = fx.Add()
    k = smooth(prog(u, 0.9, 1.5))
    fx.fire_sprites(add, W / 2, 1820, u, n=40, width=460, height=420, rate=0.9, seed=2, power=0.10 * k)
    a = add.apply(a, 1.0)
    a = fx.bloom(a, thr=190, r=24, k=0.5)
    a = fx.grade(a, exposure=1.0, contrast=1.1, sat=1.1, vig=0.6, grain=4.0, seed=int(u * 30))
    return a, dict(heads=[]), {}


SCENES = [s_race, s_defeat, s_train, s_burn, s_rematch]
LIFT, UPSET = "079/79_93", "079/79_74"


def scene_at(t):
    for i in range(len(SC_T) - 1, -1, -1):
        if t >= SC_T[i]:
            return i, t - SC_T[i]
    return 0, t


# ================================================================== frame, overlays, audio, main
def tag_text(im, x, y, txt, col, size=40, a=1.0):
    def fn(d):
        f = font(BOLD, size)
        PW.spaced(d, x + 2, y + 3, txt, f, (0, 0, 0, 200), 4)
        PW.spaced(d, x, y, txt, f, col + (255,), 4)
    import closer as C
    C.faded(im, a, fn)


def frame_im(t):
    import closer as C
    i, u = scene_at(t)
    a, info, ex = SCENES[i](u)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    for lab, hp, r in info.get("heads", []):
        if not lab:
            continue
        col = RED if lab == "OBSESSION" else TEAL if lab == "DISCIPLINE" else GOLD
        tag_text(im, hp[0], hp[1] - 120, lab, col, 34 if i != 1 else 40)
    # text rules: labels, counters, one short payoff header in the upper space; never bottom captions
    if i == 0:
        C.counter(im, 170, 130, "POSITION", f"{ex['pos']}/4", smooth(prog(u, 0.2, 0.5)), TEAL)
    if i == 2:
        C.counter(im, W - 170, 130, "DAY", str(ex["day"]), smooth(prog(u, 0.0, 0.3)), FLAME)
    if i == 3 and u > 1.0:
        tag_text(im, W / 2, 270, "NOT DISCIPLINE ANYMORE", (240, 240, 246), 46, smooth(prog(u, 1.2, 1.7)) * (1 - smooth(prog(u, 2.6, 3.0))))
    if i == 4:
        if ex["go"]:
            C.counter(im, W - 170, 130, "TIME", f"{ex['timer']:.2f}", smooth(prog(u, 1.5, 1.8)), RED)
        if u < 1.5:
            tag_text(im, W / 2, 330, str(max(1, min(3, 3 - int(u / 0.5)))), (255, 235, 200), 220, smooth(prog(u % 0.5, 0.0, 0.08)) * (1 - smooth(prog(u % 0.5, 0.34, 0.5))))
        if u > TB_T + 0.4:
            tag_text(im, W / 2, 270, "OBSESSION WON THE LAST RACE", (255, 110, 70), 46, smooth(prog(u, TB_T + 0.4, TB_T + 0.9)))
    # micro-stories: 0.5 s fade to black out and in (the music runs on underneath)
    k = 1.0
    t0 = 0.0
    for te in MS_END:
        if te - 0.5 < t <= te:
            k = min(k, (te - t) / 0.5)
        if te <= t < te + 0.5:
            k = min(k, (t - te) / 0.5)
    if t < 0.4:
        k = min(k, 0.4 + t / 0.4 * 0.6)
    if k < 0.999:
        im = Image.blend(Image.new("RGBA", im.size, (0, 0, 0, 255)), im, max(0.0, k))
    return im


def frame(t):
    return np.asarray(brand.tag(frame_im(t)).convert("RGB"))


def render(i):
    return frame(i / FPS * SPEED).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def boom(at, f0=55, dur=1.2, g=1.0):
        tt = np.arange(int(dur * SR)) / SR
        w = np.sin(2 * math.pi * (f0 * (1 + 2.5 * np.exp(-tt * 9))) * tt) * np.exp(-tt * 3.2)
        mix_in(out, w * 1.6, at, g, 0.0)
        burst(at, 0.5, 80, 2500, 0.45 * g, int(at * 7) + 1)

    put(out, track("The Escalation.mp3", 0.0, VDUR - 0.5), 0.0, 0.7, fin=0.3, fout=1.2)
    tb1 = SC_T[0] + t_break1()
    for k in range(int(tb1 / 0.263)):                                           # race footsteps: 3.8 steps/s
        burst(0.1 + 0.263 * k, 0.07, 300, 2500, 0.10, 20 + k % 5)
    burst(tb1, 1.6, 500, 4000, 0.30, 31)                                        # the crowd roars
    boom(tb1, 70, 0.9, 0.7)
    for k in range(10):
        burst(SC_T[1] + 0.2 + 0.2 * k, 0.15, 800, 3500, 0.07, 40 + k)        # camera clicks
    burst(SC_T[1], 2.8, 60, 300, 0.12, 49)                                      # heavy quiet
    for s_ in range(4):                                                         # training: breath, steps
        b0 = SC_T[2] + s_ * 2.0
        for k in range(8):
            burst(b0 + 0.1 + 0.24 * k, 0.09, 200, 1600, 0.16, 60 + k)
    burst(SC_T[2] + 6.0, 2.0, 3000, 9000, 0.12, 71)                             # rain
    boom(SC_T[2] + 6.9, 45, 1.2, 0.9)                                           # thunder
    tt = np.arange(int(1.0 * SR)) / SR                                          # riser into the burn
    rs_ = np.sin(2 * math.pi * (180 + 900 * tt ** 2) * tt) * tt ** 2 * 0.25
    mix_in(out, rs_, SC_T[3], 0.9, 0.0)
    boom(SC_T[3] + 1.0, 48, 1.8, 1.4)
    burst(SC_T[3] + 1.0, 2.0, 400, 6000, 0.3, 81)                               # fire whoosh
    for k in range(40):
        burst(SC_T[3] + 1.2 + 0.05 * k, 0.04, 2500, 9000, 0.06, 90 + k % 9)    # crackle
    burst(SC_T[4] + 1.5, 0.25, 200, 6000, 1.0, 101)                             # the gun
    boom(SC_T[4] + 1.5, 60, 0.6, 0.8)
    for k in range(int((TB_T - 1.6) / 0.263)):
        burst(SC_T[4] + 1.7 + 0.263 * k, 0.07, 300, 2500, 0.12, 110 + k % 5)
    burst(SC_T[4] + 1.5, TB_T - 1.5, 800, 6000, 0.10, 120)
    boom(SC_T[4] + TB_T, 40, 1.8, 1.6)
    burst(SC_T[4] + TB_T, 2.0, 400, 7000, 0.4, 121)                             # the crowd erupts
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 0.8, 0.0, 1)[:, None]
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
    print('Credit: Music: "The Escalation" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
