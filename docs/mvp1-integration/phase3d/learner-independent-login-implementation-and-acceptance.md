# Independent Learner Login — Implementation and Acceptance

Date: 12 December 2026
Baseline branch: `main`
Baseline commit: `d3e43e0b12b165f28f53d94db9f35bc9be0985a2`

## 1. Existing authentication architecture

The accepted learner authentication path used a parent-authenticated, single-use learner handoff followed by PIN verification. PINs were already hashed, failed attempts and cooldowns were stored on the learner user, and successful redemption created a revocable learner session and a learner-audience JWT. Parent, learner and administrator dependencies enforce role and token-type separation.

The previous backend did not support direct learner PIN authentication: `/auth/learner/redeem` required a parent-issued handoff challenge. That assisted path remains intact and was not weakened to add the independent path.

## 2. Independent learner-login design

The implementation adds a separate public route, `/learner/sign-in`, and `POST /auth/learner/login`. The request contains an opaque learner login ID and the existing six-digit PIN. No parent JWT is required.

The endpoint performs rate-limit checks before PIN verification, uses constant-work dummy PIN verification for an unknown identifier, checks learner and parent eligibility, enforces required guardian authorization, and delegates successful token/session creation to the existing learner session implementation. Direct and assisted login therefore produce the same scoped session type.

## 3. Identifier generation and migration

Alembic revision `20261212_10` adds nullable `learner_login_id` and `independent_login_enabled` columns to `users` and a unique index on `learner_login_id`.

Login IDs use `secrets.token_urlsafe(18)` with an `lk_` prefix. They are cryptographically generated, non-sequential, unrelated to learner names or dates of birth, and backed by a database uniqueness constraint. Migration backfill provisions an ID for every existing learner and enables independent login only when the learner already has configured, enabled PIN access. New IDs remain stable until an owning parent deliberately rotates them.

The migration was tested from base to head on disposable SQLite and PostgreSQL databases only. It was not applied to the active development SQLite database.

## 4. Backend endpoints

- `POST /auth/learner/login`: public independent login with learner-safe token response.
- `GET /students/{student_id}/learner-access`: owning-parent view of login ID and access policy.
- `POST /students/{student_id}/learner-login-id/rotate`: parent-password reauthentication, ID rotation and learner-session revocation.
- `POST /students/{student_id}/learner-independent-access`: parent-password reauthentication and policy enable/disable; disabling revokes sessions.
- `POST /students/{student_id}/learner-sessions/revoke`: parent-password reauthentication and explicit session revocation.
- Existing PIN configuration now provisions an ID, enables independent login and revokes prior sessions. PIN disablement also disables independent login.

All parent management routes retain ownership concealment and parent-only authorization. Login ID rotation does not change the student record, assessment history, assignments or learning progress.

## 5. React login screens

The public authentication landing experience now presents Get Started, Parent Login and Learner Login choices. The new learner page provides accessible login-ID and PIN fields, loading state, generic invalid-credential feedback, restricted-account and rate-limit handling, a Parent Login link, and responsive styling.

The PIN is held only in component state and is cleared after failed submission. Tokens remain in the existing in-memory authentication context and are not written to local storage. Unauthenticated learner routes redirect to `/learner/sign-in`, while the requested learner route is restored after successful authentication. Learner logout returns to the learner sign-in page.

## 6. Parent management changes

The existing Manage PIN dialog now loads the owning learner's access status and lets the parent view/copy the login ID, rotate it, enable or disable independent login, revoke all learner sessions, and set/reset the learner PIN. Every mutation requires the parent password. The current PIN is never returned or displayed.

Resetting the PIN, rotating the ID, disabling independent login, disabling learner access, or explicitly revoking sessions invalidates affected server-side learner sessions.

## 7. Brute-force and enumeration protections

The public endpoint has independent per-source and per-login-ID database-backed rate-limit buckets. PostgreSQL transaction-scoped advisory locks serialize bucket mutation across API workers. Account PIN failures also use the existing learner cooldown state.

Unknown IDs receive dummy hash verification and the same HTTP 401 body as a wrong PIN. Restricted learner, parent or consent states use one generic HTTP 403 response. Login IDs, PINs and JWTs are excluded from audit metadata. Security events record success, failure, cooldown and restriction outcomes without authentication secrets.

Source derivation intentionally trusts forwarded client information only when the request comes through configured trusted proxies. Pilot deployment must also apply edge/WAF throttling and must configure the proxy trust boundary correctly.

## 8. Guardian consent integration

