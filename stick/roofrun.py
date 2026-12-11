#!/usr/bin/env python3
"""THE ROOFTOP RUN - long-form (landscape 1920x1080, ~2:00). A kid everyone told to stop jumping; only his mom said
KEEP JUMPING. One stormy night her inhaler is empty, the ambulance is 45 minutes away, the roads are flooded, and the
only open pharmacy is across the city - over the rooftops.

HOOK    night, rain, lightning: he leaps a gap between two roofs in slow motion; freeze: EVERYONE TOLD HIM TO STOP.
CH 1    by day he vaults benches, walls and rails; the neighbours shout, laugh, point. TOLD TO STOP: 1 -> 247.
HOME    mom: "KEEP JUMPING, ZAK." The inhaler: 2 PUFFS LEFT. "I'LL BUY A NEW ONE TOMORROW."
STORM   she can't breathe; EMPTY; the ambulance 45 MIN; the flooded street from the window; "I CAN MAKE IT." 12:00.
RUN     ladder, hurdles, leaps, a cat leap and hang over the drop; the pharmacist: "HOW DID YOU GET HERE?!" (he points
        up); back: the hook leap again, this time to the end; he slips; the voices; mom's voice; he gets up.
HOME    00:09. He kneels by her (two-person capture 22_03/23_03). "I KEPT JUMPING, MOM."
DAWN    the neighbours cheer from their windows; TIMES HE STOPPED: 0; the last leap into the sun.
        THEY CALLED IT A WASTE OF TIME. / IT WAS TRAINING.

Motion (all CMU): run 09_01, running leap 49_04, hurdle 127_25 (both moved along their own captured root path), walk
07_01, ladder 14_33, hang + pull-up 01_12, trip 104_13 + 90_16, get up 140_01, sit 13_04, sit + comfort 22_03/23_03,
point 18_11, laugh 79_70, sad 79_71, scared 79_73, upset 79_74, joy 79_69, wave 141_16.

    python3 stick/roofrun.py --stills [t ...]   -> stick/roofrun/stills.png   (t = video seconds)
    python3 stick/roofrun.py stick/rooftop-run.mp4
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

os.environ.setdefault("TP_WIDE", "1")
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perfect_wave as PW  # noqa
import race as R  # noqa
import hq  # noqa
import brand  # noqa
import plank as PK  # noqa
import biz as BZ  # noqa
import tryagain2 as TA  # noqa
from biz import figure3, box, pool, sky, P3, walk3, run3, loop3, blendp  # noqa
from janitor import clip_poly, seg3, poly3, ground3, finish, letterbox, caption, name_card, vhs, haze, dust, cap  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track, text  # noqa
from mocap import SEG  # noqa
from orbit3d import blend3, shift3, to_floor, PCam  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "roofrun"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
KID = (234, 236, 242)
CAP_COL = (236, 120, 40)
RED = (235, 70, 60)
NEIGH = (196, 198, 206)

JUMP, HURD, WALK = "049/49_04", "127/127_25", "007/07_01"
POINT, IDLE, JOY, LAUGH, SADC, UPSET, WAVE = ("018/18_11", "079/79_73", "079/79_69", "079/79_70", "079/79_71",
                                              "079/79_74", "141/141_16")
LADDER, HANG, SIT, TRIP, DIVE, GETUP = "014/14_33", "001/01_12", "013/13_04", "104/104_13", "090/90_16", "140/140_01"
SIT_A, KNEEL_B = "022/22_03", "023/23_03"

# ---------------------------------------------------------------- motion: everything moves along the capture's own path
RV = BZ.RSTRIDE / BZ.RUN_P            # the run clip's natural speed (~580/s): no foot sliding
LJ_C0, LJ_TO, LJ_LA, LJ_END = 0.95, 1.32, 1.82, 2.0      # 49_04: last stride, takeoff, touchdown, settled
HU_A, HU_B = 0.5, 1.15                                   # 127_25 hurdle
RATE_G = 1.25                         # the ground phases of a leap/hurdle play a little faster than captured
_RX = {}


def rootx(name, ct, key="hip"):
    """forward travel of a joint in the capture (our units), relative to the clip start"""
    kk = (name, round(ct, 3), key)
    if kk not in _RX:
        _RX[kk] = TA.clip(name).pts(ct, x0=0, floor=0, scale=1)[key][0] * S
    return _RX[kk]


def leap_times(air_rate=1.0):
    return (LJ_TO - LJ_C0) / RATE_G, (LJ_LA - LJ_TO) / air_rate, (LJ_END - LJ_LA) / RATE_G


def leap_ct(v, air_rate=1.0):
    t1, t2, t3 = leap_times(air_rate)
    if v < t1:
        return LJ_C0 + v * RATE_G
    if v < t1 + t2:
        return LJ_TO + (v - t1) * air_rate
    return min(LJ_END, LJ_LA + (v - t1 - t2) * RATE_G)


def leap_dx(ct, g=1.0, key="hip"):
    """the capture's own forward travel; only the airborne part is stretched by g (a longer, flatter flight)"""
    r0 = rootx(JUMP, LJ_C0)
    if ct <= LJ_TO:
        return rootx(JUMP, ct, key) - r0
    if ct <= LJ_LA:
        return rootx(JUMP, ct, key) - r0 + (g - 1) * (rootx(JUMP, ct) - rootx(JUMP, LJ_TO))
    return rootx(JUMP, ct, key) - r0 + (g - 1) * (rootx(JUMP, LJ_LA) - rootx(JUMP, LJ_TO))


def leap_pose(v, x0, y0, g=1.0, dy=0.0, lift=0.0, air_rate=1.0):
    ct = leap_ct(v, air_rate)
    k = clamp((ct - LJ_TO) / (LJ_LA - LJ_TO))
    yo = y0 + (lift * 4 * k * (1 - k) + dy * k * k)
    return shift3(P3(JUMP, ct, x0 + leap_dx(ct, g), 0, 0.0), 0, yo, 0)


def leap_edges(x0, g=1.0):
    """(take-off edge, landing edge): just past the planted toe, just before the landing heel"""
    toe = x0 + rootx(JUMP, 1.30, "fl") - rootx(JUMP, LJ_C0) + 14
    heel = x0 + leap_dx(1.80, g, "fr") - 22
    return toe, heel


def hurdle_pose(v, x0, y0):
    ct = min(HU_B, HU_A + v * RATE_G)
    return shift3(P3(HURD, ct, x0 + rootx(HURD, ct) - rootx(HURD, HU_A), 0, 0.0), 0, y0, 0)


HURDLE_T = (HU_B - HU_A) / RATE_G
HURDLE_DX = None       # filled lazily (needs the clip)


def hurdle_dx():
    return rootx(HURD, HU_B) - rootx(HURD, HU_A)


def hurdle_obstacle_x(x0):
    """where the legs pass highest"""
    return x0 + 0.5 * (rootx(HURD, 0.8, "fl") + rootx(HURD, 0.8, "fr")) - rootx(HURD, HU_A)


def trip_pose(u, x, z):
    q = P3(TRIP, lerp(0.62, 1.18, clamp(u / 0.55)), x, z, math.pi)
    if u >= 0.42:
        dv = P3(DIVE, lerp(3.3, 3.95, clamp((u - 0.5) / 0.45)), x, z, 0.0)
        q = blend3(q, dv, smooth(clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = to_floor(q, smooth(clamp((u - 0.3) / 0.3)))
    return q


class Plan:
    """a run of segments: ("run", dur) ("hurdle", kind) ("leap", g, dy, lift, air_rate) ("trip",) ("down", dur)
    ("getup",) ("stand", dur). Tracks x/y, landings and obstacles; segments crossfade over BL seconds."""
    BL = 0.12

    def __init__(self, segs, x0=0.0, y0=0.0):
        self.segs = []
        self.obst, self.lands, self.leaps = [], [], []
        t, x, y = 0.0, x0, y0
        for sg in segs:
            kind = sg[0]
            if kind == "run" or kind in ("down", "stand"):
                dur = sg[1]
            elif kind == "hurdle":
                dur = HURDLE_T
                self.obst.append((hurdle_obstacle_x(x), y, sg[1]))
                self.lands.append((t + (1.12 - HU_A) / RATE_G, x + rootx(HURD, 1.12) - rootx(HURD, HU_A), y))
            elif kind == "leap":
                g, dy, lift, ar = sg[1], sg[2], sg[3], sg[4]
                t1, t2, t3 = leap_times(ar)
                dur = t1 + t2 + t3
                self.leaps.append((t, x, y, g, dy) + leap_edges(x, g))
                self.lands.append((t + t1 + t2, x + leap_dx(LJ_LA, g), y + dy))
            elif kind == "trip":
                dur = 0.9
                self.lands.append((t + 0.75, x + 60, y))
            elif kind == "getup":
                dur = 1.9
            self.segs.append((sg, t, dur, x, y))
            if kind == "run":
                x += RV * dur
            elif kind == "hurdle":
                x += hurdle_dx()
            elif kind == "leap":
                x += leap_dx(LJ_END, sg[1])
                y += sg[2]
            t += dur
        self.T, self.x_end, self.y_end = t, x, y

    def _seg_pose(self, i, v):
        sg, t0, dur, x, y = self.segs[i]
        kind = sg[0]
        ex = "determined"
        over = max(0.0, v - dur)
        if kind == "run":
            xx = x + RV * v
            return shift3(run3(xx, xx, 0, 0.0), 0, y, 0), ex
        if kind == "hurdle":
            p = hurdle_pose(min(v, dur), x, y)
        elif kind == "leap":
            p = leap_pose(min(v, dur), x, y, sg[1], sg[2], sg[3], sg[4])
            t1, t2, _ = leap_times(sg[4])
            if t1 < v < t1 + t2:
                ex = "shocked" if sg[1] > 1.2 else "determined"
        elif kind == "trip":
            p, ex = shift3(trip_pose(v, x, 0), 0, y, 0), "shocked"
        elif kind == "down":
            p, ex = shift3(trip_pose(1.0, x, 0), 0, y, 0), "cry"
        elif kind == "getup":
            g = shift3(P3(GETUP, lerp(1.7, 4.6, clamp(v / dur)), x, 0, 0.0), 0, y, 0)
            p = blend3(shift3(trip_pose(1.0, x, 0), 0, y, 0), g, smooth(clamp(v / 0.25)))
        else:
            p = shift3(P3(IDLE, 0.4 + (v * 0.3) % 1.0, x, 0, 0.0), 0, y, 0)
        if over > 0 and kind in ("hurdle", "leap"):
            p = shift3(p, RV * over, 0, 0)
        return p, ex

    def pose(self, u):
        u = max(0.0, u)
        for i, (sg, t0, dur, x, y) in enumerate(self.segs):
            if u < t0 + dur or i == len(self.segs) - 1:
                v = u - t0
                p, ex = self._seg_pose(i, v)
                if i > 0 and v < self.BL:
                    pp, _ = self._seg_pose(i - 1, self.segs[i - 1][2] + v)
                    p = blendp(pp, p, smooth(v / self.BL))
                return p, p["hip"][0], ex, sg[0], v
        raise ValueError

    def landed(self, u, within=0.6):
        """landings that happened in the last `within` seconds: (age, x, y)"""
        return [(u - t, x, y) for t, x, y in self.lands if 0 <= u - t < within]

    def shake(self, u, amp=10.0):
        return sum(amp * math.exp(-(u - t) / 0.1) * math.sin((u - t) * 70) for t, _, _ in self.lands if 0 <= u - t < 0.4)


def pose_pair(name, t, hip_at, heading, ref, axis):
    """like pose3, but keeps the capture's real hip x/z (relative to `ref`, along `axis`) so that the two halves of a
    two-person capture stay where they were to each other"""
    c = TA.clip(name)
    f = c.frame(t)
    i = int(f)
    a = f - i
    J = {k: c.J[k][i] * (1 - a) + c.J[k][i + 1] * a for k in c.J}
    ax0, ax1 = axis

    def loc(v):
        return np.array([v[0] * ax0 + v[2] * ax1, v[1], -v[0] * ax1 + v[2] * ax0])

    def d(a_, b_):
        v = loc(J[b_] - J[a_])
        n = np.linalg.norm(v)
        return v / n if n > 1e-6 else np.array([0.0, 1.0, 0.0])
    k = c.px * S
    rel = loc(J["hip"] - ref) * k
    hip = np.array([rel[0], (J["hip"][1] - ref[1]) * k, rel[2]])
    P = {"hip": hip}
    P["neck"] = hip + d("hip", "neck") * SEG["neck"] * S
    P["head"] = P["neck"] + d("neck", "headtop") * SEG["head"] * S
    for s_ in "lr":
        P["e" + s_] = P["neck"] + d("sh" + s_, "e" + s_) * SEG["el"] * S
        P["h" + s_] = P["e" + s_] + d("e" + s_, "h" + s_) * SEG["hl"] * S
        P["k" + s_] = hip + d("hip" + s_, "k" + s_) * SEG["kl"] * S
        P["f" + s_] = P["k" + s_] + d("k" + s_, "f" + s_) * SEG["fl"] * S
    raw_low = (min(J["fl"][1], J["fr"][1]) - ref[1]) * k
    dy = raw_low - min(P["fl"][1], P["fr"][1])
    ch, sh = math.cos(heading), math.sin(heading)
    out = {}
    for kk, v in P.items():
        fwd, up, lat = v[0], v[1] + dy, v[2]
        out[kk] = np.array([hip_at[0] + fwd * ch - lat * sh, up, hip_at[1] + fwd * sh + lat * ch])
    return out


def say(st, s, t0, t1, txt, sp, dx=30, dy=-120, size=40):
    """a speech bubble over a figure (sp = its screen pose)"""
    if t0 <= s < t1:
        R.bubble(st, s, t0, t1, txt, sp["head"][0] + dx, sp["head"][1] + dy, size)


def face_cam(head, hd, dist, side=0.0, pitch=0.05, cy=0.5, f=1500):
    """a close-up camera in front of a face looking along -heading"""
    yaw = math.atan2(-math.cos(hd), -math.sin(hd)) + side
    return PCam(tuple(head), yaw, pitch, dist, f, W, H, cy)



# ---------------------------------------------------------------- lightning + effects
def strike_level(u, t0s):
    """flash brightness for strikes at times t0s: a hit, a short dark gap, a second hit, then a decay"""
    I = 0.0
    for t in t0s:
        v = u - t
        if 0 <= v < 0.06:
            I = max(I, 1.0)
        elif 0.06 <= v < 0.11:
            I = max(I, 0.12)
        elif 0.11 <= v < 0.7:
            I = max(I, 0.9 * math.exp(-(v - 0.11) * 6.5))
    return I


def bolt_layer(size, x0, y0, x1, y1, seed, I, scale=1.0):
    """a jagged lightning bolt with branches, glow and a white core, on its own layer (K-scaled coordinates)"""
    g = Image.new("RGBA", size, (0, 0, 0, 0))
    if I < 0.25:
        return g
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(g)

    def jag(a, b, n, spread):
        pts = [a]
        for k in range(1, n):
            f = k / n
            pts.append((a[0] + (b[0] - a[0]) * f + rng.normal(0, spread), a[1] + (b[1] - a[1]) * f + rng.normal(0, spread * 0.3)))
        pts.append(b)
        return pts
    main = jag((x0 * K, y0 * K), (x1 * K, y1 * K), 14, 26 * K * scale)
    branches = []
    for _ in range(3):
        j = int(rng.integers(3, 10))
        a = main[j]
        b = (a[0] + rng.uniform(-160, 160) * K * scale, a[1] + rng.uniform(80, 220) * K * scale)
        branches.append(jag(a, b, 6, 14 * K * scale))
    al = int(255 * min(1.0, I))
    for pts, w in [(main, 1.0)] + [(b, 0.5) for b in branches]:
        d.line(pts, fill=(170, 190, 255, al // 3), width=int(18 * K * scale * w) + 1)
    g = g.filter(ImageFilter.GaussianBlur(8 * K * scale))
    d = ImageDraw.Draw(g)
    for pts, w in [(main, 1.0)] + [(b, 0.5) for b in branches]:
        d.line(pts, fill=(245, 248, 255, al), width=max(1, int(4 * K * scale * w)))
    return g


def overlay(im, rgba, outline=0):
    """blend a flat colour over the whole frame (ImageDraw would overwrite, not blend), or just a border"""
    g = Image.new("RGBA", im.size, rgba if not outline else (0, 0, 0, 0))
    if outline:
        ImageDraw.Draw(g).rectangle((0, 0, im.size[0] - 1, im.size[1] - 1), outline=rgba, width=outline)
    im.alpha_composite(g)


def faded(im, a, fn):
    """draw with fn(ImageDraw) on its own layer, then blend it in at opacity a (direct ImageDraw on RGBA overwrites)"""
    if a <= 0.01:
        return
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(g))
    if a < 0.99:
        g.putalpha(g.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(g)


def flash_tint(st, I, col=(200, 215, 255), a=0.22):
    if I > 0.02:
        overlay(st, col + (int(255 * a * I),))


def splash(st, cam, x, y, age, wet=True):
    """landing: water rings + droplets (wet roofs) or a dust puff (dry street)"""
    if age < 0 or age > 0.6:
        return
    d = ImageDraw.Draw(st)
    k = age / 0.6
    if not wet:
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for j in range(6):
            px = x + (j - 2.5) * 22 * (1 + 2 * k)
            c = cam.pt((px, y + 12 + 30 * k, 0))
            r = (18 + 40 * k) * cam.scale_at((px, y, 0))
            gd.ellipse(((c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K), fill=(235, 222, 200, int(120 * (1 - k))))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * K)))
        return
    for j, zz in enumerate((-20, 20)):
        c = cam.pt((x + 10 * j, y + 1, zz))
        z = cam.scale_at((x, y, zz))
        r = (30 + 140 * k) * z
        col = (190, 210, 255) if wet else (230, 215, 185)
        d.ellipse(((c[0] - r) * K, (c[1] - r * 0.3) * K, (c[0] + r) * K, (c[1] + r * 0.3) * K),
                  outline=col + (int(200 * (1 - k)),), width=max(1, int(3 * K)))
    rng = np.random.default_rng(int(x) % 997)
    for _ in range(12):
        a = rng.uniform(0.3, math.pi - 0.3)
        sp = rng.uniform(150, 320)
        dz = rng.uniform(-60, 60)
        px = x + math.cos(a) * sp * age
        py = y + math.sin(a) * sp * age - 700 * age * age
        if py < y:
            continue
        c = cam.pt((px, py, dz))
        r = 4 * cam.scale_at((px, py, dz))
        ell(d, c[0], c[1], r, r, ((210, 225, 255) if wet else (225, 210, 180)) + (int(220 * (1 - k)),))


def breath(st, cam, head, hd, age):
    """a soft puff of breath in front of a face"""
    if not (0 <= age < 1.2):
        return
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    f = np.array([math.cos(hd), 0, math.sin(hd)])
    for j in range(5):
        p = head + f * (30 + 60 * age + 12 * j) + np.array([0, -10 + 8 * j * age, 0])
        c = cam.pt(p)
        r = (16 + 30 * age + 6 * j) * cam.scale_at(p)
        gd.ellipse(((c[0] - r) * K, (c[1] - r) * K, (c[0] + r) * K, (c[1] + r) * K), fill=(235, 240, 255, int(90 * (1 - age / 1.2))))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(10 * K)))


