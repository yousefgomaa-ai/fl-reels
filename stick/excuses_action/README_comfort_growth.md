# COMFORT vs GROWTH: 3 CHALLENGES (wall / bridge / gap)  (60 fps, 36 s, silent)
Channel handle: @Two_PathsStories at the TOP of the screen. No indicators at the bottom. Opens in motion (no title card).

## Dependencies
Python 3.10+, pycairo, numpy, opencv-python-headless, ffmpeg + ffprobe, font "Liberation Sans" (condensed x0.8).
    pip install pycairo numpy opencv-python-headless

## Re-render
    python3 ea4.py stills     # QA stills -> qa4/
    python3 ea4.py motion     # QA motion report -> qa4/motion_report.txt
    python3 ea4.py render     # 12 parts in parallel (4 workers) -> comfort_growth_60fps.mp4  (about 2 min on 4 cores)

## Render settings
1080x1920 (9:16), 60 fps, H.264 libx264, yuv420p, CRF 18, preset medium, no audio, +faststart. 2160 frames = 12 parts x 180, each part is a
stand-alone MP4 joined with ffmpeg concat -c copy. render_frame(t) is pure (a function of the time only).

## The three challenges (12 s each, 0.5 s fade to black between them)
1. 0-12 s  CLIMB A WALL (HEIGHT m). COMFORT climbs 2 rungs ("TOO HIGH"), trembles, climbs down and sinks into his couch with a warm lamp
   ("SO COMFY", "MAYBE TOMORROW"), his light dies. GROWTH climbs rung after rung (each hold he grips glows gold, city -> clouds -> stars),
   slow motion x0.35 from 8.2s, mantles onto the ledge at 9.6s, arms up. Header: GROW WHERE IT'S HARD.
2. 12-24 s CROSS A NARROW BRIDGE (STEP n). Gusts of wind: COMFORT walks 3 steps ("TOO NARROW"), windmills his arms, backs off and sits ("NOT WORTH IT",
   "STAY SAFE"). GROWTH leans into the wind, arms balancing ("DON'T LOOK DOWN", "KEEP WALKING"), planks glow behind him, far side at 21.8s. Header: FEAR FADES AS YOU WALK.
3. 24-36 s JUMP A GAP (GAP 1.2M -> 1.6M -> 3.0M). COMFORT sprints to the edge, skids, looks down ("TOO FAR"), sits dangling his legs. GROWTH jumps three
   gaps, each wider; the last one in slow motion (32.9s landing), arms up. End card: GROWTH WINS / FOLLOW FOR MORE.

## Beat drops (whole video, for syncing music later; no music is bundled)
wall top 10.18s | bridge far side 21.83s | jump 1 at 26.9s, jump 2 at 28.55s, slow-mo jump 3 at 30.2s, landing 32.91s (biggest) |
end card 33.71s. Challenge starts: 0.0s, 12.5s, 24.5s.

## Rig
Same as the previous video (ea.py): bones thigh 40, shin 40, torso 55, neck 7, upper arm 30, forearm 28, head 14. Two-bone IK, reach clamped,
planted feet fixed to the holds / planks / ground. The ladder climb moves two limbs at a time (hand+foot of opposite sides); the run is distance
driven (feet never slide); the jump keeps the feet at a fixed offset from the pelvis so the legs never stretch.
