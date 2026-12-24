#!/usr/bin/env bash
# Destructive cleanup only targets the isolated Actions project on its disposable runner.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "$DHARA_PROJECT" == "dhara-drill" ]]
dc() { docker compose --env-file "$DHARA_ENV_FILE" -f ops/compose.yml -p "$DHARA_PROJECT" "$@"; }
sql() { dc exec -T database psql -U owner -d "$1" -At -v ON_ERROR_STOP=1 -c "$2"; }
check() { curl --max-time 15 -fsS "https://localhost/api/v1/$1"; }
trap 'echo "Drill failed at line $LINENO" >&2' ERR
trap 'cd "$repo"; dc down -v' EXIT
repo=$PWD
umask 077
staging="$RUNNER_TEMP/staging.env"
prepare() { DHARA_ENV_FILE="$staging" bash ops/bootstrap.sh api.example.org "$1"; }
prepare https://preview.example.org
before=$(sha256sum "$staging")
prepare https://preview.example.org
if prepare https://changed.example.org; then exit 1; fi
test "$before" = "$(sha256sum "$staging")"
if DRILL_TOKEN=invalid DHARA_ENV_FILE="$staging" bash ops/manage.sh preflight; then exit 1; fi
token=$(openssl rand -hex 32)
printf 'PG_OWNER_PASSWORD=%s\nAUDIT_PASSWORD=%s\nDRILL_TOKEN=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" "$token" > "$DHARA_ENV_FILE"
printf 'API_HOST=localhost\nVIEWER_ORIGIN=http://127.0.0.1:3000\nBIND_IP=127.0.0.1\n' >> "$DHARA_ENV_FILE"
# Retry transient registry/build failures before creating persistent services.
if BIND_IP=0.0.0.0 bash ops/manage.sh preflight; then exit 1; fi
dc build || { sleep 15; dc build; }
if ! bash ops/manage.sh deploy; then
  dc logs --tail 20 api proxy
  exit 1
fi
docker image inspect dhara-api:staging --format 'image_bytes={{.Size}} arch={{.Architecture}}'
dc exec -T api du -sh /app/frontend/public/native-b0 /app/docs/evidence
dc exec -T api pip check
dc exec -T proxy cat /data/caddy/pki/authorities/local/root.crt > "$RUNNER_TEMP/drill.crt"
sudo cp "$RUNNER_TEMP/drill.crt" /usr/local/share/ca-certificates/drill.crt
sudo update-ca-certificates
mkdir -p "$HOME/.pki/nssdb"
certutil -N -d "sql:$HOME/.pki/nssdb" --empty-password
certutil -A -d "sql:$HOME/.pki/nssdb" -n dhara -t "C,," -i "$RUNNER_TEMP/drill.crt"
mkdir -p "$HOME/.local/share/pki"
if [[ ! -e "$HOME/.local/share/pki/nssdb" ]]; then
  ln -s "$HOME/.pki/nssdb" "$HOME/.local/share/pki/nssdb"
fi
echo "Verify TLS and native readiness"
check ready | jq -e '.status=="ready"'
check health | jq -e '.native_valid_pixels==934462 and .audit_backend=="postgis"'
check cities | jq -e '.count==3'
for route in cities/delhi_ncr/summary deformation hotspots timeseries?area_id=NEG-01 experiments; do
  check "$route" >/dev/null
done
url=https://localhost/api/v1
code() { curl --max-time 15 -s -o /dev/null -w "%{http_code}" "$@"; }
test "$(code "$url/jobs")" = 403
rejected=$(curl --max-time 15 -sS -o "$RUNNER_TEMP/rejected.json" -w '%{http_code}' \
  "$url/area-analysis" --json '{"cityId":"unexpected-value","geometry":{"type":"Point","coordinates":[77,28]}}')
test "$rejected" = 422
jq -e '.detail.code=="VALIDATION_ERROR"' "$RUNNER_TEMP/rejected.json"
if grep -q unexpected-value "$RUNNER_TEMP/rejected.json"; then exit 1; fi
head -c 1000001 /dev/zero > "$RUNNER_TEMP/oversized.bin"
test "$(code "$url/area-analysis" --json "@$RUNNER_TEMP/oversized.bin")" = 413
test "$(code "$url/jobs" --json '{"dry_run":true}')" = 403
test "$(sql dhara "select has_table_privilege('audit','dhara_area_queries','INSERT') and not has_table_privilege('audit','dhara_area_queries','SELECT,UPDATE,DELETE,TRUNCATE')")" = t
for city in kolkata ahmedabad; do
  registry=frontend/src/data/verified/city_releases.json
  if jq -e --arg city "$city" 'has($city)' "$registry" >/dev/null; then
    check "deformation?city_id=$city" | jq -e --arg city "$city" --slurpfile reg "$registry" \
      '.city_id==$city and .run_id==$reg[0][$city].meta.run_id and .native_tiles_ready'
  else
    test "$(code "$url/deformation?city_id=$city")" = 422
  fi
