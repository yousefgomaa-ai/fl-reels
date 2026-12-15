#!/usr/bin/env python3
"""I WANT TO WIN vs I NEED TO WIN - portrait 1080x1920, ~34 s. Our own design for the owner's reference idea (cycling race
-> a running race, because there is no cycling in the mocap database).

1  HOOK     rainy night stadium, phone-lights in the stands, two runners neck and neck: I WANT TO WIN (the glossy rival) /
            I NEED TO WIN (our hero, worn shoes). LAP 3/4, POSITION. White flash.
2  TRAINING split screen: top, the rich boy (coach, treadmill, stopwatch); bottom, the poor boy barefoot on a dirt road at
            sunrise, carrying water buckets, up a hill. DAY 1 -> 365.
3  HOME     the kitchen: his mom serves him the whole plate. "AREN'T YOU EATING?" / "I'M NOT HUNGRY. YOU NEED ENERGY TO
            TRAIN." Through the window his dad walks to work in broken sandals.
4  LAST LAP heavy rain, POSITION 2 -> 1.
5  THE FALL 55 m out he trips and goes down; the stands go silent; the rival, sure of the win, stops to celebrate; in his head:
            "DON'T WORRY, SON." He gets up, sprints, takes the line first.
6  END      his parents run out of the stands. ONE RAN FOR A MEDAL. / ONE RAN FOR A FAMILY.

Motion (all CMU): run 09_01, trip 104_13 + dive 90_16, get up 140_01, joy 79_69, sad 79_71, point 18_11, sit 13_04,
kneel 23_03, wave 141_16, idle 79_73.

    python3 stick/needwin.py --stills [t ...]   -> stick/needwin/stills.png
    python3 stick/needwin.py stick/needwin.mp4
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
import plank as PK  # noqa
import biz as BZ  # noqa
import tryagain2 as TA  # noqa
from janitor import clip_poly, seg3, poly3, cap  # noqa
from compare import ell, line, poly, rrect, K, W, H  # noqa
from perfect_wave import clamp, env, font, lerp, mix_in, noise, prog, smooth, tone, write_wav  # noqa
from money_chars import S, GOLD  # noqa
from money import put, track  # noqa
from orbit3d import blend3, shift3, to_floor, PCam  # noqa
from mocap import SEG  # noqa
import closer as C  # noqa
from biz import sky, box  # noqa
import porchlight as PL  # noqa
from porchlight import OUT, P3s, run_s, walk_s, loop_s, tint, gblob, gpool, cam_at, on_ground, say_overlay, narr  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "needwin"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
FPS, SR = 30, 44100
CREAM = (250, 240, 222)
HW, HH = W, H // 2

TRIP, DIVE, GETUP, KNEEL_B = "104/104_13", "090/90_16", "140/140_01", "023/23_03"
JOY, SADC, POINT, IDLE, WAVE, SIT = "079/79_69", "079/79_71", "018/18_11", "079/79_73", "141/141_16", "013/13_04"

WHITE = (234, 236, 242)
HERO_O = dict(body=WHITE, shirt=(238, 122, 44))                                  # hero: orange shirt
RIVAL_O = dict(body=WHITE, shirt=(28, 188, 204), pants=(40, 48, 66))            # rival: teal shirt, dark trousers
COACH_O = dict(body=WHITE, shirt=(70, 76, 96), pants=(54, 58, 74), acc="cap", col=(54, 58, 74))
MOM_N = dict(body=WHITE, shirt=(222, 170, 196), pants=(222, 170, 196))           # mom: a pink dress
DAD_N = dict(body=WHITE, shirt=(88, 92, 104), pants=(56, 58, 70), acc="cap", col=(56, 58, 70))   # dad: dark work clothes + a flat cap
KH, KR = 0.9, 0.95                 # hero / rival scale
RUN_V = 520.0
F = 6000.0                         # the finish line (x)


def helmet(st, cam, q, col):
    d = ImageDraw.Draw(st)
    h = q["head"]
    z = cam.scale_at(h)
    a = cam.pt(h + np.array([0, 9, 0]))
    r = 30 * S * z
    d.chord(((a[0] - r * 1.1) * K, (a[1] - r * 1.08) * K, (a[0] + r * 1.1) * K, (a[1] + r * 0.62) * K), 180, 360, fill=col + (255,))
    d.chord(((a[0] - r * 1.1) * K, (a[1] - r * 1.08) * K, (a[0] + r * 1.1) * K, (a[1] + r * 0.62) * K), 200, 340, outline=(255, 255, 255, 200), width=int(3 * K))


def trip_fwd(u, x, z):
    """the crash, but forward: head and hands go the way he was riding (+x)"""
    q = C.P3(C.TRIP, C.lerp(0.62, 1.18, C.clamp(u / 0.55)), x, z, 0.0)
    if u >= 0.42:
        dv = C.P3(C.DIVE, C.lerp(3.3, 3.95, C.clamp((u - 0.5) / 0.45)), x, z, math.pi)
        q = C.blend3(q, dv, C.smooth(C.clamp((u - 0.42) / 0.16)))
    if u > 0.3:
        q = C.to_floor(q, C.smooth(C.clamp((u - 0.3) / 0.3)))
    return q


def figure_c(st, cam, p, hd, o, expr="neutral", k=1.0, shadow=True, eyes=True, floor_y=None):
    """the channel's usual figure (white, shaded, with eyes) in the reference's look: a coloured shirt (and trousers)"""
    q0 = BZ.full(p, hd)
    key = lambda a_, b_: (tuple(np.round(cam.pt(q0[a_]), 2)), tuple(np.round(cam.pt(q0[b_]), 2)))   # noqa
    cols = {}
    if o.get("shirt"):
        cols[key("neck", "hip")] = o["shirt"]
    if o.get("pants"):
        for a_, b_ in (("hip", "kl"), ("kl", "fl"), ("hip", "kr"), ("kr", "fr")):
            cols[key(a_, b_)] = o["pants"]
    orig = PK.capsule

    def cp(d, a, b, r, base, out_col):
        c = cols.get((tuple(np.round(a, 2)), tuple(np.round(b, 2))))
        orig(d, a, b, r, c if c else base, out_col)
    PK.capsule = cp
    try:
        sp, q = BZ.figure3(st, cam, p, hd, o["body"], None, expr, None, shadow and (floor_y in (None, 0.0)), eyes)
    finally:
        PK.capsule = orig
    if o.get("acc") == "cap":
        cap(st, cam, q, o["col"])
    return sp, q


def tint_o(o, k):
    o2 = dict(o)
    for key in ("body", "col", "shirt", "pants"):
        if key in o:
            o2[key] = tuple(int(c * k) for c in o[key])
    return o2




def tag_text(im, x, y, txt, col=(255, 255, 255), a=1.0, size=38):
    def fn(d):
        f = font(BOLD, size)
        PW.spaced(d, x + 2, y + 3, txt, f, (0, 0, 0, 170), 5)
        PW.spaced(d, x, y, txt, f, col + (255,), 5)
    C.faded(im, a, fn)



# ================================================================ the bike (no cycling in the mocap database: pure geometry)
def ik3(root, target, l1, l2, pole):
    v = target - root
    n = float(np.linalg.norm(v)) + 1e-9
    dd = float(np.clip(n, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3))
    dr = v / n
    pv = pole - dr * float(np.dot(pole, dr))
    pv = pv / (np.linalg.norm(pv) + 1e-9)
    a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    return root + dr * a + pv * h, root + dr * dd


class Bike:
    """local axes: x forward, y up, z sideways; scaled by kb, then rolled (falling over), pitched (hill), turned to heading"""
    R = 40.0

    def __init__(self, kb, x, z, hd=0.0, pitch=0.0, roll=0.0, y0=0.0):
        self.kb, self.x, self.z, self.hd, self.y0 = kb, x, z, hd, y0
        self.ch, self.sh = math.cos(hd), math.sin(hd)
        self.cp, self.sp = math.cos(pitch), math.sin(pitch)
        self.cr, self.sr = math.cos(roll), math.sin(roll)

    def dir(self, v):
        X, Y, Z = float(v[0]), float(v[1]), float(v[2])
        Y2, Z2 = Y * self.cr - Z * self.sr, Y * self.sr + Z * self.cr
        X3, Y3 = X * self.cp - Y2 * self.sp, X * self.sp + Y2 * self.cp
        return np.array([X3 * self.ch - Z2 * self.sh, Y3, X3 * self.sh + Z2 * self.ch])

    def pt(self, v):
        return self.dir(np.array(v, float) * self.kb) + np.array([self.x, self.y0, self.z])


BK = dict(RA=(-52, 40, 0), FA=(52, 40, 0), BB=(-6, 34, 0), TT0=(-22, 90, 0), ST=(-24, 100, 0), HT=(38, 98, 0), HB=(32, 76, 0), HBc=(42, 104, 0))
CRANK = 17.0


def draw_bike(st, cam, b, theta, wheel_ang, frame_col, rim_col=(190, 194, 206), disc=False, rust=False, stand=False, moto=False, nofront=False, bow=False):
    d = ImageDraw.Draw(st)
    out = (24, 24, 30)
    P = lambda k: b.pt(BK[k])   # noqa
    zz = cam.scale_at(P("BB"))
    # wheels: tyre ring + rim + spokes (or a solid disc)
    for ax in (("RA",) if nofront else ("RA", "FA")):
        c = np.array(BK[ax], float)
        ring = [cam.pt(b.pt(c + np.array([math.cos(a), math.sin(a), 0.0]) * Bike.R)) for a in np.linspace(0, 2 * math.pi, 30)]
        inner = [cam.pt(b.pt(c + np.array([math.cos(a), math.sin(a), 0.0]) * (Bike.R - 4))) for a in np.linspace(0, 2 * math.pi, 30)]
        if disc:
            poly(d, ring, (30, 34, 44, 255))
        line(d, ring + [ring[0]], out + (255,), 7 * zz * b.kb + 2)
        line(d, ring + [ring[0]], (46, 46, 54, 255), 5 * zz * b.kb + 1)
        line(d, inner + [inner[0]], rim_col + (255,), 2)
        if not disc:
            for j in range(8):
                a = wheel_ang + j * math.pi / 4
                line(d, [cam.pt(b.pt(c)), cam.pt(b.pt(c + np.array([math.cos(a), math.sin(a), 0.0]) * (Bike.R - 4)))], (200, 204, 216, 200), 1.2)
        hub = cam.pt(b.pt(c))
        ell(d, hub[0], hub[1], 3.2 * zz * b.kb + 1, 3.2 * zz * b.kb + 1, rim_col + (255,))
    # frame, fork, seat post, bars
    tubes = [("BB", "HB"), ("BB", "TT0"), ("TT0", "HT"), ("HB", "FA"), ("BB", "RA"), ("TT0", "RA"), ("TT0", "ST"), ("HT", "HBc"), ("HB", "HT")]
    for a_, b_ in tubes:
        PK.capsule(d, cam.pt(P(a_)), cam.pt(P(b_)), 2.6 * zz * b.kb + 0.6, frame_col, out)
    for sg in (-1, 1):                         # the bars and grips
        PK.capsule(d, cam.pt(b.pt((42, 104, 0))), cam.pt(b.pt((44, 102, 20 * sg))), 2.0 * zz * b.kb + 0.5, (40, 40, 46), out)
    sd = cam.pt(P("ST"))
    rrect(d, (sd[0] - 12 * zz * b.kb, sd[1] - 3 * zz * b.kb, sd[0] + 12 * zz * b.kb, sd[1] + 3 * zz * b.kb), 3, (30, 30, 36, 255))
    if moto:                                     # a fuel tank, an engine block, a headlight and an exhaust
        tk = cam.pt(b.pt((6, 98, 0)))
        ell(d, tk[0], tk[1], 22 * zz * b.kb, 11 * zz * b.kb, frame_col + (255,))
        en = cam.pt(b.pt((-6, 52, 0)))
        rrect(d, (en[0] - 16 * zz * b.kb, en[1] - 12 * zz * b.kb, en[0] + 16 * zz * b.kb, en[1] + 12 * zz * b.kb), 4, (70, 72, 80, 255))
        hl = cam.pt(b.pt((48, 100, 0)))
        ell(d, hl[0], hl[1], 7 * zz * b.kb, 7 * zz * b.kb, (255, 236, 170, 255))
        line(d, [cam.pt(b.pt((-8, 40, 12))), cam.pt(b.pt((-60, 44, 12)))], (150, 154, 164, 255), 5 * zz * b.kb)
        return
    if bow:                                      # a red bow on the handlebar
        hb = cam.pt(b.pt((42, 104, 0)))
        for sg in (-1, 1):
            ell(d, hb[0] + sg * 7 * zz * b.kb, hb[1] - 3 * zz * b.kb, 7 * zz * b.kb, 5 * zz * b.kb, (232, 40, 56, 255))
        ell(d, hb[0], hb[1] - 3 * zz * b.kb, 3 * zz * b.kb, 3 * zz * b.kb, (170, 20, 36, 255))
    # chainring, cranks and pedals
    bb = b.pt(BK["BB"])
    for sg, th in ((-1, theta), (1, theta + math.pi)):
        ped = b.pt((BK["BB"][0] + CRANK * math.cos(th), BK["BB"][1] + CRANK * math.sin(th), 11 * sg))
        line(d, [cam.pt(bb), cam.pt(ped)], (36, 36, 44, 255), 3 * zz * b.kb + 1)
        pc = cam.pt(ped)
        rrect(d, (pc[0] - 7 * zz * b.kb, pc[1] - 2 * zz * b.kb, pc[0] + 7 * zz * b.kb, pc[1] + 2 * zz * b.kb), 1.5, (30, 30, 36, 255))
    if stand:
        for sg in (-1, 1):
            line(d, [cam.pt(b.pt((-52, 40, 0))), cam.pt(b.pt((-70, 0, 22 * sg)))], (120, 124, 140, 255), 4)
        line(d, [cam.pt(b.pt((-72, 0, -22))), cam.pt(b.pt((-72, 0, 22)))], (120, 124, 140, 255), 4)


def rider_pose(b, k, theta, mode="ride", lean=0.95):
    """a rider on the bike: hip on the saddle, torso leaning, feet on the pedals (2-bone IK), hands on the bars (or up)"""
    S_ = S * k
    LT, LH = SEG["neck"] * S_, SEG["head"] * S_
    L1, L2, A1, A2 = SEG["kl"] * S_, SEG["fl"] * S_, SEG["el"] * S_, SEG["hl"] * S_
    hip = b.pt((-24, 106, 0))
    neck = hip + b.dir((math.sin(lean), math.cos(lean), 0.0)) * LT
    head = neck + b.dir((math.sin(lean * 0.45), math.cos(lean * 0.45), 0.0)) * LH
    p = {"hip": hip, "neck": neck, "head": head}
    lat = b.dir((0, 0, 1.0))
    for sgn, nm, th in ((-1, "l", theta), (1, "r", theta + math.pi)):
        ped = (BK["BB"][0] + CRANK * math.cos(th) + 3, BK["BB"][1] + CRANK * math.sin(th) + 7, 11 * sgn)
        knee, foot = ik3(hip + lat * sgn * 7 * k, b.pt(ped), L1, L2, b.dir((1.0, 0.3, 0.3 * sgn)))
        p["k" + nm], p["f" + nm] = knee, foot
        sh = neck + lat * sgn * PK.HALF_SH * k + np.array([0, -4 * k, 0])
        if mode == "elbow" and sgn == -1:           # the dirty move: his near arm swings out into the other rider
            tgt = sh + b.dir((0.35, 0.05, -1.0)) * (A1 + A2) * 0.97
            el, hnd = ik3(sh, tgt, A1, A2, b.dir((0.1, 1.0, -0.3)))
        elif mode in ("ride", "elbow"):
            el, hnd = ik3(sh, b.pt((44, 102, 20 * sgn)), A1, A2, b.dir((-0.3, -1.0, 0.7 * sgn)))
        else:                                   # arms thrown up: I'VE WON
            tgt = sh + b.dir((0.25, 1.0, 0.8 * sgn)) * (A1 + A2) * 0.96
            el, hnd = ik3(sh, tgt, A1, A2, b.dir((0.4, 0.1, 0.7 * sgn)))
        p["e" + nm], p["h" + nm] = el, hnd
    return p


def push_arm(p, b, k):
    """running with the bike beside him: his far arm is on the bars (IK), the other swings with the mocap"""
    S_ = S * k
    lat = np.array([0.0, 0.0, 1.0])
    sh = p["neck"] + lat * PK.HALF_SH * k + np.array([0, -4 * k, 0])
    el, hnd = ik3(sh, b.pt((44, 102, -20)), SEG["el"] * S_, SEG["hl"] * S_, np.array([-0.3, -1.0, -0.3]))
    q = dict(p)
    q["er"], q["hr"] = el, hnd
    return q


def hero_bike_cols():
    return dict(frame_col=(204, 100, 64), rim_col=(176, 170, 160))


def rival_bike_cols():
    return dict(frame_col=(30, 196, 212), rim_col=(220, 232, 244), disc=True)


def ride(st, cam, x, z, o, expr, k, cols, dist, mode="ride", lean=0.95, theta0=0.0, hd=0.0, pitch=0.0, y0=0.0, freeze=None, stand=False, bike_roll=0.0):
    """draw a bike + rider rolling along (wheel + crank phase follow the distance travelled)"""
    kb = k * 1.05
    b = Bike(kb, x, z, hd, pitch, bike_roll, y0)
    wa = -dist / (Bike.R * kb)
    th = theta0 - (freeze if freeze is not None else dist) / (2 * Bike.R * kb)
    draw_bike(st, cam, b, th, wa, stand=stand, **cols)
    p = rider_pose(b, k, th, mode, lean)
    sp, q = figure_c(st, cam, p, hd, o, expr, k, floor_y=y0)
    return sp, q, b


# ================================================================ the stadium (night, rain)
E_RAIN = dict(rain=1.0, snow=0.0, leaves=0.0, flies=False, canopy=(0, 0, 0))


def stadium(st, cam, u, crowd_on=1.0, glare=1.0):
    w, h = st.size[0] / K, st.size[1] / K
    sky(st, (4, 6, 18), (18, 24, 46))
    d = ImageDraw.Draw(st)
    tx = cam.C[0] + 400
    # the stands behind the far boards: dark terraces full of people with phone lights
    poly3(d, cam, [(tx - 3500, 0, 330), (tx + 3500, 0, 330), (tx + 3500, 640, 760), (tx - 3500, 640, 760)], (22, 26, 44, 255))
    c0 = int((tx - 1500) // 44)
    for i in range(c0, c0 + 68):
        for row in range(9):
            rng = np.random.default_rng(abs(i * 31 + row))
            x = i * 44 + rng.uniform(-6, 6)
            f = (row + 0.5) / 9
            y = 20 + 600 * f
            z = 360 + 380 * f + rng.uniform(-6, 6)
            c = cam.pt((x, y + 24, z))
            r = 17 * cam.scale_at((x, y, z))
            col = [(54, 58, 86), (70, 56, 70), (44, 62, 80), (80, 76, 96)][int(rng.uniform(0, 4))]
            ell(d, c[0], c[1] + r * 1.7, r * 1.1, r * 1.4, col + (255,))
            ell(d, c[0], c[1], r * 0.8, r * 0.8, tint(col, 1.25) + (255,))
    # phone lights flickering
    t8 = int(u * 7)
    rng = np.random.default_rng(t8)
    for j in range(int(26 * crowd_on)):
        x = tx + rng.uniform(-1100, 1100)
        f = rng.uniform(0.05, 0.9)
        p3 = (x, 20 + 600 * f + 34, 360 + 380 * f)
        gblob(st, cam, p3, 60 * rng.uniform(0.5, 1.4), (236, 244, 255), 0.5 * crowd_on * glare)
    # floodlight towers: a glow on the left and the right of the straight
    for fx in (tx - 900, tx + 1100):
        for k in range(4):
            gblob(st, cam, (fx + k * 38, 760, 700), 220, (230, 238, 255), 0.35 * glare)
    # the stadium roof: a dark canopy over the top rows with a long LED strip under its edge
    poly3(d, cam, [(tx - 3500, 640, 560), (tx + 3500, 640, 560), (tx + 3500, 720, 820), (tx - 3500, 720, 820)], (14, 18, 34, 255))
    poly3(d, cam, [(tx - 3500, 612, 540), (tx + 3500, 612, 540), (tx + 3500, 640, 560), (tx - 3500, 640, 560)], (30, 36, 62, 255))
    seg3(d, cam, np.array([tx - 3500, 608, 540]), np.array([tx + 3500, 608, 540]), (200, 222, 255, 255), 6)
    gblob(st, cam, (tx, 600, 540), 1400, (200, 222, 255), 0.12 * glare, 0.2)
    # advertising boards along the track, lit from within
    for i in range(int((tx - 1400) // 200), int((tx + 1400) // 200)):
        x = i * 200
        poly3(d, cam, [(x, 0, 250), (x + 192, 0, 250), (x + 192, 76, 250), (x, 76, 250)], (26, 30, 56, 255))
        poly3(d, cam, [(x + 10, 10, 249), (x + 182, 10, 249), (x + 182, 66, 249), (x + 10, 66, 249)], ((46, 70, 150) if i % 3 else (150, 60, 70)) + (255,))
        poly3(d, cam, [(x + 70, 22, 248), (x + 94, 38, 248), (x + 70, 54, 248), (x + 82, 38, 248)], (240, 244, 255, 255))
    # the track: wet asphalt with lane lines, and dark infield / skirt below it
    poly3(d, cam, [(tx - 4000, 0, -2600), (tx + 4000, 0, -2600), (tx + 4000, 0, 260), (tx - 4000, 0, 260)], (24, 38, 40, 255))
    poly3(d, cam, [(tx - 4000, 0.4, -110), (tx + 4000, 0.4, -110), (tx + 4000, 0.4, 230), (tx - 4000, 0.4, 230)], (78, 62, 76, 255))
    for zz in (-50, 38, 126):
        poly3(d, cam, [(tx - 4000, 0.8, zz - 2.5), (tx + 4000, 0.8, zz - 2.5), (tx + 4000, 0.8, zz + 2.5), (tx - 4000, 0.8, zz + 2.5)], (232, 232, 240, 255))
    rg = np.random.default_rng(3)
    for _ in range(40):          # reflections of the lights on the wet track
        x, z = tx + rg.uniform(-1200, 1200), rg.uniform(-100, 220)
        a = cam.pt((x, 1, z))
        L = rg.uniform(30, 120) * cam.scale_at((x, 0, z))
        line(d, [(a[0] - L, a[1]), (a[0] + L, a[1])], (160, 180, 230, 80), 2)
    # the finish: a checker strip and a gantry
    if abs(F - tx) < 3000:
        for k in range(14):
            for j in range(2):
                poly3(d, cam, [(F + j * 14, 0.9, -110 + k * 24.3), (F + j * 14 + 14, 0.9, -110 + k * 24.3), (F + j * 14 + 14, 0.9, -110 + (k + 1) * 24.3), (F + j * 14, 0.9, -110 + (k + 1) * 24.3)],
                      ((250, 250, 250) if (k + j) % 2 else (30, 30, 36)) + (255,))
        for zz in (-130, 240):
            seg3(d, cam, np.array([F + 7, 0, zz]), np.array([F + 7, 330, zz]), (170, 172, 190, 255), 9)
        poly3(d, cam, [(F - 4, 290, -140), (F + 18, 290, -140), (F + 18, 340, 250), (F - 4, 340, 250)], (30, 34, 56, 255))
        c = cam.pt((F + 10, 320, 60))
        z = cam.scale_at((F + 10, 320, 60))
        if cam.depth((F + 10, 320, 60)) > 60:
            PW.spaced(d, c[0] * K, (c[1] - 22 * z) * K, "FINISH", font(BOLD, int(clamp(44 * z * K, 8, 300))), (240, 244, 255, 255), 6)
        gblob(st, cam, (F + 10, 320, 60), 340, (200, 220, 255), 0.25 * glare)


BV = 640.0                         # bike speed
LANE_H, LANE_R = -15.0, 80.0
HK, RK = 0.9, 0.95


def impact(st, cam, p3, t, dur=0.35):
    """a comic star where two riders collide"""
    if not (0 <= t < dur):
        return
    k = t / dur
    c = cam.pt(p3)
    z = cam.scale_at(p3)
    d = ImageDraw.Draw(st)
    for j in range(10):
        a = j * math.pi / 5 + 0.3
        r0, r1 = (18 + 40 * k) * z, (46 + 90 * k) * z
        line(d, [(c[0] + math.cos(a) * r0, c[1] + math.sin(a) * r0), (c[0] + math.cos(a) * r1, c[1] + math.sin(a) * r1)], (255, 236, 150, int(255 * (1 - k))), 7 * z * (1 - 0.5 * k))
    ell(d, c[0], c[1], 22 * z * (1 - k) + 4, 22 * z * (1 - k) + 4, (255, 255, 240, int(255 * (1 - k))))


# ---------------------------------------------------------------- 1  HOOK
S1D = 4.6


def s1_draw(st, w, h, u):
    xh = F - 5600 + BV * u
    k = smooth(prog(u, 2.6, 4.6))
    cam = cam_at((xh + lerp(180, 60, k), 160, 20), lerp(-0.34, -0.1, k), 0.05, lerp(900, 700, k), w, h, 0.57)
    stadium(st, cam, u)
    xr = xh + 55 + 30 * math.sin(u * 1.6)
    zr = LANE_R - 74 * (smooth(prog(u, 1.5, 2.0)) - smooth(prog(u, 2.3, 2.9)))      # he cuts in and elbows him...
    wob = 0.17 * math.sin((u - 2.05) * 15) * math.exp(-(u - 2.05) * 2.2) if u > 2.05 else 0.0  # ...and the hero wobbles
    rsp, _, _ = ride(st, cam, xr, zr, RIVAL_O, "angry", RK, rival_bike_cols(), xr, theta0=2.0, mode="elbow" if 1.85 <= u < 2.35 else "ride")
    hsp, _, _ = ride(st, cam, xh, LANE_H, HERO_O, "shocked" if 2.0 < u < 2.7 else "determined", HK, hero_bike_cols(), xh, bike_roll=wob)
    impact(st, cam, (xh + 25, 105, -5), u - 2.0)
    return {"hsp": hsp, "rsp": rsp}


def s1(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s1_draw(st, w, h, s), cool=0.5)
    ra = ex["rsp"]["head"]
    ha = ex["hsp"]["head"]
    tag_text(im, ra[0] + 90, ra[1] - 150, "I WANT TO WIN", (240, 244, 255), smooth(prog(s, 0.5, 0.8)) * (1 - smooth(prog(s, 3.6, 3.9))), 46)
    tag_text(im, ha[0] - 110, ha[1] - 85, "I NEED TO WIN", GOLD, smooth(prog(s, 1.0, 1.3)) * (1 - smooth(prog(s, 3.6, 3.9))), 46)
    a = smooth(prog(s, 0.1, 0.5))
    C.counter(im, 190, 120, "LAP", "3 / 4", a, (240, 244, 255))
    C.counter(im, W - 190, 120, "POSITION", "2 / 2", a, GOLD)
    if s > 4.15:
        C.overlay(im, (255, 255, 255, int(255 * smooth(prog(s, 4.15, 4.6)))))
    return im, ex


# ---------------------------------------------------------------- 4  THE LAST LAP
S4D = 4.4
S4_START = F - 760 - BV * S4D


def s4_pos(u):
    xh = S4_START + BV * u
    return xh, xh + 70 - 28 * u


def s4_draw(st, w, h, u):
    xh, xr = s4_pos(u)
    k = smooth(prog(u, 0, S4D))
    cam = cam_at((xh + 60, 150, -10), lerp(-0.22, 0.12, k), 0.04, lerp(780, 640, k), w, h, 0.56)
    stadium(st, cam, u + 7)
    ride(st, cam, xr, LANE_R, RIVAL_O, "angry", RK, rival_bike_cols(), xr, theta0=2.0, lean=1.0)
    hsp, _, _ = ride(st, cam, xh, LANE_H, HERO_O, "determined", HK, hero_bike_cols(), xh, lean=1.05)
    return {"hsp": hsp}


def s4(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s4_draw(st, w, h, s), cool=0.5)
    lead = s >= 1.8
    C.counter(im, 190, 120, "LAP", "4 / 4", 1.0, (240, 244, 255))
    pop = max(0.0, 1 - (s - 1.8) / 0.25) if s >= 1.8 else 0.0
    C.counter(im, W - 190, 120, "POSITION", "1 / 2" if lead else "2 / 2", 1.0, GOLD, pop)
    return im, ex


# ---------------------------------------------------------------- 5  THE FALL, THE CLIMB BACK, THE WIN
S5D = 9.0
S5_X0 = F - 760
T_FALL, T_LIE_END, T_UP_END = 0.4, 1.7, 3.4
XF = S5_X0 + BV * T_FALL                    # where he comes off
X_LIE = XF + 120
PUSH_V = 540.0
T_FIN = T_UP_END + (F - X_LIE) / PUSH_V
HERO_END = F + 250
KB = HK * 1.05


def blendp_(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return blend3(a, b, k)


def hero_x(u):
    """where his hip is (for the camera and the counters)"""
    if u < T_FALL:
        return S5_X0 + BV * u
    if u < T_LIE_END:
        return XF + 120 * (1 - math.exp(-(u - T_FALL) * 2.4))
    if u < T_UP_END:
        return X_LIE
    if u < T_FIN:
        return X_LIE + PUSH_V * (u - T_UP_END)
    return F + 250 * (1 - math.exp(-(u - T_FIN) * 2.3))


def build_rival():
    """the rival's x(u), sampled: full speed, then he throws his arms up and coasts, then panics when he sees him coming"""
    dt = 0.01
    xs, x, v, t = [], S5_X0 - 8.0, BV, 0.0
    state = "go"
    for i in range(int(S5D / dt) + 2):
        xs.append((x, state))
        if state == "go" and x >= COAST_X:
            state = "coast"
        if state == "coast":
            v += (22.0 - v) * 3.2 * dt
            if hero_x(t) > x + 40:
                state = "panic"
        elif state == "panic":
            v += (460.0 - v) * 4.0 * dt
            if x > F + 30:
                state = "stop"
        elif state == "stop":
            v += (0.0 - v) * 8.0 * dt
        x += v * dt
        t += dt
    return xs


