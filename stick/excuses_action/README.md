# EXCUSES vs ACTION: 3 CHALLENGES (stairs / river / weight)  (60 fps, 36 s, silent) - v3
Channel handle: @Two_PathsStories at the TOP of the screen (y=74, size 36, alpha 0.80). No indicator/graph at the bottom.

## Dependencies
Python 3.10+, pycairo, numpy, opencv-python-headless, ffmpeg + ffprobe, font "Liberation Sans" (condensed x0.8).
    pip install pycairo numpy opencv-python-headless

## Re-render
    python3 ea3.py stills     # QA stills -> qa/
    python3 ea3.py motion     # QA motion report -> qa/motion_report.txt
    python3 ea3.py render     # 12 parts in parallel (4 workers) -> excuses_action_60fps.mp4  (about 2 min on 4 cores)

## Render settings
1080x1920 (9:16), 60 fps, H.264 libx264, yuv420p, CRF 18, preset medium, no audio, +faststart. 2160 frames = 12 parts x 180, each part is a
stand-alone MP4 joined with ffmpeg concat -c copy. render_frame(t) is pure (a function of the time only).

## The three challenges (12 s each, 0.5 s fade to black between them)
1. 0-12 s  CLIMB STAIRS  (counter DAY 1 -> 365). Opens in motion: ACTION already climbing. EXCUSES: "NOT TODAY", climbs 3 steps, "TOO TIRED",
   shrugs "TOO HARD", sits for good, his light dies (8.0). ACTION: city -> cloud sea -> stars, gold-lit steps, red aura, slow motion x0.35
   from 8.6s, summit 10.2s (arms up, sparks, flash). Header: ONE STEP EVERY DAY.
2. 12-24 s CROSS A RIVER  (counter STONE n/9). Stepping stones: EXCUSES at the bank "TOO COLD" / "NOT YET" / "MAYBE TOMORROW", sits. ACTION hops
   stone to stone (stones glow, splash rings, rain), slow motion from 8.4s, far bank 10.0s. Header: DON'T WAIT FOR CALM.
3. 24-36 s LIFT A WEIGHT  (counter KG 40 -> 180). Deadlift reps with more plates each rep; EXCUSES "NO MOOD" strains but the bar never leaves the
   floor, "TOO HEAVY", sits. ACTION: last rep in slow motion from 7.0s, lockout 9.9s, drops the bar (thud, dust, shake), arms up.
   End card: ACTION WINS / FOLLOW FOR MORE.

## Beat drops (for syncing music later; no music is bundled; times are in the whole video)
Stairs summit 10.20s | river far bank 21.97s | weight lockout 33.90s, bar drop 34.05s (biggest) | end card 34.60s
Challenge starts (fade-in): 0.0s, 12.5s, 24.5s.

## Rig
Bones: thigh 40, shin 40, torso 55, neck 7, upper arm 30, forearm 28, head radius 14. Two-bone IK (law of cosines), reach clamped. Planted feet are
fixed to the steps / stones / floor (only the pelvis moves). In the lift the bar is the hands (it can never float away). Cel-shaded stickmen:
dark outline, rim light, contact shadows, 28% darker far limbs. ACTION: gold headband + wristbands, wider body. EXCUSES: dark cap, slimmer.
