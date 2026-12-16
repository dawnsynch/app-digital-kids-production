# Phase 3C-1 test results and regressions

Date: 20 November 2026

## Isolation

`tests/conftest.py` configures `APP_ENV=test`, mock AI, and a newly generated temporary SQLite directory before application modules import. Every test clears only that isolated DB/WAL/SHM set. The active repository database was never supplied to pytest.

## Results

| Gate | Result |
|---|---|
| Pre-change backend baseline | 48 passed; 3 inherited deprecation warnings |
| Focused Phase 3C-1 backend tests | 7 passed; 3 inherited warnings |
| Full backend regression | 55 passed; 3 inherited warnings |
| React unit regression | 35 passed across 9 files |
| TypeScript | Passed |
| Vite production build | Passed; 195 modules transformed |
| API Docker image build | Passed; image `digital-kids-phase3c1-api-check` (`sha256:7baabeae964b...`) |
| OpenAPI contract validation | Passed; 68 paths and all learner assignment schemas present |
| Ruff targeted check | Passed with established FastAPI `B008` and existing `timezone.utc` `UP017` conventions ignored |
| Changed-file credential scan | Passed; no private-key, OpenAI-key, or GitHub-token pattern detected |
| `git diff --check` | Passed |

## Phase 3C-1 coverage

The focused suite verifies authentication, wrong role, expired JWT, wrong audience, expired/revoked session, empty and multiple lists, draft/cancelled visibility, sibling/cross-family isolation, status/subject/due filters, stable cursor pagination, overdue calculation, safe detail fields, missing/mismatched links, single and concurrent start, action-key replay, no duplicate attempt/audit, no question/answer reset, late start, cancelled assessment bypass, submitted/completed start rejection, submission replay, parent marking/review/release, feedback, progress inclusion once, and standalone Practice regression.

## Baseline failure classification

One first full-suite run produced 54 passes and one failure in the pre-existing token-tampering test. The test changed only the final Base64URL character, which can modify unused padding bits while decoding to the same signature bytes. The test was strengthened to mutate the first signature character. The focused security rerun and subsequent full suite passed. No authentication implementation change was required.

## Playwright

Playwright was not rerun for Phase 3C-1. This milestone adds no React learner assignment screen, and Phase 3C-2/3 browser journeys are explicitly out of scope. The existing Playwright config remains isolated on dedicated ports with a generated temporary DB and active-path guard.

## Active database preservation

The final hashes match the recorded pre-change hashes byte-for-byte:

| File | SHA-256 before and after |
|---|---|
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `75ce086f2d7c565cdc107612a306815ecf50f8d1300dd23e995c3b0402100c34` |

A copied read-only post-test snapshot at `/tmp/digital-kids-phase3c1-post.kMj7C5/active.db` reported 31 users, 14 students, 25 assessment attempts, 11 learning interactions, Alembic `20261113_05`, integrity `ok`, and zero foreign-key violations. Automated tests were not connected to the active database.

## Existing warnings

- FastAPI startup `on_event` deprecation.
- Starlette TestClient/httpx bridge deprecation.
- Two moderate React Router advisories documented in Phase 3B-2.
