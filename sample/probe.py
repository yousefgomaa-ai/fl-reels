import json, os, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=170) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&kinds=table')
print('RES', json.dumps(d.get('result')))
for j in d.get('jobs', []):
    a = j.get('anim') or {}
    print('JOB', j.get('id'), a.get('kind'), 'week', a.get('week'), '|', j.get('title'))
    print('CAP', json.dumps(j.get('caption'), ensure_ascii=False)[:700])
    print('ROWS', [(r.get('rank'), r.get('name'), r.get('p'), r.get('gd'), r.get('pts')) for r in a.get('rows', [])][:18])
