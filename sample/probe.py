# One-off probe (2026-12-01): which audio-track / translation edges a FB Legends reel has. Deleted after reading.
import json, os, time, urllib.request, urllib.parse
key = os.environ['REELS_KEY']
url = 'https://api.football-legend.com/v2/fben/dry?' + urllib.parse.urlencode({'key': key, 'kinds': 'none', 'dubprobe': '1'})
for i in range(20):
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'curl/8.5.0'}), timeout=90))
        if 'dubprobe' in d.get('out', d):
            print(json.dumps(d.get('out', d).get('dubprobe'), indent=1)); break
        print('not deployed yet', list(d.keys())[:5])
    except Exception as e:
        print('error', str(e)[:200])
    time.sleep(30)
