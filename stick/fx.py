#!/usr/bin/env python3
"""FX: the post-production toolkit we were missing (numpy + PIL, CPU only, fast enough for 1080x1920 at 30 fps).

What the reference reels have that our flat drawings did not, and what this module adds:
  * Add            additive light buffer: soft glows, sparks, embers, fire sprites, light streaks (real "light adds up")
  * bloom          bright-pass glow (lamps, fire, the moon)
  * godrays        radial light shafts from a light source (moon, torch, spotlight)
  * reflect        glossy wet floor: the scene mirrored below the horizon, blurred and faded with distance
  * dof            depth-of-field: blur a background layer behind a sharp subject
  * heat           heat-haze / fire distortion around a region
  * shock          shockwave ring with lens distortion
  * chroma         chromatic aberration (strong at impacts)
  * grade          filmic tone curve + colour grade + vignette + film grain
  * shake          spring-damped camera shake driven by impact events
  * ramp           speed ramps (slow motion at the key moment, fast cuts elsewhere)
  * motion_ghosts  motion-blur by trailing afterimages of a moving subject
"""
import math

import numpy as np
from PIL import Image, ImageFilter

W, H = 1080, 1920


# ------------------------------------------------------------------ basic helpers
def gblur(a, r):
    """gaussian blur of a float (H, W, 3) image (via PIL, fast)"""
    if r <= 0.3:
        return a
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)


def small(a, f=4):
    h, w = a.shape[:2]
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w // f, h // f), Image.BILINEAR), np.float32)


def up(a, size):
    return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize(size, Image.BILINEAR), np.float32)


_SPR = {}


def sprite(r):
    """a gaussian blob sprite, radius r (pixels at the additive buffer's resolution)"""
    r = max(1, int(round(r)))
    if r not in _SPR:
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        d2 = (xx * xx + yy * yy) / float(r * r)
        _SPR[r] = np.exp(-d2 * 2.4 * 2.4 / 2) * np.clip(1 - d2, 0, 1) ** 2      # compact support: no visible square edge
    return _SPR[r]


