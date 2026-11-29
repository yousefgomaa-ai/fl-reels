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


# ---------------------------------------------------------------- DISCIPLINE: the training notebook
HURD, TRIP, DIVE = "127/127_25", "104/104_13", "090/90_16"
YOU_DUR = 2.9
DAYS = [1, 9, 23, 47, 88, 140, 211, 300, 365]


def dur(nm):
    return YOU_DUR if nm == "YOU" else FB_DUR


def sketch(d, p, w=3, col=(70, 70, 76), jitter=0.0, seed=0):
    rng = np.random.default_rng(seed)
    j = lambda q: (q[0] + rng.uniform(-jitter, jitter), q[1] + rng.uniform(-jitter, jitter))   # noqa
    for a, b in (("hip", "neck"), ("neck", "el"), ("el", "hl"), ("neck", "er"), ("er", "hr"), ("hip", "kl"), ("kl", "fl"),
                 ("hip", "kr"), ("kr", "fr")):
        line(d, [j(p[a]), j(p[b])], col + (230,), w)
    hx, hy = p["head"]
    r = 11 * w / 3
    d.ellipse(((hx - r) * K, (hy - r) * K, (hx + r) * K, (hy + r) * K), outline=col + (230,), width=int(w * K * 0.8))


def attempt(d, cx, fl, sc, fall, k, seed):
    """one small pencil attempt at a hurdle: k 0..1 through the try"""
    hx = cx + 26 * sc / S
    line(d, [(hx - 4, fl), (hx - 4, fl - 60 * sc / S)], (90, 90, 96, 230), 3)
    line(d, [(hx + 22, fl), (hx + 22, fl - 60 * sc / S)], (90, 90, 96, 230), 3)
    line(d, [(hx - 10, fl - 60 * sc / S), (hx + 28, fl - 60 * sc / S)], (200, 60, 60, 230), 5)
    if fall:
        u = k * 1.2
        p = clip(TRIP).pts(lerp(0.62, 1.18, clamp(u / 0.55)), x0=0, floor=fl, scale=sc, x_lock=cx, facing=-1)
        if u > 0.5:
            q = clip(DIVE).pts(lerp(3.3, 3.95, clamp((u - 0.5) / 0.5)), x0=0, floor=fl, scale=sc, x_lock=cx + 10, facing=1)
            p = {kk: (lerp(p[kk][0], q[kk][0], smooth(clamp((u - 0.5) / 0.2))), lerp(p[kk][1], q[kk][1], smooth(clamp((u - 0.5) / 0.2)))) for kk in p}
            low = max(y for _, y in p.values())
            p = {kk: (x, y + (fl - low) * smooth(clamp((u - 0.6) / 0.3))) for kk, (x, y) in p.items()}
    else:
        p = clip(HURD).pts(lerp(0.5, 1.15, k), x0=0, floor=fl, scale=sc, x_lock=cx - 40 * sc / S + 80 * sc / S * k)
    sketch(d, p, 4, jitter=0.6, seed=seed)


