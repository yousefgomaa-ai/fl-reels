"""Illustrated (flat, outlined) characters driven by mocap poses - clothes, skin, hair, hats, simple faces.

    draw_puppet(d, sp, z, g, look, expr, f, t)
      d     ImageDraw on a 2x (K) layer
      sp    2D screen points (1x) for head, neck, hip, el, hl, er, hr, kl, fl, kr, fr
      z     the joints' depth (any number, larger = farther) to know which arm / leg is behind
      g     size factor (1.0 = a figure about 340 px tall)
      look  dict: skin, top, sleeve ("short"/"long"), pants, skirt (None or colour), shoes, hair, hat, ink
      f     facing (+1 right, -1 left)
"""
import math

import numpy as np

from compare import K

INK = (22, 24, 52)


def _pt(p):
    return (p[0] * K, p[1] * K)


def cap(d, a, b, w, fill, ink=INK, ow=3.0):
    """a rounded limb segment with an outline"""
    for col, ww in ((ink, w + 2 * ow), (fill, w)):
        d.line([_pt(a), _pt(b)], fill=col + (255,), width=max(1, int(ww * K)))
        for x, y in (a, b):
            r = ww / 2
            d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=col + (255,))


def disc(d, c, r, fill, ink=INK, ow=3.0):
    x, y = c
    d.ellipse([(x - r - ow) * K, (y - r - ow) * K, (x + r + ow) * K, (y + r + ow) * K], fill=ink + (255,))
    d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=fill + (255,))


def shape(d, pts, fill, ink=INK, ow=3.0):
    d.polygon([_pt(p) for p in pts], fill=fill + (255,), outline=ink + (255,), width=max(1, int(ow * K)))


def shade(c, k=0.78):
    return tuple(int(v * k) for v in c)


def _v(a, b):
    return np.array(b, float) - np.array(a, float)


