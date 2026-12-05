#!/usr/bin/env python3
"""Three aura looks (to replace the red flame shards). Each draws behind the figure on a 2x layer `st`.
    fire(st, sp, z, t, col)       soft rolling flame tongues + embers + smoke
    lightning(st, sp, z, t, col)  crackling bolts around the body
    energy(st, sp, z, t, col)     a glowing silhouette that pulses + ash rising
    python3 stick/auras.py -> stick/rooftop/auras.png (the three, side by side)
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare import K, W, H, BONES  # noqa


def _layer(st):
    return Image.new("RGBA", st.size, (0, 0, 0, 0))


def fire(st, sp, z, t, col=(255, 60, 40), amt=1.0):
    fy = max(sp["fl"][1], sp["fr"][1]) + 8 * z
    hx = sp["hip"][0]
    top = sp["head"][1] - 120 * z
    g = _layer(st)
    gd = ImageDraw.Draw(g)
    rng = np.random.default_rng(11)
    shades = [(170, 10, 10), col, (255, 130, 30), (255, 200, 80), (255, 245, 200)]
    for layer, (wmul, hmul) in enumerate(((1.0, 1.0), (0.8, 0.86), (0.6, 0.72), (0.42, 0.56), (0.25, 0.4))):
        c = shades[layer]
        for k in range(9):
            u = (k - 4) / 4.0
            base_w = (36 - 10 * abs(u)) * z * wmul * 1.6
            bx = hx + u * 90 * z * wmul
            L = (fy - top) * hmul * (1 - 0.35 * abs(u)) * (0.85 + 0.15 * math.sin(t * 7 + k * 1.3))
            pts_l, pts_r = [], []
            for j in range(14):
                v = j / 13
                y = fy - L * v
                wave = 12 * z * math.sin(t * 9 - v * 6 + k * 1.7 + layer) * v
                w = base_w * (1 - v) ** 0.8
                pts_l.append(((bx - w + wave) * K, y * K))
                pts_r.append(((bx + w + wave) * K, y * K))
            gd.polygon(pts_l + pts_r[::-1], c + (int(200 * amt),))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(14 * K)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(3 * K)))
    d = ImageDraw.Draw(st)
    for k in range(30):                              # embers
        ph = (t * 0.7 + rng.uniform()) % 1.0
        ex = hx + rng.uniform(-120, 120) * z + 20 * z * math.sin(t * 3 + k)
        ey = fy - ph * (fy - top) * 1.3
        r = rng.uniform(1.5, 3.5) * z
        d.ellipse(((ex - r) * K, (ey - r) * K, (ex + r) * K, (ey + r) * K), fill=(255, 200, 90, int(255 * (1 - ph) * amt)))
    sm = _layer(st)
    smd = ImageDraw.Draw(sm)
    for k in range(6):                               # smoke above
        ph = (t * 0.3 + k / 6) % 1.0
        sx = hx + 60 * z * math.sin(k * 2.1 + t)
        sy = top - ph * 200 * z
        r = (40 + 50 * ph) * z
        smd.ellipse(((sx - r) * K, (sy - r) * K, (sx + r) * K, (sy + r) * K), fill=(60, 50, 50, int(90 * (1 - ph) * amt)))
    st.alpha_composite(sm.filter(ImageFilter.GaussianBlur(16 * K)))


def _bolt(pts, rng, rough):
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        for k in range(1, 5):
            u = k / 5
            out.append((a[0] + (b[0] - a[0]) * u + rng.uniform(-rough, rough), a[1] + (b[1] - a[1]) * u + rng.uniform(-rough, rough)))
        out.append(b)
    return out


def lightning(st, sp, z, t, col=(255, 50, 50), amt=1.0):
    rng = np.random.default_rng(int(t * 18))
    g = _layer(st)
    gd = ImageDraw.Draw(g)
    hx, hy = sp["hip"]
    cx, cy = (sp["neck"][0] + hx) / 2, (sp["neck"][1] + hy) / 2
    R = 170 * z
    for k in range(9):
        a0 = rng.uniform(0, 2 * math.pi)
        a1 = a0 + rng.uniform(0.8, 1.8)
        r0, r1 = R * rng.uniform(0.6, 1.1), R * rng.uniform(0.6, 1.1)
        n = 6
        arc = [(cx + (lerp(r0, r1, i / n)) * math.cos(lerp(a0, a1, i / n)), cy + (lerp(r0, r1, i / n)) * 1.4 * math.sin(lerp(a0, a1, i / n)))
               for i in range(n + 1)]
        b = _bolt(arc, rng, 10 * z)
        gd.line([(x * K, y * K) for x, y in b], fill=col + (int(255 * amt),), width=int(7 * z * K))
        if rng.uniform() < 0.5:                       # a branch
            i = int(rng.uniform(2, len(b) - 2))
            q = rng.uniform(0, 2 * math.pi)
            br = _bolt([b[i], (b[i][0] + 70 * z * math.cos(q), b[i][1] + 70 * z * math.sin(q))], rng, 8 * z)
            gd.line([(x * K, y * K) for x, y in br], fill=col + (int(220 * amt),), width=int(4 * z * K))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(12 * K)))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(4 * K)))
    core = g.copy()
    a = np.asarray(core).copy()
    m = a[..., 3] > 0
    a[m, 0:3] = 255
    st.alpha_composite(Image.fromarray(a).filter(ImageFilter.GaussianBlur(0.6 * K)))
    gl = _layer(st)
    ImageDraw.Draw(gl).ellipse(((cx - R * 1.3) * K, (cy - R * 1.7) * K, (cx + R * 1.3) * K, (cy + R * 1.7) * K), fill=col + (int(60 * amt),))
    st.alpha_composite(gl.filter(ImageFilter.GaussianBlur(40 * K)))


def lerp(a, b, k):
    return a + (b - a) * k


def energy(st, sp, z, t, col=(255, 50, 50), amt=1.0):
    pulse = 0.75 + 0.25 * math.sin(t * 6)
    m = Image.new("L", st.size, 0)
    md = ImageDraw.Draw(m)
    wd = int((40 + 14 * pulse) * z * K)
    for a, b in BONES:
        md.line([(sp[a][0] * K, sp[a][1] * K), (sp[b][0] * K, sp[b][1] * K)], fill=255, width=wd)
    hx, hy = sp["head"]
    r = (44 + 10 * pulse) * z
    md.ellipse(((hx - r) * K, (hy - r) * K, (hx + r) * K, (hy + r) * K), fill=255)
    for blur, alpha in ((40, 200), (16, 230), (6, 255)):
        mm = m.filter(ImageFilter.GaussianBlur(blur * K * z))
        c = Image.new("RGBA", st.size, col + (0,))
        c.putalpha(mm.point(lambda v: int(v * alpha / 255 * amt * (0.7 + 0.3 * pulse))))
        st.alpha_composite(c)
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(5)
    fy = max(sp["fl"][1], sp["fr"][1])
    for k in range(40):                              # rising particles / ash
        ph = (t * 0.5 + rng.uniform()) % 1.0
        ex = sp["hip"][0] + rng.uniform(-130, 130) * z + 15 * z * math.sin(t * 2 + k)
        ey = fy - ph * 520 * z
        rr = rng.uniform(2, 5) * z
        c2 = (255, 220, 200) if k % 3 == 0 else col
        d.rectangle(((ex - rr) * K, (ey - rr) * K, (ex + rr) * K, (ey + rr) * K), fill=c2 + (int(230 * (1 - ph) * amt),))


STYLES = {"fire": fire, "lightning": lightning, "energy": energy}


def main():
    import rooftop as RT
    import egofight as E
    from orbit3d import PCam
    from money_chars import S
    here = os.path.dirname(os.path.abspath(__file__))
    t = 11.6
    b = E.bout_at(t)
    out = []
    for name, fn in STYLES.items():
        cam = PCam((-40, E.DECK + 120, 0), 0.35, 0.16, 560, 1500, W, H, 0.5)
        st = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 255))
        RT.sky_and_city(st, cam, t)
        RT.ring(st, cam, t, (255, 60, 70))
        p, sh = E.fighter_pose(b, "L", t - b["t0"])
        q, _ = E.fighter_pose(b, "R", t - b["t0"])
        sp = cam.pose(p)
        z = S * cam.scale_at(p["hip"]) / S
        RT.fighter(st, cam, "DISCIPLINE", q, "determined", -1, t)
        fn(st, sp, z, t)
        RT.fighter(st, cam, "EGO", p, "smug", 1, t, 0.0, body=(215, 40, 45))
        RT.ring(st, cam, t, (255, 60, 70), front=True)
        im = RT.post(st.resize((W, H), Image.LANCZOS))
        out.append(im.convert("RGB").crop((0, 300, W, 1500)).resize((360, 400), Image.LANCZOS))
    sheet = Image.new("RGB", (1080, 400))
    for i, im in enumerate(out):
        sheet.paste(im, (i * 360, 0))
    p = os.path.join(here, "rooftop", "auras.png")
    sheet.save(p)
    print(p)


if __name__ == "__main__":
    main()