COAST_X = F - 280.0
RIV = build_rival()
T_PASS = next(i * 0.01 for i, (x, st_) in enumerate(RIV) if i * 0.01 > T_UP_END and hero_x(i * 0.01) > x)


def rival_at(u):
    i = min(len(RIV) - 1, int(u / 0.01))
    return RIV[i]


PAR = PL.Path([(F + 1000, 240), (F + 580, 40)])
PAR_T0, PAR_V = 4.6, 440.0
PAR_T1 = PAR_T0 + PAR.L / PAR_V


def confetti(st, w, h, u, a):
    if a <= 0:
        return
    d = ImageDraw.Draw(st)
    for j in range(120):
        r0 = np.random.default_rng(j)
        x0, y0, sp = r0.uniform(0, w), r0.uniform(-h, 0), r0.uniform(170, 330)
        y = (y0 + u * sp) % (h + 100)
        x = x0 + 30 * math.sin(u * 3 + j)
        col = [(255, 210, 80), (255, 90, 110), (110, 200, 255), (160, 255, 150)][j % 4]
        ang = u * 6 + j
        dx, dy = math.cos(ang) * 9, math.sin(ang) * 4
        line(d, [(x - dx, y - dy), (x + dx, y + dy)], col + (int(255 * a),), 6)


