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
import closer as C  # noqa
from biz import sky, box  # noqa
import porchlight as PL  # noqa
from porchlight import OUT, figure_c, P3s, run_s, walk_s, loop_s, tint, gblob, gpool, cam_at, on_ground, say_overlay, narr  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "needwin"
BOLD, SEMI = "InterDisplay-Bold.otf", "Inter-SemiBold.otf"
FPS, SR = 30, 44100
CREAM = (250, 240, 222)
HW, HH = W, H // 2

TRIP, DIVE, GETUP, KNEEL_B = "104/104_13", "090/90_16", "140/140_01", "023/23_03"
JOY, SADC, POINT, IDLE, WAVE, SIT = "079/79_69", "079/79_71", "018/18_11", "079/79_73", "141/141_16", "013/13_04"

HERO_O = OUT(top=(146, 148, 162), pants=(58, 62, 90), shoe=(138, 112, 96), hair=(30, 24, 24), style="messy")
RIVAL_O = OUT(top=(30, 190, 206), pants=(24, 24, 34), shoe=(236, 250, 110), hair=(236, 214, 120), style="short")
COACH_O = OUT(top=(44, 48, 66), pants=(44, 48, 66), shoe=(240, 240, 244), hair=(44, 40, 40), style="short", longsleeve=True)
MOM_N = OUT(top=(196, 110, 132), pants=(196, 110, 132), calf=(236, 208, 188), shoe=(70, 50, 44), hair=(60, 40, 34), style="bun",
            skirt=(196, 110, 132), longsleeve=False)
DAD_N = OUT(top=(104, 118, 92), pants=(96, 80, 66), shoe=(160, 116, 70), hair=(44, 36, 30), style="short")
KH, KR = 0.9, 0.95                 # hero / rival scale
RUN_V = 520.0
F = 6000.0                         # the finish line (x)
LANE_H, LANE_R = -15.0, 80.0


