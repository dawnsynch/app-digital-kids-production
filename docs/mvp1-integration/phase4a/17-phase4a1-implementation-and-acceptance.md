# Phase 4A-1 implementation and acceptance

Date: 20 November 2026

## Recommendation

**GO for a controlled Phase 4A-1 commit and continued mock/synthetic internal testing.** The shared generation boundary, deterministic quality controls, bounded usage, additive provenance, legacy compatibility and explicit frontend subject mapping are implemented and the required regression gates pass.

This is not approval for live learner data, billable-provider evaluation, external pilot onboarding, PostgreSQL cutover or Phase 4A-2 feature expansion. Those remain separately gated.

## Implemented changes

### One trusted generation boundary

`backend/app/services/practice_generation.py` is now the single orchestration and validation boundary for:

- learner self-directed CBC Practice;
- parent assignment publication; and
- legacy parent `POST /revision/generate` generation.

The provider adapter in `openai_service.py` supplies a structured payload plus non-sensitive provider/model/token metadata. Existing assignment publication reservations, replay behavior, optimistic versions and concurrency controls remain unchanged. Route-level compatibility conversion is retained for existing deterministic test doubles.

### Legacy endpoint treatment

`POST /revision/generate` was not removed because the retained Streamlit application calls it, and the typed React client still exposes its method even though the current React pages do not call it. It now uses the shared curriculum and output validator and the same hourly/daily learner budget checks.

The legacy 1–10 question-count contract is preserved explicitly. Current learner Practice and parent assignment publishing remain restricted to the approved 5/10 choices. The legacy endpoint still has no client idempotency key; it is therefore compatible but deprecated for new callers and does not claim exactly-once generation or billing.

### Subject and curriculum validation

- Every generation route validates grade, term, exact canonical subject, exact subject/strand pairing, difficulty and its route-specific question count before the provider is called.
- Unknown or display-only subject labels no longer fall back to Mathematics.
- Subject cards now send stable UI identifiers. `subjectMapping.ts` resolves these identifiers to exact grade-specific backend values, including `Science and Technology` versus `Integrated Science` and `Creative Arts` versus `Creative Arts and Sports`.
- Explicit invalid or grade-incompatible subject links render an error and disable generation. The first backend option is selected only when no subject was requested.

The current CBC catalog remains the accepted MVP catalog; Phase 4A-1 did not claim or add unverified coverage.

### Deterministic quality safeguards

Accepted generated questions must have:

- exactly the requested count and sequential unique integer IDs;
- only the existing text-question fields and no unknown question format fields;
- nonempty question, answer key, marking guide and skill fields;
- marks from 1 through 5;
- configured per-field and total serialized-size bounds;
- child-safe content in all generated text fields;
- no exact or conservatively detected near-duplicate questions;
- no question text repeated as its answer key; and
- no contradictory answer for the narrow, deterministic simple-arithmetic pattern the validator can prove.

Malformed structures, unsupported formats, invalid counts/IDs, unsafe content, duplicates, oversized responses and provable contradictions are rejected before persistence. Existing question rendering, submission, marking and safe learner projection contracts are unchanged. Answer keys and marking guides remain absent from learner responses.

Quality validation may retry once by default. Provider/network exceptions are not quality-retried by this layer; OpenAI SDK transport retries remain separately bounded at two by default. The provider timeout remains 60 seconds by default. No exactly-once external billing claim is made.

### Metadata and usage controls

Migration `20261120_06` additively introduces nullable, PostgreSQL-portable fields on `assessment_attempts`:

- `question_schema_version`;
- `curriculum_catalog_version`;
- `curriculum_objective_id` (reserved for Phase 4A-2);
- `generation_metadata_json`;
- `quality_status`; and
- `generated_at`.

Accepted generations record schema/catalog/generator version, provider class, model identifier, timestamp, outcome, attempt count and token usage when supplied. Assignment audit failures record a bounded category, not raw provider diagnostics. Raw prompts, learner answers, API keys, request bodies and provider error diagnostics are not stored in generation metadata.

Cost is calculated only when both explicit per-million-token input and output prices are configured. No price is hard-coded. Hourly limits now have a daily companion limit. These database-count quotas are suitable for the current single-database MVP but are not distributed production rate limits.

