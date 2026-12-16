# MVP Stability and UX Remediation

Date: 2026-11-30
Repository: `digital-kids-learning-platform-ui-backend`
Decision: **CONDITIONAL GO for controlled mock-provider UAT; live-provider acceptance remains conditional**

## 1. Baseline Git commit and status

- Branch: `main`.
- HEAD: `42b31e7a338d010136840f8207849d3ee8917535` (`feat(bible): add phase 4c-1 learning backend`).
- The accepted Phase 4C-2, visual restoration, Bible functional remediation, and related documentation were already uncommitted when this milestone began.
- `.env.example` was already modified and is user-owned. It was preserved and is not part of this remediation scope.
- No commit, push, database recovery, migration, or reset was performed.

The remediation was implemented around the existing dirty worktree. Several touched files, especially `AppLayout.tsx`, `BibleLearningPage.tsx`, `bible-learning.css`, API types, and the Phase 4C tests, contain earlier accepted work as well as remediation hunks. A controlled commit must inspect/stage exact hunks or first commit the accepted earlier phase; a broad `git add .` is not appropriate.

## 2. Manual UAT findings and marking trace

The active path remains:

```text
ParentAssessmentDetailPage
  -> POST /revision/parent/assessments/{assessment_id}/mark
  -> eligibility/rate/idempotency checks
  -> local `marking` reservation
  -> mark_revision_answers()
  -> OpenAI Responses API or deterministic mock
  -> strict RevisionSubmitResponse and immutable-snapshot validation
  -> result persistence as `needs_review`
  -> parent review -> release -> learner feedback
```

The previously recorded assessment 33 failure had a concrete deterministic-mock cause: the mock stripped trailing whitespace from the returned learner answer, so strict immutable-snapshot validation rejected the result. That defect was fixed before this milestone and remains covered by regression testing.

The broader intermittent live-provider complaint could not be conclusively assigned to one provider category without making billable calls. The code did expose three reliability/diagnostic defects:

1. every provider timeout, rate limit, connection failure, invalid structured result, validation failure, and unexpected exception was collapsed into the same HTTP 503 and generic retry message;
2. the `submitted|marking_failed -> marking` transition used a normal ORM write rather than an atomic compare-and-set, leaving a concurrent-request window;
3. final result persistence errors were not recovered explicitly and could leave the already-committed reservation in `marking`.

No existing safe log could distinguish those categories. This milestone therefore does not claim that every historical live-provider failure had one proven cause. It adds the instrumentation and recovery needed to identify the next live occurrence safely.

## 3. Marking reliability changes

### Atomic local state and transaction boundaries

- Eligibility, ownership, current lifecycle state, and the per-parent hourly quota are still enforced before provider use.
- Marking reservation is now a conditional SQL update on the expected previous status. Only one concurrent request can reserve the assessment.
- The reservation and `marking_requested` audit event are committed before the provider call. No SQLite write transaction is held while OpenAI is running.
- A completed/reviewed/released result remains an idempotent short circuit and is never overwritten.
- The provider result is strictly validated against the locked question and answer snapshots before persistence.
- If final result persistence fails, the transaction is rolled back and a separate recovery transaction moves the matching reservation to `marking_failed` without storing a partial result.
- Review and release behavior, audit history, assignment linkage, and learner feedback contracts are unchanged.

### Failure classification and user contract

| Category | HTTP | Retry offered | Safe message |
|---|---:|---|---|
| Provider 429 | 429 | Yes | AI marking is busy; submission is saved |
| Timeout | 503 | Yes | AI marking timed out; submission is saved |
| Connection/408/5xx | 503 | Yes | AI marking is temporarily unavailable; submission is saved |
| Invalid structured output | 502 | No immediate retry | AI marking returned an invalid result; submission is saved |
| Permanent provider rejection/configuration | 502 | No immediate retry | Assessment could not be processed safely |
| Result persistence failure | 503 | Refresh first | AI result could not be saved; submission is unchanged |
| Concurrent reservation | 409 | No duplicate action | Marking is already in progress |

Retryable 429/503 responses include a short `Retry-After` hint. The React review page reloads server state after a failure, distinguishes retryable and non-retryable errors, and only renders an immediate Retry AI Marking action for safe categories.

### Provider retry behavior

The integration continues using the existing configured OpenAI client instead of adding a second provider loop:

- timeout: `OPENAI_TIMEOUT_SECONDS`, default 60 seconds;
- maximum SDK retries: `OPENAI_RETRY_COUNT`, default 2;
- the installed SDK implementation was inspected locally and applies bounded exponential delay, jitter, and bounded `Retry-After` handling for its retryable provider requests.

Application code does not blindly retry schema errors, invalid submissions, authentication errors, or permanent provider rejections.

Exactly-once external provider execution or billing cannot be guaranteed after an uncertain network timeout. The platform guarantees safe local state and prevents conflicting persisted results, but a parent-authorized new request after timeout can result in another provider call.

