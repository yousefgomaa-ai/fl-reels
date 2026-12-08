import json, os, urllib.request, urllib.parse
K = os.environ.get('REELS_KEY', '')
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=150) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)[:300]}
d = get('https://api.football-legend.com/v2/fben/dry?key=' + urllib.parse.quote(K) + '&special=table-tur.1')
print('SPECIAL', json.dumps(d.get('special'), ensure_ascii=False))
st = get('https://api.football-legend.com/v2/reels/status?key=' + urllib.parse.quote(K))
for r in st.get('reels', []):
    if 'tbl-tur' in str(r.get('id')): print('JOB', json.dumps({k: r.get(k) for k in ('id', 'status', 'error')}, ensure_ascii=False))