def draw_hero(st, cam, u):
    """the rider: on the bike, thrown off it, lying, getting up, then running with the bike beside him"""
    xh = hero_x(u)
    if u < T_FALL:
        sp, q, b = ride(st, cam, xh, LANE_H, HERO_O, "determined", HK, hero_bike_cols(), xh, lean=1.05)
        return sp, "determined"
    v = u - T_FALL
    # the bike goes over on its side and slides on
    bike_u = BV * v if v < 0.4 else None
    slide = 280 * (1 - math.exp(-v * 2.0))
    roll = 1.45 * smooth(clamp(v / 0.35))
    bx = XF + slide
    if u >= T_UP_END - 0.9:                           # he picks it up
        k2 = smooth(clamp((u - (T_UP_END - 0.9)) / 0.9))
        bx = lerp(XF + 280, hero_x(u) + 50 - 42 * KB, k2) if u < T_UP_END else hero_x(u) + 50 - 42 * KB
        roll = 1.45 * (1 - k2)
    b = Bike(KB, bx, LANE_H + (0 if roll > 0.3 else 38), 0.0, 0.0, roll, 0.0)
    wa = -(bx) / (Bike.R * KB)
    if roll < 0.3 and u >= T_UP_END:
        b = Bike(KB, bx, LANE_H + 38, 0.0, 0.0, roll, 0.0)
    if u >= T_FIN + 0.25:                       # he lets the bike down on the track and stands there, spent
        k4 = smooth(clamp((u - T_FIN - 0.25) / 0.45))
        bx = hero_x(u) - 60 - 20 * k4
        b = Bike(KB, bx, LANE_H + 38 * (1 - k4) + 0 * k4, 0.0, 0.0, 1.45 * k4, 0.0)
    draw_bike(st, cam, b, -bx / (2 * Bike.R * KB), wa, **hero_bike_cols())
    if u < T_LIE_END:
        x = hero_x(u)
        p = trip_fwd(v, x, LANE_H)
        ex = "shocked" if v < 0.9 else "cry"
    elif u < T_UP_END:
        w_ = (u - T_LIE_END) / (T_UP_END - T_LIE_END)
        g = to_floor(P3s(GETUP, lerp(1.7, 4.6, w_), X_LIE, LANE_H, 0.0, 1.0), 1.0)
        p = blendp_(trip_fwd(1.0, X_LIE, LANE_H), g, smooth(clamp(w_ / 0.15)))
        ex = "determined"
    elif u < T_FIN:
        x = hero_x(u)
        p = run_s(x, x, LANE_H, 0.0, HK)
        if u < T_UP_END + 0.25:
            g = shift3(to_floor(P3s(GETUP, 4.6, X_LIE, LANE_H, 0.0, 1.0), 1.0), x - X_LIE, 0, 0)
            p = blendp_(g, p, smooth(clamp((u - T_UP_END) / 0.25)))
        p = push_arm(p, b, HK)
        ex = "determined"
    else:
        x = hero_x(u)
        w_ = u - T_FIN
        p = run_s(x, x, LANE_H, 0.0, HK)
        j = loop_s(IDLE, 0.3, 2.5, u, x, LANE_H, 0.0, HK)
        p = blendp_(push_arm(p, b, HK) if w_ < 0.3 else p, j, smooth(clamp((w_ - 0.15) / 0.5)))
        ex = "happy" if w_ < 1.4 else "cry"
    sp, _ = figure_c(st, cam, p, 0.0, HERO_O, ex, HK, floor_y=0.0)
    return sp, ex


