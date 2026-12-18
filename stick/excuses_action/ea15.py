#!/usr/bin/env python3
"""DAY 47 (front-view cut) - the gym shots are filmed FROM THE FRONT like the reference: characters facing the camera, a bar across the frame with its
plates on both sides, medium shots, close shots. A new front-view rig (fchar) draws them; the scenes that are not in the gym (the face, the alarm, the
plate, the rain walk, the notebook, the golden door) are the ones from ea14.

  python3 ea15.py stills [t ...]  |  python3 ea15.py render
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
import ea14
from ea import (W, H, FPS, HERE, RED, CREAM, SAND, clamp, prog, smoothstep, ease_out_cubic, lerp, hn, radial, col, text, rrect, capsule, disc, ik2, THIGH, SHIN, UPPER, FORE)
from ea14 import (gym_bg, begin, contact_shadow, girl, sweat, PLATES, HOODIE, SHORTS, TANK_BLACK, TANK_RED, SKIN_ALPHA, bulk_hero, T_S1, T_FACE, T_BED, T_PLATE, T_RAIN,
                  T_GARAGE, T_BOOK, T_MONT, T_TRANS, T_DOOR, T_FIN, DUR, NF)
from ea4 import pw_keys

QA = "qa15"
OUT_NAME = "day47_front_60fps.mp4"
WHITE_SKIN = (245, 246, 250)
INKC = (20, 18, 26)


# ===================================================================================================== the front-view character
def fface(ctx, H_, R, expr, t, k=1.0):
    hx, hy = H_
    s = R / 14.0
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*col(INKC))
    ctx.set_line_width(1.9 * s)
    ex = 5.6 * s
    ey = hy - 1.2 * s
    my = hy + 7.2 * s

    def eyes(r=1.7):
        for sg in (-1, 1):
            ctx.arc(hx + sg * ex, ey, r * s, 0, 2 * math.pi)
            ctx.fill()
    if expr == "neutral":
        eyes()
        ctx.move_to(hx - 3 * s, my)
        ctx.line_to(hx + 3 * s, my)
        ctx.stroke()
    elif expr == "sad":
        eyes()
        for sg in (-1, 1):
            ctx.move_to(hx + sg * (ex + 3.4 * s), ey - 3.5 * s)
            ctx.line_to(hx + sg * (ex - 2.6 * s), ey - 6.6 * s)
        ctx.stroke()
        ctx.arc(hx, my + 4 * s, 3.6 * s, math.radians(210), math.radians(330))
        ctx.stroke()
    elif expr == "angry":
        eyes()
        for sg in (-1, 1):
            ctx.move_to(hx + sg * (ex + 3.4 * s), ey - 7 * s)
            ctx.line_to(hx + sg * (ex - 2.8 * s), ey - 3.2 * s)
        ctx.move_to(hx - 3.5 * s, my)
        ctx.line_to(hx + 3.5 * s, my)
        ctx.stroke()
    elif expr == "strain":
        for sg in (-1, 1):
            ctx.move_to(hx + sg * (ex + 2.4 * s), ey - 2.6 * s)
            ctx.line_to(hx + sg * (ex - 1.8 * s), ey)
            ctx.line_to(hx + sg * (ex + 2.4 * s), ey + 2.6 * s)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.rectangle(hx - 4.6 * s, my - 1.8 * s, 9.2 * s, 4.6 * s)
        ctx.fill()
        ctx.set_source_rgba(*col(INKC))
        ctx.rectangle(hx - 4.6 * s, my - 1.8 * s, 9.2 * s, 4.6 * s)
        ctx.stroke()
        ctx.move_to(hx, my - 1.8 * s)
        ctx.line_to(hx, my + 2.8 * s)
        ctx.stroke()
    elif expr == "laugh":
        for sg in (-1, 1):
            ctx.arc(hx + sg * ex, ey + 1.6 * s, 2.6 * s, math.radians(200), math.radians(340))
            ctx.stroke()
        ctx.arc(hx, my - 1.4 * s, 5.0 * s, 0, math.pi)
        ctx.close_path()
        ctx.fill()
    elif expr == "smug":
        eyes(1.4)
        for sg in (-1, 1):
            ctx.move_to(hx + sg * ex - 3 * s, ey - 2.8 * s)
            ctx.line_to(hx + sg * ex + 3 * s, ey - 2.8 * s)
        ctx.move_to(hx - 4 * s, my + 1.2 * s)
        ctx.curve_to(hx - 1.5 * s, my + 3.6 * s, hx + 2 * s, my + 3 * s, hx + 4.6 * s, my - 1.2 * s)
        ctx.stroke()
    elif expr == "shock":
        for sg in (-1, 1):
            ctx.set_source_rgba(1, 1, 1, 1)
            ctx.arc(hx + sg * ex, ey, 3.8 * s, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*col(INKC))
            ctx.arc(hx + sg * ex, ey, 3.8 * s, 0, 2 * math.pi)
            ctx.stroke()
            ctx.arc(hx + sg * ex, ey, 1.2 * s, 0, 2 * math.pi)
            ctx.fill()
            ctx.move_to(hx + sg * (ex + 3 * s), ey - 7 * s)
            ctx.line_to(hx + sg * (ex - 3 * s), ey - 7.8 * s)
        ctx.stroke()
        ctx.arc(hx, my + 1 * s, 3.0 * s, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()


def fchar(ctx, x, pel_y, t, bulk=1.0, skin=WHITE_SKIN, outfit=None, expr="neutral", fl=0.0, tilt=0.0, stance=11.0, hands=None, feet=None, scarf=False,
          headband=False, hair=False, sweat_n=0, kneeout=0.9, towel=False, shadow=True):
    """a stick figure seen from the front. hands: ('rel', (dxL, dyL), (dxR, dyR)) from the shoulders, ('abs', hl, hr), ('bar', y, spread).
    fl: forward bend (0..1): the torso shortens, the head drops and grows. returns the joints"""
    w = bulk * 1.1
    pel = (x, pel_y)
    Lt = 55.0 * math.cos(min(fl, 1.2) * 1.1)
    d = (math.sin(tilt), -math.cos(tilt))
    pdir = (math.cos(tilt), math.sin(tilt))
    N = (pel[0] + d[0] * Lt, pel[1] + d[1] * Lt)
    hs = 1.0 + 0.16 * fl
    R = 14.0 * hs
    Hc = (N[0] + d[0] * (7.0 + R), N[1] + d[1] * (7.0 + R) + fl * 12.0)
    sw = 16.5 * w
    SL = (N[0] - pdir[0] * sw, N[1] - pdir[1] * sw + 4)
    SR = (N[0] + pdir[0] * sw, N[1] + pdir[1] * sw + 4)
    hw = 8.5 * w
    PL, PR = (pel[0] - hw, pel[1]), (pel[0] + hw, pel[1])
    if feet is None:
        FL, FR = (x - stance - hw * 0.4, -3.0), (x + stance + hw * 0.4, -3.0)
    else:
        FL, FR = feet
    if hands is None:
        hands = ("rel", (-5, 52), (5, 52))
    if hands[0] == "rel":
        HL, HR = (SL[0] + hands[1][0], SL[1] + hands[1][1]), (SR[0] + hands[2][0], SR[1] + hands[2][1])
    elif hands[0] == "bar":
        HL, HR = (x - hands[2], hands[1]), (x + hands[2], hands[1])
    else:
        HL, HR = hands[1], hands[2]
    kL, aL = ik2(PL, FL, THIGH, SHIN, (-kneeout, 0.2))
    kR, aR = ik2(PR, FR, THIGH, SHIN, (kneeout, 0.2))
    eL, hL = ik2(SL, HL, UPPER, FORE, (-0.9, 0.5))
    eR, hR = ik2(SR, HR, UPPER, FORE, (0.9, 0.5))
    if shadow:
        for f_ in (FL, FR):
            contact_shadow(ctx, f_[0], 0, 26, 0.5)
    sk = skin
    # legs
    for (P_, k_, a_) in ((PL, kL, aL), (PR, kR, aR)):
        capsule(ctx, P_, k_, 7.6 * w, 5.8 * w, sk)
        capsule(ctx, k_, a_, 5.8 * w, 4.2 * w, sk)
        ctx.save()
        ctx.translate(a_[0], a_[1] + 3)
        ctx.scale(1.0, 0.52)
        disc(ctx, (0, 0), 10.5 * (0.7 + 0.3 * w), (232, 234, 242), 1.0, 2.4)
        ctx.restore()
    # torso: a tapered trapezoid with soft corners
    ww = 10.8 * w

    def torso_path(extra=0.0):
        ctx.new_path()
        ctx.move_to(SL[0] - extra, SL[1] - 3)
        ctx.curve_to(SL[0] - extra, SL[1] - 9, SR[0] + extra, SR[1] - 9, SR[0] + extra, SR[1] - 3)
        ctx.line_to(pel[0] + ww + extra * 0.5, pel[1] + 2)
        ctx.line_to(pel[0] - ww - extra * 0.5, pel[1] + 2)
        ctx.close_path()
    torso_path(2.4)
    ctx.set_source_rgba(0.05, 0.05, 0.08, 1)
    ctx.fill()
    torso_path()
    gt = cairo.LinearGradient(pel[0] - sw, N[1], pel[0] + sw, pel[1])
    gt.add_color_stop_rgb(0, *[min(1.0, c / 255 * 1.08) for c in sk])
    gt.add_color_stop_rgb(0.55, *[c / 255 for c in sk])
    gt.add_color_stop_rgb(1, *[c / 255 * 0.66 for c in sk])
    ctx.set_source(gt)
    ctx.fill()
    # arms (the upper arms swell with the bulk)
    for (S_, e_, h_) in ((SL, eL, hL), (SR, eR, hR)):
        capsule(ctx, S_, e_, 5.4 * w, 4.6 * w, sk)
        capsule(ctx, e_, h_, 4.6 * w, 3.6 * w, sk)
        disc(ctx, h_, 4.9 * w, sk, 1.0, 1.8)
    if bulk > 1.3:
        for (S_, e_) in ((SL, eL), (SR, eR)):
            disc(ctx, S_, 7.4 * w, sk, 1.0, 1.8)
            mid = ((S_[0] + e_[0]) / 2, (S_[1] + e_[1]) / 2)
            disc(ctx, mid, 6.0 * w, sk, 1.0, 1.8)
    # clothes
    if outfit:
        c = {"hoodie": HOODIE, "tank_black": TANK_BLACK, "tank_red": TANK_RED}[outfit]
        for (P_, k_) in ((PL, kL), (PR, kR)):                                          # shorts
            e2 = (lerp(P_[0], k_[0], 0.75), lerp(P_[1], k_[1], 0.75))
            capsule(ctx, P_, e2, 8.2 * w, 7.2 * w, SHORTS)
        ctx.new_path()
        ctx.move_to(pel[0] - ww - 1, pel[1] + 3)
        ctx.line_to(pel[0] + ww + 1, pel[1] + 3)
        ctx.line_to(pel[0] + ww + 2, pel[1] - 10)
        ctx.line_to(pel[0] - ww - 2, pel[1] - 10)
        ctx.close_path()
        ctx.set_source_rgb(*[v / 255 for v in SHORTS])
        ctx.fill()
        if outfit == "hoodie":
            torso_path(1.2)
            ctx.set_source_rgb(*[v / 255 for v in c])
            ctx.fill_preserve()
            ctx.set_source_rgba(0.04, 0.05, 0.1, 0.9)
            ctx.set_line_width(2.2)
            ctx.stroke()
            for (S_, e_, h_) in ((SL, eL, hL), (SR, eR, hR)):                           # sleeves
                capsule(ctx, S_, e_, 5.4 * w + 1.4, 4.8 * w + 1.2, c)
                capsule(ctx, e_, (lerp(e_[0], h_[0], 0.84), lerp(e_[1], h_[1], 0.84)), 4.8 * w + 1.2, 4.2 * w + 1.0, c)
            ctx.set_source_rgba(1, 1, 1, 0.28)                                          # pocket, drawstrings
            ctx.set_line_width(1.8)
            ctx.move_to(pel[0] - 9 * w, pel[1] - 14)
            ctx.line_to(pel[0] + 9 * w, pel[1] - 14)
            ctx.stroke()
            ctx.move_to(N[0] - 3, N[1] + 6)
            ctx.line_to(N[0] - 3, N[1] + 22)
            ctx.move_to(N[0] + 3, N[1] + 6)
            ctx.line_to(N[0] + 3, N[1] + 22)
            ctx.stroke()
            ctx.set_source_rgb(*[v / 255 * 0.88 for v in c])                             # the hood around the neck
            ctx.arc(N[0], N[1] + 1, 11.5 * (0.8 + 0.2 * w), 0, math.pi)
            ctx.fill()
        else:
            ctx.new_path()                                                               # a tank top: straps, a deep neckline
            ctx.move_to(SL[0] + 2, SL[1] - 2)
            ctx.line_to(SL[0] + 11, SL[1] - 4)
            ctx.line_to(pel[0] - 2, pel[1] - 18)
            ctx.line_to(pel[0] - ww + 1, pel[1] - 4)
            ctx.close_path()
            ctx.set_source_rgb(*[v / 255 for v in c])
            ctx.fill()
            ctx.new_path()
            ctx.move_to(SR[0] - 2, SR[1] - 2)
            ctx.line_to(SR[0] - 11, SR[1] - 4)
            ctx.line_to(pel[0] + 2, pel[1] - 18)
            ctx.line_to(pel[0] + ww - 1, pel[1] - 4)
            ctx.close_path()
            ctx.fill()
            ctx.new_path()
            ctx.move_to(SL[0] + 2, SL[1] - 2)
            ctx.line_to(SR[0] - 2, SR[1] - 2)
            ctx.line_to(pel[0] + ww - 1, pel[1] - 2)
            ctx.line_to(pel[0] - ww + 1, pel[1] - 2)
            ctx.close_path()
            ctx.set_source_rgb(*[v / 255 for v in c])
            ctx.fill()
            ctx.set_source_rgba(*col(sk))                                                # the neckline in skin colour
            ctx.new_path()
            ctx.move_to(N[0] - 12 * w * 0.8, SL[1] - 2)
            ctx.line_to(N[0] + 12 * w * 0.8, SL[1] - 2)
            ctx.line_to(N[0], N[1] + 22 + 4 * w)
            ctx.close_path()
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.30)                                           # the chest and abs read through the cloth and the skin
            ctx.set_line_width(1.8)
            ctx.move_to(N[0], N[1] + 18)
            ctx.line_to(N[0], pel[1] - 4)
            ctx.stroke()
    else:
        if bulk > 1.4:                                                                    # bare chest
            ctx.set_source_rgba(0, 0, 0, 0.30)
            ctx.set_line_width(1.8)
            ctx.move_to(N[0], N[1] + 8)
            ctx.line_to(N[0], pel[1] - 4)
            ctx.stroke()
    # neck and head
    capsule(ctx, N, (N[0] + d[0] * 9, N[1] + d[1] * 9), 4.6 * w, 4.2 * w, sk)
    disc(ctx, Hc, R, sk, 1.0, 2.4)
    ctx.save()
    ctx.new_path()
    ctx.arc(Hc[0], Hc[1], R, 0, 2 * math.pi)
    ctx.clip()
    g = cairo.LinearGradient(Hc[0] - R, Hc[1] - R, Hc[0] + R, Hc[1] + R)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.22)
    g.add_color_stop_rgba(0.5, 0, 0, 0, 0.0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.40)
    ctx.set_source(g)
    ctx.paint()
    ctx.restore()
    if hair:
        ctx.set_source_rgb(0.05, 0.04, 0.05)
        ctx.new_path()
        ctx.arc(Hc[0], Hc[1] - 1, R + 1.2, math.radians(190), math.radians(350))
        ctx.close_path()
        ctx.fill()
    if headband:
        ctx.set_source_rgb(0.86, 0.14, 0.18)
        ctx.set_line_width(5.0 * hs)
        ctx.arc(Hc[0], Hc[1] + 1, R - 1.5, math.radians(196), math.radians(344))
        ctx.stroke()
        ctx.set_line_width(3.2 * hs)
        ctx.move_to(Hc[0] + R - 2, Hc[1] - 4)
        ctx.line_to(Hc[0] + R + 9, Hc[1] + 2 + 2 * math.sin(t * 6))
        ctx.move_to(Hc[0] + R - 2, Hc[1] - 4)
        ctx.line_to(Hc[0] + R + 7, Hc[1] - 6 + 2 * math.sin(t * 6 + 1))
        ctx.stroke()
    fface(ctx, Hc, R, expr, t)
    if scarf:
        sc = (226, 50, 52)
        base = [(N[0] + 1, N[1] + 4)]
        for i in range(1, 7):
            f = i / 6.0
            base.append((N[0] + 6 + 8 * f + 3 * math.sin(t * 5 - i), N[1] + 4 + 46 * f))
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(len(base) - 1):
            wd = 9.5 - 1.1 * i
            ctx.set_source_rgba(0.05, 0.02, 0.03, 1.0)
            ctx.set_line_width(wd + 2.4)
            ctx.move_to(*base[i])
            ctx.line_to(*base[i + 1])
            ctx.stroke()
            ctx.set_source_rgba(*col(sc))
            ctx.set_line_width(wd)
            ctx.move_to(*base[i])
            ctx.line_to(*base[i + 1])
            ctx.stroke()
        disc(ctx, (N[0] - 1, N[1] + 3), 7.0, sc, 1.0, 1.8)
        disc(ctx, (N[0] + 6, N[1] + 5), 5.2, sc, 1.0, 1.6)
    if towel:
        ctx.save()
        ctx.translate(SR[0] - 6, SR[1] - 4)
        ctx.rotate(0.22)
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        rrect(ctx, -8, -2, 18, 44, 4)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.05, 0.05, 0.1, 0.85)
        ctx.set_line_width(2)
        ctx.stroke()
        ctx.restore()
    if sweat_n:
        sweat(ctx, Hc, t, sweat_n, hs)
    return dict(head=Hc, N=N, hands=(hL, hR), SL=SL, SR=SR, pel=pel, R=R)


def fbar(ctx, cx, y, half, R, n, t, tilt=0.0, shake=0.0, plates=PLATES, hands=None):
    """a barbell seen from the front: the bar across the frame, the plates standing on both ends"""
    sx = shake * math.sin(t * 60.0)
    sy = shake * math.cos(t * 55.0)
    c = math.cos(tilt)
    s_ = math.sin(tilt)
    ax, ay = cx - half * c + sx, y - half * s_ + sy
    bx, by = cx + half * c + sx, y + half * s_ + sy
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.12, 0.13, 0.16)
    ctx.set_line_width(8.2)
    ctx.move_to(ax, ay)
    ctx.line_to(bx, by)
    ctx.stroke()
    ctx.set_source_rgb(*[v / 255 for v in (176, 182, 192)])
    ctx.set_line_width(5.0)
    ctx.move_to(ax, ay)
    ctx.line_to(bx, by)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.35)
    ctx.set_line_width(1.6)
    ctx.move_to(ax, ay - 1.4)
    ctx.line_to(bx, by - 1.4)
    ctx.stroke()
    for sg, (px, py) in ((-1, (ax, ay)), (1, (bx, by))):
        for i in range(n):
            cc = plates[i % len(plates)]
            off = (6.0 + i * 13.0) * sg
            hh = R * (1.0 - 0.07 * i)
            ctx.save()
            ctx.translate(px + off * c - 0, py + off * s_)
            ctx.set_source_rgb(*[v / 255 for v in cc])
            rrect(ctx, -6.0, -hh, 12.0, 2 * hh, 4.5)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.05, 0.05, 0.08, 1)
            ctx.set_line_width(2.3)
            ctx.stroke()
            ctx.set_source_rgba(1, 1, 1, 0.30)
            ctx.rectangle(-4.0, -hh + 4, 2.4, 2 * hh - 8)
            ctx.fill()
            ctx.restore()
        ctx.set_source_rgb(0.62, 0.65, 0.72)
        ctx.rectangle(px + (-4 if sg > 0 else -9) + 0, py - 4, 6, 8)
        ctx.fill()
    if hands:
        for hnd in hands:
            disc(ctx, hnd, 5.4, (245, 246, 250), 1.0, 1.8)


# ===================================================================================================== poses on the bar (front)

def gym_bg2(ctx, t, cam, **kw):
    """ea14 gym + the reference's hex ceiling lights and soft spot cones (screen space)"""
    ea14.gym_bg(ctx, t, cam, **kw)
    dim = kw.get("dim", 1.0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for cxs in (300.0, 600.0, 900.0):
        g = cairo.LinearGradient(0, 150, 0, 1300)
        g.add_color_stop_rgba(0, 0.75, 0.88, 1.0, 0.20 * dim)
        g.add_color_stop_rgba(1, 0.75, 0.88, 1.0, 0.0)
        ctx.set_source(g)
        ctx.move_to(cxs - 38, 150)
        ctx.line_to(cxs + 38, 150)
        ctx.line_to(cxs + 250, 1300)
        ctx.line_to(cxs - 250, 1300)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(0.85, 0.93, 1.0, 0.85 * dim)
        ctx.set_line_width(3)
        for r_, c_ in ((0, 0), (1, 0), (0, 1), (1, 1), (0, 2)):                          # a hex cluster
            hx = cxs + (c_ - 1) * 40 + (r_ * 20) - 10
            hy = 176 + r_ * 35
            for k in range(6):
                a = math.pi / 3 * k
                (ctx.move_to if k == 0 else ctx.line_to)(hx + 20 * math.cos(a), hy + 20 * math.sin(a))
            ctx.close_path()
            ctx.stroke()
    ctx.restore()


def ha_pops(ctx, tl, XA, G1):
    """HA HA HA bursts over the laughers so the mocking reads from the first second"""
    for i, (hx, hy, ph) in enumerate(((XA - 20, -236.0, 0.0), (G1 - 44, -200.0, 0.45), (G1 + 26, -186.0, 0.8))):
        u = ((tl * 2.2 + ph) % 1.0)
        a = min(1.0, u * 6.0) * (1.0 - smoothstep((u - 0.7) / 0.3))
        sz = 24.0 * (1.0 + 0.35 * math.exp(-u * 8.0))
        rot = (-0.12, 0.1, -0.08)[i]
        ctx.save()
        ctx.translate(hx, hy - 18.0 * u)
        ctx.rotate(rot)
        ea.text(ctx, "HA HA HA" if i % 2 == 0 else "HA HA", 0, 0, sz, (255, 226, 120), a, "c", True, "cond", 1.0)
        ctx.restore()

def deadlift(x, u, bulk, spread, fl_lo=0.95):
    return dict(pel_y=lerp(-50.0, -76.0, u), fl=lerp(fl_lo, 0.04, u), y_bar=lerp(-24.0, -76.0, u), stance=lerp(14.0, 11.0, u))


def f_beginner(ctx, tl, X):
    B = bulk_hero(tl)
    if tl < 2.7:
        keys = [(0.0, 0.0), (0.25, 0.08), (0.9, 0.40), (1.3, 0.38), (1.55, 0.0), (1.95, 0.0), (2.2, 0.30), (2.6, 0.0)]
        u = pw_keys(keys, tl)
        dl = deadlift(X, u, B, 30.0)
        sh = 1.6 * math.sin(tl * 55.0) if u > 0.2 else 0.0
        info_before = None
        fb = fchar(ctx, X + sh, dl["pel_y"], tl, B, WHITE_SKIN, "hoodie", "strain" if u > 0.15 else "sad", fl=dl["fl"], stance=dl["stance"], hands=("bar", dl["y_bar"], 30.0),
                   scarf=True, sweat_n=3)
        fbar(ctx, X + sh, dl["y_bar"], 64.0, 18.0, 1, tl, shake=1.0 if u > 0.2 else 0.0, hands=fb["hands"])
        return
    k = smoothstep((tl - 2.7) / 0.5)
    dl = deadlift(X, 0.0, B, 30.0)
    pel_y = lerp(dl["pel_y"], -76.0, k)
    fl = lerp(dl["fl"], 0.18, k)
    fb = fchar(ctx, X, pel_y, tl, B, WHITE_SKIN, "hoodie", "sad", fl=fl, stance=lerp(14.0, 11.0, k),
               hands=("bar", dl["y_bar"], 30.0) if k < 0.05 else ("rel", (-3, 52), (3, 52)), scarf=True, sweat_n=2, tilt=0.03 * math.sin(tl * 2))
    fbar(ctx, X, -15.0, 64.0, 18.0, 1, tl)


LAUGH_T = 1.5


def f_alpha(ctx, tl, X):
    BK = 2.0
    base = dict(bulk=BK, skin=SKIN_ALPHA, outfit="tank_red", hair=True, headband=True)
    big = dict(half=104.0, R=44.0, n=3)
    sw_ = 16.5 * BK * 1.1
    if tl < 2.3:
        if tl < LAUGH_T:
            fb = fchar(ctx, X, -76.0, tl, expr="smug", hands=("rel", (-30, 14), (30, 14)), tilt=0.0, stance=15.0, **base)
        else:
            e = smoothstep((tl - LAUGH_T) / 0.2)
            fb = fchar(ctx, X + 2.5 * e * math.sin(tl * 13.0), -76.0 + 5.0 * e * abs(math.sin(tl * 8.0)), tl, expr="laugh", hands=("rel", (lerp(-30, -70, e), lerp(14, 6, e)), (lerp(30, 18, e), lerp(14, 34, e))), tilt=0.10 * e * math.sin(tl * 13.0) - 0.04 * e, stance=15.0, **base)
        return None
    if tl < 3.3:
        u = smoothstep((tl - 2.3) / 1.0)
        dl = deadlift(X, u, BK, 52.0)
        fb = fchar(ctx, X, dl["pel_y"], tl, expr="strain", fl=dl["fl"], stance=dl["stance"] + 8, hands=("bar", dl["y_bar"], 52.0), sweat_n=0, **base)
        fbar(ctx, X, dl["y_bar"], big["half"], big["R"], big["n"], tl, hands=fb["hands"])
        return dl["y_bar"]
    if tl < 3.8:
        k = smoothstep((tl - 3.3) / 0.5)
        y_bar = lerp(-76.0, -126.0, k)
        fb = fchar(ctx, X, -76.0 + 6.0 * math.sin(k * math.pi), tl, expr="strain", fl=0.0, stance=19.0, hands=("bar", y_bar, 52.0), **base)
        fbar(ctx, X, y_bar, big["half"], big["R"], big["n"], tl, hands=fb["hands"])
        return y_bar
    if tl < 5.3:
        k = smoothstep((tl - 3.8) / 0.7)
        y_bar = lerp(-126.0, -176.0, k)
        shk = 1.6 if tl > 4.6 else 0.0
        fb = fchar(ctx, X, -76.0, tl, expr="strain", stance=17.0, hands=("bar", y_bar, 52.0), sweat_n=3, tilt=0.02 * math.sin(tl * 30.0) * (1 if tl > 4.6 else 0), **base)
        fbar(ctx, X, y_bar, big["half"], big["R"], big["n"], tl, shake=shk, hands=fb["hands"])
        return y_bar
    if tl < 5.9:
        k = smoothstep((tl - 5.3) / 0.6)
        y_bar = lerp(-176.0, -24.0, ease_out_cubic(k) if False else k * k)
        fb = fchar(ctx, X, lerp(-76.0, -52.0, k), tl, expr="smug", fl=0.5 * k, stance=15.0, hands=("bar", y_bar, 52.0), **base)
        fbar(ctx, X, y_bar, big["half"], big["R"], big["n"], tl, hands=fb["hands"])
        return y_bar
    fb = fchar(ctx, X, -76.0 + 3 * math.sin(tl * 5), tl, expr="smug", stance=15.0, hands=("rel", (-34, -34), (34, -34)), **base)
    fbar(ctx, X, -24.0, big["half"], big["R"], big["n"], tl) if False else None
    ctx.save()
    fbar(ctx, X - 230.0, -24.0, big["half"], big["R"], big["n"], tl)
    ctx.restore()
    return None


def f_scene1(ctx, tl):
    XB, XA, G1, G2 = -112.0, 38.0, 128.0, 184.0
    z = 2.55 + 0.35 * smoothstep(tl / 5.5) - 0.30 * smoothstep((tl - 5.5) / 1.6)
    cx = lerp(12.0, 42.0, smoothstep((tl - 2.2) / 1.6))
    cx = lerp(cx, 14.0, smoothstep((tl - 5.6) / 1.4))
    cam = (cx, -190.0, z)
    gym_bg2(ctx, tl, cam)
    begin(ctx, cam)
    if 5.7 < tl < 6.3:                                                                  # the bar hits the floor
        e = math.exp(-(tl - 5.7) * 10.0)
        ctx.translate(2.5 * e * math.sin(tl * 80), 3.0 * e * math.cos(tl * 70))
    f_beginner(ctx, tl, XB)
    f_alpha(ctx, tl, XA)
    if LAUGH_T < tl < 3.2:
        ha_pops(ctx, tl - LAUGH_T + 0.25, XA, G1)
    gx = G1 if tl < 5.9 else G1 - 22.0 * smoothstep((tl - 5.9) / 0.6)
    contact_shadow(ctx, gx, 0, 34)
    contact_shadow(ctx, gx + 58, 0, 34)
    girl(ctx, gx, 0, 1.0, tl, "a", "laugh" if tl >= LAUGH_T + 0.1 else "watch")
    girl(ctx, gx + 58, 0, 0.98, tl, "b", "laugh" if tl >= LAUGH_T + 0.25 else "watch")
    if 5.7 < tl < 6.1:
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (XA - 230.0 * 0 + 0, -10), 160, (255, 235, 200), 0.35 * (1 - (tl - 5.7) / 0.4))
        ctx.restore()
    ctx.restore()


