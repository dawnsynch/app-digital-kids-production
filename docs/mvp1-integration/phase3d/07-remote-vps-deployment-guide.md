# Phase 3D-6 Remote VPS Deployment Guide

Status: repository implementation complete; no VPS, DNS, firewall or public service was changed.

This guide prepares a Debian/Ubuntu-style Linux VPS for the Docker Compose deployment in this repository. Replace every `<placeholder>` from verified infrastructure records. Commands are labelled **Inspection**, **Safe configuration**, **Potentially disruptive**, or **Production approval required**.

## 1. Architecture and boundaries

Internet traffic reaches one Nginx reverse proxy on ports 80/443. The proxy routes `/` to an unprivileged static React container and `/api/` to an unprivileged FastAPI container. FastAPI and PostgreSQL have no published host ports. PostgreSQL has an environment-specific named volume on an internal Docker network. Alembic is an explicit one-time deployment step, not an API startup action.

The deployment does not automate the historical SQLite-to-PostgreSQL cutover. Follow `06-postgresql-cutover-and-recovery-runbook.md` for that separately approved change.

## 2. Capacity planning

These are estimates, not measured capacity guarantees:

| Profile | vCPU | RAM | SSD free space | Suitable use |
|---|---:|---:|---:|---|
| Minimum private staging | 2 | 4 GB | 30 GB plus backups | Synthetic accounts, mock AI, low concurrency |
| Recommended initial production | 4 | 8 GB | 80 GB plus off-server backups | Small family pilot after all governance gates |
| Growth trigger | measure | measure | alert at 70%, act at 80% | Resize after load, pool, latency and database-growth evidence |

Two API workers are the starting production value. PostgreSQL, image builds, restore rehearsal and monitoring need headroom. AI requests are outbound provider calls; image size alone is not a sizing signal. Record expected concurrent users, daily generations, retention period, database growth and backup size before purchase.

Managed PostgreSQL reduces backup/PITR/failover burden and is preferable when availability and budget justify it. Self-hosted PostgreSQL is acceptable for restricted staging and a small initial service only with private networking, encrypted off-server backups, restore rehearsal and an assigned database owner.

## 3. Inspect the target before changing it

**Inspection** — run through the existing administrator account:

```bash
cat /etc/os-release
uname -a
nproc
free -h
df -hT
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
ip -brief address
ip route
timedatectl status
ss -lntup
sudo ufw status verbose || true
sudo nft list ruleset || true
docker version || true
docker compose version || true
docker info --format '{{json .}}' || true
systemctl --failed
getent hosts <frontend-hostname>
```

Confirm and record: distribution/version, public and private IPs, storage type, bandwidth allowance, SSH source restrictions, existing applications, existing reverse proxy, Docker networks/volumes, host monitoring, backup agent, Cloudflare zones and the intended staging/production hostnames. Do not assume the VPS is empty.

## 4. Create a deployment identity safely

**Potentially disruptive** — keep the original SSH session open. Test a second session before changing SSH policy:

```bash
sudo adduser --disabled-password --gecos '' digital-kids-deploy
sudo install -d -m 0700 -o digital-kids-deploy -g digital-kids-deploy /home/digital-kids-deploy/.ssh
sudo install -m 0600 -o digital-kids-deploy -g digital-kids-deploy /tmp/approved_deploy_authorized_keys /home/digital-kids-deploy/.ssh/authorized_keys
```

Verify `ssh digital-kids-deploy@<server>` in a new terminal. Only then consider disabling password or root SSH login. Validate SSH configuration before reload:

```bash
sudo sshd -t
sudo systemctl reload ssh
```

Docker socket membership is effectively root-equivalent. If the deploy account joins the Docker group, treat its key as privileged, restrict it to the deployment target, rotate it, and protect it with GitHub environment controls. A stricter alternative is a reviewed command allowlist through sudo. Never install an unrestricted privileged self-hosted CI runner merely for convenience.

## 5. OS, time and security updates

**Potentially disruptive** — schedule updates around existing workloads:

```bash
sudo apt-get update
sudo apt-get upgrade
sudo apt-get install ca-certificates curl gnupg jq age unattended-upgrades
sudo timedatectl set-timezone UTC
```

Review unattended-upgrades and reboot policy with the server owner. Nairobi time remains an application display setting; infrastructure and database clocks should use UTC.

