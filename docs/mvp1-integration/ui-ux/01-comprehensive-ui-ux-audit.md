# Comprehensive UI/UX Audit

Date: 12 December 2026
Branch: `main`
Baseline commit: `d3e43e0b12b165f28f53d94db9f35bc9be0985a2`

## Audit method and safety baseline

The audit covered the React route map, layout components, 22 CSS modules, reusable controls, responsive rules, accessibility states, Playwright journeys, approved design references and rendered desktop/mobile evidence. The Browser plugin was not available, so repository Playwright was used on isolated ports 5174/8010 with a disposable SQLite database, mock AI, fake email and synthetic accounts.

The working tree already contained unrelated Phase 4, Bible, assessment, independent-login, documentation and screenshot work. Those changes are preserved. The active SQLite database, WAL and SHM files were not used by the audit.

Baseline rendered evidence was captured with synthetic data. The selected optimized committed-artifact candidates live in `docs/mvp1-integration/ui-ux/evidence/before/`; the complete temporary set remains outside Git under `/tmp/digital-kids-ui-ux-evidence/baseline/`.

Baseline checks before visual implementation:

- React unit tests: 25 files / 80 tests passed.
- TypeScript: passed.
- Vite build: passed.
- Existing full Playwright run: 170 passed, 3 existing skips and one unrelated Bible 768 px transient failure; the exact failed check passed on isolated rerun.
- Representative visual-audit journey: passed with no horizontal document overflow and no browser console errors.

## Design-system findings

| Area | Finding | Severity | Direction |
| --- | --- | --- | --- |
| Tokens | Core learner tokens exist, but parent, admin, assessment and feature modules repeat literal colors. CSS contains 195 `#fff` declarations and many near-duplicate blues and neutrals. | High | Extend the existing root tokens and consume them in shared polish rules. |
| Radius | More than 20 radius values describe many equivalent cards and controls. | Medium | Establish control/card/panel/pill tokens while preserving illustrated learner cards. |
| Spacing | Feature modules use independent spacing scales. | High | Introduce 4/8/12/16/24/32/48 spacing tokens and normalize shared shells/actions. |
| Typography | Nunito is consistently loaded, but page titles range widely and several helpers are too small on mobile. | High | Add semantic page/section/card/body/helper scales. |
| Buttons | Equivalent primary actions use unrelated classes, heights and blue values. Parent mobile navigation looks like eight equal CTAs. | High | Add shared minimum heights, focus, disabled and hierarchy rules without replacing handlers. |
| Focus | Some controls define focus, but there is no universal `:focus-visible` fallback after the global button reset. | Critical | Add a high-contrast, offset focus ring. |
| Motion | Several animations and hover transforms lack a complete reduced-motion fallback. | Medium | Disable non-essential animation and transitions under `prefers-reduced-motion`. |
| Breakpoints | Modules use more than 20 near-duplicate breakpoint variants. | Medium | Keep existing behavior; standardize new work around 560, 768, 1024 and 1180 px. |
| Fixed navigation | Learner bottom navigation can cover assessment actions/content at mobile heights. | Critical | Reserve safe-area-aware bottom space and keep primary actions above navigation. |
| Forms | Input heights, errors and helper text vary across parent, admin and assessment modules. | High | Normalize control height, labels, invalid and disabled states. |
| Cards | Border, radius and shadow intensity varies between modules. | Medium | Establish shared surface/border/shadow tokens while retaining learner imagery. |

## Rendered baseline findings

| Surface | Desktop evidence | Mobile evidence | Priority |
| --- | --- | --- | --- |
| Public entry | Strong brand and hierarchy; three actions have similar weight. | Clear and contained; image creates a long first screen but stays readable. | P2 |
| Parent dashboard | Clear data hierarchy, but the header action cluster is dense. | Eight full-width peer buttons dominate the first viewport. | P1 |
| Learner dashboard | Stable sidebar; empty result panel is taller than necessary. | Bottom navigation competes with content and feature rows become tall. | P1 |
| Assessment | Question hierarchy is clear; footer actions lack a persistent grouping cue. | Next/review action can sit behind fixed bottom navigation. | P0 |
| Bible Learning | Hero/category composition is balanced. | Two-column category cards are too narrow and truncate titles. | P0/P1 |
| Admin overview | Professional restrained shell. | Later destinations lack an obvious navigation affordance. | P1 |