Direct login invokes the existing student-consent control for the platform's academic processing purposes. Missing or revoked required authorization blocks direct login with the same learner-safe restriction response used for other ineligible states. Automated tests explicitly cover consent enforcement without exposing whether the supplied learner ID exists.

## 9. Session security

Independent login reuses `create_learner_access_token`; it does not introduce a second token implementation. Learner audience/type, expiry, credential version, revocable session record and student scope are preserved. Tests confirm a learner token cannot call parent or admin endpoints, cannot access a sibling learner, and fails after expiry, logout, reset, ID rotation, policy disablement or parent revocation.

The existing parent-assisted handoff remains single-use and continues to work even when independent login is disabled.

## 10. Regression test results

| Verification | Result |
| --- | --- |
| Focused learner backend tests | 8 passed |
| Full backend, disposable SQLite | 125 passed |
| Full backend, disposable PostgreSQL 18 | 125 passed |
| Alembic SQLite base-to-head | Passed; head `20261212_10` |
| Alembic PostgreSQL base-to-head | Passed transactionally; head `20261212_10` |
| React unit tests | 25 files, 80 tests passed |
| TypeScript | Passed |
| Vite production build | Passed; 223 modules transformed |
| Focused independent-login Playwright | 2 passed: desktop Chromium and Pixel 5/mobile Chrome |
| Full isolated Playwright | 170 passed, 3 existing skips, 1 unrelated Bible 768 px check transiently failed; exact isolated rerun passed |

Backend coverage includes successful direct and assisted login, hashed PIN storage, generic unknown-ID/wrong-PIN behavior, account and source limiting paths, PIN cooldown, ID uniqueness/opacity, suspension, guardian authorization, ownership, role separation, audit secrecy, expiry and all revocation paths. The full backend, React and Playwright suites preserve learning, Bible and assessment workflows.

The three Playwright skips are pre-existing conditional skips for UI actions not rendered in the corresponding seeded state; they are not independent-login failures.

## 11. Desktop and mobile UAT

The isolated Playwright configuration used frontend port 5174, backend port 8010, `reuseExistingServer: false`, synthetic accounts, a disposable SQLite database, mock AI and fake email. No active application server or active database was used.

Both desktop Chromium and Pixel 5/mobile Chrome completed the parent setup, login-ID retrieval, parent logout, public learner login, academic Practice access, Bible Learning access, PIN reset, old-session rejection, old-PIN rejection, new-PIN login, protected-route restoration and safe logout flow. Existing suites cover assessment completion and the parent-assisted handoff journey.

## 12. Active database preservation

Before and after automated testing, the active SQLite records remained:

- users: 34
- students: 16
- assessment attempts: 44
- learning interactions: 28

The active file hashes were unchanged before and after the work:

- `digital_kids_assistant.db`: `0e5122090cee2375987cd9ae51aef2e7a88d240b475987edc744128aa61111bd`
- `digital_kids_assistant.db-wal`: `49df94e49bc1f9e92715aa9530ac78e622f1fd9ff5e0612b8f8805f98b2ec1ca`
- `digital_kids_assistant.db-shm`: `1c4c8bb90934c37375f73da83e2f7067e14d1d0e347bc71a6120d4193a1600af`

The archived pre-migration database and its WAL/SHM files were not modified. PostgreSQL verification used a dedicated container, database and volume, all of which were removed after the successful run.

## 13. Remaining security limitations

- A six-digit learner PIN is deliberately child-friendly but low entropy. The opaque identifier, account cooldown and source/account throttles reduce risk; they do not make the PIN equivalent to adult authentication.
- Production should add network-edge/WAF throttling, alerts for repeated learner-login audit events and incident-response thresholds.
- Trusted-proxy configuration must be explicit so attackers cannot spoof forwarded client addresses and legitimate traffic is not collapsed into one source.
- PostgreSQL provides the multi-worker advisory-lock behavior. SQLite remains suitable for isolated development/testing, not a multi-process production rate-limit store.
- Credential recovery remains parent-controlled; there is intentionally no public learner recovery or learner directory.

## Acceptance recommendation

**GO for a controlled, selectively staged commit.** Functional, security, migration and isolation acceptance criteria pass. The single full-suite Playwright failure was an unrelated responsive Bible seed/render check and passed on exact isolated rerun.

The repository contains unrelated Phase 4, Bible, assessment, discovery, screenshot and documentation work that must remain excluded. `frontend/src/App.tsx`, `frontend/src/api/client.ts` and `frontend/src/api/types.ts` were already mixed before this implementation and require reviewed hunk staging. No commit or push was performed.
