import json, urllib.request, datetime
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent':'Mozilla/5.0'}), timeout=30) as r: return json.loads(r.read())
    except Exception as e: return {'ERR': str(e)}
today = datetime.date(2026, 12, 8)
for back in range(-6, 4):
    d = today + datetime.timedelta(days=back)
    sb = get('https://site.api.espn.com/apis/site/v2/sports/soccer/tur.1/scoreboard?dates=' + d.strftime('%Y%m%d'))
    for ev in sb.get('events', []):
        c = ev['competitions'][0]; cs = {x['homeAway']: x for x in c['competitors']}
        wk = (ev.get('week') or {}).get('number') or (sb.get('week') or {}).get('number')
        print('TUR', d, ev['date'], 'wk', wk, ev['status']['type']['state'], ev['status']['type']['shortDetail'], '|', cs['home']['team']['displayName'], cs['home'].get('score'), '-', cs['away'].get('score'), cs['away']['team']['displayName'])