## 6. Install Docker from the supported repository

**Potentially disruptive** — use Docker's current instructions for the verified distribution rather than a convenience script. The expected packages are Docker Engine, Buildx and the Compose plugin. Verify:

```bash
docker version
docker compose version
sudo systemctl is-enabled docker
sudo systemctl is-active docker
```

Configure bounded daemon logs if no host policy already exists. Merge with, do not overwrite, existing `/etc/docker/daemon.json`:

```json
{
  "log-driver": "json-file",
  "log-opts": {"max-size": "10m", "max-file": "5"}
}
```

Validate JSON and coordinate the Docker restart because it affects every container on the host.

## 7. Firewall and origin access

**Production approval required. Warning:** firewall and SSH mistakes can lock out the server. Docker-published ports can bypass simplistic UFW expectations; inspect the `DOCKER-USER` chain and test from an external host.

Permit SSH only from approved administration/CI sources where practical, and permit HTTP/HTTPS. Do not open 5432 or 8000. If Cloudflare proxies the origin, consider restricting 80/443 to current Cloudflare origin ranges plus an approved break-glass source, maintained automatically and reviewed. A Cloudflare proxy does not protect an unrestricted origin IP.

Example policy shape, not a copy/paste authorization:

```bash
sudo ufw allow from <approved-admin-cidr> to any port 22 proto tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw status numbered
```

Enable only after confirming a tested recovery route.

## 8. DNS and TLS

**Production approval required.** Create verified A/AAAA records for distinct private staging and production hostnames. An API hostname is not needed because the browser uses same-origin `/api`; this avoids extra CORS and certificate surface.

Use Cloudflare **Full (strict)**, never Flexible. The origin certificate must be either publicly trusted or an approved Cloudflare Origin CA certificate. Origin CA certificates are not suitable for normal direct-origin browser access. Keep the key in a root/deploy-readable mode-0600 path and never in Git.

Before changing DNS, verify the certificate names and dates:

```bash
openssl x509 -in /srv/digital-kids/secrets/tls/fullchain.pem -noout -subject -issuer -dates -ext subjectAltName
```

The checked-in reverse proxy redirects HTTP to HTTPS, terminates TLS 1.2/1.3, applies security headers and rate limiting, and forwards only private-network traffic.

## 9. Server directories

**Safe configuration:** adjust group ownership to the approved deploy model.

```bash
sudo install -d -m 0750 -o digital-kids-deploy -g digital-kids-deploy /srv/digital-kids/app
sudo install -d -m 0700 -o digital-kids-deploy -g digital-kids-deploy /srv/digital-kids/secrets
sudo install -d -m 0700 -o digital-kids-deploy -g digital-kids-deploy /srv/digital-kids/state/staging /srv/digital-kids/state/production
sudo install -d -m 0700 -o digital-kids-deploy -g digital-kids-deploy /srv/digital-kids/backups/staging /srv/digital-kids/backups/production
```

Clone/fetch using a read-only deploy key, then check out the exact accepted SHA. Do not deploy an uncommitted checkout:

```bash
cd /srv/digital-kids/app
git fetch --tags --prune
git checkout --detach <accepted-full-commit-sha>
git status --short
```

## 10. Runtime secrets and configuration

Copy `deployment/env/staging.env.example` or `production.env.example` to a path outside the checkout, such as `/srv/digital-kids/secrets/production.env`, then:

```bash
chmod 0600 /srv/digital-kids/secrets/production.env
openssl rand -base64 48
```

Use the random output independently for JWT and database credentials, URL-encoding the database password inside `DATABASE_URL`. Do not put secrets in build arguments, the React bundle, CI logs or shell history. Production must keep `ADMIN_ACCESS_ENABLED=false` until approved MFA/IdP exists. Keep guardian consent enabled. Start with mock AI and live AI off; only enable provider processing after governance and budget approval.

Compose's restricted environment file is pragmatic VPS secret injection, not encryption-at-rest or complete rotation governance. A managed secret service is preferred as operations mature.

## 11. Registry authentication

Use a read-only package token or short-lived registry credential, not a developer's broad personal token:

```bash
printf '%s' '<read-only-registry-token>' | docker login ghcr.io --username '<registry-user>' --password-stdin
```

