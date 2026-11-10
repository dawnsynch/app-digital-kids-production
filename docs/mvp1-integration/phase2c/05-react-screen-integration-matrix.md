# Phase 2C React screen integration matrix

## Current implementation status

The authenticated learner dashboard exists at `/learner/dashboard`, but it fetches only learner identity and renders the existing static `Dashboard` (`frontend/src/pages/AuthenticatedLearnerDashboardPage.tsx:14-40`). The redesigned Progress and Achievements screens exist at `/progress` and `/achievements`, but they are currently outside `LearnerRoute` (`frontend/src/App.tsx:47-65`) and contain preview fixtures.

The parent assessment list/detail screens are implemented. Parent Dashboard and Parent Learning Progress exist as design references in `frontend/docs/ui-design-implementation-plan.md`, not as application routes. No Phase 2C React change is made during discovery.

## Screen/component mapping

| Screen/component | Exists? | Current source | Proposed backend source | Phase 2C disposition |
|---|---|---|---|---|
| Learner Dashboard identity/header | Yes, authenticated | `learnerIdentity()` | Existing `/auth/learner/me` | Reuse unchanged. |
| Dashboard performance summary | Visual exists; data static | `components/desktop/Dashboard` fixtures | `GET /progress/learner/summary` | Replace supported metrics only in implementation. |
| Progress: completed metric | Visual exists; mock says “42 Lessons” | `PROGRESS_METRICS` | Summary `completed_assessments` | Relabel “Released assessments”; lessons are unsupported. |
| Progress: questions answered | Visual exists; mock `286` | `PROGRESS_METRICS` | Sum question counts from released assessments, only if contract is added | Not in initial contract; retain neither mock nor fabricated value. |
| Progress: learning time | Visual exists; mock `8h 45m` | `PROGRESS_METRICS` | None | Unsupported; hide or label unavailable. |
| Progress: average score | Visual exists; mock `82%` | `PROGRESS_METRICS` | Learner summary | Direct mapping. |
| Progress: term completion `68%` | Visual exists; hardcoded | `ProgressPage.tsx:30-33` | None; no curriculum goals denominator | Unsupported; do not equate average score with completion. |
| Weekly chart and weekly counts | Visual exists; hardcoded | `ProgressPage.tsx:38-47` | Activity endpoint, released assessments initially | `WeeklyBarChart` can render counts; lessons/time remain unsupported. |
| Learning streak | Visual exists; hardcoded | `ProgressPage.tsx:51-58` | No agreed day/provenance semantics | Defer; do not calculate from sparse assessment data. |
| Subject cards | Visual exists; fixture | `ProgressPage.tsx:62-80`, `SUBJECT_PROGRESS` | Learner subjects endpoint | Map average/sample/latest/classification; replace “lessons.” |
| Strengths | Visual exists; hardcoded | `ProgressPage.tsx:83-90` | Subject/strand groups with sample >= 3 | Deterministic threshold mapping. |
| Keep improving | Visual exists; hardcoded Fractions | `ProgressPage.tsx:92-97` | Summary practice areas | Navigate to practice without inventing prefilled generation behavior. |
| Recent learning | Visual exists; fixture | `ProgressPage.tsx:99-106`, `RECENT_LEARNING` | Learner activity endpoint | Use discriminated item kinds. |
| Performance history | No dedicated history screen | Preview notification only | Learner assessment history | Implement later using existing styling; cursor pagination required. |
| Achievements metrics/badges | Visual exists; all fixture | `learnerPages.ts:1-25` | No achievement model/contract | Out of Phase 2C analytics; keep clearly preview-only until separate feature. |
| Subjects landing/Mathematics progress | Screens exist; curriculum progress fixture | Subject data modules | Subject/strand endpoints can supply assessment performance only | Do not replace curriculum completion with score percentage. |
| Parent assessments | Implemented and connected | Parent assessment APIs | Existing Phase 2B APIs | Reuse links/history entry point; no redesign. |
| Parent Dashboard | Design only | UI design reference | Parent summary + activity | Requires route/page implementation after API validation. |
| Parent Learning Progress | Design only | UI design reference | Parent summary/history/subjects/strands/trend | Requires route/page implementation after API validation. |

## Reusable visual and integration assets

- `MetricCard` accepts a formatted value and label and can render summary metrics.
- `ProgressBar` can represent a percentage when its accessible label states whether it is score/performance—not curriculum completion.
- `SectionHeading` and `LearnerPageHeader` preserve the current hierarchy and branding.
- `WeeklyBarChart` is reusable for seven explicit daily counts, but currently assumes `WEEK_DAYS`; the API/client mapping must fill missing days with zero and use an agreed UTC/local display window.
- Existing subject card, panel, responsive grid, loading/error, and button styles should be preserved.
- Parent assessment workflow components and status styles provide the parent shell, but analytics pages still require implementation.
- `frontend/src/api/client.ts` is the reusable typed transport layer. New response interfaces should be added to `api/types.ts`; components should not call `fetch` directly.

## Routing and state requirements for implementation

1. Move or alias learner progress behind `LearnerRoute`; do not leave learner-specific data on the public preview route.
2. Derive learner identity from the authenticated session; never put another learner's ID in a learner API call.
3. Add explicit loading, empty, partial-data, unauthorized/session-expired, and retry states.
4. Keep API payload types separate from display view models so formatting and Nairobi-local dates are testable.
5. Cancel/ignore stale requests when filters or selected parent learner changes.
6. For parents, clear cached learner data on learner selection change/logout and include learner ID in every query key.
7. Preserve current responsive CSS and visual branding; this phase does not authorize redesign.

## Mock values requiring removal or explicit preview labeling

All values in `frontend/src/data/learnerPages.ts:1-46` are fixture data. Additional hardcoded values appear in `ProgressPage.tsx:31-58,87-95,109-112`. They include lessons, questions, learning time, scores, term completion, streak, strengths, recommendations, recent learning, and latest achievement. None may be presented as real learner data after the screen is authenticated unless mapped to a defined contract.

