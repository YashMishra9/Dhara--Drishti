#!/usr/bin/env bash
set -euo pipefail
if [[ "$ORIGIN" != https://localhost || "$VIEWER" != http://127.0.0.1:3000 ]]; then
  [[ "$ORIGIN" =~ ^https://[a-zA-Z0-9.-]+$ ]]
  [[ "$VIEWER" =~ ^https://[a-zA-Z0-9.-]+$ ]]
fi
headers=$(mktemp)
trap 'rm -f "$headers"' EXIT
curl --max-time 20 -fsS -D "$headers" -H "Origin: $VIEWER" "$ORIGIN/api/v1/ready" | jq -e '.status=="ready"'
tr -d '\r' < "$headers" | grep -Fix "access-control-allow-origin: $VIEWER"
curl -fsS --max-time 15 "$ORIGIN/api/v1/health" | jq -e '.native_valid_pixels == 934462 and .audit_backend == "postgis"'
status() { curl -sS --max-time 15 -o /dev/null -w '%{http_code}' "$1"; }
for city in delhi_ncr ahmedabad kolkata; do
  curl -fsS --max-time 12 "$ORIGIN/api/v1/deformation?city_id=$city" |
    jq -e --arg city "$city" '.city_id==$city and .native_tiles_ready==true and (.run_id | strings | length>0)'
done
test "$(status "$ORIGIN/api/v1/jobs")" = 403
test "$(status "$VIEWER/deformation")" = 200
