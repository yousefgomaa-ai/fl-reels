"""Flashbacks for "The Leap Of Faith" - each one shows WHY he made it or didn't (a new medium for each):
EGO    - a phone reel: he poses on a diving board for likes. LAPS SWUM: 0.         HE TRAINED FOR THE CAMERA.
LUCK   - an old newspaper: WAVE CARRIES BOY TO VICTORY.                          HE NEVER HAD TO TRAIN.
TALENT - a CRT home video: as a kid he wins a 25 m race without trying.          25 METERS WAS ALWAYS EASY.
YOU    - 5:00 AM, an empty pool: LAPS 1 -> 10,000, DAYS; then the 10 m board, scared, he jumps.
         10,000 LAPS NOBODY SAW. / SCARED EVERY TIME. JUMPED ANYWAY.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import perfect_wave as PW
from compare import ell, line, poly, rrect, figure, K, W, H
from perfect_wave import clamp, font, lerp, smooth
from money_chars import S, GOLD, face, outfit
from money import text
from tryagain2 import clip
from orbit3d import pose3, shift3

COL = {"EGO": (140, 80, 200), "LUCK": (52, 150, 80), "TALENT": (206, 150, 30), "YOU": (214, 44, 44)}
DANCE, JOY, SWIM, SCARED, JUMP = "093/93_03", "079/79_69", "125/125_06", "079/79_73", "016/16_05"
FB_DUR = 1.8
YOU_DUR = 3.6
CAPTION = {"EGO": "HE TRAINED FOR THE CAMERA.", "LUCK": "HE NEVER HAD TO TRAIN.", "TALENT": "25 METERS WAS ALWAYS EASY."}


def dur(nm):
    return YOU_DUR if nm == "YOU" else FB_DUR


def person(st, nm, p, sc, expr, f=1):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    if nm != "YOU":
        outfit(d, p, COL[nm], f, legs=False)
    face(d, p, expr, f, 0.0)
    z = sc / S
    if nm == "YOU":
        nx, ny = p["neck"]
        ell(d, nx, ny + 2, 21 * z, 11 * z, (214, 44, 44, 255))
        poly(d, [(nx, ny), (nx - f * 44 * z, ny + 26 * z), (nx - f * 30 * z, ny + 40 * z)], (214, 44, 44, 255))
    if nm == "EGO":
        hx, hy = p["head"]
        rrect(d, (hx - 4 * z, hy - 10 * z, hx + 30 * z, hy + 2 * z), 4, (12, 12, 16, 255))


def side_swim(ct, x, floor, sc, facing=1):
    """a 2D side view of the real freestyle (125_06), for the cards"""
    p = pose3(SWIM, ct, (0.0, 0.0), 0.0, 1.0)
    hip = p["hip"]
    return {k: (x + facing * (v[0] - hip[0]) * sc, floor - (v[1] - hip[1]) * sc) for k, v in p.items()}


def pool(d, x0, y0, x1, y1, water_y, dark=False):
    wall = (28, 40, 60) if dark else (200, 236, 250)
    d.rectangle((x0 * K, y0 * K, x1 * K, water_y * K), wall + (255,))
    for xx in range(int(x0), int(x1), 40):        # tiles
        line(d, [(xx, y0), (xx, water_y)], (wall[0] - 18, wall[1] - 18, wall[2] - 18, 255), 2)
    wat = (10, 50, 80) if dark else (60, 170, 220)
    d.rectangle((x0 * K, water_y * K, x1 * K, y1 * K), wat + (255,))
    for j in range(5):
        yy = water_y + 30 + j * 50
        line(d, [(x0, yy), (x1, yy)], (wat[0] + 30, wat[1] + 30, wat[2] + 30, 150), 3)


# ---------------------------------------------------------------- EGO: a phone reel
def phone_card(u):
    cw, ch = 640, 1100
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 60, (14, 14, 18, 255))
    inner = Image.new("RGBA", st.size, (0, 0, 0, 0))
    idd = ImageDraw.Draw(inner)
    pool(idd, 16, 16, cw - 16, ch - 16, 760)
    # the diving board: he only ever stands on it
    rrect(idd, (cw / 2 - 40, 640, cw - 16, 664), 6, (240, 240, 245, 255))
    rrect(idd, (cw - 90, 664, cw - 50, 760), 4, (180, 186, 196, 255))
    m = Image.new("L", st.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((16 * K, 16 * K, (cw - 16) * K, (ch - 16) * K), 48 * K, fill=255)
    st.paste(inner, (0, 0), m)
    sc = S * 1.15
    p = clip(DANCE).pts(0.5 + (u * 1.6) % 2.6, x0=0, floor=640, scale=sc, x_lock=cw / 2 + 60)
    person(st, "EGO", p, sc, "smug")
    d = ImageDraw.Draw(st)
    ell(d, 70, 80, 26, 26, COL["EGO"] + (255,))
    PW.spaced(d, 200 * K, 64 * K, "@EGO_SPLASH", font("Inter-SemiBold.otf", 26 * K), (20, 20, 30, 255), 2 * K)
    rrect(d, (cw - 140, 60, cw - 50, 100), 10, (230, 40, 70, 255))
    PW.spaced(d, (cw - 95) * K, 66 * K, "LIVE", font("InterDisplay-Bold.otf", 24 * K), (255, 255, 255, 255), 2 * K)
    likes = int(lerp(300, 91400, smooth(clamp(u / FB_DUR))))
    for k in range(12):
        tau = (u * 1.2 + k / 12) % 1.0
        x = cw - 90 + 30 * math.sin(k * 2.1 + tau * 6)
        y = 1000 - 520 * tau
        r = 16 + 6 * (k % 3)
        c = [(255, 60, 100), (255, 120, 160), (255, 200, 80)][k % 3]
        a = int(255 * (1 - tau))
        d.ellipse(((x - r) * K, (y - r) * K, x * K, y * K), c + (a,))
        d.ellipse(((x - 4) * K, (y - r) * K, (x + r - 4) * K, y * K), c + (a,))
        poly(d, [(x - r, y - r / 2), (x + r - 4, y - r / 2), (x - 2, y + r * 0.7)], c + (a,))
    PW.spaced(d, (cw - 90) * K, 1020 * K, f"{likes:,}", font("InterDisplay-Bold.otf", 30 * K), (255, 255, 255, 255), 1 * K)
    for i, (txt, t0) in enumerate((("BEST POSE EVER", 0.2), ("KING!!", 0.55), ("CAN HE SWIM? LOL", 0.9))):
        if u > t0:
            y = 940 - 60 * i
            rrect(d, (40, y, 40 + 21 * len(txt) + 30, y + 46), 18, (0, 0, 0, 150))
            PW.spaced(d, (55 + 10.5 * len(txt)) * K, (y + 8) * K, txt, font("Inter-SemiBold.otf", 26 * K), (255, 255, 255, 255), 1 * K)
    rrect(d, (40, 140, 330, 190), 16, (230, 40, 70, 235))
    PW.spaced(d, 185 * K, 148 * K, "LAPS SWUM: 0", font("InterDisplay-Bold.otf", 28 * K), (255, 255, 255, 255), 2 * K)
    return st.resize((cw, ch), Image.LANCZOS)


# ---------------------------------------------------------------- LUCK: an old newspaper
def paper_card(u):
    cw, ch = 820, 1060
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 6, (236, 226, 200, 255))
    SER = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
    from PIL import ImageFont
    f1 = ImageFont.truetype(SER, int(64 * K))
    f2 = ImageFont.truetype(SER, int(50 * K))
    ink = (40, 34, 28, 255)
    PW.spaced(d, cw / 2 * K, 30 * K, "THE BEACH TIMES", f1, ink, 4 * K)
    line(d, [(40, 116), (cw - 40, 116)], ink, 4)
    PW.spaced(d, cw / 2 * K, 124 * K, "SUMMER 2011   -   SPORTS", font("Inter-SemiBold.otf", 22 * K), ink, 3 * K)
    line(d, [(40, 160), (cw - 40, 160)], ink, 2)
    PW.spaced(d, cw / 2 * K, 180 * K, "WAVE CARRIES BOY", f2, ink, 2 * K)
    PW.spaced(d, cw / 2 * K, 240 * K, "TO VICTORY", f2, ink, 2 * K)
    # the photo: halftone grey, a big wave behind the cheering kid
    px0, py0, px1, py1 = 70, 330, cw - 70, 820
    ph = Image.new("RGBA", ((px1 - px0) * K, (py1 - py0) * K), (190, 186, 176, 255))
    pd = ImageDraw.Draw(ph)
    pw_, phh = px1 - px0, py1 - py0
    pd.rectangle((0, 300 * K, pw_ * K, phh * K), (120, 120, 118, 255))
    k = smooth(clamp(u / 1.2))
    for j in range(5):    # the wave curl, rolling in
        r = 220 - j * 30
        cx = lerp(-120, 120, k) + j * 10
        pd.arc(((cx - r) * K, (300 - r) * K, (cx + r) * K, (300 + r) * K), 180, 360, fill=(90, 90, 92, 255), width=int(16 * K))
    sc = S * 1.05
    p = clip(JOY).pts(0.9 + (u * 1.2) % 1.6, x0=0, floor=360, scale=sc, x_lock=pw_ / 2 + 60)
    figure(ph, p, sc, light=(0.4, -0.9), body=(235, 232, 225))
    face(ImageDraw.Draw(ph), p, "happy", 1, 0)
    a = np.asarray(ph.convert("L"), np.float32)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    dots = (np.sin(xx * 0.55) * np.sin(yy * 0.55) * 22)
    a = np.clip(a + dots - 6, 0, 255)
    ph = Image.fromarray(a.astype(np.uint8)).convert("RGBA")
    st.paste(ph, (px0 * K, py0 * K))
    d = ImageDraw.Draw(st)
    d.rectangle((px0 * K, py0 * K, px1 * K, py1 * K), outline=ink, width=int(3 * K))
    for j in range(5):    # columns of text
        y = 850 + j * 34
        line(d, [(70, y), (cw / 2 - 20, y)], (120, 110, 96, 255), 8)
        line(d, [(cw / 2 + 20, y), (cw - 70, y)], (120, 110, 96, 255), 8)
    if u > 0.9:
        a_ = smooth(clamp((u - 0.9) / 0.2))
        PW.spaced(d, (cw / 2) * K, 760 * K, '"I DIDN\'T EVEN SWIM!"', font("InterDisplay-Bold.otf", int(46 * K)), (200, 40, 40, int(255 * a_)), 2 * K)
    return st.resize((cw, ch), Image.LANCZOS)


# ---------------------------------------------------------------- TALENT: a CRT home video of a short kids' race
def crt_card(u):
    cw, ch = 900, 820
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 40, (54, 50, 46, 255))
    rrect(d, (40, 40, cw - 40, ch - 140), 60, (20, 40, 30, 255))
    sx0, sy0, sx1, sy1 = 60, 60, cw - 60, ch - 160
    sw, sh = sx1 - sx0, sy1 - sy0
    scr = Image.new("RGBA", (sw * K, sh * K), (0, 0, 0, 255))
    sd = ImageDraw.Draw(scr)
    pool(sd, 0, 0, sw, sh, 230)
    for j in range(3):
        line(sd, [(0, 330 + j * 90), (sw, 330 + j * 90)], (240, 80, 80, 220), 5)
    line(sd, [(sw - 70, 230), (sw - 70, sh)], (250, 250, 250, 255), 6)            # the wall: 25 M
    PW.spaced(sd, (sw - 70) * K, 190 * K, "25 M", font("InterDisplay-Bold.otf", 34 * K), (30, 60, 90, 255), 2 * K)
    sc = S * 0.6
    for i, (lane, spd) in enumerate(((300, 0.55), (390, 0.5), (480, 1.0))):
        x = 80 + u * 380 * spd
        x = min(x, sw - 120)
        p = side_swim(SW := 15.5 + (u * (1.6 if i == 2 else 0.9) + i * 0.4) % 15.5, x, lane, sc)
        if i == 2:
            person(scr, "TALENT", p, sc, "happy")
        else:
            figure(scr, p, sc, light=(0.4, -0.9), body=(170, 170, 180))
            face(ImageDraw.Draw(scr), p, "tired", 1, 0)
    sd = ImageDraw.Draw(scr)
    if u > 1.0:
        PW.spaced(sd, sw / 2 * K, 60 * K, "1ST PLACE!", font("InterDisplay-Bold.otf", 56 * K), (255, 230, 120, 255), 4 * K)
    scr = scr.resize((sw, sh), Image.LANCZOS)
    a = np.asarray(scr.convert("RGB"), np.float32)
    a = a * np.array([0.9, 1.05, 0.9]) + 10
    a[::3] *= 0.75
    a += np.random.default_rng(int(u * 30)).normal(0, 8, a.shape)
    scr = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, sw, sh), 50, fill=255)
    out = st.resize((cw, ch), Image.LANCZOS)
    out.paste(scr, (sx0, sy0), m)
    d = ImageDraw.Draw(out)
    if int(u * 3) % 2 == 0:
        d.ellipse((sx0 + 40, sy0 + 34, sx0 + 62, sy0 + 56), fill=(230, 40, 40, 255))
    PW.spaced(d, sx0 + 120, sy0 + 30, "REC", font("InterDisplay-Bold.otf", 32), (255, 255, 255, 255), 3)
    PW.spaced(d, sx1 - 120, sy1 - 60, "2009", font("InterDisplay-Bold.otf", 34), (255, 255, 255, 255), 3)
    for k in range(3):
        ell(d, 120 + k * 120, ch - 70, 26, 26, (30, 28, 26, 255))
    for k in range(6):
        line(d, [(cw - 300, ch - 110 + k * 16), (cw - 80, ch - 110 + k * 16)], (30, 28, 26, 255), 5)
    return out


CARDS = {"EGO": phone_card, "LUCK": paper_card, "TALENT": crt_card}


def _underwater(u):
    """the memory world: deep teal water, light rays from the surface, rising bubbles"""
    a = np.zeros((H // 4, W // 4, 3), np.float32)
    k = np.linspace(0, 1, a.shape[0])[:, None, None]
    a[:] = np.array([20, 110, 130]) * (1 - k) + np.array([2, 18, 34]) * k
    bg = Image.fromarray(a.astype(np.uint8)).convert("RGBA").resize((W, H), Image.BILINEAR)
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for j in range(7):
        x = 80 + j * 160 + 60 * math.sin(u * 0.8 + j * 1.7)
        w = 40 + 30 * math.sin(j * 2.3)
        rd.polygon([(x - w, 0), (x + w, 0), (x + w * 3 + 200, H), (x - w + 200, H)], (180, 255, 240, 28))
    bg.alpha_composite(rays.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(bg)
    rng = np.random.default_rng(5)
    for j in range(70):
        x0, sp, r = rng.uniform(0, W), rng.uniform(160, 420), rng.uniform(4, 16)
        y = H + 40 - ((rng.uniform(0, H) + u * sp) % (H + 80))
        x = x0 + 14 * math.sin(u * 3 + j)
        d.ellipse((x - r, y - r, x + r, y + r), outline=(200, 255, 245, 150), width=2)
        d.ellipse((x - r * 0.4, y - r * 0.6, x - r * 0.1, y - r * 0.3), fill=(255, 255, 255, 170))
    return bg


def _ripple(im, amt, u):
    """a water ripple over a whole frame (amt 0..1)"""
    if amt <= 0.01:
        return im
    a = np.asarray(im.convert("RGB"))
    yy = np.arange(H)
    off = (amt * 46 * np.sin(yy / 38.0 + u * 22)).astype(int)
    out = np.empty_like(a)
    for y in range(0, H, 4):
        out[y:y + 4] = np.roll(a[y:y + 4], off[y], axis=1)
    return Image.fromarray(out).convert("RGBA")


def _base(u, freeze, total):
    """dive under: the race frame ripples and sinks into the underwater memory world, and back up at the end"""
    k_in = float(smooth(clamp(u / 0.3)))
    k_out = float(1 - smooth(clamp((u - (total - 0.25)) / 0.25)))
    world = _underwater(u)
    if k_in < 1 or k_out < 1:
        m = min(k_in, k_out)
        fr = _ripple(freeze, 1 - m + 0.3 * (1 - m), u)
        a = np.asarray(fr.convert("RGB"), np.float32) * (1 - m) + np.asarray(world.convert("RGB"), np.float32) * m
        world = Image.fromarray(a.astype(np.uint8)).convert("RGBA")
    return world, k_in, k_out


def _place(bg, card, k_in, k_out, cy=1010, u=0.0):
    """the memory floats up from the depth, swaying, with a soft teal glow behind it"""
    s = (0.82 + 0.18 * k_in) * k_out + 0.001
    rot = 3.0 * math.sin(u * 2.2) + (1 - k_in) * 6
    c = card.resize((max(2, int(card.width * s)), max(2, int(card.height * s))), Image.BILINEAR).rotate(rot, expand=True, resample=Image.BILINEAR)
    a = c.split()[3].point(lambda v: int(v * k_in * k_out))
    c.putalpha(a)
    y = cy + (1 - k_in) * 320 + 14 * math.sin(u * 2.8)
    glow = Image.new("RGBA", c.size, (120, 255, 230, 0))
    glow.putalpha(a.point(lambda v: int(v * 0.5)))
    big = Image.new("RGBA", (c.width + 160, c.height + 160), (0, 0, 0, 0))
    big.alpha_composite(glow, (80, 80))
    big = big.filter(ImageFilter.GaussianBlur(40))
    bg.alpha_composite(big, (int(W // 2 - big.width // 2), int(y - big.height // 2)))
    bg.alpha_composite(c, (int(W // 2 - c.width // 2), int(y - c.height // 2)))


def _title(bg, nm, line1, line2=None, a=1.0, a2=1.0, col2=None):
    """the name in its coloured tag, the line under it glowing teal"""
    if a <= 0.01:
        return
    lay = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lab = {"YOU": "DISCIPLINE"}.get(nm, nm)
    f_ = font("InterDisplay-Bold.otf", 44)
    tw = f_.getlength(lab) + 5 * len(lab)
    d.rounded_rectangle((W / 2 - tw / 2 - 26, 150, W / 2 + tw / 2 + 26, 222), 36, fill=COL[nm] + (240,))
    PW.spaced(d, W / 2, 160, lab, f_, (255, 255, 255, 255), 5)
    gl = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    for txt, y, sz, al, cc in ((line1, 262, 60, 1.0, (255, 255, 255)), (line2, 344, 66, a2, col2 or (150, 255, 230))):
        if txt and al > 0.01:
            PW.spaced(gd, W / 2, y, txt, font("InterDisplay-Bold.otf", sz), (120, 255, 230, int(200 * al)), 3)
            PW.spaced(d, W / 2, y, txt, font("InterDisplay-Bold.otf", sz), cc + (int(255 * al),), 3)
    lay.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)), (0, 0))
    lay2 = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    lay2.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)))
    lay2.alpha_composite(lay)
    if a < 0.999:
        lay2.putalpha(lay2.split()[3].point(lambda v: int(v * a)))
    bg.alpha_composite(lay2)


def flashback(nm, u, freeze):
    u = float(u)
    if nm == "YOU":
        return flashback_you(u, freeze)
    bg, k_in, k_out = _base(u, freeze, FB_DUR)
    _place(bg, CARDS[nm](u), k_in, k_out, u=u)
    _title(bg, nm, CAPTION[nm], a=k_in * k_out)
    return bg


# ---------------------------------------------------------------- DISCIPLINE: 5:00 AM, an empty pool, the 10 m board
SPLIT = 2.0      # laps until here, then the board


def pool_card(u):
    cw, ch = 900, 1180
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 30, (16, 18, 26, 255))
    inner = Image.new("RGBA", st.size, (0, 0, 0, 0))
    idd = ImageDraw.Draw(inner)
    if u < SPLIT:
        pool(idd, 14, 14, cw - 14, ch - 14, 520, dark=True)
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))     # one lamp over the pool
        ImageDraw.Draw(g).ellipse((250 * K, 300 * K, 650 * K, 760 * K), (120, 200, 255, 90))
        inner.alpha_composite(g.filter(ImageFilter.GaussianBlur(50 * K)))
        idd = ImageDraw.Draw(inner)
        rrect(idd, (cw / 2 - 150, 90, cw / 2 + 150, 190), 12, (8, 8, 10, 255))     # wall clock
        PW.spaced(idd, (cw / 2) * K, 104 * K, "5:00 AM", font("InterDisplay-Bold.otf", 62 * K), (255, 70, 60, 255), 3 * K)
        for j in range(4):
            line(idd, [(14, 640 + j * 130), (cw - 14, 640 + j * 130)], (220, 70, 70, 200), 5)
        # him, lap after lap: back and forth along the middle lane
        lap = (u * 1.25) % 2.0
        fwd = lap < 1.0
        x = lerp(120, cw - 120, lap if fwd else 2.0 - lap)
        sc = S * 0.8
        p = side_swim(15.5 + (u * 1.5) % 15.5, x, 715, sc, 1 if fwd else -1)
        person(inner, "YOU", p, sc, "determined", 1 if fwd else -1)
    else:
        v = u - SPLIT
        # the 10 m board, looking down at the water, DAY 1
        idd.rectangle((14 * K, 14 * K, (cw - 14) * K, (ch - 14) * K), (24, 30, 48, 255))
        pool(idd, 14, 820, cw - 14, ch - 14, 900, dark=True)
        idd.rectangle((14 * K, 470 * K, 140 * K, 900 * K), (50, 56, 72, 255))     # the tower
        rrect(idd, (14, 450, 500, 482), 6, (230, 230, 236, 255))                  # the board
        PW.spaced(idd, 80 * K, 500 * K, "10 M", font("InterDisplay-Bold.otf", 40 * K), (255, 220, 120, 255), 2 * K)
        sc = S * 1.35
        if v < 0.75:     # trembling at the edge
            p = clip(SCARED).pts(0.6 + v * 1.4, x0=0, floor=450, scale=sc, x_lock=410 + 4 * math.sin(v * 60))
            person(inner, "YOU", p, sc, "nervous")
        else:            # and he jumps
            k = clamp((v - 0.75) / 0.8)
            ct = lerp(0.95, 1.6, min(1.0, k / 0.4))
            p = clip(JUMP).pts(ct, x0=0, floor=450, scale=sc, x_lock=440 + 200 * k)
            dy = 560 * max(0.0, (k - 0.3) / 0.7) ** 2
            p = {kk: (x, y + dy) for kk, (x, y) in p.items()}
            person(inner, "YOU", p, sc, "determined")
            if k > 0.95:
                for j in range(20):
                    a = j / 20 * math.pi
                    ell(idd, 590 + 120 * math.cos(a), 900 - 90 * math.sin(a) * (1 - (k - 0.95) * 4), 8, 8, (220, 240, 255, 220))
        rrect(idd, (cw - 300, 60, cw - 50, 140), 14, (255, 255, 255, 235))
        PW.spaced(idd, (cw - 175) * K, 72 * K, "DAY 1", font("InterDisplay-Bold.otf", 52 * K), (200, 40, 40, 255), 3 * K)
    m = Image.new("L", st.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((14 * K, 14 * K, (cw - 14) * K, (ch - 14) * K), 22 * K, fill=255)
    st.paste(inner, (0, 0), m)
    return st.resize((cw, ch), Image.LANCZOS)


def flashback_you(u, freeze):
    bg, k_in, k_out = _base(u, freeze, YOU_DUR)
    _place(bg, pool_card(u), k_in, k_out, cy=1120, u=u)
    a_ = k_in * k_out
    if u < SPLIT:
        _title(bg, "YOU", "10,000 LAPS NOBODY SAW.", a=a_)
        d = ImageDraw.Draw(bg)
        p = clamp(u / (SPLIT - 0.1))
        laps = int(lerp(1, 10000, p ** 1.7))
        days = int(lerp(1, 900, p ** 1.7))
        for i, (lab, n) in enumerate((("LAPS", laps), ("EARLY MORNINGS", days))):
            x = 300 + i * 480
            PW.spaced(d, x, 370, lab, font("Inter-SemiBold.otf", 28), (200, 255, 240, int(255 * a_)), 6)
            PW.spaced(d, x, 404, f"{n:,}", font("InterDisplay-Bold.otf", 96), (255, 255, 255, int(255 * a_)), 2)
    else:
        v = u - SPLIT
        _title(bg, "YOU", "SCARED EVERY TIME.", "JUMPED ANYWAY.", a=a_, a2=smooth(clamp((v - 0.6) / 0.2)), col2=(246, 200, 90))
    return bg


if __name__ == "__main__":
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    frz = Image.new("RGBA", (W, H), (30, 30, 60, 255))
    shots = [flashback("EGO", 1.0, frz), flashback("LUCK", 1.2, frz), flashback("TALENT", 1.2, frz), flashback("YOU", 1.2, frz),
             flashback("YOU", 2.5, frz), flashback("YOU", 3.2, frz)]
    sheet = Image.new("RGB", (270 * 6, 480))
    for i, s in enumerate(shots):
        sheet.paste(s.convert("RGB").resize((270, 480), Image.LANCZOS), (270 * i, 0))
    sheet.save(os.path.join(here, "lighthouse", "fb.png"))
    print("ok")
