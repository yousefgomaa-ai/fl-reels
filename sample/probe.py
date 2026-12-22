import json, os, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=170) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
st = get('https://api.football-legend.com/v2/reels/status?key=' + urllib.parse.quote(K))
for r in st.get('reels', []):
    if 'tbl' in str(r.get('id')): print('JOB', json.dumps({k: r.get(k) for k in ('id', 'status', 'error', 'readyAt')}, ensure_ascii=False))
d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&kinds=table')
for j in d.get('jobs', []): print('DRY', j.get('id'), [r.get('name') for r in (j.get('anim') or {}).get('rows', [])])
