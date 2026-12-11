# Phase 3D-4 PostgreSQL Migration and Acceptance

Date: 11 December 2026

Decision: **GO for controlled commit; NOT AUTHORIZED for production cutover**

## 1. Git baseline

- Branch: `main`.
- Baseline commit: `5109aff4fdb95b8f1d2056c0f9436f918901352b` (`feat(ai): implement phase 3d-3 parent controls and metering`).
- Phase 3D-3 was committed before implementation began.
- The index was clean. Existing uncommitted Phase 4, Bible Learning, assessment UI, pilot and discovery work was preserved.
- No commit or push was performed by this milestone.

## 2. Existing database and Alembic assessment

The accepted graph is a single linear chain with head `20261204_09`:

`20261109_01 -> 20261109_02 -> 20261110_03 -> 20261110_04 -> 20261113_05 -> 20261120_06 -> 20261202_07 -> 20261203_08 -> 20261204_09`

There are no branch points or multiple heads. The historical initial migration creates model metadata when the database is empty, which is operationally unusual because its result depends on the checked-out model version. It was not rewritten because that revision has already been applied historically. Clean PostgreSQL creation, metadata comparison, downgrade and re-upgrade were therefore tested explicitly.

The preserved source snapshot used for rehearsal was at `20261120_06`; only a restricted copied source was upgraded to `20261204_09`.

## 3. PostgreSQL environment

- Image: `postgres:18.7-alpine`.
- Bind: `127.0.0.1:55432`; not publicly exposed.
- Credentials: ephemeral, generated outside Git.
- Data: dedicated Docker volume `digital-kids-phase3d4_phase3d4_postgres_data`.
- Health: `pg_isready`, bounded retries.
- Database names: mandatory `digital_kids_test_` prefix for migration and test tools.

PostgreSQL 18 is a supported release line; version selection was checked against the [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/). PostgreSQL 18 images require the volume at `/var/lib/postgresql`, not `/var/lib/postgresql/data`; the Compose definition includes that requirement.

## 4. Portability changes

- Added psycopg 3 as the supported PostgreSQL driver.
- Added bounded pool size, overflow, pool wait, connect, statement and lock timeouts.
- Production rejects missing/SQLite/unsupported database URLs instead of silently creating SQLite.
- Explicit SQLite remains supported for development and default automated tests.
- PostgreSQL URLs normalize to `postgresql+psycopg`.
- Existing guardian-consent, admin-MFA, live-AI and security gates are unchanged.
- PostgreSQL quota checks use ordered transaction-scoped advisory locks: global first, then household. The reservation transaction ends before provider work begins.
- SQLite retains its existing short `BEGIN IMMEDIATE` reservation serialization.

No application query required SQLite-only JSON, rowid or upsert behavior. Historical JSON content remains text and is transferred without reinterpretation. Numeric AI costs use `Decimal`/`NUMERIC`. Naive historical timestamps are treated as UTC, never as local Nairobi time.

## 5. Alembic schema validation

On a clean PostgreSQL 18.7 database:

- upgrade base-to-head: passed;
- expected tables: 23 including `alembic_version`;
- head: `20261204_09`;
- ORM metadata differences: 0;
- downgrade to `20261203_08`: passed;
- re-upgrade to `20261204_09`: passed.

No compatibility revision was necessary. Existing history was not rewritten.

## 6. Snapshot safety and historical source

The active SQLite database was not opened, checkpointed, migrated, copied, restored, vacuumed or used by tests. No active snapshot was attempted while writers could be running.

Rehearsal used the preserved snapshot:

- path: `data/backups/digital_kids_assistant-pre-migration-20261208.db`;
- SHA-256: `f6dc6db50f1c0f9206b405886841c99f371307042815361fa1c7a3ee222c82e3`;
- original revision: `20261120_06`.

The migration utility copies the supplied snapshot into a mode-`0600` file inside a mode-`0700` report directory before any upgrade. It rejects the known active path and never discovers a source implicitly. Personal names, answers and credentials are excluded from progress and reconciliation output.

