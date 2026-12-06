#!/usr/bin/env python3
"""Builds the one-file production guide with pictures from our posted reels.
    python3 stick/guide/build.py   -> stick/guide/TWO-PATHS-PRODUCTION.html (+ .pdf via pdf.js)
"""
import base64
import html
import io
import os
import subprocess

from PIL import Image

G = os.path.dirname(os.path.abspath(__file__))
ST = os.path.dirname(G)

REELS = [   # file, title on the channel, what made it work
    ("track", "Luck vs Talent vs Ego vs Discipline: Who Wins?",
     "OUR BEST: 3.7x usual views, 69.9% stayed, average view >100%. Full screen, a follow camera, 4 archetypes, a POSITION "
     "counter, a sepia flashback per runner, one fall + a laughing crowd + getting back up."),
    ("two-dads", "Two Dads. Same Rocks. Different Sons.",
     "67% stayed in the first hour, 70.4% at 5 h. Split screen, the same moment top and bottom, ages 6 -> 12 -> 18, a FALLS "
     "counter, both boys fall at 18 in the same instant, ONE ending line."),
    ("one-more-try", "The Only Difference Was One More Try",
     "54.5% stayed. Big thick figures, archetype labels, one glowing goal visible from frame 0."),
    ("failfast", "Fail Faster",
     "The source of the constitution: motion in second one, an ATTEMPT counter, a new event every 5-7 s."),
    ("obstacle-race", "The 3D Obstacle Course",
     "A perspective follow camera over water, 3 tests from easy to hard, one falls at each, a new-style flashback for each."),
    ("exam-fight", "The Exam Fight (3D ring)",
     "A 3D camera orbiting the boxing ring. The owner loved the orbit."),
    ("ego-vs-everyone", "Ego vs Everyone",
     "Rooftop arena, slow motion + a 360 orbit on every knockout, lightning aura, impact effects."),
    ("plank-by-plank", "She Took The Easy Ride / She Stayed To Build",
     "Beat-for-beat remake in our design: big figures, zooms, logical props (planks come from her pile)."),
    ("lighthouse", "The Leap Of Faith (lighthouse)", "The last race-format reel."),
    ("my-dad-is-a-cleaner", "My Dad Is A Cleaner", "An emotional story with real mocap work clips (mopping, sweeping)."),
    ("battery", "1% vs 80% Battery", "45.7% stayed, 1,496 views. Split screen, one big symbol you read in frame 0."),
    ("perfect-wave", "The Perfect Wave", "41.2% stayed, 1,650 views. One simple bright image: a man and a giant wave."),
]


def b64(im, q=82):
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def frames(name, n=4):
    p = os.path.join(ST, name + ".mp4")
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                             capture_output=True, text=True).stdout)
    out = []
    for k in range(n):
        t = d * (0.08 + 0.84 * k / (n - 1))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", "scale=240:426",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        out.append(Image.open(io.BytesIO(raw)))
    strip = Image.new("RGB", (240 * n + 8 * (n - 1), 426), (255, 255, 255))
    for k, im in enumerate(out):
        strip.paste(im, (k * 248, 0))
    return b64(strip), d


def img(path, w=None):
    im = Image.open(os.path.join(G, path))
    if w and im.width > w:
        im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
    return b64(im)


def md(path):
    """tiny markdown -> html (headings, lists, tables, code, bold, inline code, checkboxes)"""
    import re
    out, inlist, intable, incode = [], False, False, False
    for ln in open(path, encoding="utf-8").read().splitlines():
        if ln.startswith("```"):
            out.append("</pre>" if incode else "<pre>")
            incode = not incode
            continue
        if incode:
            out.append(html.escape(ln))
            continue
        e = html.escape(ln)
        e = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e)
        e = re.sub(r"`(.+?)`", r"<code>\1</code>", e)
        if intable and not ln.startswith("|"):
            out.append("</table>")
            intable = False
        if inlist and not re.match(r"\s*([-*]|\d+\.) ", ln):
            out.append("</ul>")
            inlist = False
        if ln.startswith("|"):
            cells = [c.strip() for c in e.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):
                continue
            if not intable:
                out.append("<table>")
                intable = True
                out.append("<tr>" + "".join(f"<th>{c}</th>" for c in cells) + "</tr>")
            else:
                out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        elif m := re.match(r"(#+) (.*)", e):
            lv = min(4, len(m.group(1)) + 1)
            out.append(f"<h{lv}>{m.group(2)}</h{lv}>")
        elif m := re.match(r"\s*(?:[-*]|\d+\.) (.*)", e):
            if not inlist:
                out.append("<ul>")
                inlist = True
            item = m.group(1).replace("[ ]", "&#9744;")
            out.append(f"<li>{item}</li>")
        elif e.strip() in ("---", ""):
            out.append("")
        else:
            out.append(f"<p>{e}</p>")
    if inlist:
        out.append("</ul>")
    if intable:
        out.append("</table>")
    return "\n".join(out)


