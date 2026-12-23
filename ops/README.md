# Viewer operations and acceptance

Use this single-VM profile for the archived scientific viewer. Keep the workstation processing profile separate. This runbook covers an isolated staging host first. Public release needs owner authorization after staging passes.

```mermaid
flowchart LR
  Browser --> Vercel[Next.js static products]
  Browser -->|HTTPS| Caddy
  Caddy --> API[FastAPI with verified native tiles]
  API -->|INSERT only| DB[(Private PostGIS audit)]
  API --> Registry[Jobs volume]
  Cron --> DB
  Cron --> Registry
  Cron --> Snapshots[Restricted local backups]
  Probe[GitHub Actions] --> Caddy
  Probe --> Vercel
```

## Capacity and account setup

1. A team owner can [register for Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) with a team email, complete identity verification directly with Oracle and enable MFA. Choose the home region carefully. Keep the free account and decline upgrades. Check tenancy usage, quota and the [current Always Free terms](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) before creating anything. Stop if the selected resources have a charge, require trial credits or lack capacity.
2. Under Compute → Instances → Create instance choose an Always Free eligible Ubuntu 24.04 ARM64 image, VM.Standard.A1.Flex, 2 OCPUs, 12 GB RAM and 50 GB boot. This uses 1,488 OCPU-hours and 8,928 GB-hours in 31 days against 1,500 and 9,000 respectively. The tenancy includes 200 GB total block storage and 10 TB/month outbound. Recheck other uses, including boot volumes. This allocation assumes a single active host. For staging use the new host with a staging DNS name, isolated data and Preview only. After acceptance, reuse the host with an independent production project, secrets and volumes, stopping staging first. Never run a second full-size A1 under that quota.
3. Use a public subnet with Internet gateway, a public IP, TCP 80/443 and SSH only from the administrator's IP. Check both VM and VCN firewalls, remove broad SSH rules and keep 5432/8000 private. Install only the operator's **public** SSH key. Verify the host fingerprint via the provider console, configure a local SSH alias and grant the operator sudo for the staging machine. Point a team-owned staging DNS A record at the address. Avoid an AAAA record unless IPv6 works. No paid domain, load balancer or managed database is required when team DNS is available.
4. Give the operator project access to the existing Vercel Preview settings and the preview domain. Keep preview protection enabled. Share only the SSH alias and public hostnames. Never paste private keys, environment files, bearer tokens or payment details into issues or chat.

This fits the observed workload. The [ARM64 drill](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129464) measured a 490,579,337-byte API image, 15 MiB native index/tiles and 3.3 MiB evidence. After the recovery checks, API, database and proxy used 72.41, 58.53 and 20.2 MiB in Docker stats. API RSS was 96,960,512 bytes. Caps are 2 GiB, 1 GiB and 256 MiB respectively, with a 1.5 CPU cap on the API. Keep at least 6 GiB free before builds and check actual Docker, log, database and snapshot growth. The local four-client sample returned 24,302 payload bytes for 32 points. It does not establish sustained demand, peak memory, monthly traffic or uptime.

