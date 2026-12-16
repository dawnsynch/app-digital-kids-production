# Phase 3C-2 frontend readiness

## Recommendation

Phase 3C-2 has a stable backend contract and may proceed as a separate controlled React milestone after Phase 3C-1 is reviewed and intentionally committed. No learner assignment React code was added in Phase 3C-1.

## Required routes and API calls

1. `/learner/assignments`
   - Call `GET /api/learner/assignments` with the existing bearer-token client.
   - Add status/subject/due filters and bounded “Load more” cursor behavior.
   - Render loading, empty, retry, session-expiry, and stale-response states.
2. `/learner/assignments/:assignmentId`
   - Call `GET /api/learner/assignments/{id}`.
   - Render title, subject/strand, grade/term, difficulty, question count, instructions, exact Nairobi time, assignment status, assessment status, overdue/late labels, and only returned actions.
3. Start/continue
   - Generate one stable request ID per semantic start action.
   - Call `POST /api/learner/assignments/{id}/start` with `{request_id}`.
   - Navigate to the returned `practice_path`; do not construct an alternative attempt or call generation.
4. Submitted/completed
   - Submitted uses existing submission receipt APIs.
   - Completed uses existing released-feedback APIs.
   - Cancelled is read-only and has no assessment ID.

## Components to reuse

- Existing learner route/auth guard and learner-session handling.
- Existing learner shell/dashboard card patterns.
- `PracticeContext.loadAssessment` and the current Question Player.
- Existing submission receipt and released-feedback behavior.
- Existing assignment badge/date patterns where they can be shared without coupling learner state to the parent form.

## State mapping

| Backend state/action | UI behavior |
|---|---|
| `assigned` / `start` | Start Assignment |
| `started` / `continue` | Continue Assignment |
| `submitted` / `view_submission` | Awaiting Parent Review / open receipt |
| `completed` / `view_feedback` | Feedback Available |
| `cancelled` / no action | Cancelled read-only history |

Always treat action failures as authoritative and reload detail. Never infer permission solely from status.

## Error behavior

- `401`: clear learner session through the existing client behavior and route to learner access flow.
- `403`: show learner-role boundary copy; do not expose the screen.
- `404`: generic assignment unavailable copy.
- `409`: lifecycle changed/cancelled; reload assignment.
- `422`: invalid local filter/request state.
- `503`: safe “activity temporarily unavailable” copy without provider details.

## Known limitation

Unsent answers remain in-memory only. Do not promise cross-refresh, cross-session, or cross-device restoration.

## Phase 3C-2 tests

Add typed client tests, lifecycle card/action unit tests, stale-response and session-expiry tests, and isolated responsive Playwright only after the frontend implementation exists. Preserve the existing temporary DB and dedicated-port safeguards.
