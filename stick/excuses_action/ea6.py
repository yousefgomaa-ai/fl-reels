#!/usr/bin/env python3
"""SILHOUETTE POSTER edition of MONEY vs HARD WORK (same beats as ea5.py, a completely different look).

- characters are pure black silhouettes with a thin rim light and a soft back-light halo (no shading, no outline)
- huge poster skies that change colour with the story: MONEY's gold sunset turns to ash when he falls, HARD WORK's cold dusk turns to a golden dawn
- the world is flat black silhouettes: cranes, towers, steel, with haze between them
- the channel's signature: a thin thread follows each character and draws the path they have taken (red for HARD WORK, gold for MONEY)

  python3 ea6.py stills [t ...]  |  python3 ea6.py render
"""
import math
import os
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

import ea
import ea3
import ea5
from ea import (W, H, HERE, GOLD, RED, CREAM, clamp, prog, smoothstep, lerp, hn, radial, col)

OUT_NAME = "silhouette_hardwork_money_60fps.mp4"
INK = (7, 7, 11)
THREAD_HW = (255, 84, 70)
THREAD_MONEY = (255, 200, 90)

PAL_HW = [(0.0, (10, 16, 40), (74, 124, 156)), (10.0, (14, 12, 42), (124, 84, 124)), (22.0, (12, 10, 38), (156, 74, 112)), (29.0, (6, 8, 20), (44, 60, 92)),
          (33.6, (6, 8, 20), (32, 42, 68)), (34.8, (70, 34, 78), (255, 196, 118)), (36.0, (86, 42, 76), (255, 216, 140))]
PAL_MONEY = [(0.0, (44, 14, 26), (255, 142, 62)), (10.0, (62, 18, 32), (255, 172, 82)), (22.0, (52, 16, 40), (255, 192, 104)), (29.0, (44, 20, 30), (255, 204, 116)),
             (30.6, (14, 10, 20), (74, 64, 74)), (36.0, (10, 8, 14), (52, 48, 58))]


def pal(keys, t):
    for (t0, a0, b0), (t1, a1, b1) in zip(keys, keys[1:]):
        if t <= t1:
            k = clamp((t - t0) / (t1 - t0))
            k = k * k * (3 - 2 * k)
            return tuple(lerp(a0[i], a1[i], k) for i in range(3)), tuple(lerp(b0[i], b1[i], k) for i in range(3))
    return keys[-1][1], keys[-1][2]


def mix(c, d, k):
    return tuple(c[i] * (1 - k) + d[i] * k for i in range(3))


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


_LANE = {"cur": 1}