A1 availability varies and idle instances can be reclaimed over seven days. Keep independent backups. Free hosting cannot guarantee permanence. [Render Free](https://render.com/docs/free) sleeps after 15 minutes idle, lacks persistent disks and expires free Postgres at 30 days. A paid fallback requires separate authorization.

Before a production cutover after approval, disable the staging cron entry, take a final backup and release staging ports and the fixed subnet with `docker compose --env-file /etc/dhara/viewer.env -p dhara -f ops/compose.yml down` from the staging checkout. Preserve the volumes. Use a different project, private environment file and backup root for production, including in cron. Never use `down -v` on a persistent host.

## Staging installation

The [three-city ARM64 rehearsal](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/51380991353) measured a 510,104,455-byte image and 139,329,536-byte API RSS at the monitor sample. Use these figures in place of the earlier Delhi-only sample for sizing. Neither measures peak load. The monitor checks the latest backup against both SHA-256 entries every five minutes. Watch backup size and disk I/O as the audit grows.

On a fresh authorized Ubuntu 24.04 ARM64 staging host, run the following as root from a private administrative session. Use the [Docker Ubuntu repository](https://docs.docker.com/engine/install/ubuntu/), a reviewed full commit SHA and the exact branch preview origin without a path or trailing slash. Never print expanded Compose configuration. Budget only 12 OCPU-hours and 72 GB-hours of spare monthly allowance in a 31-day month. Check other tenancy usage, public IP, egress, snapshots, independent backups and DNS pricing before accepting any resource. A budget alert does not stop charges.

```bash
set -euo pipefail
df -h /
test "$(df -Pk / | awk 'END {print $4}')" -gt 6291456
test "$(dpkg --print-architecture)" = arm64
test "$(. /etc/os-release && echo "$VERSION_ID")" = 24.04
apt-get update
apt-get install -y git curl ca-certificates cron jq openssl python3
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo 'deb [arch=arm64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable' > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
docker compose version
systemctl enable --now docker cron
timedatectl set-timezone UTC
git clone https://github.com/YashMishra9/Dhara--Drishti.git /opt/dhara
cd /opt/dhara
read -rp "Reviewed commit SHA: " revision
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
git checkout --detach "$revision"
test "$(git rev-parse HEAD)" = "$revision"
install -d -m 700 /etc/dhara /var/backups/dhara
```

Resume here on the same clean staging checkout. Compare DNS against the assigned public IP. Verify that `172.29.44.0/28` does not conflict with host networking. The [bootstrap](bootstrap.sh) checks ARM, CPU, RAM, checkout and the rendered Compose profile. It creates private settings once and rejects revision or origin drift. Deployment is a separate command. Use a clean root shell without Compose overrides.

```bash
set -euo pipefail
cd /opt/dhara
read -rp "Staging API hostname: " host
read -rp "Vercel Preview origin including https://: " viewer
getent ahostsv4 "$host"
ip route
bash ops/bootstrap.sh "$host" "$viewer"
bash ops/manage.sh preflight
bash ops/manage.sh deploy
curl --retry 8 --retry-all-errors --retry-delay 5 -fsS "https://$host/api/v1/ready"
bash ops/manage.sh backup
bash ops/manage.sh monitor
if test -e /etc/cron.d/dhara; then cmp ops/dhara.cron /etc/cron.d/dhara
else install -m 0644 ops/dhara.cron /etc/cron.d/dhara; fi
```

- Compose sets `DHARA_CORS_ORIGINS` to `VIEWER_ORIGIN`. Caddy handles ACME and persists certificates. Only the proxy IP is trusted for forwarded client addresses. The API filesystem is read-only except for temporary files and the job volume. It requires a verified native index and all tile hashes at startup. No Redis is needed for the bounded single-process cache. Services restart unless stopped. An unhealthy service needs operator investigation.
- Only the database sees the owner password. Its initialization SQL creates a restricted audit login on **empty** volumes. Keep secrets in the team secret manager. For rotation change the actual roles with interactive psql `\password`, then update the root-only file and recreate the services. Changing the file alone leaves existing role credentials unchanged. Leave `DRILL_TOKEN` unset. The public deployment preflight rejects runner tokens, and the test profile permits dry runs only.
- In Vercel → Project → Settings → Environment Variables set `NEXT_PUBLIC_DHARA_API_URL=https://<staging-host>` for **Preview only**, scoped to the test branch. Rebuild that preview. In an authenticated browser open /deformation, verify the API origin in Network, measure the point and export the polygon below. Recheck the mobile layout. A failed query must visibly clear the prior measurement. A standalone build uses an unset variable. A configured viewer never silently substitutes a local result. Keep the existing production build until authorized.
- After approval, use separate protected production settings. Use a fresh persistent volume set (separate Compose project), its own backup directory and matching cron environment. Set the production viewer origin to `https://dhara-drishti-taupe.vercel.app`, set the Production variable to the new HTTPS API origin and rebuild. Check the exact CORS response, native measurement and website from an external network. Record the deployment IDs and revision. Avoid changing any domain before the candidate passes.

## Monitoring, backup and recovery

- Cron checks readiness, recent 5xx errors, container statistics, disk, DB bytes and completed backup age every five minutes. It alerts via syslog on failure, API CPU above 140% for the sample, RSS above 1.8 GB, disk above 85% or no snapshot in 26 hours. Inspect `journalctl -t dhara-alert -t dhara-monitor -t dhara-backup --since today`. Use `docker system df` and `du -sh /var/backups/dhara` for growth. No request bodies, tokens or raw coordinates belong in alerts.
- In GitHub Settings → Secrets and variables → Actions → Variables set `DHARA_API_ORIGIN` and `DHARA_VIEWER_ORIGIN` to the approved **public** HTTPS origins. After merge, manually run **Hosted viewer health**, then confirm the scheduled checks at minutes 17 and 47 and enable Actions failure notifications for the operator. [The probe](probe.sh) requires readiness, matching CORS, native pixel count, PostGIS, a locked jobs route and HTTP 200 on /deformation. Do not disable preview authentication for this probe. Verify email receipt with a controlled staging failure. GitHub schedules may be delayed.
- At 02:15 UTC daily, cron writes a custom-format dump and job archive plus SHA-256 manifest, then expires complete snapshots older than 14 days. Audit geometries are sensitive. Restrict access and retain encrypted off-host copies using an authorized team backup destination. Local backups alone cannot survive VM loss. Keep encrypted copies of the matching secrets and the deployment revision separately. Keep the job runner disabled while taking consistent snapshots. A backup failure goes to syslog.
- Monthly and before each upgrade, run the following as root using a trusted completed snapshot. Compare row counts, geometry validity (zero invalid), row digests and job IDs with the source at the snapshot time. Keep restored databases and jobs isolated. This operation never changes the active connection.

```bash
cd /opt/dhara
bash ops/manage.sh backup
snapshot=$(find /var/backups/dhara -maxdepth 1 -type d -name 'snapshot-*' | sort | tail -1)
bash ops/manage.sh restore-check "$snapshot"
```

- To recover a lost VM, recreate the reviewed stack on fresh protected volumes with the original roles. Restore into a new database, validate it and the corresponding registry, then stop writers and switch the candidate API to the validated database and jobs volume. Preserve owner UID 10001 on the jobs files. Keep the original database and volumes until the owner accepts the recovered deployment. Never use `down -v` on persistent projects.
- For application rollback retain the previous built image and its matching checkout. Revert Vercel to the known-good deployment, or to the standalone build during an outage. Verify schema compatibility on the isolated restore first. In the previous checkout use the original project name, environment file and previous full SHA, then verify readiness and the probe. Keep DNS and secrets unchanged.

```bash
read -rp "Previous reviewed SHA: " previous
docker image inspect "dhara-api:$previous" --format '{{.Id}}'
API_IMAGE="dhara-api:$previous" docker compose --env-file /etc/dhara/viewer.env \
  -p dhara -f ops/compose.yml up -d --no-build --no-deps --wait api
bash ops/manage.sh monitor
```

## Acceptance record

The 2026-12-19 [host drill](https://github.com/YashMishra9/Dhara--Drishti/actions/runs/50474129464) checked the audit role privileges, 403 for unauthenticated submission, completed dry-run lookup after restart, a cache hit without another audit insert, matching row digests in the restored database, registry recovery, retention of two recent backups and expiry of a 16-day-old test copy. Stopping PostGIS produced 503 responses on readiness and an uncached measurement. The monitor detected the outage and both audit rows survived restart. The same public probe script ran against the isolated origins. Neither public notification delivery nor a cloud VM was tested.

## Scientific acceptance

The disposable [ARM workflow](../.github/workflows/host-smoke.yml) tests real TLS with a temporary trusted local CA, PostGIS, backups, job persistence, an induced database outage and a production Next build using the live API. [The browser script](../frontend/scripts/check-staging.mjs) uses Delhi B0 point (longitude 77.07316832, latitude 28.52309929), relative LOS −83.9215087890625 mm/year. Its polygon contains 969 native centers, 217 valid and mean −43.24241941865139 mm/year. Masked points have no velocity. These measurements are distinct from the 700 m temporal summaries. No vertical motion or full-resolution coverage in other cities is inferred. [The separate rollback drill](../.github/workflows/api-recovery.yml) runs the base API image against restored records. CI is isolated from permanent hosting.
