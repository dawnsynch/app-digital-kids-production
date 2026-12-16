# Phase 4C-2 Bible Learning Original Design Restoration

Date: 2026-11-25

Repository: `digital-kids-learning-platform-ui-backend`

Functional baseline: Phase 4C-2 implementation on top of commit `42b31e7a338d010136840f8207849d3ee8917535`

Visual source of truth: `frontend/screen_designs/Digital Kids Bible Learning Dashboard (1).png`

## Decision

**GO for a controlled visual-restoration commit.**

The Bible Learning home now restores the approved dashboard hierarchy, illustrated card system, three-column desktop catalog, lower dashboard row and compact mobile discovery pattern while preserving the accepted backend-driven generation, lesson, Practice and history workflows. No unsupported learning feature or fabricated gamification value was introduced.

Pilot readiness remains conditional on the existing Phase 4C human editorial/theological review, Scripture licensing decision and governed provider evaluation.

## Original-versus-current comparison

The original approved design presents one compact illustrated dashboard: banner; Continue Learning and Verse of the Day; six category cards; recommendation, practice and progress cards; then mobile equivalents. The first Phase 4C-2 integration placed independent welcome, catalog, topic and history sections directly inside a three-column page grid. That caused narrow columns, stretched cards, overlapping artwork and a loss of the original dashboard hierarchy.

The restored screen now matches the reference in these concrete areas:

| Comparison point | Original reference | Restored implementation |
|---|---|---|
| Page hierarchy | Banner, continue/verse row, catalog, lower cards | Same order, with saved history appended as required |
| Continue card | Large blue illustrated David card | Same proportion and artwork; real lesson/status/actions only |
| Daily Scripture card | Compact cream card with book artwork | Same visual role; safe reference-only content |
| Catalog | Six balanced cards in three desktop columns | Six authoritative backend categories, real topic counts and dedicated illustration regions |
| Lower dashboard | Recommendation, practice and progress | Restored three-card row using supported catalog and loaded-library data |
| Mobile | Compact header, prominent learning cards and category discovery | Compact header, stacked continue/verse cards and horizontally scrollable category rail |
| Palette and geometry | Navy, blue, gold, cream, rounded cards, restrained shadows | Restored with scoped Bible Learning CSS and repository assets |

The restored desktop capture at 1600 × 900 and mobile capture at 393 × 851 were inspected directly against the original image. No material hierarchy, overlap, clipping or color-system mismatch remains. The implementation intentionally excludes unsupported mockup metrics rather than matching inaccurate visible values.

## Root causes of the visual regression

1. The `.bible` root had been converted into a three-column grid while the new functional page rendered unrelated sections as direct grid children. This forced welcome, category and topic sections into narrow sibling columns.
2. The original dashboard components and assets remained in the repository but were disconnected from API-backed state.
3. Static original components embedded mockup-only progress, duration, points, lesson sequence, verse text, repetitions, streaks and achievements; they could not be reused unchanged.
4. Category art used absolute positioning against variable-height functional cards, allowing text, controls and illustrations to compete for the same space.
5. Responsive rules from the original static page and the Phase 4C-2 functional layer overlapped without a single restored page container.

## Restored sections

### Bible Learning banner

The approved gold-to-cream banner, book icon and child-reading illustration are restored using the existing `BibleHeroSection` and repository artwork. The learner shell, header and sidebar remain unchanged.

### Continue Bible Learning

The prominent illustrated card is restored with natural height and separate content/media regions. It uses the newest real library item when one exists:

- lesson title;
- category and topic;
- assessment status;
- curated references;
- backend `allowed_actions` for Open Lesson, Continue Quiz, View Submission or View Feedback.

For an empty library, it presents a truthful Start Bible Learning state. No completion percentage, duration, lesson sequence or point value is displayed. The existing David asset contains mockup text at its left edge, so the media crop intentionally excludes that portion.

### Verse of the Day

The cream daily card and open-Bible illustration are restored. Phase 4C-1 permits curated references and labelled paraphrases but does not license displayed verse text or implement daily generation, repetition, audio or saving. The card therefore uses a deterministic reference from the backend catalog and explicitly labels it `Reference only`.

### Explore Bible Learning

The original three-column desktop pattern is restored. All six backend categories remain available:

- Bible Stories;
- Life and Teachings of Jesus;
- Christian Values;
- Prayer and Spiritual Growth;
- Character Development;
- Bible Knowledge.

Names, descriptions and topic counts come from the API. Artwork and icons are presentation mappings only. Each card has separate content and media regions, so images cannot overlap descriptions, counts or actions.

### Topic selection

Topic selection remains a dedicated functional section that appears after the learner chooses a category. It retains:

- authoritative topic and reference data;
- difficulty selection;
- generation action;
- stable idempotency request ID;
- validation, quota, session, provider and uncertain-outcome retry states.

Hiding the section until category selection keeps the default dashboard compact without removing any Phase 4C-2 functionality.

### Lower dashboard

- **Recommended for You:** uses an explicit curated catalog topic. It does not claim behavioral personalization.
- **Put It Into Practice:** links to an existing Christian Values topic and states that reflection is private and unscored. It does not create completion tracking.
- **My Bible Learning Progress:** summarizes only the currently loaded saved lessons, quiz-ready items and released-feedback items. It labels the scope and does not fabricate lifetime totals.

### Saved Bible Lessons

The learner-owned history remains an additional section below the original dashboard composition with status filters, cursor pagination, lesson reopening, quiz continuation, submission review and released feedback.

## Preserved functional implementation

