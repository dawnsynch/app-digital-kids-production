# Phase 3B React screen integration matrix

## Phase 3B-2 implementation status

The four parent routes in this matrix are implemented in Phase 3B-2 using the accepted Phase 3B-1 contracts. Parent Dashboard links to Assignment Management without fabricated counts. Learner assignment directory/detail/start rows remain design-only Phase 3C dependencies and were not implemented.

## Design-system direction

Preserve the current Nunito typography, parent/learner route guards, responsive shells, button/status styles, cards, illustrations, and API error patterns. The `Digital Kids Assignments Dashboard.png` reference is useful for hierarchy and responsive intent, not as a data contract.

Do not render its sample values (`12 assignments`, `82%`, recommendations, bell count) until real APIs return them. Do not add “Kito recommendations” in Phase 3B.

## Route map

| Route | Role | Purpose | Reuse |
|---|---|---|---|
| `/parent/assignments` | Parent | **Implemented:** server-filtered, cursor-paginated directory | Parent workflow header/panels, learner filter patterns |
| `/parent/assignments/new` | Parent | **Implemented:** create and save draft | Learner selector; Practice field concepts, not learner Practice state |
| `/parent/assignments/:assignmentId/edit` | Parent | **Implemented:** lifecycle-aware optimistic edit | Shared assignment form in edit mode |
| `/parent/assignments/:assignmentId` | Parent | **Implemented:** assignment status/actions/linked review | Assignment badges and existing assessment navigation |
| `/learner/assignments` | Learner | Published assignment list | Learner panel/card patterns |
| `/learner/assignments/:assignmentId` | Learner | Safe detail and start/continue/status | Learner route and status components |
| `/learner/practice/:assessmentId` | Learner | Existing Question Player | Reuse unchanged UI; add assignment context/back link |
| `/parent/assessments/:assessmentId` | Parent | Existing marking/review/release | Reuse unchanged workflow |

## Parent screens

### Assignment directory

Required regions:

- header and navigation consistent with Parent Dashboard;
- selected owned learner filter plus all-owned-learners option;
- status, subject, and due filters;
- real summary counts for assigned, started, submitted, completed, cancelled/overdue;
- cursor-paginated cards/table with title, learner, subject/strand, due display, assignment status, linked assessment review status;
- empty, loading, retry, and no-learners states;
- “Create assignment” CTA.

Reuse:

- `ParentDashboardPage` header/navigation language and selected-learner behavior;
- `ParentAssessmentsPage` filter, loading, error, empty, and card patterns;
- `.assessment-status` visual treatment, extended with assignment states;
- `useParentDashboard` approach as a reference for cancellation-safe requests, but create a separate assignment data hook.

Do not combine the existing submitted-assessment directory with assignment management. “Assignments” includes pre-submission states; “Assessment Review” remains a focused Phase 2B queue.

### Create/edit form

Fields:

1. owned learner;
2. verified grade (read-only);
3. term;
4. subject;
5. strand;
6. difficulty;
7. question count;
8. title;
9. instructions;
10. optional local due date/time and timezone display.

Behavior:

- load server options after learner selection;
- reset dependent strand when subject changes;
- send a stable create request ID for retry;
- keep returned `version` and send it on updates/publish;
- show field-level 400/422 copy and a 409 reload prompt;
- separate “Save draft” from “Publish assignment”; publishing explains that questions will be generated;
- do not generate client-side counts or options.

Potential component reuse:

- `SetupFieldRow`, `DifficultyPicker`, and `QuestionCountPicker` visual concepts can be generalized only if doing so does not couple the parent form to `PracticeContext` or learner copy.
- `LearnerProfileDialog` form/error patterns and shared Modal are reusable patterns.

### Assignment detail

Show:

- assignment and linked assessment statuses separately;
- learner, CBC snapshot, title/instructions, due date, overdue/late label;
- audit-friendly timestamps without exposing internal audit metadata;
- allowed actions returned by API: edit, publish, extend due date, cancel, review assessment;
- publish generation failure with retry on the same draft;
- stale version recovery by reloading current detail.

