# Digital Kids Learning Platform — UI + Backend

Consolidated Phase 1 repository containing the existing FastAPI MVP and the existing React/Vite interface. This consolidation does **not** add learning features or replace business logic. The Streamlit application remains available as a legacy reference.

## Status

**Phase 3C-1 secure learner assignment APIs are implemented on the accepted Phase 3B foundation.** Authenticated learners can list their own published assignments, read learner-safe details, and atomically start or resume the single assessment generated during parent publication. Phase 3C-2 learner assignment screens remain a separate milestone. See the [Phase 3C-1 implementation summary](docs/mvp1-integration/phase3c/01-phase3c1-implementation-summary.md).

## Repository layout

```text
backend/                       FastAPI application imported from Repository A
tests/                         Existing backend tests
frontend/                      React + TypeScript + Vite app imported from Repository B
  src/api/                     Reusable typed API client and contracts
legacy/streamlit/              Temporary Streamlit UI and its marketing assets
data/                          Local SQLite data (ignored by Git; never reset by scripts)
deployment/                    Existing backup, restore, validation, and Nginx references
docs/                          Architecture, integration, mapping, migration, and baseline reports
compose.yaml                   Docker development stack
docker-compose.server-build.yml Server-side image build
docker-compose.prod.yml        Prebuilt-image deployment definition
Dockerfile.api                 FastAPI image
Dockerfile.legacy-streamlit    Optional legacy UI image
```

## Local development

