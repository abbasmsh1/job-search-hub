#!/usr/bin/env bash
# One click: start the hub (if not already up), mark every enabled agent due now, open the dashboard.
cd "$(dirname "$0")"
URL="http://127.0.0.1:${HUB_PORT:-8765}"
if curl -fs "$URL/api/state" >/dev/null 2>&1; then
  curl -fs -X POST "$URL/api/start_all" >/dev/null
else
  nohup python3 hub.py --serve --autostart >> hub.log 2>&1 &
  for i in $(seq 1 20); do curl -fs "$URL/api/state" >/dev/null 2>&1 && break; sleep 0.5; done
fi
xdg-open "$URL" >/dev/null 2>&1 || echo "open $URL"