def warm_glow(im, a):
    if a > 0:
        g = Image.new("RGBA", im.size, (255, 200, 120, int(70 * a)))
        im.alpha_composite(g)


def word_pop(im, s, t0, t1, txt, x, y, size=60, col=(255, 255, 255), rot=0):
    """an effect word (PSSHT, *GASP*, *cough*) that pops in and fades"""
    if not (t0 <= s < t1):
        return
    k = hq.pop(s, t0, 0.2) * (1 - smooth(prog(s, t1 - 0.2, t1)))
    if k < 0.05:
        return
    f = font(BOLD, max(6, int(size * k)))
    tw = f.getlength(txt)
    g = Image.new("RGBA", (int(tw + 40), int(size * 1.6)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.text((20 + 3, 6 + 3), txt, font=f, fill=(0, 0, 0, int(160 * k)))
    gd.text((20, 6), txt, font=f, fill=col + (int(255 * min(1, k)),))
    if rot:
        g = g.rotate(rot, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(g, (int(x - g.size[0] / 2), int(y - g.size[1] / 2)))


def skyline(d, cam, z=2600, seed=3, col=(26, 28, 46), lit=0.45, x0=-3000, x1=3600):
    """biz.skyline with windows that survive steep camera angles"""
    rng = np.random.default_rng(seed)
    x = x0
    while x < x1:
        w = rng.uniform(220, 380)
        h = rng.uniform(600, 1700)
        box(d, cam, x, x + w, 0, h, z, z + 200, col, top=False)
        for wy in np.arange(80, h - 60, 110):
            for wx in np.arange(x + 30, x + w - 40, 70):
                if rng.uniform() < lit:
                    a, b = cam.pt((wx, wy, z - 1)), cam.pt((wx + 34, wy + 50, z - 1))
                    rrect(d, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), 1, (240, 200, 120, 255))
        x += w + rng.uniform(20, 120)


def tower(d, cam, x0, x1, z0, z1, top, col, seed, lit=0.45):
    """a building block from the street up to `top`, lit windows on the side facing the camera"""
    poly3(d, cam, [(x0, STREET, z0), (x1, STREET, z0), (x1, top, z0), (x0, top, z0)], col + (255,))
    side_x = x1 if cam.C[0] > x1 else (x0 if cam.C[0] < x0 else None)
    if side_x is not None:
        poly3(d, cam, [(side_x, STREET, z0), (side_x, STREET, z1), (side_x, top, z1), (side_x, top, z0)], tuple(int(v * 0.7) for v in col) + (255,))
    rng = np.random.default_rng(seed)
    for y in np.arange(top - 120, STREET + 100, -150):
        for x in np.arange(x0 + 50, x1 - 60, 110):
            if rng.uniform() < lit and cam.depth((x, y, z0)) > 60:
                q = clip_poly([np.array(p, float) for p in ((x, y, z0 - 1), (x + 60, y, z0 - 1), (x + 60, y + 80, z0 - 1), (x, y + 80, z0 - 1))], cam)
                if len(q) >= 3:
                    poly(d, q, ((255, 214, 140) if rng.uniform() < 0.8 else (140, 200, 255)) + (255,))


def roof_props(st, d, cam, x0, x1, top, seed, s):
    rng = np.random.default_rng(seed)
    # parapet
    poly3(d, cam, [(x0, top, -260), (x1, top, -260), (x1, top + 40, -260), (x0, top + 40, -260)], (70, 72, 86, 255))
    # water tank
    tx = rng.uniform(x0 + 150, x1 - 150) if x1 - x0 > 400 else (x0 + x1) / 2
    box(d, cam, tx - 70, tx + 70, top, top + 60, 180, 320, (60, 60, 70))
    PK.capsule(d, cam.pt((tx, top + 110, 250)), cam.pt((tx, top + 230, 250)), 60 * cam.scale_at((tx, top + 170, 250)), (150, 150, 160), (40, 40, 48))
    # AC units + a satellite dish
    for k in range(2):
        ax = rng.uniform(x0 + 80, x1 - 80)
        box(d, cam, ax - 40, ax + 40, top, top + 50, 80 + k * 40, 130 + k * 40, (120, 124, 136))
    dx = rng.uniform(x0 + 100, x1 - 100)
    seg3(d, cam, np.array([dx, top, 260]), np.array([dx, top + 110, 260]), (120, 120, 130, 255), 5)
    c = cam.pt((dx, top + 130, 250))
    r = 34 * cam.scale_at((dx, top + 130, 250))
    ell(d, c[0], c[1], r, r * 0.8, (200, 200, 210, 255))
    # laundry line
    p0, p1 = np.array([x0 + 60, top + 170, 120]), np.array([x0 + 360, top + 170, 120])
    seg3(d, cam, p0, p1, (200, 200, 210, 200), 2)
    for k, col in enumerate(((220, 60, 60), (60, 120, 220), (240, 220, 90))):
        u = 0.25 + 0.25 * k
        a = p0 + (p1 - p0) * u
        sw = 8 * math.sin(s * 3 + k)
        q = clip_poly([a + np.array([-24, 0, 0]), a + np.array([24, 0, 0]), a + np.array([24 + sw, -70, 0]), a + np.array([-24 + sw, -70, 0])], cam)
        if len(q) >= 3:
            poly(d, q, col + (255,))


def traffic(st, cam, s):
    """the jammed street far below: head/tail lights + sirens"""
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for lane, (col, v) in enumerate((((255, 230, 180), 0.0), ((255, 60, 50), 0.0), ((255, 230, 180), 6.0))):
        for j in range(40):
            x = -2500 + j * 150 + (s * v) % 150
            z = -200 + lane * 160
            if cam.depth((x, STREET, z)) < 50:
                continue
            a = cam.pt((x, STREET + 10, z))
            r = 9 * cam.scale_at((x, STREET, z)) + 1
            gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), col + (230,))
    for j, x in enumerate((-300, 700)):     # flashing sirens
        on = int(s * 6 + j) % 2
        a = cam.pt((x, STREET + 40, 0))
        r = 60 * cam.scale_at((x, STREET, 0)) + 6
        gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), ((255, 40, 40) if on else (40, 90, 255)) + (200,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * q)).resize(st.size, Image.BILINEAR))


def rain(st, s, n=320, a=110):
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(int(s * 40))
    for _ in range(n):
        x, y = rng.uniform(-100, W), rng.uniform(0, H)
        line(d, [(x, y), (x + 12, y + 50)], (170, 190, 230, a), 2)


def timer(im, secs, col=RED, y=96, label="SHE HAS"):
    d = ImageDraw.Draw(im)
    m, sc = int(secs) // 60, int(secs) % 60
    PW.spaced(d, W - 210, y, label, font(SEMI, 26), (220, 220, 230, 230), 8)
    PW.spaced(d, W - 210, y + 30, f"{m:02d}:{sc:02d}", font(BOLD, 86), col + (255,), 4)


def house(d, cam, x0, x1, z, h, col, seed):
    poly3(d, cam, [(x0, 0, z), (x1, 0, z), (x1, h, z), (x0, h, z)], col + (255,))
    rng = np.random.default_rng(seed)
    for wx in np.arange(x0 + 60, x1 - 80, 160):
        for wy in np.arange(140, h - 80, 170):
            q = clip_poly([np.array(p, float) for p in ((wx, wy, z - 1), (wx + 80, wy, z - 1), (wx + 80, wy + 100, z - 1), (wx, wy + 100, z - 1))], cam)
            if len(q) >= 3:
                poly(d, q, (70, 90, 120, 255))
    # awning
    poly3(d, cam, [(x0 + 20, 260, z - 2), (x1 - 20, 260, z - 2), (x1 - 20, 300, z - 90), (x0 + 20, 300, z - 90)], (200, 70, 60, 255))



def night_base(st, cam, u, strikes=(), seed=1, bolt_x=(820, 660)):
    """night sky (+ lightning behind the skyline), skyline, the jammed street far below. Returns the flash level."""
    I = strike_level(u, strikes)
    top = tuple(int(lerp(a, b, I * 0.8)) for a, b in zip((6, 8, 18), (120, 130, 190)))
    bot = tuple(int(lerp(a, b, I * 0.8)) for a, b in zip((26, 28, 48), (170, 180, 230)))
    sky(st, top, bot, stars=False)
    if I > 0.25:
        st.alpha_composite(bolt_layer(st.size, bolt_x[0], 40, bolt_x[1], 560, seed + int(sum(strikes) * 10), I, 1.3))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 3600, 41, (24, 26, 44), 0.5, x0=cam.C[0] - 5000, x1=cam.C[0] + 5000)
    traffic(st, cam, u)
    return I


def finish_night(st, s, I):
    haze(st, (120, 130, 170), 0.10)
    rain(st, s)
    flash_tint(st, I)