def rival_z(u):
    return LANE_R - 74 * (smooth(prog(u, 0.0, 0.36)) - smooth(prog(u, 0.5, 1.4)))


def draw_rival(st, cam, u):
    x, state = rival_at(u)
    if state == "go":
        ride(st, cam, x, rival_z(u), RIVAL_O, "angry" if u < 0.7 else "laugh", RK, rival_bike_cols(), x, theta0=2.0, lean=1.0, mode="elbow" if 0.12 <= u < 0.55 else "ride")
    elif state == "coast":                                   # arms up, no pedalling: certain he has won
        ride(st, cam, x, LANE_R, RIVAL_O, "laugh", RK, rival_bike_cols(), x, theta0=2.0, mode="up", lean=0.25, freeze=COAST_X)
    elif state == "panic":
        ride(st, cam, x, LANE_R, RIVAL_O, "shocked", RK, rival_bike_cols(), x, theta0=2.0, lean=1.0)
    else:
        ride(st, cam, x, LANE_R, RIVAL_O, "sad", RK, rival_bike_cols(), x, theta0=2.0, lean=0.7, freeze=x)
    return x


def s5_draw(st, w, h, u):
    xh = hero_x(u)
    k = smooth(prog(u, 0.5, 1.6))
    k2 = smooth(prog(u, 3.3, 4.6))
    k3 = smooth(prog(u, 5.4, 8.4))
    if u < 3.3:
        tgt = (lerp(xh + 60, X_LIE + 130, k), lerp(150, 100, k), -10)
        yaw, pit, dist = lerp(-0.2, 0.10, k), lerp(0.04, 0.02, k), lerp(640, 800, k)
    else:
        tgt = (lerp(X_LIE + 130, xh + 200, k2), lerp(100, 150, k2), -10)
        yaw, pit, dist = lerp(0.10, -0.2, k2), lerp(0.02, 0.05, k2), lerp(800, 700, k2)
    if u > 5.4:
        tgt = (lerp(tgt[0], F + 380, k3), lerp(tgt[1], 190, k3), -10)
        yaw, pit, dist = lerp(yaw, -0.12, k3), lerp(pit, 0.06, k3), lerp(dist, 1050, k3)
    if 0.33 < u < 0.75:                                   # the hit shakes the camera
        sh_ = (0.75 - u) / 0.42
        tgt = (tgt[0] + 14 * math.sin(u * 90) * sh_, tgt[1] + 10 * math.cos(u * 77) * sh_, tgt[2])
    cam = PCam(tgt, yaw, pit, dist, 1500, w, h, 0.56)
    hush = smooth(prog(u, 0.9, 1.3)) * (1 - smooth(prog(u, T_UP_END - 0.1, T_UP_END + 0.2)))
    stadium(st, cam, u + 11, crowd_on=1.0 - 0.9 * hush, glare=1.0 - 0.6 * hush)
    xr = draw_rival(st, cam, u)
    hsp, _ = draw_hero(st, cam, u)
    impact(st, cam, (hero_x(0.36) + 28, 105, -5), u - 0.33)
    # his parents run out of the stands
    if u >= PAR_T0:
        d_ = clamp(PAR_V * (u - PAR_T0), 0, PAR.L)
        pos, hd = PAR.state(d_)
        arrived = d_ >= PAR.L - 1
        if not arrived:
            dad = run_s(d_, pos[0] - 90, pos[1], hd)
            mom = run_s(d_ + 40, pos[0], pos[1], hd)
        else:
            v = u - PAR_T1
            dad = loop_s(IDLE, 0.3, 2.5, u, F + 560, 45, math.pi)
            kneel = P3s(KNEEL_B, 2.4, F + 440, -15, math.pi)
            mom = blendp_(run_s(PAR.L, F + 580, 40, math.pi), kneel, smooth(clamp(v / 0.5)))
        fhd = math.pi if arrived else hd
        figure_c(st, cam, dad, fhd, DAD_N, "happy" if not arrived else "cry", 1.0, floor_y=0.0)
        figure_c(st, cam, mom, fhd, MOM_N, "cry" if arrived else "happy", 1.0, floor_y=0.0)
    confetti(st, w, h, u, smooth(prog(u, T_FIN, T_FIN + 0.4)))
    return {"hsp": hsp, "xh": xh, "xr": xr}


