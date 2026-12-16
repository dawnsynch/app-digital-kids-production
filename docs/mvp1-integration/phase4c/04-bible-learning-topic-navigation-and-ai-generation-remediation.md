# Phase 4C Bible Learning Topic Navigation and AI Generation Remediation

Date: 2026-11-26

Repository: `digital-kids-learning-platform-ui-backend`

## Decision

**GO for a controlled remediation commit and mock-provider UAT. CONDITIONAL GO for live-provider acceptance.**

The reported navigation, category switching, request-id lifecycle, topic association, and deterministic test-content issues are remediated. Full backend, React, build, security, and isolated browser regressions pass. Live OpenAI acceptance remains conditional on explicit authorization, a configured development credential, and recording the governed manual results. No live provider request was made in this phase.

## Root-cause findings

### View Topics moved to the wrong page position

The click handler updated a conditionally rendered topic panel and immediately scheduled a DOM lookup with `requestAnimationFrame`. The frame could run before React committed the panel, and it targeted a heading by global ID rather than the panel. Smooth scrolling then competed with the page-height change caused by inserting the topic panel above the lower dashboard and history sections.

The page now owns refs for the topic panel and heading. A post-commit effect focuses the heading with `preventScroll`, then scrolls the panel to its start. CSS logical scroll margin accounts for surrounding UI without a fragile pixel offset. Reduced-motion preferences are honored. The topic panel remains immediately below the category grid.

### Categories appeared not to update their topics

The application was not using a shared hardcoded topic list: `selectedCategory` was already derived from the exact stable ID returned by `GET /bible-learning/learner/options`, and the rendered topics came from that category's nested `topics` array. Manual UAT was obscured by the failed scroll position, while generation error, topic, and retry state could survive a category change.

Category selection now:

- stores the authoritative category ID;
- replaces the visible topic list and heading from the selected backend object;
- updates `aria-pressed` selection state;
- clears the previous generation error, topic, and request reservation;
- focuses the newly committed topic heading;
- renders an honest empty state when the authoritative category has no topics.

No fallback to Bible Stories and no fictional topic were introduced.

### AI output appeared static

The complete path was traced from the React button through the typed API client, FastAPI route, curated catalog lookup, shared provider adapter, validation, `AssessmentAttempt` and `LearningInteraction` persistence, lesson detail, and the existing Practice player.

The active development setup used `MOCK_AI_MODE=true`. The provider adapter therefore correctly selected `deterministic-mock`, not OpenAI. The old mock included the selected title but repeated generic lesson and question wording, which made distinct persisted assessments look static. No stale frontend response or wrong assessment lookup was found.

The deterministic mock remains non-random and non-billable, but its lesson, questions, expected answers, marking guide, reflection, and practical example now include the authoritative topic title or approved reference. This makes cross-topic association directly testable without pretending to be live AI. Live mode remains supported by the existing provider adapter when `MOCK_AI_MODE=false` and a valid `OPENAI_API_KEY` are configured.

## Idempotency and assessment linkage

- Every Generate Lesson button activation starts a new intentional operation with a new cryptographically random request ID.
- Only a retry after an uncertain network outcome reuses the original request ID and unchanged signature.
- A retry after a known HTTP validation, quota, conflict, or provider response starts a new request ID.
- Changing category, topic signature, or difficulty clears the previous request reservation.
- A successful generation clears the request reservation and navigates using the returned `assessment_id`.
- Reopening history uses `GET /bible-learning/learner/lessons/{assessment_id}` and does not generate.
- Continuing a quiz uses `/revision/learner/{assessment_id}` for that same linked assessment.
- Backend idempotent replay still requires the same learner and request fingerprint. Conflicting payloads return HTTP 409.

Automated browser evidence created two different topics with different assessment URLs, loaded topic-specific questions from each linked Practice assessment, then reopened the first lesson from history without another generation request.

## Safe generation diagnostics

The backend now emits structured, server-only generation log fields for:

- request ID;
- assessment ID;
- outcome (`accepted`, `rejected`, or `in_progress`);
- replay status;
- provider and model on accepted generation or replay;
- token counts when provider metadata supplies them;
- exception type only for rejected generation.

Provider credentials, raw prompts, learner identity, provider response bodies, answer keys, and internal diagnostics are not logged or added to learner API responses. Existing persisted generation metadata remains authoritative for provider, model, prompt version, catalog version, topic ID, outcome context, and token usage where supplied.