For an actual cutover, writers must be frozen and the accepted WAL-aware backup procedure must prove the main database and WAL remained stable. If that cannot be proven, cutover is NO GO.

## 7. Migration utility

`scripts/postgres_migrate.py` provides preflight and migration modes. It requires:

- explicit SQLite snapshot;
- explicit local PostgreSQL target;
- empty target at accepted Alembic head;
- disposable target name prefix;
- new restricted report directory.

The utility upgrades only a copy, reflects the real schemas, derives the transfer set from metadata, loads bounded batches, preserves explicit IDs, handles the nullable `users.student_id` / `students.parent_id` cycle in two phases, synchronizes sequences, and rolls back the complete import transaction on failure. A populated target is rejected rather than merged.

Rehearsal run: `phase3d4-20261211T084401Z-701d20f1`.

## 8. Reconciliation evidence

The copied source and PostgreSQL target were compared using counts, primary-key ranges and canonical SHA-256 hashes for every table. Canonical values normalize UTC timestamps, Decimal values and bytes without exposing record content.

Results:

- application tables compared: 22;
- all table fingerprints matched: yes;
- foreign-key violations: 0;
- users: 34;
- students: 16;
- assessment attempts: 39;
- learning interactions: 23;
- assignments: 2;
- guardian consents: 0 (not fabricated);
- AI usage events/reservations: 0 (not fabricated).

Parent/learner IDs, learner ownership, assessments, assignments, submissions, learning history, sessions, audit rows and null security/governance history were preserved exactly. The source contained no Phase 3D consent or metering rows; the migration did not invent them.

## 9. Sequence synchronization

All single integer primary-key sequences are advanced with `setval` after explicit ID import. A rolled-back test insert generated user ID 35 after imported maximum 34. No test row remained.

## 10. Authentication, consent and authorization

The full PostgreSQL backend suite exercised parent/learner authentication, revocation, PIN handoff, consent, privacy, assignments, marking, admin controls and AI governance. Production administrative access remains rejected unless MFA enforcement is explicitly enabled. No guardian verification or consent status was elevated by migration.

## 11. Quota and concurrency

PostgreSQL test results include simultaneous learners near a shared household allowance. The transaction-scoped advisory lock serialized global and household checks so only the permitted reservation succeeded. Unique request constraints retained idempotency. Provider calls occur after reservation commit, so database locks are not held across OpenAI work.

Interruption handling remains explicit: pre-provider failure releases exposure; unknown provider outcome becomes `uncertain`, releases request units and retains reserved cost for reconciliation. Consent and session authorization are checked before a new protected operation begins. Withdrawal/revocation prevents subsequent operations; an already dispatched provider request cannot be recalled and must be reconciled.

## 12. Regression results

| Check | Result |
|---|---|
| Clean PostgreSQL base-to-head | Passed |
| PostgreSQL downgrade/re-upgrade | Passed |
| ORM schema comparison | 0 differences |
| Full backend on SQLite | 122 passed |
| Full backend on PostgreSQL | 122 passed |
| React unit tests | 77 passed across 24 files |
| TypeScript | Passed |
| Vite build | Passed; 222 modules |
| PostgreSQL Playwright | 169 passed, 3 established skips; clean isolated rerun passed |
| Docker API/web builds | Passed |
| Ruff correctness/import profile | Passed |
| pip-audit | No known vulnerabilities in both requirement files |
| npm audit | 0 vulnerabilities |
| Whitespace check | Passed |

The final Playwright run used a newly created `digital_kids_test_playwright_final` PostgreSQL database, API port 8010 and frontend port 5174. All 169 runnable tests passed; the three pre-existing skips were unchanged. The test-only admin seeder was made idempotent so isolated PostgreSQL reruns remain safe; it still refuses to promote a non-admin account.

## 13. Performance baseline

Read-only `EXPLAIN ANALYZE` on the migrated disposable data showed:

- parent email lookup: `ix_users_email`, 0.055 ms;
- learner list: `ix_students_parent_id`, 0.066 ms;
- assessment history: composite assessment index, 0.060 ms;
- learning history: `ix_learning_interactions_student_id`, 0.029 ms.