def notebook_card(u):
    cw, ch = 940, 1180
    st = Image.new("RGBA", (cw * K, ch * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    rrect(d, (0, 0, cw, ch), 20, (60, 40, 30, 255))                      # cover
    rrect(d, (20, 16, cw - 20, ch - 16), 10, (246, 240, 222, 255))          # page
    for y in range(160, ch - 30, 44):                                       # ruled lines
        line(d, [(70, y), (cw - 40, y)], (170, 200, 230, 160), 2)
    line(d, [(110, 30), (110, ch - 30)], (230, 120, 120, 200), 3)           # margin
    for y in range(40, ch - 20, 60):                                        # spiral
        ell(d, 20, y, 12, 12, (40, 40, 46, 255))
    n_pages = len(DAYS) - 1
    last = u >= 2.1
    page = min(n_pages - 1, int(u / (2.1 / n_pages)))
    pu = (u % (2.1 / n_pages)) / (2.1 / n_pages)
    hand = font("Inter-SemiBold.otf", 46 * K)
    if not last:
        day = DAYS[page]
        PW.spaced(d, (cw / 2) * K, 70 * K, f"DAY {day}", hand, (40, 40, 60, 255), 3 * K)
        # 6 attempts on the page, most of them falls (fewer and fewer as the days go)
        rng = np.random.default_rng(page)
        for i in range(6):
            cx = 200 + (i % 3) * 270
            fl = 560 + (i // 3) * 440
            fall = rng.uniform() < lerp(0.95, 0.5, page / (n_pages - 1))
            attempt(d, cx, fl, S * 0.85, fall, clamp(pu * 1.4 - i * 0.05), page * 10 + i)
            if fall:
                PW.spaced(d, (cx + 30) * K, (fl + 24) * K, "X", font("InterDisplay-Bold.otf", 56 * K), (220, 50, 50, 230), 0)
        # tally marks in the margin: the page fills up
        for t_ in range(min(40, 6 + page * 5)):
            x = 34 + (t_ % 5) * 12 if t_ % 5 != 4 else 34
            yb = 180 + (t_ // 5) * 60
            if t_ % 5 == 4:
                line(d, [(28, yb + 30), (90, yb + 4)], (60, 60, 70, 230), 3)
            else:
                line(d, [(x + 20, yb), (x + 20, yb + 40)], (60, 60, 70, 230), 3)
    else:
        k = smooth(clamp((u - 2.1) / 0.6))
        PW.spaced(d, (cw / 2) * K, 70 * K, "DAY 365", hand, (40, 40, 60, 255), 3 * K)
        g = Image.new("RGBA", st.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((150 * K, 300 * K, (cw - 150) * K, 1000 * K), (255, 210, 110, int(120 * k)))
        st.alpha_composite(g.filter(ImageFilter.GaussianBlur(60 * K)))
        d = ImageDraw.Draw(st)
        fl = 900
        hx = cw / 2 + 60
        for zz in (-1, 1):         # the burning hurdle, big
            line(d, [(hx + zz * 70, fl), (hx + zz * 70, fl - 200)], (90, 90, 96, 255), 6)
            for f_ in range(4):
                h_ = 50 + 25 * math.sin(u * 14 + f_ + zz)
                poly(d, [(hx + zz * 70 - 14, fl - 200), (hx + zz * 70 + 14, fl - 200), (hx + zz * 70, fl - 200 - h_)], (255, 140, 40, 230))
        line(d, [(hx - 80, fl - 200), (hx + 80, fl - 200)], (200, 60, 60, 255), 8)
        p = clip(HURD).pts(lerp(0.55, 1.05, k), x0=0, floor=fl, scale=S * 1.6, x_lock=cw / 2 - 105 + 330 * k)
        sketch(d, p, 6, col=(150, 110, 30), jitter=0.8, seed=99)
    return st.resize((cw, ch), Image.LANCZOS)


def flashback_you(u, freeze):
    u = float(u)
    k_in = float(smooth(clamp(u / 0.25)))
    k_out = float(1 - smooth(clamp((u - (YOU_DUR - 0.2)) / 0.2)))
    z = 1 + 0.12 * k_in
    bg = freeze.resize((int(W * z), int(H * z)), Image.BILINEAR)
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    a = np.asarray(bg.convert("RGB"), np.float32)
    g = a.mean(axis=2, keepdims=True)
    a = (g * 0.7 + a * 0.3) * (1 - 0.6 * k_in)
    bg = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA").filter(ImageFilter.GaussianBlur(6 * k_in))
    card = notebook_card(u)
    s = (0.55 + 0.45 * k_in) * k_out + 0.001
    c = card.resize((max(2, int(card.width * s)), max(2, int(card.height * s))), Image.BILINEAR).rotate((1 - k_in) * -6, expand=True,
                                                                                                         resample=Image.BILINEAR)
    bg.alpha_composite(c, (W // 2 - c.width // 2, 1040 - c.height // 2))
    d = ImageDraw.Draw(bg)
    # the counters
    p = clamp(u / 2.1)
    att = int(lerp(1, 2400, p ** 1.6))
    fal = int(lerp(1, 1000, p ** 1.6))
    for i, (lab, n, col) in enumerate((("ATTEMPTS", att, (246, 246, 250)), ("FALLS", fal, (240, 80, 70)))):
        x = 300 + i * 480
        PW.spaced(d, x, 300, lab, font("Inter-SemiBold.otf", 28), (210, 214, 230, int(255 * k_in * k_out)), 6)
        PW.spaced(d, x, 336, f"{n:,}", font("InterDisplay-Bold.otf", 96), col + (int(255 * k_in * k_out),), 2)
    text(bg, W / 2, 130, "DISCIPLINE,", 70, col=GOLD, a=k_in * k_out)
    if u < 2.1:
        text(bg, W / 2, 210, "HE FELL 1,000 TIMES IN PRACTICE.", 50, col=(246, 240, 226), a=smooth(clamp((u - 0.3) / 0.25)) * k_out)
    else:
        text(bg, W / 2, 210, "SO HE DIDN'T FALL TODAY.", 62, col=GOLD, a=smooth(clamp((u - 2.15) / 0.2)) * k_out)
    return bg