def draw_puppet(d, sp, z, g, look, expr="neutral", f=1, t=0.0):
    ink = look.get("ink", INK)
    ow = 3.6 * g
    P = {k: np.array(v, float) for k, v in sp.items()}
    sh = P["neck"] + (P["hip"] - P["neck"]) * 0.14          # shoulders
    far_arm, near_arm = (("l", "r") if z["hl"] > z["hr"] else ("r", "l"))
    far_leg, near_leg = (("l", "r") if z["fl"] > z["fr"] else ("r", "l"))
    limb = 23 * g
    top, pants, skin, shoes = look["top"], look["pants"], look["skin"], look["shoes"]

    def leg(side, dark):
        k = 0.8 if dark else 1.0
        hip, kn, ft = P["hip"], P["k" + side], P["f" + side]
        bare = look.get("skirt") is not None
        cap(d, hip, kn, limb * 1.08, shade(skin if bare else pants, k), ink, ow)
        cap(d, kn, ft, limb, shade(skin if bare else pants, k), ink, ow)
        v = _v(kn, ft)
        n = v / max(1e-3, np.linalg.norm(v))
        toe = ft + np.array([f * 24 * g, 0.0]) + n * 4 * g
        cap(d, ft + np.array([-f * 4 * g, 0.0]), toe, 19 * g, shade(shoes, k), ink, ow)

    def arm(side, dark):
        k = 0.8 if dark else 1.0
        el, hd = P["e" + side], P["h" + side]
        cap(d, sh, el, limb * 1.02, shade(top, k), ink, ow)
        fore = top if look.get("sleeve", "long") == "long" else skin
        cap(d, el, hd, limb * 0.95, shade(fore, k), ink, ow)
        disc(d, hd, 12 * g, shade(look.get("hands", skin), k), ink, ow * 0.9)

    leg(far_leg, True)
    arm(far_arm, True)
    # torso
    v = _v(P["neck"], P["hip"])
    L = max(1e-3, np.linalg.norm(v))
    n = np.array([-v[1], v[0]]) / L
    tw, bw = 31 * g, 27 * g
    sk = look.get("skirt")
    torso = [P["neck"] + n * tw - v / L * 6 * g, P["neck"] - n * tw - v / L * 6 * g, P["hip"] - n * bw + v / L * 8 * g,
             P["hip"] + n * bw + v / L * 8 * g]
    if sk is not None:            # a skirt that flares over the thighs
        kn = (P["kl"] + P["kr"]) / 2
        mid = P["hip"] + (kn - P["hip"]) * 0.75
        vv = _v(P["hip"], mid)
        ll = max(1e-3, np.linalg.norm(vv))
        nn = np.array([-vv[1], vv[0]]) / ll
        shape(d, [P["hip"] + nn * 22 * g - vv / ll * 6 * g, P["hip"] - nn * 22 * g - vv / ll * 6 * g, mid - nn * 44 * g, mid + nn * 44 * g], sk, ink, ow)
    shape(d, torso, top, ink, ow)
    if look.get("vest"):
        a, b = P["neck"] + v * 0.45, P["neck"] + v * 0.55
        cap(d, a + n * tw * 0.9, a - n * tw * 0.9, 6 * g, look["vest"], ink, ow * 0.6)
    if look.get("tie"):
        c = P["neck"] + v * 0.08
        shape(d, [c - n * 5 * g, c + n * 5 * g, c + v * 0.55 + n * 3 * g, c + v * 0.62, c + v * 0.55 - n * 3 * g], look["tie"], ink, ow * 0.6)
    if look.get("belt"):
        c = P["hip"] - v / L * 2 * g
        cap(d, c + n * bw, c - n * bw, 7 * g, look["belt"], ink, ow * 0.6)
    leg(near_leg, False)
    arm(near_arm, False)
    # head
    hd = P["head"]
    nk = P["neck"]
    cap(d, nk, nk + (hd - nk) * 0.4, 15 * g, skin, ink, ow)
    hr = 30 * g
    hair = look.get("hair")
    if look.get("ponytail") and hair:
        sw = math.sin(t * 5) * 5 * g
        tail = [hd + np.array([-f * 18 * g, -14 * g]), hd + np.array([-f * 52 * g, 4 * g + sw]),
                hd + np.array([-f * 46 * g, 30 * g + sw]), hd + np.array([-f * 22 * g, 8 * g])]
        shape(d, tail, hair, ink, ow)
        disc(d, hd + np.array([-f * 24 * g, -10 * g]), 6 * g, look.get("clip", (236, 98, 128)), ink, ow * 0.6)
    disc(d, hd, hr, skin, ink, ow)
    if hair and not look.get("hat"):          # hair cap
        d.chord([(hd[0] - hr) * K, (hd[1] - hr) * K, (hd[0] + hr) * K, (hd[1] + hr) * K], 180 + (20 if f > 0 else -40), 360 + (40 if f > 0 else -20),
                fill=hair + (255,), outline=ink + (255,), width=max(1, int(ow * K)))
    _face(d, hd, hr, expr, f, g, ink, look)
    hat = look.get("hat")
    if hat == "helmet":
        col = look.get("hat_col", (250, 200, 40))
        d.chord([(hd[0] - hr * 1.12) * K, (hd[1] - hr * 1.22) * K, (hd[0] + hr * 1.12) * K, (hd[1] + hr * 0.9) * K], 180, 360,
                fill=col + (255,), outline=ink + (255,), width=max(1, int(ow * K)))
        cap(d, hd + np.array([-hr * 1.2 + (f < 0) * -6 * g, -hr * 0.18]), hd + np.array([hr * 1.2 + (f > 0) * 10 * g, -hr * 0.18]), 7 * g, shade(col, 0.85), ink, ow * 0.7)
        disc(d, hd + np.array([f * hr * 0.55, -hr * 0.62]), 7 * g, (255, 250, 220), ink, ow * 0.6)
    elif hat == "fedora":
        col = look.get("hat_col", (24, 24, 30))
        cap(d, hd + np.array([-hr * 1.5, -hr * 0.55]), hd + np.array([hr * 1.5, -hr * 0.55]), 8 * g, col, ink, ow * 0.7)
        shape(d, [hd + np.array([-hr * 0.9, -hr * 0.55]), hd + np.array([hr * 0.9, -hr * 0.55]), hd + np.array([hr * 0.75, -hr * 1.45]),
                  hd + np.array([-hr * 0.75, -hr * 1.45])], col, ink, ow)
        cap(d, hd + np.array([-hr * 0.88, -hr * 0.72]), hd + np.array([hr * 0.88, -hr * 0.72]), 5 * g, look.get("band", (230, 180, 60)), ink, 0.1)


