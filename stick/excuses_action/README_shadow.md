# THE SHADOW - "Fear only grows when you stop"
25 s, 1080x1920, 60 fps, H.264 yuv420p, silent.
Dependencies: pycairo, numpy, opencv-python-headless, ffmpeg.
Re-render: `python3 ea7.py render` (12 parts in parallel, concat -c copy) -> shadow_60fps.mp4. Stills: `python3 ea7.py stills 1 5 9 ...`. Motion QA: `python3 ea7.py motion`.
Timing: 0-3.4 run toward sun (cast shadow) | 3.4-8.0 wall climb | 8-10 run | 10-15 stairs | 15-17 edge, turns | 17-21 walks to the shadow, it shrinks | 22.8 end card.
Render: CRF 18, no music.
