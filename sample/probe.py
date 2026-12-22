# One-off (2026-12-22): the Arabic pages' posts by type over 14 days, to plan their upgrade. Read-only.
import os, json, time, urllib.request, urllib.parse
time.sleep(1)
u = "https://api.football-legend.com/v2/fben/dry?" + urllib.parse.urlencode({"key": os.environ["REELS_KEY"], "social": "14", "kinds": "zzz"})
for i in range(3):
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fl-probe"}), timeout=120)); break
    except Exception as e:
        print("ERR", e); time.sleep(30); j = {}
print((j.get("result") or {}).get("social") or json.dumps(j)[:3000])
