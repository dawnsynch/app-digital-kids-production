# Phase 3D-1 Security and Child Privacy Implementation

Date: 2 December 2026

Baseline branch: `main`

Baseline commit: `42b31e7a338d010136840f8207849d3ee8917535`

## 1. Scope and baseline

This milestone hardens the existing FastAPI/React platform; it does not replace its authentication or learning architecture. The starting worktree contained unrelated, uncommitted Phase 4, Bible Learning, assessment, documentation, and UI work. Those changes were preserved. Phase 3D files that overlap already-dirty files must be staged by hunk during a later controlled commit.

The repository Alembic head before this work was `20261120_06`. The active SQLite database was inspected read-only and was not migrated, restored, or used by tests.

## 2. Security gap and requirement-to-control matrix

| Requirement / threat | Baseline | Phase 3D-1 control | State |
|---|---|---|---|
| Parent token replay after logout | JWT expiry only | Server-tracked session ID, revocation, expiry and credential version checked on every request | Implemented |
| Parent/learner token confusion | Partial role checks | Issuer, audience, token type and role separation | Implemented |
| Password recovery abuse/enumeration | No complete workflow | Hashed one-time token, generic response, short expiry, rate limit, session invalidation | Implemented; production delivery blocked |
| Account enumeration at registration | Conflict exposed account existence | Generic accepted response for existing address | Implemented |
| Learner PIN guessing | Existing attempt controls | Existing limits retained; new auth endpoints share persistent limiter | Implemented |
| Cross-parent/sibling access | Existing ownership helpers | Existing query ownership retained and privacy export is household-scoped | Implemented and regression tested |
| Consent bypass | No durable consent lifecycle | Versioned, server-side consent records and route enforcement | Implemented |
| False guardianship assurance | Parent account implied authority | Explicit self-attestation/basic-account-control status; never labelled independent | Implemented with pilot dependency |
| AI use without authorization | No central live-mode consent policy | Live AI off by default, model allowlist, consent checks before child-context AI routes | Implemented |
| Excess child data sent to AI | Prompts varied | Prompt review, minimized inputs, no names/emails/IDs, `store=False` | Implemented |
| Sensitive audit/log content | No dedicated security log | Allowlisted structured security metadata only | Implemented |
| Unsafe deletion | No request lifecycle | Immediate processing restriction and session revocation; deletion remains pending review | Implemented safe restriction, physical deletion deferred |
| Unbounded retention | No approved schedule | Inventory and configurable/approval-based retention matrix | Documented; approval outstanding |
| Migration damage | Active-data incident history | Additive migration, disposable upgrade/downgrade/re-upgrade, active DB hashes | Implemented |
| Cluster-wide abuse protection | SQLite/development constraint | Database-backed limiter for processes sharing one database | Development-safe; production storage dependency |

## 3. Threat model

| Asset / boundary | Credible abuse | Control | Residual risk |
|---|---|---|---|
| Parent credentials and sessions | Credential stuffing, stolen bearer token, replay | PBKDF2 password hashes, persistent rate limits, tracked sessions, revoke current/selected/all, credential version | Bearer tokens remain exposed to a compromised browser process; stronger password/KDF strategy can be adopted later |
| Password recovery | Account discovery, reset-token theft, reset-link poisoning | Generic response, random token, SHA-256 digest only, 20-minute default, single use, allowlisted frontend URL, HTTPS required in production | Approved production email provider and channel-control evidence are absent |
| Learner PIN/session | Guessing, sibling impersonation, stale session | Existing PIN attempts/cooldown, learner-only audience, tracked session, parent-sensitive-event revocation | Six-digit PIN requires continued monitoring |
| Household data | IDOR/cursor leakage, parent/learner role confusion | Parent/student ownership predicates, role-specific token audiences, export scoped by both parent and learner | Full penetration test is outside scope |
| Consent | Browser bypass, forged historical acceptance | Server-controlled notice versions, append-only action records, server checks, no backfill | Current verification is self-attestation, not independent proof |
| AI provider boundary | Excess identifiers, prompt injection, provider retention | Minimized prompt fields, trusted/untrusted separation, validators, model allowlist, live-mode switch, `store=False` | `store=False` is not Zero Data Retention; governance and international-transfer approval remain open |
| Privacy lifecycle | Deletion breaks relations or silently leaves active processing | Restricted/pending state, learner-session revocation, transparent reason | Physical erasure, backup replay and legally retained-record workflow need an approved production process |
| Operations/database | Test contaminates active data, unsafe rollback | Dedicated ports/temp SQLite, mock AI/fake mail, disposable migration tests, pre/post hashes | Production PostgreSQL, backup and deployment controls remain outside this phase |

