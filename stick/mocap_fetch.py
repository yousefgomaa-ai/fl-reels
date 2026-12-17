#!/usr/bin/env python3
"""FETCH AND PREVIEW ANY CMU MOTION-CAPTURE CLIP.

The CMU repo (una-dinosauria/cmu-mocap) holds ~2,550 clips, but only the ones we used before were checked out.
`git checkout` fails on it (sparse checkout); `git show HEAD:data/<subject>/<clip>.bvh` works. This tool wraps that.

    python3 stick/mocap_fetch.py 111_03 133_01 79_93       fetch clips by id
    python3 stick/mocap_fetch.py --find crawl swim lift    search the index text
    python3 stick/mocap_fetch.py --sheet 111_03 [t0 t1]    contact sheet of a clip (2D side view) -> stick/mocap_sheet/<id>.png
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mocap  # noqa

REPO = os.path.abspath(os.path.join(mocap.CMU, ".."))
HERE = os.path.dirname(os.path.abspath(__file__))


def path_of(cid):
    subj = cid.split("_")[0]
    return os.path.join(mocap.CMU, f"{int(subj):03d}", f"{cid.split('_')[0]}_{cid.split('_')[1]}.bvh")


def fetch(cid):
    subj, num = cid.split("_")
    dst = os.path.join(mocap.CMU, f"{int(subj):03d}", f"{int(subj)}_{num}.bvh")
    if os.path.exists(dst) and os.path.getsize(dst) > 1000:
        return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    src = f"HEAD:data/{int(subj):03d}/{int(subj)}_{num}.bvh"
    out = subprocess.run(["git", "-C", REPO, "show", src], capture_output=True)
    if out.returncode != 0:
        raise SystemExit(f"not in the repo: {src}\n{out.stderr.decode()[:200]}")
    open(dst, "wb").write(out.stdout)
    return dst


def find(words):
    txt = open(os.path.join(REPO, "cmu-mocap-index-text.txt"), errors="ignore").read().splitlines()
    for ln in txt:
        if re.match(r"^\d+_\d+\s", ln) and all(w.lower() in ln.lower() for w in words):
            print(ln)


def sheet(cid, t0=None, t1=None, n=10):
    from PIL import Image, ImageDraw
    import tryagain2 as T2
    from compare import figure, K
    dst = fetch(cid)
    subj, num = cid.split("_")
    c = T2.clip(f"{int(subj):03d}/{int(subj)}_{num}")
    t0 = 0.0 if t0 is None else t0
    t1 = c.dur - 0.05 if t1 is None else t1
    sh = Image.new("RGB", (300 * 5, 360 * ((n + 4) // 5)))
    for i in range(n):
        t = t0 + (t1 - t0) * i / max(1, n - 1)
        st = Image.new("RGBA", (300 * K, 360 * K), (36, 40, 66, 255))
        p = c.pts(t, x0=150, floor=300, scale=0.9, facing=1, x_lock=150)
        figure(st, p, 0.9)
        ImageDraw.Draw(st).text((10 * K, 10 * K), f"{cid} {t:.2f}", fill=(255, 255, 0, 255))
        sh.paste(st.resize((300, 360)).convert("RGB"), ((i % 5) * 300, (i // 5) * 360))
    os.makedirs(os.path.join(HERE, "mocap_sheet"), exist_ok=True)
    out = os.path.join(HERE, "mocap_sheet", f"{cid}.png")
    sh.save(out)
    print(out, "dur", round(c.dur, 2))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--find":
        find(a[1:])
    elif a and a[0] == "--sheet":
        sheet(a[1], *(float(x) for x in a[2:4]))
    else:
        for cid in a:
            print(fetch(cid))