def s5(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s5_draw(st, w, h, s), cool=0.5 * (1 - smooth(prog(s, T_FIN, T_FIN + 1))), warm=0.5 * smooth(prog(s, T_FIN, T_FIN + 1)))
    pos1 = s < 1.1 or s >= T_PASS or ex["xh"] > ex["xr"]
    C.counter(im, 190, 120, "LAP", "4 / 4", 1.0, (240, 244, 255))
    pop = max(0.0, 1 - (s - T_PASS) / 0.25) if s >= T_PASS else 0.0
    C.counter(im, W - 190, 120, "POSITION", "1 / 2" if pos1 else "2 / 2", 1.0, GOLD if pos1 else (255, 120, 110), pop)
    say_overlay(im, s, 2.2, 3.3, "DON'T WORRY, SON.", ex["hsp"], 0, -120, 44)
    if 2.0 <= s < 2.9:                  # his dad's voice: a warm flicker over the frame
        a = smooth(prog(s, 2.0, 2.3)) * (1 - smooth(prog(s, 2.6, 2.9)))
        C.overlay(im, (255, 200, 120, int(80 * a)))
    narr(im, s, 6.4, S5D, "ONE RAN FOR A MEDAL.", "ONE RAN FOR A FAMILY.", 300, 66, 56)
    if s > S5D - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S5D - 0.5, S5D)))))
    return im, ex