## 4. Authentication architecture

The platform continues to use bearer JWTs held in React memory, not `localStorage`. Parent/admin access tokens carry `iss`, `aud=digital-kids-api`, `token_type=account_access`, `sid`/`jti`, expiry, role and credential version. Learner tokens carry `aud=digital-kids-learner`, `token_type=learner_access`, learner/student linkage and learner credential version. Protected dependencies validate the cryptographic signature (HS256 allowlist), issuer, audience/type pairing, expiry, user state, server session, revocation and credential version.

This deliberately avoids a broad cookie migration. The trade-off is that bearer-token confidentiality still depends on the browser execution environment; using memory avoids persistent browser storage and cookie CSRF concerns.

## 5. Parent session lifecycle

Login creates `parent_sessions` with a random 256-bit session reference; raw tokens are never stored. Parents can list privacy-conscious session metadata, revoke another session, revoke the current session, or revoke all sessions. Logout is server-side. Password change/reset increments credential version, revokes parent sessions, learner sessions and unused learner handoffs. Expired/revoked/mismatched sessions receive HTTP 401.

## 6. Password recovery

`POST /auth/forgot-password` always returns the same public result. A cryptographically random token is generated only for an eligible account; only its SHA-256 digest is persisted. `POST /auth/reset-password` verifies digest, expiry and single-use state, changes the password, consumes the token, increments credential version and revokes sessions.

The reset URL is formed from `FRONTEND_BASE_URL`, never the request Host header. Production requires HTTPS. The delivery adapter supports deterministic fake delivery in tests and disabled delivery elsewhere. No production provider has been approved, so production recovery must remain disabled.

## 7. Rate limiting and storage guarantees

Authentication limits are keyed by endpoint scope plus an HMAC of normalized identity and direct network peer. Buckets, attempts, windows and temporary block time are stored in the database, allowing backend processes sharing that database to enforce the same state. Responses use HTTP 429 and `Retry-After` without revealing account existence.

The application intentionally ignores arbitrary forwarded headers. A trusted reverse-proxy boundary must supply a verified source before forwarded-address support is added. SQLite is adequate for local/testing serialization but is not the final multi-replica production store; PostgreSQL or a dedicated distributed limiter is an external-pilot dependency.

## 8. Guardian verification assurance model

The in-product process authenticates the parent, re-verifies the account password, and captures an explicit guardian-authority declaration. It records:

- method: `account_password_reverification_and_guardian_declaration`;
- status: `self_attested`;
- assurance: `basic_account_control`;
- independent verification: false.

This confirms control of the authenticated account, not legal identity, control of an independently delivered communication channel, or guardianship. No identity documents are collected. Pilot governance must approve an appropriate email/channel verification and any stronger review/provider process before describing guardianship as verified.

## 9. Consent model and enforcement

Consent records are append-only actions tied to parent, learner, verification, purpose, privacy-notice version and consent-statement version. Purposes are `learner_profile`, `academic_learning`, `learning_history`, `external_ai`, and optional `bible_learning`. Active consent is the latest unwithdrawn grant matching current server versions. No historical records were fabricated or backfilled.

Production/default enforcement blocks ordinary learner activity unless all academic purposes are active; live provider calls additionally require `external_ai`; Bible generation requires `bible_learning`. Parent assignment publishing, AI marking, revision generation and learner-specific hobby generation also check authorization. Legacy learner coding/spiritual generation checks the linked learner and consent. Withdrawal revokes that learner's sessions. Pending deletion blocks processing. A test-only bypass requires `APP_ENV=test`; production configuration rejects disabled enforcement.

