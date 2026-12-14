# Phase 3D-6 Production Operations Runbook

Status: operational baseline prepared; production service and real-user operation are not authorized.

## 1. Ownership and service objectives

Assign named application, database, security/privacy, deployment, incident and communications owners. Proposed initial targets requiring business approval:

- RPO: 24 hours with daily logical backup; reduce to 1 hour only after managed PITR or tested WAL archival exists.
- RTO: 4 hours for a rehearsed logical restore on available replacement infrastructure.
- Availability target: define after a monitored staging soak and capacity test.

The repository proves neither PITR nor multi-zone failover. `pg_dump` alone cannot provide them.

## 2. Daily/weekly checks

Daily:

- public frontend and `/api/health` availability;
- container health/restart counts;
- API 5xx, provider failures/timeouts and database connection errors;
- authentication abuse/security audit events;
- AI request/cost thresholds and uncertain reservations;
- backup completion, encryption, off-server copy and alert delivery;
- disk capacity, inode usage, CPU and memory pressure.

Weekly:

- verified restore into a disposable database (or at least per approved rehearsal frequency);
- PostgreSQL growth, slow statements, lock waits and pool saturation;
- certificate expiry, OS security updates and image vulnerability results;
- deploy key, registry token and server access review;
- synthetic parent/learner journey and admin-denial check.

Alert at 70% disk for planning and 80% for urgent action. A host outage, database unavailable state, repeated 5xx, backup failure, unexpected admin enablement or uncontrolled AI spend requires paging an owner.

Use existing host monitoring or a lightweight authenticated uptime service first. Add exporters/Grafana only when server capacity and ownership justify them. Never expose monitoring dashboards anonymously.

## 3. Logs

Compose bounds each container's JSON logs to five 10 MB files. The Docker daemon should have a compatible host default. Centralize only after redaction, retention and access rules are approved.

Never log learner PINs, passwords, JWTs, recovery tokens, API keys, full assessment answers or private Bible reflections. Security/audit records and infrastructure logs have different retention/access requirements. The current application uses mostly default text logging; structured request/error correlation without child content is future hardening.

Useful commands:

```bash
RUNTIME_ENV_FILE=<runtime-env> ./deployment/scripts/status.sh
docker compose --env-file <runtime-env> -f docker-compose.prod.yml logs --since 30m --tail 300 api reverse-proxy
docker inspect --format '{{.Name}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{end}}' $(docker compose --env-file <runtime-env> -f docker-compose.prod.yml ps -q)
```

Do not publish raw logs in issue trackers.

## 4. Backup operations

`backup.sh` creates a custom-format `pg_dump`, encrypts it to an age recipient, records SHA-256 and Alembic output, and marks it unverified. `restore-verify.sh` validates the checksum and restores into unique disposable Docker resources. Only then is `latest.manifest.json` marked verified.

Schedule backup through a reviewed systemd timer or existing backup orchestrator under the deploy identity. Transfer encrypted files/manifests off-server to a versioned, access-restricted destination. Alert on missing backup, unverified manifest, transfer failure and retention failure. Keep the age private key off the VPS with documented recovery access.

Retention proposal requiring approval: 7 daily, 5 weekly and 12 monthly encrypted logical backups, adjusted for privacy retention and storage. Secure deletion must account for object-version retention/legal obligations.

## 5. Restore and disaster recovery

Routine verification must use `restore-verify.sh`; it never points at the active database. For a real recovery:

1. Declare incident and freeze writes/traffic.
2. Preserve current PostgreSQL volume and logs.
3. Select a verified encrypted backup and validate checksum.
4. Provision a different database/volume.
5. Restore, validate revision, constraints, counts, ownership, consent, assessments, AI usage and sequences.
6. Run the full synthetic application smoke suite.
7. Obtain database, application and privacy/security approval.
8. Change one authoritative database endpoint and gradually resume traffic.
9. Preserve incident evidence and reconcile the RPO gap.

Never overwrite the active database to “test” restoration. Follow the Phase 3D-4 runbook for cutover/recovery boundaries.

## 6. Deployment and migration response

Before deployment, confirm immutable images/digests, staging acceptance, target hostname, configuration, backup, one Alembic head, compatibility and approval. `deploy.sh` starts PostgreSQL, inspects current/head, runs one migration container, then updates app containers. It does not migrate from SQLite.

On migration failure: stop, preserve logs and backup, do not repeatedly retry into an unknown state, determine transactional outcome, and use forward-fix or approved recovery. On health failure after a compatible migration, investigate before rollback. Image rollback cannot reverse schema/data changes.

## 7. Security/privacy incidents

For credential exposure: revoke/rotate, invalidate affected sessions, inspect audit/access records, preserve evidence and notify privacy/security ownership. For suspected child-data exposure, minimize further access and follow the approved breach process; do not copy data into chat/tickets.

For AI provider/cost incident:

1. Set `LIVE_AI_PROCESSING_ENABLED=false` and keep usage ceilings finite.
2. Redeploy configuration using the same accepted images.
3. Revoke provider key if compromise is suspected.
4. Reconcile uncertain reservations, provider usage and household/global totals.
5. Resume only after governance and cost-owner approval.

For authentication abuse: retain rate limits, revoke sessions, rotate affected secrets, investigate audit events and avoid enabling admin as a workaround.

## 8. Production gates

Real-user operation remains blocked until guardian verification, privacy retention/deletion operations, AI provider data governance, secure recovery-email delivery, admin MFA/IdP, HTTPS/origin restriction, secrets lifecycle, monitored backups/restores, incident response and cost approvals are complete. Production administrative access must remain disabled in the current implementation.

## 9. Common failure playbooks

- **Disk pressure:** freeze deployments/backups, identify bounded logs/images, expand capacity or remove only reviewed disposable artifacts. Never delete the PostgreSQL volume.
- **Database connection exhaustion:** inspect worker/pool totals and slow transactions; reduce load/workers or resize deliberately.
- **Container restart loop:** inspect health and last 200 redacted log lines; keep traffic stopped until root cause is known.
- **Certificate expiry:** renew through the approved issuer, validate SAN/chain, atomically replace files and reload proxy.
- **Cloudflare 525/526:** verify Full (strict), origin certificate/chain, time and firewall source rules; never switch to Flexible.
- **Wrong release:** compare `release.txt`, release manifest and registry digest, then deploy the accepted immutable pair.
- **Lost deploy access:** use the documented VPS console/break-glass identity, rotate the failed key and review access; do not weaken SSH globally.
