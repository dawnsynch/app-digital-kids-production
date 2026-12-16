# PostgreSQL Cutover and Recovery Runbook

Status: prepared, not authorized for execution

## 1. Principles

1. There is exactly one authoritative writable database.
2. Never dual-write SQLite and PostgreSQL.
3. Never run rehearsal tools against the active SQLite path or a populated target.
4. Never expose database credentials in command output, Git, reports or tickets.
5. No production cutover occurs without named approvals and a maintenance window.
6. If reconciliation has any unexplained mismatch, the decision is NO GO.

## 2. Roles and approvals

Assign named owners before the window:

- change approver;
- application lead;
- database lead;
- privacy/security approver;
- operations lead;
- rollback decision owner;
- communications owner.

Required evidence includes the accepted Git commit, immutable image references, PostgreSQL version, target host/TLS/roles, current SQLite location, backup destinations, retention permissions, mock/live-AI state and a signed GO checklist.

## 3. Environment preflight

- Confirm the approved release commit and single Alembic head.
- Confirm API image contains psycopg and migration files.
- Confirm production `APP_ENV=production` rejects SQLite.
- Confirm production `DATABASE_URL` is injected by the approved secret system.
- Confirm application and migration roles are separate where supported.
- Confirm application role has only required DML/sequence permissions.
- Confirm TLS verification, connect timeout, statement timeout, lock timeout and pool limits.
- Confirm guardian consent enforcement is enabled.
- Confirm live-AI switch/model allowlist/quota ceilings are approved.
- Confirm admin access remains disabled unless approved MFA/IdP is enforced.
- Confirm target PostgreSQL is empty, dedicated and backed up before import.
- Confirm no test database, port or credential is reused.

## 4. Dry rehearsal

At least one fresh rehearsal must occur shortly before cutover:

1. Use synthetic data for routine automation.
2. For a protected production-like rehearsal, use an approved encrypted snapshot location with restricted access and cleanup ownership.
3. Upgrade the empty target from base to head with Alembic.
4. Run schema metadata comparison.
5. Run migration preflight and import.
6. Review machine and human reconciliation reports.
7. Verify explicit IDs, sequences, ownership, submissions, consent, sessions, audit rows, AI charges and reservations.
8. Run authentication, learning, marking, admin-disabled and quota concurrency smoke tests.
9. Rehearse `pg_dump` and restore into a different database.
10. Record duration and compare it with the maintenance window.

The shipped migration utility intentionally accepts only local disposable databases. Production use requires a separately reviewed execution wrapper/change that preserves every safety check and consumes an approved authorization manifest.

## 5. Source freeze

1. Announce maintenance mode.
2. Prevent new browser/API writes at the ingress and application layers.
3. Drain application workers.
4. Stop or suspend jobs that write to SQLite.
5. Identify in-flight AI reservations/provider attempts.
6. Allow known calls to complete or mark their outcome `uncertain` for reconciliation.
7. Verify no new database writes for the approved quiet period.
8. Stop the API before final snapshot acquisition if stability cannot otherwise be proven.

Do not checkpoint, vacuum or migrate the active SQLite source.

## 6. Consistent SQLite snapshot

1. Record database, WAL and SHM paths and hashes.
2. Use the accepted WAL-aware SQLite backup procedure, not a plain main-file copy.
3. Store the result in encrypted/restricted temporary storage.
4. Record timestamp, source hashes, backup hash and file size.
5. Run integrity and foreign-key checks on the snapshot, not the active source.
6. Record the snapshot Alembic revision and safe table counts.
7. Confirm the active database and WAL did not change during capture.
8. If stability cannot be established, keep maintenance mode and repeat after a complete writer stop.

No learner names, emails, answers, tokens or password hashes belong in the manifest.

## 7. Target preparation

1. Create an empty PostgreSQL database with approved encoding/timezone.
2. Apply least-privilege ownership and role grants.
3. Run Alembic base-to-approved-head using the migration role.
4. Verify one head and expected table/index/constraint inventory.
5. Run ORM metadata comparison.
6. Confirm all application tables except `alembic_version` are empty.
7. Capture a pre-import logical backup or creation record.

Never stamp an unverified schema.

## 8. Data migration

1. Copy the frozen SQLite snapshot to the restricted migration workspace.
2. If behind head, upgrade only the copy and record every revision.
3. Run preflight with explicit source, target and report paths.
4. Review sanitized preflight output.
5. Start import with a unique run ID.
6. Do not retry into the same partially populated target.
7. On failure, preserve logs, discard/recreate the isolated target and begin a new run after diagnosis.
8. Synchronize all integer sequences after explicit-ID import.

The migration must be one controlled transaction where supported. It must never silently skip a row.

## 9. Mandatory reconciliation

Compare source and target:

- all table counts and primary-key ranges;
- canonical table hashes;
- parent-to-learner ownership;
- learner-account links;
- assessment ownership and submitted answers;
- assignment/assessment links and lifecycle status;
- marking/review/release state;
- learning and Bible history;
- consent, verification and privacy state;
- parent/learner session revocation;
- security and assignment audit counts;
- AI provenance, token totals, Decimal cost totals and reservation states;
- Alembic revision and foreign-key integrity.

Verify a rolled-back test insert receives an ID above the imported maximum. Any unexplained mismatch is NO GO.

## 10. Application switch and smoke tests

Before enabling writes:

1. Inject the approved PostgreSQL URL into the API runtime.
2. Keep old SQLite files frozen and read-only.
3. Start one API instance and confirm database readiness without revealing credentials.
4. Verify Alembic head.
5. Smoke-test parent login, learner handoff/PIN, owned learner list, assignment list, saved learning, Bible history and released feedback.
6. Verify consent enforcement, session revocation and privacy restriction.
7. Verify production admin remains disabled without MFA.
8. Perform mock-AI quota reservation and rollback-safe marking tests.
9. Obtain explicit GO approval.
10. Enable PostgreSQL writes and resume traffic gradually.

Do not let SQLite accept writes after this point.

## 11. Monitoring after cutover

Monitor at minimum:

- API 5xx and database connection errors;
- pool wait/exhaustion;
- slow statements and lock waits;
- deadlocks and transaction retries;
- authentication/session failures;
- ownership/authorization denials;
- quota denials and `uncertain` reservations;
- duplicate request/unique-constraint events;
- row-count drift against the cutover manifest;
- backup completion and restore verification.

Set a scheduled review at the end of the observation window before closing the change.

## 12. Rollback boundary

### Before PostgreSQL accepts authoritative writes

1. Stop the PostgreSQL-configured API.
2. Verify frozen SQLite source integrity and its unchanged hashes.
3. Restore the previous approved application configuration.
4. Start against SQLite only.
5. Run smoke tests and obtain rollback approval.

### After PostgreSQL accepts authoritative writes

The original SQLite database is stale. Directly pointing the application back to it loses post-cutover parents, learners, submissions, consent changes, audit events and AI usage. This is not an automatic or lossless rollback.

Required response:

1. Freeze all new writes.
2. Capture and verify a PostgreSQL logical backup.
3. Preserve the original SQLite snapshot.
4. Identify the exact post-cutover transaction interval.
5. Prefer a forward fix when data integrity permits.
6. If reverse migration is necessary, design and rehearse it against disposable copies and reconcile every post-cutover record.
7. Obtain explicit database, application, security/privacy and business approval.
8. Resume one authoritative database only.

## 13. PostgreSQL backup

Use `pg_dump` custom format with a restricted file, no owner and no ACL metadata unless the approved restore design requires them. Record:

- source database identity without password;
- PostgreSQL version;
- start/end time and duration;
- backup SHA-256 and size;
- Alembic revision;
- safe table counts;
- storage location and access owner.

A successful command alone is insufficient.

## 14. PostgreSQL restoration

1. Create a different empty database.
2. Restore with `pg_restore --exit-on-error`.
3. Validate Alembic revision.
4. Validate counts, canonical hashes and foreign keys.
5. Validate ownership, consent, revocation, assessments, assignments and AI reservation invariants.
6. Verify sequences with rolled-back inserts.
7. Record duration and discrepancies.
8. Delete the disposable restored database and restricted backup only under the approved cleanup policy.

Logical backup does not provide PITR or replica failover; those require separate operational design.

## 15. Failure handling

- Schema mismatch: stop, recreate target and correct migration compatibility.
- Unsupported source revision: stop; never stamp or invent history.
- Import failure: transaction rollback, preserve evidence, recreate empty target.
- Reconciliation mismatch: NO GO; do not switch application configuration.
- Sequence failure: correct and re-verify before smoke tests.
- Authorization/consent regression: NO GO.
- Duplicate AI charge or allowance drift: NO GO.
- Backup restore mismatch: NO GO.
- Active source changed during snapshot: repeat under stricter freeze; never restore an older source automatically.

## 16. Sign-off checklist

- [ ] Maintenance window and freeze approved.
- [ ] Approved commit/image recorded.
- [ ] Source snapshot stable and verified.
- [ ] Target schema at approved head with zero metadata differences.
- [ ] Migration manifest complete.
- [ ] All table hashes and critical invariants match.
- [ ] Sequence checks pass.
- [ ] PostgreSQL backend/concurrency tests pass.
- [ ] Browser smoke tests pass.
- [ ] Backup restored and reconciled.
- [ ] Security/privacy approval recorded.
- [ ] Cutover GO explicitly recorded.
- [ ] One authoritative writable database confirmed.
- [ ] Observation window completed.

Without every required sign-off, keep the system frozen or return to the pre-write boundary; do not improvise a dual-write or data-destructive recovery.