# ---------------------------------------------------------------- HOOK: the leap (and its replay later)
GAP0 = 0.0
ROOF_B = -70.0
STREET = -1700.0
HOOK_G = 1.6
T_LEAP = 1.45
_t1, _t2, _t3 = leap_times(0.3)
HOOK_X0 = GAP0 - (leap_edges(0.0, HOOK_G)[0] - 0.0)          # leap start x so the take-off toe is at the edge
GAP1 = leap_edges(HOOK_X0, HOOK_G)[1]
HOOK_PLAN = Plan([("run", T_LEAP), ("leap", HOOK_G, ROOF_B, 30.0, 0.3), ("run", 3.0)], HOOK_X0 - RV * T_LEAP, 0.0)
T_TO = T_LEAP + _t1
T_FREEZE = T_TO + _t2 * 0.42
T_LAND = T_TO + _t2
T_REW0, T_REW1 = T_FREEZE + 1.6, T_FREEZE + 2.6
CH1 = T_REW1 + 0.2
HOOK_STRIKES = (0.55,)


def hook_scene(st, s, freeze=True):
    s_ = min(s, T_FREEZE) if freeze else s
    p, hx, ex, kind, v = HOOK_PLAN.pose(s_)
    k = smooth(prog(s_, T_LEAP - 0.6, T_TO + 0.3))
    run_t = (hx + 160, 150, 0)
    gap_t = ((GAP0 + GAP1) / 2 + 20, 200, 0)
    tg = tuple(lerp(a_, b_, k) for a_, b_ in zip(run_t, gap_t))
    yaw, pit, dist = lerp(-0.25, -0.14, k), lerp(0.08, 0.24, k), lerp(900, 1250, k)
    if not freeze:
        k2 = smooth(prog(s_, T_LAND, T_LAND + 0.9))
        tg = tuple(lerp(a_, b_, k2) for a_, b_ in zip(tg, (hx + 160, ROOF_B + 150, 0)))
        yaw, pit, dist = lerp(yaw, -0.3, k2), lerp(pit, 0.1, k2), lerp(dist, 950, k2)
        tg = (tg[0], tg[1] + HOOK_PLAN.shake(s_, 12), tg[2])
    cam = PCam(tg, yaw, pit, dist, 1500, W, H, 0.5)
    I = night_base(st, cam, s_, HOOK_STRIKES, 3)
    d = ImageDraw.Draw(st)
    tower(d, cam, -2400, GAP0, -320, 380, 0.0, (40, 42, 58), 3)
    tower(d, cam, GAP1, 2600, -320, 380, ROOF_B, (46, 44, 60), 5)
    poly3(d, cam, [(-2400, 0, -320), (GAP0, 0, -320), (GAP0, 0, 380), (-2400, 0, 380)], (54, 56, 70, 255))
    poly3(d, cam, [(GAP1, ROOF_B, -320), (2600, ROOF_B, -320), (2600, ROOF_B, 380), (GAP1, ROOF_B, 380)], (58, 56, 72, 255))
    seg3(d, cam, np.array([GAP0, 0.5, -320]), np.array([GAP0, 0.5, 380]), (150, 150, 170, 255), 4)
    seg3(d, cam, np.array([GAP1, ROOF_B + 0.5, -320]), np.array([GAP1, ROOF_B + 0.5, 380]), (150, 150, 170, 255), 4)
    roof_props(st, d, cam, -1500, -150, 0.0, 7, s_)
    roof_props(st, d, cam, GAP1 + 350, 2000, ROOF_B, 9, s_)
    nc = cam.pt((GAP1 + 700, ROOF_B - 300, -322))
    zz = cam.scale_at((GAP1 + 700, ROOF_B - 300, -322))
    if cam.depth((GAP1 + 700, ROOF_B - 300, -322)) > 60:
        PW.spaced(d, nc[0] * K, nc[1] * K, "24/7", font(BOLD, max(8, min(300, int(70 * K * zz)))), (80, 255, 200, 255), 6 * K)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.15)
    rng = np.random.default_rng(4)
    for _ in range(50):
        x, z_ = rng.uniform(-1500, 2000), rng.uniform(-300, 360)
        y = 0.5 if x < GAP0 else (ROOF_B + 0.5 if x > GAP1 else None)
        if y is None or cam.depth((x, y, z_)) < 60:
            continue
        a = cam.pt((x, y, z_))
        L = rng.uniform(20, 60) * cam.scale_at((x, y, z_))
        line(ImageDraw.Draw(st), [(a[0] - L, a[1]), (a[0] + L, a[1])], (150, 170, 230, 90), 2)
    for age, lx, ly in HOOK_PLAN.landed(s_):
        splash(st, cam, lx, ly, age)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


# ---------------------------------------------------------------- CH 1: the neighbourhood by day
CH1_PLAN = Plan([("run", 0.9), ("hurdle", "bench"), ("run", 1.5), ("leap", 1.0, 0.0, 0.0, 1.0), ("run", 1.3),
                 ("hurdle", "rail"), ("run", 1.4), ("hurdle", "bench"), ("run", 1.3), ("leap", 1.1, 0.0, 10.0, 1.0),
                 ("run", 1.2), ("hurdle", "cart"), ("run", 3.0)], 0.0, 0.0)
CH1_DUR = 15.0
CH1_END = CH1 + CH1_DUR


def ch1_events():
    """(time, x, kind) for every obstacle, in order"""
    out = []
    for sg, t0, dur, x, y in CH1_PLAN.segs:
        if sg[0] == "hurdle":
            out.append((t0, hurdle_obstacle_x(x), sg[1]))
        elif sg[0] == "leap":
            out.append((t0, x + leap_dx(1.56, sg[1]), "wall"))
    return out


CH1_EV = ch1_events()
REACT = [(POINT, 2.0, 2.85, "angry", "GET DOWN!"), (LAUGH, 1.0, 3.2, "laugh", "HAHA! LOOK AT HIM!"),
         (UPSET, 1.0, 3.5, "angry", "STOP JUMPING!"), (POINT, 2.0, 2.85, "angry", "YOU'LL BREAK YOUR NECK!"),
         (LAUGH, 1.0, 3.2, "laugh", "WHAT A WASTE OF TIME."), (UPSET, 1.0, 3.5, "angry", "AGAIN?! STOP IT!")]
TOLD = [1, 14, 38, 90, 160, 247]


def obstacle(d, cam, x, kind):
    """street obstacles, thin along the run so the captured legs clear them"""
    if kind == "bench":
        box(d, cam, x - 26, x + 26, 62, 80, -110, 110, (150, 100, 60))
        for zz in (-90, 90):
            box(d, cam, x - 18, x + 18, 0, 62, zz - 6, zz + 6, (60, 60, 66))
    elif kind == "wall":
        box(d, cam, x - 22, x + 22, 0, 74, -230, 230, (176, 156, 134))
        for y in (25, 50):
            seg3(d, cam, np.array([x - 23, y, -230]), np.array([x - 23, y, 230]), (140, 120, 100, 255), 2)
    elif kind == "rail":
        for zz in (-110, 110):
            seg3(d, cam, np.array([x, 0, zz]), np.array([x, 92, zz]), (200, 200, 210, 255), 5)
        seg3(d, cam, np.array([x, 92, -120]), np.array([x, 92, 120]), (200, 200, 210, 255), 6)
        seg3(d, cam, np.array([x, 50, -120]), np.array([x, 50, 120]), (180, 180, 190, 255), 4)
    else:      # a fruit cart
        box(d, cam, x - 34, x + 34, 28, 80, -90, 90, (120, 80, 50))
        for zz in (-80, 80):
            c = cam.pt((x, 18, zz))
            r = 18 * cam.scale_at((x, 18, zz))
            ell(d, c[0], c[1], r, r, (40, 40, 44, 255))
        for k in range(10):
            c = cam.pt((x - 20 + (k % 3) * 20, 90, -70 + k * 15))
            r = 9 * cam.scale_at((x, 90, 0))
            ell(d, c[0], c[1], r, r, ((240, 120, 40) if k % 2 else (220, 50, 50)) + (255,))