## 10. Child-data inventory

| Data | Purpose / owner | Location / recipients | Retention and deletion behavior | Control |
|---|---|---|---|---|
| Parent email/name/password hash | Account access; parent | `users`; no AI recipient | Active account; final deletion period requires approval | Password hash, ownership, session revocation |
| Learner display name, grade, age group | Profile and age-appropriate content; parent/learner | `students`; name excluded from AI prompts | Restricted immediately on deletion request; physical deletion reviewed | Parent ownership, learner linkage, consent |
| PIN hash, learner sessions/handoffs | Learner authentication | `users`, `learner_sessions`, `learner_handoffs` | PIN remains until changed/disabled; sessions expire/revoke | Salted PBKDF2, attempts, single-use grants |
| Questions, answers, answer keys, marks, feedback | Practice/assignment and review | assessment/assignment tables; necessary question/answer content may reach OpenAI | Account-active pending approved schedule; export included | ownership, server-only keys, release state, quotas |
| Learning/Bible lessons and history | Resume/progress | `learning_interactions`; minimized lesson inputs may reach OpenAI | Account-active pending approved schedule | consent by purpose, household scope |
| Private reflections | Personal learning record | application database; not deliberately sent externally | Pending policy; export/deletion mapping must be verified before physical erase | authenticated ownership; no security-log content |
| Consent/verification/privacy requests | Accountability | Phase 3D tables | Retained for accountability under an approved schedule | append-only actions, scoped APIs |
| Security events | Incident/accountability | `security_audit_events` | Approved security retention required | allowlisted metadata, no secrets/content |
| AI usage/provenance | Quality, quotas, cost | application metadata; provider processes request | Application period pending approval; provider terms separate | minimized identifiers, model allowlist, mock tests |
| Logs | Operations | runtime/container logging | Operator-defined bounded period required | errors avoid secrets/private content |
| SQLite/backups | Development continuity | local protected files | Existing archive preserved; production bounded policy absent | access control and restore reconciliation required |

## 11. Retention schedule and assumptions

| Class | Technical value | Approved business/legal retention |
|---|---|---|
| Parent access token/session | 60-minute token default; revoke anytime | Technical expiry approved for this implementation |
| Learner session | 30-minute default | Technical expiry approved for this implementation |
| Learner handoff | 180 seconds, single use | Technical expiry approved for this implementation |
| Password reset token | 20 minutes, single use | Technical expiry approved for this implementation |
| Authentication limiter | 5-minute default window | Cleanup policy still required |
| Parent/learner profiles | Active/restricted/pending deletion states | Legal/business approval required |
| Learning, assessments, assignments, AI/Bible history | Active while service is provided | Legal/business approval required |
| Consent, verification, privacy and security audit | Accountability record | Legal/security approval required |
| Runtime logs | Minimize and bound operationally | Operations/security approval required |
| Backups | Not implemented by this phase | Bounded schedule and restore suppression required |

No statutory duration is asserted. Data states are active, expired, restricted/pending deletion, legally retained where approved, and backup-only. No destructive cleanup job was introduced without an approved schedule.

## 12. Privacy export and deletion

