"""Flashbacks for the obstacle race, a new look for each one - the medium tells why he fell:
EGO   - a live-stream phone screen: he dances for the camera instead of training, likes climbing. HE TRAINED FOR LIKES.
LUCK  - a gold scratch ticket: WINNER, WINNER... he cheers. EVERYTHING CAME BY LUCK.
TALENT- an old CRT home video (REC, 2009): as a kid he wins a race without trying. IT ALWAYS CAME EASY.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import perfect_wave as PW
from compare import ell, line, poly, rrect, figure, K, W, H
from perfect_wave import clamp, font, lerp, prog, smooth
from money_chars import S, GOLD, face, outfit
from money import text
from tryagain2 import clip

COL = {"EGO": (140, 80, 200), "LUCK": (70, 175, 95), "TALENT": (222, 178, 60)}
DANCE, JOY, RUN = "093/93_03", "079/79_69", "009/09_01"
FB_DUR = 1.7
CAPTION = {"EGO": "HE TRAINED FOR LIKES.", "LUCK": "IT ALL CAME BY LUCK.", "TALENT": "IT ALWAYS CAME EASY."}


def person(st, nm, p, sc, expr, f=1):
    figure(st, p, sc, light=(0.4, -0.9))
    d = ImageDraw.Draw(st)
    outfit(d, p, COL[nm], f, legs=False)
    face(d, p, expr, f, 0.0)
    if nm == "EGO":
        hx, hy = p["head"]
        z = sc / S
        rrect(d, (hx - 4 * z, hy - 10 * z, hx + 30 * z, hy + 2 * z), 4, (12, 12, 16, 255))


def phone_card(u):
    """EGO: a live stream"""
    cw, ch = 640, 1100
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 60, (14, 14, 18, 255))
    rrect(d, (16, 16, cw - 16, ch - 16), 48, (60, 30, 80, 255))
    # the room: a ring light, a mirror
    g = Image.new("RGBA", st.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(((cw / 2 - 210) * K, 230 * K, (cw / 2 + 210) * K, 650 * K), (255, 180, 240, 90))
    st.alpha_composite(g.filter(ImageFilter.GaussianBlur(30 * K)))
    d = ImageDraw.Draw(st)
    d.ellipse(((cw / 2 - 170) * K, 270 * K, (cw / 2 + 170) * K, 610 * K), outline=(255, 235, 250, 255), width=int(14 * K))
    d.rectangle((16 * K, 880 * K, (cw - 16) * K, 900 * K), (90, 50, 110, 255))
    # him, dancing for the camera
    sc = S * 1.25
    p = clip(DANCE).pts(0.5 + (u * 1.6) % 2.6, x0=0, floor=880, scale=sc, x_lock=cw / 2)
    person(st, "EGO", p, sc, "smug")
    d = ImageDraw.Draw(st)
    # top bar: avatar, handle, LIVE
    ell(d, 70, 80, 26, 26, COL["EGO"] + (255,))
    PW.spaced(d, 190 * K, 64 * K, "@EGO_OFFICIAL", font("Inter-SemiBold.otf", 26 * K), (255, 255, 255, 255), 2 * K)
    rrect(d, (cw - 140, 60, cw - 50, 100), 10, (230, 40, 70, 255))
    PW.spaced(d, (cw - 95) * K, 66 * K, "LIVE", font("InterDisplay-Bold.otf", 24 * K), (255, 255, 255, 255), 2 * K)
    # likes climbing + floating hearts
    likes = int(lerp(120, 48200, smooth(clamp(u / FB_DUR))))
    rng = np.random.default_rng(7)
    for k in range(14):
        tau = (u * 1.2 + k / 14) % 1.0
        x = cw - 90 + 30 * math.sin(k * 2.1 + tau * 6)
        y = 980 - 520 * tau
        r = 16 + 6 * (k % 3)
        c = [(255, 60, 100), (255, 120, 160), (255, 200, 80)][k % 3]
        d.ellipse(((x - r) * K, (y - r) * K, (x) * K, (y) * K), c + (int(255 * (1 - tau)),))
        d.ellipse(((x - 4) * K, (y - r) * K, (x + r - 4) * K, (y) * K), c + (int(255 * (1 - tau)),))
        poly(d, [(x - r, y - r / 2), (x + r - 4, y - r / 2), (x - 2, y + r * 0.7)], c + (int(255 * (1 - tau)),))
    PW.spaced(d, (cw - 90) * K, 1000 * K, f"{likes:,}", font("InterDisplay-Bold.otf", 30 * K), (255, 255, 255, 255), 1 * K)
    for i, (txt, t0) in enumerate((("SO COOL", 0.2), ("GOAT!!", 0.55), ("TRAIN? LOL", 0.9))):
        if u > t0:
            y = 940 - i * 0 - 60 * (i)
            rrect(d, (40, y, 40 + 24 * len(txt) + 30, y + 46), 18, (0, 0, 0, 140))
            PW.spaced(d, (55 + 12 * len(txt)) * K, (y + 8) * K, txt, font("Inter-SemiBold.otf", 26 * K), (255, 255, 255, 255), 1 * K)
    return st.resize((cw, ch), Image.LANCZOS)


def ticket_card(u):
    """LUCK: a gold scratch ticket"""
    cw, ch = 760, 1040
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 24, (236, 190, 70, 255))
    rrect(d, (18, 18, cw - 18, ch - 18), 18, (250, 214, 100, 255))
    for y in range(40, ch - 20, 46):              # perforated edges
        ell(d, 0, y, 12, 12, (0, 0, 0, 0))
        ell(d, cw, y, 12, 12, (0, 0, 0, 0))
    PW.spaced(d, cw / 2 * K, 40 * K, "LUCKY TICKET", font("InterDisplay-Bold.otf", 58 * K), (120, 60, 10, 255), 6 * K)
    # three scratch fields, scratched one by one
    for i in range(3):
        x0, y0 = 60 + i * 220, 600
        rrect(d, (x0, y0, x0 + 200, y0 + 150), 14, (255, 248, 220, 255))
        PW.spaced(d, (x0 + 100) * K, (y0 + 48) * K, "WIN", font("InterDisplay-Bold.otf", 56 * K), (200, 40, 40, 255), 4 * K)
        k = smooth(clamp((u - 0.15 - i * 0.3) / 0.35))
        if k < 1:      # the silver layer, scratched off left to right
            rrect(d, (x0 + 200 * k, y0, x0 + 200, y0 + 150), 14, (180, 184, 196, 255))
            for j in range(6):
                line(d, [(x0 + 200 * k + 8, y0 + 20 + j * 22), (x0 + 192, y0 + 20 + j * 22)], (160, 164, 176, 255), 3)
    if u > 1.1:
        a = smooth(clamp((u - 1.1) / 0.2))
        PW.spaced(d, cw / 2 * K, 800 * K, "WINNER!", font("InterDisplay-Bold.otf", int(110 * K * (0.8 + 0.2 * a))), (200, 40, 40, int(255 * a)), 6 * K)
    # him cheering, coins falling
    sc = S * 1.15
    p = clip(JOY).pts(0.9 + (u * 1.2) % 1.6, x0=0, floor=560, scale=sc, x_lock=cw / 2)
    person(st, "LUCK", p, sc, "happy")
    d = ImageDraw.Draw(st)
    rng = np.random.default_rng(3)
    for k in range(16):
        x = rng.uniform(40, cw - 40)
        y = (rng.uniform(0, 500) + u * 500) % 560 + 120
        ell(d, x, y, 14, 14, (255, 220, 80, 255))
        ell(d, x, y, 9, 9, (230, 170, 40, 255))
    return st.resize((cw, ch), Image.LANCZOS)


def crt_card(u):
    """TALENT: an old home video"""
    cw, ch = 900, 820
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 40, (54, 50, 46, 255))
    rrect(d, (40, 40, cw - 40, ch - 140), 60, (20, 40, 30, 255))
    # the video: a sunny school track, the kid flies past the others
    sx0, sy0, sx1, sy1 = 60, 60, cw - 60, ch - 160
    scr = Image.new("RGBA", ((sx1 - sx0) * K, (sy1 - sy0) * K), (120, 170, 220, 255))
    sd = ImageDraw.Draw(scr)
    sw, sh = sx1 - sx0, sy1 - sy0
    sd.rectangle((0, 330 * K, sw * K, sh * K), (190, 90, 70, 255))
    for j in range(3):
        line(sd, [(0, 360 + j * 50), (sw, 360 + j * 50)], (240, 240, 240, 200), 3)
    sc = S * 0.75
    dist = u * 520
    for i, (lane, sp) in enumerate(((390, 0.62), (440, 0.6), (490, 1.0))):
        x = 60 + dist * sp
        p = clip(RUN).pts(0.3 + ((x / 300) % 1.0) * 0.742, x0=0, floor=lane, scale=sc * (0.9 + 0.05 * i), x_lock=x)
        if i == 2:
            person(scr, "TALENT", p, sc, "happy")
        else:
            figure(scr, p, sc, light=(0.4, -0.9), body=(170, 170, 180))
            face(ImageDraw.Draw(scr), p, "tired", 1, 0)
    sd = ImageDraw.Draw(scr)
    if u > 1.0:
        PW.spaced(sd, sw / 2 * K, 60 * K, "1ST PLACE", font("InterDisplay-Bold.otf", 56 * K), (255, 230, 120, 255), 4 * K)
    scr = scr.resize((sw, sh), Image.LANCZOS)
    a = np.asarray(scr.convert("RGB"), np.float32)
    a = a * np.array([0.9, 1.05, 0.9]) + 10                       # old tape colours
    a[::3] *= 0.75                                               # scanlines
    a += np.random.default_rng(int(u * 30)).normal(0, 8, a.shape)  # noise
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
    for k in range(3):        # knobs
        ell(d, 120 + k * 120, ch - 70, 26, 26, (30, 28, 26, 255))
    for k in range(6):        # speaker grille
        line(d, [(cw - 300, ch - 110 + k * 16), (cw - 80, ch - 110 + k * 16)], (30, 28, 26, 255), 5)
    return out


CARDS = {"EGO": phone_card, "LUCK": ticket_card, "TALENT": crt_card}


def flashback(nm, u, freeze):
    """freeze: the frozen race frame (RGBA). u: 0..FB_DUR"""
    u = float(u)
    k_in = float(smooth(clamp(u / 0.25)))
    k_out = float(1 - smooth(clamp((u - (FB_DUR - 0.2)) / 0.2)))
    # the frozen frame: zooms in, cold, darker
    z = 1 + 0.12 * k_in
    bg = freeze.resize((int(W * z), int(H * z)), Image.BILINEAR)
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    a = np.asarray(bg.convert("RGB"), np.float32)
    g = a.mean(axis=2, keepdims=True)
    a = (g * 0.7 + a * 0.3) * (1 - 0.55 * k_in)
    bg = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").filter(ImageFilter.GaussianBlur(6 * k_in))
    card = CARDS[nm](u)
    s = (0.55 + 0.45 * k_in) * (0.9 + 0.1 * k_out) * k_out + 0.001
    rot = (1 - k_in) * 8 + (1 - k_out) * -10
    c = card.resize((max(2, int(card.width * s)), max(2, int(card.height * s))), Image.BILINEAR).rotate(rot, expand=True, resample=Image.BILINEAR)
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    sh.putalpha(c.split()[3].point(lambda v: int(v * 0.6)))
    bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)), (W // 2 - c.width // 2 + 14, 990 - c.height // 2 + 24))
    bg.alpha_composite(c, (W // 2 - c.width // 2, 990 - c.height // 2))
    text(bg, W / 2, 230, nm + ",", 70, col=COL[nm], a=k_in * k_out)
    text(bg, W / 2, 320, CAPTION[nm], 58, col=(246, 240, 226), a=smooth(clamp((u - 0.3) / 0.25)) * k_out)
    return bg
