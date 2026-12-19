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
test "$(status "$ORIGIN/api/v1/jobs")" = 403
test "$(status "$VIEWER/deformation")" = 200
