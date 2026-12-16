# Phase 4C-1 Bible Learning Backend — Implementation and Acceptance

Date: 2026-11-25

Repository: `digital-kids-learning-platform-ui-backend`
Accepted starting commit: `5f36ee654c896448d20e9f6f2861159185a1c174` (`feat(learning): complete phase 4a-4 learning library and resume`)

## Decision

**CONDITIONAL GO** for a controlled Phase 4C-1 backend commit.

The implementation and automated regression baseline are acceptable. The repository must not be committed, shared, or deployed until the pre-existing secret-like value in `.env.example` is removed and the associated provider credential is revoked or rotated. This file was not modified as part of Phase 4C-1. The static React Bible Learning page is not integrated in this backend-only phase.

## Implemented scope

Phase 4C-1 adds a learner-owned, persistent Bible Learning API while reusing the accepted application foundations:

- shared OpenAI Responses API adapter, configured timeout, retry, response-size and token-usage metadata handling;
- existing deterministic mock provider for all tests;
- existing generation quota service;
- existing structured text-question validator and private answer-key storage;
- existing `AssessmentAttempt` quiz/submission/parent marking/review/release workflow;
- existing `LearningInteraction` persistence pattern used by General AI Learning;
- existing authentication, learner ownership and audit event services.

No new AI provider stack, marking engine, database table, migration, CBC mapping, question type, frontend feature, or infrastructure component was introduced.

## Curated Bible catalog

Catalog version: `phase4c1-curated-v1`.

The catalog contains references only; it contains no copyrighted Bible translation text. The reference set received an internal technical consistency check for book/chapter/verse form and topic fit. Its machine-readable status is `technical_review_complete_human_review_pending`; it is not represented as denominational approval, theological certification, human editorial approval, or production readiness.

| Category | Curated topic | Approved reference(s) |
|---|---|---|
| Bible Stories | David and Goliath | 1 Samuel 17:1-58 |
| Bible Stories | Noah and the Ark | Genesis 6:9-22; Genesis 7:1-24; Genesis 8:1-22 |
| Life and Teachings of Jesus | The Good Samaritan | Luke 10:25-37 |
| Life and Teachings of Jesus | Jesus Calms the Storm | Mark 4:35-41 |
| Christian Values | The Lost Sheep | Luke 15:1-7 |
| Christian Values | Fruit of the Spirit | Galatians 5:22-23 |
| Prayer and Spiritual Growth | The Lord's Prayer | Matthew 6:9-13 |
| Character Development | Daniel's Courage | Daniel 6:1-28 |
| Character Development | Zacchaeus Makes Things Right | Luke 19:1-10 |
| Bible Knowledge | Books and Sections of the Bible | Luke 24:44-45 |

All topics are available for the currently supported Grades 5 to 7. Free-form topics and full verse quotations are deliberately deferred: the accuracy and licensing controls in this phase accept only curated topic identifiers and return labelled paraphrases.

## Structured content contract

Each accepted lesson contains:

- lesson title and curated topic;
- one or more catalog-approved Scripture references;
- objectives;
- a labelled Scripture summary/paraphrase;
- story or explanation;
- spiritual or character lessons;
- practical examples;
- non-marked reflection questions;
- five factual text comprehension questions.

Reflection questions are persisted only in lesson content and never enter the assessment question list. Factual comprehension questions reuse the existing private `expected_answer` and `marking_guide` contract. Learner-facing lesson, library and quiz responses project only safe question fields and do not expose answer keys.

## API surface

| Endpoint | Purpose | Authorization |
|---|---|---|
| `GET /bible-learning/learner/options` | Grade-aware curated categories, topics, references and policy | Learner |
| `POST /bible-learning/learner/lessons` | Idempotently generate and persist one structured lesson and quiz | Learner |
| `GET /bible-learning/learner/lessons` | Learner-owned history with category/topic/status filters and cursor pagination | Learner |
| `GET /bible-learning/learner/lessons/{assessment_id}` | Reopen stored lesson without regeneration | Owning learner |
| `GET /revision/learner/{assessment_id}` | Retrieve the existing answer-safe quiz | Owning learner |
| `POST /revision/learner/{assessment_id}/submit` | Submit through the accepted assessment workflow | Owning learner |

Parent marking, review and release continue through the existing assessment workflow. `request_id` plus a canonical request fingerprint provides safe replay and rejects changed-payload reuse. A failed provider or validation attempt deletes the temporary reservation so partial lessons are not retained.

The old `POST /learning/spiritual` contract has no known React caller in the current repository. It remains available for backward compatibility and is now marked deprecated in OpenAPI. It is not used by the Phase 4C-1 persistence, catalog or assessment flow. Retirement or compatibility migration belongs in Phase 4C-2 after caller confirmation.

## Accuracy, safety and governance controls

- only stable catalog category/topic identifiers are accepted;
- category/topic mismatches and unknown identifiers are rejected;
- generated references must exactly match the selected catalog record;
- unexpected embedded Scripture references are rejected;
- quotation-marked generated passages or attributed sayings are rejected across lesson and quiz content;
- prompts explicitly prohibit invented references, attributed quotations, doctrinal certainty, shame, coercion, graphic detail and claims about a child's spiritual worth;
- tradition-sensitive material uses general Christian framing and requests neutral wording where traditions differ;
- the existing child-safety validator runs over all lesson prose and questions;
- malformed structures, duplicate questions, unsafe text, answer leakage, invalid counts and oversized output are rejected;
- only five text comprehension questions are supported;
- configured provider timeouts, provider retries, quality retries, response limits and per-learner quotas are reused;
- metadata records provider/model, prompt and schema versions, catalog version, timestamp, attempt count, outcome, and token/cost data only when supplied/configured;
- raw prompts, learner-sensitive data and provider diagnostics are not persisted or returned.

