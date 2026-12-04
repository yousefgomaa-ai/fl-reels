import json, urllib.request
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=30) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)}
m = get('https://api.football-legend.com/matches?date=20261203')
print('MATCH TOP KEYS', list(m.keys()) if isinstance(m, dict) else type(m))
evs = m.get('events') or m.get('matches') or []
if isinstance(m, dict):
    for k, v in m.items():
        if isinstance(v, list) and v: print('LIST', k, len(v)); print(json.dumps(v[0], ensure_ascii=False)[:1500]); break
st = get('https://api.football-legend.com/standings?league=eng.1')
print('ST', json.dumps(st, ensure_ascii=False)[:1500])
e = get('https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard?dates=20261203')
ev = (e.get('events') or [{}])[0]
print('ESPN SB', len(e.get('events') or []), json.dumps({'name': ev.get('name'), 'st': ev.get('status', {}).get('type', {}).get('state'), 'c': [(c['team']['displayName'], c.get('score'), c.get('homeAway')) for c in (ev.get('competitions') or [{}])[0].get('competitors', [])]}, ensure_ascii=False))
s = get('https://site.api.espn.com/apis/v2/sports/soccer/eng.1/standings')
ent = (((s.get('children') or [{}])[0].get('standings') or {}).get('entries') or [])[:2]
print('ESPN ST', json.dumps([{'t': x['team']['displayName'], 's': {y['name']: y.get('value') for y in x['stats'] if y['name'] in ('gamesPlayed','points','rank')}} for x in ent]))
