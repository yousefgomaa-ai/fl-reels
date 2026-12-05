#!/usr/bin/env python3
"""The Two Paths production line, one command per step (see stick/PRODUCTION.md).

    python3 stick/produce.py new <name>              copy the template to stick/<name>.py
    python3 stick/produce.py clip <keyword>          search CMU clips (e.g. "jump", "fall")
    python3 stick/produce.py fetch 09_01 [13_29 ...] check out CMU clips into the sparse clone
    python3 stick/produce.py stills <name> [t ...]   contact sheet -> stick/<name>/stills.png
    python3 stick/produce.py render <name>           full video   -> stick/<name>.mp4
    python3 stick/produce.py check <name>            duration, size, 6 frames -> stick/<name>/check.png
    python3 stick/produce.py ship <name>             shrink if > 95 MB, commit + push, print the delivery text
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CMU = os.environ.get("CMU_BVH", "/home/user/una-dinosauria/cmu-mocap/data")
BRANCH = "claude/two-paths"


def sh(*cmd, **kw):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, check=True, **kw)


def duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def new(name):
    dst = os.path.join(HERE, name + ".py")
    if os.path.exists(dst):
        sys.exit(f"{dst} exists")
    shutil.copy(os.path.join(HERE, "reel_template.py"), dst)
    print(dst, "<- edit the STORY block, then: produce.py stills", name)


def clip(word):
    idx = os.path.join(os.path.dirname(CMU), "cmu-mocap-index-text.txt")
    for ln in open(idx, errors="ignore"):
        if word.lower() in ln.lower():
            print(ln.rstrip())


def fetch(ids):
    repo = os.path.dirname(CMU)
    for i in ids:
        sub = i.split("_")[0].zfill(3)
        sh("git", "-C", repo, "checkout", "HEAD", "--", f"data/{sub}/{i}.bvh")


def stills(name, ts):
    sh(sys.executable, os.path.join(HERE, name + ".py"), "--stills", *ts)


def render(name):
    sh(sys.executable, os.path.join(HERE, name + ".py"), os.path.join(HERE, name + ".mp4"))
    check(name)


def check(name):
    p = os.path.join(HERE, name + ".mp4")
    d = duration(p)
    mb = os.path.getsize(p) / 1e6
    os.makedirs(os.path.join(HERE, name), exist_ok=True)
    out = os.path.join(HERE, name, "check.png")
    ts = [d * k / 6 + 0.3 for k in range(6)]
    frames = []
    for j, t in enumerate(ts):
        f = os.path.join(HERE, name, f"_c{j}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", "scale=270:480", f], check=True)
        frames.append(f)
    args = []
    for f in frames:
        args += ["-i", f]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", f"hstack={len(frames)}", out], check=True)
    for f in frames:
        os.remove(f)
    print(f"{p}: {d:.1f} s, {mb:.1f} MB -> {out}")
    if d < 15:
        print("WARNING: too short - the render probably crashed part way")
    return d, mb


def meta(name):
    src = open(os.path.join(HERE, name + ".py")).read()
    get = lambda k, dflt: (re.search(rf'^{k}\s*=\s*"(.*?)"', src, re.M) or [None, dflt])[1]  # noqa
    music = re.search(r'MUSIC\s*(?:,\s*\w+\s*)?=\s*"([^"]+)\.mp3"', src)
    return get("TITLE", name), get("COMMENT", "Which one are you? 👇"), music.group(1) if music else "?"


def ship(name):
    p = os.path.join(HERE, name + ".mp4")
    if os.path.getsize(p) > 95e6:                  # GitHub refuses files over 100 MB
        tmp = p + ".tmp.mp4"
        sh("ffmpeg", "-v", "error", "-y", "-i", p, "-c:v", "libx264", "-crf", "26", "-tune", "grain", "-preset", "slow",
           "-c:a", "copy", "-movflags", "+faststart", tmp)
        os.replace(tmp, p)
    sh("git", "-C", ROOT, "add", p, os.path.join(HERE, name + ".py"))
    subprocess.run(["git", "-C", ROOT, "commit", "-m", f"{name}: render"])
    for k in range(4):
        if subprocess.run(["git", "-C", ROOT, "push", "-u", "origin", BRANCH]).returncode == 0:
            break
    title, comment, music = meta(name)
    print("\n=========== DELIVERY ===========")
    print("Title:        ", title)
    print("First comment:", comment)
    print("Description:")
    print(f'  Music: "{music}" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0')
    print("  Motion data: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu)")
    print("Post: 11 PM - 1 AM Cairo")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    {"new": lambda: new(args[0]), "clip": lambda: clip(args[0]), "fetch": lambda: fetch(args),
     "stills": lambda: stills(args[0], args[1:]), "render": lambda: render(args[0]), "check": lambda: check(args[0]),
     "ship": lambda: ship(args[0])}.get(cmd, lambda: sys.exit(__doc__))()


if __name__ == "__main__":
    main()
