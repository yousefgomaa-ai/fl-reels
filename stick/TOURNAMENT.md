# WHO ACTUALLY WINS? Talent vs Ego vs Luck vs Discipline - THE TOURNAMENT

**Owner's decisions (Dec 10): LANDSCAPE 1920x1080 (`TP_WIDE=1` switches `compare.W/H`), the whole video AT MOST
2:30, elimination order LUCK (R2) -> TALENT (R3) -> EGO (R5).** So each round is ~25 s - the length of one of our
Shorts - and each round is built on the engine we already made for it (sprint = track/obstacle style, course =
obstacle.py, ring = box3d.py, pitch = football.py, mountain = thousand.py), retold with the four.

Timing: intro 10 s, 5 rounds x 25 s, 4 elimination cards x 2.5 s, outro 8 s = ~2:23.

A long-form video built as 5 rounds + intro + outro, each rendered
on its own (`stick/tour/<part>.mp4`) and joined at the end with ffmpeg concat. Research (Dec 10, YouTube search by
views, long videos): "Who Actually Wins? X vs Y vs Z vs W" tournaments of 8-15 min are trending right now
(The You Variable 560K in 4 weeks, The Mind Ring 442K in 2 weeks); 2-5 min copies get < 200 views.

## Characters (same looks in every round)
| Who | Look | Flaw / strength | One line |
|---|---|---|---|
| TALENT | gold body | gifted, never practises, no stamina | "NEVER HAD TO TRY." |
| EGO | grey body, gold headband + boots | plays for the crowd, cheats, can't lose | "LOOK AT ME." |
| LUCK | green body, clover on the chest | things just fall his way... until they don't | "IT ALWAYS WORKS OUT." |
| DISCIPLINE | white, red scarf | average, never stops | "AGAIN." |

HUD in every round: `@Two_PathsStories`, `ROUND n/5` + the round name, 4 face chips (crossed out when eliminated).

## Structure (target video time)
| Part | Time | What happens | Out |
|---|---|---|---|
| Intro | 0:00-0:25 | Cold open: the final step of the mountain, a hand reaches the top - CUT. "WHO ACTUALLY WINS?" Then the four walk into a night stadium one by one, each with a freeze-frame + their line. | - |
| R1 THE SPRINT | 0:25-1:45 | 400 m at night (track engine, 3D follow cam). TALENT flies and shows off, EGO waves to the crowd, LUCK starts last - a rival trips in front of him and he wins by luck. DISCIPLINE 3rd. Nobody out yet: "LUCK WINS ROUND 1." | - |
| R2 THE COURSE | 1:45-3:15 | Night obstacle course over water (obstacle engine). Gap jump, beam, hurdles. LUCK's luck runs out on the beam - into the water, the stand laughs. DISCIPLINE falls at the hurdles, gets up (sepia flashback: training notebook). | LUCK |
| R3 THE RING | 3:15-4:50 | Boxing, 3D orbit cam (box3d engine). TALENT vs DISCIPLINE. TALENT wins round 1 easily, by round 3 he is out of gas (79_71), DISCIPLINE's jabs keep coming - knockout. EGO watches, nervous. | TALENT |
| R4 THE PITCH | 4:50-6:20 | 1v1 football first to 3 (football engine). EGO 2-0 up, shoves, the stand laughs at DISCIPLINE, a scuffle. DISCIPLINE comes back to 2-2 - EGO wins 3-2 with a dive + a cheap goal. EGO celebrates, a referee's whistle: "OFFSIDE... NO GOAL." Ends 2-2 - it goes to the final. | - |
| R5 THE MOUNTAIN | 6:20-7:45 | The 1000 steps (thousand engine). Temptations fly at both. EGO swats the first ones, then a phone with LIKES, a crowd at the party door... he steps through and is gone. DISCIPLINE: the fall at 598, the shadows, gets up, the fire, the gate. | EGO |
| Outro | 7:45-8:10 | The four on one screen, a stat line each (TALENT: gave up at round 3, LUCK: ran out, EGO: left for the crowd). "TALENT STARTS. LUCK HELPS. EGO STOPS. / DISCIPLINE FINISHES." | - |

Between rounds: a 3 s elimination card (black, the loser's figure greys out, `ELIMINATED: LUCK` + "Luck runs out.").

## Render plan
~100 s of render per video second on 4 cores -> ~13 h total, so: one part per render (each 1.5-2.5 h), committed as
soon as it is done; heavy crowd drawing reduced in the long parts; the final join is a quick ffmpeg concat.
Music: a different Kevin MacLeod track per part + a silent copy of everything (the owner adds YouTube audio).
