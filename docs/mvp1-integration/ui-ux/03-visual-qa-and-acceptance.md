# Visual QA and Acceptance

Date: 12 December 2026
Decision: **GO for a controlled, selectively staged UI/UX commit**

## Summary

The UI/UX polish milestone improves shared accessibility, action hierarchy and responsive behavior without changing application routes, API contracts, authentication, authorization, assessment state or business logic.

Critical findings resolved:

- Learner assessment actions now remain above the fixed mobile navigation.
- Bible category cards no longer become partially clipped or unreadable on phones.
- Parent dashboard actions no longer consume eight full-width mobile rows with equal visual priority.
- All admin destinations are visible on mobile without undiscoverable horizontal navigation.
- Keyboard focus has a high-contrast fallback and each major shell has a skip link.
- Reduced-motion preferences are respected.

## Environment

- Frontend: `http://127.0.0.1:5174`
- Backend: `http://127.0.0.1:8010`
- Browser: Playwright Chromium; the Browser plugin was not available.
- Data: disposable SQLite database with synthetic parents, learners and admin.
- AI/email: mock AI and fake email.
- Active development servers on 5173/8000 were not reused.

## Responsive acceptance

The representative public, parent, learner, assessment, Bible and admin flow passed at:

- Phones: 320×568, 375×667, 390×844, 393×851 and 430×932.
- 200% zoom equivalent: 720×900 effective CSS pixels.
- Tablets: 768×1024, 820×1180 and 1024×768.
- Desktop: 1280×800, 1366×768, 1440×900, 1600×900 and 1920×1080.

At every surface/viewport combination the automated check found no document-level horizontal overflow. Rendered inspection found no clipped primary action, overlapping illustration, framework error overlay or unreadable navigation.

## Accessibility results

| Check | Result |
| --- | --- |
| Keyboard skip link | Passed; first Tab focuses the visible skip link. |
| Focus indicator | Passed; computed outline is present. Dark-violet is used on light surfaces and amber on dark navigation/hero surfaces. |
| Form labels | Existing labeled parent, learner and admin login controls passed Playwright role/label interaction. |
| Error announcement | Existing `role="alert"` and `role="status"` flows remain covered by unit/e2e tests. |
| Touch/action sizing | Critical parent, learner assessment, Bible and admin actions are at least 40–48 px in the polished mobile rules. |
| Reduced motion | Non-essential animation/transition durations collapse under `prefers-reduced-motion: reduce`. |
| Color-independent state | Selected routes retain text/current-page state; errors and success states retain text and semantic roles. |
| 200% layout | Passed through the 720 CSS-pixel effective viewport check. |

No automated axe-core dependency was added. A future dedicated accessibility milestone should add automated WCAG rules and screen-reader testing across VoiceOver/TalkBack. No critical accessibility defect was found in this scoped review.

## Functional regression results

| Verification | Result |
| --- | --- |
| React unit tests | 25 files, 80 tests passed |
| TypeScript + Vite production build | Passed; 223 modules transformed |
| Full backend suite | 125 passed, 3 existing deprecation warnings |
| Full isolated Playwright | 172 passed, 4 intentional project-specific skips |
| Responsive/keyboard visual audit | 1 passed across 14 effective viewport sizes |
| Browser console | No application errors in representative audit flow |
| Whitespace check | Passed |
| Secret-pattern scan | Passed |

The four Playwright skips are intentional: the Bible visual suite runs explicit viewport coverage only in desktop Chromium, two sidebar-only learner tests do not apply to the mobile project, and the new visual audit itself runs both desktop/mobile dimensions inside its Chromium case.

Covered functional journeys include parent registration/login/logout, independent and assisted learner login, PIN restrictions, practice generation, draft retention, final submission, AI marking retry, parent review/release, assignments, Bible generation/history, learner progress, AI governance, guardian privacy, session security and admin authorization.

## Before and after evidence

All evidence uses synthetic accounts. JPEG quality was reduced to 76 and only five representative pairs were retained.

### Public entry — desktop

Before: three similarly weighted choices.

![Public entry before](evidence/before/public-get-started-desktop.jpg)

After: primary registration, secondary parent login and learner-specific action are distinct.

![Public entry after](evidence/after/public-get-started-desktop.jpg)

### Parent dashboard — Pixel 5

Before: eight full-width peer actions push learner context below the first viewport.

![Parent dashboard before](evidence/before/parent-dashboard-mobile.jpg)

