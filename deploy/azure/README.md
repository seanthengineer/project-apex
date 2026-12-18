# Avalon on a single Azure Linux VM

These templates are prepared for the existing Azure Linux VM. Deploy only an owner-approved integrated release containing both Avalon PRs. Verify the actual OS, mount, capacity, firewall, DNS, certificate, Node path and service users before use. No VM inventory or live secrets are assumed.

## Release layout

Use a root-owned immutable checkout under `/opt/apex/releases/<sha>` and an atomic `/opt/apex/current` symlink. Keep the previous release. Use Python 3.13 on x86-64 Linux and Node 22. In the new release root, build before changing the active symlink.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements/production-linux-py313.txt
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python -m pip check
.venv/bin/python -c "import fastf1, fastapi, filelock, uvicorn, apex.trackside.api"
test -s data/reference/fia/sources.csv
(cd web && npm ci && npm run test:unit && APEX_LAB=0 NEXT_PUBLIC_TRACKSIDE_FIXTURE=0 npm run build)
```

Use the editable installation inside each immutable release. The FIA registry is resolved from the source tree. Keep assets, research, contracts and docs/research alongside web for prerendering. The [production lock](../../requirements/production-linux-py313.txt) pins dependencies and the editable-build backend. Record the actual Python patch version, pip freeze, lock SHA-256 and release SHA with each build. Give only the unprivileged apex-web user write access to its own .next/cache directory. Keep the API user separate. Verify the lock and audit on the VM before switching to the release.

Mount persistent managed storage at /var/lib/apex via UUID in fstab. Verify with findmnt and only then place a root-owned .persistent sentinel on the mounted volume. Create state owned by apex-api (0700), plus the empty inputs directory and fia owned by root and readable only by the API group. Supply only trusted provider caches and applicable FIA transcriptions. FastF1 caches may contain executable pickle data. Never populate them from user uploads. Empty inputs/fia are permitted, with corresponding evidence unavailable. Do not copy private workstation data into a release.

For this VM, keep TRACKSIDE_INPUT_CACHE empty and put the service-owned working copy of any existing FastF1 cache under TRACKSIDE_STORAGE/fastf1/cache. The locked FastF1 HTTP cache opens a SQLite write transaction even during offline cache initialization. A populated, read-only FastF1 input cache could therefore stall. Preserve the original archive separately, read-only, and copy its trusted contents into the writable acquisition cache before starting the service. Keep TracingInsights and OpenF1 manifests with their matching provider files and records. Do not combine snapshots from different revisions. A fresh installation can start with empty working caches and a catalogue refresh. Verify the paths before any copy or migration.

Use a dedicated filesystem sized for the VM. The API rejects new writes below 512 MiB free. Alert before this point and on quota exhaustion. At exclusive startup a generated cache over 4 GiB, containing records older than 30 days, or under free-space pressure is retired together to keep dependent artifacts consistent. Abandoned temporary files from derived-record writes are removed at that point. The daily systemd restart bounds the cleanup interval and can interrupt jobs. Original observations, provider caches and manifests are retained separately. Archive them together offline before capacity is exhausted. Never prune the input checkout. Keep the state directory and all lock-file parents writable exclusively by the API service account and root.

## Secrets and origin

Create /etc/apex as root, mode 0700. Create fresh files with umask 077. Use these commands only on initial provisioning and keep secrets out of shell arguments, logs, client bundles and Git.

```sh
umask 077
install -d -m 0700 /etc/apex
install -m 0600 deploy/azure/api.env.example /etc/apex/api.env
install -m 0600 deploy/azure/web.env.example /etc/apex/web.env
printf 'TRACKSIDE_ACCESS_KEY=%s\n' "$(openssl rand -hex 32)" > /etc/apex/shared.env
printf 'TRACKSIDE_ADMIN_KEY=%s\n' "$(openssl rand -hex 32)" >> /etc/apex/api.env
```

Rotate both server processes together for the shared key. Never supply the admin key to Next. Replace apex.example.com consistently with the exact public HTTPS origin, canonical Host and certificate hostname. The frontend PR #17 implements TRACKSIDE_PUBLIC_ORIGIN, browser Origin and Host checks, loopback-only upstream access and local polling cancellation. The efc908a proxy always rejects public hostnames. Leave TRACKSIDE_LOCAL_REAL_DATA unset in production. Public catalogue refresh and job deletion are forbidden. The operator uses both X-Trackside-Key and X-Trackside-Admin on loopback. All v1 payloads retain the existing schema.

The nginx template sets HSTS, Host, X-Forwarded-Host and X-Forwarded-Proto, strips both inbound Trackside credential headers and limits request bodies to 16 KiB. The two optional satellite paths in web.env.example are absolute server-only file paths. Enable them only after validating the files and applicable rights, and make the directories readable by apex-web. Keep both unset if the imagery is unavailable.

## Switching the release

Plan a maintenance window. Retain a copy of the previous active symlink target, systemd units, nginx virtual host and environment files in a protected location. Drain public ingress and stop the existing APEX services and readiness timer. Take a consistent snapshot of the persistent storage before migration. Use the existing trusted Azure disk or backup process. Verify that the release directory exists and the currently active path is a symlink.

For a prepared release, quiesce the services as an operator and record the active target.

```sh
(
  set -eu
  test -L /opt/apex/current
  readlink -f /opt/apex/current
  systemctl stop apex-ready.timer apex-refresh.service apex-web.service apex-api.service
)
```

Take and verify the pre-release state snapshot and protected configuration backup now. Complete any cache migration before activating the new release. After those checks, replace the placeholder SHA and switch the symlink. The staging symlink must be absent.

```sh
(
  set -eu
  release=/opt/apex/releases/REPLACE_WITH_APPROVED_SHA
  test -d "$release/web/.next"
  test -L /opt/apex/current
  test ! -e /opt/apex/current.next
  test ! -L /opt/apex/current.next
  ln -s "$release" /opt/apex/current.next
  mv -T /opt/apex/current.next /opt/apex/current
)
```

Use the saved previous target for rollback. Do not build in the currently active release. On the first conversion from the existing VM layout, adapt the active path and unit ownership under maintenance before using the symlink switch. Do not create or format a new disk as part of a routine release.

## Startup and verification after approval

1. Verify the service files with systemd-analyze verify and install the units and timer in /etc/systemd/system. Run systemctl daemon-reload and systemctl enable --now apex-api.service. Use exactly one process per storage root. Its watchdog exits on workers still blocked 30 seconds beyond cancellation or deadline. A restart loses all pending jobs. Clients must request them again.
2. On an empty catalogue expect HTTP 503 at http://127.0.0.1:8000/readyz. After acquisition clearance run systemctl start apex-refresh.service and inspect journalctl -u apex-refresh. It requests schedules only. Check uncovered seasons and freshness. Enable and start apex-ready.timer and apex-web.service. Forward failed readiness units and restart loops to VM alerts. A ready response confirms a nonempty catalogue, storage headroom and no stalled worker. It cannot verify every provider or frontend origin.
3. Configure the HTTPS certificate and automatic renewal. Install nginx.conf in the nginx http context, check nginx -t, then enable and reload nginx. The HTTPS virtual host includes HSTS. Allow only ports 80 and 443 publicly in the Azure network security group and host firewall. Restrict management access. Never expose 3000 or 8000. Confirm with ss -ltnp. Rate limits assume nginx sees the real peer directly.
4. Verify a public HTTPS catalogue GET, the HSTS response header, foreign-origin rejection, public refresh and deletion denial, bare loopback API denial, readiness, known cached comparison, telemetry and unavailable geometry states. Check missing credentials cause startup failure in a separate test process. Confirm satellite registration files and rights separately. The default workstation outputs/tmp paths are absent on a clean VM.

For example, against the actual approved hostname:

```sh
origin=https://apex.example.com
curl --fail-with-body http://127.0.0.1:8000/readyz
curl -fsSI "$origin/"
curl -fsS "$origin/api/trackside/v1/catalog" -o /dev/null
curl -sS -o /dev/null -w '%{http_code}\n' -H 'Origin: https://foreign.example' "$origin/api/trackside/v1/catalog"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST -H "Origin: $origin" "$origin/api/trackside/v1/catalog/refresh"
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/api/trackside/v1/catalog
```

The final three checks must return 403. Examine the real browser's Trackside workflow and the operator readiness logs before restoring normal public ingress.

## Rollback

Drain ingress and stop the readiness timer, catalogue refresh, apex-web and apex-api. Preserve the failed release, its logs and a consistent snapshot of its state. Restore the matched units, HTTPS nginx configuration and environment from protected backups. Switch current back with the same atomic symlink procedure, using the saved previous release target. HSTS remains effective in visitors' browsers, so retain valid HTTPS through rollback. If the old release cannot read the new cache format, attach its pre-upgrade state snapshot without overwriting newer observations. Run systemctl daemon-reload and nginx -t, then restart the previous services and readiness timer. Repeat the readiness, HTTPS and access checks before restoring ingress. If the previous release is the loopback-only build, keep public Trackside disabled and verify the rest of the site until a compatible release is available.
