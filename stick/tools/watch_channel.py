#!/usr/bin/env python3
"""Watch a YouTube channel's Shorts tab for new uploads (public page only, no login, no API key).

    python3 stick/tools/watch_channel.py simplyanimatedvisuals            # list (id | views | title)
    python3 stick/tools/watch_channel.py simplyanimatedvisuals --new      # only the ones not in stick/watch/<handle>.txt
    python3 stick/tools/watch_channel.py simplyanimatedvisuals --update   # ...and add them to that file
    python3 stick/tools/watch_channel.py --frames <video id> [out.png]     # 5 frames (0%, 25%, 50%, 75% + thumbnail)

The frames come from YouTube's own auto-thumbnails on i.ytimg.com (frame0 + oar1..oar3). They are someone else's
video: keep the sheet out of the repo (default: /tmp/<id>_frames.png).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def fetch(handle, tab="shorts"):
    url = f"https://www.youtube.com/@{handle}/{tab}"
    out = subprocess.run(["curl", "-s", "-L", "--max-time", "40", "-H", "Accept-Language: en-US,en", "-H", "User-Agent: Mozilla/5.0", url],
                         capture_output=True, text=True, errors="ignore").stdout
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", out, re.S)
    if not m:
        sys.exit("could not read the channel page")
    return json.loads(m.group(1))


def shorts(data):
    def walk(o):
        if isinstance(o, dict):
            if "shortsLockupViewModel" in o:
                yield o["shortsLockupViewModel"]
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    for l in walk(data):
        vid = l.get("onTap", {}).get("innertubeCommand", {}).get("reelWatchEndpoint", {}).get("videoId")
        acc = l.get("accessibilityText", "")
        m = re.match(r"(.*), ([\d.,]+ (?:thousand |million |billion )?views?)", acc)
        title, views = (m.group(1), m.group(2)) if m else (acc, "")
        if vid:
            yield vid, views, title


def frames(vid, out=None):
    from PIL import Image
    import tempfile
    out = out or os.path.join(tempfile.gettempdir(), f"{vid}_frames.png")
    ims = []
    for n in ("frame0", "oar1", "oar2", "oar3", "oardefault"):   # 0%, 25%, 50%, 75% + the thumbnail (often the key scene)
        p = os.path.join(tempfile.gettempdir(), f"{vid}_{n}.jpg")
        subprocess.run(["curl", "-s", "--max-time", "40", "-o", p, f"https://i.ytimg.com/vi/{vid}/{n}.jpg"], check=False)
        try:
            ims.append(Image.open(p).convert("RGB").resize((360, 640)))
        except Exception:
            pass
    if not ims:
        sys.exit("no frames")
    sheet = Image.new("RGB", (360 * len(ims), 640))
    for i, im in enumerate(ims):
        sheet.paste(im, (i * 360, 0))
    sheet.save(out)
    print(out)


def main():
    if sys.argv[1] == "--frames":
        frames(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
        return
    handle = sys.argv[1]
    known_file = os.path.join(HERE, "..", "watch", handle + ".txt")
    known = set()
    if os.path.exists(known_file):
        known = {ln.split("|")[0].strip() for ln in open(known_file, encoding="utf-8") if ln.strip()}
    rows = list(shorts(fetch(handle)))
    if "--new" in sys.argv or "--update" in sys.argv:
        rows = [r for r in rows if r[0] not in known]
    for vid, views, title in rows:
        print(f"{vid} | {views} | {title} | https://www.youtube.com/shorts/{vid}")
    if "--update" in sys.argv and rows:
        with open(known_file, "a", encoding="utf-8") as f:
            for vid, views, title in rows:
                f.write(f"{vid} | {title}\n")


if __name__ == "__main__":
    main()