def tag_text(im, x, y, txt, col=(255, 255, 255), a=1.0, size=38):
    def fn(d):
        f = font(BOLD, size)
        PW.spaced(d, x + 2, y + 3, txt, f, (0, 0, 0, 170), 5)
        PW.spaced(d, x, y, txt, f, col + (255,), 5)
    C.faded(im, a, fn)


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
            rng = np.random.default_rng(i * 31 + row)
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
    # bunting along the top of the stands
    for i in range(c0 // 14 - 3, c0 // 14 + 12):
        x0 = i * 600
        pts = [(x0 + 600 * f, 470 + 40 * (1 - (2 * f - 1) ** 2) * -1 + 40, 380 + 140 * 0.0) for f in np.linspace(0, 1, 9)]
        for a_, b_ in zip(pts, pts[1:]):
            seg3(d, cam, np.array(a_), np.array(b_), (160, 166, 190, 255), 3)
        for j, (a_, b_) in enumerate(zip(pts, pts[1:])):
            m = (np.array(a_) + np.array(b_)) / 2
            tri = [tuple(np.array(a_)), tuple(np.array(b_)), tuple(m + np.array([0, -70, 0]))]
            poly3(d, cam, tri, [(236, 238, 248), (120, 140, 200), (210, 90, 90)][(i + j) % 3] + (255,))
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


def runner(st, cam, p, hd, o, expr, k):
    sp, q = figure_c(st, cam, p, hd, o, expr, k, floor_y=0.0)
    return sp, q


# ---------------------------------------------------------------- 1  HOOK
S1D = 5.0


def s1_draw(st, w, h, u):
    xh = F - 5200 + RUN_V * u
    xr = xh + 70 + 30 * math.sin(u * 1.6)
    k = smooth(prog(u, 2.6, 5.0))
    cam = cam_at((xh + lerp(180, 60, k), 160, 20), lerp(-0.34, -0.1, k), 0.05, lerp(780, 600, k), w, h, 0.57)
    stadium(st, cam, u)
    ph = run_s(xh * 0.98, xh, LANE_H, 0.0, KH)
    pr = run_s(xr * 0.98, xr, LANE_R, 0.0, KR)
    rsp, _ = runner(st, cam, pr, 0.0, RIVAL_O, "determined", KR)
    hsp, _ = runner(st, cam, ph, 0.0, HERO_O, "determined", KH)
    PL.weather(st, w, h, E_RAIN, u, 3)
    return {"hsp": hsp, "rsp": rsp}


def s1(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s1_draw(st, w, h, s), cool=0.5)
    ra = ex["rsp"]["head"]
    ha = ex["hsp"]["head"]
    tag_text(im, ra[0] + 90, ra[1] - 150, "I WANT TO WIN", (240, 244, 255), smooth(prog(s, 0.5, 0.8)) * (1 - smooth(prog(s, 4.0, 4.3))), 46)
    tag_text(im, ha[0] - 110, ha[1] - 85, "I NEED TO WIN", GOLD, smooth(prog(s, 1.5, 1.8)) * (1 - smooth(prog(s, 4.0, 4.3))), 46)
    a = smooth(prog(s, 0.1, 0.5))
    C.counter(im, 190, 120, "LAP", "3 / 4", a, (240, 244, 255))
    C.counter(im, W - 190, 120, "POSITION", "2 / 2", a, GOLD)
    if s > 4.55:
        C.overlay(im, (255, 255, 255, int(255 * smooth(prog(s, 4.55, 5.0)))))
    return im, ex


# ---------------------------------------------------------------- 4  THE LAST LAP / 5  THE FALL
S4D = 5.4
S4_START = F - 3300
S4_VR = RUN_V - 30


def s4_pos(u):
    xh = S4_START + RUN_V * u
    xr = xh + 70 - 28 * u
    return xh, xr


def s4_draw(st, w, h, u):
    xh, xr = s4_pos(u)
    k = smooth(prog(u, 0, S4D))
    cam = cam_at((xh + 60, 150, -10), lerp(-0.22, 0.12, k), 0.04, lerp(640, 520, k), w, h, 0.56)
    stadium(st, cam, u + 7)
    ph = run_s(xh * 0.98, xh, LANE_H, 0.0, KH)
    pr = run_s(xr * 0.98, xr, LANE_R, 0.0, KR)
    rsp, _ = runner(st, cam, pr, 0.0, RIVAL_O, "angry", KR)
    hsp, _ = runner(st, cam, ph, 0.0, HERO_O, "determined", KH)
    PL.weather(st, w, h, E_RAIN, u + 5, 4)
    return {"hsp": hsp}


def s4(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s4_draw(st, w, h, s), cool=0.5)
    lead = s >= 2.2
    C.counter(im, 190, 120, "LAP", "4 / 4", 1.0, (240, 244, 255))
    pop = max(0.0, 1 - (s - 2.2) / 0.25) if s >= 2.2 else 0.0
    C.counter(im, W - 190, 120, "POSITION", "1 / 2" if lead else "2 / 2", 1.0, GOLD, pop)
    return im, ex


S5D = 9.0
S5_X0 = F - 760
T_FALL, T_LIE_END, T_UP_END = 0.4, 1.7, 3.4
XF = S5_X0 + RUN_V * T_FALL                 # where he trips
X_LIE = XF + 150
T_PASS = T_UP_END + (F - 150 - X_LIE) / 640.0
T_FIN = T_UP_END + (F - X_LIE) / 640.0
HERO_END = F + 280


def blendp_(a, b, k):
    if k <= 0:
        return a
    if k >= 1:
        return b
    return blend3(a, b, k)


def s5_hero(u):
    """pose, hip x, expression"""
    if u < T_FALL:
        x = S5_X0 + RUN_V * u
        return run_s(x * 0.98, x, LANE_H, 0.0, KH), x, "determined"
    if u < T_LIE_END:
        v = u - T_FALL
        x = XF + 150 * (1 - math.exp(-v * 2.4))
        return C.trip_pose(v, x, LANE_H), x, "shocked" if v < 0.9 else "cry"
    if u < T_UP_END:
        v = (u - T_LIE_END) / (T_UP_END - T_LIE_END)
        g = to_floor(P3s(GETUP, lerp(1.7, 4.6, v), X_LIE, LANE_H, 0.0, 1.0), 1.0)
        return blendp_(C.trip_pose(1.0, X_LIE, LANE_H), g, smooth(clamp(v / 0.15))), X_LIE, "determined"
    if u < T_FIN:
        x = X_LIE + 640 * (u - T_UP_END)
        p = run_s(x, x, LANE_H, 0.0, KH)
        if u < T_UP_END + 0.25:
            g = shift3(to_floor(P3s(GETUP, 4.6, X_LIE, LANE_H, 0.0, 1.0), 1.0), x - X_LIE, 0, 0)
            p = blendp_(g, p, smooth(clamp((u - T_UP_END) / 0.25)))
        return p, x, "determined"
    v = u - T_FIN
    x = F + 278 * (1 - math.exp(-v * 2.3))
    p = run_s(x, x, LANE_H, 0.0, KH)
    j = loop_s(JOY, 0.9, 2.5, u, x, LANE_H, 0.0, KH)
    return blendp_(p, j, smooth(clamp((v - 0.7) / 0.5))), x, "laugh"


def s5_rival(u):
    xr0 = S5_X0 - 86 + RUN_V * u
    cel = F - 150
    if u < T_PASS + 0.1:
        if xr0 < F - 280:
            return run_s(xr0 * 0.98, xr0, LANE_R, 0.0, KR), xr0, "angry"
        t_slow = (F - 280 - (S5_X0 - 86)) / RUN_V
        v = u - t_slow
        x = min(cel, F - 280 + 360 * v - 130 * v * v)
        if x < cel - 3:
            return run_s(x * 0.98, x, LANE_R, 0.0, KR), x, "smug"
        return loop_s(JOY, 0.9, 2.5, u, cel, LANE_R, 0.0, KR), cel, "laugh"
    v = u - (T_PASS + 0.1)
    x = cel + 520 * v
    if x < F + 160:
        p = run_s(x, x, LANE_R, 0.0, KR)
        if v < 0.25:
            p = blendp_(loop_s(JOY, 0.9, 2.5, u, cel, LANE_R, 0.0, KR), shift3(p, 0, 0, 0), smooth(v / 0.25))
        return p, x, "shocked"
    return loop_s(SADC, 1.0, 3.5, u, F + 160, LANE_R, 0.0, KR), F + 160, "sad"


PAR = PL.Path([(F + 1000, 240), (F + 440, 10)])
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


def s5_draw(st, w, h, u):
    ph, xh, ex = s5_hero(u)
    pr, xr, exr = s5_rival(u)
    k = smooth(prog(u, 0.5, 1.6))
    k2 = smooth(prog(u, 3.3, 4.6))
    k3 = smooth(prog(u, 5.4, 8.4))
    if u < 3.3:
        tgt = (lerp(xh + 60, X_LIE + 110, k), lerp(150, 100, k), -10)
        yaw, pit, dist = lerp(-0.2, 0.10, k), lerp(0.04, 0.02, k), lerp(560, 700, k)
    else:
        tgt = (lerp(X_LIE + 110, xh + 200, k2), lerp(100, 150, k2), -10)
        yaw, pit, dist = lerp(0.10, -0.2, k2), lerp(0.02, 0.05, k2), lerp(700, 640, k2)
    if u > 5.4:
        tgt = (lerp(tgt[0], F + 330, k3), lerp(tgt[1], 190, k3), -10)
        yaw, pit, dist = lerp(yaw, -0.12, k3), lerp(pit, 0.06, k3), lerp(dist, 1000, k3)
    cam = PCam(tgt, yaw, pit, dist, 1500, w, h, 0.56)
    hush = smooth(prog(u, 0.9, 1.3)) * (1 - smooth(prog(u, T_UP_END - 0.1, T_UP_END + 0.2)))
    stadium(st, cam, u + 11, crowd_on=1.0 - 0.9 * hush, glare=1.0 - 0.6 * hush)
    runner(st, cam, pr, 0.0, RIVAL_O, exr, KR)
    hsp, _ = runner(st, cam, ph, 0.0, HERO_O, ex, KH)
    # his parents run out of the stands
    if u >= PAR_T0:
        d_ = clamp(PAR_V * (u - PAR_T0), 0, PAR.L)
        pos, hd = PAR.state(d_)
        if d_ < PAR.L - 1:
            dad = run_s(d_, pos[0] - 90, pos[1], hd)
            mom = run_s(d_ + 40, pos[0], pos[1], hd)
        else:
            v = u - PAR_T1
            dad = loop_s(JOY, 0.9, 2.5, u, F + 500, 20, math.pi)
            mom = blendp_(run_s(PAR.L, F + 440, 10, math.pi), P3s(KNEEL_B, 2.4, F + 345, -15, math.pi), smooth(clamp(v / 0.4))) if v < 0.4 else P3s(KNEEL_B, 2.4, F + 345, -15, math.pi)
            if v < 0.4:
                mom = shift3(mom, 0, 0, 0)
        runner(st, cam, dad, hd if d_ < PAR.L - 1 else math.pi, DAD_N, "happy", 1.0)
        cap(st, cam, PL.full_s(dad, hd if d_ < PAR.L - 1 else math.pi, 1.0), (84, 72, 64))
        runner(st, cam, mom, hd if d_ < PAR.L - 1 else math.pi, MOM_N, "cry" if d_ >= PAR.L - 1 else "happy", 1.0)
    PL.weather(st, w, h, E_RAIN, u + 9, 6)
    confetti(st, w, h, u, smooth(prog(u, T_FIN, T_FIN + 0.4)))
    return {"hsp": hsp, "xh": xh, "xr": xr}


def s5(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s5_draw(st, w, h, s), cool=0.5 * (1 - smooth(prog(s, T_FIN, T_FIN + 1))), warm=0.5 * smooth(prog(s, T_FIN, T_FIN + 1)))
    pos1 = s < 1.1 or s >= T_FIN or ex["xh"] > ex["xr"]
    C.counter(im, 190, 120, "LAP", "4 / 4", 1.0, (240, 244, 255))
    pop = max(0.0, 1 - (s - T_FIN) / 0.25) if s >= T_FIN else 0.0
    C.counter(im, W - 190, 120, "POSITION", "1 / 2" if pos1 else "2 / 2", 1.0, GOLD if pos1 else (255, 120, 110), pop)
    say_overlay(im, s, 2.2, 3.3, "DON'T WORRY, SON.", ex["hsp"], 0, -120, 44)
    if 2.0 <= s < 2.9:                  # his dad's voice: a warm flicker over the frame
        a = smooth(prog(s, 2.0, 2.3)) * (1 - smooth(prog(s, 2.6, 2.9)))
        C.overlay(im, (255, 200, 120, int(80 * a)))
    narr(im, s, 6.4, S5D, "ONE RAN FOR A MEDAL.", "ONE RAN FOR A FAMILY.", 300, 66, 56)
    if s > S5D - 0.5:
        C.overlay(im, (0, 0, 0, int(255 * smooth(prog(s, S5D - 0.5, S5D)))))
    return im, ex


# ================================================================ 2  TRAINING (split screen)
S2D = 7.0
HERO_B = OUT(top=(146, 148, 162), pants=(58, 62, 90), shoe=(236, 206, 176), hair=(30, 24, 24), style="messy")     # barefoot
RICH_T = OUT(top=(30, 190, 206), pants=(24, 24, 34), shoe=(236, 250, 110), hair=(236, 214, 120), style="short")


def gym(st, cam, u):
    sky(st, (200, 210, 224), (232, 236, 244))
    d = ImageDraw.Draw(st)
    floor = (186, 190, 200)
    poly3(d, cam, [(-1400, 0, -600), (1400, 0, -600), (1400, 0, 360), (-1400, 0, 360)], floor + (255,))
    for xx in np.arange(-1400, 1401, 120):
        seg3(d, cam, np.array([xx, 0.4, -600]), np.array([xx, 0.4, 360]), (166, 170, 184, 255), 2)
    poly3(d, cam, [(-1400, 0, 360), (1400, 0, 360), (1400, 700, 360), (-1400, 700, 360)], (46, 52, 70, 255))
    # a glass wall: a bright city outside
    poly3(d, cam, [(-700, 120, 358), (700, 120, 358), (700, 520, 358), (-700, 520, 358)], (170, 210, 245, 255))
    rg = np.random.default_rng(2)
    xx = -700
    while xx < 690:
        bw, bh = rg.uniform(50, 110), rg.uniform(60, 240)
        poly3(d, cam, [(xx, 120, 357), (min(700, xx + bw), 120, 357), (min(700, xx + bw), 120 + bh, 357), (xx, 120 + bh, 357)], (120, 150, 190, 255))
        xx += bw + rg.uniform(4, 20)
    for xq in np.arange(-700, 701, 233):
        seg3(d, cam, np.array([xq, 120, 356]), np.array([xq, 520, 356]), (30, 34, 50, 255), 8)
    # the treadmill (a belt whose stripes move) + a console
    box(d, cam, -110, 250, 0, 28, -46, 46, (30, 32, 44))
    poly3(d, cam, [(-100, 30, -40), (240, 30, -40), (240, 30, 40), (-100, 30, 40)], (50, 54, 70, 255))
    for k in range(10):
        xs = -100 + ((k * 36 - u * 300) % 360)
        poly3(d, cam, [(xs, 30.5, -40), (min(240, xs + 10), 30.5, -40), (min(240, xs + 10), 30.5, 40), (xs, 30.5, 40)], (92, 98, 122, 255))
    seg3(d, cam, np.array([250, 28, -40]), np.array([250, 150, -40]), (200, 204, 216, 255), 7)
    seg3(d, cam, np.array([250, 28, 40]), np.array([250, 150, 40]), (200, 204, 216, 255), 7)
    box(d, cam, 240, 268, 130, 170, -46, 46, (30, 32, 44))
    gblob(st, cam, (255, 150, 0), 120, (150, 210, 255), 0.35)


def s2_top(st, w, h, u):
    cam = cam_at((165, 130, 0), -0.22, 0.05, 880, w, h, 0.56)
    gym(st, cam, u)
    v = 330 + 90 * u
    rich = shift3(run_s(v * u, 60, 0, 0.0, KH), 0, 30, 0)
    rsp, _ = figure_c(st, cam, rich, 0.0, RICH_T, "determined", KH, floor_y=30)
    # the coach beside the machine: points at the stopwatch, claps when it beats the record
    coach = loop_s(POINT, 2.0, 2.85, u * 0.8, 300, -50, math.pi, 1.0)
    if u > 3.4:
        coach = loop_s(JOY, 0.9, 2.5, u, 300, -50, math.pi, 1.0)
    figure_c(st, cam, coach, math.pi, COACH_O, "happy" if u > 3.4 else "neutral", 1.0)
    return {"rsp": rsp}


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


def bucket(st, cam, hand):
    d = ImageDraw.Draw(st)
    c = cam.pt(hand + np.array([0, -30, 0]))
    z = cam.scale_at(hand)
    poly(d, [(c[0] - 13 * z, c[1] - 12 * z), (c[0] + 13 * z, c[1] - 12 * z), (c[0] + 9 * z, c[1] + 16 * z), (c[0] - 9 * z, c[1] + 16 * z)], (150, 150, 160, 255))
    ell(d, c[0], c[1] - 12 * z, 13 * z, 4 * z, (90, 160, 220, 255))
    line(d, [cam.pt(hand), (c[0], c[1] - 12 * z)], (60, 60, 66, 255), 2)


def s2_bottom(st, w, h, u):
    x = 100 + 330 * u
    cam = cam_at((x + 140, 150 + max(0.0, 0.26 * (x - 700)), 0), -0.26, 0.05, 760, w, h, 0.56)
    yroad = road(st, cam, u, x)
    yy = yroad(x)
    kid = on_ground(run_s(x, x, 0.0, 0.0, KH), yy)
    sp, q = figure_c(st, cam, kid, 0.0, HERO_B, "determined", KH, floor_y=yy)
    for hh in ("hl", "hr"):
        bucket(st, cam, kid[hh] if hh in kid else q[hh])
    d = ImageDraw.Draw(st)
    for j in range(7):             # dust kicked up behind him
        rg = np.random.default_rng(j + int(u * 6))
        c = cam.pt((x - 40 - rg.uniform(0, 160), yy + rg.uniform(2, 40), rg.uniform(-30, 30)))
        r = rg.uniform(6, 16) * cam.scale_at((x, 0, 0))
        ell(d, c[0], c[1], r, r, (210, 180, 140, int(rg.uniform(60, 150))))
    return {"sp": sp}


def s2(s):
    top, ex = C.panel(HW, HH, s, lambda st, w, h: s2_top(st, w, h, s), cool=0.6)
    bot, _ = C.panel(HW, HH, s, lambda st, w, h: s2_bottom(st, w, h, s), warm=0.9)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    im.paste(top, (0, 0))
    im.paste(bot, (0, HH))
    day = 1 + int(364 * smooth(prog(s, 0, S2D - 0.3)))
    a = smooth(prog(s, 0.1, 0.4))
    tag_text(im, W / 2, 110, "I WANT TO WIN", (240, 244, 255), a, 40)
    tag_text(im, W / 2, HH + 80, "I NEED TO WIN", GOLD, a, 40)
    C.counter(im, 190, 200, "DAY", str(day), a, (240, 244, 255))
    C.counter(im, 190, HH + 160, "DAY", str(day), a, GOLD)
    C.counter(im, W - 190, 200, "COACHES", "3", a, (240, 244, 255))
    C.counter(im, W - 190, HH + 160, "COACHES", "0", a, GOLD)
    C.faded(im, a, lambda d: d.rectangle((0, HH - 3, W, HH + 3), fill=GOLD + (255,)))
    if s < 0.35:
        C.overlay(im, (255, 255, 255, int(255 * (1 - s / 0.35))))        # the flash carries over from the hook
    return im, ex


# ================================================================ 3  HOME: the kitchen, and dad through the window
S3D = 7.2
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
        bsp, _ = figure_c(st, cam, boy, 0.0, HERO_B if False else HERO_O, "happy" if u < 2.2 else "sad", KH, floor_y=0.0)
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
    cap(st, cam, PL.full_s(dad, 0.0, 1.0), (84, 72, 64))
    d = ImageDraw.Draw(st)
    for sd in ("fl", "fr"):          # the cloth wrapped around his broken sandals
        a_, b_ = cam.pt(q[sd]), cam.pt(q["t" + sd[1]])
        line(d, [a_, b_], (236, 232, 214, 255), 6 * cam.scale_at(q[sd]) + 2)
    # the boy at the window, seen from behind
    boy = loop_s(IDLE, 0.3, 2.5, u, 215, 170, math.pi / 2, KH)
    bsp, _ = figure_c(st, cam, boy, math.pi / 2, tint_o(HERO_O, 0.62), "sad", KH, floor_y=0.0)
    return {"bsp": bsp, "msp": sp, "cam": cam}


def tint_o(o, k):
    o2 = dict(o)
    for key in ("top", "pants", "shoe", "skin", "hair"):
        o2[key] = tuple(int(c * k) for c in o[key])
    return o2


def s3(s):
    im, ex = C.panel(W, H, s, lambda st, w, h: s3_draw(st, w, h, s), warm=0.25)
    say_overlay(im, s, 0.7, 2.4, "AREN'T YOU EATING?", ex["bsp"], 40, -120, 40)
    say_overlay(im, s, 2.5, 4.5, "I'M NOT HUNGRY. YOU NEED ENERGY TO TRAIN.", ex["msp"], -120, -130, 34)
    if 3.2 <= s < 4.2:
        mp = ex["msp"]["head"]
        a = smooth(prog(s, 3.2, 3.5)) * (1 - smooth(prog(s, 3.9, 4.2)))
        tag_text(im, mp[0] - 10, mp[1] + 260, "*grumble*", (250, 236, 214), a, 36)
    narr(im, s, S3_CUT + 0.3, S3D, "DAD WALKED TO WORK", "SO HE COULD HAVE SHOES.", 300, 60, 52)
    if s < 0.3:
        C.overlay(im, (0, 0, 0, int(255 * (1 - s / 0.3))))
    return im, ex


# ================================================================ timeline, sound, render
SCENES = [(s1, S1D), (s2, S2D), (s3, S3D), (s4, S4D), (s5, S5D)]
SEG_T = []
_t = 0.0
for _f, _d in SCENES:
    SEG_T.append(_t)
    _t += _d
VDUR = _t
NF = int(round(VDUR * FPS))


def frame(t):
    for i, ((f, dur), t0) in enumerate(zip(SCENES, SEG_T)):
        if t < t0 + dur or i == len(SCENES) - 1:
            u = t - t0
            im, _ = f(u)
            if u < 0.2 and i in (3,):
                C.overlay(im, (0, 0, 0, int(255 * (1 - u / 0.2))))
            if i == 2 and u > dur - 0.15:
                C.overlay(im, (0, 0, 0, int(255 * (u - (dur - 0.15)) / 0.15)))
            return np.asarray(brand.tag(im).convert("RGB"))


def render(i):
    return frame(i / FPS).tobytes()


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
    t_hush = T[4] + 0.9
    t_win = T[4] + T_FIN
    # music: drums for the race, a soft piano for the memory, drums again, then the warm theme at the win
    put(out, track("Undaunted.mp3", 60.0, T[1] + 0.6), 0.0, 0.7, fin=0.3, fout=0.6)
    put(out, track("Touching Moments Four - Melody.mp3", 4.0, T[3] - T[1] + 0.4), T[1] - 0.1, 1.7, fin=0.4, fout=0.6)
    put(out, track("Undaunted.mp3", 110.0, t_hush - T[3] + 0.3), T[3] - 0.1, 0.7, fin=0.3, fout=0.4)
    put(out, track("Reunited.mp3", 26.0, VDUR - t_win + 0.6), t_win - 0.2, 0.95, fin=0.3, fout=1.4)
    # ambience: rain + the crowd; the crowd goes silent while he is down
    bed(0.0, T[1], 0.28, 1500, 9000, 1)
    bed(0.0, T[1], 0.18, 300, 1500, 2)
    bed(T[1], T[2], 0.06, 4000, 9000, 3)
    bed(T[2], T[3], 0.12, 100, 700, 4)
    bed(T[3], T[4] + 0.9, 0.3, 1500, 9000, 5)
    bed(T[3], T[4] + 0.9, 0.2, 300, 1500, 6)
    bed(T[4] + 0.9, T[4] + T_UP_END, 0.22, 1500, 9000, 7)
    bed(T[4] + T_UP_END, VDUR, 0.45, 300, 3000, 8)           # the roar
    # footsteps on the wet track, the trip, the heartbeat while he is down
    for k in range(10):
        burst(T[0] + 0.4 + 0.27 * k, 0.1, 80, 1200, 0.45, 20 + k)
    for k in range(10):
        burst(T[3] + 0.3 + 0.27 * k, 0.1, 80, 1200, 0.45, 40 + k)
    burst(T[4] + T_FALL + 0.45, 0.35, 40, 900, 1.0, 61)
    for k in range(6):
        for dt, g in ((0.0, 1.0), (0.22, 0.65)):
            mix_in(out, tone(55, 0.18, (1, 0.5), a=0.003, d=0.15), T[4] + 1.2 + 0.6 * k + dt, g, 0.0)
    for k in range(8):
        burst(T[4] + T_UP_END + 0.05 + 0.15 * k, 0.1, 80, 1200, 0.5, 70 + k)
    for f_, dt in ((523, 0.0), (659, 0.08), (784, 0.16), (1046, 0.26)):
        mix_in(out, tone(f_, 1.8, (1, 0.4), a=0.005, d=1.4) * 0.22, t_win + dt, 0.5, 0.0)
    # the training montage: treadmill, buckets, the stomach; the kitchen
    for k in range(14):
        burst(T[1] + 0.2 + 0.45 * k, 0.1, 100, 1500, 0.3, 90 + k)
    burst(T[2] + 3.4, 0.8, 60, 200, 0.5, 120)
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
                          "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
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