## Route-by-route audit matrix

Priority uses P0 for blocking accessibility/responsive risk, P1 for high-value polish, P2 for consistency, and P3 for optional refinement.

### Public and authentication

| Route | Role / layout | Current issue | Priority / proposed fix | Behavior risk |
| --- | --- | --- | --- | --- |
| `/parent` | Public redirect | No visible UI. | P3 retain redirect. | None. |
| `/parent/get-started` | Public auth hero | Three actions need clearer hierarchy. | P1 primary/secondary/learner action styling. | Low. |
| `/parent/register` | Public auth form | Dense mobile helper/checkbox rhythm. | P1 shared controls, focus and errors. | Medium. |
| `/parent/sign-in` | Public auth form | Recovery and learner links need consistent hierarchy. | P1 shared auth controls. | Medium. |
| `/parent/forgot-password` | Public auth form | Sparse recovery/result state. | P2 align feedback and actions. | Low. |
| `/parent/reset-password` | Public auth form | Requirements/result state need shared form rhythm. | P2 labels, helper and success states. | Medium. |
| `/learner/sign-in` | Public learner auth | Learner action should be more obvious without resembling admin auth. | P1 learner accent and consistent feedback. | High. |
| `/learner/pin` | Assisted learner auth | Six inputs need strong narrow-screen focus/error treatment. | P1 normalize focus, spacing and recovery. | High. |
| `/admin/sign-in` | Public admin auth | Focus/error treatment should share accessibility tokens. | P1 accessible control states. | High. |

### Parent workspace

| Route | Current issue | Priority / proposed fix | Behavior risk |
| --- | --- | --- | --- |
| `/parent/dashboard` | Dense desktop action cluster; eight stacked mobile actions. | P0/P1 compact responsive toolbar and hierarchy. | High. |
| `/parent/select-learner` | Learner cards/dialog actions compete visually. | P1 consistent cards and touch targets. | High. |
| `/parent/assessments` | Filters, badges and mobile actions vary. | P1 shared toolbar/card rhythm. | High. |
| `/parent/assessments/:assessmentId` | Critical marking/release actions need stronger grouping. | P0/P1 safe action group and loading/error emphasis. | Critical. |
| `/parent/assignments` | Controls differ from assessment patterns. | P1 normalize filters, status and pagination. | High. |
| `/parent/assignments/new` | Long form action placement varies on mobile. | P1 fields and safe action footer. | High. |
| `/parent/assignments/:assignmentId` | Actions detach from lifecycle status. | P1 align status and actions. | High. |
| `/parent/assignments/:assignmentId/edit` | Published restrictions must remain obvious. | P1 shared form/read-only messaging. | Critical. |
| `/parent/progress` | Metrics and chart labels vary from dashboard. | P1 align analytics and empty states. | Medium. |
| `/parent/security` | Long settings need clearer sections/destructive distinction. | P1 section cards and confirmations. | Critical. |
| `/parent/privacy` | Consent purpose hierarchy is dense on mobile. | P1 readable sections and save/error states. | Critical. |
| `/parent/ai-controls` | Household-versus-learner scope can be clearer. | P1 scope banners and save controls. | Critical. |
| `/parent/ai-usage` | Metrics/table need consistent number hierarchy. | P1 responsive cards and unavailable-cost state. | High. |

### Learner workspace