# ===================================================================================================== garage, montage, change, the finale (front)
def f_garage(ctx, tl):
    cam = (0.0, -190.0, 2.6)
    ea14.scene_garage_bg(ctx, tl, cam) if hasattr(ea14, "scene_garage_bg") else None
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, 0.07, 0.07, 0.09)
    g.add_color_stop_rgb(1, 0.03, 0.03, 0.05)
    ctx.set_source(g)
    ctx.paint()
    begin(ctx, cam)
    ctx.set_source_rgba(1, 1, 1, 0.04)
    ctx.set_line_width(2)
    for yy in range(-800, 0, 90):
        ctx.move_to(-600, yy)
        ctx.line_to(600, yy)
        ctx.stroke()
        for xx in range(-600 + (yy // 90 % 2) * 90, 600, 180):
            ctx.move_to(xx, yy)
            ctx.line_to(xx, yy + 90)
            ctx.stroke()
    ctx.set_source_rgb(0.04, 0.045, 0.07)
    ctx.rectangle(150, -560, 200, 190)
    ctx.fill()
    ctx.set_source_rgba(0.7, 0.9, 1.0, 0.6)
    ctx.set_line_width(2)
    for q in range(18):
        ph = (tl * 2.2 + hn(q)) % 1.0
        x = 156 + hn(q + 5) * 188
        ctx.move_to(x, -556 + ph * 180)
        ctx.line_to(x - 4, -540 + ph * 180)
        ctx.stroke()
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    ctx.set_line_width(6)
    ctx.rectangle(150, -560, 200, 190)
    ctx.stroke()
    ctx.set_source_rgb(0.12, 0.12, 0.14)
    ctx.rectangle(-700, 0, 1400, 600)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.22)
    ctx.set_line_width(2.4)
    ctx.move_to(-700, 0)
    ctx.line_to(700, 0)
    ctx.stroke()
    bar_y = -232.0
    ctx.set_source_rgb(0.30, 0.32, 0.38)
    for bx in (-110.0, 110.0):
        ctx.rectangle(bx - 7, bar_y, 14, -bar_y)
        ctx.fill()
    ctx.set_source_rgb(0.62, 0.65, 0.72)
    ctx.set_line_width(10)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-116, bar_y)
    ctx.line_to(116, bar_y)
    ctx.stroke()
    sway = 0.12 * math.sin(tl * 2.0)
    bx0, by0 = 20.0, -760.0
    bx1, by1 = bx0 + 140 * math.sin(sway), by0 + 140 * math.cos(sway)
    ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
    ctx.set_line_width(3)
    ctx.move_to(bx0, by0)
    ctx.line_to(bx1, by1)
    ctx.stroke()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (bx1, by1 + 16), 420, (255, 190, 110), 0.34)
    ctx.restore()
    disc(ctx, (bx1, by1 + 14), 13, (255, 232, 170), 1.0, 2)
    reps = 5
    per = 2.2 / reps
    ph = (tl % per) / per
    u = smoothstep(ph * 2.0) if ph < 0.5 else 1.0 - smoothstep((ph - 0.5) * 2.0)
    B = 0.82
    # hanging on the bar from the front: arms straight at the bottom, the chin over the bar at the top
    sw_ = 16.5 * B * 1.1
    n_y = bar_y + 58.0 - 40.0 * u
    Lt = 55.0
    pel_y = n_y + Lt - 4
    fb = fchar(ctx, 0.0, pel_y, tl, B, WHITE_SKIN, "hoodie", "strain" if u > 0.4 else "angry", fl=0.0, stance=7.0 - 2 * u,
               hands=("abs", (-36.0, bar_y), (36.0, bar_y)), feet=((-9.0, pel_y + 62 - 14 * u), (9.0, pel_y + 66 - 14 * u)), scarf=True, sweat_n=4, shadow=False)
    ctx.set_source_rgb(0.62, 0.65, 0.72)
    for hnd in fb["hands"]:
        disc(ctx, hnd, 5.4, WHITE_SKIN, 1.0, 1.8)
    n = min(reps, int(tl / per))
    for i in range(n):
        gx = -420 + (i % 5) * 26
        ctx.set_source_rgba(1.0, 0.9, 0.75, 0.9)
        ctx.set_line_width(5)
        ctx.move_to(gx, -470)
        ctx.line_to(gx, -420)
        ctx.stroke()
    ctx.restore()


