curl -sS --max-time 120 -G "https://api.football-legend.com/v2/fben/dry" --data-urlencode "key=$REELS_KEY" -d kinds=none -d dubprobe=1 | jq '.dubprobe // .out.dubprobe // .'