| Route | Current issue | Priority / proposed fix | Behavior risk |
| --- | --- | --- | --- |
| `/learner/dashboard` | Oversized empty analytics and mobile nav competition. | P1 compact empty state and safe-area padding. | Medium. |
| `/learner/practice` | Primary action/helper spacing varies on mobile. | P1 shared actions and compact cards. | High. |
| `/learner/practice/:assessmentId` | Primary action can be obscured by bottom navigation. | P0 safe bottom action spacing. | Critical. |
| `/learner/learn/:assessmentId` | Long reading sections need controlled line length. | P1 readable measure and section rhythm. | High. |
| `/learner/my-learning` | Card actions/statuses and filters vary. | P1 consistent cards, badges and states. | Medium. |
| `/learner/bible-learning` | Mobile category columns truncate titles. | P0/P1 one-column compact cards and contained media. | High. |
| `/learner/bible/:assessmentId` | Lesson/reflection content needs stable readable width. | P1 lesson hierarchy and spacing. | High. |
| `/learner/bible-learning/:assessmentId` | Same shared Bible lesson concerns. | P1 shared lesson rules. | High. |
| `/learner/assignments` | States should align with learning library. | P1 consistent state/action hierarchy. | High. |
| `/learner/assignments/:assignmentId` | Submission action needs safe mobile placement. | P0/P1 prominent safe action group. | Critical. |
| `/learner/subjects` | Card height and image balance vary. | P2 responsive grid/contained media. | Low. |
| `/learner/subjects/mathematics` | Dense strand cards need aligned actions. | P2 consistent card footer. | Low. |
| `/learner/progress` | Empty/result cards differ from dashboard. | P1 shared metric/empty-state system. | Medium. |

### Admin workspace

| Route | Current issue | Priority / proposed fix | Behavior risk |
| --- | --- | --- | --- |
| `/admin` | Mobile navigation exposes only early destinations. | P1 accessible horizontal nav affordance. | High. |
| `/admin/parents` | Search, table and actions need responsive density. | P1 filters, table containment and touch targets. | Critical. |
| `/admin/learners` | Same density/mobile table concerns. | P1 aligned filters/status/actions. | Critical. |
| `/admin/ai-usage` | Cost-unavailable and dense metrics vary. | P1 normalized metrics and containment. | High. |
| `/admin/settings` | Sensitive switches need stronger grouping. | P1 restrained sections/danger states. | Critical. |
| `/admin/audit` | Long metadata becomes hard to scan. | P1 wrapping and filter stack. | High. |
| `/admin/system` | Status severity relies heavily on compact badges. | P1 semantic status treatment. | High. |

### Legacy/public learner presentation routes

| Routes | Current issue | Priority / proposed fix | Behavior risk |
| --- | --- | --- | --- |
| `/`, `/learn` | Rich learner shell differs from auth landing; illustrated cards vary. | P2 shared shell/token polish only. | Medium. |
| `/practice` | Verified-session requirement must remain clear. | P1 restricted-state hierarchy. | High. |
| `/subjects`, `/subjects/mathematics` | Same responsive card concerns as protected routes. | P2 shared card rules. | Low. |
| `/coding-technology` | Accepted artwork must remain contained. | P2 token/focus polish only. | Medium. |
| `/bible-learning`, `/progress` | Redirects. | P3 retain redirects. | None. |
| `/achievements` | Badge/action sizes differ from current dashboard. | P2 shared card/action rhythm. | Low. |
| `/profile` | Local preview and feedback styles vary. | P2 shared form states. | Medium. |
| `/help` | Accordion/actions need keyboard/focus polish. | P1 focus and expanded-state clarity. | Medium. |
| `/settings` | Switch/session notice need clear selected/disabled states. | P1 accessible switch/feedback treatment. | Medium. |
| `*` | Fallback redirect. | P3 retain fallback. | None. |

## Controlled implementation plan

1. Extend root tokens and global accessibility fallbacks without broad typography overrides.
2. Normalize learner shell safe areas, focus indicators, action sizing and empty-state rhythm.
3. Improve parent action hierarchy and shared form/card spacing.
4. Fix mobile assessment action clearance and Bible category containment.
5. Improve admin mobile navigation and table/control containment.
6. Re-capture the same six surfaces, compare evidence, then run unit, TypeScript, build and full isolated Playwright regression.

No backend business logic or database migration is required.
