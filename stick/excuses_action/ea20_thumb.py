#!/usr/bin/env python3
"""thumbnails for 90 DAYS (1280x720 PNG, drawn at 1920x1080).  A: the hero with a huge A+ (rays).  B: before / after."""
import math
import os

import cairo
import cv2
import numpy as np

import ea
import ea19 as B
import ea20 as V
from ea import hn, radial, text
from ea19 import dc, draw_small, standing, seat_pose, head_in_hands

W, H = 1920, 1080
HERE = os.path.dirname(os.path.abspath(__file__))
FLOOR = 1010.0


def outlined(ctx, s, x, y, size, fill, outline=(20, 14, 30), width=14, face="cond", track=0.0, anchor="c"):
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            if dx * dx + dy * dy <= 9 and (dx or dy):
                text(ctx, s, x + dx * width / 3.0, y + dy * width / 3.0, size, outline, 1.0, anchor, False, face, track)
    text(ctx, s, x, y, size, fill, 1.0, anchor, False, face, track)


def hero_big(ctx, x, scale, expr, pose):
    ctx.save()
    ctx.translate(x, FLOOR)
    ctx.scale(scale, scale)
    ctx.translate(-x, -FLOOR)
    pose = dict(pose)
    V.hero(ctx, pose, 0.0, expr)
    ctx.restore()


def paper(ctx, x, y, ang, s=1.0, stamps=2):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.scale(s, s)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.rectangle(-150 + 10, -200 + 12, 300, 400)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.97, 0.92)
    ctx.rectangle(-150, -200, 300, 400)
    ctx.fill()
    ctx.set_source_rgba(0.25, 0.25, 0.4, 0.5)
    for i in range(10):
        ctx.rectangle(-120, -170 + i * 24, 160 + 60 * hn(i), 5)
        ctx.fill()
    for i in range(stamps):
        ctx.save()
        ctx.translate(-5 + 20 * i, -10 + 90 * i)
        ctx.rotate(-0.25 + 0.4 * i)
        ctx.set_source_rgba(0.85, 0.08, 0.1, 0.95)
        ctx.set_line_width(10)
        ea.rrect(ctx, -118, -44, 236, 88, 10)
        ctx.stroke()
        text(ctx, "FAIL", 0, 28, 84, (216, 26, 30), 1.0, "c", False, "cond", 6.0)
        ctx.restore()
    ctx.restore()


def finish(surf, name):
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., :3].copy()
    # a little contrast / saturation lift so it pops at small sizes
    hsv = cv2.cvtColor(arr, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * 1.05, 0, 255)
    arr = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    out = cv2.resize(arr, (1280, 720), interpolation=cv2.INTER_AREA)
    path = os.path.join(HERE, name)
    cv2.imwrite(path, out)
    return path


def thumb_a():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgb(0, 0.10, 0.07, 0.22)
    g.add_color_stop_rgb(0.5, 0.45, 0.20, 0.30)
    g.add_color_stop_rgb(1, 0.98, 0.62, 0.22)
    ctx.set_source(g)
    ctx.paint()
    cx_, cy_ = 1280.0, 520.0
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for k in range(18):                                                                  # sunburst
        a0 = k * 2 * math.pi / 18
        ctx.set_source_rgba(1.0, 0.86, 0.45, 0.16)
        ctx.move_to(cx_, cy_)
        ctx.line_to(cx_ + 2200 * math.cos(a0), cy_ + 2200 * math.sin(a0))
        ctx.line_to(cx_ + 2200 * math.cos(a0 + 0.13), cy_ + 2200 * math.sin(a0 + 0.13))
        ctx.close_path()
        ctx.fill()
    radial(ctx, (cx_, cy_), 900, (255, 210, 120), 0.45)
    ctx.restore()
    paper(ctx, 330, 700, -0.22, 1.05)
    pose = standing(1170.0, 0.0, floor=FLOOR, lean=0.0, arms="victory")
    hero_big(ctx, 1170.0, 3.4, "happy", pose)
    outlined(ctx, "A+", 1590.0, 620.0, 500, (255, 224, 110), width=20)
    outlined(ctx, "90 DAYS", 520.0, 190.0, 230, (255, 255, 255), width=18)
    ctx.set_source_rgba(0.85, 0.08, 0.1, 1.0)
    ea.rrect(ctx, 60, 250, 560, 100, 18)
    ctx.fill()
    text(ctx, "FAILED TWICE", 340, 326, 76, (255, 255, 255), 1.0, "c", False, "cond", 4.0)
    surf_path = finish(surf, "thumbnail_ninety_days_A.png")
    return surf_path