## Category and topic mapping result

The backend catalog remains authoritative and currently returns six categories and ten reviewed technical records for Grades 5–7. Every topic includes its category ID, stable topic ID, approved Scripture references, supported grades, and verification status. FastAPI rejects unknown categories, unknown topics, and category/topic mismatches before assessment persistence.

The React UI consumes the nested catalog as returned. Switching from Bible Stories to Life and Teachings of Jesus was verified to remove David and Goliath from the topic panel and show The Good Samaritan and Jesus Calms the Storm. An empty-category fixture verifies the honest no-topics state without changing the production catalog.

## Question safety and correctness

- Generated learner responses expose only ID, question, marks, skill, and text question type.
- `expected_answer` and `marking_guide` remain stored server-side in the assessment and are excluded from lesson, library, and learner Practice payloads.
- The validator still enforces exactly five supported text questions, uniqueness, safe length, lesson structure, approved references, child-safe text, and no attributed verse quotation.
- The existing submission, parent review, release, learner feedback, and progress workflows were not replaced.
- Cross-learner library and detail access remain denied.

A source scan found no Bible UI use of `dangerouslySetInnerHTML`, provider keys, or answer-key fields. The shared API type file still contains answer-key fields for authorized parent/review workflows; they are not part of the Bible learner response DTO.

## Before and after behavior

| Area | Before | After |
|---|---|---|
| View Topics | Pre-commit global DOM lookup; could miss the panel or settle below it | Ref-based post-commit focus and panel scroll |
| Category switch | Correct catalog object, but stale generation/retry state survived and scroll obscured the result | Exact topic replacement, selected styling, cleared state, focused heading |
| Mock output | Topic title embedded in otherwise highly repetitive text | Deterministic but visibly topic- and reference-specific content |
| New action ID | Reused after any failed call with the same signature | Fresh ID for each intentional action or known failure retry |
| Uncertain retry ID | Reused | Still reused, preserving safe idempotent recovery |
| Existing lesson | Retrieved by assessment ID | Unchanged; no regeneration |
| Existing quiz | Retrieved by linked assessment ID | Unchanged and verified across two assessments |

## Automated verification

All automated AI generation used deterministic mock mode. Playwright used ports `5174/8010`, a new temporary directory, and a disposable SQLite database. The regular browser testing plugin was not available in this environment, so the repository's accepted Playwright harness was used.

| Check | Result |
|---|---|
| Focused Bible backend tests | **12 passed** |
| Full backend regression | **95 passed**, 3 existing deprecation warnings |
| Focused Bible React tests | **5 passed** |
| Full React unit suite | **65 passed** across 19 files |
| TypeScript | **passed** |
| Production build | **passed**, 204 modules transformed |
| Focused remediation Playwright | **2 passed** (desktop Chromium and Pixel 5 profile) |
| Full isolated Playwright | **155 passed, 3 skipped** |
| Production dependency audit | **0 vulnerabilities** in offline available metadata |
| `git diff --check` | **passed** |

The first new browser assertion was intentionally stricter than the asynchronous smooth-scroll timing and the test also tried a full page reload, which correctly loses the in-memory learner session. The final test waits for the actual settled viewport position and navigates through the application, preserving the accepted in-memory authentication contract.

## Desktop and mobile visual checks

The selected Life and Teachings of Jesus panel was captured and visually inspected at desktop Chromium and Pixel 5 profiles. The selected card, category heading, difficulty control, first topic, and generation action are visible in context below the category section. No new horizontal overflow or category/topic mismatch was observed. Mobile sticky navigation remains present and the focused topic panel is reachable without a fixed scroll offset.

Captured evidence:

- `/tmp/digital-kids-bible-remediation-topics-chromium.png`
- `/tmp/digital-kids-bible-remediation-topics-mobile-chrome.png`

## Active database preservation

Immediately before full verification and after all isolated suites, the active database files had identical SHA-256 values:

| File | SHA-256 before and after |
|---|---|
| `data/digital_kids_assistant.db` | `a3ae965a69ccbd6e15e563215f4c805472018983304b606fe7e7ec451137e97d` |
| `data/digital_kids_assistant.db-wal` | `11202a2b5d76a3c56a46e7c41030568c9d6afe74468234b768a894b0a7c9ee87` |
| `data/digital_kids_assistant.db-shm` | `efd1c04eb9a6316271638c155e6ab1acaf0e05bedb3bfeb1cb5e3d4861a4b544` |