This is a correctness baseline on a small dataset, not a capacity/load claim. Production sizing and realistic-volume testing remain deployment work.

## 14. Backup and restore

`scripts/postgres_backup_restore.py` performs logical `pg_dump`/`pg_restore` rehearsal and validates the restored revision, counts, full table fingerprints and foreign keys.

- custom-format backup SHA-256: `f89aff354c069fe04f6d0d7080172c6b1e1c10c1609a9d514327d6fa8cf14cdd`;
- size: 153,151 bytes;
- backup: 0.134 seconds;
- restore: 0.220 seconds;
- source/restored revision: `20261204_09`;
- full reconciliation: passed.

This verifies logical recovery only. It is not PITR, streaming replication, cross-region disaster recovery or a production retention policy.

## 15. Cutover and rollback

The detailed procedure is in `06-postgresql-cutover-and-recovery-runbook.md`. There must be one authoritative writable database. No dual-write implementation exists or is recommended.

Before PostgreSQL accepts authoritative writes, rollback may point the application back to the frozen SQLite source after verification. After PostgreSQL accepts writes, the old SQLite source is stale. Returning to it would lose new records and is not automatic or lossless. The preferred response is freeze, PostgreSQL backup, discrepancy assessment and forward-fix unless an explicitly approved reverse migration preserves all post-cutover transactions.

## 16. Active SQLite preservation

Initial and final SHA-256 values were unchanged:

- database: `0e5122090cee2375987cd9ae51aef2e7a88d240b475987edc744128aa61111bd`;
- WAL: `49df94e49bc1f9e92715aa9530ac78e622f1fd9ff5e0612b8f8805f98b2ec1ca`;
- SHM: `1c4c8bb90934c37375f73da83e2f7067e14d1d0e347bc71a6120d4193a1600af`.

All tests used temporary SQLite or `digital_kids_test_` PostgreSQL databases. Playwright used API 8010 and frontend 5174 with `reuseExistingServer: false`.

## 17. Known limitations and deployment blockers

- A final current-data snapshot requires an approved maintenance window and writer freeze.
- Production database host, TLS policy, least-privilege roles, rotation and managed secret integration are not provisioned.
- Production admin access must remain disabled until approved MFA/IdP exists.
- Realistic-volume load and pool saturation tests remain outstanding.
- PostgreSQL monitoring, PITR, retention and restore ownership remain deployment work.
- The rehearsal migration utility deliberately accepts only local disposable targets. Production execution requires a separately reviewed authorization change/process, not a command-line force flag.
- The historical initial Alembic revision's model-dependent `create_all` behavior is documented technical debt.

None of these blocks a controlled engineering commit. They do block production cutover authorization.

## 18. Controlled staging scope

Full-file Phase 3D-4 paths:

- `backend/app/config.py`
- `backend/app/database.py`
- `backend/app/services/ai_governance.py`
- `compose.postgres.yaml`
- `frontend/playwright.config.ts`
- `requirements.txt`
- `scripts/postgres_backup_restore.py`
- `scripts/postgres_migrate.py`
- `scripts/postgres_schema_check.py`
- `scripts/seed_test_admin.py`
- `tests/conftest.py`
- `tests/test_database_portability.py`
- `docs/mvp1-integration/phase3d/05-phase3d4-postgresql-migration-and-acceptance.md`
- `docs/mvp1-integration/phase3d/06-postgresql-cutover-and-recovery-runbook.md`

Mixed file requiring selective hunk staging:

- `.env.example`: only the database portability comment, pool/timeout variables and commented PostgreSQL example.

Do not stage active databases, WAL/SHM, Docker volumes, `/private/tmp` reports, `frontend/dist`, Playwright output, unrelated Phase 4/Bible/assessment changes or discovery/pilot documents.

## 19. Final recommendation

**GO for controlled commit.** PostgreSQL schema creation, SQLite history transfer, sequence synchronization, application regression, quota concurrency, backup/restore and reconciliation are implemented and verified without unexplained data differences.

**NO GO for production cutover today.** A cutover requires a fresh frozen-source rehearsal, managed production configuration, explicit operational approval and the sign-offs defined in the runbook.
