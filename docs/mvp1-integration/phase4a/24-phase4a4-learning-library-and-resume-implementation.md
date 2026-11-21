# Phase 4A-4 — Learning Library and Resume Implementation

Date: 21 November 2026
Accepted baseline: `1da1bef` (`feat(learning): complete phase 4a-3 AI learning flow`)
Decision: **GO** for a controlled commit and continued deterministic internal testing

## 1. Implementation summary

Phase 4A-4 adds an authenticated learner-owned **My Learning** directory at `/learner/my-learning`. It lists persisted Phase 4A-3 lessons, supports subject, topic, lifecycle-status and creation-order filters, uses bounded stable cursor pagination, reopens stored lesson content without generation, and resumes the same linked Practice assessment.

The existing assessment, submission, marking, release, feedback and analytics engines remain authoritative. No AI, question-generation, marking or analytics engine was added or duplicated. No live provider request was made.

## 2. Backend capability assessment

The existing schema already provides the required split of responsibilities:

- `LearningInteraction` stores learner-safe lesson content, title, topic, generation mode and subject identifier.
- `AssessmentAttempt` stores the linked questions and authoritative Practice lifecycle.
- The existing `assessment:{assessment_id}` category links the two records.

The directory joins those records on the server and applies learner ownership before filtering, ordering and pagination. `assignment_json` is not used as a history shortcut. Historical assessment data is not rewritten. The current schema is adequate for the MVP directory, so no table or Alembic migration was added; repository migration `20261120_06` remains the current accepted migration.

## 3. New and reused API contracts

### New directory contract

`GET /revision/learner/lessons`

Supported query parameters:

- `subject`: exact authoritative display name;
- `topic`: case-insensitive substring search;
- `status`: one of the existing assessment lifecycle states;
- `order`: `newest` or `oldest`;
- `cursor`: opaque cursor bound to the active filter/order signature; and
- `limit`: 1–50, with a UI default of 8.

The response contains learner-safe lesson and assessment references, title, subject, subject identifier, topic, grade, difficulty, generation mode, creation time, lifecycle status, feedback availability, server-derived `allowed_actions`, paths and `next_cursor`. It does not contain answer keys, marking guides, prompts, provider diagnostics or learner identifiers.

Cursor ordering uses `LearningInteraction.created_at` plus its unique identifier for deterministic keyset pagination. A cursor cannot be reused with different filters or ordering. Invalid filters and cursors return 422.

### Reused contracts

- `GET /revision/learner/lessons/{assessment_id}` reopens stored lesson content.
- `GET /revision/learner/{assessment_id}` opens the same Practice assessment.
- Existing submission, parent marking/review/release and learner feedback endpoints remain unchanged.

The lesson detail lookup now applies token-derived learner ownership directly and returns a concealed 404 for sibling or cross-family access.

## 4. Data model decisions

No migration was necessary. The implementation avoids a parallel lesson-history database and preserves the current one-assessment-per-generated-package relationship.

For future PostgreSQL scale, a narrowly scoped migration may add a composite index covering learner, module and creation ordering or replace the category string relationship with an explicit nullable assessment foreign key. Neither change is required for the current MVP dataset, and neither was introduced speculatively in this phase.

## 5. Learning Library React screen

The responsive My Learning screen provides:

- saved lesson cards with title, subject, topic, grade, difficulty and creation date;
- authoritative presentation labels such as Ready to Practice, Submitted — Awaiting Review, Awaiting Release and Feedback Available;
- subject, topic, status and creation-order filters;
- URL-preserved filter state;
- stale-request protection and abortable requests;
- cursor-based Load More with de-duplication;
- loading, filtered-empty, first-use-empty, API-error and session-expiry states;
- Generate New Lesson and Generate First Lesson links to the existing Phase 4A-3 configuration journey; and
- desktop sidebar and mobile Learn navigation integration.

No progress percentage is invented. No learner content or token is persisted in browser storage. Learner-specific component state is destroyed when the authenticated learner route unmounts; the existing authentication and Practice contexts also clear when learner identity changes.

## 6. Lesson reopening implementation