## 4. Safe diagnostics

Content-free structured log fields now cover:

- assessment ID and correlation/request ID;
- outcome and safe error category;
- provider and model identifier;
- latency in milliseconds;
- configured SDK retry count;
- retryability;
- exception type only;
- marking version on success.

The logs do not include prompts, learner answers, expected answers, provider bodies, tokens, passwords, JWTs, or API keys. Audit metadata records only the safe failure category and retryable flag. Token/cost metadata is not emitted by the current marking wrapper, so none is fabricated.

## 5. Loading indicator improvements

A reusable accessible loading indicator now provides a real spinner plus status text. It is used for the remediated high-value operations:

- Practice options/question generation and AI lesson generation;
- Bible lesson/quiz generation;
- learner final submission;
- parent AI marking, parent review, and feedback release.

Existing assignment publishing dialogs, paginated lists, dashboard queues, analytics, learning library, Bible history, and assignment directories already had disabled controls and real loading labels/skeletons and were retained. No simulated percentage or fake backend progress was introduced.

During AI marking the parent sees: “AI is reviewing the answers. This may take a moment.” The action button is disabled and labelled “Marking with AI…”; rapid clicks do not create a second request. Status regions use `role=status`/`aria-live`, while terminal failures use `role=alert`.

## 6. Final submission improvements

- Review remains the required confirmation step; the existing irreversible-submission confirmation is preserved.
- The final action is now a high-contrast primary button labelled **Submit Final Answers**.
- A sticky in-content action bar keeps it visible while the learner reviews answers.
- Desktop and mobile layouts include bottom padding, touch-sized controls, and mobile safe-area/bottom-navigation clearance.
- The sticky element is scoped to the review content; it does not cover question answer inputs.
- Immutable snapshot, request idempotency, unanswered-question warning, and backend lifecycle behavior are unchanged.

## 7. Pagination and long-page audit

- Learner Practice already presents one question at a time with previous/next, current question, answered state, and preserved drafts; no backend question pagination was added.
- Parent assessment detail now presents one question at a time with numbered, previous, and next navigation while preserving the complete loaded assessment.
- The parent assessment directory now uses a dedicated, stable server-side cursor route (`/revision/parent/assessments/page`) with an 8-item page, preserved learner/status filters, de-duplication, and a real loading-more state. The original Phase 2B array response at `/revision/parent/assessments` remains backward compatible.
- Parent assignments, learner assignments, My Learning, Bible Learning history, parent review queue, and analytics already use accepted cursor pagination and were retained.
- Bible categories/topics remain authoritative nested catalog data, and lessons remain readable sections. No lesson was split into fabricated backend records and paging never triggers AI generation.

## 8. Fixed sidebar and content scrolling

At desktop widths (`>=1025px`) the shared learner application shell now uses a `100dvh` viewport, a full-height sticky sidebar with its own overflow only when needed, and an independently scrolling `.app__content` pane. Route changes reset the correct scroll container. At tablet/mobile widths the existing off-canvas sidebar, page scrolling, scroll locking, top bar, and bottom navigation remain unchanged.

The parent authentication/portal shell does not use this learner shell and was not changed.

## 9. Automated verification

All AI calls in automation used deterministic mock mode. Playwright used the repository guardrails: ports `5174/8010`, a newly generated temporary SQLite path, explicit test environment, and `MOCK_AI_MODE=true`. The browser plugin was unavailable, so the accepted repository Playwright harness was used.

| Gate | Result |
|---|---|
| Focused marking/backend suite | **8 passed** |
| Full backend pytest | **99 passed**, 3 inherited deprecation warnings |
| Focused React remediation tests | **9 passed** |
| Full React unit suite | **69 passed** across 21 files |
| TypeScript | **passed** |
| Vite production build | **passed**, 205 modules transformed |
| Focused marking Playwright | **6 passed** across Chromium and Pixel 5 |
| Full isolated Playwright | **155 passed, 3 intentional mobile skips** (158 total) |
| Development Docker images | API and web **built** |
| Production-style Docker images | API and Nginx web **built** |
| Ruff on modified backend/test files | **passed**; inherited FastAPI `B008`, broad boundary `BLE001`, and existing timezone `UP017` rules excluded |
| Production dependency audit | **0 critical/high**, 2 inherited moderate React Router advisories requiring a breaking v7 upgrade |
| OpenAI credential-pattern scan | **no matching key material** outside excluded local `.env` |
| `git diff --check` | **passed** |

Backend tests cover success, invalid output, timeout, rate limiting, failed-state retry, result-persistence failure, duplicate/completed requests, in-progress concurrency protection, review/release idempotency, ownership, and cursor paging. React tests cover disabled marking progress, duplicate-click prevention, retryable/permanent failure presentation, question navigation, draft preservation, visible final submission, and confirmation. The end-to-end workflow includes a simulated transient marking failure followed by one successful safe retry, release, and learner feedback.

## 10. Visual QA evidence