def poster_bg(ctx, cam, t, lane):
    """a huge gradient sky, a sun or moon, haze, and two parallax layers of flat black cranes and towers"""
    _LANE["cur"] = lane
    top, bot = pal(PAL_MONEY if lane == 2 else PAL_HW, t)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *rgb(top)[:3])
    g.add_color_stop_rgb(0.62, *rgb(mix(top, bot, 0.78))[:3])
    g.add_color_stop_rgb(1, *rgb(bot)[:3])
    ctx.set_source(g)
    ctx.paint()
    cx, cy, z = cam[0], cam[1], cam[2]
    # the big disc: a setting sun for MONEY (until he falls), a moon for HARD WORK that gives way to the dawn
    if lane == 2:
        k = 1.0 - smoothstep((t - 29.4) / 1.2)
        sx, sy = W * 0.70 - cx * 0.02, H * 0.42 - cy * z * 0.015
        if k > 0.02:
            radial(ctx, (sx, sy), 640, (255, 150, 70), 0.55 * k)
            ctx.set_source_rgba(1.0, 0.90, 0.62, k)
            ctx.arc(sx, sy, 190, 0, 2 * math.pi)
            ctx.fill()
    else:
        dawn = smoothstep((t - 34.0) / 1.6)
        sx, sy = W * 0.30 - cx * 0.02, H * 0.34 - cy * z * 0.015
        radial(ctx, (sx, sy), 460, (200, 220, 255) if dawn < 0.5 else (255, 190, 110), 0.30 + 0.35 * dawn)
        ctx.set_source_rgba(*rgb(mix((236, 240, 255), (255, 214, 140), dawn)))
        ctx.arc(sx, sy, 120 if dawn < 0.5 else 170, 0, 2 * math.pi)
        ctx.fill()
    # parallax silhouettes: towers and cranes, each layer a little hazier
    for layer, (par, base, k_) in enumerate(((0.06, 0.64, 0.55), (0.14, 0.72, 0.78), (0.28, 0.82, 0.93))):
        c0 = mix(bot, (4, 4, 8), k_)
        ctx.set_source_rgb(*rgb(c0)[:3])
        off = cx * z * par
        k0 = int(off // 300)
        x = -(off % 300) - 300
        n = 0
        ground = H * base - cy * z * par * 0.6
        while x < W + 300:
            seed = k0 + n + layer * 31
            wb = 110 + 120 * hn(seed)
            hb = 180 + 520 * hn(seed + 7) * (1.0 - 0.3 * layer)
            ctx.rectangle(x, ground - hb, wb, hb + 900)
            ctx.fill()
            if hn(seed + 3) > 0.62:                                                  # a crane on top: a mast, a jib and a counter-weight
                mx = x + wb * 0.5
                ctx.set_line_width(5)
                ctx.move_to(mx, ground - hb)
                ctx.line_to(mx, ground - hb - 210)
                ctx.stroke()
                ctx.move_to(mx - 70, ground - hb - 200)
                ctx.line_to(mx + 190, ground - hb - 200)
                ctx.stroke()
                ctx.move_to(mx, ground - hb - 214)
                ctx.line_to(mx + 190, ground - hb - 200)
                ctx.stroke()
                ctx.move_to(mx + 150, ground - hb - 200)
                ctx.line_to(mx + 150, ground - hb - 120)
                ctx.stroke()
                ctx.rectangle(mx - 84, ground - hb - 214, 24, 30)
                ctx.fill()
            x += wb + 30 + 140 * hn(seed + 11)
            n += 1
        g2 = cairo.LinearGradient(0, ground - 260, 0, ground + 60)                     # haze between the layers
        g2.add_color_stop_rgba(0, *rgb(bot, 0.0))
        g2.add_color_stop_rgba(1, *rgb(bot, 0.30))
        ctx.set_source(g2)
        ctx.rectangle(0, ground - 260, W, 330)
        ctx.fill()


def poster_slab(ctx, x0, x1, y, edge, depth=700.0, seams=True):
    c = mix(pal(PAL_MONEY if _LANE["cur"] == 2 else PAL_HW, 0.0)[1], (6, 5, 10), 0.86)
    g = cairo.LinearGradient(0, y, 0, y + depth)
    g.add_color_stop_rgb(0, *rgb(mix(c, (40, 34, 46), 0.5))[:3])
    g.add_color_stop_rgb(1, 0.02, 0.02, 0.03)
    ctx.set_source(g)
    ctx.rectangle(x0, y, x1 - x0, depth)
    ctx.fill()
    ctx.set_source_rgba(*col((255, 226, 170) if _LANE["cur"] == 2 else (200, 255, 235), 0.9))
    ctx.set_line_width(3)
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.stroke()


def poster_stairs(ctx, x0, y0, dx, dy, n, edge, upto=None, light=(255, 120, 90)):
    for i in range(0, n):
        x, y = x0 + i * dx, y0 - i * dy
        g = cairo.LinearGradient(0, y - dy, 0, y + 520)
        g.add_color_stop_rgb(0, 0.12, 0.09, 0.15)
        g.add_color_stop_rgb(1, 0.02, 0.02, 0.03)
        ctx.set_source(g)
        ctx.rectangle(x, y - dy, dx + 0.6, dy + 520)
        ctx.fill()
        ctx.set_source_rgba(*col((200, 255, 235), 0.9))
        ctx.set_line_width(2.6)
        ctx.move_to(x, y - dy)
        ctx.line_to(x + dx, y - dy)
        ctx.stroke()


def poster_wall(ctx, wx, y_base, n, ledge_y, lit_upto=None, edge=(150, 255, 215)):
    g = cairo.LinearGradient(0, ledge_y, 0, y_base)
    g.add_color_stop_rgb(0, 0.34, 0.30, 0.42)
    g.add_color_stop_rgb(1, 0.12, 0.10, 0.16)
    ctx.set_source(g)
    ctx.rectangle(wx, ledge_y, 240, y_base - ledge_y + 40)
    ctx.fill()
    for j in range(0, n + 2):
        yy = y_base + ea5.ry(j)
        lit = lit_upto is not None and j <= lit_upto
        ctx.set_source_rgb(*((0.55, 1.0, 0.82) if lit else (0.40, 0.36, 0.46)))
        ctx.arc(wx - 4, yy, 6.5, 0, 2 * math.pi)
        ctx.fill()
        if lit:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_ADD)
            radial(ctx, (wx - 4, yy), 22, GOLD, 0.30)
            ctx.restore()
    ctx.set_source_rgba(*col((200, 255, 235), 0.6))
    ctx.set_line_width(3)
    ctx.move_to(wx, ledge_y)
    ctx.line_to(wx, y_base)
    ctx.stroke()


