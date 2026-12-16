# Phase 4A-3 — General AI Learning and Practice Implementation

Date: 21 November 2026
Baseline: `e92056f` (`feat(curriculum): complete phase 4a-2 verified catalog`)
Prompt version: `phase4a3-learning-v1`
Decision: **CONDITIONAL GO**

## 1. Implementation summary

Phase 4A-3 adds an authenticated learner journey for generating an educational lesson package and continuing directly into the existing Practice assessment lifecycle. General AI Learning does not require a verified CBC outcome. CBC-Aligned Learning uses the retained Phase 4A-2 catalog where a source-verified hierarchy exists and carries provenance without claiming specialist or official approval.

The implementation reuses:

- OpenAI Responses API integration and its deterministic mock mode;
- Phase 4A-1 question validation, retries, timeouts, quotas, metadata and response limits;
- `AssessmentAttempt` for questions, immutable submission, marking, release and analytics;
- `LearningInteraction` for learner-safe lesson content;
- the existing Practice player, parent assessment review and released-feedback pages.

No new assessment, marking, feedback or analytics engine was introduced. No database migration was required.

## 2. Generation-mode design

### General AI Learning

`generation_mode: "general"` accepts a controlled subject identifier, authenticated profile grade, bounded topic, difficulty, question count, optional plain-language objective and supported language. It does not require or attach CBC provenance. The learner page explicitly states that the content is not presented as officially KICD-approved.

Subject values are resolved server-side from the grade-aware Phase 4A-2 catalog. Unknown identifiers are rejected and no fallback to Mathematics exists. Bible/Christian Religious Education generation is excluded from this milestone.

### CBC-Aligned Learning

`generation_mode: "cbc_aligned"` requires a source-verified strand and sub-strand from the current grade's catalog. An optional source-verified outcome may be supplied. The response records catalog version, identifiers, source and approval status. Current sampled outcomes remain `pending_specialist_review` with `officially_approved: false`.

An unavailable or unverified mapping returns an actionable 409 response recommending General AI Learning or another verified topic.

## 3. API contracts

### `POST /revision/learner/lessons`

Requires an active learner session. The request contains:

- `request_id`;
- `generation_mode`;
- `term`;
- `subject_id`;
- `topic`;
- `difficulty`;
- `question_count`;
- optional `learning_objective`;
- CBC strand, sub-strand and objective identifiers when applicable; and
- `language`.

The response contains learner-safe lesson content, safe question projections and `practice_path`. It never includes expected answers, marking guides, raw prompts, provider credentials or provider diagnostics.

The request ID is reserved on `AssessmentAttempt` before a provider call. Its request fingerprint prevents replay with changed options. A successful identical replay returns the existing package without another provider call. Concurrent/in-progress reuse returns 409.

### `GET /revision/learner/lessons/{assessment_id}`

Returns the owned learner-safe lesson and linked question projection. Existing assessment ownership enforcement conceals other learners' content.

### Reused APIs

- `GET /revision/learner/{assessment_id}` — linked Practice assessment.
- `POST /revision/learner/{assessment_id}/submit` — immutable answer submission.
- Parent assessment mark, review and release endpoints — unchanged.
- `GET /revision/learner/{assessment_id}/feedback` — released results only.
- Existing learner and parent analytics — continue to read the authoritative assessment record.

## 4. Prompt and structured schema

The server-owned `phase4a3-learning-v1` system prompt treats subject, topic and objective as untrusted data. Client input is serialized into a JSON generation-input object and cannot append to system instructions.

The strict Responses API schema requires:

- `lesson_title`;
- `objectives`;
- `explanation`;
- `key_concepts`;
- `worked_examples`, each with title, problem, steps and solution; and
- exactly the requested number of existing text-question objects.

Questions retain the existing server-only `expected_answer` and `marking_guide` fields in `AssessmentAttempt.questions_json`. Lesson responses use the established safe projection containing only question, marks, skill and supported type.

## 5. Quality and safety controls

- Exact grade-aware subject lookup with no default subject.
- Topic normalization and 2–120 character bound.
- Deterministic rejection of common prompt-injection/control phrases.
- Optional objective capped at 240 characters and checked for injected instructions.
- Existing child-safety checks applied to inputs and every generated lesson/question field.
- Strict Pydantic lesson and question schemas with unknown fields rejected.
- Required nonempty explanation, objectives, concepts and worked examples.
- Existing exact question count, sequential IDs, field lengths and response-size limits.
- Existing duplicate/near-duplicate, answer-key leakage and narrow Mathematics contradiction checks.
- Bounded quality retry, SDK transport retry and provider timeout settings.
- Existing hourly/daily assessment-generation quota.
- Safe 400/409/429/503 responses; invalid packages are deleted before becoming ready.
- Prompt/model/version/token/cost metadata rules from Phase 4A-1, with cost emitted only when explicit pricing is configured.

No raw prompt, learner name, provider exception or answer key is stored in `LearningInteraction` or returned to the learner lesson API.

## 6. React learning journey

The authenticated Practice screen now provides explicit mode controls:

1. Choose General AI Learning or CBC-Aligned Learning.
2. Choose the existing backend-authoritative subject.
3. Enter a bounded general topic/objective or select a verified CBC sub-strand.
4. Choose difficulty and supported question count.
5. Generate and open `/learner/learn/{assessment_id}`.
6. Read objectives, explanation, key concepts and worked examples.
7. Select **Start Practice** to enter `/learner/practice/{assessment_id}`.

