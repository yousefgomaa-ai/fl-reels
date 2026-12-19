# Two Paths: how we make our YouTube Shorts (read this first)

Stickman YouTube Shorts (1080x1920, 30 fps), rendered **entirely in code**: Python + PIL + numpy, motion from
**real motion capture** (CMU), encoded with ffmpeg. No video editor and no AI video. Every reel is one Python file in
`stick/`.

Also read: `stick/WORKFLOW.md` (the owner's full rule book + channel data) and `stick/HANDOFF.md` (notes per reel).

## Working with the owner
- **Reply in Egyptian Arabic**, short. Code, comments and on-screen text are in English.
- **Propose before building**: 5-8 lines (title, characters, what each does, hook, twist, ending line, length).
  Build only after the owner says **"نفذ"**.
- **Send stills first** (a contact sheet from `--stills`), then render the full video after approval.
- Commit and push every finished reel. Then send the mp4 with **title, first comment and credit lines**.
- **When the owner sends a reference video (standing rule, Dec 15):** the video is only there so I understand the
  **idea**. Keep the **exact same idea and the same beats, in the same order, and do the execution the same way**.
  Change only the **design** (characters, colours, setting, look). Do not invent events, do not change the format, and
  do not swap in a different way of executing it. If I have to deviate for a technical reason, I say so before I build.
- **Titles of reels built from a reference video (standing rule, Dec 15):** never reuse the reference's file name or title.
  Always invent our own, different title.
- **Fast motion = the stairs time-lapse (owner, Dec 17).** The owner liked the fast-forward of the "TODAY" stairs story in
  `stick/slowsteady.py`. Every beat that needs fast motion must be done the same way: real mocap loops played k times
  faster with `warp(u, k)` (k about 4, distance-driven strides so the feet never slide), a DAY counter climbing, impact
  sparks, a camera that tracks the hero and finally pulls back for the reveal. Keep the cycle rate under about 4 Hz on screen
  (a faster cycle strobes). Mountain look for that story (`stick/steadywins.py`): faceted low-poly rock, snow peaks, far ranges.
- **The DAY / counter indicator must look different in every video (owner, Dec 19).** Change its shape, font colour and position per video (e.g. THE MINE uses a gold coin medal top-right). Never reuse the red-bar + mono number block at top-left.
- Ideas from other channels are fine, but **never a scene-for-scene copy**. Use our own design.

## THE CONSTITUTION (from our best videos: "Fail Faster" and the track race)
1. Second one = **motion, no words**. Open on action the viewer reads instantly.
2. A new scene or event every **5-7 s**. The eye never rests.
3. A **counter** climbing to a target (POSITION n/4, ATTEMPT n, DAYS LEFT, HITS).
4. The meaning lives **in the picture**. Text is a label, not an explanation.
5. A visual **payoff in the last 2 s**, then one short two-line ending ("X. / Y.").
   - **Every video shows the channel name `@Two_PathsStories` at the top of the screen** (owner, Dec 8). Use
     `brand.tag(im)` from `stick/brand.py` on every frame (already wired into `reel_template.py` and `versus.py`).
6. **<= 25 s**, sped up if it drags (`SPEED = 1.15-1.3`, applied at render).
7. **Every movement from real mocap.** Motion = meaning. No fine hand-object work (it always looks fake).

### What the owner liked (copy this)
- `stick/track.py`, **"Luck vs Talent vs Ego vs Discipline: Who Wins?"**. Best video: 3.7x usual views, 69.9%
  stayed, average view >100%.
  - Full screen and a follow camera on the runners.
  - Archetype characters (EGO / LUCK / TALENT / DISCIPLINE).
  - A POSITION counter.
  - Sepia flashback per runner.
  - One fall, a laughing crowd (HAHAHA), getting back up.
- `stick/box3d.py` / `stick/exam_fight.py`: **3D camera orbiting** a boxing ring (`stick/orbit3d.py`). Loved.
- `stick/obstacle.py`: a 3D obstacle course with a perspective follow camera.
  - 3 tests from easy to hard; one character falls at each, and only the hero clears all three.
  - A new-style flashback for each one who falls (`stick/obstacle_fb.py`): a live-stream phone, a scratch ticket, a
    CRT home video, and a training notebook with ATTEMPTS/FALLS counters.
- Fast action, competition between archetypes, a clear reason why each one fails.

### What the owner rejected (avoid)
- Motion guessed in code (keyframed poses). "The movements are not accurate."
- Motions CMU doesn't have: rope climbing, push-ups, precise grabbing. Test first. If it looks fake, say so and
  propose an alternative.
- Split screens where the figures are small. Slow scenes where people only sit, which kill the momentum.
- Gestures that read wrong (a waving "angry" clip looked like dancing). Pick clips that read clearly.
- Repeating the same format every video. Vary the setting, keep the ingredients.

## Setup on a new computer
1. **Python 3.11+** with: `pip install numpy pillow`
2. **ffmpeg** on PATH.
3. **Fonts**:
   - Inter (`Inter-SemiBold.otf`, `InterDisplay-Bold.otf`). `FD` in `stick/perfect_wave.py` points to
     `/usr/share/fonts/opentype/inter/`. Change it to your folder.
   - Liberation Serif Bold (`SERIF` paths in the scripts).
4. **CMU motion capture** (BVH files). Sparse clone, then check out only the clips you need:
   ```bash
   git clone --filter=blob:none --no-checkout https://github.com/una-dinosauria/cmu-mocap
   cd cmu-mocap && git sparse-checkout set --no-cone cmu-mocap-index-text.txt && git checkout
   git checkout HEAD -- data/009/09_01.bvh      # one clip at a time (also: data/*/*.bvh is big)
   ```
   Set `CMU_BVH=<path>/cmu-mocap/data` (default in `stick/mocap.py` is `/home/user/una-dinosauria/cmu-mocap/data`).
   Search clips in `cmu-mocap-index-text.txt` (e.g. `grep -i "jump" cmu-mocap-index-text.txt`).
5. Music: `study/music/*.mp3` (Kevin MacLeod, CC BY 4.0). The list is in `study/music/fetched.json`.

## The engine (key files)
| File | What it gives you |
|---|---|
| `stick/mocap.py` | `load(bvh)` -> `Clip`; `Clip.pts(t, x0, floor, scale, x_lock, facing)` = 2D side-view pose retargeted to our skeleton (`SEG` bone lengths) |
| `stick/tryagain2.py` | `clip(name)` cache, `blend(a, b, k)`, `Seq`/`seg()` to chain clips with crossfades |
| `stick/orbit3d.py` | `pose3(name, t, (x, z), heading, scale)` = 3D pose; `Cam` (orbit, orthographic-ish) and `PCam` (real perspective camera: target, yaw, pitch, dist, focal); `blend3`, `to_floor` |
| `stick/compare.py` | `figure(layer, pts, scale)` the shaded white stick figure; `line/ell/poly/rrect` drawing at 2x (`K=2`); `ik()` |
| `stick/money_chars.py` | `face(d, pts, expr, facing, t)` (happy, sad, cry, shocked, smug, tired, nervous, determined, laugh), `outfit()` coloured shirt, `S` base scale, `GOLD` |
| `stick/money.py` | `text()` big serif titles, `track(file, start, dur)` music, `put()` |
| `stick/perfect_wave.py` | `font()`, `PW.spaced()` letter-spaced text, `smooth/clamp/lerp/prog`, `tone/noise/env/mix_in/write_wav` synth SFX |
| `stick/race.py` | `bubble()` speech bubble, `stamp()` |
| `stick/failfast.py` | `whip()` whip-pan transition, `glow_text()` |
| `stick/track.py` | the race: runners, `flashback()` sepia memories, laughing crowd, stadium |
| `stick/fight.py` + `box3d.py` | scripted punches (`JABS`/`POWER` from 13_17), knockouts, the 3D orbit ring, a tournament bracket |
| `stick/obstacle_bg.py` + `obstacle.py` + `obstacle_fb.py` | the 3D night course over water, the race plan per runner, the flashback cards |

Pattern of every reel file: `frame(t) -> np.array (H, W, 3)`. Draw on a 2x RGBA layer, then downscale. `audio()` is
built from synth SFX and music. `main()` has `--stills t1 t2 ...` (contact sheet) or an output path (multiprocessing
render piped into ffmpeg with `loudnorm`).
```bash
python3 stick/obstacle.py --stills 1.0 5.0 9.0      # -> stick/obstacle/stills.png
python3 stick/obstacle.py stick/obstacle-race.mp4   # full render (3D reels: ~10-15 min)
```

### Proven mocap clips (CMU id, the useful time range)
- **Run:** 09_01 (`track.RUN_A/RUN_P` loop).
- **Trip then fall on face:** 104_13 (0.62-1.18) then 90_16 (3.3-3.95, facing -1).
- **Get up:** 140_01 (1.7-4.6).
- **Knocked back:** 90_18 (0.7-1.45).
- **Walk:** 07_01 (0.3 + loop 1.2).
- **Joy:** 79_69 (0.9 + loop 1.6).
- **Laugh:** 79_70, 14_18, 13_14.
- **Sad / out of gas:** 79_71.
- **Upset:** 79_74.
- **Scared / idle:** 79_73.
- **Boxing:** 13_17. Jabs at 1.95, 3.3, 5.25, 8.9, 14.6; power at 17.4, 21.9, 28.05.
- **Punch:** 111_19.
- **High kick:** 113_13 (7.67-8.87).
- **Roundhouse:** 86_08 (33.4-34.4).
- **Jumps:**
  - Forward jump: 16_05 (0.95-1.85).
  - Hop chain: 01_01 (4.6-6.2).
  - Standing broad jump: 83_42 (2.4-3.3).
- **Hurdle:** 127_25 (0.5-1.15).
- **Swim:** 125_06.
- **Balance arms:** 49_18.
- **Dance (show-off):** 93_03.
- **Digging:** 79_04.
- **Chopping:** 79_01.
- **Sit on stool:** 13_04.
- **Squat:** 13_29 (31.9-34.4).
- **Pointing:** 18_11.
- **Mopping:** 14_13.
- **Pushing a heavy box:** 81_06.
- **Stand up from chair:** 111_09.
- **Jump up to grab:** 14_07.
- **Climb 3 steps:** 13_35.
- **Ladder climb (loop):** 14_33 (2.1-5.2).
- **Running leap (super leaps, split legs):** 49_04 (drive 1.12-1.33, air 1.33-1.78, land -2.05), see `cutrope.leap_pose`.

## Delivery checklist
- Title: `"A vs B vs C vs D: <challenge> <emoji> #shorts"`.
- First comment: a question to the viewer ("Which one are you? 👇").
- Credits in the description:
  - `Music: "<track>" by Kevin MacLeod (incompetech.com), Licensed under CC BY 4.0`
  - `Motion data: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu)`
- Post 11 PM - 1 AM Cairo, about one reel a day.