The restoration preserves learner authentication and ownership isolation, authoritative catalog loading, AI lesson generation, idempotent retry handling, stored lesson detail, private reflections, answer-safe questions, existing Practice navigation, parent marking/release, released feedback and cursor pagination. No backend route, generation engine, database model or marking behavior changed.

## Unsupported mockup features

The following original visual values are deliberately not implemented because the backend does not provide authoritative data:

- 60% completion and lesson 4 of 7;
- estimated lesson duration and learning points;
- verbatim Psalm 23:1 text;
- read-aloud, save-verse and practice-verse tracking;
- verse repetition progress;
- personalized recommendation scoring;
- memory-verse totals, reflection totals, streaks, XP, levels and achievement badges;
- practice completion tracking.

These are not visual omissions caused by the restoration. They are truthful functional boundaries.

## Responsive and visual QA

The repository Browser plugin was unavailable, so validation used the existing Playwright workflow with isolated services. Screenshots were captured outside the repository at:

- `/tmp/digital-kids-bible-restored-1600x900.png`
- `/tmp/digital-kids-bible-restored-1440x900.png`
- `/tmp/digital-kids-bible-restored-1280x800.png`
- `/tmp/digital-kids-bible-restored-1024x768.png`
- `/tmp/digital-kids-bible-restored-768x1024.png`
- `/tmp/digital-kids-bible-restored-393x851.png` (Pixel 5-class viewport)

Every viewport was inspected for page hierarchy, proportions, typography, palette, illustration placement, card containment, navigation behavior and horizontal overflow. The 1024px viewport test waits for the existing off-canvas navigation transition before capture, preventing a misleading mid-animation screenshot.

Desktop uses three catalog columns, a two-card opening row and a three-card lower row. Tablet reduces grids without overlapping media. Mobile stacks the primary cards and exposes all six categories through a compact horizontal discovery rail. Category illustrations remain within their card at every acceptance viewport.

## Automated verification

All automated browser runs used mock AI, frontend port 5174, API port 8010 and a unique temporary SQLite database. No billable provider call was made.

| Check | Result |
|---|---|
| Full backend regression | **94 passed**, 3 existing deprecation warnings |
| React unit tests | **63 passed** across 19 files; existing React Router future warnings only |
| TypeScript | **passed** |
| Production build | **passed**, 204 modules transformed |
| Focused restored workflow and visual tests | **5 passed, 1 project-level skip** |
| Full isolated Playwright | **153 passed, 3 skipped** |
| Required viewports | **1600×900, 1440×900, 1280×800, 1024×768, 768×1024 and 393×851 passed** |
| Production dependency audit | **0 vulnerabilities** in available offline metadata |
| Credential scan | **clean** for checked OpenAI key patterns in `.env.example`, frontend source and tests |
| `git diff --check` | **passed** |

The exercised interaction path was learner authentication → Bible Learning navigation → authoritative six-category catalog → category selection → reference/difficulty review → lesson generation → stored lesson detail → existing Practice quiz → return to the Bible lesson. History reopening was verified without creating another lesson.

## Active database preservation

The automated suites never connected to the active database. Before and after the final regression run, the active files retained the same hashes:

| File | SHA-256 before and after final regression |
|---|---|
| `data/digital_kids_assistant.db` | `01f07873bd4ca2dab5105527868766c861f949d3a05f2bfbebe5ba7a96569ace` |
| `data/digital_kids_assistant.db-wal` | `15070a2d212bf2e5bf80e2257e9325cd11bef3280ec4e632af3a8c17d091fdc9` |
| `data/digital_kids_assistant.db-shm` | `c071f5ba3d5d6ca76b35156217b5bfe241dfdc3675027ae2f7955407f5812645` |

The WAL and shared-memory values differ from the earlier stopped-server Phase 4C-2 report because the user-requested manual development server is currently open against SQLite. They remained byte-identical throughout isolated automated verification. The main database hash remains unchanged, `PRAGMA integrity_check` returned `ok`, and `PRAGMA foreign_key_check` returned no rows.

## Remaining gaps

- Human editorial/theological review remains required before pilot use.
- Displaying Scripture text requires an approved translation and licensing policy.
- Daily verse selection, audio, saving, repetition tracking and Bible-specific gamification require separately approved backend contracts.
- The recommendation is curated, not behaviorally personalized.
- The history-derived progress panel is intentionally limited to loaded records and does not claim lifetime analytics.

## Controlled commit scope

Include the Phase 4C-2 implementation scope from the preceding report plus these restoration files:

- `frontend/src/components/bible-learning/BibleCategoryCard.tsx`
- `frontend/src/components/bible-learning/BiblePracticeCard.tsx`
- `frontend/src/components/bible-learning/BibleProgressCard.tsx`
- `frontend/src/components/bible-learning/BibleRecommendedCard.tsx`
- `frontend/src/components/bible-learning/ContinueBibleCard.tsx`
- `frontend/src/components/bible-learning/VerseOfTheDay.tsx`
- `frontend/src/pages/BibleLearningPage.tsx`
- `frontend/src/pages/BibleLearningPage.test.tsx`
- `frontend/src/styles/bible-learning.css`
- `frontend/tests/bible-learning.layout.spec.ts`
- `frontend/tests/bible-learning.visual.spec.ts`
- `docs/mvp1-integration/phase4c/03-bible-learning-original-design-restoration.md`

Exclude `.env.example`, active SQLite files, generated `dist`, test results, screenshots, unrelated discovery material and unrelated worktree changes. No commit or push was performed.