class Add:
    """additive light buffer at 1/F resolution; everything drawn here ADDS to the frame (bright things stay bright)"""

    def __init__(self, w=W, h=H, F=2):
        self.F = F
        self.w, self.h = w // F, h // F
        self.buf = np.zeros((self.h, self.w, 3), np.float32)

    def glow(self, x, y, r, col, a=1.0):
        F = self.F
        x, y, r = x / F, y / F, r / F
        s = sprite(min(r, 220))
        R = s.shape[0] // 2
        x0, y0 = int(round(x)) - R, int(round(y)) - R
        sx0, sy0 = max(0, -x0), max(0, -y0)
        sx1, sy1 = min(s.shape[1], self.w - x0), min(s.shape[0], self.h - y0)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        k = s[sy0:sy1, sx0:sx1, None] * a
        self.buf[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1] += k * np.array(col, np.float32)[None, None, :]

    def streak(self, x0, y0, x1, y1, col, w=3.0, a=1.0, n=None):
        """a light streak: a line of small glows (sparks, tracers, rain)"""
        L = math.hypot(x1 - x0, y1 - y0)
        n = n or max(2, int(L / max(2.0, w * 0.8)))
        for i in range(n + 1):
            t = i / n
            self.glow(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w, col, a * (0.35 + 0.65 * t))

    def apply(self, a, gain=1.0):
        add = np.asarray(Image.fromarray(np.clip(self.buf, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)
        return a + add * gain


# ------------------------------------------------------------------ light effects
def bloom(a, thr=170.0, r=26.0, k=0.75):
    s = small(a, 4)
    bright = np.clip(s - thr, 0, 255) * (255.0 / max(1.0, 255.0 - thr))
    g = gblur(bright, r / 4)
    g2 = gblur(bright, r / 1.3)
    big = up(g, (a.shape[1], a.shape[0])) * 0.65 + up(g2, (a.shape[1], a.shape[0])) * 0.55
    return a + big * k


def godrays(a, src, k=0.5, steps=16, thr=200.0, decay=0.93):
    """radial light shafts from the screen point src = (x, y); only bright pixels cast them"""
    s = small(a, 4)
    mask = np.clip(s - thr, 0, 255) * (255.0 / max(1.0, 255.0 - thr))
    h, w = mask.shape[:2]
    sx, sy = src[0] / 4, src[1] / 4
    acc = np.zeros_like(mask)
    cur = Image.fromarray(np.clip(mask, 0, 255).astype(np.uint8))
    wgt = 1.0
    for i in range(steps):
        sc = 1.0 + 0.035 * (i + 1)
        # zoom toward the source: crop around src and resize back
        cw, ch = w / sc, h / sc
        left, top = sx - (sx) / sc, sy - (sy) / sc
        z = cur.crop((left, top, left + cw, top + ch)).resize((w, h), Image.BILINEAR)
        acc += np.asarray(z, np.float32) * wgt
        wgt *= decay
        cur = z
    acc /= steps * 0.35
    return a + up(acc, (a.shape[1], a.shape[0])) * k


def reflect(a, horizon, k=0.5, r=5.0, fade=520.0, x_shift=0.0):
    """a glossy floor: mirror the picture above `horizon` into the rows below it"""
    h = a.shape[0]
    out = a.copy()
    n = min(h - horizon, horizon)
    if n <= 4:
        return a
    src = a[horizon - n:horizon][::-1]                    # rows just above the horizon, mirrored
    m = gblur(src.copy(), r)
    yy = np.arange(n, dtype=np.float32)[:, None, None]
    wgt = np.exp(-yy / fade) * k
    out[horizon:horizon + n] = a[horizon:horizon + n] * (1 - wgt * 0.6) + m * wgt
    return out


def dof(layer, r):
    return gblur(layer, r)


def heat(a, box, amp=6.0, t=0.0, scale=70.0):
    """heat-haze distortion inside box = (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(a.shape[1], x1), min(a.shape[0], y1)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return a
    h, w = y1 - y0, x1 - x0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (np.sin(yy / scale * 3.1 + t * 9.0) + np.sin(yy / (scale * 0.37) - t * 13.0 + xx / 90.0)) * amp * 0.5
    dy = np.sin(xx / (scale * 0.8) + t * 7.0) * amp * 0.35
    fall = np.clip(np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / (0.25 * min(w, h)), 0, 1)
    ix = np.clip(xx + dx * fall + x0, 0, a.shape[1] - 1).astype(np.int32)
    iy = np.clip(yy + dy * fall + y0, 0, a.shape[0] - 1).astype(np.int32)
    out = a.copy()
    out[y0:y1, x0:x1] = a[iy, ix]
    return out


def shock(a, cx, cy, r, width=70.0, amp=26.0):
    """an expanding ring that bends the picture (shockwave)"""
    x0, y0 = int(max(0, cx - r - width * 2)), int(max(0, cy - r - width * 2))
    x1, y1 = int(min(a.shape[1], cx + r + width * 2)), int(min(a.shape[0], cy + r + width * 2))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return a
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    d = np.sqrt(dx * dx + dy * dy) + 1e-3
    ring = np.exp(-((d - r) / width) ** 2)
    push = ring * amp
    ix = np.clip(xx - dx / d * push, 0, a.shape[1] - 1).astype(np.int32)
    iy = np.clip(yy - dy / d * push, 0, a.shape[0] - 1).astype(np.int32)
    out = a.copy()
    out[y0:y1, x0:x1] = a[iy, ix]
    out[y0:y1, x0:x1] += (ring[..., None] * 38.0).astype(np.float32)
    return out


def chroma(a, px):
    if abs(px) < 0.5:
        return a
    p = int(round(px))
    out = a.copy()
    out[:, p:, 0] = a[:, :-p, 0]
    out[:, :-p, 2] = a[:, p:, 2]
    return out


def grade(a, exposure=1.0, contrast=1.1, sat=1.08, tint=(1.0, 1.0, 1.0), vig=0.55, grain=5.0, seed=0, lift=6.0):
    """filmic tone curve, colour tint, saturation, vignette, grain"""
    x = np.maximum(a, 0) / 255.0 * exposure
    x = x * np.array(tint, np.float32)[None, None, :]
    # ACES-like filmic curve
    x = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    x = np.clip(x, 0, 1)
    x = (x - 0.5) * contrast + 0.5
    lum = (x * np.array([0.3, 0.59, 0.11], np.float32)).sum(2, keepdims=True)
    x = lum + (x - lum) * sat
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32)
    v = 1.0 - vig * (((xx - a.shape[1] / 2) / (a.shape[1] * 0.78)) ** 2 + ((yy - a.shape[0] * 0.52) / (a.shape[0] * 0.78)) ** 2)
    x = x * np.clip(v, 0.15, 1)[..., None]
    out = x * 255.0 + lift * (1 - x)
    if grain > 0:
        rng = np.random.default_rng(seed)
        out += rng.normal(0, grain, a.shape[:2])[..., None]
    return np.clip(out, 0, 255)


# ------------------------------------------------------------------ time and camera
def shake(t, events, decay=7.0, freq=34.0):
    """events: list of (time, amplitude). returns (dx, dy) pixel offset (spring-damped noise)"""
    dx = dy = 0.0
    for te, amp in events:
        if t >= te:
            e = amp * math.exp(-(t - te) * decay)
            dx += e * math.sin((t - te) * freq + te * 3.1)
            dy += e * math.cos((t - te) * freq * 1.13 + te * 1.7)
    return dx, dy


def ramp(t, keys):
    """a speed ramp. keys: list of (video_t, scene_t) knots; linear in between (slow motion = scene_t grows slower)"""
    for (v0, s0), (v1, s1) in zip(keys, keys[1:]):
        if t <= v1:
            return s0 + (s1 - s0) * (t - v0) / max(1e-6, v1 - v0)
    return keys[-1][1] + (t - keys[-1][0])


def roll(a, dx, dy):
    """translate the whole frame by (dx, dy) pixels (edge replicated)"""
    dx, dy = int(round(dx)), int(round(dy))
    if dx == 0 and dy == 0:
        return a
    out = np.roll(a, (dy, dx), axis=(0, 1))
    if dy > 0:
        out[:dy] = out[dy:dy + 1]
    elif dy < 0:
        out[dy:] = out[dy - 1:dy]
    if dx > 0:
        out[:, :dx] = out[:, dx:dx + 1]
    elif dx < 0:
        out[:, dx:] = out[:, dx - 1:dx]
    return out


# ------------------------------------------------------------------ particles (stateless: positions are functions of time)
def fire_sprites(add, x, y, t, n=46, width=60.0, height=300.0, rate=1.6, seed=1, power=1.0):
    """a column of flame: sprites born at the base, rising, shrinking, going from white-yellow to red; also ember sparks"""
    rg = np.random.default_rng(seed)
    for j in range(n):
        ph = (t * rate + rg.uniform()) % 1.0
        ox = rg.normal(0, width * 0.35) * (1 - ph * 0.4)
        px = x + ox + 14 * math.sin(t * 7 + j) * ph
        py = y - ph * height * rg.uniform(0.6, 1.1)
        r = (width * 0.62) * (1 - ph) ** 0.8 + 8
        c = (255, 80 + 150 * (1 - ph) ** 1.5, 20 + 120 * (1 - ph) ** 3)
        add.glow(px, py, r * 1.5, c, 0.55 * (1 - ph) * power)
    for j in range(int(n * 0.6)):
        ph = (t * rate * 0.7 + rg.uniform()) % 1.0
        px = x + rg.normal(0, width * 0.6) + 60 * ph * math.sin(j * 1.7 + t)
        py = y - ph * height * 1.6 * rg.uniform(0.5, 1.2)
        add.glow(px, py, 4 + 3 * (1 - ph), (255, 210, 120), 1.2 * (1 - ph) * power)


def sparks(add, x, y, t, t0, n=40, speed=520.0, g=900.0, life=1.1, seed=2, col=(255, 200, 100), dirn=None):
    age = t - t0
    if age < 0 or age > life:
        return
    rg = np.random.default_rng(seed)
    for j in range(n):
        a = rg.uniform(0, 2 * math.pi) if dirn is None else dirn + rg.normal(0, 0.5)
        v = speed * rg.uniform(0.3, 1.0)
        px = x + math.cos(a) * v * age
        py = y + math.sin(a) * v * age + 0.5 * g * age * age
        add.streak(px - math.cos(a) * v * 0.03, py - math.sin(a) * v * 0.03, px, py, col, 3.0, 1.3 * (1 - age / life))


def dust(add, x, y, t, t0, n=14, spread=200.0, life=0.9, seed=3, col=(190, 150, 100), a=0.28):
    age = t - t0
    if age < 0 or age > life:
        return
    rg = np.random.default_rng(seed)
    for j in range(n):
        px = x + rg.normal(0, spread * 0.4) * (0.4 + age) * 1.4
        py = y - age * 90 * rg.uniform(0.3, 1.2) + rg.normal(0, 8)
        add.glow(px, py, 40 + 80 * age, col, a * (1 - age / life))
