# One-off (2026-12-28): the Arabic scorers reel's real data, without queuing. Read-only.
import os, json, urllib.request, urllib.parse
for slug in ["eng.1", "esp.1"]:
    u = "https://api.football-legend.com/v2/fben/dry?" + urllib.parse.urlencode({"key": os.environ["REELS_KEY"], "arscorers": slug, "kinds": "zzz"})
    try: j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fl-probe"}), timeout=150))
    except Exception as e: print(slug, "ERR", e); continue
    r = (j.get("result") or {}).get("arscorers")
    if isinstance(r, dict) and r.get("anim"):
        a = r["anim"]; print("==", slug, a.get("league"), "round", a.get("round"))
        for p in a["scorers"]: print("  ", p["name"], "|", p["team"], "| g", p["goals"], "a", p["assists"], "n", p["games"], "| photo", bool(p["photo"]), p["credit"][:40], "| logo", bool(p["logo"]))
        print(r.get("caption"))
    else: print(slug, json.dumps(r, ensure_ascii=False)[:500])