CSS = """
body{font-family:Inter,Helvetica,Arial,sans-serif;max-width:1000px;margin:0 auto;padding:24px;color:#1b1b22;background:#fff;line-height:1.5}
h1{font-size:34px;margin:0 0 4px} h2{font-size:26px;border-bottom:3px solid #d7262e;padding-bottom:4px;margin-top:40px}
h3{font-size:20px;margin-top:26px} h4{font-size:17px}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14px} td,th{border:1px solid #ccd;padding:6px 8px;vertical-align:top}
th{background:#f1f1f6;text-align:left} code{background:#f1f1f6;padding:1px 4px;border-radius:4px;font-size:13px}
pre{background:#15151c;color:#e8e8f0;padding:12px;border-radius:8px;overflow-x:auto;font-size:13px;white-space:pre-wrap}
.reel{page-break-inside:avoid;margin:22px 0;padding:14px;border:1px solid #e2e2ea;border-radius:10px}
.reel img{width:100%;border-radius:6px} .meta{color:#666;font-size:13px}
.pair{display:flex;gap:14px} .pair div{flex:1;text-align:center} .pair img{max-width:100%;max-height:520px;border-radius:6px}
.bad{color:#c4161c;font-weight:700} .good{color:#178a3a;font-weight:700} .cover{background:#101016;color:#fff;padding:30px;border-radius:14px}
.cover p{color:#c9c9d6} .pb{page-break-before:always}
"""


def main():
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>Two Paths Production</title><style>{CSS}</style></head><body>"]
    parts.append("<div class='cover'><h1>TWO PATHS: The Production Book</h1><p>Stickman YouTube Shorts rendered entirely in code "
                 "(Python + PIL + numpy + ffmpeg) with real CMU motion capture. Everything we do, in one file: the rules, the "
                 "step-by-step production line, the look, the mistakes, and pictures from the reels we posted.</p></div>")
    # 1. gallery
    parts.append("<h2>1. Our posted reels (what works)</h2><p>Four frames from each reel, start to end. Study the picture "
                 "before the words: big figures, one readable idea per frame, a counter, a payoff at the end.</p>")
    for name, title, why in REELS:
        if not os.path.exists(os.path.join(ST, name + ".mp4")):
            continue
        src, d = frames(name)
        parts.append(f"<div class='reel'><h3>{html.escape(title)}</h3><div class='meta'>stick/{name}.mp4 &middot; {d:.1f} s</div>"
                     f"<p>{html.escape(why)}</p><img src='{src}'></div>")
    # 2. the current look
    parts.append("<h2 class='pb'>2. The approved look (Dec 2026)</h2>")
    parts.append("<h3>Body: the classic thick stick, big glossy round head, black outline</h3><div class='pair'>"
                 f"<div><img src='{img('body-reference.jpg', 500)}'><p>The owner's reference</p></div>"
                 f"<div><img src='{img('tremble.png', 900)}'><p>Ours: a bit stronger, plus a fast uneven tremble under strain</p></div></div>")
    parts.append(f"<h3>Speech bubbles: size 58, readable on a phone</h3><img style='width:100%' src='{img('bubbles.png', 1000)}'>")
    if os.path.exists(os.path.join(ST, "lift", "stills2.png")):
        parts.append(f"<h3>Who Is ???: stage, spotlights, wooden platforms, the hero in black with the red scarf</h3>"
                     f"<img style='width:100%' src='{img(os.path.join('..', 'lift', 'stills2.png'), 1000)}'>")
    # 3. before / after
    parts.append("<h2>3. Rejected vs fixed</h2><div class='pair'>"
                 f"<div><img src='{img('bad-ring.jpg', 420)}'><p class='bad'>REJECTED: a white ring on impact, muscle lines</p></div>"
                 f"<div><img src='{img('good-no-ring.png', 420)}'><p class='good'>FIXED: the plate falls from above, small sparks, clean body</p></div></div>")
    # 4. the rules + production line
    parts.append("<h2 class='pb'>4. The rules (CLAUDE.md)</h2>")
    parts.append(md(os.path.join(os.path.dirname(ST), "CLAUDE.md")))
    parts.append("<h2 class='pb'>5. The production line (PRODUCTION.md)</h2>")
    parts.append(md(os.path.join(ST, "PRODUCTION.md")))
    parts.append("</body></html>")
    out = os.path.join(G, "TWO-PATHS-PRODUCTION.html")
    open(out, "w", encoding="utf-8").write("\n".join(parts))
    print(out, round(os.path.getsize(out) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
