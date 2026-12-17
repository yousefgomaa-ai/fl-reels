# COMFORT vs GROWTH: 3 CHALLENGES (sea cliff / floating islands / lava field)  (60 fps, 36 s, silent)
Channel handle: @Two_PathsStories at the TOP (mono, tracked). HUD top-left (mono). No indicators at the bottom. Opens in motion.

## Dependencies / re-render
pip install pycairo numpy opencv-python-headless  (+ ffmpeg, ffprobe).  python3 ea4.py stills | motion | render   (about 2 min on 4 cores)
1080x1920, 60 fps, H.264 libx264 yuv420p CRF 18 preset medium, no audio. 2160 frames = 12 parts x 180 (concat -c copy). render_frame(t) is pure.

## Design (each challenge is its own world, drawn entirely in code)
1. CLIMB A WALL      a night SEA CLIFF: jagged rock face with strata and cracks, irregular rock holds that glow mint as GROWTH grips them,
                     sea stacks and a low moon, a LIGHTHOUSE with a sweeping beam at the top. COMFORT's shelf has a driftwood hut and a campfire.
2. CROSS A BRIDGE    FLOATING ISLANDS under a ringed planet: rope bridge with hand cables between two islands with hanging roots and waterfalls,
                     a glowing shrine gate on the far island, wind streaks, camera sway.
3. JUMP A GAP        a VOLCANO LAVA FIELD: basalt columns of different lengths, glowing lava with cracks and leaping sparks, a volcano with a
                     crater and lava streams, ash smoke, an obsidian gate at the end.
Palette: each challenge has its own grade (teal / plum / rust), GROWTH = mint, COMFORT = sand, key words = coral. Type: tracked mono HUD,
italic serif headers with a coral highlighter strip, cream speech bubbles with an ink outline and a tail.

## Timing (whole video) / beat drops
wall top 10.18s | bridge far side 21.83s | gap landing 32.91s (biggest) | end card 33.71s. Challenge starts: 0.0s, 12.5s, 24.5s.
