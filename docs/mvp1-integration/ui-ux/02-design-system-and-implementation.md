# Design System and UI/UX Implementation

Date: 12 December 2026

## Direction

The implementation keeps the established Digital Kids blue brand, Nunito typography, approved learner illustrations and existing audience distinction:

- Learner surfaces remain bright, encouraging and illustration-friendly.
- Parent surfaces use structured cards, restrained gradients and clear task hierarchy.
- Admin surfaces remain compact, neutral and operations-focused.

No UI framework, state-management package, image asset or backend contract was introduced.

## Shared tokens

The final import, `styles/ui-polish.css`, adds a scoped compatibility layer over the existing feature CSS.

| Token family | Values / intent |
| --- | --- |
| Brand | Primary `#075ff3`, hover `#064ed0`, soft surface `#edf4ff` |
| Text | Ink `#101b3f`, muted `#58667f` |
| Semantic | Success `#18723c`, warning `#8a570b`, danger `#a52935` |
| Focus | High-contrast amber `#ffb020`, 3 px outline with 3 px offset |
| Spacing | 4, 8, 12, 16, 24, 32 and 48 px |
| Radius | Control 10 px, card 16 px, panel 20 px; pills remain contextual |
| Elevation | Subtle card and raised shadows with restrained blue-neutral alpha |
| Width | Shared content ceiling of 1240 px for future compatible surfaces |

The layer does not globally replace existing colors or radii. It provides stable values for shared polish and limits overrides to named parent, learner, Bible, assessment and admin selectors.

## Typography

- Existing local Nunito font files and weights are retained.
- Body line-height is normalized to 1.5 for readability.
- Existing page-specific titles remain proportional to their audience.
- Critical mobile assessment headings use a bounded `clamp()` scale.
- Parent dashboard microcopy that was 9 px is raised to 11 px.
- Form hints/errors receive consistent readable line-height and slightly larger mobile sizes.

## Interaction and accessibility

- A universal `:focus-visible` fallback covers links, buttons, fields, summaries and focusable custom controls.
- Learner, family-access and admin layouts expose keyboard skip links.
- Invalid controls retain semantic `aria-invalid` styling rather than relying only on color.
- Disabled controls use an appropriate cursor while feature-specific loading states remain intact.
- `prefers-reduced-motion: reduce` removes non-essential transition and animation duration.
- The visual-audit test verifies the skip link is first in keyboard order and receives a visible outline.

## Responsive rules

- At 1024 px and below, the learner bottom navigation is fixed with safe-area padding and the main content reserves matching bottom clearance.
- At 640 px and below, assessment navigation becomes a safe sticky action panel above bottom navigation.
- At 430 px and below, Bible categories become readable single-column cards instead of partially clipped horizontal cards.
- Parent dashboard actions become a two-column task grid with full-width primary and sign-out actions; 360 px and below falls back to one column.
- Admin navigation becomes a visible four-column grid on tablet and two-column grid on phones instead of hiding later routes in horizontal overflow.

## Component hierarchy improvements

### Public entry

- Get Started remains the primary white CTA.
- Parent Login is now a distinct outlined secondary action.
- Learner Login retains its green learner-safe visual identity.

### Parent dashboard

- Manage Learners is the single primary header action.
- Sign Out is visually destructive/utility rather than another blue task.
- Other destinations remain secondary, preserving every route and click handler.
- Mobile action height is reduced from eight full-width rows to a balanced responsive grid.

### Learner assessment

- Question navigation remains visible above the fixed bottom navigation.
- The primary Next/Review action has stronger elevation and a full-width mobile target.
- Extra page clearance prevents sticky actions from covering the answer or feature strip.
- Draft state, question navigation, review and submission behavior are unchanged.

### Bible Learning

- Desktop composition and accepted illustrations are unchanged.
- Phone category cards use one column, sufficient copy width, contained media and 38 px local actions.
- Topic generation, saved lesson history, private reflection and content remain unchanged.

### Admin portal

- All seven destinations are visible on mobile without horizontal discovery.
- Tables retain local horizontal containment and receive a clear focus-within state.
- Admin permissions, MFA expectations, kill switches and logout behavior are unchanged.

## Files changed by this UI/UX milestone

- `frontend/src/styles/index.css`
- `frontend/src/styles/ui-polish.css` (new)
- `frontend/src/components/layout/AppLayout.tsx`
- `frontend/src/components/admin/AdminLayout.tsx`
- `frontend/src/components/parent-auth/ParentAuthLayout.tsx`
- `frontend/src/pages/ParentGetStartedPage.tsx`
- `frontend/src/pages/ParentDashboardPage.tsx`
- `frontend/tests/ui-ux-visual-audit.spec.ts` (new)
- `docs/mvp1-integration/ui-ux/01-comprehensive-ui-ux-audit.md`
- `docs/mvp1-integration/ui-ux/02-design-system-and-implementation.md`
- `docs/mvp1-integration/ui-ux/03-visual-qa-and-acceptance.md`
- Ten selected optimized JPEGs under `docs/mvp1-integration/ui-ux/evidence/`

The evidence files contain only synthetic Playwright accounts and no credentials, tokens or real household data.

## Functional preservation

All changes are React structure attributes/classes, CSS, test automation, documentation and synthetic screenshots. No route path, navigation target, API call, authentication dependency, authorization guard, form handler, assessment state, database schema or backend implementation was changed.
