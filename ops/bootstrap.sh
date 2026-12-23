#!/usr/bin/env bash
# Prepare once or repeat safely. No deployment, DNS change or credential rotation.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
host=${1:?staging API hostname required}
viewer=${2:?HTTPS preview origin required}
envfile=${DHARA_ENV_FILE:-/etc/dhara/viewer.env}
[[ "$host" =~ ^[a-zA-Z0-9.-]+$ && "$viewer" =~ ^https://[a-zA-Z0-9.-]+$ ]] ||
  { echo 'Invalid hostname or preview origin' >&2; exit 1; }
[[ "$envfile" == /* && ! -L "$envfile" ]]
parent=$(dirname "$envfile")
[[ -d "$parent" && -O "$parent" && ! -L "$parent" ]]
[[ "$(realpath "$parent")/" != "$PWD/"* ]] || { echo 'Store secrets outside checkout' >&2; exit 1; }
[[ "$(uname -m)" == aarch64 && "$(docker info --format '{{.Architecture}}')" =~ ^(aarch64|arm64)$ ]]
[[ "$(nproc)" -ge 2 && "$(awk '/MemTotal/ {print $2}' /proc/meminfo)" -ge 4194304 ]]
revision=$(git rev-parse HEAD)
git diff --quiet HEAD || { echo 'Use a clean reviewed checkout' >&2; exit 1; }
if [[ ! -e "$envfile" ]]; then
  pending=$(mktemp "$parent/.dhara.XXXXXX")
  trap 'rm -f -- "$pending"' EXIT
  owner=$(openssl rand -hex 32)
  audit=$(openssl rand -hex 32)
  {
    printf 'API_HOST=%s\nVIEWER_ORIGIN=%s\nAPI_IMAGE=dhara-api:%s\n' "$host" "$viewer" "$revision"
    printf 'PG_OWNER_PASSWORD=%s\nAUDIT_PASSWORD=%s\n' "$owner" "$audit"
  } > "$pending"
  DHARA_ENV_FILE="$pending" bash ops/manage.sh preflight
  ln -T "$pending" "$envfile"
fi
for setting in "API_HOST=$host" "VIEWER_ORIGIN=$viewer" "API_IMAGE=dhara-api:$revision"; do
  grep -Fxq "$setting" "$envfile" || { echo 'Configuration drift. Review before updating.' >&2; exit 1; }
done
bash ops/manage.sh preflight
echo 'Staging configuration verified. No containers changed.'