The parent opens existing `/parent/assessments/{assessmentId}` only when that workflow permits it. Do not reproduce marking controls here.

### Parent Dashboard integration

Add only real API-backed elements:

- “Create assignment” action;
- active assignment counts for the selected learner;
- submitted assignments can link to the existing review queue;
- overdue count derived by the server.

Phase 2C released progress panels remain unchanged. Assignment completion must not alter score formulas.

## Learner screens

### Assigned activities list

Show published assignments grouped or filtered by actionable status:

- `assigned`: Start;
- `started`: Continue;
- `submitted`: Awaiting parent review with assessment sub-status;
- `completed`: View released feedback;
- `cancelled`: read-only history.

Each card shows subject/strand, parent title, due date, overdue/late indicator, and real status. Use cursor pagination or “Load more”; no infinite unbounded fetch.

### Assignment detail

Show safe configuration, instructions, due date, and a single server-permitted action. The component must never infer permission only from stale client status; action failures reload detail.

Start calls the assignment endpoint, then routes to the existing Question Player. Continue uses the same endpoint or detail's linked assessment ID only after server authorization.

### Learner Dashboard integration

Add a compact “Assigned activities” panel or count using the learner assignment API. It should show an empty state when there are no published assignments. The existing Practice and progress panels remain available for self-directed work and released results.

### Practice and Question Player integration

- Assignment entry bypasses the self-selected Practice setup screen.
- `PracticeContext.loadAssessment` continues to load safe questions.
- Add optional assignment context to show title/due date and return to assignment detail.
- Do not save assignment drafts in localStorage; current answer drafts remain session memory.
- A cancelled/stale link renders safe copy and returns to `/learner/assignments`.
- Submission receipt links back to assignment detail; feedback still loads from the existing release endpoint.

## Client architecture additions

Recommended modules:

- `frontend/src/api/types.ts`: assignment request/response/page types.
- `frontend/src/api/client.ts`: thin typed methods only.
- `frontend/src/assignments/useParentAssignments.ts` and `useLearnerAssignments.ts`: request state, pagination, reload, and abort/stale-response handling.
- `frontend/src/components/assignments/`: status badge, due label, assignment card, form fields.
- page components under `frontend/src/pages/` matching the route map.

React implementation guidance:

- fetch independent options/list/count data in parallel where practical;
- do not store values that can be derived during render;
- use primitive effect dependencies and stable callbacks for request functions;
- prevent stale responses from replacing data after learner/filter changes;
- keep idempotency keys stable across a single retryable action and generate a new key only for a new semantic action;
- do not rely on disabled buttons for concurrency or authorization.

## Responsive and accessibility acceptance

- Desktop reference target: directory with filters and summary cards; mobile target: stacked cards, compact tabs/filters, persistent but non-obstructive primary CTA.
- Validate at 1440, 1280, 768, and 390 widths.
- No horizontal overflow, clipped action labels, fixed navigation covering focused fields, or modal scroll traps.
- All form controls have labels, errors are associated with controls, status is not color-only, loading uses status semantics, and focus moves to page/error headings after navigation or failed publish.
- Due dates include timezone text; relative labels never replace the exact date/time.

## Screen/API integration matrix

| Screen | Read contracts | Mutation contracts | Existing destination |
|---|---|---|---|
| Parent directory | Parent assignment list/counts | Cancel optional quick action | Assignment detail |
| Parent create/edit | Assignment options/detail | Create, patch, publish | Assignment detail |
| Parent detail | Parent assignment detail | Patch eligible fields, publish, cancel | Existing assessment review |
| Learner dashboard/list | Learner assignment list | None | Learner assignment detail |
| Learner detail | Learner assignment detail | Start | Question Player |
| Question Player | Existing learner assessment | Existing submit | Assignment detail/receipt |
| Parent review | Existing assessment detail | Mark, review, release | Assignment detail completed state |
