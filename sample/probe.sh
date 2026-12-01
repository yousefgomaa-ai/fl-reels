for i in $(seq 1 30); do c=$(curl -s -o /tmp/d.json -w '%{http_code}' --max-time 30 "https://api.football-legend.com/v2/reels/dubtext"); echo "dubtext no key: $c $(head -c 80 /tmp/d.json)"; [ "$c" = "401" ] && break; sleep 20; done
curl -sS --max-time 60 -G "https://api.football-legend.com/v2/reels/jobs" --data-urlencode "key=$REELS_KEY" -o /tmp/j.json
python3 -c "import json; j=json.load(open('/tmp/j.json')).get('jobs',[]); print('jobs', len(j)); [print(x['id'], x.get('dubLangs')) for x in j if str(x.get('id','')).startswith('en-')]"
curl -s -o /dev/null -w 'reel-dub missing: %{http_code}\n' "https://api.football-legend.com/reel-dub.mp3?id=en-none&lang=es"