def ch1_scene(st, s):
    u = s - CH1
    p, kx, ex, kind, v = CH1_PLAN.pose(u)
    cam = PCam((kx + 160, 170 + CH1_PLAN.shake(u, 4), 0), -0.18 + 0.03 * math.sin(u * 0.3), 0.1, 900, 1500, W, H, 0.55)
    sky(st, (130, 170, 220), (240, 220, 190), stars=False)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (150, 140, 128))
    poly3(d, cam, [(-3000, 0.5, -200), (14000, 0.5, -200), (14000, 0.5, 220), (-3000, 0.5, 220)], (178, 168, 152, 255))
    for x in np.arange((kx // 600) * 600 - 3000, kx + 4000, 600):
        house(d, cam, x, x + 560, 520, 700 + (int(x) // 600 % 3) * 140, [(196, 170, 140), (180, 150, 130), (210, 190, 160)][int(x) // 600 % 3], abs(int(x)))
    pool(st, cam, kx, 0, 600, (255, 236, 200), 0.25)
    d = ImageDraw.Draw(st)
    for t0, ox, kd in CH1_EV:
        obstacle(d, cam, ox, kd)
    for j, (t0, ox, kd) in enumerate(CH1_EV):
        nx = ox + 230
        if abs(nx - kx) > 1500:
            continue
        clipn, a, b, expr, line_ = REACT[j]
        hd = -math.pi / 2 - 0.45
        pn = loop3(clipn, a, b, u * 0.9 + j, nx, 380, hd)
        sp, q = figure3(st, cam, pn, hd, NEIGH, None, expr if u > t0 - 0.3 else "neutral")
        if j % 2 == 0:
            cap(st, cam, q, (90, 90, 100))
        say(st, s, CH1 + t0 + 0.1, CH1 + t0 + 1.8, line_, sp, 30, -120, 42)
    for age, lx, ly in CH1_PLAN.landed(u, 0.5):
        splash(st, cam, lx, ly, age, wet=False)
    sp, q = figure3(st, cam, p, 0.0, KID, None, "happy" if kind == "run" else "determined")
    cap(st, cam, q, CAP_COL)
    dust(st, cam, s, ((kx - 1200, kx + 1600), (50, 800), (-300, 500)), 40, (255, 250, 230))
    n = 0
    for (t0, _, _), val in zip(CH1_EV, TOLD):
        if u >= t0 + 0.3:
            n = val
    return n, max([max(0.0, 1 - abs(u - t0 - 0.3) / 0.2) for t0, _, _ in CH1_EV])


# ---------------------------------------------------------------- the flat
MOM = (214, 198, 236)
HAIR = (70, 46, 36)
SEPIA = np.array([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]])
WIN = (-170, 230, 190, 520)        # window on the back wall: x0, x1, y0, y1 (z = 318)


def room(st, cam, s, night, I=0.0, lamp=1.0, seat=48, bolt_seed=1, arms=True):
    """his flat: back wall + window (city outside, lightning), floor, the armchair, the side table + lamp"""
    sky(st, (20, 20, 30), (20, 20, 30), stars=False)
    d = ImageDraw.Draw(st)
    wall = (64, 70, 96) if night else (226, 196, 160)
    floor = (52, 44, 50) if night else (170, 120, 90)
    if night and I > 0:
        wall = tuple(int(lerp(a, b, 0.45 * I)) for a, b in zip(wall, (170, 180, 230)))
        floor = tuple(int(lerp(a, b, 0.3 * I)) for a, b in zip(floor, (140, 140, 190)))
    poly3(d, cam, [(-2000, 0, -900), (2000, 0, -900), (2000, 0, 320), (-2000, 0, 320)], floor + (255,))
    for zz in np.arange(-800, 320, 110):
        seg3(d, cam, np.array([-2000, 0.5, zz]), np.array([2000, 0.5, zz]), tuple(int(v * 0.8) for v in floor) + (255,), 2)
    poly3(d, cam, [(-2000, 0, 320), (2000, 0, 320), (2000, 900, 320), (-2000, 900, 320)], wall + (255,))
    wx0, wx1, wy0, wy1 = WIN
    out_col = (16, 22, 44) if night else (150, 190, 230)
    out_col = tuple(int(lerp(v, 225, 0.85 * I)) for v in out_col)
    corners = [(wx0, wy0, 318), (wx1, wy0, 318), (wx1, wy1, 318), (wx0, wy1, 318)]
    poly3(d, cam, corners, out_col + (255,))
    rng = np.random.default_rng(3)
    for _ in range(14):
        bx = rng.uniform(wx0, wx1 - 40)
        bh = rng.uniform(60, 220)
        poly3(d, cam, [(bx, wy0, 317), (bx + 50, wy0, 317), (bx + 50, wy0 + bh, 317), (bx, wy0 + bh, 317)],
              ((30, 34, 60) if night else (120, 140, 170)) + (255,))
    if night and I > 0.25:      # the bolt, seen through the glass
        pc = [cam.pt(c) for c in corners]
        bl = bolt_layer(st.size, pc[0][0] * 0.4 + pc[1][0] * 0.6, pc[3][1], pc[0][0] * 0.6 + pc[1][0] * 0.4, pc[0][1] - 20, bolt_seed, I, 0.75)
        m = Image.new("L", st.size, 0)
        ImageDraw.Draw(m).polygon([(x * K, y * K) for x, y in pc], fill=255)
        bl.putalpha(Image.fromarray(np.minimum(np.asarray(bl.split()[3]), np.asarray(m))))
        st.alpha_composite(bl)
        d = ImageDraw.Draw(st)
    if night:
        for k in range(26):
            yy = wy0 + (rng.uniform(0, 1) * (wy1 - wy0) - s * 600) % (wy1 - wy0)
            xx = rng.uniform(wx0, wx1)
            a, b = cam.pt((xx, min(wy1, yy + 30), 316)), cam.pt((xx + 6, yy, 316))
            line(d, [a, b], (150, 170, 220, 160), 2)
    for xx in (wx0, (wx0 + wx1) / 2, wx1):
        seg3(d, cam, np.array([xx, wy0, 315]), np.array([xx, wy1, 315]), (240, 240, 245, 255), 6)
    for yy in (wy0, wy1):
        seg3(d, cam, np.array([wx0, yy, 315]), np.array([wx1, yy, 315]), (240, 240, 245, 255), 6)
    if night and I > 0.05:      # the window's light thrown across the floor
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        q = [cam.pt(c) for c in ((wx0 - 40, 0.6, 300), (wx1 + 40, 0.6, 300), (wx1 + 260, 0.6, -380), (wx0 + 120, 0.6, -380))]
        ImageDraw.Draw(g).polygon([(x * K, y * K) for x, y in q], fill=(200, 210, 255, int(120 * I)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 * K)))
        d = ImageDraw.Draw(st)
    box(d, cam, 60, 300, 0, seat, 20, 220, (120, 60, 70))
    box(d, cam, 60, 300, seat, seat + 182, 190, 240, (130, 66, 76))
    if arms:
        box(d, cam, 40, 80, 0, seat + 62, 20, 240, (110, 54, 64))
    box(d, cam, 280, 320, 0, seat + 62, 20, 240, (110, 54, 64))
    box(d, cam, 380, 470, 0, 96, 60, 150, (150, 110, 80))
    seg3(d, cam, np.array([425, 96, 120]), np.array([425, 250, 120]), (60, 60, 60, 255), 4)
    box(d, cam, 390, 460, 250, 300, 85, 155, (250, 220, 160) if lamp > 0.5 else (90, 86, 80))
    if lamp > 0:
        pool(st, cam, 300, 100, 500, (255, 210, 150), 0.22 * lamp)


def mom_seated(u, rate=1.0):
    return loop3(SIT, 4.6, 7.4, u * rate, 180, 110, -math.pi / 2)


# HOME by day: "THEY SAY I'M WASTING MY TIME." - "KEEP JUMPING, ZAK."
HOME_DUR = 10.4


def home_scene(st, s, u):
    k = smooth(prog(u, 7.0, 8.0))
    cam = PCam((lerp(60, 330, k), lerp(160, 150, k), lerp(0, 90, k)), lerp(-0.12, 0.25, k), lerp(0.1, 0.12, k),
               lerp(1150 - 25 * min(u, 7), 640, k), 1500, W, H, 0.55)
    room(st, cam, s, False)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    mex = "happy" if u < 7.0 else "tired"
    msp, _ = mom_fig(st, cam, mom_seated(u), -math.pi / 2, mex)
    arr = 2.2                                   # he walks in, stops by her
    wx = min(-160.0, -160 - (arr - u) * 182)
    if u < arr:
        p, hd, kex = walk3(wx, wx, 40, 0.0), 0.0, "happy"
    elif u < 6.0:
        p = blendp(walk3(-160, -160, 40, 0.0), loop3(SADC, 1.0, 3.5, u - arr, -160, 40, -0.5), smooth(prog(u, arr, arr + 0.35)))
        hd, kex = -0.5, ("happy" if u < 2.7 else "sad")
    else:
        p = blendp(loop3(SADC, 1.0, 3.5, u - arr, -160, 40, -0.5), loop3(JOY, 0.9, 2.5, u - 6.0, -160, 40, -0.5), smooth(prog(u, 6.0, 6.3)))
        hd, kex = -0.5, "laugh" if u < 8.0 else "happy"
    ksp, q = figure3(st, cam, p, hd, KID, None, kex)
    cap(st, cam, q, CAP_COL)
    say(st, s, s - u + 0.8, s - u + 2.4, "HEY, CHAMP!", msp, 40, -110, 38)
    say(st, s, s - u + 2.6, s - u + 4.9, "THEY SAY I'M WASTING MY TIME.", ksp, 40, -120, 38)
    say(st, s, s - u + 5.0, s - u + 6.9, "KEEP JUMPING, ZAK.", msp, 40, -110, 44)
    say(st, s, s - u + 8.4, s - u + 10.4, "I'LL BUY A NEW ONE TOMORROW.", msp, 60, -110, 38)
    return cam


def mom_fig(st, cam, p, hd, expr):
    sp, q = figure3(st, cam, p, hd, MOM, None, expr)
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    back = h - np.array([math.cos(hd), 0, math.sin(hd)]) * 26 + np.array([0, 10, 0])
    if cam.depth(back) > cam.depth(h):      # the bun sits behind the head
        b = cam.pt(back)
        ell(d, b[0], b[1], 17 * S * z, 17 * S * z, HAIR + (255,))
    cap(st, cam, q, HAIR)
    return sp, q


def sepia(im, a=1.0):
    x = np.asarray(im.convert("RGB"), np.float32)
    y = np.clip(x @ SEPIA.T, 0, 255) * 0.9 + 12
    out = x * (1 - a) + y * a
    return Image.fromarray(out.astype(np.uint8)).convert("RGBA")


def inhaler(d, cam, x, y, z, glow=False):
    a = cam.pt((x, y, z))
    zz = cam.scale_at((x, y, z))
    rrect(d, (a[0] - 12 * zz, a[1] - 46 * zz, a[0] + 12 * zz, a[1]), 5 * zz, (70, 130, 230, 255), outline=(20, 30, 60, 255), w=2)
    rrect(d, (a[0] - 12 * zz, a[1] - 10 * zz, a[0] + 30 * zz, a[1] + 6 * zz), 4 * zz, (235, 235, 240, 255), outline=(20, 30, 60, 255), w=2)


def rr(d, box_, r, fill, outline=None, w=1):
    """rounded rect on the final 1x frame (compare.rrect draws at 2x)"""
    d.rounded_rectangle(box_, int(r), fill=fill, outline=outline, width=int(w))


def card_bg(im, a=0.75):
    g = im.filter(ImageFilter.GaussianBlur(14))
    ImageDraw.Draw(g).rectangle((0, 0, W, H), fill=(0, 0, 0, int(160 * a)))
    return Image.blend(im, g, a)


def chapter(im, s, t0, txt):
    if not (t0 <= s < t0 + 2.6):
        return
    a = smooth(prog(s, t0, t0 + 0.3)) * (1 - smooth(prog(s, t0 + 2.2, t0 + 2.6)))
    faded(im, a, lambda d: PW.spaced(d, 110 + font(SEMI, 30).getlength(txt) / 2 + 4 * len(txt), 100, txt, font(SEMI, 30), GOLD + (255,), 8))


def stamp(im, s, t0, txt, col=RED, x=W / 2, y=H / 2, size=150, rot=-8):
    if s < t0:
        return
    k = hq.pop(s, t0, 0.25)
    f = font(BOLD, max(6, int(size * k)))
    tw = f.getlength(txt)
    g = Image.new("RGBA", (int(tw + 120), int(size * 1.7)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.rounded_rectangle((10, 10, g.size[0] - 10, g.size[1] - 10), 24, outline=col + (255,), width=max(2, int(12 * k)))
    gd.text((60, (g.size[1] - size * k * 1.2) / 2), txt, font=f, fill=col + (255,))
    g = g.rotate(rot, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(g, (int(x - g.size[0] / 2), int(y - g.size[1] / 2)))



# ---------------------------------------------------------------- STORM: she can't breathe
WAKE_DUR = 6.6
WAKE_STRIKES = (0.9, 4.2)


def wake_scene(st, s, u):
    I = strike_level(u, WAKE_STRIKES)
    k = smooth(prog(u, 3.4, 6.6))
    cam = PCam((lerp(120, 40, k), 165, 40), -0.06 + 0.04 * math.sin(u * 0.6), 0.06, lerp(1100, 860, k), 1500, W, H, 0.55)
    lamp = 1.0 if u < 0.25 else (0.0 if u > 0.6 or int(u * 22) % 2 else 1.0)       # the power goes out
    room(st, cam, s, True, I, lamp=lamp, bolt_seed=int(u > 3))
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    msp, _ = mom_fig(st, cam, mom_seated(u, 2.0), -math.pi / 2, "shocked" if u < 1.3 else "cry")
    if u > 3.0:              # he runs in, stops dead
        xx = min(-150.0, -150 - (3.9 - u) * RV)
        if xx < -150:
            p, hd = run3(xx, xx, 30, 0.0), 0.0
        else:
            p = blendp(run3(-150, -150, 30, 0.0), loop3(IDLE, 0.3, 2.5, u - 3.9, -150, 30, -0.35), smooth(prog(u, 3.9, 4.2)))
            hd = -0.35
        ksp, q = figure3(st, cam, p, hd, KID, None, "shocked")
        cap(st, cam, q, CAP_COL)
        say(st, s, s - u + 4.2, s - u + 6.4, "MOM!", ksp, 40, -120, 54)
    say(st, s, s - u + 2.2, s - u + 4.0, "I... CAN'T... BREATHE...", msp, 50, -110, 38)
    flash_tint(st, I, a=0.18)
    rain(st, s, 50, 30)
    return msp


def inhaler_card(im, s, u, new=False):
    im = card_bg(im)
    d = ImageDraw.Draw(im)
    cx, cy = W / 2 - 300, H / 2 + 60
    rr(d, (cx - 80, cy - 300, cx + 80, cy + 40), 30, (70, 130, 230, 255), outline=(255, 255, 255, 255), w=6)
    rr(d, (cx - 80, cy - 40, cx + 190, cy + 80), 26, (235, 235, 240, 255), outline=(255, 255, 255, 255), w=6)
    if new:
        rr(d, (cx - 70, cy - 380, cx + 70, cy - 320), 14, (60, 200, 110, 255))
        PW.spaced(d, cx, cy - 372, "NEW", font(BOLD, 40), (255, 255, 255, 255), 6)
        for j, t in enumerate((0.25, 0.95)):
            word_pop(im, u, t, t + 0.7, "PSSHT!", cx + 360, cy - 120 - 60 * j, 110, (235, 245, 255), -6 + 12 * j)
            if t <= u < t + 0.7:                 # the puff
                g = Image.new("RGBA", im.size, (0, 0, 0, 0))
                a = (u - t) / 0.7
                ImageDraw.Draw(g).ellipse((cx + 190 + 120 * a, cy - 60 - 90 * a, cx + 330 + 260 * a, cy + 60 + 90 * a), fill=(235, 240, 255, int(160 * (1 - a))))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(30)))
        return im
    n = 2 - int(u > 0.8) - int(u > 1.5)
    PW.spaced(d, W / 2 + 280, cy - 260, "PUFFS LEFT", font(SEMI, 40), (230, 230, 235, 255), 10)
    pp = 1 + 0.35 * max([max(0.0, 1 - abs(u - t) / 0.2) for t in (0.8, 1.5)])
    PW.spaced(d, W / 2 + 280, cy - 200, str(n), font(BOLD, int(220 * pp)), (RED if n == 0 else (255, 255, 255)) + (255,), 6)
    for t in (0.8, 1.5):
        word_pop(im, u, t - 0.05, t + 0.35, "CLICK", cx + 300, cy - 30, 54, (200, 200, 210), 8)
    if u > 2.1:
        stamp(im, u, 2.1, "EMPTY", RED, W / 2 + 280, cy + 170, 110)
    return im


# the view from his window: the flooded, jammed street far below - and the roofs, all the way to the pharmacy
WINDOW_DUR = 5.0
W_STREET = -1100.0
BLOCKS = []
_rng = np.random.default_rng(12)
for _j in range(8):                       # two rows of blocks along the street (x in [-170, 170])
    for _side in (-1, 1):
        x0, x1 = (-820, -230) if _side < 0 else (230, 820)
        z0 = 300 + _j * 760
        BLOCKS.append((x0, x1, z0, z0 + 600, float(_rng.uniform(-620, -330))))
PH_AT = (520, -360, 300 + 6 * 760 + 300)          # the pharmacy roof (right row, far)
BLOCKS = [b for b in BLOCKS if not (b[0] > 0 and abs(b[2] + 300 - PH_AT[2]) < 10)] + [(230, 820, PH_AT[2] - 300, PH_AT[2] + 300, PH_AT[1])]
HOPS = [(520, -380, 600)] + [(520, BLOCKS[2 * j + 1][4] if j < 6 else PH_AT[1], 600 + j * 760) for j in range(1, 7)]


def window_scene(st, s, u):
    I = strike_level(u, (0.7,))
    cam = PCam((200, -760, 3000), 0.07 - 0.01 * u, 0.2, 3000 - 90 * u, 1500, W, H, 0.42)
    top = tuple(int(lerp(a, b, I * 0.8)) for a, b in zip((6, 8, 18), (120, 130, 190)))
    sky(st, top, (26, 28, 48), stars=False)
    if I > 0.25:
        st.alpha_composite(bolt_layer(st.size, 1300, 30, 1180, 330, 77, I, 1.1))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 9000, 43, (24, 26, 44), 0.5, x0=-6000, x1=6000)
    # the flooded street: dark water, stuck cars (white heads, red tails), sirens that go nowhere
    poly3(d, cam, [(-900, W_STREET, 200), (900, W_STREET, 200), (900, W_STREET, 7000), (-900, W_STREET, 7000)], (24, 34, 62, 255))
    g = Image.new("RGBA", (W * K // 4, H * K // 4), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    q = K / 4
    for i in range(70):
        z = 300 + i * 95
        for xl, col in ((-80, (255, 230, 180)), (80, (255, 60, 50))):
            for dx in (-18, 18):
                a = cam.pt((xl + dx, W_STREET + 12, z))
                r = 9 * cam.scale_at((xl, W_STREET, z)) + 1
                gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), col + (230,))
                b_ = cam.pt((xl + dx, W_STREET, z - 30))          # reflections in the water
                gd.line(((b_[0]) * q, (b_[1]) * q, b_[0] * q, (b_[1] + 14 * cam.scale_at((xl, W_STREET, z))) * q), fill=col + (90,), width=2)
    for j, z in enumerate((1400, 2900, 4300)):
        on = int(s * 6 + j) % 2
        a = cam.pt((0, W_STREET + 40, z))
        r = 70 * cam.scale_at((0, W_STREET, z)) + 6
        gd.ellipse(((a[0] - r) * q, (a[1] - r) * q, (a[0] + r) * q, (a[1] + r) * q), ((255, 40, 40) if on else (40, 90, 255)) + (210,))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(2 * q)).resize(st.size, Image.BILINEAR))
    d = ImageDraw.Draw(st)
    for b in sorted(BLOCKS, key=lambda b: -cam.depth(((b[0] + b[1]) / 2, b[4], (b[2] + b[3]) / 2))):
        x0, x1, z0, z1, top_ = b
        poly3(d, cam, [(x0, W_STREET, z0), (x1, W_STREET, z0), (x1, top_, z0), (x0, top_, z0)], (40, 40, 56, 255))
        sx = x1 if x1 < 0 else x0                      # the face toward the street
        poly3(d, cam, [(sx, W_STREET, z0), (sx, W_STREET, z1), (sx, top_, z1), (sx, top_, z0)], (52, 52, 70, 255))
        rng = np.random.default_rng(int(z0 + x0) % 991)
        for wy in np.arange(top_ - 110, W_STREET + 80, -130):
            for wz in np.arange(z0 + 40, z1 - 60, 110):
                if rng.uniform() < 0.4:
                    poly3(d, cam, [(sx, wy, wz), (sx, wy, wz + 60), (sx, wy + 70, wz + 60), (sx, wy + 70, wz)], (255, 210, 140, 255))
        poly3(d, cam, [(x0, top_, z0), (x1, top_, z0), (x1, top_, z1), (x0, top_, z1)], (64, 64, 82, 255))
    # the green cross on the pharmacy roof
    c = cam.pt((PH_AT[0], PH_AT[1] + 110, PH_AT[2]))
    z = cam.scale_at((PH_AT[0], PH_AT[1] + 110, PH_AT[2]))
    on = 0.8 + 0.2 * math.sin(s * 8)
    gl = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gld = ImageDraw.Draw(gl)
    for w_, al in ((3.0, 90), (1.0, 255)):
        a_, b_ = 90 * z * w_ * K, 30 * z * w_ * K
        gld.rectangle((c[0] * K - b_, c[1] * K - a_, c[0] * K + b_, c[1] * K + a_), fill=(60, 255, 140, int(al * on)))
        gld.rectangle((c[0] * K - a_, c[1] * K - b_, c[0] * K + a_, c[1] * K + b_), fill=(60, 255, 140, int(al * on)))
    st.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3 * K)))
    # his way: hop by hop over the roofs
    kk = smooth(prog(u, 1.4, 3.8))
    pts = []
    for (x0, y0, z0), (x1, y1, z1) in zip(HOPS, HOPS[1:]):
        for f in np.linspace(0, 1, 16, endpoint=False):
            pts.append((lerp(x0, x1, f), lerp(y0, y1, f) + 40 + 240 * 4 * f * (1 - f), lerp(z0, z1, f)))
    n = int(len(pts) * kk)
    d = ImageDraw.Draw(st)
    for j in range(n):
        a = cam.pt(pts[j])
        r = 7 * min(1.6, cam.scale_at(pts[j]) * 2.2) + 2
        ell(d, a[0], a[1], r, r, GOLD + (255,))
    if n > 1:
        a = cam.pt(pts[n - 1])
        ell(d, a[0], a[1], 16, 16, (255, 250, 220, 255))
    flash_tint(st, I, a=0.15)
    rain(st, s, 160, 70)
    return cam


