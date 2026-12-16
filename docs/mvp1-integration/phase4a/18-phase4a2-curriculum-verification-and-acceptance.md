# Phase 4A-2 — CBC Curriculum Verification and Acceptance

Verification date: 2026-11-20
Repository baseline: `8dc3cf2` (`feat(ai): complete phase 4a-1 generation quality`)
Catalog version: `kicd-2024-phase4a2-v1`
Decision: **CONDITIONAL GO**

## Executive outcome

Phase 4A-2 replaces the flat, unattributed curriculum options with a versioned and source-attributed catalog. Grades 5 and 6 Mathematics now have KICD-verified strand and sub-strand hierarchies. Grade 7 Mathematics has a KICD-official adapted-design verification source and is therefore classified as partially verified until the general design is reviewed directly. The other learning areas have verified subject names where KICD directories support them, but their existing broad strands remain explicitly unverified.

The implementation does not rewrite historical assessment or assignment data. Existing legacy labels remain accepted as a compatibility boundary, while new UI options present the verified Mathematics hierarchy. No objective is enabled for AI generation: the sampled source outcomes are recorded with stable identifiers but remain disabled pending named CBC specialist approval.

## Preconditions and baseline

- Phase 4A-1 is committed at `8dc3cf2`.
- Migration `20261120_06` is present and tracked at that commit.
- Phase 4A-1's shared generator and validation pipeline is retained.
- No migration is required for Phase 4A-2. Existing `curriculum_catalog_version` and `curriculum_objective_id` columns are sufficient for later approved-objective snapshots.
- The active SQLite files were hashed before implementation and were never passed to automated tests.

## Authoritative KICD sources