These values differ from older reports because manual UAT had already written active application data before this remediation baseline was recorded. This phase did not recover, reset, seed, migrate, or connect automated tests to the active database.

## Manual live-provider acceptance protocol

No billable call has been authorized or made. For a controlled manual evaluation:

1. Put a valid development-only `OPENAI_API_KEY` in the local uncommitted environment and set `MOCK_AI_MODE=false`.
2. Restart FastAPI and confirm `/health` reports the OpenAI mode and expected model. Do not proceed if it still reports mock mode.
3. Sign in as an isolated test learner.
4. Generate David and Goliath; record request ID from safe server logs, assessment ID, provider mode, and model. Confirm lesson and five questions match the topic.
5. Generate Noah and the Ark as a new action. Confirm a different request and assessment ID and topic-specific content.
6. Generate one topic from another approved category and verify the selected category/topic IDs in safe logs and persisted provenance.
7. Reopen the first lesson from My Bible Learning and confirm the log records no new provider generation.
8. Open each linked Practice quiz and confirm its URL and questions use the matching assessment ID.
9. Record token usage only when returned by the provider. Do not claim exactly-once external billing.
10. Return the development service to `MOCK_AI_MODE=true` after the governed evaluation.

Explicit authorization is required before executing this protocol.

## Remaining limitations

- The catalog remains `technical_review_complete_human_review_pending`; this GO does not replace editorial, theological, or safeguarding approval.
- Deterministic mock content is a test fixture, not evidence of live model quality.
- Live provider quality, latency, token use, and cost remain unverified in this phase.
- Scripture continues to use references and labelled paraphrases only; no translation licensing decision was made.
- Existing broader Phase 4C-2 and visual-restoration changes remain uncommitted in the worktree and must be included or sequenced deliberately in a controlled commit.

## Follow-up UAT correction: within-assessment question variety

Manual UAT on assessment 32 exposed that the first topic-specific deterministic mock still produced five prompts whose only meaningful difference was the sequence number. Read-only inspection confirmed `provider=mock`, `model=deterministic-mock`; this was neither stale frontend state nor incorrect assessment linkage.

The mock now emits five distinct tasks: identify the main idea, explain an important detail, interpret a character or spiritual lesson, apply the lesson, and summarise with evidence. Bible validation additionally canonicalizes labels such as `question 1` and rejects a set that becomes duplicate after those labels are removed. Focused verification remains **12 backend tests passed** plus **2 Playwright tests passed** across desktop and mobile. Historical assessment 32 remains unchanged; a newly generated assessment is required to exercise the corrected generator.

## Follow-up UAT correction: mock marking snapshot preservation

Assessment 33 reached the correct parent marking endpoint but returned HTTP 503 twice. Read-only reproduction showed that the deterministic mock marker stripped trailing whitespace from a submitted answer before returning `student_answer`; strict workflow validation correctly rejected that value because it differed from the locked submission snapshot. The mock marker now uses trimmed text only for scoring and empty-answer detection while returning the exact stored answer. Regression coverage includes a submission with trailing whitespace. Focused results: **4 assessment-workflow tests passed** and **12 Bible tests passed**. Assessment 33 remains `marking_failed` and can be retried through the parent UI with a new request ID.

## Controlled commit scope

Remediation-specific files are:

- `backend/app/routes/bible_learning.py`
- `backend/app/services/fallback_service.py`
- `tests/test_bible_learning.py`
- `frontend/src/pages/BibleLearningPage.tsx`
- `frontend/src/pages/BibleLearningPage.test.tsx`
- `frontend/src/styles/bible-learning.css` (topic-panel scroll-margin hunk)
- `frontend/tests/bible-learning.layout.spec.ts`
- `docs/mvp1-integration/phase4c/04-bible-learning-topic-navigation-and-ai-generation-remediation.md`

The worktree also contains the accepted but uncommitted Phase 4C-2 and visual-restoration implementation plus a user-owned `.env.example` change and unrelated documentation. A controlled commit must inspect and stage exact intended paths/hunks, preserve `.env.example`, and exclude unrelated material. No commit or push was performed.