The Practice review/final action was captured and visually inspected at every required viewport:

- `/tmp/digital-kids-mvp-stability-practice-1600x900.png`
- `/tmp/digital-kids-mvp-stability-practice-1440x900.png`
- `/tmp/digital-kids-mvp-stability-practice-1280x800.png`
- `/tmp/digital-kids-mvp-stability-practice-1024x768.png`
- `/tmp/digital-kids-mvp-stability-practice-768x1024.png`
- `/tmp/digital-kids-mvp-stability-practice-pixel-5.png`
- `/tmp/digital-kids-mvp-stability-marking-loading.png`

Observed results: the desktop sidebar remains fixed while the review pane scrolls; the final action remains visible and high contrast; tablet/mobile switch to existing navigation; the mobile action bar clears the bottom navigation; no horizontal overflow or clipped primary control was observed; and the parent marking screen shows stable one-question navigation plus the prominent live processing state.

## 11. Security and data integrity

- Parent ownership and cross-family concealment remain server-authoritative.
- Learners cannot invoke marking or release.
- Marking uses only locked server-side questions/answers; the browser supplies only an action request ID.
- Answer keys remain absent from learner pre-release payloads.
- Completed, reviewed, and released results cannot be overwritten.
- Failed marking stores no partial result and does not alter the immutable learner submission.
- Safe logs/audit metadata contain no assessment content or secrets.
- No schema migration or historical record rewrite was needed.
- No billable provider call was made.

## 12. Active database preservation

The primary database was hashed without opening it for a database query:

| File | Before | After |
|---|---|---|
| `data/digital_kids_assistant.db` | `cd4d86ab4bc8768c829e4029d5d2625a8438feedb2636b0919eba790905ac89c` | `cd4d86ab4bc8768c829e4029d5d2625a8438feedb2636b0919eba790905ac89c` |

Final runtime sidecar hashes were `a19fda163ba4b3357daf5cce879e19b7a303a34167d009bc099aac18297bbe26` for WAL and `3b7a4123ee1e7d331c46639d00e051a361fed50ace14d8ec8288204537c8f5d5` for SHM. They were not recorded at the starting checkpoint, so byte-for-byte sidecar preservation is not claimed. Automated tests did not use the active database, and Docker verification built images without starting or mounting services.

## 13. Remaining limitations

- The historical intermittent live OpenAI failure was not reproduced under an authorized live evaluation. The new category/latency/request instrumentation must be observed during controlled live UAT before declaring the live issue closed.
- Marking is still synchronous in the request process; there is no durable job queue or provider-operation reconciliation after a process crash/uncertain timeout.
- Exactly-once external AI billing is not guaranteed.
- SQLite remains the MVP single-server datastore.
- The two moderate React Router advisories are inherited; automatic `--force` remediation would make a breaking major-version change and is deferred to a controlled dependency milestone.
- Existing FastAPI lifecycle/Starlette deprecation warnings remain inherited.

## 14. Controlled commit scope

Remediation-specific files/hunks are:

- `backend/app/routes/assessment_workflow.py`
- `backend/app/schemas.py`
- `tests/test_assessment_workflow.py`
- `frontend/src/components/ui/LoadingIndicator.tsx`
- `frontend/src/pages/ParentAssessmentDetailPage.tsx`
- `frontend/src/pages/ParentAssessmentDetailPage.test.tsx`
- `frontend/src/pages/ParentAssessmentsPage.tsx`
- `frontend/src/pages/PracticePage.tsx`
- `frontend/src/pages/PracticeQuestionPage.tsx`
- `frontend/src/pages/PracticeQuestionPage.test.tsx`
- `frontend/src/components/layout/AppLayout.tsx` (shared-shell hunk only)
- `frontend/src/api/client.ts`
- `frontend/src/api/types.ts`
- `frontend/src/styles/base.css`
- `frontend/src/styles/layout.css`
- `frontend/src/styles/practice.css`
- `frontend/src/styles/assessment-workflow.css`
- `frontend/src/pages/BibleLearningPage.tsx` (loading-indicator hunk only)
- `frontend/src/styles/bible-learning.css` (loading-indicator hunks only)
- `frontend/tests/answer-marking-workflow.spec.ts`
- this report.

Do not include `.env.example` automatically. Do not discard or accidentally mix the earlier accepted Phase 4C-2/remediation changes in overlapping files. No commit or push was performed.

## 15. Recommendation

**CONDITIONAL GO** for a controlled remediation commit and mock-provider UAT.

The local assessment lifecycle, concurrency protection, failure recovery, loading UX, final submission action, directory pagination, fixed desktop navigation, mobile behavior, and regressions meet the milestone acceptance criteria. Production/live-provider GO remains conditional on a governed non-production live marking exercise that records the new safe category, model, latency and request correlation fields for success, provider timeout/rate-limit handling where observable, and confirms the configured account/model/budget. Do not claim the historical intermittent live-provider issue fully closed until that evidence exists.
