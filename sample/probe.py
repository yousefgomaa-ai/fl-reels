import json, os, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=170) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
for at in ['2026-12-26T16:00:00Z', '2026-12-27T19:30:00Z']:
    d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&at=' + at + '&kinds=sched,predict,preview,live,round,form,table')
    print('RES', at, json.dumps(d.get('result'), ensure_ascii=False))
    for j in d.get('jobs', []): print('JOB', at, j.get('kind'), j.get('id'), '|', (j.get('title') or '')[:90])
