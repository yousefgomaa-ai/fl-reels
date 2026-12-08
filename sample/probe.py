import json, os, time, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
time.sleep(30)
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=120) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
ours = get('https://api.football-legend.com/standings?league=tur.1')
rows = (ours.get('groups') or [{}])[0].get('standings') or []
print('OURS', ours.get('updated'), 'groups', [(g.get('name'), len(g.get('standings') or [])) for g in ours.get('groups') or []], [(r['rank'], r['teamName'], r['played'], r['points']) for g in ours.get('groups') or [] for r in g.get('standings') or []])
es = get('https://site.api.espn.com/apis/v2/sports/soccer/tur.1/standings')
ent = (((es.get('children') or [{}])[0].get('standings') or {}).get('entries') or [])
def st(x): return {y['name']: y.get('value') for y in x['stats']}
print('ESPN', sorted([(int(st(x).get('rank') or 0), x['team']['displayName'], int(st(x)['gamesPlayed']), int(st(x)['points'])) for x in ent]))
d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&special=table-tur.1')
print('DRY', json.dumps(d, ensure_ascii=False)[:2500])
for dd in ['20261205', '20261206']:
    m = get('https://api.football-legend.com/matches?date=' + dd)
    print('OURS', dd, [(e['id'], e['fixture']['status']['state'], e['teams']['home']['name'], e['goals']) for e in m.get('events', []) if e.get('leagueSlug') == 'tur.1'])