def window_overlay(im, s, u, cam):
    a = smooth(prog(u, 0.2, 0.6)) * (1 - smooth(prog(u, 3.0, 3.4)))
    ps = cam.pt((0, W_STREET + 260, 1500))
    faded(im, a, lambda d: (PW.spaced(d, ps[0], ps[1], "45 MIN", font(BOLD, 64), RED + (255,), 4),
                            PW.spaced(d, ps[0], ps[1] + 70, "ROADS FLOODED", font(SEMI, 28), (255, 200, 190, 255), 6)))
    pc = cam.pt((PH_AT[0], PH_AT[1] + 110, PH_AT[2]))
    faded(im, smooth(prog(u, 0.9, 1.3)), lambda d: PW.spaced(d, pc[0], pc[1] + 60, "24/7 PHARMACY", font(BOLD, 40), (120, 255, 170, 255), 4))
    faded(im, smooth(prog(u, 3.4, 3.8)), lambda d: PW.spaced(d, W / 2, H - 230, "OVER THE ROOFS: 12 MIN", font(BOLD, 56), GOLD + (255,), 4))
    d = ImageDraw.Draw(im)
    # the window frame he's looking through + drops on the glass
    for box_ in ((0, 0, 70, H), (W - 70, 0, W, H)):
        d.rectangle(box_, fill=(12, 12, 18, 255))
    rng = np.random.default_rng(5)
    for _ in range(70):
        x, y = rng.uniform(80, W - 80), (rng.uniform(0, H) + s * rng.uniform(20, 90)) % H
        r = rng.uniform(2, 6)
        d.ellipse((x - r, y - r * 1.3, x + r, y + r * 1.3), fill=(200, 215, 255, 60))


# the decision: close on his face, mom behind him
DECIDE_DUR = 4.4


def decide_scene(st, s, u):
    I = strike_level(u, (1.1,))
    p = loop3(IDLE, 0.3, 2.5, u, -150, 30, -math.pi / 2)
    head = p["head"] + np.array([0, -40, 0])
    cam = face_cam(head, -math.pi / 2, 520 - 40 * u, side=0.42, pitch=0.03, cy=0.47)
    room(st, cam, s, True, I, lamp=0.0, bolt_seed=9)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    msp, _ = mom_fig(st, cam, mom_seated(u, 2.0), -math.pi / 2, "cry")
    ksp, q = figure3(st, cam, p, -math.pi / 2, KID, None, "sad" if u < 1.9 else "determined")
    cap(st, cam, q, CAP_COL)
    say(st, s, s - u + 0.3, s - u + 1.9, "ZAK... NO...", msp, 40, -100, 36)
    say(st, s, s - u + 2.0, s - u + 4.2, "I CAN MAKE IT.", ksp, -60, -150, 50)
    flash_tint(st, I, a=0.18)
    rain(st, s, 40, 25)


def phone_card(im, s, u):
    im = card_bg(im)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = W / 2 - 230, 120, W / 2 + 230, H - 120
    rr(d, (x0, y0, x1, y1), 50, (14, 16, 22, 255), outline=(200, 200, 210, 255), w=5)
    cx = W / 2
    PW.spaced(d, cx, y0 + 70, "EMERGENCY", font(SEMI, 30), (235, 90, 80, 255), 8)
    if u < 1.3:
        dots = "." * (1 + int(u * 4) % 3)
        PW.spaced(d, cx, y0 + 180, "CALLING" + dots, font(BOLD, 52), (255, 255, 255, 255), 4)
        r = 60 + 30 * ((u * 1.5) % 1)
        d.ellipse((cx - r, y0 + 380 - r, cx + r, y0 + 380 + r), outline=(80, 220, 120, int(255 * (1 - (u * 1.5) % 1))), width=5)
        d.ellipse((cx - 55, y0 + 325, cx + 55, y0 + 435), fill=(60, 200, 100, 255))
    else:
        k = hq.pop(u, 1.3, 0.25)
        PW.spaced(d, cx, y0 + 160, "AMBULANCE", font(SEMI, 34), (220, 220, 230, 255), 8)
        PW.spaced(d, cx, y0 + 210, "45 MIN", font(BOLD, int(130 * k) + 4), RED + (255,), 4)
        if u > 2.0:
            k2 = hq.pop(u, 2.0, 0.25)
            rr(d, (x0 + 40, y0 + 420, x1 - 40, y0 + 520), 20, (60, 20, 20, 255))
            PW.spaced(d, cx, y0 + 442, "ALL ROADS FLOODED", font(BOLD, int(38 * k2) + 2), (255, 200, 190, 255), 3)
    return im


# ---------------------------------------------------------------- the climb: a ladder up the alley wall
# 14_33 is a leaning ladder: in the hip frame the hands and planted feet lie on the plane z = A_OFF + SLOPE * y.
# So our ladder leans at the same slope, the hip slides along it, rungs sit at the foot steps (RUNG apart, 2 per loop),
# and planted hands/feet are pinned to the rungs with a two-bone IK (small corrections only).
L_A, L_B = 2.1, 5.2
SLOPE, A_OFF = 0.465, 53.3
LZ0 = -60.0                       # ladder plane: z = LZ0 + SLOPE * y
RUNG = 38.5
LAD_W = 30.0                      # rails at x = +-LAD_W
LAD_TOP = 560.0                   # where it rests on the roof edge


def _raw_climb(tt):
    L = L_B - L_A
    n, tau = int(tt // L), tt % L
    rise = P3(LADDER, L_B, 0, 0, math.pi / 2)["hip"][1] - P3(LADDER, L_A, 0, 0, math.pi / 2)["hip"][1]
    p = P3(LADDER, L_A + tau, 0, 0, math.pi / 2)
    if tau < 0.2 and n > 0:
        p = blend3(shift3(P3(LADDER, L_B - 0.2 + tau, 0, 0, math.pi / 2), 0, -rise, 0), p, smooth(tau / 0.2))
    p = shift3(p, 0, n * rise, 0)
    hz = LZ0 - A_OFF + SLOPE * p["hip"][1]
    return shift3(p, 0, 0, hz)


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


def climb_pose(u, x, z, rate=1.6):
    tt = u * rate
    p = _raw_climb(tt)
    q = dict(p)
    dt = 0.03
    pa, pb = _raw_climb(max(0.0, tt - dt * rate)), _raw_climb(tt + dt * rate)
    for end, mid, root, off in (("fl", "kl", "hip", 8.0), ("fr", "kr", "hip", 8.0), ("hl", "el", "neck", 0.0), ("hr", "er", "neck", 0.0)):
        vel = np.linalg.norm(pb[end] - pa[end]) / (2 * dt)
        w = smooth(clamp((60.0 - vel) / 30.0))
        y = p[end][1] - off
        ry = round(y / RUNG) * RUNG + off
        lx = float(np.clip(p[end][0], -LAD_W + 6, LAD_W - 6))
        tgt = np.array([lx, ry, LZ0 + SLOPE * (ry - off) - (6 if off else 4)])
        tgt = p[end] + (tgt - p[end]) * w
        q[mid], q[end] = ik2(p[root], p[mid], p[end], tgt)
    return shift3(q, x, 0, z)



LADDER_DUR = 3.0


def ladder_scene(st, s, u):
    p = climb_pose(u + 0.35, 0, 0, rate=2.8)
    hy = p["hip"][1]
    cam = PCam((0, hy + 70, LZ0 + SLOPE * hy), -1.22 + 0.06 * u, -0.04, 720, 1500, W, H, 0.5)
    I = strike_level(u, (1.6,))
    top = tuple(int(lerp(a, b, I * 0.8)) for a, b in zip((6, 8, 18), (120, 130, 190)))
    sky(st, top, (20, 22, 40), stars=False)
    if I > 0.25:
        st.alpha_composite(bolt_layer(st.size, 700, 30, 560, 380, 31, I, 0.7))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 2600, 7, (24, 26, 44), 0.4, x0=-3000, x1=3000)
    WZ = LZ0 + SLOPE * LAD_TOP + 18
    poly3(d, cam, [(-1500, 0, -900), (1500, 0, -900), (1500, 0, WZ), (-1500, 0, WZ)], (36, 36, 46, 255))
    poly3(d, cam, [(-1500, 0, WZ), (1500, 0, WZ), (1500, LAD_TOP, WZ), (-1500, LAD_TOP, WZ)], (52, 50, 66, 255))
    poly3(d, cam, [(-1500, LAD_TOP, WZ), (1500, LAD_TOP, WZ), (1500, LAD_TOP + 30, WZ - 30), (-1500, LAD_TOP + 30, WZ - 30)], (80, 80, 96, 255))
    rng = np.random.default_rng(5)
    for wy in (90, 330):
        for wx in (-900, -520, 360, 740):
            on = rng.uniform() < 0.5
            poly3(d, cam, [(wx, wy, WZ - 1), (wx + 170, wy, WZ - 1), (wx + 170, wy + 160, WZ - 1), (wx, wy + 160, WZ - 1)],
                  ((255, 210, 140) if on else (30, 32, 46)) + (255,))
    rails = [(np.array([xx, 0.0, LZ0]), np.array([xx, LAD_TOP + 40, LZ0 + SLOPE * (LAD_TOP + 40)])) for xx in (-LAD_W, LAD_W)]
    for y in np.arange(RUNG, LAD_TOP, RUNG):
        seg3(d, cam, np.array([-LAD_W, y, LZ0 + SLOPE * y]), np.array([LAD_W, y, LZ0 + SLOPE * y]), (150, 150, 160, 255), 6)
    for a_, b_ in rails:
        seg3(d, cam, a_, b_, (175, 175, 185, 255), 8)
    sp, q = figure3(st, cam, p, math.pi / 2, KID, None, "determined", shadow=False)
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


def roofs(st, cam, s, R, seed=1, props=True):
    d = ImageDraw.Draw(st)
    order = sorted(R, key=lambda r: -abs((r[0] + r[1]) / 2 - cam.C[0]))
    for j, (x0, x1, top) in enumerate(order):
        tower(d, cam, x0, x1, -320, 380, top, (44 + 4 * (j % 3), 44, 60), seed + j)
        poly3(d, cam, [(x0, top, -320), (x1, top, -320), (x1, top, 380), (x0, top, 380)], (56, 56, 72, 255))
        seg3(d, cam, np.array([x0, top + 0.5, -320]), np.array([x0, top + 0.5, 380]), (150, 150, 170, 255), 4)
        seg3(d, cam, np.array([x1, top + 0.5, -320]), np.array([x1, top + 0.5, 380]), (150, 150, 170, 255), 4)
        if props and x1 - x0 > 700:
            roof_props(st, d, cam, x0 + 80, x1 - 80, top, seed + 7 * j, s)


def got_it_card(im, s, u):
    im = card_bg(im, 0.6)
    d = ImageDraw.Draw(im)
    k = hq.pop(u, 0.0, 0.3)
    cx, cy = W / 2, H / 2 - 30
    rr(d, (cx - 330 * k, cy - 200 * k, cx + 330 * k, cy + 200 * k), 30, (245, 245, 240, 255))
    if k > 0.6:
        PW.spaced(d, cx, cy - 150, "24/7 PHARMACY", font(SEMI, 30), (40, 120, 80, 255), 8)
        PW.spaced(d, cx, cy - 90, "1x INHALER", font(BOLD, 74), (20, 20, 26, 255), 3)
    if u > 0.7:
        stamp(im, u, 0.7, "GOT IT", (40, 170, 90), cx, cy + 90, 80, -6)
    return im



