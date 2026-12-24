# One-off (2026-12-24): why nothing went out on social for two days. Read-only.
import os, json, urllib.request, urllib.parse
K = os.environ["REELS_KEY"]
def get(u):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "fl-probe"}), timeout=120))
    except Exception as e: return {"ERR": str(e)}
s = get("https://api.football-legend.com/v2/reels/status?key=" + urllib.parse.quote(K))
print(json.dumps(s, ensure_ascii=False, indent=0)[:6000])
d = get("https://api.football-legend.com/v2/fben/dry?" + urllib.parse.urlencode({"key": K, "social": "3", "kinds": "zzz"}))
print((d.get("result") or {}).get("social") or json.dumps(d)[:1500])