def f_montage(ctx, tl):
    t = T_MONT + tl
    blue = smoothstep((tl - 0.0) / 1.8) * (1 - smoothstep((tl - 2.2) / 1.5))
    warm = smoothstep((tl - 2.0) / 1.5)
    B = bulk_hero(t)
    if tl < 0.45:
        ea14.scene_montage(ctx, tl)
        return
    cam = (0.0, -190.0, 2.8)
    gym_bg2(ctx, t, cam, blue=blue, warm=warm, dim=0.8)
    begin(ctx, cam)
    X = 0.0
    out = "hoodie"
    if tl < 2.1:                                                                        # squats, from the front
        u = ea14.rep_u(tl - 0.45, 0.55)
        pel_y = lerp(-34.0, -76.0, u)
        n_y_est = pel_y - 55.0 * math.cos(lerp(0.5, 0.0, u) * 1.1)
        stance = lerp(30.0, 12.0, u)
        fb = fchar(ctx, X, pel_y, t, B, WHITE_SKIN, out, "strain" if u < 0.5 else "angry", fl=lerp(0.5, 0.0, u), stance=stance, kneeout=lerp(1.9, 0.5, u),
                   hands=("rel", (-30, -2), (30, -2)), scarf=True, sweat_n=4)
        y_b = fb["SL"][1] - 4
        fbar(ctx, X, y_b, 96.0, 34.0, 3, t, hands=fb["hands"])
    elif tl < 3.6:
        u = ea14.rep_u(tl - 2.1, 0.5)
        dl = deadlift(X, u, B, 36.0)
        fb = fchar(ctx, X, dl["pel_y"], t, B, WHITE_SKIN, out, "strain" if u < 0.6 else "angry", fl=dl["fl"], stance=dl["stance"] + 4, hands=("bar", dl["y_bar"], 36.0), scarf=True, sweat_n=4)
        fbar(ctx, X, dl["y_bar"], 96.0, 38.0, 3, t, hands=fb["hands"])
    else:
        fchar(ctx, X, -76.0, t, B, WHITE_SKIN, out, "angry", scarf=True, stance=12.0)
    ctx.restore()


