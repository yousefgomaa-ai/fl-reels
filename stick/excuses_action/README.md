# EXCUSES vs ACTION: CLIMB STAIRS  (60 fps, 40 s, silent)  - v2 design
Channel watermark: @Two_PathsStories (bottom centre, y=1892, size 36, alpha 0.62).

## Dependencies
Python 3.10+, pycairo, numpy, opencv-python-headless, ffmpeg + ffprobe, font "Liberation Sans" (condensed x0.8).
    pip install pycairo numpy opencv-python-headless

## Re-render
    python3 ea.py stills     # QA stills -> qa/
    python3 ea.py motion     # QA motion report -> qa/motion_report.txt
    python3 ea.py render     # 12 parts in parallel (4 workers) -> excuses_action_60fps.mp4  (about 2 min on 4 cores)

## Render settings
1080x1920 (9:16), 60 fps, H.264 libx264, yuv420p, CRF 18, preset medium, no audio, +faststart. 2400 frames = 12 parts x 200,
each part is a stand-alone MP4 joined with ffmpeg concat -c copy. render_frame(t) is pure (a function of time only).

## Design (v2)
- Opens IN MOTION on frame 1: ACTION already mid-climb, no title card, no intro text.
- Altitude is the story: the city slides away below, ACTION climbs through a sea of cloud into stars, and the summit opens on a
  golden dawn. EXCUSES stays low in the murk.
- Every step ACTION lands on stays lit (gold, pulse then glow); EXCUSES' steps stay cold. Progress lives in the picture.
- Cel-shaded stickmen: dark outline, rim light (gold / cold blue), contact shadows, 28% darker far limbs.

## Scene timing (seconds)
- 0.0-2.4  ACTION mid-climb (close); 2.4-4.4 EXCUSES on a step: "NOT TODAY", then drags himself up
- 4.4-6.8  ACTION, "JUST START"; 6.8-10.0 EXCUSES sits: "TOO TIRED" (lane focus, other lane dims automatically)
- 8.3  OVERTAKE: ACTION's skill curve passes EXCUSES; golden flash + pulse ring on the graph, small shake
- 11.8-21.0 ACTION keeps climbing (DAY counter accelerating, sweat, tremor, cloud sea); EXCUSES shrugs "TOO HARD", sits for good
- 22.8-26.0 EXCUSES gives up: light cone flickers and dies (24.5), body greys out, Dutch tilt, screen shake
- 27.8-34.8 ACTION's last steps, slow motion x0.35 from 30.5s, red aura + embers growing
- 34.8  SUMMIT: arms up, gold sparks, flash, big shake, golden dawn
- 36.3-40 pull-back over the cloud sea, "ACTION WINS", "FOLLOW FOR MORE"

## Beat drops (for syncing music later; no music is bundled)
8.32s overtake hit | 24.50s EXCUSES gives up (light out, low boom) | 30.50s slow motion starts | 34.79s summit drop (biggest) | 35.69s title hit

## Rig
Bones: thigh 40, shin 40, torso 55, neck 7, upper arm 30, forearm 28, head radius 14. Two-bone IK (law of cosines), reach clamped,
planted feet fixed to the steps (only the pelvis moves). ACTION: gold headband + wristbands, wider body. EXCUSES: dark cap, slimmer.
