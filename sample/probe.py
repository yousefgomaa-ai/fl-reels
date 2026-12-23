# One-off (2026-12-23): the tracked news pages' Search Console states. Read-only.
import os, json, urllib.request, urllib.parse
u = "https://api.football-legend.com/v2/fben/dry?" + urllib.parse.urlencode({"key": os.environ["REELS_KEY"], "gscnews": "1", "kinds": "zzz"})
j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fl-probe"}), timeout=120))
g = (j.get("result") or {}).get("gscnews") or j
print(json.dumps(g, ensure_ascii=False, indent=1)[:12000])