def f_trans(ctx, tl):
    t = T_TRANS + tl
    cam = (0.0, -190.0, 2.8)
    k_ring = prog(tl, 0.9, 1.6)
    gym_bg2(ctx, t, cam, blue=0.5, warm=0.6, dim=0.7)
    begin(ctx, cam)
    B = bulk_hero(t)
    outfit = "hoodie" if tl < 0.95 else "tank_black"
    shake = 5.0 * math.exp(-(tl - 0.95) * 5.0) if tl > 0.95 else 0.0
    ctx.translate(shake * math.sin(tl * 70), shake * math.cos(tl * 60))
    hands = ("rel", (-5, 52), (5, 52)) if tl < 1.2 else ("rel", (-40, -26), (40, -26))
    fb = fchar(ctx, 0.0, -76.0, t, B, WHITE_SKIN, outfit, "neutral" if tl < 0.9 else "angry", scarf=True, stance=12.0 + 6 * smoothstep((tl - 1.0) / 0.4), hands=hands)
    if 0.95 <= tl < 2.2:
        hd = fb["N"]
        for i in range(3):
            kk = clamp(k_ring - 0.12 * i)
            if 0 < kk < 1:
                ctx.set_source_rgba(1.0, 0.9, 0.55, 0.9 * (1 - kk))
                ctx.set_line_width(10 * (1 - kk) + 2)
                ctx.arc(hd[0], hd[1] + 24, 20 + 520 * kk, 0, 2 * math.pi)
                ctx.stroke()
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, (hd[0], hd[1] + 24), 330, (255, 220, 140), 0.5 * (1 - clamp((tl - 0.95) / 0.5)))
        ctx.restore()
        for q in range(18):
            age = tl - 0.95
            vx = (hn(q) - 0.5) * 520
            vy = -120 - 360 * hn(q + 4)
            px_, py_ = hd[0] + vx * age, hd[1] + 20 + vy * age + 0.5 * 1100 * age * age
            ctx.save()
            ctx.translate(px_, py_)
            ctx.rotate(age * (5 + 8 * hn(q + 2)))
            ctx.set_source_rgba(*col(HOODIE, max(0.0, 1.0 - age * 0.8)))
            ctx.rectangle(-9, -6, 18, 12)
            ctx.fill()
            ctx.restore()
    ctx.restore()
    if 0.9 < tl < 1.1:
        ctx.set_source_rgba(1, 1, 1, 0.42 * (1 - abs(tl - 1.0) / 0.1))
        ctx.paint()