# ---------------------------------------------------------------- THE RUN
def plan_roofs(plan, x_from=-2600.0, x_to=None, y0=0.0):
    """roofs between the leaps of a plan: [(x0, x1, top)]"""
    out = []
    x, y = x_from, y0
    for (t, lx, ly, g, dy, toe, heel) in plan.leaps:
        out.append((x, toe, ly))
        x, y = heel, ly + dy
    out.append((x, x_to if x_to is not None else x + 3200, y))
    return out


def obstacle_roof(d, cam, x, y, kind):
    """roof obstacles, thin along the run"""
    if kind == "ac":
        box(d, cam, x - 28, x + 28, y, y + 86, -90, 90, (120, 124, 136))
        for k in range(4):
            seg3(d, cam, np.array([x - 29, y + 16 + 18 * k, -90]), np.array([x - 29, y + 16 + 18 * k, 90]), (80, 84, 96, 255), 3)
    else:   # a vent pipe run
        PK.capsule(d, cam.pt((x, y + 46, -150)), cam.pt((x, y + 46, 150)), 30 * cam.scale_at((x, y + 46, 0)), (150, 150, 160), (40, 40, 48))
        for zz in (-120, 120):
            seg3(d, cam, np.array([x, y, zz]), np.array([x, y + 30, zz]), (110, 110, 120, 255), 5)


def run_world(st, cam, u, plan, R, seed, strikes=(), props=True):
    I = night_base(st, cam, u, strikes, seed)
    roofs(st, cam, u, R, seed, props)
    d = ImageDraw.Draw(st)
    for ox, oy, kd in plan.obst:
        obstacle_roof(d, cam, ox, oy, kd)
    for age, lx, ly in plan.landed(u):
        splash(st, cam, lx, ly, age)
    return I


OUT_PLAN = Plan([("run", 0.8), ("hurdle", "ac"), ("run", 0.55), ("hurdle", "vent"), ("run", 0.6),
                 ("leap", 1.5, -30.0, 20.0, 0.55), ("run", 1.3)], -500.0, 0.0)
OUT_R = plan_roofs(OUT_PLAN)
OUT_DUR = OUT_PLAN.T - 0.5
OUT_LEAP = OUT_PLAN.leaps[0]
OUT_STRIKES = (2.4,)


def out_scene(st, s, u):
    p, hx, ex, kind, v = OUT_PLAN.pose(u)
    t1, t2, _ = leap_times(0.55)
    if kind == "leap" and t1 * 0.6 < v < t1 + t2 + 0.25:      # low, wide shot across the gap
        cam = PCam(((OUT_LEAP[5] + OUT_LEAP[6]) / 2, 40, 0), -0.05, -0.1, 1250, 1500, W, H, 0.5)
    else:
        cam = PCam((hx + 160, 150 + p["hip"][1] - 110 + OUT_PLAN.shake(u, 10), 0), -0.32, 0.12, 900, 1500, W, H, 0.5)
    I = run_world(st, cam, u, OUT_PLAN, OUT_R, 11, OUT_STRIKES)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.12)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


# a cut to mom: still fighting for air
MOMCUT_DUR = 1.7


def momcut_scene(st, s, u, weak=False):
    I = strike_level(u, (0.35,))
    p = mom_seated(u, 1.0 if weak else 2.2)
    cam = face_cam(p["head"] + np.array([0, -30, 0]), -math.pi / 2, 430 - 30 * u, side=-0.3, pitch=0.04, cy=0.5)
    room(st, cam, s, True, I, lamp=0.0, bolt_seed=21 + weak)
    d = ImageDraw.Draw(st)
    inhaler(d, cam, 425, 96, 90)
    msp, _ = mom_fig(st, cam, p, -math.pi / 2, "tired" if weak else "cry")
    flash_tint(st, I, a=0.15)
    return msp


# the cat leap: across the gap onto a higher wall, he catches the edge and hangs over the drop
HANG_X0 = 0.0
HANG_PLAN = Plan([("run", 0.45), ("leap", 1.25, 0.0, 30.0, 0.8)], HANG_X0 - RV * 0.45, 0.0)
_ht1, _ht2, _ = leap_times(0.8)
HANG_VC = 0.45 + _ht1 + (1.6 - LJ_TO) / 0.8                  # the moment his hands hit the edge
_pc = HANG_PLAN.pose(HANG_VC)[0]
WALL_X = _pc["hip"][0] + 58
LEDGE_Y = _pc["hip"][1] + 135
HANG_TOE = HANG_PLAN.leaps[0][5]
HANG_DUR = HANG_VC + 2.6


def hang_pose(u):
    lx, ly = WALL_X - 6, LEDGE_Y + 4
    v = u - HANG_VC
    if v < 0:
        p, _, ex, _, _ = HANG_PLAN.pose(u)
        return p, ex
    hp = hang_anchor(P3(HANG, 22.3 + v * 0.9, lx, 0, 0.0), lx, ly) if v < 1.5 else \
        hang_anchor(P3(HANG, lerp(4.6, 5.5, clamp((v - 1.5) / 1.0)), lx, 0, 0.0), lx, ly)
    if v < 0.15:
        hp = blendp(HANG_PLAN.pose(u)[0], hp, smooth(v / 0.15))
    return hp, ("shocked" if v < 1.5 else "determined")


def hang_scene(st, s, u):
    p, ex = hang_pose(u)
    sh = 14 * math.exp(-(u - HANG_VC) / 0.1) * math.sin((u - HANG_VC) * 70) if u > HANG_VC else 0
    cam = PCam((WALL_X - 170, LEDGE_Y - 150 + sh, 0), -0.16, 0.08, 1200 - 60 * min(u, 3), 1500, W, H, 0.5)
    I = night_base(st, cam, u, (HANG_VC + 0.9,), 61)
    roofs(st, cam, u, [(-2600, HANG_TOE, 0.0), (WALL_X, WALL_X + 2600, LEDGE_Y)], 61)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex, shadow=False)
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


def hang_anchor(p, hx, hy):
    hand = p["hl"] if p["hl"][1] > p["hr"][1] else p["hr"]
    return shift3(p, hx - hand[0], hy - hand[1], 0)


# up on top: off his knees, running; the green cross ahead
TOP_DUR = 2.8


