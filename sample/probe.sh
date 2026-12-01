for i in $(seq 1 30); do
  curl -sS --max-time 120 -G "https://api.football-legend.com/v2/fben/dry" --data-urlencode "key=$REELS_KEY" -d kinds=none -d approvals=30 -o /tmp/p.json
  python3 -c "import json,sys; d=json.load(open('/tmp/p.json')); a=d.get('result',{}).get('approvals'); sys.exit(0 if a else 1)" && break; echo waiting; sleep 20
done
python3 -c "
import json; a=json.load(open('/tmp/p.json'))['result']['approvals']; print('days', a.get('days'), 'requests', a.get('requests'), a.get('error',''))
for k in a.get('kinds',[]): print(f\"{k['kind']:28} total {k['total']:4} ok {k['approved']:4} no {k['rejected']:3} expired {k['expired']:4} wait {k['pending']:3} forced {k['forced']:3} posted {k['posted']:3} notposted {k['notPosted']:3} | {' ; '.join(k['ex'][:2])}\")
"
