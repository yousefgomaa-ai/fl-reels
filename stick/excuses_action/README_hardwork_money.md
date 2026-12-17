# CASH CLIMBED FAST. SWEAT CLIMBED HIGHER. (60 fps, 36 s, silent)
Same idea and beats as the owner's reference (MONEY vs HARD WORK, 7 obstacles), our own world: a night construction tower of steel scaffolds,
neutral dark palette, mint = HARD WORK, gold = MONEY, key words in coral. Handle @Two_PathsStories at the top. No audio.

Top half = MONEY, bottom half = HARD WORK, each with its own camera. Everything is drawn in code (pycairo) with the ea.py rig (two-bone IK).

## Beats (seconds)
1 laser gate     0-6    HARD WORK is slammed back by a laser (2.55), sits dazed, gets up, waits for the beam to turn green (4.9), dashes through.
                        MONEY: snaps his fingers and a stair of cash grows under his feet.
2 long stairs    6-10   HARD WORK sprints a steel stair (speed lines). MONEY rides an escalator with his hands in his pockets.
3 boulder        11-15  HARD WORK punches a boulder four times (cracks grow, sparks), a big wind-up and it shatters (15.2).
                        MONEY snaps and a gold bridge extends under his feet.
4 swinging crates 16-21 HARD WORK crouch-walks under three swinging crates on the beat. MONEY walks through two VIP doors that slide open for him.
5 rivet wall     22-26  HARD WORK climbs a rivet wall. MONEY rides a lift, then climbs a tall tower of cash.
6 storm tower    27-34  rain and lightning; HARD WORK climbs a second wall. The cash tower trembles and collapses (29.5): MONEY falls the whole
                        height (a backflip), cash bursts (30.8), he lies there, then kneels (33).
7 the top        34-36  HARD WORK mantles onto the roof into the dawn beams, arms up. HARD WORK WINS / FOLLOW FOR MORE.

## Render
pip install pycairo numpy opencv-python-headless (+ ffmpeg, ffprobe)
python3 ea5.py stills | motion | render      1080x1920, 60 fps, H.264 yuv420p CRF 19, 2160 frames = 12 parts x 180, concat -c copy.
