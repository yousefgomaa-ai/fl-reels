import sys, math, subprocess
sys.path.insert(0, "/home/user/fl-reels/stick")
import numpy as np
from PIL import Image, ImageDraw
from compare import figure, ik, K, W, H
from tryagain2 import clip
from money_chars import S
from money import text
from perfect_wave import smooth
F = 1500
def plank(x, t, forearm=True, push=None, seed=0):
    """side view facing +x; hands at x. push: 0 = up (arms straight), 1 = chest at the floor"""
    sc = S * 1.6
    if forearm:
        el = (x - 8 * sc, F - 6 * sc); hd = (x + 34 * sc, F - 6 * sc)
        neck = (el[0], el[1] - 40 * sc)
    else:
        k = 0 if push is None else push
        hd = (x, F - 6 * sc)
        neck = (x - 4 * sc, F - (80 - 55 * k) * sc)
    tr = 1.6 * math.sin(t * 43 + seed) + 1.0 * math.sin(t * 71 + seed)
    neck = (neck[0], neck[1] + tr * 0.5)
    foot = (neck[0] - 210 * sc, F - 8 * sc)
    dx, dy = neck[0] - foot[0], neck[1] - foot[1]
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    hip = (neck[0] - ux * 104 * sc, neck[1] - uy * 104 * sc + tr)
    knee = (hip[0] - ux * 56 * sc, hip[1] - uy * 56 * sc + tr * 0.6)
    head = (neck[0] + ux * 40 * sc, neck[1] + uy * 40 * sc - 18 * sc)
    p = {"head": head, "neck": neck, "hip": hip, "kl": knee, "kr": (knee[0] + 3, knee[1] + 2), "fl": foot, "fr": (foot[0] + 4, foot[1]),
         "hl": hd, "hr": (hd[0] + 4, hd[1])}
    if forearm:
        p["el"] = el; p["er"] = (el[0] + 4, el[1])
    else:
        e = ik(neck, hd, 42 * sc, 40 * sc, -1)
        p["el"] = e; p["er"] = (e[0] + 4, e[1])
    return p, sc
def real_push(x, t):
    sc = S * 1.6
    tt = 1.6 + (0.35 * (0.5 - 0.5 * math.cos(t * 2.4)))
    p = clip("140/140_01").pts(tt, floor=F, scale=sc, x_lock=x - 120 * sc, facing=-1)
    low = max(v[1] for v in p.values()) + 9 * sc
    return {k: (v[0], v[1] + F - low) for k, v in p.items()}, sc
def frame(t):
    st = Image.new("RGBA", (W * K, H * K), (20, 20, 26, 255))
    d = ImageDraw.Draw(st)
    for y in (F - 600 * 0 ,):
        pass
    p, sc = plank(560, t, True); figure(st, {k: (v[0], v[1] - 900) for k, v in p.items()}, sc)
    p, sc = plank(560, t, False, push=0.5 - 0.5 * math.cos(t * 3.0), seed=2); figure(st, {k: (v[0], v[1] - 450) for k, v in p.items()}, sc)
    p, sc = real_push(560, t); figure(st, p, sc)
    im = st.resize((W, H), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    for y, s_ in ((420, "A: FOREARM PLANK (code + tremble)"), (870, "B: PUSH-UPS (code, arms by IK)"), (1320, "C: REAL CAPTURE 140_01 (push off the floor)")):
        dd.text((60, y), s_, fill=(255, 255, 0))
    for y in (F - 900, F - 450, F):
        dd.line((0, y, W, y), fill=(120, 120, 130), width=3)
    return np.asarray(im.convert("RGB"))
if __name__ == "__main__":
    out = sys.argv[1]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", out], stdin=subprocess.PIPE)
    for i in range(150):
        p.stdin.write(frame(i / 30).tobytes())
    p.stdin.close(); p.wait()
    Image.fromarray(frame(0.6)).resize((540, 960)).save(out.replace(".mp4", ".png"))