Verify `API_IMAGE`, `WEB_IMAGE`, `PROXY_IMAGE` and `POSTGRES_IMAGE` all use an accepted `sha-<full-sha>` tag or digest. `latest` is rejected.

## 12. First private staging deployment

Use synthetic accounts only. Validate the configuration and target identity:

```bash
cd /srv/digital-kids/app
RUNTIME_ENV_FILE=/srv/digital-kids/secrets/staging.env ./deployment/scripts/preflight.sh
RUNTIME_ENV_FILE=/srv/digital-kids/secrets/staging.env ./deployment/scripts/deploy.sh
RUNTIME_ENV_FILE=/srv/digital-kids/secrets/staging.env ./deployment/scripts/status.sh
```

Expected: preflight identifies staging, PostgreSQL becomes healthy, exactly one Alembic head is applied, frontend/API become healthy through TLS, and the release file equals the full SHA. No PostgreSQL/API port appears in `ss -lnt`.

For production with existing data, `deploy.sh` refuses migration without a recent verified backup manifest. The first historical cutover is not this command; use the Phase 3D-4 runbook.

## 13. Manual functional validation

Use synthetic accounts and mock AI:

1. Open `https://<private-staging-hostname>` through approved access.
2. Register/sign in a synthetic parent.
3. Create a synthetic learner, grant test consent and configure a PIN.
4. Verify parent and learner login, Practice, Academic Learning, Bible Learning, assignments, marking, progress and parent settings.
5. Verify admin routes remain denied.
6. Verify AI responses are mock-mode and usage ceilings display/deny correctly.
7. Inspect browser console/network for mixed content, wrong-origin calls or leaked secrets.

CLI checks:

```bash
curl --fail --silent https://<hostname>/api/health | jq
curl --fail --silent https://<hostname>/release.txt
docker compose --env-file <runtime-env> -f docker-compose.prod.yml ps
docker compose --env-file <runtime-env> -f docker-compose.prod.yml logs --since 15m --tail 200
```

Never paste logs containing tokens or child data into public tickets.

## 14. Backup and restore verification

Install and securely back up the private key corresponding to `BACKUP_AGE_RECIPIENT`, separately from the VPS. Run:

```bash
RUNTIME_ENV_FILE=<runtime-env> ./deployment/scripts/backup.sh
RUNTIME_ENV_FILE=<runtime-env> BACKUP_AGE_IDENTITY_FILE=<restricted-age-identity> ./deployment/scripts/restore-verify.sh <backup.dump.age>
```

Restore verification creates a uniquely named disposable PostgreSQL container, network and volume, checks the checksum, Alembic revision, foreign-key validation and safe counts, then removes only those disposable resources. Copy encrypted backup objects and manifests to restricted off-server object storage using the approved host backup agent. `pg_dump` is logical recovery, not PITR.

## 15. Routine service operations

```bash
# Inspect
RUNTIME_ENV_FILE=<runtime-env> ./deployment/scripts/status.sh

# Restart application containers without touching PostgreSQL storage
docker compose --env-file <runtime-env> -f docker-compose.prod.yml restart api frontend reverse-proxy

# Stop containers while preserving the named volume
docker compose --env-file <runtime-env> -f docker-compose.prod.yml stop

# Start again
docker compose --env-file <runtime-env> -f docker-compose.prod.yml start
```

Never use `docker compose down -v` for this application.

## 16. Troubleshooting

- **Wrong target:** correct `EXPECTED_HOSTNAME`; never bypass the check.
- **TLS failure:** verify mount paths, key permissions, SAN, chain and Cloudflare Full (strict).
- **502:** inspect `api`/`frontend` health and private networks; do not expose their ports as a shortcut.
- **Database unavailable:** inspect `postgres` health, disk and credentials; do not recreate the volume.
- **Alembic multiple heads:** stop and review migration history. Do not stamp around it.
- **Health release mismatch:** images and runtime SHA are inconsistent; stop and deploy the accepted pair.
- **Backup stale/unverified:** create and restore-verify a new encrypted backup.
- **Migration failure:** leave traffic stopped, preserve logs and backup, and follow the recovery runbook.
- **AI incident/cost spike:** set `LIVE_AI_PROCESSING_ENABLED=false`, redeploy configuration, preserve usage/audit evidence and investigate.

No production or external family onboarding is authorized by completing this guide alone.