def _face(d, hd, hr, expr, f, g, ink, look):
    x, y = hd
    ex = [x + f * hr * 0.38, x + f * hr * 0.0 - f * 2 * g]
    ey = y - hr * 0.05
    if look.get("shades"):
        c = look["shades"]
        d.rounded_rectangle(((x + f * hr * 0.18 - hr * 0.62) * K, (ey - 6 * g) * K, (x + f * hr * 0.18 + hr * 0.62) * K, (ey + 6 * g) * K),
                            int(4 * g * K), fill=c + (255,), outline=ink + (255,), width=max(1, int(1.6 * g * K)))
    else:
        for i, xx in enumerate(ex):
            r = (3.6 if expr != "shocked" else 4.6) * g
            if expr == "happy":
                d.arc([(xx - r * 1.3) * K, (ey - r) * K, (xx + r * 1.3) * K, (ey + r * 1.4) * K], 200, 340, fill=ink + (255,), width=max(1, int(2.2 * g * K)))
            else:
                d.ellipse([(xx - r) * K, (ey - r) * K, (xx + r) * K, (ey + r) * K], fill=ink + (255,))
        if expr in ("determined", "tired"):         # brows
            for xx in ex:
                tilt = 3.5 * g if expr == "determined" else -3 * g
                d.line([((xx - 6 * g) * K, (ey - 9 * g - tilt * f) * K), ((xx + 6 * g) * K, (ey - 9 * g + tilt * f) * K)], fill=ink + (255,), width=max(1, int(2.4 * g * K)))
    mx, my = x + f * hr * 0.3, y + hr * 0.42
    w = 7 * g
    if expr in ("happy", "smug"):
        d.arc([(mx - w) * K, (my - w) * K, (mx + w) * K, (my + w * 0.8) * K], 20, 160, fill=ink + (255,), width=max(1, int(2.4 * g * K)))
    elif expr == "shocked":
        d.ellipse([(mx - 4.5 * g) * K, (my - 4 * g) * K, (mx + 4.5 * g) * K, (my + 6 * g) * K], fill=ink + (255,))
    elif expr == "determined":
        d.line([((mx - w) * K, my * K), ((mx + w * 0.8) * K, (my - 1.5 * g) * K)], fill=ink + (255,), width=max(1, int(2.6 * g * K)))
    else:
        d.arc([(mx - w) * K, (my) * K, (mx + w) * K, (my + w * 1.4) * K], 200, 340, fill=ink + (255,), width=max(1, int(2.2 * g * K)))
    if look.get("blush"):
        bx = x + f * hr * 0.55
        d.ellipse([(bx - 6 * g) * K, (y + hr * 0.15) * K, (bx + 6 * g) * K, (y + hr * 0.15 + 7 * g) * K], fill=look["blush"] + (150,))


def tag(d, x, y, txt, col, font, ink=(18, 20, 40)):
    """a pill name tag with a coloured outline and a little pointer under it"""
    w = sum(font.getlength(c) for c in txt) + 4 * (len(txt) - 1) + 34
    h = font.size * 1.25
    x0, y0 = x - w / 2, y - h / 2
    d.polygon([(x - 9, y + h / 2 - 1), (x + 9, y + h / 2 - 1), (x, y + h / 2 + 11)], fill=col + (255,))
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), int(h / 2), fill=ink + (245,), outline=col + (255,), width=3)
    cx = x0 + 17
    for c in txt:
        d.text((cx, y0 + h * 0.13), c, font=font, fill=(250, 250, 255, 255))
        cx += font.getlength(c) + 4
