import json, gzip, urllib.request
UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
def get(u):
  r=urllib.request.urlopen(urllib.request.Request(u,headers={'user-agent':UA,'accept':'application/json'}),timeout=30); b=r.read()
  if b[:2]==b'\x1f\x8b': b=gzip.decompress(b)
  return json.loads(b)
d=get('https://www.fotmob.com/api/data/leagues?id=71')
print('season', d.get('details',{}).get('selectedSeason'), d.get('details',{}).get('latestSeason'))
for g in (d.get('stats') or {}).get('players', [])[:2]:
  print('==', g.get('header') or g.get('name'), g.get('fetchAllUrl'))
  try:
    f=get(g['fetchAllUrl']); L=f['TopLists'][0]['StatList']
    for x in L[:14]: print(' ', x.get('ParticipantName'), '|', x.get('TeamName'), '|', x.get('StatValue'), '| games', x.get('MatchesPlayed'), '| sub', x.get('SubStatValue'))
  except Exception as e: print('ERR', e, json.dumps(g)[:500])