Lesson cards navigate to the existing `/learner/learn/{assessment_id}` page. That page calls only the stored lesson detail endpoint. Backend regression coverage replaces the generator with a function that fails if invoked and confirms reopening still succeeds with an unchanged assessment count.

The detail page reuses the existing lesson rendering and now provides Back to My Learning while preserving directory filters. Missing, unauthorized, session-expired and retry states remain explicit. Answer keys remain server-only.

## 7. Continue Practice integration

The directory uses backend `allowed_actions` to open the linked `/learner/practice/{assessment_id}` route. It never creates or regenerates an assessment.

The Practice player refreshes the authoritative assessment once whenever its route mounts. This allows a learner returning from My Learning to observe a parent-released result instead of retaining a stale submitted status in the in-memory Practice context.

**Supported resume:** reopen the same persisted assessment and question set.
**Not supported:** recovery of unsaved draft answers after refresh, logout or a new browser session. Drafts remain memory-only and the existing leave warning is retained.

Submitted assessments remain immutable and are rendered through the existing submitted-answer view.

## 8. Submitted and released-feedback integration

Submitted, marking, failed-marking and review states show awaiting-review presentation without scores. Marked but unreleased assessments show Awaiting Release. Only a released assessment with `released_at` is marked feedback-available.

View Feedback opens the existing learner Practice feedback route. The backend feedback endpoint remains the enforcement boundary and still rejects unreleased feedback. No score calculation or marking logic was added to React.

## 9. Authentication and ownership controls

- Directory and detail endpoints require an active learner session.
- Learner identity is derived from the authenticated token; no learner ID is accepted.
- Parent tokens are denied.
- Sibling and cross-parent learners receive no directory rows and a concealed 404 for lesson details.
- Revoked learner sessions receive 401.
- Ownership is applied before pagination.
- Response projections exclude expected answers, marking guides, raw prompts and provider diagnostics.
- Existing in-memory token handling remains unchanged.

## 10. Desktop and mobile UI verification

Browser plugin status: unavailable in this session. Repository Playwright was used as the required fallback with dedicated ports `5174/8010`, `reuseExistingServer: false`, deterministic mock AI and a unique temporary SQLite database outside `data/`.

The verified flow was:

learner registration and PIN authentication → generate lesson → My Learning → filter → reopen stored lesson → open same assessment → submit → parent mark/review/release → return to filtered My Learning → view released feedback → return to My Learning.

The flow passed in desktop Chromium and the Pixel 5 project. Responsive cards, stacked mobile filters, long-content wrapping, lesson detail, Practice navigation and feedback return navigation were exercised. Evidence screenshots were written outside the repository:

- `/tmp/digital-kids-phase4a4-library-chromium.png`
- `/tmp/digital-kids-phase4a4-library-mobile-chrome.png`

## 11. Automated test results

| Gate | Result |
| --- | --- |
| Backend full regression | **83 passed**, 3 inherited framework deprecation warnings |
| Focused learning-package/library tests | **11 passed** |
| React unit tests | **58 passed across 17 files** |
| TypeScript | Passed |
| Vite production build | Passed; 202 modules transformed |
| Full isolated Playwright | **156 passed, 2 intentionally skipped** |
| Focused desktop and Pixel 5 evidence run | **2 passed** |
| Docker API image build | Passed |
| Docker production web image build | Passed |
| Ruff import/undefined-name checks on changed Python scope | Passed |
| Git whitespace check | Passed |
| Secret-pattern scan | Passed; no matches |
| npm high/critical threshold | Passed; 2 inherited moderate React Router advisories remain |

The initial rendered verification found and resolved two issues before final acceptance:

1. The Practice context could retain a submitted status after parent release. Route entry now refreshes the authoritative assessment once.
2. A late Practice-options initialization could overwrite a learner-entered topic. User-edited topics are now protected from late initialization.

No test was skipped to hide a failure. The two repository skips are the existing mobile-only exclusions in the learner-pages suite.

`pip-audit` is not installed in the current environment, so a Python advisory-database scan was unavailable and is not claimed. Backend regression, container build, secret scanning and dependency pin review completed without a new detected application issue.