After: one primary learner action, compact two-column destinations and a distinct sign-out action.

![Parent dashboard after](evidence/after/parent-dashboard-mobile.jpg)

### Learner assessment — Pixel 5

Before: question navigation competes with and can sit behind the fixed bottom navigation.

![Assessment before](evidence/before/learner-assessment-mobile.jpg)

After: the answer navigation is grouped in a sticky, safe-area-aware panel above primary navigation.

![Assessment after](evidence/after/learner-assessment-mobile.jpg)

### Bible Learning — Pixel 5

Before: a partial horizontal category card clips the next title and creates scanning ambiguity.

![Bible Learning before](evidence/before/bible-learning-mobile.jpg)

After: category cards use the available width with contained artwork, readable titles and consistent actions.

![Bible Learning after](evidence/after/bible-learning-mobile.jpg)

### Admin overview — Pixel 5

Before: later destinations are hidden beyond a horizontal navigation area.

![Admin overview before](evidence/before/admin-dashboard-mobile.jpg)

After: all operations destinations are visible in a compact responsive grid.

![Admin overview after](evidence/after/admin-dashboard-mobile.jpg)

## Active database preservation

Automated tests used disposable databases. The active main SQLite database hash and record counts remained:

- Main DB SHA-256: `0e5122090cee2375987cd9ae51aef2e7a88d240b475987edc744128aa61111bd`
- Users: 34
- Students: 16
- Assessment attempts: 44
- Learning interactions: 28

The active main database was last modified on 10 December 2026. WAL/SHM timestamps show their last modification at 14:28 EAT on 12 December, before this UI/UX audit and its 15:43+ test runs. A host `com.apple` process currently holds those files open, so they were deliberately not checkpointed, restored, replaced or deleted. Their final observed hashes are recorded for follow-up:

- WAL: `7790175028d703533b3027b92517c7efc4de36db51611271374cdc8f6f21a590`
- SHM: `8bb2e508491ca99831f22bffade6f4754ea2674818aad08514b30728dc1e6908`

## Known limitations and remaining work

- Visual rendering was verified in Chromium; Firefox, WebKit and physical-device browser chrome remain untested.
- No automated axe-core or real screen-reader run was added.
- Existing feature CSS still contains duplicated literals and near-duplicate breakpoints. The new compatibility layer avoids a risky wholesale rewrite.
- Dense admin tables remain horizontally contained rather than transformed into mobile cards.
- Long learner pages still include the existing platform-highlights strip; it is now safely cleared by mobile navigation but remains visually lengthy.
- The selected screenshots are acceptance evidence, not pixel-diff snapshots; deterministic visual-diff thresholds can be added later.

None of these limitations blocks the accepted flows or creates a critical responsive/accessibility defect.

## Exact proposed Git staging scope

### Full-file candidates

- `frontend/src/styles/index.css`
- `frontend/src/styles/ui-polish.css`
- `frontend/src/components/admin/AdminLayout.tsx`
- `frontend/src/pages/ParentDashboardPage.tsx`
- `frontend/tests/ui-ux-visual-audit.spec.ts`
- `docs/mvp1-integration/ui-ux/01-comprehensive-ui-ux-audit.md`
- `docs/mvp1-integration/ui-ux/02-design-system-and-implementation.md`
- `docs/mvp1-integration/ui-ux/03-visual-qa-and-acceptance.md`
- `docs/mvp1-integration/ui-ux/evidence/before/*.jpg` (five approved files)
- `docs/mvp1-integration/ui-ux/evidence/after/*.jpg` (five approved files)

### Selective-hunk candidates

These files contained unrelated work before this milestone and must not be staged wholesale:

- `frontend/src/components/layout/AppLayout.tsx`: stage only the skip link plus `id`/`tabIndex` main-content hunk.
- `frontend/src/components/parent-auth/ParentAuthLayout.tsx`: stage only the family-access skip link plus `id`/`tabIndex` hunk.
- `frontend/src/pages/ParentGetStartedPage.tsx`: stage only the `parent-auth-button--secondary` class addition.

### Explicit exclusions

- All backend, migration and database files.
- Existing Phase 4, Bible generation, assessment and independent-login implementation changes outside the paths above.
- Existing Phase 3D screenshots.
- Discovery documents outside `docs/mvp1-integration/ui-ux/`.
- `frontend/dist`, Playwright reports, traces, caches and temporary `/tmp` screenshots.

No files were staged, committed or pushed.
