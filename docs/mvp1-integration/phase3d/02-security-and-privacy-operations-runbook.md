# Security and Privacy Operations Runbook

Date: 2 December 2026

This runbook applies to Phase 3D-1. It does not authorize production or an external pilot.

## Session revocation

1. Confirm the requesting parent through the normal authenticated channel; never request a bearer token by email or chat.
2. For one session, use Parent Security Settings or `DELETE /auth/sessions/{session_id}/revoke`.
3. For suspected compromise, use `POST /auth/sessions/actions/revoke-all`; password change/reset also increments credential version and revokes parent sessions, learner sessions and unused handoffs.
4. Confirm the old token receives HTTP 401 and review `/parent/security/audit-events`.
5. Do not delete session/audit rows manually during an incident.

## Authentication abuse response

1. Preserve time, endpoint, outcome, normalized security-event metadata and infrastructure source logs; do not copy passwords, PINs, tokens or request bodies.
2. Check rate-limit events and `Retry-After` behavior. Do not remove a limit merely to restore access.
3. If shared-network false positives occur, confirm reverse-proxy topology. The app ignores untrusted forwarded headers by design.
4. For distributed deployment, treat SQLite-backed limits as insufficient and use the approved PostgreSQL/dedicated limiter design.
5. Escalate repeated multi-account attempts, bypass evidence or unexplained successful logins as a security incident.

## Compromised credentials

1. Revoke all parent and associated learner sessions.
2. Require password reset through the approved recovery channel; never issue a password or reset token manually.
3. Review recent sessions, consent changes, privacy exports/deletion requests and learner activity.
4. Preserve audit evidence and notify the privacy/security lead if child data may have been accessed.
5. Rotate JWT signing material only under a planned incident procedure because it invalidates all access tokens.

## Parent recovery failures

1. The public response must remain generic, regardless of whether the address exists.
2. Check configured delivery mode and provider operational logs without exposing the reset link/token.
3. Confirm `FRONTEND_BASE_URL` is approved HTTPS in production and is not derived from Host.
4. Never enable fake delivery or return reset tokens in a production API.
5. If no approved provider is configured, recovery remains unavailable; use the approved human identity-recovery process, once defined.

## Consent withdrawal

1. Parent re-authenticates, selects purposes and confirms withdrawal in Parent Privacy.
2. Confirm the append-only withdrawal action and learner-session revocation.
3. Verify affected learning/API calls return HTTP 403 while consent-management, notice, export and deletion access remain available to the parent.
4. Explain that withdrawal stops/restricts future processing; it does not falsely imply immediate erasure of all accountable records.
5. Re-consent requires the current server notice/statement versions and a fresh affirmative action.

## Child-data export and deletion

### Export

1. Require authenticated parent password re-verification and learner ownership.
2. Create the export request and retrieve only its parent-scoped endpoint.
3. Verify the package excludes hashes, tokens, answer keys, other households and internal security data.
4. Deliver only through an approved secure channel and record completion. Current synchronous API output is suitable for controlled testing, not yet a production delivery workflow.

### Deletion

1. Create the authenticated deletion request.
2. Confirm status is `restricted`, learner sessions are revoked and learning/AI activity is blocked.
3. Inventory relational data, legal holds, consent/security accountability records and backup copies.
4. Obtain privacy/legal approval for erase, pseudonymize or retain decisions before changing records.
5. Complete physical deletion only through an approved, idempotent, bounded and audited procedure. Never mark complete while active copies remain.

## AI provider privacy controls

1. Keep `LIVE_AI_PROCESSING_ENABLED=false` until consent, contract and transfer approvals are evidenced.
2. Restrict `OPENAI_MODEL` to `ALLOWED_OPENAI_MODELS`; automated tests must use mock mode and no production key.
3. Confirm every Responses API call sets `store=False` and prompts exclude names, emails, IDs, contact data, credentials and unnecessary history.
4. Treat `store=False` as distinct from Zero Data Retention. Verify actual account eligibility/configuration and current provider documentation.
5. Reassess the DPA, subprocessors, processing region, abuse-monitoring behavior and international-transfer safeguards before enabling live use.
6. Disable live AI immediately if consent enforcement, model controls or provider privacy assurances cannot be confirmed.

## Incident logging and escalation

Record incident ID, UTC/local time, reporter, affected household count, data categories, endpoints, session IDs where safe, control actions, evidence locations, notifications and owner. Never record secrets or child learning content unless specifically necessary and access-restricted. Escalate suspected cross-household exposure, recovery compromise, consent bypass, provider leakage, destructive migration or backup reactivation immediately to security and privacy leads; obtain legal/ODPC notification advice rather than assuming a deadline or obligation.

## Restore and reconciliation

1. Restore only into an isolated environment with restricted access.
2. Before allowing traffic, replay the authoritative suppression/deletion/credential-version events created after the backup timestamp.
3. Confirm restricted/deleted learners remain blocked and revoked sessions/tokens do not reactivate.
4. Run integrity, foreign-key, ownership and consent-version checks.
5. Compare expected record counts without copying active data into test fixtures.
6. Record reconciliation evidence and obtain the incident/privacy owner's approval before cutover.

The current project has no production backup implementation or deletion-event replay service; both are external-pilot blockers.

## Pre-pilot security checklist

- [ ] External security/privacy owner approves the threat model and residual risks.
- [ ] DPIA/lawful-basis and Kenya DPA/ODPC review are signed off.
- [ ] Child privacy notice, consent statements, retention and deletion schedule are approved.
- [ ] Guardian communication-channel verification and assurance/review process are approved and tested.
- [ ] Production email recovery provider is approved; fake mode is impossible in production.
- [ ] PostgreSQL/deployment, TLS, secret rotation and trusted-proxy configuration are complete.
- [ ] Distributed abuse protection is load/concurrency tested.
- [ ] Encrypted bounded backups and restore suppression/reconciliation are proven.
- [ ] OpenAI DPA, account retention/ZDR status, region, subprocessors and transfer safeguards are evidenced.
- [ ] Live AI smoke test uses synthetic data only and confirms minimized prompts and `store=False`.
- [ ] Python and JavaScript dependency, secret and container scans pass in CI.
- [ ] Migration upgrade/rollback rehearsal passes on a production-like disposable copy.
- [ ] Full backend, unit, TypeScript, build, Docker and isolated Playwright suites are green without unexplained flakes.
- [ ] Active data hashes/counts and isolation evidence are recorded.
- [ ] Incident response, privacy-request ownership, on-call contacts and notification decision process are rehearsed.

Until every required item is evidenced, external pilot status remains **NO GO**.
