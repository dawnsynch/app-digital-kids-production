# Phase 3B timezone, idempotency, and concurrency

## Timezone contract

### Storage and transport

- Store all assignment timestamps as UTC-aware datetimes.
- Serialize ISO-8601 with `Z` or `+00:00`.
- Parent entry consists of a wall-clock local datetime plus an IANA timezone, initially defaulted in UI to `Africa/Nairobi` but explicitly displayed and sent.
- Server converts local input to UTC and persists only `due_at`; audit metadata records the submitted timezone and local representation when the due date changes.
- Browser time is display/input assistance only. Deadline enforcement and derived flags use backend UTC time.

### Ambiguous and invalid local times

Although Nairobi currently has no daylight-saving transitions, the contract supports IANA zones correctly:

- nonexistent local times are rejected with `400`;
- ambiguous local times require an explicit offset/fold-capable representation or are rejected rather than guessed;
- unknown timezone names are rejected;
- offset-only zones are not accepted when an IANA identifier is required for parent comprehension and audit.

### Deadline semantics

- `due_at=null`: no deadline and never overdue.
- On-time submission: `submitted_at <= due_at`.
- Overdue active assignment: `now > due_at` and status is `assigned` or `started`.
- Late submitted assignment: `submitted_at > due_at`.
- Completed/cancelled assignments are not called currently overdue, though historical late submission remains derivable.
- Late start and late submission are allowed in MVP 1 and clearly labelled.
- No background scheduler is required because indicators are derived at read time.

### Extensions

- Draft/assigned due dates may be set, cleared, shortened, or extended under the edit matrix.
- After start, only null → future due time or extension to a later time is allowed.
- After submission, due date is immutable.
- Audit stores previous and new UTC/local values. Historical lateness at the time of an event is not erased.

Use a single injectable `utc_now()`/clock abstraction in assignment services so boundary tests do not depend on host time.

## Idempotency design

### Create

- Client creates one random request ID when the user begins a save action and reuses it for network retry.
- Unique database constraint admits one assignment.
- Same actor/key/normalized payload returns the original row.
- Same key with different actor, learner, or payload returns `409` and never exposes the existing row.

### Publish and AI generation

- Publish has its own request ID and expected assignment version.
- A unique publish key/reservation is persisted before calling AI.
- Repeated request returns the same linked assessment or the same retryable failure state; it cannot trigger duplicate generation concurrently.
- Only one non-null `assessment_id` can reference an attempt, and each assignment can link only one attempt.
- A stale `created` generation reservation can be reclaimed only after a configured timeout and under a compare-and-set; the retry must reuse or safely replace that reservation without creating two ready attempts.

### Learner start

- Unique start request plus conditional status update ensures one transition.
- Concurrent different keys for the same assignment both resolve to the same started assignment; only the winner writes the audit event.

### Submit/mark/review/release

Retain current Phase 2B keys and behavior. Assignment synchronization is in the same transaction as the existing state transition. A repeated release does not create duplicate completion events.

### Cancel

- Unique cancel request and expected version.
- Same key returns the same cancelled representation.
- Cancellation never deletes generated content or creates another attempt.

## Optimistic concurrency

Every assignment mutation uses `version`:

```text
UPDATE assignments
SET ..., version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND status IN (:allowed_states)
```

`rowcount != 1` triggers rollback and reload:

- if the same idempotent action already succeeded, return current state;
- otherwise return `409` with safe “Assignment changed; reload before trying again” copy.

Do not rely on a prior SELECT alone. SQLite serializes writes, but the conditional update is still required for correctness and future portability.

## Race outcomes

| Race | Required outcome |
|---|---|
| Two draft edits | One version wins; loser gets `409` and cannot overwrite |
| Two publish requests | One AI reservation/assessment; replay returns it; conflict gets `409` |
| Publish vs cancel | Conditional version/state decides one winner; no learner-visible half-state |
| Two learner starts | One started timestamp/audit; both receive same assessment |
| Start vs parent cancel | One active-state update wins; losing request returns current cancelled/started conflict |
| Submit vs cancel | Transaction checking assignment and assessment states admits exactly one; no answers stored after cancellation |
| Submit duplicate | Existing normalized-answer/idempotency behavior; assignment transition occurs once |
| Release duplicate | Existing release idempotency; assignment completion occurs once |
| Parent and learner simultaneous reads | Reads may observe before or after a committed transition, never a partial linked invariant |

## Publish transaction boundary

External AI work must not hold a SQLite write lock. Recommended sequence:

1. Short transaction: validate draft/version/ownership, persist unique publish reservation and optional `created` AssessmentAttempt, audit request.
2. Call existing generation provider/mock outside transaction.
3. Validate full internal question structure before persistence.
4. Short transaction: conditionally confirm same reservation/version; write questions, mark assessment ready, link assignment, transition assigned, add audits.
5. On safe failure: short transaction removes unusable attempt or marks reservation retryable, leaves draft, records safe failure.

Crash recovery rules must be deterministic and tested with a stale reservation clock. Never expose `created` attempts to learners.

## Database guarantees

- unique create/publish/start/cancel keys;
- unique assignment assessment link;
- version compare-and-set;
- assessment status predicate on submit/cancel;
- state and audit in same transaction;
- SQLite `busy_timeout` remains configured, but retry-on-lock is not a substitute for semantic idempotency.

## Test clock and timezone matrix

At minimum test:

- Nairobi local due time converts to expected UTC;
- explicit-offset round trip;
- no due date;
- exactly-at-deadline submission is on time;
- one microsecond/second after is late according to storage precision;
- invalid zone and nonexistent/ambiguous local time;
- extension before and after start;
- client clock deliberately wrong while server result remains correct;
- SQLite returns naive timestamp and service normalization treats stored value as UTC consistently.