def top_scene(st, s, u):
    x0 = WALL_X + 80
    if u < 1.2:
        p = shift3(to_floor(P3(GETUP, lerp(2.95, 4.6, u / 1.2), x0, 0, 0.0), 1.0), 0, LEDGE_Y, 0)
        hx = x0
    else:
        xx = x0 + RV * (u - 1.2)
        p = blendp(shift3(to_floor(P3(GETUP, 4.6, x0, 0, 0.0), 1.0), 0, LEDGE_Y, 0), shift3(run3(xx, xx, 0, 0.0), 0, LEDGE_Y, 0), smooth(clamp((u - 1.2) / 0.25)))
        hx = xx
    cam = PCam((hx + 160, LEDGE_Y + 170, 0), lerp(-0.45, 0.6, smooth(prog(u, 0.8, 2.8))), 0.1, 900, 1500, W, H, 0.5)
    I = night_base(st, cam, u, (), 71)
    roofs(st, cam, u, [(WALL_X, WALL_X + 3000, LEDGE_Y), (WALL_X + 3400, WALL_X + 5200, LEDGE_Y + 60)], 31)
    c = (WALL_X + 3900, LEDGE_Y + 560, 400)
    if cam.depth(c) > 60:
        a = cam.pt(c)
        z = cam.scale_at(c)
        on = 0.8 + 0.2 * math.sin(s * 8)
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for w_, al in ((3.0, 80), (1.0, 255)):
            a_, b_ = 110 * z * w_ * K, 36 * z * w_ * K
            gd.rectangle((a[0] * K - b_, a[1] * K - a_, a[0] * K + b_, a[1] * K + a_), fill=(60, 255, 140, int(al * on)))
            gd.rectangle((a[0] * K - a_, a[1] * K - b_, a[0] * K + a_, a[1] * K + b_), fill=(60, 255, 140, int(al * on)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    sp, q = figure3(st, cam, p, 0.0, KID, None, "determined")
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


# the 24/7 pharmacy: "HOW DID YOU GET HERE?!" - he points up - "THE ROOFS."
PHARM_DUR = 6.0
PHARMACIST = (240, 240, 236)


def pharm_scene(st, s, u):
    xx = -80 - RV * max(0.0, 1.4 - u)
    if u < 1.4:
        p, hd = run3(xx, xx, 120, 0.0), 0.0
    elif u < 3.4:
        p = blendp(run3(-80, -80, 120, 0.0), loop3(IDLE, 0.3, 2.5, u - 1.4, -80, 120, 0.0), smooth(prog(u, 1.4, 1.7)))
        hd = 0.0
    else:
        p = blendp(loop3(IDLE, 0.3, 2.5, u - 1.4, -80, 120, 0.0), loop3(POINT, 2.0, 2.85, u - 3.4, -80, 120, 0.0), smooth(prog(u, 3.4, 3.7)))
        hd = 0.0
    cam = PCam((230, 200, 120), -0.14, 0.05, 1000, 1500, W, H, 0.55)
    sky(st, (6, 8, 18), (26, 28, 48), stars=False)
    d = ImageDraw.Draw(st)
    ground3(d, cam, (30, 32, 42))
    poly3(d, cam, [(-3000, 0, 260), (3000, 0, 260), (3000, 1400, 260), (-3000, 1400, 260)], (44, 44, 58, 255))
    poly3(d, cam, [(140, 0, 258), (900, 0, 258), (900, 330, 258), (140, 330, 258)], (150, 200, 180, 255))
    for xq in (140, 420, 900):
        seg3(d, cam, np.array([xq, 0, 256]), np.array([xq, 330, 256]), (60, 70, 70, 255), 8)
    seg3(d, cam, np.array([140, 330, 256]), np.array([900, 330, 256]), (60, 70, 70, 255), 8)
    BZ.label_board(d, cam, 520, 372, 255, "24/7 PHARMACY", (20, 60, 40), (120, 255, 170), 62, 40)
    c = cam.pt((980, 370, 255))
    z = cam.scale_at((980, 370, 255))
    for w_, h_ in ((22, 66), (66, 22)):
        rrect(d, (c[0] - w_ * z, c[1] - h_ * z, c[0] + w_ * z, c[1] + h_ * z), 3, (60, 255, 140, 255))
    pool(st, cam, 400, 140, 600, (180, 255, 210), 0.18)
    rng = np.random.default_rng(2)
    for _ in range(40):
        x_, z_ = rng.uniform(-1500, 1500), rng.uniform(-500, 240)
        a = cam.pt((x_, 0, z_))
        L = rng.uniform(20, 50) * cam.scale_at((x_, 0, z_))
        line(d, [(a[0] - L, a[1]), (a[0] + L, a[1])], (120, 200, 170, 90), 2)
    # the pharmacist at the door
    pp = loop3(IDLE, 0.3, 2.5, u + 1.0, 200, 140, math.pi)
    psp, q2 = figure3(st, cam, pp, math.pi, PHARMACIST, None, "neutral" if u < 1.5 else ("shocked" if u < 5.3 else "happy"))
    cap(st, cam, q2, (175, 175, 185))
    ksp, q = figure3(st, cam, p, hd, KID, None, "tired" if u < 3.4 else "determined")
    cap(st, cam, q, CAP_COL)
    say(st, s, s - u + 1.7, s - u + 3.5, "HOW DID YOU GET HERE?!", psp, 30, -120, 40)
    say(st, s, s - u + 3.7, s - u + 5.8, "THE ROOFS.", ksp, -40, -150, 48)
    finish_night(st, s, 0.0)


# the way back: he slips on the wet roof - the voices - mom's voice - he gets up
SLIP_PLAN = Plan([("run", 1.0), ("trip",), ("down", 3.4), ("getup",), ("run", 1.6)], -RV * 1.0, 0.0)
SLIP_DUR = SLIP_PLAN.T - 0.3
ECHO = [("WASTE OF TIME.", -360, -230), ("GET DOWN!", 300, -300), ("STOP JUMPING!", -150, -400), ("YOU'LL NEVER MAKE IT.", 330, -140)]
MEM0, MEM1 = 4.25, 4.85          # the memory insert (mom: KEEP JUMPING, ZAK.)


def slip_scene(st, s, u):
    p, hx, ex, kind, v = SLIP_PLAN.pose(u)
    if kind in ("down", "getup") and u > MEM1:
        ex = "determined"
    head = p["head"]
    ft = (hx + 160, 150 + SLIP_PLAN.shake(u, 14), 0)
    ct = (head[0] - 10, head[1] + 20, head[2])
    k = smooth(prog(u, 1.75, 2.3)) * (1 - smooth(prog(u, 5.4, 6.6)))
    cam = PCam(tuple(lerp(a_, b_, k) for a_, b_ in zip(ft, ct)), lerp(-0.3, -1.3, k), lerp(0.1, 0.12, k), lerp(900, 440, k), 1500, W, H, 0.5)
    I = night_base(st, cam, u, (1.6,), 51)
    roofs(st, cam, u, [(-3000, 3000, 0.0)], 51)
    pool(st, cam, hx, 0, 300, (190, 200, 255), 0.12)
    c = [cam.pt((60 + 150 * math.cos(a_), 0.6, 60 * math.sin(a_))) for a_ in np.linspace(0, 2 * math.pi, 24)]
    poly(ImageDraw.Draw(st), c, (90, 110, 160, 160))
    for age, lx, ly in SLIP_PLAN.landed(u):
        splash(st, cam, lx, ly, age)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (120, 130, 170), 0.12)
    rain(st, s, 420, 130)
    flash_tint(st, I)


# the last stretch: one hurdle, one leap, his own roof door
HOME_PLAN = Plan([("run", 0.6), ("hurdle", "vent"), ("run", 0.5), ("leap", 1.4, 0.0, 20.0, 1.0), ("run", 1.8)], -400.0, 0.0)
HOME_R = plan_roofs(HOME_PLAN)
STRETCH_DUR = HOME_PLAN.T - 0.2


def stretch_scene(st, s, u):
    p, hx, ex, kind, v = HOME_PLAN.pose(u)
    cam = PCam((hx + 180, 160 + HOME_PLAN.shake(u, 10), 0), -0.25, 0.1, 950, 1500, W, H, 0.5)
    I = run_world(st, cam, u, HOME_PLAN, HOME_R, 71, (0.5,))
    d = ImageDraw.Draw(st)
    dx = HOME_PLAN.x_end - 120
    box(d, cam, dx, dx + 260, 0, 300, 80, 300, (70, 70, 86))
    poly3(d, cam, [(dx + 60, 0, 79), (dx + 200, 0, 79), (dx + 200, 230, 79), (dx + 60, 230, 79)], (255, 214, 150, 255))
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    finish_night(st, s, I)


# home: he bursts in - the new inhaler - he kneels by her (two-person capture) - "I KEPT JUMPING, MOM."
ARRIVE_DUR = 10.2
PAIR_T0 = 2.9
_ca, _cb = TA.clip(SIT_A), TA.clip(KNEEL_B)
_A0 = _ca.J["hip"][int(_ca.frame(0.5))]
_B1 = _cb.J["hip"][int(_cb.frame(2.0))]
_ax = np.array([_B1[0] - _A0[0], _B1[2] - _A0[2]])
PAIR_AX = _ax / np.linalg.norm(_ax)
PAIR_REF = np.array([_A0[0], min(_cb.ground, _ca.J["fl"][:, 1].min(), _ca.J["fr"][:, 1].min()), _A0[2]])
PAIR_AT = (215.0, 110.0)
PAIR_GAP = 38.0           # pushed apart a little so the two figures read separately


def pair_poses(t):
    a = pose_pair(SIT_A, t, PAIR_AT, math.pi, PAIR_REF, PAIR_AX)
    b = shift3(pose_pair(KNEEL_B, t, PAIR_AT, math.pi, PAIR_REF, PAIR_AX), -PAIR_GAP, 0, 0)
    return a, b


SEAT_H = max(30.0, pair_poses(1.0)[0]["hip"][1] - 20)


def arrive_scene(st, s, u):
    if u < PAIR_T0:
        I = strike_level(u, (0.35,))
        cam = PCam((60, 170, 0), -0.1, 0.08, 1000, 1500, W, H, 0.55)
        room(st, cam, s, True, I, lamp=0.0)
        mom_fig(st, cam, mom_seated(u, 1.0), -math.pi / 2, "tired")
        xx = min(-160.0, -160 - (1.3 - u) * RV)
        p = run3(xx, xx, 40, 0.0) if xx < -160 else blendp(run3(-160, -160, 40, 0.0), loop3(IDLE, 0.3, 2.5, u - 1.3, -160, 40, -0.4), smooth(prog(u, 1.3, 1.6)))
        sp, q = figure3(st, cam, p, 0.0 if xx < -160 else -0.4, KID, None, "determined")
        cap(st, cam, q, CAP_COL)
        flash_tint(st, I, a=0.15)
        return
    t = 0.3 + (u - PAIR_T0)
    a, b = pair_poses(t)
    mid = (a["hip"] + b["hip"]) / 2
    cam = PCam((mid[0], 140, mid[2]), 0.38, 0.06, 720 - 25 * (u - PAIR_T0), 1500, W, H, 0.55)
    room(st, cam, s, True, 0.0, lamp=0.0, seat=SEAT_H, arms=False)
    pool(st, cam, mid[0], mid[2], 380, (255, 220, 180), 0.12 * smooth(prog(u, PAIR_T0, PAIR_T0 + 2)))
    mex = "closed" if u < 4.4 else ("cry" if u < 6.6 else "happy")
    kex = "cry" if u < 6.6 else "happy"
    msp, mq = mom_fig(st, cam, a, math.pi, mex)
    breath(st, cam, mq["head"], math.pi, u - 3.0)
    breath(st, cam, mq["head"], math.pi, u - 3.9)
    ksp, kq = figure3(st, cam, b, 0.0, KID, None, kex)
    cap(st, cam, kq, CAP_COL)
    say(st, s, s - u + 4.5, s - u + 6.5, "YOU MADE IT...", msp, 30, -100, 42)
    say(st, s, s - u + 6.8, s - u + 9.2, "I KEPT JUMPING, MOM.", ksp, -250, -20, 46)


# dawn: the neighbours at their windows; the last leap, into the sun
DAWN_DUR = 10.6
DAWN_PLAN = Plan([("stand", 7.4), ("run", 0.7), ("leap", 1.5, 0.0, 30.0, 0.45), ("run", 0.35), ("stand", 2.0)], -650.0, 0.0)
DAWN_R = plan_roofs(DAWN_PLAN)
NB_WIN = [(-820, 140, JOY), (-430, 140, WAVE), (-40, 140, JOY), (-620, 430, WAVE), (-230, 430, JOY)]


def dawn_scene(st, s, u):
    sky(st, (90, 110, 180), (255, 180, 120), stars=False)
    p, hx, ex, kind, v = DAWN_PLAN.pose(u)
    if kind == "stand":
        ex = "happy" if u < 7 else "laugh"
    k = smooth(prog(u, 0.0, 4.5))
    cam = PCam((lerp(-260, -40, k), lerp(300, 210, k), 0), lerp(0.3, -0.15, k), lerp(0.05, -0.03, k), lerp(1400, 1100, k), 1500, W, H, 0.5)
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    cx, cy = 1450, 470
    for r_, al in ((300, 50), (170, 110), (95, 255)):
        gd.ellipse(((cx - r_) * K, (cy - r_) * K, (cx + r_) * K, (cy + r_) * K), fill=(255, 236, 190, al))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(20)))
    d = ImageDraw.Draw(st)
    skyline(d, cam, 3000, 41, (120, 90, 110), 0.0, x0=-4000, x1=4000)
    poly3(d, cam, [(-1300, -1200, 900), (150, -1200, 900), (150, 900, 900), (-1300, 900, 900)], (150, 120, 120, 255))
    for j, (wx, wy, clipn) in enumerate(NB_WIN):
        poly3(d, cam, [(wx - 110, wy, 898), (wx + 110, wy, 898), (wx + 110, wy + 210, 898), (wx - 110, wy + 210, 898)], (60, 50, 60, 255))
        cheer = u > 0.6 + 0.25 * j
        if cheer:
            npos = loop3(clipn, 0.9, 2.5, u + j, wx, 860, -math.pi / 2) if clipn == JOY else loop3(clipn, 1.0, 3.0, u + j, wx, 860, -math.pi / 2)
        else:
            npos = loop3(IDLE, 0.3, 2.5, u + j, wx, 860, -math.pi / 2)
        npos = shift3(npos, 0, wy - 120, 0)
        nsp, _ = figure3(st, cam, npos, -math.pi / 2, NEIGH, None, "laugh" if cheer else "shocked", shadow=False)
        d = ImageDraw.Draw(st)
        poly3(d, cam, [(wx - 140, wy - 400, 856), (wx + 140, wy - 400, 856), (wx + 140, wy + 4, 856), (wx - 140, wy + 4, 856)], (150, 120, 120, 255))
        seg3(d, cam, np.array([wx - 120, wy + 4, 855]), np.array([wx + 120, wy + 4, 855]), (230, 220, 220, 255), 6)
        if j == 2:
            say(st, s, s - u + 1.0, s - u + 2.8, "HE DID IT!", nsp, 30, -110, 40)
        if j == 3:
            say(st, s, s - u + 3.0, s - u + 5.0, "WE WERE WRONG, ZAK.", nsp, 30, -110, 40)
    roofs(st, cam, u, DAWN_R, 81, props=False)
    pool(st, cam, hx, 0, 300, (255, 220, 180), 0.2)
    sp, q = figure3(st, cam, p, 0.0, KID, None, ex)
    cap(st, cam, q, CAP_COL)
    haze(st, (255, 210, 170), 0.12)



# ---------------------------------------------------------------- the timeline
SCENES = [("home", HOME_DUR), ("wake", WAKE_DUR), ("empty", 2.9), ("phone", 3.4), ("window", WINDOW_DUR),
          ("decide", DECIDE_DUR), ("ladder", LADDER_DUR), ("out", OUT_DUR), ("mom1", MOMCUT_DUR), ("hang", HANG_DUR),
          ("top", TOP_DUR), ("pharm", PHARM_DUR), ("gotit", 1.8), ("mom2", MOMCUT_DUR - 0.2), ("replay", T_LAND + 1.3),
          ("slip", SLIP_DUR), ("stretch", STRETCH_DUR), ("arrive", ARRIVE_DUR), ("dawn", DAWN_DUR)]
SC_T = {}
_t = CH1_END
for _n, _d in SCENES:
    SC_T[_n] = (_t, _t + _d)
    _t += _d
VDUR = _t
TIMER = {"ladder": (720, 706), "out": (700, 640), "mom1": (632, 628), "hang": (615, 585), "top": (575, 560),
         "pharm": (540, 505), "gotit": (500, 495), "mom2": (470, 466), "slip": (300, 262), "stretch": (150, 22)}
# strikes in video time (for the thunder)
STRIKES_ABS = [0.55, SC_T["replay"][0] + 0.55] + [SC_T["wake"][0] + t for t in WAKE_STRIKES] + \
    [SC_T["window"][0] + 0.7, SC_T["decide"][0] + 1.1, SC_T["ladder"][0] + 1.6, SC_T["out"][0] + OUT_STRIKES[0],
     SC_T["mom1"][0] + 0.35, SC_T["hang"][0] + HANG_VC + 0.9, SC_T["mom2"][0] + 0.35, SC_T["slip"][0] + 1.6,
     SC_T["stretch"][0] + 0.5, SC_T["arrive"][0] + 0.35]


def scene_at(s):
    for n, (a, b) in SC_T.items():
        if s < b:
            return n, s - a, b - a
    n = SCENES[-1][0]
    return n, s - SC_T[n][0], SC_T[n][1] - SC_T[n][0]


def memory(s, ch1_u=None, home_u=None):
    """a sepia flash of the same move by day (or of mom saying it)"""
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    if ch1_u is not None:
        ch1_scene(st, CH1 + ch1_u)
    else:
        home_scene(st, SC_T["home"][0] + home_u, home_u)
    im = sepia(finish(st, s), 1.0)
    ImageDraw.Draw(im).rectangle((0, 0, W, H), outline=(255, 240, 210, 255), width=16)
    return im


_lt1 = leap_times(1.0)[0]
FLASHES = {"out": [(OUT_PLAN.segs[1][1] + 0.1, CH1_EV[0][0] + 0.1), (OUT_LEAP[0] + leap_times(0.55)[0] + 0.3, CH1_EV[1][0] + _lt1 + 0.2)],
           "stretch": [(HOME_PLAN.leaps[0][0] + _lt1 + 0.15, CH1_EV[4][0] + _lt1 + 0.2)]}
_FRZ = {}