The migration was tested only on a disposable SQLite database. It was not applied to the active database.

## Automated verification

All provider-dependent tests used deterministic mock AI. No billable provider call was made.

| Gate | Result |
|---|---|
| Backend full regression | **66 passed**, 3 inherited framework deprecation warnings |
| Final focused generation/Practice regression | **15 passed** |
| React unit suite | **48 passed across 13 files** |
| TypeScript | Passed |
| Vite production build | Passed; 199 modules transformed |
| Full isolated Playwright | **154 passed, 2 intentionally skipped** |
| Disposable migration to Alembic head | Passed at `20261120_06` |
| Disposable SQLite integrity / foreign keys | `ok` / 0 violations |
| `git diff --check` | Passed |
| Changed-diff credential pattern scan | Passed; no matches |
| npm high/critical audit threshold | Passed; 2 inherited moderate React Router advisories remain |

New deterministic coverage includes invalid curriculum combinations, unknown subjects, duplicate questions, malformed output, unsupported extra question formats, empty answer keys, invalid IDs, response-size limits, answer-key leakage, arithmetic contradiction, bounded quality retry and provider timeout behavior. Existing regressions cover assignment generation/replay/concurrency, learner safe projection, Practice compatibility, submission, marking/release, feedback and progress.

Repository Playwright was used because the Browser plugin was unavailable. It used strict dedicated ports `5174/8010`, mock AI, no server reuse and a unique temporary SQLite database outside `data/`, exercising desktop Chromium and Pixel 5 profiles.

## Security findings

- Provider exceptions remain server-side; clients receive stable safe errors.
- Generated child-facing and answer-key text passes the existing child-safety deny-list before persistence.
- Learner API responses continue to omit answer keys and marking guides.
- Parent/learner authorization and object-ownership dependencies were not weakened.
- Publication idempotency and reservation behavior remain intact; an external provider charge cannot be claimed exactly once.
- No prompt or provider diagnostic is stored in the new metadata.
- The two moderate React Router advisories require a breaking React Router 7 upgrade and were not changed in this scoped phase. No high/critical npm finding was reported.

## Active database preservation

Hashes were identical before and after implementation and verification:

| File | SHA-256 |
|---|---|
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `75ce086f2d7c565cdc107612a306815ecf50f8d1300dd23e995c3b0402100c34` |

No active record was read through a mutating application flow, reset, migrated or replaced.

## Known limitations and Phase 4A-2 dependencies

1. The current in-code CBC subject/strand catalog is still a limited MVP catalog. Phase 4A-2 must introduce the approved versioned curriculum/objective model before claiming expanded CBC fidelity.
2. Only the existing text question contract is supported. Unsupported types are rejected rather than rendered or marked.
3. Deterministic semantic validation is intentionally narrow; it does not prove the correctness of arbitrary curriculum answers.
4. Database-count quotas are not distributed, reservation-backed provider budgets and do not cover every unrelated AI module.
5. The legacy endpoint remains non-idempotent and should receive no new caller.
6. Provider pricing and cost estimates remain disabled until explicit reviewed prices are configured.
7. Live synthetic provider evaluation, human rubric scoring, calibrated safety evaluation and budget approval remain future controlled gates.
8. PostgreSQL migration, operational hardening, child privacy/legal acceptance and external pilot approval remain out of scope and blocked by the previously documented Phase 3D gates.

## Controlled commit scope

The intended Phase 4A-1 commit is limited to:

- `.env.example`;
- `backend/app/config.py`, `models.py`;
- `backend/app/routes/revision.py`, `routes/assignments.py`;
- `backend/app/services/cbc_curriculum.py`, `fallback_service.py`, `openai_service.py`, `practice_generation.py`;
- `migrations/versions/20261120_06_phase4a1_generation_quality.py`;
- `frontend/src/components/subjects/SubjectCard.tsx`;
- `frontend/src/pages/PracticePage.tsx`;
- `frontend/src/subjects/subjectMapping.ts` and its unit test;
- `tests/test_generation_quality.py`, `tests/test_learner_practice.py`; and
- this acceptance report.

Pre-existing untracked discovery and pilot-readiness directories are not automatically part of that commit. No commit or push was performed.