The established direct **Start Practice Now** path remains available for compatibility. Loading, validation, provider failure, quota, unsupported mapping and session-expiry states use safe learner-facing messages. Desktop and mobile layouts were verified.

React additions use direct typed API methods and a dedicated lesson page; no new global state subscription or duplicate question-player state was added.

## 7. Reused assessment infrastructure

`AssessmentAttempt` remains the only authoritative assessment record. `LearningInteraction` stores the safe explanatory lesson and links to the assessment by `assessment:{id}`. The assessment continues through the existing states and audit events:

`ready → submitted → marking/needs_review → marked → released`

Parent assignments use their unchanged generation contract and were covered by the full regression suite. Historical assessment subjects, assignments, scores and audit rows were not rewritten.

## 8. Tests and results

All provider-dependent tests used deterministic mock AI. No billable call was made.

| Gate | Result |
| --- | --- |
| Backend full regression | **80 passed**, 3 inherited framework deprecation warnings |
| Focused package/Practice/assignment regression | **24 passed** |
| React unit tests | **52 passed across 15 files** |
| TypeScript | Passed |
| Vite production build | Passed; 200 modules transformed |
| Full isolated Playwright | **156 passed, 2 intentionally skipped** |
| New-file Ruff check | Passed |
| `git diff --check` | Passed |
| Changed-scope credential scan | Passed; no matches |
| npm critical threshold | Passed; 2 inherited moderate React Router advisories remain |

Added backend coverage includes general generation without CBC approval, CBC provenance, unknown subjects, unverified mappings, prompt-injection attempts, malformed/duplicate provider output, provider failure cleanup, replay/fingerprint idempotency and answer-key isolation. Existing tests retain quota, assignment, submission, marking, release, feedback and analytics coverage.

Added React coverage includes mode selection, topic input, CBC hierarchy selection, lesson loading/display, safe session expiry/retry and Practice transition. Playwright executes the complete general-learning journey in desktop Chromium and Pixel 5 profiles.

The first full Playwright attempt exposed two test-definition timing/locator problems: typing before options initialization and a non-exact “5 Questions” match that also selected “15 Questions.” The test was corrected to wait for authenticated learner context and use an exact accessible name. The final full run passed; no product regression was involved.

Browser plugin status: not available. Repository Playwright was used as the documented fallback on strict ports `5174/8010`, with no server reuse and a unique generated SQLite database outside `data/`.

## 9. Database preservation

Automated backend and browser tests used temporary SQLite databases. No migration or application test was pointed at the active database.

| Active file | SHA-256 before | SHA-256 after |
| --- | --- | --- |
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `42eb40ce941614771f93cdd749d8000b5616e6517db1a56807c5d5780770c6f2` | `42eb40ce941614771f93cdd749d8000b5616e6517db1a56807c5d5780770c6f2` |

## 10. Known limitations

1. Mock lessons are deterministic and intentionally simple; they do not demonstrate live-provider educational quality.
2. Deterministic validation cannot prove arbitrary semantic correctness. A controlled synthetic live-provider evaluation and human educational rubric remain necessary before live use.
3. Topic injection detection is defense-in-depth, not the sole boundary; structured system/user separation and output validation remain required.
4. Only the existing text question type is supported.
5. Generated lessons do not yet have a separate resumable lesson directory; their linked assessments appear in existing recent Practice/history views.
6. Database-count quotas remain single-database MVP controls rather than distributed production rate limits.
7. The two moderate React Router advisories require a breaking v7 upgrade and are not changed in this feature scope.
8. External onboarding, production child-safety/legal acceptance, live billing approval and PostgreSQL migration remain out of scope.

## 11. Curriculum-alignment integration points

- The Phase 4A-2 catalog and stable identifiers remain intact.
- CBC mode resolves grade → subject → strand → sub-strand → optional outcome on the backend.
- Catalog version and source provenance are attached only for CBC mode.
- General mode has no fabricated or implied KICD provenance.
- Pending outcomes remain explicitly not officially approved.
- Later catalog enrichment can add approved outcomes without changing the lesson or assessment API shape.

## 12. Controlled commit scope

- `README.md`
- `backend/app/routes/revision.py`
- `backend/app/schemas.py`
- `backend/app/services/cbc_curriculum.py`
- `backend/app/services/fallback_service.py`
- `backend/app/services/learning_generation.py`
- `backend/app/services/openai_service.py`
- `backend/app/services/practice_generation.py`
- `tests/test_learning_packages.py`
- `frontend/src/App.tsx`
- `frontend/src/api/client.ts`, `frontend/src/api/types.ts`
- `frontend/src/pages/PracticePage.tsx`
- `frontend/src/pages/LearningLessonPage.tsx` and focused tests
- `frontend/src/styles/index.css`, `frontend/src/styles/learning.css`
- `frontend/tests/cbc-practice.spec.ts`
- this report

Do not include unrelated untracked discovery, next-phase or pilot-readiness files. No Phase 4A-3 commit or push was performed.

## 13. Decision

**CONDITIONAL GO** for a controlled Phase 4A-3 commit and continued deterministic mock/synthetic internal testing.

The milestone acceptance criteria are met in mock mode: learners can generate and read general educational content without CBC approval, enter the existing Practice player, submit through the authoritative assessment workflow, and retain existing parent-controlled marking/release and progress behavior. Content is bounded, validated and answer-safe, and the active database remained unchanged.

**NO GO** for billable production generation, real learner onboarding or external pilot use until controlled live-provider evaluation, educational quality review, safety/privacy acceptance and budget approval are completed.