# ================================================================ 2  THE GARAGE: the broken bike, the sold motorbike, the new bike
G2D = 6.6
G_CUT = 3.5


def garage(st, cam, u, sold):
    sky(st, (110, 92, 78), (150, 120, 96))
    d = ImageDraw.Draw(st)
    wall = (122, 98, 80)
    poly3(d, cam, [(-1100, 0, 320), (1100, 0, 320), (1100, 800, 320), (-1100, 800, 320)], wall + (255,))
    for yy in np.arange(60, 800, 70):
        seg3(d, cam, np.array([-1100, yy, 319]), np.array([1100, yy, 319]), tint(wall, 0.86) + (255,), 2)
    poly3(d, cam, [(-1100, 0, -700), (1100, 0, -700), (1100, 0, 320), (-1100, 0, 320)], (104, 88, 74, 255))
    for xx in np.arange(-1100, 1101, 160):
        seg3(d, cam, np.array([xx, 0.4, -700]), np.array([xx, 0.4, 320]), (80, 66, 54, 255), 2)
    for j in range(5):                                           # jars on a shelf
        box(d, cam, -520 + j * 46, -494 + j * 46, 250, 250 + 24 + 8 * (j % 3), 280, 300, [(210, 160, 90), (160, 110, 70), (200, 190, 150)][j % 3])
    box(d, cam, -540, -280, 246, 252, 270, 310, (130, 92, 62))
    box(d, cam, 250, 520, 150, 300, 300, 316, (96, 78, 62))      # a tool board with hammers
    for j in range(4):
        box(d, cam, 275 + j * 62, 283 + j * 62, 180, 270, 290, 300, (60, 52, 46))
        box(d, cam, 262 + j * 62, 296 + j * 62, 262, 276, 290, 300, (60, 52, 46))
    seg3(d, cam, np.array([-10, 800, 100]), np.array([-10, 470, 100]), (60, 50, 44, 255), 3)         # the lamp
    box(d, cam, -34, 14, 430, 470, 80, 128, (236, 200, 120))
    gblob(st, cam, (-10, 430, 100), 170, (255, 214, 140), 0.55)
    gblob(st, cam, (-10, 430, 100), 560, (255, 200, 120), 0.2)
    gpool(st, cam, -10, 0, 100, 500, (255, 214, 140), 0.25)
    if not sold:                                                 # dad's old motorbike
        mb = Bike(1.5, -360, 30, 0.0, 0.0, 0.0, 0.0)
        draw_bike(st, cam, mb, 0.0, 0.0, frame_col=(70, 120, 92), rim_col=(120, 124, 130), moto=True)
    else:
        box(d, cam, -450, -250, 0, 2, 0, 80, (90, 76, 64))      # the oil stain where it stood


def s2_draw(st, w, h, u):
    k = smooth(prog(u, 0, G2D))
    cam = cam_at((-110 + 100 * k, 150, 0), -0.12, 0.04, lerp(960, 860, k), w, h, 0.56)
    sold = u >= G_CUT
    garage(st, cam, u, sold)
    ex = {"cam": cam}
    # the broken bike: lying on its side, the front wheel off
    ob = Bike(KB, -170, 20, 0.0, 0.0, 1.5, 0.0)
    draw_bike(st, cam, ob, 0.0, 0.3, frame_col=(150, 96, 70), rim_col=(150, 150, 150), nofront=True, rust=True)
    c = cam.pt((-280, 3, 40))
    zz = cam.scale_at((-280, 0, 40))
    dd = ImageDraw.Draw(st)
    ell(dd, c[0], c[1], 40 * zz, 14 * zz, (46, 46, 54, 255))
    ell(dd, c[0], c[1], 33 * zz, 10 * zz, (150, 150, 150, 255))
    ell(dd, c[0], c[1], 30 * zz, 8 * zz, (122, 98, 80, 255))
    if u < G_CUT:
        # dad (tall) and the boy facing each other; dad kneels to his level
        kn = smooth(prog(u, 2.0, 2.6))
        dad = blendp_(loop_s(IDLE, 0.3, 2.5, u, -50, -10, 0.0, 1.1), P3s(KNEEL_B, 2.4, -50, -10, 0.0, 1.1), kn)
        dsp, _ = figure_c(st, cam, dad, 0.0, DAD_N, "sad" if u < 2.0 else "happy", 1.1, floor_y=0.0)
        boy = loop_s(SADC, 1.0, 3.2, u, 140, -10, math.pi, KH) if u < 2.0 else loop_s(IDLE, 0.3, 2.5, u, 140, -10, math.pi, KH)
        bsp, _ = figure_c(st, cam, boy, math.pi, HERO_O, "sad", KH, floor_y=0.0)
        ex.update(dsp=dsp, bsp=bsp)
    else:
        v = u - G_CUT
        # dad walks in with the new bike (a red bow on it); the boy jumps for joy
        dx = lerp(-380, -40, smooth(prog(v, 0.0, 1.5)))
        walk = walk_s(dx * 1.0, dx, -10, 0.0, 1.1)
        nb = Bike(HK * 1.05, dx + 60, 28, 0.0, 0.0, 0.0, 0.0)
        draw_bike(st, cam, nb, -dx / 30, -dx / (Bike.R * HK * 1.05), bow=True, **hero_bike_cols())
        walk = push_arm(walk, nb, 1.1)
        dsp, _ = figure_c(st, cam, walk, 0.0, DAD_N, "happy", 1.1, floor_y=0.0)
        boy = loop_s(JOY, 0.9, 2.5, u, 130, -10, math.pi, KH)
        bsp, _ = figure_c(st, cam, boy, math.pi, HERO_O, "happy", KH, floor_y=0.0)
        ex.update(dsp=dsp, bsp=bsp)
    return ex


def s2(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s2_draw(st, w, h, s), warm=0.5)
    say_overlay(im, s, 0.3, 2.0, "MY BIKE BROKE. I NEED A NEW ONE.", ex["bsp"], 0, -120, 34)
    say_overlay(im, s, 2.2, G_CUT, "DON'T WORRY, SON.", ex["dsp"], 0, -130, 40)
    narr(im, s, G_CUT + 0.2, G2D, "DAD SOLD HIS MOTORBIKE", "SO HE COULD HAVE A BIKE.", 300, 56, 52)
    if s < 0.35:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.35))))        # the flash carries over from the hook
    if G_CUT - 0.1 < s < G_CUT + 0.25:                                   # a quick cut
        C.overlay(im, (255, 240, 220, int(200 * (1 - abs(s - G_CUT - 0.07) / 0.18))))
    return im, ex


# ================================================================ training, alone at dawn (full screen)
S2BD = 3.2