## 12. Active database preservation evidence

All automated backend and Playwright tests used temporary SQLite databases. Docker builds did not mount the active data directory. The active SQLite files were hashed before implementation and after all verification:

| Active file | Before SHA-256 | After SHA-256 |
| --- | --- | --- |
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `42eb40ce941614771f93cdd749d8000b5616e6517db1a56807c5d5780770c6f2` | `42eb40ce941614771f93cdd749d8000b5616e6517db1a56807c5d5780770c6f2` |

## 13. Known limitations

1. Unsaved answer drafts are not persisted across refresh, logout or browser restart.
2. Only Phase 4A-3 `ai_learning` interactions with a valid assessment link appear; older unrelated learning interactions are not reclassified.
3. Topic search is a bounded server-side substring search; no full-text index is introduced for the MVP dataset.
4. The current category-string join is portable SQLAlchemy expression logic but may need an explicit foreign key/index before large-scale PostgreSQL rollout.
5. General AI educational quality still requires the controlled live-provider and human evaluation planned for Phase 4A-5.
6. Two moderate React Router advisories remain inherited; the available fix requires a breaking v7 upgrade and is outside this milestone.

## 14. PostgreSQL compatibility considerations

The directory uses SQLAlchemy comparisons, portable concatenation/casting, deterministic timestamp-plus-ID keyset ordering and timezone-aware API values. It does not use SQLite-only SQL. JSON lesson bodies remain read as application JSON, matching the existing model.

Before a high-volume PostgreSQL deployment, validate query plans and add an explicit relationship/composite index through a dedicated additive migration. PostgreSQL migration itself remains out of scope.

## 15. Controlled Git commit scope

Include only:

- `backend/app/routes/revision.py`
- `backend/app/schemas.py`
- `tests/test_learning_packages.py`
- `frontend/src/App.tsx`
- `frontend/src/api/client.ts`, `frontend/src/api/client.test.ts`, `frontend/src/api/types.ts`
- `frontend/src/components/layout/AppLayout.tsx`, `frontend/src/components/layout/Sidebar.tsx`
- `frontend/src/data/dashboard.ts`
- `frontend/src/learning/learningLibrary.ts`, `frontend/src/learning/learningLibrary.test.ts`
- `frontend/src/pages/LearningLibraryPage.tsx`, `frontend/src/pages/LearningLibraryPage.test.tsx`
- `frontend/src/pages/LearningLessonPage.tsx`, `frontend/src/pages/LearningLessonPage.test.tsx`
- `frontend/src/pages/PracticePage.tsx`, `frontend/src/pages/PracticeQuestionPage.tsx`
- `frontend/src/styles/index.css`, `frontend/src/styles/learning-library.css`
- `frontend/tests/cbc-practice.spec.ts`
- this report

Do not include the unrelated untracked discovery, next-phase or pilot-readiness documentation. No commit or push was performed.

## 16. Phase 4A-5 and Phase 4C dependencies

Phase 4A-5 remains responsible for controlled live-provider evaluation, educational-quality rubric review, child-safety/privacy acceptance, explicit billing approval and cost observation. My Learning itself does not require a provider call to reopen content and can be evaluated independently with persisted synthetic packages.

No authoritative Phase 4C implementation contract was provided or inspected in this milestone, so detailed Phase 4C scope is not invented. Known integration dependencies are the stable learner-owned directory/detail contracts, preserved assessment lifecycle, PostgreSQL query-plan/index review before scale, and continued released-feedback enforcement.

## 17. Final decision

**GO** for a controlled Phase 4A-4 commit and continued deterministic internal testing.

The acceptance criteria are met: learner-owned persisted lessons can be filtered, paginated, reopened without AI, resumed through the same Practice assessment, submitted immutably, reviewed/released by a parent and revisited with feedback on desktop and mobile. Security boundaries and answer-key isolation are covered, all final automated gates pass, and active SQLite files are unchanged.

This GO does not authorize billable live-provider generation, external pilot deployment, real learner onboarding or PostgreSQL migration. Those remain gated by Phase 4A-5 and later approved deployment work.