def frame_story(s):
    if s < T_REW0:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        hook_scene(st, s)
        im = finish(st, s)
        timer(im, 6 * 60 + 12 - (min(s, T_FREEZE)) * 1.0)
        if s >= T_FREEZE:
            caption(im, s, T_FREEZE + 0.1, T_REW0 + 0.3, "EVERYONE TOLD HIM", "TO STOP JUMPING.", y=150)
        letterbox(im)
        return im
    if s < T_REW1:
        if "f" not in _FRZ:
            _FRZ["f"] = frame_story(T_REW0 - 0.01)
        im = vhs(_FRZ["f"], smooth(prog(s, T_REW0, T_REW0 + 0.2)), s)
        letterbox(im)
        return im
    if s < CH1_END:
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        n, pop = ch1_scene(st, s)
        im = finish(st, s)
        if s < T_REW1 + 0.3:
            im = vhs(im, 1 - smooth(prog(s, T_REW1, T_REW1 + 0.3)), s)
        caption(im, s, CH1 + 0.1, CH1 + 2.4, "ONE YEAR EARLIER.", None, y=140)
        name_card(im, s, CH1 + 2.6, CH1 + 5.2, "ZAK, 14", "CAN'T STOP JUMPING.")
        d = ImageDraw.Draw(im)
        if n:
            pp = 1 + 0.3 * pop
            d.rounded_rectangle([W - 260, 84, W - 24, 236], 18, fill=(14, 14, 22, 190))
            PW.spaced(d, W - 236, 96, "TOLD TO STOP", font(SEMI, 26), (235, 235, 240, 255), 8)
            PW.spaced(d, W - 236, 126, str(n), font(BOLD, int(86 * pp)), RED + (255,), 4)
        letterbox(im)
        return im
    nm, u, dur = scene_at(s)
    t0 = s - u
    for at, cu in FLASHES.get(nm, []):
        if at <= u < at + 0.32:
            im = memory(s, ch1_u=cu)
            letterbox(im)
            return im
    if nm == "slip" and MEM0 <= u < MEM1:
        im = memory(s, home_u=5.6)
        letterbox(im)
        return im
    st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
    im = None
    extra = {}
    if nm == "home":
        extra["cam"] = home_scene(st, s, u)
    elif nm in ("wake", "empty", "phone"):
        extra["msp"] = wake_scene(st, s, u + {"wake": 0.0, "empty": WAKE_DUR, "phone": WAKE_DUR + 2.9}[nm])
    elif nm == "window":
        extra["cam"] = window_scene(st, s, u)
    elif nm == "decide":
        decide_scene(st, s, u)
    elif nm == "ladder":
        ladder_scene(st, s, u)
    elif nm == "out":
        out_scene(st, s, u)
    elif nm in ("mom1", "mom2"):
        extra["msp"] = momcut_scene(st, s, u, weak=(nm == "mom2"))
    elif nm == "hang":
        hang_scene(st, s, u)
    elif nm == "top":
        top_scene(st, s, u)
    elif nm in ("pharm", "gotit"):
        pharm_scene(st, s, u + (0.0 if nm == "pharm" else PHARM_DUR))
    elif nm == "replay":
        hook_scene(st, u, freeze=False)
    elif nm == "slip":
        slip_scene(st, s, u)
    elif nm == "stretch":
        stretch_scene(st, s, u)
    elif nm == "arrive":
        arrive_scene(st, s, u)
    elif nm == "dawn":
        dawn_scene(st, s, u)
    im = finish(st, s)
    # ---- overlays
    if nm == "home":
        name_card(im, s, t0 + 0.4, t0 + 2.6, "HIS MOM", "SEVERE ASTHMA.")
        if u > 7.4:
            a = extra["cam"].pt((425, 160, 90))
            word_pop(im, s, t0 + 7.6, t0 + HOME_DUR + 0.1, "2 PUFFS LEFT", a[0], a[1] - 40, 46, (255, 230, 120))
        word_pop(im, s, t0 + 7.3, t0 + 8.0, "*cough*", W / 2 - 330, 360, 40, (230, 230, 235), -6)
        word_pop(im, s, t0 + 9.6, t0 + 10.3, "*cough*", W / 2 - 280, 320, 36, (230, 230, 235), 6)
    elif nm == "wake":
        chapter(im, s, t0, "II  ·  THE STORM")
        caption(im, s, t0 + 0.1, t0 + 1.8, "THAT NIGHT.", None, y=140)
        sp = extra["msp"]
        word_pop(im, s, t0 + 1.3, t0 + 2.1, "*GASP*", sp["head"][0] - 150, sp["head"][1] - 60, 54, (255, 235, 235), -8)
        word_pop(im, s, t0 + 5.0, t0 + 5.8, "*GASP*", sp["head"][0] + 150, sp["head"][1] - 80, 48, (255, 235, 235), 8)
    elif nm == "empty":
        im = inhaler_card(im, s, u)
    elif nm == "phone":
        im = phone_card(im, s, u)
    elif nm == "window":
        window_overlay(im, s, u, extra["cam"])
    elif nm == "decide":
        if u > 3.0:
            timer(im, 720, col=GOLD)
            caption(im, s, t0 + 3.0, t0 + DECIDE_DUR + 0.4, "SHE HAS 12 MINUTES.", None, y=800)
    elif nm == "ladder":
        chapter(im, s, t0, "III  ·  THE RUN")
    elif nm in ("mom1", "mom2"):
        sp = extra["msp"]
        word_pop(im, s, t0 + 0.3, t0 + 1.2, "*gasp*", sp["head"][0] + 160, sp["head"][1] - 90, 46, (255, 235, 235), 8)
    elif nm == "gotit":
        im = got_it_card(im, s, u)
    elif nm == "replay":
        timer(im, 6 * 60 + 12 - u)
        caption(im, s, t0 + T_FREEZE - 0.3, t0 + T_FREEZE + 1.5, "THIS TIME,", "HE DIDN'T STOP.", y=150)
    elif nm == "slip":
        d = ImageDraw.Draw(im)
        for j, (txt, dx, dy) in enumerate(ECHO):
            e0 = 2.2 + 0.45 * j
            if e0 <= u < MEM0:
                a = smooth(prog(u, e0, e0 + 0.2)) * (1 - smooth(prog(u, MEM0 - 0.3, MEM0)))
                f = font(BOLD, 54)
                x, y = W / 2 + dx, H / 2 + dy + 40
                d.text((x - f.getlength(txt) / 2 + 3, y + 3), txt, font=f, fill=(0, 0, 0, int(150 * a)))
                d.text((x - f.getlength(txt) / 2, y), txt, font=f, fill=(225, 205, 170, int(230 * a)))
        if 2.0 < u < MEM0:
            pulse = 0.5 + 0.5 * math.sin((u - 2.0) * 2 * math.pi * 1.6)
            overlay(im, RED + (int(130 * pulse),), outline=30)
        if MEM1 <= u < MEM1 + 1.3:
            a = smooth(prog(u, MEM1, MEM1 + 0.2)) * (1 - smooth(prog(u, MEM1 + 1.0, MEM1 + 1.3)))
            warm_glow(im, a)
            text(im, W / 2, 210, "KEEP JUMPING, ZAK.", 76, col=GOLD, a=a)
    elif nm == "arrive":
        if 1.3 <= u < PAIR_T0:
            im = inhaler_card(im, s, u - 1.3, new=True)
    elif nm == "dawn":
        d = ImageDraw.Draw(im)
        if 4.6 < u < 7.4:
            al = smooth(prog(u, 4.6, 5.0)) * (1 - smooth(prog(u, 7.0, 7.4)))

            def cnt(d):
                d.rounded_rectangle([W - 340, 84, W - 24, 300], 18, fill=(14, 14, 22, 190))
                PW.spaced(d, W - 182, 96, "TOLD TO STOP", font(SEMI, 26), (235, 235, 240, 255), 8)
                PW.spaced(d, W - 182, 126, "247", font(BOLD, 64), RED + (255,), 4)
                if u > 5.6:
                    PW.spaced(d, W - 182, 206, "TIMES HE STOPPED", font(SEMI, 26), (235, 235, 240, 255), 6)
                    PW.spaced(d, W - 182, 232, "0", font(BOLD, int(64 * (1 + 0.3 * max(0, 1 - abs(u - 5.8) / 0.2)))), GOLD + (255,), 4)
            faded(im, al, cnt)
        caption(im, s, t0 + 8.4, t0 + DAWN_DUR, "THEY CALLED IT A WASTE OF TIME.", "IT WAS TRAINING.", y=120)
        if u > dur - 0.6:
            overlay(im, (0, 0, 0, int(255 * smooth(prog(u, dur - 0.6, dur)))))
    # ---- the clock
    if nm in TIMER:
        a, b = TIMER[nm]
        v = lerp(a, b, clamp(u / dur))
        timer(im, v, col=RED if (v > 60 or int(s * 4) % 2) else (255, 255, 255))
    if nm == "arrive":
        v = max(9.0, 12 - u * 2.4)
        timer(im, v, col=GOLD if v <= 9 else RED)
    letterbox(im)
    return im


def frame(t):
    return np.asarray(brand.tag(frame_story(t), y=86).convert("RGB"))


# ---------------------------------------------------------------- render + sound
FPS, SR = 30, 44100
NF = int(round(VDUR * FPS))
MUSIC = [("Crossing the Chasm.mp3", 0.0, 0.0, CH1_END + 0.4, 0.5),           # (file, from, at, until, gain)
         ("Touching Moments Four - Melody.mp3", 0.0, CH1_END - 0.2, SC_T["wake"][0] + 1.0, 0.85),
         ("Sad Trio.mp3", 0.0, SC_T["wake"][0] + 0.2, SC_T["decide"][1] + 0.3, 0.6),
         ("Undaunted.mp3", 100.0, SC_T["ladder"][0] - 0.2, SC_T["arrive"][0] + 1.2, 0.62),
         ("Reunited.mp3", 18.0, SC_T["arrive"][0] + 2.6, VDUR, 0.7)]


def render(i):
    return frame(i / FPS).tobytes()


def audio():
    n = int(VDUR * SR) + SR
    out = np.zeros((n, 2))
    for f, fs, at, until, g in MUSIC:
        sig = track(f, fs, until - at + 0.5)
        if f.startswith("Undaunted"):          # the music drops away when he falls, comes back when he gets up
            tt = at + np.arange(len(sig)) / SR
            s0 = SC_T["slip"][0]
            duck = 1 - 0.85 * np.clip((tt - (s0 + 1.8)) / 0.3, 0, 1) * np.clip(((s0 + MEM1 + 0.9) - tt) / 0.4, 0, 1)
            sig = sig * duck[:, None]
        put(out, sig, at, g, fin=0.4, fout=1.0)

    def burst(at, dur, lo, hi, g, seed):
        mix_in(out, noise(dur, seed, lo=lo, hi=hi)[:int(dur * SR)] * env(int(dur * SR), 0.002, dur * 0.6), at, g, 0.0)

    def bed(a, b, g, lo=1200, hi=9000):
        L = b - a
        w = noise(L, int(a * 7) + 3, lo=lo, hi=hi)[:int(L * SR)]
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.3 * SR), 0, 1)
        mix_in(out, w, a, g, 0.0)
    bed(0.0, T_REW0, 0.33)
    for nm in ("wake", "empty", "phone", "window", "decide", "ladder", "out", "mom1", "hang", "top", "pharm", "gotit",
               "mom2", "replay", "slip", "stretch"):
        a, b = SC_T[nm]
        bed(a, b, 0.2 if nm in ("wake", "empty", "phone", "decide", "mom1", "mom2") else 0.32)
    for t in STRIKES_ABS:                       # crack + rolling thunder
        burst(t, 0.12, 2000, 9000, 0.5, int(t * 13))
        burst(t + 0.25, 2.4, 20, 260, 1.1, int(t * 7))
    # leaps + landings from the plans
    plans = [(0.0, HOOK_PLAN), (SC_T["replay"][0], HOOK_PLAN), (CH1, CH1_PLAN), (SC_T["out"][0], OUT_PLAN),
             (SC_T["hang"][0], HANG_PLAN), (SC_T["slip"][0], SLIP_PLAN), (SC_T["stretch"][0], HOME_PLAN), (SC_T["dawn"][0], DAWN_PLAN)]
    for base, pl in plans:
        for (tl, lx, ly) in pl.lands:
            if base + tl < (T_FREEZE if base == 0.0 else 1e9):
                burst(base + tl, 0.3, 50, 1500, 0.7, int((base + tl) * 11))
                burst(base + tl, 0.25, 1500, 7000, 0.25, int((base + tl) * 17))
        for (tl, *_r) in pl.leaps:
            burst(base + tl + 0.2, 0.7, 400, 4000, 0.25, int((base + tl) * 5))
    burst(SC_T["hang"][0] + HANG_VC, 0.25, 60, 1200, 0.9, 91)
    # the inhaler, the phone, the puffs
    a0 = SC_T["empty"][0]
    for t in (0.8, 1.5):
        burst(a0 + t, 0.06, 1500, 7000, 0.7, int(t * 10) + 50)
    mix_in(out, tone(110, 0.7, (1, 0.6, 0.4), a=0.01, d=0.5), a0 + 2.1, 0.45, 0.0)
    p0 = SC_T["phone"][0]
    for k in range(2):
        mix_in(out, (tone(440, 0.4, (1,), a=0.01, d=0.05) + tone(480, 0.4, (1,), a=0.01, d=0.05)) * 0.5, p0 + 0.1 + 0.6 * k, 0.25, 0.0)
    for t in (0.25, 0.95):
        burst(SC_T["arrive"][0] + 1.3 + t, 0.45, 1500, 8000, 0.6, int(t * 20) + 70)
    # gasps (breathy noise)
    for t in (SC_T["wake"][0] + 1.3, SC_T["wake"][0] + 2.4, SC_T["wake"][0] + 5.0, SC_T["mom1"][0] + 0.3, SC_T["mom2"][0] + 0.3):
        burst(t, 0.5, 600, 3000, 0.35, int(t * 9))
    # heartbeat + whispers while he lies there; a chime for mom's voice
    s0 = SC_T["slip"][0]
    for k in range(5):
        for dt, g in ((0.0, 1.0), (0.22, 0.65)):
            mix_in(out, tone(55, 0.18, (1, 0.5), a=0.003, d=0.15), s0 + 2.0 + 0.45 * k + dt, g, 0.0)
    for j in range(len(ECHO)):
        burst(s0 + 2.2 + 0.45 * j, 0.9, 2500, 7000, 0.18, 120 + j)
    for f_, dt in ((523, 0.0), (659, 0.12), (784, 0.24)):
        mix_in(out, tone(f_, 1.6, (1, 0.4), a=0.005, d=1.3) * 0.25, s0 + MEM0 + dt, 0.5, 0.0)
    # dawn: the neighbours cheer
    d0 = SC_T["dawn"][0]
    ch = noise(3.0, 140, lo=300, hi=3000)[:int(3.0 * SR)] * env(int(3.0 * SR), 0.3, 2.0)
    mix_in(out, ch * (0.6 + 0.4 * np.sin(np.arange(len(ch)) / SR * 14)), d0 + 0.7, 0.4, 0.0)
    for nm, _ in SCENES:          # soft whoosh at every cut
        t0 = SC_T[nm][0]
        w_ = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w_, t0 - 0.2, 0.1, 0.0)
    out = out[:int(VDUR * SR)]
    tt = np.arange(len(out)) / SR
    out *= np.clip((VDUR - tt) / 1.0, 0.0, 1)[:, None]
    out /= max(1.0, np.abs(out).max() / 0.9)
    return out


def main():
    os.makedirs(os.path.join(HERE, NAME), exist_ok=True)
    if "--stills" in sys.argv:
        ts = [float(a) for a in sys.argv[2:]] or [1.0, 2.2, 8.0, 14.0]
        cols = 4
        cw, ch = 480, 270
        sheet = Image.new("RGB", (cw * cols, ch * math.ceil(len(ts) / cols)))
        with Pool(os.cpu_count() or 4) as pool_:
            frs = pool_.map(frame, ts)
        for j, (t, a) in enumerate(zip(ts, frs)):
            fr = Image.fromarray(a).resize((cw, ch), Image.LANCZOS)
            ImageDraw.Draw(fr).text((6, ch - 16), f"{t:.1f} {scene_at(t)[0] if t >= CH1_END else ''}", fill=(255, 255, 0))
            sheet.paste(fr, ((j % cols) * cw, (j // cols) * ch))
        p = os.path.join(HERE, NAME, "stills.png")
        sheet.save(p)
        print(p, "video", round(VDUR, 1), "s")
        return
    if "--times" in sys.argv:
        print({k: (round(a, 2), round(b, 2)) for k, (a, b) in SC_T.items()}, "CH1", round(CH1, 2), "VDUR", round(VDUR, 1))
        return
    out = sys.argv[1]
    wav = out + ".wav"
    write_wav(wav, audio())
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "slow", "-b:v", "6500k",
                          "-maxrate", "9000k", "-bufsize", "12000k", "-pix_fmt", "yuv420p",
                          "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 4) as pool_:
        for b in pool_.imap(render, range(NF), chunksize=2):
            p.stdin.write(b)
    p.stdin.close()
    p.wait()
    os.remove(wav)
    print(out)


if __name__ == "__main__":
    main()


