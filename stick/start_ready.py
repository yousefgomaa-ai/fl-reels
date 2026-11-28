#!/usr/bin/env python3
"""START BEFORE YOU'RE READY - the combined cut: road -> river -> sea -> ring, sped up, one music track,
end line. Uses the rendered scene videos (stick/road.mp4 ...) and the scenes' own sound effects (music muted).

    python3 stick/start_ready.py stick/start-before-ready.mp4
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare import W, H  # noqa
from perfect_wave import smooth, prog, write_wav  # noqa
from money import text, put, track  # noqa
from money_chars import GOLD  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES = ["road", "river", "sea", "ring"]
SPEED = 1.33
END = 2.4
SR, FPS = 44100, 30
MUSIC, HIT = "Rynos Theme.mp3", 53.0


def sfx(name):
    m = __import__(name)
    m.put = lambda *a, **k: None          # mute the scene's music, keep its effects
    a = m.audio()
    idx = np.round(np.arange(0, len(a), SPEED)).astype(int)
    idx = idx[idx < len(a)]
    return a[idx]                          # sped up with the picture (pitch goes up a little, like the video)


def main():
    out = sys.argv[1]
    tmp = os.path.join(HERE, "start_ready_tmp")
    os.makedirs(tmp, exist_ok=True)
    parts, durs = [], []
    for s in SCENES:
        p = os.path.join(tmp, s + ".mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, s + ".mp4"), "-an",
                        "-vf", f"setpts=PTS/{SPEED},fps={FPS}", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", p], check=True)
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                 capture_output=True, text=True).stdout)
        parts.append(p)
        durs.append(d)
    # end card
    endp = os.path.join(tmp, "end.mp4")
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", endp], stdin=subprocess.PIPE)
    for i in range(int(END * FPS)):
        t = i / FPS
        im = Image.new("RGBA", (W, H), (4, 5, 10, 255))
        text(im, W / 2, 760, "START BEFORE", 104, a=smooth(prog(t, 0.0, 0.3)))
        text(im, W / 2, 900, "YOU'RE READY.", 104, col=GOLD, a=smooth(prog(t, 0.4, 0.7)))
        pr.stdin.write(np.asarray(im.convert("RGB")).tobytes())
    pr.stdin.close()
    pr.wait()
    parts.append(endp)
    durs.append(END)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    vid = os.path.join(tmp, "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
    total = sum(durs)
    n = int(total * SR)
    a = np.zeros((n, 2))
    t0 = 0.0
    for s, d in zip(SCENES, durs):
        x = sfx(s)
        k = int(t0 * SR)
        m = min(len(x), n - k, int(d * SR))
        a[k:k + m] += x[:m] * 0.8
        t0 += d
    t_end = total - END
    put(a, track(MUSIC, HIT - t_end, total), 0.0, 1.2, fin=0.02, fout=1.0)
    tt = np.arange(n) / SR
    a *= np.clip((total - tt) / 0.5, 0, 1)[:, None]
    a /= max(1.0, np.abs(a).max() / 0.9)
    wav = os.path.join(tmp, "a.wav")
    write_wav(wav, a)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", wav, "-c:v", "copy", "-af", "loudnorm=I=-13:TP=-1.5:LRA=11",
                    "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    subprocess.run(["rm", "-rf", tmp])
    print(out, round(total, 1), [round(d, 1) for d in durs])
    print(f'Credit: Music: "{MUSIC[:-4]}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')


if __name__ == "__main__":
    main()
