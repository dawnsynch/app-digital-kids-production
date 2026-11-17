# Phase 3B architecture decision and go/no-go

## Decision

Adopt a dedicated `Assignment` aggregate linked zero-or-one to exactly one existing `AssessmentAttempt`.

- Assignment owns parent intent, learner target, CBC snapshot, due date, lifecycle, optimistic version, idempotency, and assignment audit.
- AssessmentAttempt continues to own questions, answers, marking, result, release, and progress eligibility.
- Generate the assessment during parent publish. The assignment becomes learner-visible only after generation and validation succeed.
- Use one attempt per assignment for MVP 1.
- Derive overdue/late indicators from UTC timestamps and server time.
- Permit late work but label it; allow parent cancellation only before submission.
- Reuse existing learner Question Player and Phase 2B parent review/release flow.
- Add no notification service, scheduler, recommendation engine, new scoring logic, or admin assignment access.

## Alternatives considered

### Extend `LearningInteraction`

**Rejected.** Its untyped `assignment_json`, broad patch permissions, module-specific semantics, missing assessment relationship, and lack of lifecycle/concurrency fields cannot safely support parent CBC assignments.

### Add assignment fields directly to `AssessmentAttempt`

**Rejected.** Drafts exist before assessment generation, cancellation and parent intent are distinct from scoring, and self-directed assessments must remain valid without assignment fields. Combining aggregates would complicate permissions and lifecycle invariants.

### Generate questions when learner starts

**Rejected for MVP 1.** It creates a learner-visible assignment that may fail at the moment of use, complicates concurrent starts and generation reservations, and makes “assigned” ambiguous. Publish-time generation provides a ready activity and simpler one-attempt integrity.

### Generate questions when draft is created

**Rejected.** Draft edits would waste or invalidate generation and incur AI cost before parent commitment.

### Hard deadline that blocks late work

**Rejected for MVP 1.** It risks discarding legitimate child work and adds support complexity. Derived overdue/late labels provide accountability without punitive data loss.

## Consequences

### Positive

- Clear ownership and authorization boundary.
- No second learning, scoring, marking, or feedback engine.
- Reliable one-assignment/one-attempt guarantee.
- Auditable deadlines and transitions.
- Safe idempotency and race handling.
- Existing self-directed Practice and legacy learning interactions remain compatible.

### Costs

- New migration, tables, services, contracts, screens, and tests.
- Existing assessment retrieval/submission/release need small assignment-aware integration points.
- Publish remains a synchronous AI operation in MVP 1 and needs reservation/retry handling.
- Current client drafts are session-only, so “continue” cannot promise cross-device unsent-answer recovery.

## Readiness findings

Architecture is implementable because the platform already has:

- separate parent and learner identities with server-side learner session revocation;
- strong Student ownership patterns;
- safe learner question serialization;
- idempotent immutable submission;
- parent marking/review/release with audit;
- released-only progress analytics;
- parent dashboard and review screens ready for links/composition.

Implementation must not directly reuse the weaker parent revision generation route or LearningInteraction assignment JSON. CBC validation/generation logic must be shared and hardened first.

## Recommendation: CONDITIONAL GO

Proceed to Phase 3B implementation only after explicit approval of these conditions:

1. Dedicated Assignment and AssignmentAuditEvent models, not LearningInteraction reuse.
2. One assessment attempt per assignment for MVP 1.
3. Publish-time generation and no learner visibility on generation failure.
4. Server-authoritative UTC deadline policy with late work allowed and labelled.
5. Versioned compare-and-set plus database-backed idempotency/uniqueness.
6. Assignment-aware guards on direct assessment access and cancellation/submission races.
7. No fabricated counts, notification badges, recommendations, or scores.
8. Backup-tested Alembic migration and the full quality/security gates in document 09.

These are implementation gates, not unresolved architectural gaps. If they are accepted, the design is ready for a controlled build.

## Controlled implementation sequence

1. **Foundation:** shared CBC/generation service, clock/idempotency helpers, migration, models, audit, transition service.
2. **Parent management:** options, draft/create/edit/publish/cancel/list/detail APIs and parent UI.
3. **Learner execution:** learner list/detail/start, existing Question Player integration, assignment-aware retrieval/submission/cancellation guards.
4. **Parent review completion:** link existing review UI, synchronize release → completed, add real dashboard indicators.
5. **Hardening:** concurrency/security/timezone tests, responsive QA, migration/backup verification, full regression gates.

Do not combine all stages into one unreviewed change. Each stage should preserve existing Phase 1A–3A behavior and be independently testable.

## Go/no-go checkpoints

| Checkpoint | Required decision |
|---|---|
| Before schema work | Product/security approve lifecycle, late policy, cancellation, one attempt |
| Before parent API merge | Migration restore/integrity and ownership/idempotency tests pass |
| Before learner UI merge | Direct assessment cancellation bypass and sibling isolation tests pass |
| Before review integration merge | Existing Phase 2B marking/release and Phase 2C formulas pass unchanged |
| Before deployment | Full backend/unit/e2e/build/Docker/audit/integrity gates pass with actual recorded results |

If any ownership, cancellation bypass, duplicate generation, unreleased feedback, or migration integrity gate fails, the release decision becomes **NO GO** until corrected.