def thread(ctx, fn, t, colr, who):
    """the channel's signature: a thin line that draws the path just travelled"""
    pts = []
    for q in range(0, 46):
        tt = t - q * 0.04
        if tt < 0:
            break
        p = fn(tt)["pelvis"]
        pts.append((p[0], p[1] + 12))
    for i in range(len(pts) - 1):
        a = 1.0 - i / 46.0
        ctx.set_source_rgba(*col(colr, 0.95 * a * a))
        ctx.set_line_width(1.6 + 4.2 * a)
        ctx.move_to(*pts[i])
        ctx.line_to(*pts[i + 1])
        ctx.stroke()
    if pts:
        ctx.save()
        ctx.set_operator(cairo.OPERATOR_ADD)
        radial(ctx, pts[0], 18, colr, 0.5)
        ctx.restore()


def silhouette_char(ctx, rig, who, t, tint=0.0):
    lane = 2 if who == "E" else 1
    halo = (255, 214, 140) if who == "E" else (200, 245, 255)
    pel = rig["pelvis"]
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    radial(ctx, (pel[0], pel[1] - 20), 170, halo, 0.20)
    ctx.restore()
    rim = (255, 226, 176) if who == "E" else (205, 255, 240)
    ctx.save()
    ctx.translate(-2.4, -2.4)
    ea.draw_char(ctx, rig, who, t, tint, flat=rim)                                   # the rim light is a lighter copy, shifted up-left
    ctx.restore()
    return ea.draw_char(ctx, rig, who, t, tint, flat=INK)


# the same story and the same world logic, drawn in the new look
ea5.tower_bg = poster_bg
ea5.slab = poster_slab
ea5.steel_stairs = poster_stairs
ea5.rivet_wall = poster_wall
_orig_hw, _orig_money = ea5.draw_hw_world, ea5.draw_money_world


def draw_char_wrap(ctx, rig, who, t, tint=0.0):
    """the usual shaded white characters (no silhouette, no thread): only the world is new"""
    return ea.draw_char(ctx, rig, who, t, tint)


ea5.draw_char = draw_char_wrap
ea5.OUT_NAME = OUT_NAME
render_frame = ea5.render_frame
ea5.GOLDY = (255, 214, 140)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "stills"
    if mode == "stills":
        os.makedirs(os.path.join(HERE, "qa6"), exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 2.9, 5.2, 8.0, 10.5, 12.5, 15.4, 17.5, 21.0, 24.0, 27.0, 29.6, 30.4, 31.9, 33.0, 35.3]
        with Pool(4) as pool:
            frs = pool.map(render_frame, ts)
        cw, ch_, cols = 360, 640, 6
        sheet = np.zeros((ch_ * math.ceil(len(ts) / cols), cw * cols, 3), np.uint8)
        for j, (t, fr) in enumerate(zip(ts, frs)):
            im = cv2.resize(fr, (cw, ch_), interpolation=cv2.INTER_AREA)
            cv2.putText(im, f"{t:.1f}s", (8, ch_ - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sheet[(j // cols) * ch_:(j // cols + 1) * ch_, (j % cols) * cw:(j % cols + 1) * cw] = im
            cv2.imwrite(os.path.join(HERE, "qa6", f"qa_t{t:05.1f}.png"), fr)
        cv2.imwrite(os.path.join(HERE, "qa6", "contact_sheet.png"), sheet)
        print("qa6/contact_sheet.png")
    elif mode == "render":
        import subprocess
        with Pool(4) as pool:
            for i in pool.imap_unordered(ea5.render_part, range(12)):
                print("part", i, "done", flush=True)
        lst = os.path.join(HERE, "parts", "list.txt")
        with open(lst, "w") as f:
            for i in range(12):
                f.write(f"file '{ea5.part_path(i)}'\n")
        out = os.path.join(HERE, OUT_NAME)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], check=True)
        print(out)


if __name__ == "__main__":
    main()