These controls reduce risk but do not guarantee theological or factual correctness. Human review remains required before expanding topics or using the feature in a pilot.

## Persistence and migration

No migration was required. Migration head remains `20261120_06`.

The lesson body is stored in a learner-owned `LearningInteraction` with `module_name=bible_learning`. Its factual quiz is stored in the linked `AssessmentAttempt` with `subject=Bible Learning`. The existing `term` column is populated with the compatibility value `1`; the API and UI contract do not present Bible Learning as CBC- or term-aligned. Historical CBC assessments, assignments, scores and generation provenance are not rewritten.

## Verification

All tests ran with `MOCK_AI_MODE=true`, an explicit empty `OPENAI_API_KEY`, and the temporary SQLite database created by `tests/conftest.py`. No billable provider call was made.

| Check | Result |
|---|---|
| Phase 4C-1 focused backend tests | **11 passed** |
| Full backend regression | **94 passed**, 3 pre-existing deprecation warnings |
| Python compile check with isolated bytecode cache | **passed** |
| Focused Ruff check for new route/service/test files | **passed** (FastAPI dependency-default and project datetime rules ignored consistently with the repository baseline) |
| Repository-wide Ruff diagnostic | **235 existing/style findings**; not treated as Phase 4C-1 regressions |
| `git diff --check` | **passed** |
| SQLite `PRAGMA integrity_check` | **ok** |
| SQLite foreign-key check | **0 rows / no violations** |
| Alembic heads | `20261120_06 (head)` |

Focused coverage includes catalog lookup, grade/category/topic validity, structured generation, approved-reference enforcement, malformed output, duplicate questions, provider failure, quota enforcement, idempotency, persistence/retrieval without regeneration, answer-key non-exposure, learner isolation, library access and existing quiz submission compatibility. The full suite covers academic Practice, assignments, marking/release and progress regressions.

## Active database preservation

The active SQLite files were hashed before and after tests; hashes remained identical:

| File | SHA-256 before and after |
|---|---|
| `data/digital_kids_assistant.db` | `01f07873bd4ca2dab5105527868766c861f949d3a05f2bfbebe5ba7a96569ace` |
| `data/digital_kids_assistant.db-wal` | `679f03c36fa8caf8dbe0e86270fbe8fe4122d56837523ad7e25b8f3e742dfdbd` |
| `data/digital_kids_assistant.db-shm` | `43a68ebdee161d37616d9dfde4b38a67156b161296dfa0c7417555cc94459a0b` |

Integrity checks used an immutable read-only SQLite URI. No active database migration, reset, seed or write was performed.

## Security findings

1. **Blocking before commit/share/deploy:** `.env.example` contains a pre-existing value matching a provider-secret pattern. Revoke or rotate the credential, replace it with an obvious placeholder, and verify Git history/external exposure. Phase 4C-1 did not read the value into output, use it, or modify the file.
2. The test fixture previously removed `OPENAI_API_KEY`, which allowed pydantic-settings to reload a local `.env` value. It now sets an explicit empty override, closing the automated-test billing risk.
3. Source scanning of backend Python found no `eval`, `exec`, `shell=True`, unsafe pickle load, or unsafe YAML load pattern.
4. Ownership tests confirm parents cannot call learner endpoints and another learner receives no existence disclosure for lesson detail.
5. Provider exception diagnostics are replaced with stable child-safe API errors.

## Known limitations and Phase 4C-2 dependencies

- Connect the existing React Bible Learning screen to the new typed API routes; no React behavior changed in Phase 4C-1.
- Complete human editorial/theological review of every lesson sample before pilot use and define an approved catalog-expansion workflow.
- Decide and document the Bible translation/licensing policy before displaying verse text. Phase 4C-1 displays references and generated paraphrases only.
- Decide whether Bible quiz results should receive a dedicated non-academic progress view. The current assessment workflow can mark/release them, but Phase 4C-1 introduces no Bible-specific analytics surface.
- Migrate or retire the deprecated legacy `/learning/spiritual` endpoint after confirming external callers.
- Add frontend end-to-end coverage only after the Phase 4C-2 UI exists, using isolated services and a temporary database.
- Conduct a non-billable reviewed sample evaluation, then a separately authorized minimal live-provider evaluation under Phase 4A-5 governance before pilot use.

## Exact controlled commit scope

Include only:

- `backend/app/main.py`
- `backend/app/routes/bible_learning.py`
- `backend/app/routes/learning.py`
- `backend/app/schemas.py`
- `backend/app/services/bible_catalog.py`
- `backend/app/services/bible_generation.py`
- `backend/app/services/fallback_service.py`
- `backend/app/services/openai_service.py`
- `tests/conftest.py`
- `tests/test_bible_learning.py`
- `docs/mvp1-integration/phase4c/01-bible-learning-backend-implementation-and-acceptance.md`

Do not include `.env`, `.env.example`, active SQLite files, unrelated untracked discovery reports, or unrelated worktree changes. No commit or push was performed.