Prerequisites: Python 3.12+, Node.js 20+ (Node 22 recommended), npm, and optionally Docker.

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-migrations.txt
cd frontend && npm ci && cd ..
```

Run the API and React app in separate terminals:

```bash
# Terminal 1, repository root
source .venv/bin/activate
alembic upgrade head
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2
cd frontend
npm run dev
```

- React: <http://localhost:5173>
- API: <http://localhost:8000>
- API docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

Vite proxies `/api/*` to the API and removes the `/api` prefix. Set `VITE_API_BASE_URL` to an absolute API URL when a proxy is not used. FastAPI CORS allows the Vite and legacy Streamlit local origins by default and can be overridden with `ALLOWED_ORIGINS`.

The default configuration uses mock AI. Set a real `OPENAI_API_KEY` and explicitly disable `MOCK_AI_MODE` only when intended. Never commit `.env`.

After a parent configures a learner PIN and completes the handoff, `/learner/practice` generates learner-scoped work. Drafts stay in memory until the learner confirms final submission, after which they are server-locked. The learner signs out before the parent independently opens `/parent/assessments`, marks, reviews, and releases the result. A reauthenticated learner can then reopen the assessment from Recent Practice to view released feedback.

Authenticated parents land on `/parent/dashboard`. The dashboard loads a single bounded composition endpoint, keeps sibling metrics separate, and links to learner management, assignment management, assessment review, and detailed progress. It does not invent streaks, achievements, learning duration, or assignment counts.

Phase 3B-2 adds `/parent/assignments`, `/parent/assignments/new`, `/parent/assignments/:assignmentId`, and `/parent/assignments/:assignmentId/edit`. These screens use only real assignment APIs, server-authoritative CBC options, versions, and allowed actions. Assignment publication generates a CBC Practice assessment; existing learner-safe assessment retrieval/submission and parent release synchronize the linked assignment lifecycle without copying questions, scores, or feedback into assignment records.

Phase 3C-1 adds learner-only `GET /learner/assignments`, `GET /learner/assignments/{assignment_id}`, and `POST /learner/assignments/{assignment_id}/start`. Identity comes only from the active learner JWT/session. Start and continue reuse the existing linked assessment and `/learner/practice/{assessment_id}` path; they never regenerate questions or introduce server-side unsent-answer drafts. Phase 3C-2 must add the React list/detail/dashboard integration against these APIs.

Apply migrations to a backup-tested environment before using Phase 3B-1:

```bash
alembic upgrade head
```

This reaches revision `20261113_05`, which creates the dedicated assignment and assignment-audit tables. Do not run it against the only copy of a SQLite database; follow the backup/restore procedure linked below.

### Legacy Streamlit reference

```bash
source .venv/bin/activate
streamlit run legacy/streamlit/frontend/streamlit_app.py
```

The reference UI opens at <http://localhost:8501> and talks to the same API.

## Docker development

```bash
cp .env.example .env
docker compose up --build
```

This starts React on port 5173 and FastAPI on port 8000. The existing `./data` directory is bind-mounted at `/app/data`. The API container runs `alembic upgrade head` before Uvicorn, so create and verify a backup first. Compose does not copy, reset, or delete the SQLite database. Do not run `docker compose down -v` when preserving development volumes.

Start the optional Streamlit reference too:

```bash
docker compose --profile legacy up --build
```

For a production-style local build, use `docker compose -f docker-compose.server-build.yml up --build` and open port 8080.

## Verification

```bash
source .venv/bin/activate
APP_ENV=test DATABASE_URL=sqlite:////tmp/digital-kids-test.db \
  JWT_SECRET_KEY=test-only-secret MOCK_AI_MODE=true python -m pytest -q

cd frontend
npm run build
npm run typecheck
npm run test:unit
npm run test:e2e
```

The backend suite uses a forced temporary SQLite database configured before FastAPI imports. Playwright starts FastAPI with a newly generated temporary SQLite path and never reuses an API already listening on port 8000. Set `PYTHON_EXECUTABLE` when the required Python environment is not available as `python3`.

Create and verify a non-overwriting SQLite backup with:

```bash
python3 scripts/sqlite_backup.py \
  --source data/digital_kids_assistant.db \
  --output /safe/backup/location/digital-kids.db
```

## Integration and migration documents

- [Architecture and provenance](docs/architecture-and-provenance.md)
- [API integration plan](docs/api-integration-plan.md)
- [MVP 1 screen mapping](docs/mvp1-screen-matrix.md)
- [Baseline verification report](docs/baseline-verification.md)
- [PostgreSQL migration milestone](docs/postgresql-migration-milestone.md)
- [Phase 0B stabilization and integration readiness](docs/mvp1-integration/01-stabilization-report.md)
- [Backend API contracts](docs/mvp1-integration/02-backend-api-contracts.md)
- [Security and dependency report](docs/mvp1-integration/03-security-and-dependency-report.md)
- [SQLite backup/restore report](docs/mvp1-integration/04-sqlite-backup-restore-report.md)
- [React integration plan](docs/mvp1-integration/05-react-api-integration-plan.md)
- [Implementation backlog](docs/mvp1-integration/06-implementation-backlog.md)
- [CI/CD quality gates](docs/mvp1-integration/07-quality-gates.md)
- [GO / NO-GO assessment](docs/mvp1-integration/08-go-no-go-assessment.md)
- [Phase 1A parent authentication](docs/mvp1-integration/phase1a-parent-authentication.md)
- [Phase 1B learner profiles](docs/mvp1-integration/phase1b-learner-profiles.md)
- [Phase 1C secure learner authentication](docs/mvp1-integration/phase1c-secure-learner-authentication.md)
- [Phase 2A CBC practice integration](docs/mvp1-integration/phase2a-cbc-practice.md)
- [Phase 2B answer submission, parent marking, and feedback](docs/mvp1-integration/phase2b-answer-submission-marking.md)
- [Phase 3A parent dashboard](docs/mvp1-integration/phase3a-parent-dashboard.md)
- [Phase 3B discovery and backend implementation](docs/mvp1-integration/phase3b/)
- [Phase 4A-2 CBC curriculum verification and acceptance](docs/mvp1-integration/phase4a/18-phase4a2-curriculum-verification-and-acceptance.md)
- [Phase 4A-3 general AI learning and Practice](docs/mvp1-integration/phase4a/23-general-ai-learning-and-practice-implementation.md)

- [Phase 2C discovery and implementation documents](docs/mvp1-integration/phase2c/)

Phase 2C preserves the Phase 2B assessment lifecycle. `/learner/dashboard` and `/learner/progress` use token-derived learner analytics; `/parent/progress` requires an explicitly selected owned learner and never combines siblings. The old family summary is retired with HTTP 410, while the deprecated per-student route remains released-score-safe for compatibility.