| Ref | Official source | Version/date | Scope used | Relevant section |
| --- | --- | --- | --- | --- |
| K1 | [Upper Primary Curriculum Designs](https://kicd.ac.ke/cbc-materials/curriculum-designs/upper-primary-designs/) | Accessed 2026-11-20 | Grade 5/6 subject names and official documents | Grade 5 and Grade 6 directories |
| K2 | [Junior School Curriculum Designs](https://kicd.ac.ke/cbc-materials/curriculum-designs/junior-school-designs/) | Accessed 2026-11-20 | Grade 7 subject names and general Mathematics document link | Grade 7 directory |
| K3 | [Mathematics Grade 5](https://kicd.ac.ke/wp-content/uploads/2024/10/Grade-5-Mathematics.pdf) | Revised 2024; ISBN 978-9914-724-48-6 | Mathematics hierarchy and sampled Whole Numbers outcome | Summary, p. xii; Whole Numbers, p. 13 |
| K4 | [Mathematics Grade 6](https://kicd.ac.ke/wp-content/uploads/2024/10/Grade-6-Mathematics-Revised.pdf) | Revised 2024; ISBN 978-9914-724-87-5 | Mathematics hierarchy and sampled Whole Numbers outcome | Summary, p. xii; Whole Numbers, p. 13 |
| K5 | [Grade 7 Mathematics—physical impairment adaptation](https://kicd.ac.ke/wp-content/uploads/2024/09/GRADE-7-MATHEMTICS.pdf) | First published 2022 | Corroborating official KICD hierarchy and sampled outcome | Curriculum structure; Whole Numbers, p. 1 |
| K6 | [Grade 7 general Mathematics preview](https://drive.google.com/file/d/12Vb6W1_Vzn9BEH2MsM2WmUwWL5OKoucK/preview) | KICD directory title: revised July 2024 | Document identity only | Direct PDF content was not retrievable in this environment |

K6 did not expose downloadable document content during verification. No mapping was inferred from that inaccessible file. Grade 7 is consequently not given the same verification status as Grades 5 and 6.

## Current inventory and complete legacy coverage matrix

Before Phase 4A-2, the application had 25 grade/subject records and 106 grade/subject/strand combinations. Terms (1–3), difficulty, and question count are application workflow settings; they are not represented as KICD curriculum facts. Every row below is available in React and accepted by the existing generator. `Legacy/unverified` means the strand list has no official provenance and must not be described as KICD-verified.

| Grade | Stable ID | API label (official label if different) | Existing broad strands | Count | Verification / generation / tests |
| --- | --- | --- | --- | ---: | --- |
| 5 | mathematics | Mathematics | Numbers; Fractions; Decimals; Measurement; Geometry; Algebra | 6 | Replaced in options by verified hierarchy; legacy accepted; direct Practice/assignment tests |
| 5 | english | English | Listening and Speaking; Reading; Grammar; Writing | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 5 | kiswahili | Kiswahili | Kusikiliza na Kuzungumza; Kusoma; Sarufi; Kuandika | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 5 | science-and-technology | Science and Technology | Living Things; Environment; Matter; Force and Energy; Technology | 5 | Subject name verified; strands legacy/unverified; generic route tests |
| 5 | social-studies | Social Studies | People and Population; Resources; Governance; Citizenship | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 5 | christian-religious-education | CRE (Christian Religious Education) | Creation; Bible Stories; Christian Values; Prayer | 4 | Official expanded name verified; strands legacy/unverified; generic route tests |
| 5 | agriculture | Agriculture and Nutrition (Agriculture) | Crop Production; Animal Production; Nutrition; Environment | 4 | Label mismatch; partially verified; legacy generation only |
| 5 | creative-arts | Creative Arts | Visual Arts; Music; Movement | 3 | Subject name verified; strands legacy/unverified; generic route tests |
| 6 | mathematics | Mathematics | Numbers; Fractions; Decimals; Measurement; Geometry; Algebra | 6 | Replaced in options by verified hierarchy; legacy accepted; direct Practice/assignment tests |
| 6 | english | English | Listening and Speaking; Reading; Grammar; Writing | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 6 | kiswahili | Kiswahili | Kusikiliza na Kuzungumza; Kusoma; Sarufi; Kuandika | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 6 | science-and-technology | Science and Technology | Living Things; Environment; Matter; Force and Energy; Technology | 5 | Subject name verified; strands legacy/unverified; generic route tests |
| 6 | social-studies | Social Studies | People and Population; Resources; Governance; Citizenship | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 6 | christian-religious-education | CRE (Christian Religious Education) | Creation; Bible Stories; Christian Values; Prayer | 4 | Official expanded name verified; strands legacy/unverified; generic route tests |
| 6 | agriculture | Agriculture and Nutrition (Agriculture) | Crop Production; Animal Production; Nutrition; Environment | 4 | Label mismatch; partially verified; legacy generation only |
| 6 | creative-arts | Creative Arts | Visual Arts; Music; Movement | 3 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | mathematics | Mathematics | Numbers; Fractions; Decimals; Measurement; Geometry; Algebra | 6 | Official adapted-source hierarchy; partially verified; legacy accepted; direct tests |
| 7 | english | English | Listening and Speaking; Reading; Grammar; Writing | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | kiswahili | Kiswahili | Kusikiliza na Kuzungumza; Kusoma; Sarufi; Kuandika | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | integrated-science | Integrated Science | Living Things; Matter; Force and Energy; Environment | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | social-studies | Social Studies | People and Population; Resources; Governance; Citizenship | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | christian-religious-education | CRE (Christian Religious Education) | Creation; Bible Stories; Christian Values; Prayer | 4 | Official expanded name verified; strands legacy/unverified; generic route tests |
| 7 | agriculture | Agriculture and Nutrition (Agriculture) | Crop Production; Animal Production; Nutrition; Environment | 4 | Label mismatch; partially verified; legacy generation only |
| 7 | pre-technical-studies | Pre-Technical Studies | Tools and Safety; Materials; Design; Digital Technology | 4 | Subject name verified; strands legacy/unverified; generic route tests |
| 7 | creative-arts-and-sports | Creative Arts and Sports | Visual Arts; Music; Physical Education; Sports | 4 | Subject name verified; strands legacy/unverified; generic route tests |

## Verified Mathematics matrix

| Grade | Verified strand | Verified sub-strands | Outcome coverage | React | AI generation |
| --- | --- | --- | --- | --- | --- |
| 5 | Numbers | Whole Numbers; Addition; Subtraction; Multiplication; Division; Fractions; Decimals; Simple Equations | One sampled Whole Numbers outcome, disabled | Available | Existing text generator at strand level; objective disabled |
| 5 | Measurement | Length; Area; Volume; Capacity; Mass; Time; Money | Not transcribed | Available | Existing text generator at strand level |
| 5 | Geometry | Lines; Angles; Three Dimension (3-D) Objects | Not transcribed | Available | Existing text generator at strand level |
| 5 | Data Handling | Data Representation | Not transcribed | Available | Existing text generator at strand level |
| 6 | Numbers | Whole Numbers; Multiplication; Division; Fractions; Decimals; Inequalities | One sampled Whole Numbers outcome, disabled | Available | Existing text generator at strand level; objective disabled |
| 6 | Measurement | Length; Area; Capacity; Mass; Time; Money | Not transcribed | Available | Existing text generator at strand level |
| 6 | Geometry | Lines; Angles; 3-D Objects | Not transcribed | Available | Existing text generator at strand level |
| 6 | Data Handling | Bar Graphs | Not transcribed | Available | Existing text generator at strand level |
| 7 | Numbers | Whole Numbers; Factors; Fractions; Decimals; Squares and Square Roots | One sampled Whole Numbers outcome, disabled | Available | Existing text generator at strand level; objective disabled |
| 7 | Algebra | Algebraic Expressions; Linear Equations; Linear Inequalities | Not transcribed | Available | Existing text generator at strand level |
| 7 | Measurements | Pythagorean Relationship; Length; Area; Volume and Capacity; Time Distance and Speed; Temperature; Money | Not transcribed | Available | Existing text generator at strand level |
| 7 | Geometry | Angles; Geometrical Constructions | Not transcribed | Available | Existing text generator at strand level |
| 7 | Data Handling and Probability | Data Handling | Not transcribed | Available | Existing text generator at strand level |

This is 13 strand and 53 sub-strand records. React receives `strands` for the existing controls plus `strand_options` for the verified hierarchy. No new question type or generation engine was introduced.

## Differences from the previous configuration

- `Fractions` and `Decimals` are sub-strands under `Numbers`, not top-level Mathematics strands.
- Grade 5/6 `Algebra` was not a top-level strand; `Simple Equations` (Grade 5) and `Inequalities` (Grade 6) appear under `Numbers`.
- `Data Handling` was missing from Grade 5/6.
- Grade 7 uses `Measurements` and `Data Handling and Probability`; the former singular `Measurement` remains compatibility-only.
- `CRE` is retained as the API label, with official name `Christian Religious Education`.
- KICD directories use `Agriculture` while the application uses `Agriculture and Nutrition`; these records are classified partially verified rather than silently renamed.
- Existing term choices were workflow configuration, not verified curriculum placement; no official term attribution is claimed.

## Implemented catalog controls

- Stable identifiers for subjects, strands, sub-strands, and sampled objectives.
- Grade-aware lookup and exact subject/strand validation; no Mathematics fallback.
- Source title, URL, version, and verification date in API options.
- Explicit verification and generation-mode flags.
- Catalog-startup integrity checks for unique identifiers, required provenance, and specialist approval before objective generation can be enabled.
- Objective-generation guard returns HTTP 409 for a verified-but-unapproved objective.
- New attempts record `kicd-2024-phase4a2-v1`; historical catalog versions and subject strings remain unchanged.
- Legacy broad requests remain valid for API/backward compatibility but are not returned as verified Mathematics top-level options.

No database tables or migrations were added. No historical assessment, assignment, score, ownership, marking, release, analytics, or generation-provenance record was rewritten.

## Subject readiness

| Classification | Learning areas |
| --- | --- |
| Verified and usable at hierarchy level | Mathematics Grades 5–6 |
| Partially verified | Mathematics Grade 7; Agriculture label Grades 5–7 |
| Subject name verified, strand content unverified | English, Kiswahili, Science and Technology, Integrated Science, Social Studies, Christian Religious Education, Creative Arts, Pre-Technical Studies, Creative Arts and Sports |
| Unsupported for verified subject-specific implementation | Every non-Mathematics strand/outcome until its KICD design is reviewed |

“Usable” does not mean objectives are approved for generation. The existing broad text-question workflow remains available, but subject-specific Phase 4A-3 generation must wait for outcome review.

## Automated verification

Final verification results are recorded here after the complete isolated suite:

- Targeted backend catalog/Practice/assignment tests: **22 passed**.
- Backend full regression: **72 passed**, with 3 inherited framework deprecation warnings.
- React unit tests: **48 passed across 13 files**.
- TypeScript: **passed**.
- Production build: **passed**; 199 modules transformed.
- Isolated Playwright on `5174/8010`: **154 passed, 2 intentionally skipped** across desktop Chromium and Pixel 5.
- `git diff --check`: **passed**.
- New catalog/test Ruff check: **passed**. Repository-wide Ruff remains a baseline backlog of 237 findings; no broad cleanup was attempted.
- Changed-scope credential pattern scan: **passed**, no matches.
- npm critical audit threshold: **passed**; 2 inherited moderate React Router advisories remain and require a breaking v7 upgrade.

The added tests cover catalog provenance, stable hierarchy, grade-aware options, unknown subject/invalid combination rejection, explicit legacy compatibility, missing source rejection, disabled objectives, existing Practice compatibility, parent assignment compatibility, and catalog-version persistence. Existing suites retain generation idempotency, ownership, assignment publication, learner workflow, marking, release, and analytics coverage.

## Security and data integrity

- Curriculum selection remains server-authoritative and grade-scoped.
- Unknown identifiers receive deterministic 400 responses; unapproved objectives receive 409.
- The options contract includes public KICD provenance only—no learner data, provider diagnostics, prompts, or answer keys.
- Authentication, ownership, idempotency, concurrency, marking, release, and analytics code paths were not relaxed.
- Automated tests use test fixtures/temporary databases and mock AI. No billable provider request is permitted.

Active database preservation hashes:

| File | SHA-256 before | SHA-256 after |
| --- | --- | --- |
| `data/digital_kids_assistant.db` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` | `dac7e2820c4b3fc5ac5cbf7c16a7b16843fbd17a03027b593c465c517d3dfe7f` |
| `data/digital_kids_assistant.db-wal` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` | `beab323cbb830c9bb614cf55fcbc2a681a5e2704f0ee6942b6d4f700c258a80e` |
| `data/digital_kids_assistant.db-shm` | `75ce086f2d7c565cdc107612a306815ecf50f8d1300dd23e995c3b0402100c34` | `42eb40ce941614771f93cdd749d8000b5616e6517db1a56807c5d5780770c6f2` |

The main database and WAL are byte-identical. A final `sqlite3 -readonly` integrity query returned `ok` and no foreign-key rows, but opening the WAL database updated SQLite's transient shared-memory coordination file. The desktop host process also held the database and sidecars open at that time. The `-shm` file contains WAL-index/locking state rather than application records; it was not deleted, replaced, reset, or manually reconstructed. This sidecar-only hash change is recorded as an operational limitation instead of being concealed.

## Phase 4A-3 dependencies

1. Named CBC curriculum specialist approval with reviewer, date, source/version, decision, and notes.
2. Direct review of the Grade 7 general Mathematics revised 2024 design; do not promote the adapted-source record before this.
3. Full objective transcription/review for the selected Mathematics grade and strand.
4. Subject-specific question specifications and deterministic evaluation fixtures tied to approved objective IDs.
5. Separate KICD source review before enabling any non-Mathematics learning area.

## Controlled commit scope

- `backend/app/services/cbc_curriculum.py`
- `backend/app/services/practice_generation.py`
- `backend/app/schemas.py`
- `tests/test_cbc_curriculum_catalog.py`
- affected backend regression assertions
- `frontend/src/api/types.ts`
- affected React/Playwright fixtures and selectors
- `README.md`
- this acceptance report

Do not include unrelated untracked discovery or pilot-readiness documents unless separately reviewed.

## Decision

**CONDITIONAL GO** for controlled commit and continued mock/test operation of the Mathematics-first catalog.

**NO GO** for objective-level generation, non-Mathematics verified coverage, external pilot use, or Phase 4A-3 subject-specific claims until the dependencies above are satisfied. No automatic commit or Phase 4A-3 work is authorized by this report.
