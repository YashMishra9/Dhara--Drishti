#!/usr/bin/env bash
# Run from a trusted checkout with Docker Compose v2 and a private env file.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
envfile=${DHARA_ENV_FILE:-/etc/dhara/viewer.env}
root=${DHARA_BACKUPS:-/var/backups/dhara}
dc() { docker compose --env-file "$envfile" -p "${DHARA_PROJECT:-dhara}" -f compose.yml "$@"; }
db() { dc exec -T database "$@"; }
sql() { db psql -v ON_ERROR_STOP=1 -U owner -d "$1" -Atc "$2"; }
verify_snapshot() (
    cd "$1" || exit 1
    # A successful partial checksum list does not constitute a complete backup.
    for file in SHA256SUMS jobs.tgz audit.dump; do
      [[ -f "$file" && ! -L "$file" && -s "$file" ]] || exit 1
    done
    sha256sum jobs.tgz audit.dump | cmp -s - SHA256SUMS
)
case "${1:-}" in
  preflight|deploy)
    # Refuse world-readable files, weak/duplicate passwords and unsafe origins.
    [[ -f "$envfile" && ! -L "$envfile" && "$(stat -c %a "$envfile")" == 600 && -O "$envfile" ]] ||
      { echo "Expected owned private mode 600 file at $envfile" >&2; exit 1; }
    docker info >/dev/null
    test "$(df -Pk . | awk 'END {print $4}')" -gt 6291456 || { echo "Need 6 GiB free" >&2; exit 1; }
    dc config --format json | python3 -c '
import json, re, sys
services = json.load(sys.stdin)["services"]
db = services["database"]["environment"]
host = services["proxy"]["environment"]["API_HOST"]
api = services["api"]["environment"]
passwords = {db["POSTGRES_PASSWORD"], db["AUDIT_PASSWORD"]}
if len(passwords) != 2 or not all(re.fullmatch("[a-fA-F0-9]{64}", p) for p in passwords):
    sys.exit("Generate distinct hex passwords as documented")
if api.get("DHARA_DRY_RUN_ONLY") != "1":
    sys.exit("Viewer must be dry-run only")
if host == "localhost":
    ports = services["proxy"]["ports"]
    if not ports or any(p.get("host_ip") != "127.0.0.1" for p in ports) or api["DHARA_CORS_ORIGINS"] != "http://127.0.0.1:3000":
        sys.exit("Local drill requires loopback binding and viewer")
else:
    dns = r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}"
    if not re.fullmatch(dns, host) or not re.fullmatch("https://" + dns, api["DHARA_CORS_ORIGINS"]):
        sys.exit("Expected a DNS hostname and one HTTPS viewer origin")
    if api.get("DHARA_RUNNER_TOKEN"):
        sys.exit("Keep jobs locked on the public viewer")
'
    if [[ "$1" == deploy ]]; then dc up --build -d --wait --wait-timeout 180; fi
    ;;
  backup)
    mkdir -p "$root"
    exec 9>"$root/.lock"
    flock -n 9
    work=$(mktemp -d "$root/.pending.XXXXXX")
    # A failed dump must not leave partial audit or registry data behind.
    trap 'if [[ -d "$work" ]]; then rm -f -- "$work/audit.dump" "$work/jobs.tgz" "$work/SHA256SUMS"; rmdir -- "$work"; fi' EXIT
    db pg_dump -U owner -Fc dhara > "$work/audit.dump"
    db pg_restore --list < "$work/audit.dump" >/dev/null
    dc exec -T api tar -C /app/tmp/api_jobs -czf - . > "$work/jobs.tgz"
    tar -tzf "$work/jobs.tgz" >/dev/null
    (cd "$work"; sha256sum jobs.tgz audit.dump > SHA256SUMS)
    verify_snapshot "$work"
    mv -T "$work" "$root/snapshot-$(date -u +%Y%m%dT%H%M%SZ)"
    # Expire only complete, dated snapshots here after a new backup succeeds.
    find "$root" -mindepth 1 -maxdepth 1 -type d -name 'snapshot-????????T??????Z' -mmin +20160 -exec sh -c '
      for d do
        if test -f "$d/SHA256SUMS"; then
          rm -- "$d/jobs.tgz" "$d/audit.dump" "$d/SHA256SUMS"
          rmdir -- "$d"
        fi
      done' sh {} +
    ;;
  restore-check)
    snapshot=$(realpath "${2:?snapshot directory required}")
    verify_snapshot "$snapshot" || { echo "Incomplete or corrupt snapshot" >&2; exit 1; }
    target=restore_$(date -u +%Y%m%d%H%M%S)
    db createdb -U owner "$target"
    db pg_restore -U owner -d "$target" --exit-on-error < "$snapshot/audit.dump"
    test "$(sql "$target" 'SELECT count(*) FROM dhara_area_queries WHERE geom IS NULL OR NOT ST_IsValid(geom)')" = 0
    mkdir -m 700 "$root/$target"
    tar -xzf "$snapshot/jobs.tgz" --no-same-owner -C "$root/$target"
    echo "Isolated recovery: $target"
    ;;
  monitor)
    status=0
    host=$(dc exec -T proxy printenv API_HOST)
    curl -fsS --max-time 10 "https://$host/api/v1/ready" | jq -e '.status=="ready"' >/dev/null || status=1
    errors=$(dc logs --since 6m api 2>&1 | grep -c 'dhara_api_error' || true)
    printf 'api_errors=%s\n' "$errors"
    if ((errors > 0)); then status=1; fi
    dc stats --no-stream --format json
    dc exec -T api python - <<'PY' || status=1
import psutil,sys
rss=psutil.Process(1).memory_info().rss
disk=psutil.disk_usage('/app/tmp/api_jobs')
cpu=psutil.Process(1).cpu_percent(interval=1)
print(f"cpu_pct={cpu} api_rss_bytes={rss} volume_free_bytes={disk.free} disk_pct={disk.percent}")
sys.exit(int(cpu>140 or rss>1800000000 or disk.percent>85))
PY
    sql dhara 'SELECT pg_database_size(current_database())' || status=1
    snapshots=("$root"/snapshot-????????T??????Z)
    latest=${snapshots[-1]}
    if [[ ! -d "$latest" ]] || ! find "$latest" -maxdepth 1 -name SHA256SUMS -mmin -1560 | grep -q . || ! verify_snapshot "$latest"; then
      echo 'Latest backup is missing, incomplete, corrupt or older than 26h'
      status=1
    fi
    exit "$status"
    ;;
  *) echo 'Use preflight | deploy | monitor | backup | restore-check SNAPSHOT' >&2; exit 2;;
esac