def road(st, cam, u, x_cam):
    sky(st, (60, 120, 170), (255, 170, 100))
    d = ImageDraw.Draw(st)
    w, h = st.size[0] / K, st.size[1] / K
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((w * 0.78 - 220) * K, (h * 0.30 - 220) * K, (w * 0.78 + 220) * K, (h * 0.30 + 220) * K), fill=(255, 200, 120, 90))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(st)
    ell(d, w * 0.78, h * 0.30, 80, 80, (255, 240, 190, 255))
    for lay, (col, amp, by) in enumerate((((120, 110, 140), 90, 0.4), ((82, 96, 96), 60, 0.46))):
        pts = [(0, h)] + [(xx, h * by + amp * (0.5 * math.sin(xx / 120 + lay * 2) + 0.3 * math.sin(xx / 50 + lay))) for xx in range(0, int(w) + 41, 40)] + [(w, h)]
        poly(d, pts, col + (255,))

    def yroad(x):
        return 0.0 if x < 700 else 0.26 * (x - 700)
    poly3(d, cam, [(x_cam - 3000, 0, -2600), (x_cam + 3000, 0, -2600), (x_cam + 3000, 0, 1600), (x_cam - 3000, 0, 1600)], (96, 130, 70, 255))
    xs = np.arange(int((x_cam - 1500) // 120) * 120, x_cam + 2200, 120)
    for a_, b_ in zip(xs, xs[1:]):
        poly3(d, cam, [(a_, yroad(a_), -80), (b_, yroad(b_), -80), (b_, yroad(b_), 130), (a_, yroad(a_), 130)], (176, 140, 98, 255))
        poly3(d, cam, [(a_, yroad(a_), 130), (b_, yroad(b_), 130), (b_, yroad(b_) + 6, 500), (a_, yroad(a_) + 6, 500)], (104, 138, 74, 255))
    for xx in np.arange(int((x_cam - 1500) // 220) * 220, x_cam + 2200, 220):     # poplars along the field
        for zz in (260, 520):
            seg3(d, cam, np.array([xx, yroad(xx), zz]), np.array([xx, yroad(xx) + 280, zz]), (70, 54, 40, 255), 6)
            c = cam.pt((xx, yroad(xx) + 320, zz))
            r = 70 * cam.scale_at((xx, 0, zz))
            ell(d, c[0], c[1], r * 0.45, r, (44, 90, 54, 255))
    return yroad


def s2_bottom(st, w, h, u):
    x = 100 + 380 * u
    cam = cam_at((x + 140, 150 + max(0.0, 0.26 * (x - 700)), 0), -0.26, 0.05, 860, w, h, 0.56)
    yroad = road(st, cam, u, x)
    yy = yroad(x)
    pitch = 0.25 * smooth(clamp((x - 650) / 200))
    sp, q, b = ride(st, cam, x, 0.0, HERO_O, "determined", HK, hero_bike_cols(), x, lean=1.1, pitch=pitch, y0=yy)
    d = ImageDraw.Draw(st)
    for j in range(7):             # dust kicked up behind the old bike
        rg = np.random.default_rng(j + int(u * 6))
        c = cam.pt((x - 70 - rg.uniform(0, 160), yy + rg.uniform(2, 40), rg.uniform(-30, 30)))
        r = rg.uniform(6, 16) * cam.scale_at((x, 0, 0))
        ell(d, c[0], c[1], r, r, (210, 180, 140, int(rg.uniform(60, 150))))
    return {"sp": sp}


def s2b(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s2_bottom(st, w, h, s), warm=0.9)
    day = 1 + int(364 * smooth(prog(s, 0.2, S2BD - 0.3)))
    a = smooth(prog(s, 0.1, 0.4))
    tag_text(im, W / 2, 300, "I NEED TO WIN", GOLD, a, 48)
    C.counter(im, 190, 120, "DAY", str(day), a, GOLD)
    C.counter(im, W - 190, 120, "FALLS", str(1 + int(40 * smooth(prog(s, 0.2, S2BD - 0.3)))), a, (240, 244, 255))
    if s < 0.25:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.25))))
    return im, ex


# ================================================================ 3  HOME: the kitchen, and dad through the window
S3D = 4.6
S3_CUT = 4.6
WX0, WX1, WY0, WY1 = 40.0, 380.0, 40.0, 330.0


def outside(st, cam, u):
    """what the window shows: dawn over a dirt road"""
    d = ImageDraw.Draw(st)
    poly3(d, cam, [(-1500, 0, 320), (1500, 0, 320), (1500, 0, 1800), (-1500, 0, 1800)], (150, 122, 90, 255))
    poly3(d, cam, [(-1500, 0, 1100), (1500, 0, 1100), (1500, 500, 1800), (-1500, 500, 1800)], (88, 104, 80, 255))
    gblob(st, cam, (500, 260, 1500), 700, (255, 190, 120), 0.4)


def kitchen(st, cam, u, with_outside=True):
    sky(st, (120, 160, 190), (255, 190, 130))
    d = ImageDraw.Draw(st)
    if with_outside:
        outside(st, cam, u)
    d = ImageDraw.Draw(st)
    wall, trim = (112, 82, 66), (200, 166, 124)
    # the back wall in four strips around the window
    poly3(d, cam, [(-900, 0, 320), (WX0, 0, 320), (WX0, 900, 320), (-900, 900, 320)], wall + (255,))
    poly3(d, cam, [(WX1, 0, 320), (900, 0, 320), (900, 900, 320), (WX1, 900, 320)], wall + (255,))
    poly3(d, cam, [(WX0, 0, 320), (WX1, 0, 320), (WX1, WY0, 320), (WX0, WY0, 320)], wall + (255,))
    poly3(d, cam, [(WX0, WY1, 320), (WX1, WY1, 320), (WX1, 900, 320), (WX0, 900, 320)], wall + (255,))
    for yy in np.arange(60, 900, 70):
        seg3(d, cam, np.array([-900, yy, 319]), np.array([WX0, yy, 319]), tint(wall, 0.84) + (255,), 2)
        seg3(d, cam, np.array([WX1, yy, 319]), np.array([900, yy, 319]), tint(wall, 0.84) + (255,), 2)
    for a_, b_ in (((WX0, WY0), (WX1, WY0)), ((WX0, WY1), (WX1, WY1))):
        seg3(d, cam, np.array([a_[0] - 10, a_[1], 318]), np.array([b_[0] + 10, b_[1], 318]), trim + (255,), 10)
    for xq in (WX0, WX1):
        seg3(d, cam, np.array([xq, WY0, 318]), np.array([xq, WY1, 318]), trim + (255,), 10)
    # the floor: warm planks
    poly3(d, cam, [(-900, 0, -700), (900, 0, -700), (900, 0, 320), (-900, 0, 320)], (150, 108, 76, 255))
    for zz in np.arange(-680, 320, 80):
        seg3(d, cam, np.array([-900, 0.4, zz]), np.array([900, 0.4, zz]), (100, 68, 46, 255), 2)
    # the table, the plate of bread, a shelf with jars
    box(d, cam, -140, 120, 70, 80, -40, 80, (214, 170, 120))
    for lx, lz in ((-130, -30), (110, -30), (-130, 70), (110, 70)):
        box(d, cam, lx, lx + 12, 0, 70, lz, lz + 12, (140, 98, 64))
    box(d, cam, -220, -130, 0, 52, 0, 70, (150, 108, 72))
    box(d, cam, -235, -222, 52, 150, 0, 70, (150, 108, 72))
    for j in range(5):
        box(d, cam, -820 + j * 46, -790 + j * 46, 250, 250 + 24 + 8 * (j % 3), 280, 300, [(210, 160, 90), (160, 110, 70), (200, 190, 150)][j % 3])
    box(d, cam, -840, -560, 246, 252, 270, 310, (130, 92, 62))
    # the hanging lamp: bulb + a warm cone down to the table
    seg3(d, cam, np.array([-10, 700, 20]), np.array([-10, 400, 20]), (60, 50, 44, 255), 3)
    box(d, cam, -34, 14, 360, 400, -4, 44, (236, 200, 120))
    gblob(st, cam, (-10, 360, 20), 160, (255, 214, 140), 0.55)
    gblob(st, cam, (-10, 360, 20), 520, (255, 200, 120), 0.18)
    gpool(st, cam, -10, 75, 20, 420, (255, 214, 140), 0.3)