def thumb_b():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    # left: before (dark, cold, sad); right: after (warm, gold, happy)
    gl = cairo.LinearGradient(0, 0, 0, H)
    gl.add_color_stop_rgb(0, 0.10, 0.14, 0.24)
    gl.add_color_stop_rgb(1, 0.20, 0.26, 0.38)
    ctx.set_source(gl)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()
    ctx.save()
    ctx.move_to(930, 0)
    ctx.line_to(W, 0)
    ctx.line_to(W, H)
    ctx.line_to(790, H)
    ctx.close_path()
    ctx.clip()
    gr = cairo.LinearGradient(0, 0, W, H)
    gr.add_color_stop_rgb(0, 1.0, 0.78, 0.35)
    gr.add_color_stop_rgb(1, 0.95, 0.45, 0.20)
    ctx.set_source(gr)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_ADD)
    for k in range(16):
        a0 = k * 2 * math.pi / 16
        ctx.set_source_rgba(1.0, 0.95, 0.7, 0.18)
        ctx.move_to(1450, 520)
        ctx.line_to(1450 + 2200 * math.cos(a0), 520 + 2200 * math.sin(a0))
        ctx.line_to(1450 + 2200 * math.cos(a0 + 0.14), 520 + 2200 * math.sin(a0 + 0.14))
        ctx.close_path()
        ctx.fill()
    ctx.restore()
    ctx.set_source_rgb(1, 1, 1)                                                           # the split line
    ctx.set_line_width(10)
    ctx.move_to(930, 0)
    ctx.line_to(790, H)
    ctx.stroke()
    paper(ctx, 330, 500, -0.2, 0.9)
    sad = head_in_hands(560.0, 0.0)
    sad = dict(sad)
    # a seated sad student (seen smaller), then the standing winner (big)
    ctx.save()
    ctx.translate(560.0, 0)
    ctx.restore()
    pose_s = standing(560.0, 0.0, floor=FLOOR, lean=0.35, arms="hang")
    hero_big(ctx, 560.0, 3.1, "sad", pose_s)
    pose_w = standing(1330.0, 0.0, floor=FLOOR, lean=0.0, arms="victory")
    hero_big(ctx, 1330.0, 3.3, "happy", pose_w)
    outlined(ctx, "A+", 1670.0, 640.0, 470, (255, 255, 255), outline=(120, 50, 10), width=20)
    outlined(ctx, "90 DAYS", 960.0, 960.0, 190, (255, 255, 255), width=16)
    ctx.set_source_rgba(0.85, 0.08, 0.1, 1.0)
    ea.rrect(ctx, 70, 70, 360, 90, 16)
    ctx.fill()
    text(ctx, "BEFORE", 250, 140, 70, (255, 255, 255), 1.0, "c", False, "cond", 4.0)
    ctx.set_source_rgba(0.1, 0.55, 0.25, 1.0)
    ea.rrect(ctx, 1490, 70, 360, 90, 16)
    ctx.fill()
    text(ctx, "AFTER", 1670, 140, 70, (255, 255, 255), 1.0, "c", False, "cond", 4.0)
    return finish(surf, "thumbnail_ninety_days_B.png")


if __name__ == "__main__":
    print(thumb_a())
    print(thumb_b())