Authenticated parents must re-enter their password and pass an ownership check. Exports are generated only for a request owned by the parent and contain the owned learner profile, assessments (including that learner's submitted answers/results), assignments and learning history; password hashes, tokens, answer keys, other households and security internals are excluded.

A deletion request changes the request to `restricted`, records why full deletion is pending, revokes learner sessions and prevents learning/AI processing. This is not represented as completed deletion. Physical deletion is deferred until relational dependencies, legal retention, audit pseudonymization and backup replay/suppression have an approved operational design.

## 13. OpenAI data minimization and prompt safety

Provider requests use grade, curriculum subject/topic/strand, difficulty, learning objectives and necessary question/answer content. They do not intentionally include parent name/email, learner name/ID, address, contact data, JWT, device ID or full performance history. Model identifiers are allowlisted; live processing is disabled by default and in tests; deterministic validators, output-size limits, retries, timeouts and quotas remain in place. Responses API requests explicitly set `store=False`.

Untrusted topics and answers are placed as data separate from trusted application instructions. Existing schema/curriculum validation rejects malformed output. Provider errors are mapped to controlled messages rather than returning raw prompt/provider content.

## 14. Provider retention, transfer and governance findings

OpenAI's current API data-controls guide must be treated as the source of truth: `store=False` prevents application-request state from being stored for later API retrieval, but does not by itself prove Zero Data Retention. Abuse/safety processing and retention may still apply. Zero Data Retention is an account-level approved capability with endpoint/feature eligibility constraints; this repository contains no evidence that it is enabled. See [OpenAI: Your data](https://platform.openai.com/docs/guides/your-data) and the current [OpenAI sub-processor list](https://platform.openai.com/subprocessors/).

External processing and international transfer may occur depending on contracted region, endpoint and subprocessors. Before a pilot, the operator must verify the account's actual controls, DPA, region, subprocessor list, cross-border safeguards, Kenya-law assessment and ODPC/legal approval. This report does not declare legal compliance or ZDR.

## 15. Database migration

Additive Alembic revision `20261202_07` follows `20261120_06` and introduces credential version plus parent sessions, password-reset tokens, guardian verification/consent, privacy requests, security events and persistent rate-limit buckets. It defines explicit foreign keys and lookup indexes, performs no consent backfill and deletes no learner/history data. Upgrade, downgrade to `20261120_06`, and re-upgrade were verified on a disposable SQLite database; final disposable head was `20261202_07`.

## 16. React screens

- `/parent/security`: active sessions, selected/current/all-device revocation and password change.
- `/parent/forgot-password` and `/parent/reset-password`: generic recovery, invalid/expired token states and login navigation.
- `/parent/privacy`: server notice, versioned purpose selection, unselected checkboxes, guardian declaration, re-verification, status, withdrawal, export, deletion and request status.

Authentication remains memory-only. Logout begins server revocation and immediately clears local state even if the network call fails. Desktop and mobile Playwright scenarios cover security/privacy interaction; regular Playwright was used because no Browser plugin was available in this environment.

## 17. Security audit events

Structured events cover login success/failure, logout, session revocation, recovery request/completion, learner-session revocation, consent grant/withdrawal, processing blocks and privacy requests. Metadata keys are allowlisted and exclude passwords, PINs, JWTs, reset tokens, learner content and provider prompts. Parents can inspect up to their latest 100 events at `/parent/security/audit-events`; no separate admin module was added.

## 18. Verification results

| Check | Result |
|---|---|
| Focused authentication regression | 19 passed |
| New backend security/privacy suite | 7 passed |
| Full backend Pytest | 106 passed; 3 existing deprecation warnings plus 1 sandbox-only pytest cache warning |
| React unit tests | 69 passed across 21 files |
| TypeScript | Passed |
| Vite production build | Passed, 217 modules |
| Docker API/web builds | Passed; web install reported 0 vulnerabilities |
| Migration upgrade/downgrade/re-upgrade | Passed on disposable SQLite |
| Focused Phase 3D Playwright | 6 passed (desktop/mobile) |
| Full Playwright after dependency update and final fixes | 161 passed, 3 skipped on ports 5174/8010 with a temporary SQLite database |
| npm audit | 0 vulnerabilities |
| Ruff affected-code correctness profile | Passed with project-wide FastAPI/style exceptions documented |
| Python dependency vulnerability audit | Blocked: `pip-audit` is not installed in the environment |
| Diff whitespace check | Passed |

The OWASP ASVS-style review covered authentication/session, access control, validation, logging, data protection and safe configuration for affected routes. It was not a penetration test.

## 19. Active database preservation

Before and after automated testing, the active database remained:

- users: 34;
- students: 16;
- assessment attempts: 38;
- learning interactions: 22;
- Alembic revision: `20261120_06`;
- SQLite integrity: `ok`;
- foreign-key violations: 0.

The database SHA-256 remained `9cee83867414f04858fa89166671a2af8663f4050eba792b4bcff63348848dbb`; WAL remained `89919f3ce31693508b99f7e8023560ea5853f174debeb148bf2491f8e25fae83`; SHM remained `025e5cee7747b2729331ae0de414d023a36e507c4f7c9669bcfdd071e0dd9f04`.

Historical Phase 3B reports refer to a contaminated-database archive at `/private/tmp/dk-discovery-snapshot.UbQKDP/active.db` (documented main-file SHA-256 `4ebcc698dfedc4a2f7bd07d8c91d9b7877e9bd774bd5ab7530e89bbfd8ab30e3`). That temporary path no longer exists and no replacement `active.db` was found under `/private/tmp`; Phase 3D did not delete or recreate it. The archive must therefore be treated as unavailable until an operator locates an enduring copy. The recovered active database remains preserved as evidenced above.

## 20. Outstanding operational and compliance dependencies

1. Approved production recovery email/channel provider and verified-channel evidence.
2. Guardian verification assurance and exception/review policy appropriate to the pilot.
3. Kenya Data Protection Act/ODPC counsel review, DPIA/lawful-basis decision, notice and consent wording approval.
4. Approved retention schedule, deletion/pseudonymization procedure and data-subject-response SLA.
5. PostgreSQL/deployment, TLS, secret management, trusted-proxy configuration and distributed rate limiting.
6. Encrypted, access-controlled, bounded backups plus restore suppression/replay procedure.
7. OpenAI account-control evidence, DPA, ZDR/data-residency decision, subprocessor and international-transfer approval.
8. Python dependency vulnerability scanning and continuous SCA/secret scanning in CI.
9. Locate or re-establish an approved enduring copy of the historical contaminated-database archive; the documented `/private/tmp` path has expired.

## 21. Controlled commit scope

The controlled Phase 3D-1 commit scope is:

```text
.env.example
backend/app/config.py
backend/app/main.py
backend/app/models.py
backend/app/schemas.py
backend/app/security.py
backend/app/routes/auth.py
backend/app/routes/learner_auth.py
backend/app/routes/privacy.py
backend/app/routes/learning.py
backend/app/routes/hobbies.py
backend/app/routes/revision.py
backend/app/routes/assignments.py
backend/app/routes/assessment_workflow.py
backend/app/routes/bible_learning.py
backend/app/services/openai_service.py
backend/app/services/security_controls.py
backend/app/services/security_email.py
migrations/versions/20261202_07_phase3d1_security_privacy.py
tests/conftest.py
tests/test_auth_and_health.py
tests/test_security_privacy.py
frontend/package.json
frontend/package-lock.json
frontend/playwright.config.ts
frontend/src/App.tsx
frontend/src/api/client.ts
frontend/src/api/types.ts
frontend/src/auth/AuthContext.tsx
frontend/src/pages/ParentDashboardPage.tsx
frontend/src/pages/ParentSignInPage.tsx
frontend/src/pages/ParentSecurityPage.tsx
frontend/src/pages/ParentPrivacyPage.tsx
frontend/src/pages/ForgotPasswordPage.tsx
frontend/src/pages/ResetPasswordPage.tsx
frontend/src/styles/index.css
frontend/src/styles/security-privacy.css
frontend/tests/security-privacy.spec.ts
docs/mvp1-integration/phase3d/
```

Shared tracked paths were staged by hunk against the baseline. Unrelated Phase 4/Bible UI and API changes, assessment pagination and marking-reliability changes, discovery documents, runtime databases, WAL/SHM files, `.env`, screenshots and test artifacts are explicitly excluded.

## 22. Acceptance decision

**Application implementation: CONDITIONAL GO.** The in-scope implementation has server-side revocable sessions, secure one-time recovery, persistent abuse controls, honest guardian assurance, versioned consent and server enforcement, household-scoped export, safe deletion restriction, minimized AI requests, audit events, additive migration and isolated regression evidence. No known critical consent-bypass, revocation, cross-household, token-leakage, insecure-recovery or destructive-data defect remains in the reviewed scope.

**External pilot authorization: NO GO.** Tests do not replace production recovery delivery, stronger/approved guardian verification, legal and DPIA approval, PostgreSQL/deployment controls, backups/restore reconciliation, provider governance, continuous vulnerability scanning and a final clean acceptance run. Those dependencies must be evidenced before real child data is processed.
