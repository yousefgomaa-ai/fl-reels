import json, os, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=90) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
st = get('https://api.football-legend.com/v2/reels/status?key=' + urllib.parse.quote(K))
for r in st.get('reels', []):
    if 'tur' in str(r.get('id')) or 'tbl' in str(r.get('id')): print('JOB', json.dumps({k: r.get(k) for k in ('id', 'status', 'error', 'at', 'readyAt', 'postedAt', 'posted', 'dropped', 'approval')}, ensure_ascii=False))
for at in ['2026-12-07T21:00:00Z', '2026-12-08T09:00:00Z']:
    d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&at=' + at + '&kinds=table')
    print('DRY', at, json.dumps(d, ensure_ascii=False)[:1500])
m = get('https://api.football-legend.com/matches?date=20261207')
print('OURS', [(e['id'], e['fixture']['status']['state'], e['fixture']['date']) for e in m.get('events', []) if e.get('leagueSlug') == 'tur.1'])
for d in ['20261204', '20261205', '20261206']:
    m = get('https://api.football-legend.com/matches?date=' + d)
    print('OURS', d, [(e['id'], e['fixture']['status']['state'], e['teams']['home']['name']) for e in m.get('events', []) if e.get('leagueSlug') == 'tur.1'])
