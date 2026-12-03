# One-off (2026-12-03): FotMob's API answers through the site's relay with 502. What does it answer here?
import urllib.request, json
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
urls = ["https://www.fotmob.com/api/data/allLeagues",
        "https://www.fotmob.com/api/data/matches?date=20261202",
        "https://www.fotmob.com/api/data/matchDetails?matchId=6019546",
        "https://www.fotmob.com/api/allLeagues",
        "https://www.fotmob.com/api/matches?date=20261202",
        "https://www.fotmob.com/api/matchDetails?matchId=6019546",
        "https://www.fotmob.com/"]
for extra in ({}, {"Referer": "https://www.fotmob.com/", "Accept": "application/json"}):
    for u in urls:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, **extra}), timeout=20)
            b = r.read(); st = r.status; h = dict(r.headers)
        except urllib.error.HTTPError as e:
            b = e.read(); st = e.code; h = dict(e.headers)
        except Exception as e:
            b = str(e).encode(); st = 0; h = {}
        print(st, u, "| extra" if extra else "", "| len", len(b), "| type", h.get("Content-Type"), "| loc", h.get("Location"))
        print("   ", b[:220].decode("utf8", "replace").replace("\n", " "))
        if b"x-mas" in b.lower(): print("    mentions x-mas")
