# One-off (2026-12-23): the D1 meter's first numbers. Read-only.
import os, json, urllib.request, urllib.parse
u = "https://api.football-legend.com/v2/fben/dry?" + urllib.parse.urlencode({"key": os.environ["REELS_KEY"], "d1": "2", "kinds": "zzz"})
j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fl-probe"}), timeout=120))
print(json.dumps((j.get("result") or {}).get("d1") or j, ensure_ascii=False, indent=1)[:5000])