done
test "$(code -X OPTIONS "$url/health" -H 'Origin: https://invalid.example' -H 'Access-Control-Request-Method: GET')" = 400
echo "Verify dry run registry"
job_check() { ORIGIN=https://localhost DHARA_RUNNER_TOKEN="$token" python3 scripts/check_job_receipt.py "$1" "$RUNNER_TEMP/receipt.json"; }
job=$(job_check dry-run)
dc restart api
curl -fsS --retry 12 --retry-all-errors "$url/ready" >/dev/null
test "$(job_check verify)" = "$job"
body='{"geometry":{"type":"Point","coordinates":[77.07316832,28.52309929]}}'
for i in 1 2; do
  curl -fsS "$url/area-analysis" --json "$body" | jq -e '.velocity.mean == -83.9215087890625'
done
test "$(sql dhara 'select count(*) from dhara_area_queries')" = 1
curl -fsS "$url/reports" --json "$body" | jq -e '.summary.velocity.mean == -83.9215087890625'
curl -fsS "$url/area-analysis" --json '{"geometry":{"type":"Point","coordinates":[76.61473405,28.78085697]}}' | jq -e '.velocity==null and .status=="masked_out"'
test "$(code "$url/area-analysis" --json '{"geometry":{"type":"Polygon","coordinates":[]}}')" = 422
echo "Verify backup and monitoring"
bash ops/manage.sh backup
old="$DHARA_BACKUPS/snapshot-20000101T000000Z"
cp -r "$DHARA_BACKUPS"/snapshot-* "$old"
touch -d "16 days ago" "$old"
sleep 1
bash ops/manage.sh backup
test ! -d "$old"
snapshots=("$DHARA_BACKUPS"/snapshot-*)
test "${#snapshots[@]}" = 2
broken="$RUNNER_TEMP/broken-snapshot"
cp -r "${snapshots[1]}" "$broken"
sed -i '/jobs.tgz/d' "$broken/SHA256SUMS"
if bash ops/manage.sh restore-check "$broken"; then exit 1; fi
cp "${snapshots[1]}/SHA256SUMS" "$broken/"
printf 'damage' >> "$broken/jobs.tgz"
if bash ops/manage.sh restore-check "$broken"; then exit 1; fi
bash ops/manage.sh restore-check "${snapshots[1]}"
target=$(basename "$DHARA_BACKUPS"/restore_*)
grep -q "$job" "$DHARA_BACKUPS/$target/jobs_registry.json"
query='select md5(row_to_json(q)::text) from dhara_area_queries q order by id'
test "$(sql dhara "$query")" = "$(sql "$target" "$query")"
bash ops/manage.sh monitor
touch -d "27 hours ago" "${snapshots[1]}/SHA256SUMS"
if bash ops/manage.sh monitor; then exit 1; fi
touch "${snapshots[1]}/SHA256SUMS"
dc stop database
test "$(code "$url/ready")" = 503
test "$(code "$url/area-analysis" --json '{"geometry":{"type":"Point","coordinates":[77.07,28.52]}}')" = 503
if bash ops/manage.sh monitor; then exit 1; fi
if bash ops/manage.sh backup; then exit 1; fi
if compgen -G "$DHARA_BACKUPS/.pending.*" >/dev/null; then exit 1; fi
started=$(date +%s%3N)
dc start database
curl -fsS --retry 12 --retry-all-errors "$url/ready" >/dev/null
echo "database_recovery_ms=$(( $(date +%s%3N) - started ))"
test "$(sql dhara 'select count(*) from dhara_area_queries')" = 2
dc logs api | grep 'dhara_api_error status=503'
cd frontend
export NEXT_PUBLIC_DHARA_API_URL=https://localhost
export NODE_EXTRA_CA_CERTS="$RUNNER_TEMP/drill.crt"
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000 &
curl --retry 15 --retry-connrefused -fsS http://127.0.0.1:3000/deformation >/dev/null
ORIGIN=https://localhost VIEWER=http://127.0.0.1:3000 bash ../ops/probe.sh
node scripts/check-staging.mjs
cd "$repo"
# Fresh per-IP budget and cold process cache. No production or worker hosts.
dc restart api
curl -fsS --retry 12 --retry-all-errors "$url/ready" >/dev/null
python3 ops/endurance.py
