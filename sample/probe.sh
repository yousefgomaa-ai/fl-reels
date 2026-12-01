curl -sS --max-time 120 -G "https://api.football-legend.com/v2/fben/dry" --data-urlencode "key=$REELS_KEY" -d kinds=none -d dubprobe=1 -o /tmp/p.json
python3 -c "import json; d=json.load(open('/tmp/p.json')); print(json.dumps(d.get('dubprobe') or d.get('out',{}).get('dubprobe') or list(d.keys()), indent=1, ensure_ascii=True))"
