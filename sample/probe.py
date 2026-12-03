# One-off (2026-12-03): which competitions that lost FotMob does ESPN's public scoreboard carry?
import urllib.request, json
slugs = ["egy.1", "egy.leaguecup", "egy.league_cup", "egy.cup", "eng.league_cup", "eng.fa", "esp.copa_del_rey", "ita.coppa_italia", "ger.dfb_pokal", "fra.coupe_de_france", "afc.champions"]
for s in slugs:
    for d in ["20261202", "20261203"]:
        u = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{s}/scoreboard?dates={d}"
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
            lg = (j.get("leagues") or [{}])[0].get("name", "-"); ev = j.get("events", [])
            print(s, d, "|", lg, "|", len(ev), "|", " ; ".join(e["name"] + " " + e["status"]["type"]["shortDetail"] + " " + "-".join(c.get("score", "") for c in e["competitions"][0]["competitors"]) for e in ev[:3]))
        except Exception as e:
            print(s, d, "| ERR", str(e)[:80])