def f_final(ctx, tl):
    t = T_FIN + tl
    XH, XA, G1, G2 = -128.0, 62.0, 166.0, 218.0
    cx = lerp(-14.0, 22.0, smoothstep(tl / 4.0))
    z = 2.28 + 0.12 * smoothstep((tl - 3.0) / 3.0)
    cam = (cx, -190.0, z)
    gym_bg(ctx, t, cam)
    begin(ctx, cam)
    B = 1.95
    ENTER = 1.5
    # the big guy with his shaker, then the shock
    shock = smoothstep((tl - 1.4) / 0.25)
    drop_t = 4.6
    holding = tl < drop_t
    hands = ("rel", (-34, -34), (34, -34)) if tl < 1.4 else ("rel", (-30, -46), (30, -46))
    if holding and tl >= 1.4:
        hands = ("rel", (-30, -46), (36, -50))
    fa = fchar(ctx, XA, -76.0, t, 2.0, SKIN_ALPHA, "tank_red", "smug" if tl < 1.4 else "shock", hair=True, headband=True, stance=15.0 + 3 * shock, hands=hands,
               tilt=-0.05 * shock)
    if holding:
        hr = fa["hands"][1]
        sx_, sy_ = hr[0] + 2, hr[1] - 14
        ctx.save()
        ctx.translate(sx_, sy_)
        ctx.set_source_rgb(0.2, 0.55, 0.95)
        rrect(ctx, -9, -18, 18, 36, 5)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.02, 0.03, 0.08, 1)
        ctx.set_line_width(2.4)
        ctx.stroke()
        ctx.set_source_rgb(0.95, 0.95, 0.98)
        ctx.rectangle(-9, -24, 18, 8)
        ctx.fill()
        ctx.restore()
    else:
        age = tl - drop_t
        sy_ = min(-14.0, fa["hands"][1][1] - 14 + 0.5 * 1500 * age * age)
        ctx.save()
        ctx.translate(XA + 40.0, sy_)
        ctx.rotate(age * 5 if sy_ < -14.0 else 1.35)
        ctx.set_source_rgb(0.2, 0.55, 0.95)
        rrect(ctx, -9, -18, 18, 36, 5)
        ctx.fill()
        ctx.restore()
        if tl >= drop_t + 0.42:
            a2 = tl - drop_t - 0.42
            ctx.set_source_rgba(0.85, 0.9, 1.0, 0.75 * (1 - clamp(a2 / 1.2)))
            ctx.save()
            ctx.translate(XA + 44.0, 0)
            ctx.scale(1.0, 0.2)
            ctx.arc(0, 0, 30 + 60 * clamp(a2 / 0.5), 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
    mood = "shock" if tl > 1.5 else "laugh"
    contact_shadow(ctx, G1, 0, 34)
    contact_shadow(ctx, G2, 0, 34)
    girl(ctx, G1, 0, 1.0, t, "a", mood, phone=tl < 1.7)
    girl(ctx, G2, 0, 0.98, t, "b", mood, phone=tl < 1.7)
    # the hero
    big = dict(half=90.0, R=44.0, n=3)
    if tl < ENTER:
        x = lerp(-470.0, XH, smoothstep(tl / ENTER))
        step = math.sin(tl * 9.0)
        feet = ((x - 14.0, -3.0 - 10.0 * max(0.0, step)), (x + 14.0, -3.0 - 10.0 * max(0.0, -step)))
        fchar(ctx, x, -76.0 + 3.0 * abs(step), t, B, WHITE_SKIN, "tank_black", "neutral", scarf=True, towel=True, feet=feet, tilt=0.03 * step, hands=("rel", (-8, 52 - 8 * step), (8, 52 + 8 * step)))
        fbar(ctx, XH, -24.0, big["half"], big["R"], big["n"], t)
        return_ctx = None
    else:
        to = tl - ENTER
        slow = 0.38
        tt = to if to < 0.8 else 0.8 + (to - 0.8) * slow
        if tt < 0.8:
            u = 0.0
            fb = fchar(ctx, XH, lerp(-76.0, -50.0, smoothstep(tt / 0.8)), t, B, WHITE_SKIN, "tank_black", "neutral", fl=lerp(0.0, 0.95, smoothstep(tt / 0.8)), scarf=True, towel=True,
                       stance=lerp(12.0, 14.0, smoothstep(tt / 0.8)), hands=("bar", -24.0, 52.0))
            fbar(ctx, XH, -24.0, big["half"], big["R"], big["n"], t, hands=fb["hands"])
        else:
            e = tt - 0.8
            if e < 0.7:
                dl = deadlift(XH, smoothstep(e / 0.7), B, 52.0)
                y_bar, pel_y, fl_, st = dl["y_bar"], dl["pel_y"], dl["fl"], dl["stance"]
            elif e < 1.15:
                k = smoothstep((e - 0.7) / 0.45)
                y_bar, pel_y, fl_, st = lerp(-76.0, -126.0, k), -76.0, 0.0, 14.0
            elif e < 1.6:
                k = smoothstep((e - 1.15) / 0.45)
                y_bar, pel_y, fl_, st = lerp(-126.0, -178.0, k), -76.0, 0.0, 14.0
            else:
                k = smoothstep((e - 1.6) / 0.5)
                y_bar, pel_y, fl_, st = lerp(-178.0, -126.0, k), -76.0, 0.0, 14.0
            fb = fchar(ctx, XH, pel_y, t, B, WHITE_SKIN, "tank_black", "neutral" if e < 1.4 else "smug", fl=fl_, scarf=True, towel=True, stance=st, hands=("bar", y_bar, 52.0))
            fbar(ctx, XH, y_bar, big["half"], big["R"], big["n"], t, hands=fb["hands"])
            if 1.15 < e < 1.7:
                ctx.save()
                ctx.set_operator(cairo.OPERATOR_ADD)
                for i in range(14):
                    a = math.radians(-160 + i * 140 / 13)
                    gr = cairo.LinearGradient(XH, -250, XH + math.cos(a) * 700, -250 + math.sin(a) * 700)
                    gr.add_color_stop_rgba(0, 1.0, 0.92, 0.6, 0.35)
                    gr.add_color_stop_rgba(1, 1.0, 0.92, 0.6, 0.0)
                    ctx.set_source(gr)
                    ctx.move_to(XH, -250)
                    ctx.line_to(XH + math.cos(a - 0.04) * 700, -250 + math.sin(a - 0.04) * 700)
                    ctx.line_to(XH + math.cos(a + 0.04) * 700, -250 + math.sin(a + 0.04) * 700)
                    ctx.close_path()
                    ctx.fill()
                ctx.restore()
    ctx.restore()


# ===================================================================================================== wiring
SCENES = [(T_S1, T_FACE, f_scene1), (T_FACE, T_BED, ea14.scene_face), (T_BED, T_PLATE, ea14.scene_bed), (T_PLATE, T_RAIN, ea14.scene_plate), (T_RAIN, T_GARAGE, ea14.scene_rain),
          (T_GARAGE, T_BOOK, f_garage), (T_BOOK, T_MONT, ea14.scene_book), (T_MONT, T_TRANS, f_montage), (T_TRANS, T_DOOR, f_trans),
          (T_DOOR, T_FIN, ea14.scene_door), (T_FIN, DUR, f_final)]
ea14.SCENES = SCENES
ea14.QA = QA
ea14.OUT_NAME = OUT_NAME


def main():
    ea14.main()


if __name__ == "__main__":
    main()
