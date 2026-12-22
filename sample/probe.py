import json, os, urllib.request, urllib.parse, datetime
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=170) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
d0 = datetime.date(2026, 12, 10)
for i in range(14):
    d = d0 + datetime.timedelta(days=i)
    sb = get('https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard?dates=' + d.strftime('%Y%m%d'))
    for ev in sb.get('events', []):
        if ev['date'][:10] != d.isoformat(): continue
        c = {x['homeAway']: x for x in ev['competitions'][0]['competitors']}
        print('ESPN', ev['date'], ev['status']['type']['state'], c['home']['team']['displayName'], c['home'].get('score'), '-', c['away'].get('score'), c['away']['team']['displayName'])
    m = get('https://api.football-legend.com/matches?date=' + d.strftime('%Y%m%d'))
    ours = [(e['id'], e['fixture']['status']['state'], e['teams']['home']['name']) for e in m.get('events', []) if e.get('leagueSlug') == 'tur.1']
    if ours: print('OURS', d, ours)
st = get('https://api.football-legend.com/v2/reels/status?key=' + urllib.parse.quote(K))
for r in st.get('reels', []):
    if 'tur' in str(r.get('id')): print('JOB', json.dumps({k: r.get(k) for k in ('id', 'status', 'error', 'readyAt')}, ensure_ascii=False))
d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&kinds=table')
print('DRY', json.dumps(d.get('result'), ensure_ascii=False), [j.get('id') for j in d.get('jobs', [])])