def plate(st, cam, x, z, y=80, bread=True):
    d = ImageDraw.Draw(st)
    c = cam.pt((x, y + 2, z))
    zz = cam.scale_at((x, y, z))
    ell(d, c[0], c[1], 36 * zz, 12 * zz, (240, 240, 244, 255))
    if bread:
        for j in range(3):
            ell(d, c[0] + (j - 1) * 20 * zz, c[1] - 7 * zz, 20 * zz, 11 * zz, (214, 150, 80, 255))


def s3_draw(st, w, h, u):
    if u < S3_CUT:
        k = smooth(prog(u, 0, S3_CUT))
        cam = cam_at((10, 165, -20), lerp(-0.18, -0.08, k), 0.04, lerp(780, 620, k), w, h, 0.57)
        kitchen(st, cam, u, with_outside=True)
        plate(st, cam, -50, 20)
        boy = loop_s(SIT, 4.6, 7.4, u, -170, 15, 0.0, KH)
        bsp, _ = figure_c(st, cam, boy, 0.0, HERO_O, "happy" if u < 2.2 else "sad", KH, floor_y=0.0)
        mom = loop_s(IDLE, 0.3, 2.5, u, 190, 10, math.pi, 1.0)
        msp, _ = figure_c(st, cam, mom, math.pi, MOM_N, "happy" if u < 2.4 else "tired", 1.0, floor_y=0.0)
        gblob(st, cam, (190, 80, 10), 70, (255, 190, 90), 0.0)
        return {"bsp": bsp, "msp": msp, "cam": cam}
    v = u - S3_CUT
    cam = cam_at((215, 140, -60), -0.02 + 0.03 * v, 0.03, 600 - 30 * v, w, h, 0.56)
    kitchen(st, cam, u, with_outside=True)
    # his dad on the road outside, walking to work in broken sandals
    dx = -40 + 150 * v
    dad = walk_s(dx, dx, 560, 0.0, 1.0)
    sp, q = figure_c(st, cam, dad, 0.0, DAD_N, "tired", 1.0, floor_y=0.0)
    d = ImageDraw.Draw(st)
    for sd in ("fl", "fr"):          # the cloth wrapped around his broken sandals
        a_, b_ = cam.pt(q[sd]), cam.pt(q["t" + sd[1]])
        line(d, [a_, b_], (236, 232, 214, 255), 6 * cam.scale_at(q[sd]) + 2)
    # the boy at the window, seen from behind
    boy = loop_s(IDLE, 0.3, 2.5, u, 215, 170, math.pi / 2, KH)
    bsp, _ = figure_c(st, cam, boy, math.pi / 2, tint_o(HERO_O, 0.62), "sad", KH, floor_y=0.0)
    return {"bsp": bsp, "msp": sp, "cam": cam}


def s3(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s3_draw(st, w, h, s), warm=0.25)
    say_overlay(im, s, 0.7, 2.4, "AREN'T YOU EATING?", ex["bsp"], 40, -120, 40)
    say_overlay(im, s, 2.5, 4.5, "I'M NOT HUNGRY. YOU NEED ENERGY TO TRAIN.", ex["msp"], -120, -130, 34)
    if 3.2 <= s < 4.2:
        mp = ex["msp"]["head"]
        a = smooth(prog(s, 3.2, 3.5)) * (1 - smooth(prog(s, 3.9, 4.2)))
        tag_text(im, mp[0] - 10, mp[1] + 260, "*grumble*", (250, 236, 214), a, 36)
    if s < 0.3:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.3))))
    return im, ex


# ================================================================ timeline, sound, render
SPEED = 1.18
SCENES = [(s1, S1D), (s2, G2D), (s3, S3D), (s2b, S2BD), (s4, S4D), (s5, S5D)]
SEG_T = []
_t = 0.0
for _f, _d in SCENES:
    SEG_T.append(_t)
    _t += _d
VDUR = _t
NF = int(round(VDUR / SPEED * FPS))


def frame(t):
    for i, ((f, dur), t0) in enumerate(zip(SCENES, SEG_T)):
        if t < t0 + dur or i == len(SCENES) - 1:
            u = t - t0
            im, _ = f(u)
            if u < 0.2 and i in (4,):
                C.overlay(im, (0, 0, 0, int(255 * (1 - u / 0.2))))
            if i in (2,) and u > dur - 0.15:
                C.overlay(im, (0, 0, 0, int(255 * (u - (dur - 0.15)) / 0.15)))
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
        w = w * np.clip(np.minimum(np.arange(len(w)), len(w) - np.arange(len(w))) / (0.3 * SR), 0, 1)
        mix_in(out, w, a, g, 0.0)
    T = SEG_T
    T_G, T_K, T_TR, T_L, T_5 = T[1], T[2], T[3], T[4], T[5]
    t_hush = T_5 + 0.9
    t_win = T_5 + T_FIN
    # music: drums for the race, a soft piano for the memory, drums again, then the warm theme at the win
    put(out, track("Undaunted.mp3", 60.0, T_G + 0.6), 0.0, 0.7, fin=0.3, fout=0.6)
    put(out, track("Touching Moments Four - Melody.mp3", 4.0, T_L - T_G + 0.4), T_G - 0.1, 1.7, fin=0.4, fout=0.6)
    put(out, track("Undaunted.mp3", 110.0, t_hush - T_L + 0.3), T_L - 0.1, 0.7, fin=0.3, fout=0.4)
    put(out, track("Reunited.mp3", 26.0, VDUR - t_win + 0.6), t_win - 0.2, 0.95, fin=0.3, fout=1.4)
    # ambience: the crowd (no rain); it goes silent while he is down
    bed(0.0, T_G, 0.2, 300, 1500, 2)
    bed(0.0, T_G, 0.1, 1500, 4000, 1)
    bed(T_G, T_K, 0.1, 100, 700, 4)
    bed(T_K, T_L, 0.08, 100, 700, 3)
    bed(T_L, T_5 + 0.9, 0.2, 300, 1500, 6)
    bed(T_L, T_5 + 0.9, 0.1, 1500, 4000, 5)
    bed(T_5 + 0.9, T_5 + T_UP_END, 0.08, 1500, 4000, 7)
    bed(T_5 + T_UP_END, VDUR, 0.4, 300, 3000, 8)           # the roar
    bed(0.0, T_G, 0.12, 2500, 7000, 20)                    # tyres, the chain
    bed(T_L, T_5 + 0.4, 0.12, 2500, 7000, 21)
    bed(T_TR, T_L, 0.1, 2500, 6000, 22)
    # the elbow in the hook, and the one that puts him down
    burst(T[0] + 2.02, 0.25, 60, 1200, 1.0, 55)
    burst(T_5 + 0.34, 0.3, 60, 1200, 1.0, 56)
    burst(T_5 + T_FALL + 0.45, 0.35, 40, 900, 1.0, 61)
    for k in range(6):
        for dt, g in ((0.0, 1.0), (0.22, 0.65)):
            mix_in(out, tone(55, 0.18, (1, 0.5), a=0.003, d=0.15), T_5 + 1.2 + 0.6 * k + dt, g, 0.0)
    for k in range(8):
        burst(T_5 + T_UP_END + 0.05 + 0.15 * k, 0.1, 80, 1200, 0.5, 70 + k)
    for f_, dt in ((523, 0.0), (659, 0.08), (784, 0.16), (1046, 0.26)):
        mix_in(out, tone(f_, 1.8, (1, 0.4), a=0.005, d=1.4) * 0.22, t_win + dt, 0.5, 0.0)
    for k in range(7):                                     # the training: hard breaths, steps on the dirt
        burst(T_TR + 0.2 + 0.45 * k, 0.1, 100, 1500, 0.3, 90 + k)
    burst(T_G + G_CUT, 0.5, 60, 300, 0.5, 120)             # the cut: a thud
    for t0 in T[1:]:
        w2 = noise(0.25, int(t0 * 10), lo=400, hi=5000)[:int(0.25 * SR)] * np.linspace(0, 1, int(0.25 * SR)) ** 2
        mix_in(out, w2, t0 - 0.2, 0.1, 0.0)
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
        print(p, "video", round(VDUR, 1), "s, scenes at", [round(x, 1) for x in SEG_T])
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
    print('Credit: Music: "Undaunted", "Touching Moments Four - Melody", "Reunited" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
