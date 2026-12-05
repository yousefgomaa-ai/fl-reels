# Two Paths: the full production script

From idea to an uploaded YouTube Short, step by step. Every reel is one Python file in `stick/`, made from a template.
The commands come from `stick/produce.py`. The rules come from `CLAUDE.md`, and `stick/WORKFLOW.md` has the
channel data.

---

## 0. One-time setup

1. Install `python3 -m pip install numpy pillow` and ffmpeg.
2. Install the fonts: Inter + Liberation Serif.
3. Clone CMU mocap (sparse). See `CLAUDE.md`, "Setup".
4. Put the music in `study/music/` (Kevin MacLeod, CC BY 4.0).

## 1. The idea (before any code)

Write a proposal of 5–8 lines and send it to the owner:

| Line | Example |
|---|---|
| Title | `EGO vs FEAR vs ??? vs ANGER: Who Holds? 🏋️` |
| Characters | 4 archetypes, one colour each, the hero in black with the red scarf |
| What each does | each one's action, and **why** he fails (with the capture clip that shows it) |
| Hook (second 1) | motion, no words: the action is already happening |
| Counter | KG / DAY / ATTEMPT / POSITION n/4 |
| Twist | the one nobody expects to win |
| Ending | two short lines: `THEY QUIT LOUD. / HE STAYED QUIET.` |
| Length | 20–30 s after SPEED |

**Build nothing before the owner says "نفذ".**

Check the idea against these:

- Can it be built like the track race? (A follow camera, a counter, archetypes, a fall, a comeback.)
- Is every movement available in CMU? Search with `produce.py clip <word>`. If it isn't available (rope, push-ups,
  precise grabbing), change the idea.
- Is the setting different from the last video? Same ingredients, new setting.

## 2. The motion (capture first)

```bash
python3 stick/produce.py clip "fall"          # search
```

```bash
python3 stick/produce.py fetch 90_18 79_71    # fetch the clips you need
```

- The proven clips are in `CLAUDE.md`. Start with them.
- Check each clip on its own in a quick still before using it. Does it read clearly (anger is anger, not dancing)?
- Falls land **on the face**. Nobody walks backwards: flip the heading if they do.
- Never guess motion with keyframes. Never do fine hand–object work.

## 3. Building the file

```bash
python3 stick/produce.py new my-reel          # -> stick/my-reel.py (a copy of reel_template.py)
```

Edit the **STORY** block only (the rest works as it is):

| Variable | Meaning |
|---|---|
| `TITLE`, `COMMENT` | the YouTube title and the first comment |
| `MUSIC`, `MUSIC_AT` | the track and its start second (the climax lands on the payoff) |
| `SPEED` | 1.15–1.3 to tighten the pace |
| `CHARS`, `HERO` | name → (x, body colour, label colour) |
| `IDLE` | the waiting clip |
| `BREAK` | name → (time, (clip, t0, t1), the face) |
| `COUNTER` | (label, from, to) |
| `LINES` | the line under the counter, one per scene |
| `SHOTS` | a new shot every 5–7 s: `wide` or a character's name |
| `END`, `ENDING` | when the ending starts, and its two lines |

For a bigger idea (an obstacle course, a ring, a race), copy the nearest finished reel instead of the template:

| Idea | Nearest reel |
|---|---|
| race | `track.py` |
| fight, 3D orbit | `egofight.py`, `box3d.py` |
| course with tests | `obstacle.py` |
| strength challenge | `lift.py` + `lift2.py` |
| split screen of two lives | `dads.py` |
| a beat-for-beat remake | `bridge2.py` |

### The look (proven ingredients)

- **Body:** the classic thick stick, a big glossy head and a black outline (`lift2.figure2`). The hero is black, with
  white eyes and the red scarf (`lift2.scarf`).
- **Stage:** a dark stage with spotlight cones (`lift2.stage`, `lift2.spot`), or the night rooftop (`rooftop.py`), or
  the stadium (`track.py`).
- **Camera:** close and straight on (one big character), a slow push-in, a whip-pan on every cut, and an orbit on the
  big moment (`orbit3d.PCam`).
- **Effects:**
  - The anger aura is lightning (`auras.lightning`).
  - Impact: sparks, dust, a grey/white hit frame and a camera shake.
  - Slow motion on knockouts (`SLOWS` in `lift.py`).
- **Text:**
  - The counter sits in a box at the top, with one line under it.
  - Speech bubbles are size 58 (`race.bubble`).
  - The ending is a big serif title with the second line in gold.
- **Strain:** a fast, uneven tremble of every part (`lift2.hold2`), growing with the weight.

## 4. Stills (before the full render)

```bash
python3 stick/produce.py stills my-reel                 # default times
```

```bash
python3 stick/produce.py stills my-reel 0.5 6.3 11.3    # specific moments
```

Send `stick/my-reel/stills.png` to the owner. Check it against this list:

- [ ] Second 1 has motion and no words
- [ ] The figures are big and clear (no small split screens)
- [ ] Every 5–7 s there is a new picture
- [ ] The counter is visible and climbing
- [ ] Every fall is clear and on the face
- [ ] The text is readable on a phone
- [ ] Nothing strange (a ring, a stretched body, a misplaced shadow)

Fix what the owner asks for, then send new stills.

## 5. The full render

```bash
python3 stick/produce.py render my-reel       # ~10–30 min, then runs check on its own
```

- `check` prints the duration and size, and writes 6 frames to `stick/my-reel/check.png`. **Look at them before
  sending.**
- A duration far shorter than expected means the render crashed part way. Find the frame and fix it.
- Memory: `Pool(3)`, and skip anything behind the camera (depth < 160) or far off-screen.

## 6. Delivery

```bash
python3 stick/produce.py ship my-reel
```

It shrinks the file if it is over 95 MB, then commits and pushes to `claude/two-paths`. It prints:

- **Title**
- **First comment** (a question to the viewer)
- **Description**:
  ```
  Music: "<track>" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0
  Motion data: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu)
  ```
- Posting time: 11 PM – 1 AM Cairo, about one reel a day.

## 7. After posting

- Read the first-hour numbers (views, % stayed, % viewed) and add them to `stick/WORKFLOW.md`.
- Reply to comments quickly, in the commenter's language, with a question that keeps the discussion going.
- Write the reel's notes in `stick/HANDOFF.md`: what worked, what the owner rejected.

---

## Common mistakes (each one happened before)

| Problem | Fix |
|---|---|
| The video is 3 s long | the render crashed (a font size of 0, an object behind the camera); run `check` before sending |
| Out of memory | a figure ran far off-screen; cap the run and don't draw it after it leaves |
| GitHub rejected the file | over 100 MB; `ship` re-encodes it at crf 26 |
| "The movements aren't right" | the motion was guessed by hand; use a real capture |
| "He's dancing, not angry" | the clip reads wrong; pick another clearer one |
| A big round shape on impact | flashes and rings look cheap; use falling motion + small sparks |
| The text isn't readable | 46 for the line, 58 for bubbles, 76+ for the counter |
| The same format as yesterday | change the setting and the camera, keep the ingredients |
