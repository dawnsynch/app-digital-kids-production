# Learner MVP Experience Cleanup

Date: 12 December 2026
Decision: **GO for a controlled, selectively staged commit**

## 1. Git baseline

- Repository: `/Users/denisgikundi/Desktop/aipoc/digital-kids-learning-platform-ui-backend`
- Branch: `main`
- Starting HEAD: `d3e43e0b12b165f28f53d94db9f35bc9be0985a2`
- The working tree already contained unrelated Phase 4, Bible Learning, assessment, independent-login, UI/UX documentation and other changes. They were preserved and no reset, clean, commit or push was performed.

## 2. Learner routes reviewed

| Route | Result |
| --- | --- |
| `/learner/dashboard` | Existing released-result dashboard preserved. |
| `/learner/practice` | Technical generation-mode selector removed; subject, strand, topic, difficulty and allowed question count remain. |
| `/learner/practice/:assessmentId` | Required-answer validation added before immutable submission. |
| `/learner/learn/:assessmentId` | Existing generated academic lesson flow preserved. |
| `/learner/my-learning` | Existing saved lesson/history flow preserved. |
| `/learner/assignments` | Existing assignment flow preserved. |
| `/learner/bible-learning` | Existing Bible Learning flow preserved. |
| `/learner/progress` | Remains the authoritative released-assessment analytics view; real milestones added. |
| `/learner/profile` | Replaced mock profile with server-backed learner identity and working logout. |
| `/learner/coding-technology` | Authenticated Coming Soon view. |
| `/learner/ai-learning` | Authenticated Coming Soon view for the standalone unfinished entry only. |
| `/learner/help`, `/learner/settings` | Protected Coming Soon views; entries hidden from learner navigation. |
| `/learner/achievements` | Redirects to My Progress. |
| `/coding-technology` | Safe public Coming Soon state; unfinished dashboard is no longer exposed. |
| `/profile`, `/achievements`, `/help`, `/settings` | Legacy aliases lead to protected learner routes and require a learner session. |

## 3. Original problems

- Practice exposed technical `general` versus `cbc_aligned` preparation choices to children.
- Coding & Technology and the standalone AI Learning entry exposed unfinished experiences.
- Final assessment submission accepted missing and whitespace-only answers.
- Learner Settings and Help exposed local preview-only controls.
- Profile contained an invented name, grade, points, streak, level, achievements, preferences and session-only editing.
- Achievements was entirely mock gamification and duplicated real progress concepts.
- Legacy direct URLs could still expose unfinished pages.

## 4. Implementation choices

- Used one lightweight inline `ComingSoonPage` rather than adding a modal framework.
- Kept route state inside the existing authenticated React application, so learner sessions remain intact during normal navigation.
- Retained the existing backend/admin/parent AI policy stack and defaulted the learner lesson request to the existing `general` academic generation contract.
- Consolidated achievement value into deterministic milestones derived only from released assessment counts.
- Added frontend validation for immediate guidance and backend enforcement at the immutable submission boundary.
- Made the smallest compatible changes to existing shells and styles; no design-system rewrite was performed.

## 5. Practice mode simplification

The learner no longer sees:

- “AI-powered learning.”
- “Choose how this lesson should be prepared.”
- General versus CBC-aligned technical mode controls.
- Provider or deployment configuration.

The learner still chooses the subject, strand, educational topic, optional learning goal, difficulty and an allowed question count. Lesson generation continues through `generateLearningLesson` with `generation_mode: general`. Practice-question generation remains unchanged.

Mock/live provider resolution is still owned by backend deployment configuration and the AI gateway. Guardian consent, parent limits, platform quotas, model allowlisting and the admin kill switch were not bypassed or duplicated. Tests ran with `MOCK_AI_MODE=true` and `LIVE_AI_PROCESSING_ENABLED=false`; no billable request was made.

## 6. Coming Soon behavior

The reusable Coming Soon view provides a feature-specific title, short explanation, illustration/icon and a working Return to Dashboard action.

- Coding & Technology is protected inside the learner area and also replaces the old public unfinished route.
- AI Learning applies only to the standalone navigation entry. Academic lesson generation, Practice, My Learning, saved history, marking and Bible Learning remain available.
- Learner Help and Settings are hidden from navigation and resolve safely when accessed by a protected direct route.

## 7. Answer-validation rules

All currently supported assessment questions are required text questions.

Frontend behavior:

- `trim()` determines whether a text answer is effectively empty.
- Final submission is blocked if any required answer is empty or whitespace-only.
- The validation summary reports the unanswered count and question numbers.
- Unanswered review cards are highlighted.
- “Go to Question” navigates to and focuses the first missing answer.
- Existing drafts remain intact and no submission request is sent during validation failure.
- Once all answers are present, the existing immutable confirmation and submission flow is unchanged.

Backend behavior:

- Submitted answer text is trimmed before a new immutable snapshot is stored.
- Unknown and duplicate question IDs retain their existing `422` behavior.
- New incomplete submissions return `422` with `unanswered_count` and `unanswered_question_ids`.
- Assignment cancellation/state checks still take precedence.
- Existing submitted records are not rewritten. Canonical comparison allows identical retries of historical locked content while conflicting retries remain `409`.
- Ownership, optimistic state transitions, request-id uniqueness, audit events, marking, parent review and release remain enforced.

## 8. Profile cleanup

Profile now reads `/auth/learner/me` and displays only:

- Parent-managed learner display name.
- CBC grade.
- Age group when one exists.
- A clear parent-managed information notice.
- Working View My Progress and Log Out actions.

Mock points, streaks, levels, achievements, goals, favorite subjects, avatar editing, identity editing and session-only preferences were removed. Learners cannot edit parent-owned identity fields.

## 9. Achievements versus My Progress decision

**Option B — consolidate into My Progress** was selected.

The previous Achievements screen had no persisted achievement engine and consisted of hardcoded points, badges, levels, dates and streaks. Its navigation entry is hidden and its legacy route redirects to My Progress.

My Progress now includes three transparent milestones:

- First released assessment result.
- Five released assessment results.
- Ten released assessment results.

They use `completed_assessments` from released-result analytics only. Generated questions, unreleased submissions, time-based streaks and invented points are not counted.

## 10. Navigation updates

Authenticated learners retain Home, Learn/My Learning, Practice, Assignments, My Subjects, Bible Learning, My Progress and Profile. Coding & Technology and standalone AI Learning remain visible but clearly lead to Coming Soon. Achievements, Help and Settings are hidden.

The desktop sidebar, mobile drawer, bottom navigation, active-route state and authentication guards remain consistent. Logout remains available on Profile.

## 11. API changes

Only `POST /revision/learner/{assessment_id}/submit` changed:

- Normalizes surrounding answer whitespace.
- Rejects incomplete required-answer snapshots with `422`.
- Preserves submitted-record idempotency and locking.

No endpoint, database model, migration or provider setting was added.

## 12. Security review

- Learner ownership continues through `ensure_assessment_access` and `require_learner`.
- Parent/admin routes and controls were not changed.
- Guardian consent, household AI controls, quota enforcement, global AI controls and model allowlisting remain backend-authoritative.
- Unreleased scores are still excluded from learner analytics and milestones.
- Parent-managed learner identity remains read-only to the learner.
- Screenshots use the synthetic “MVP Learner” account and contain no credentials, login ID, PIN, token or real family data.

## 13. Automated verification

| Check | Result |
| --- | --- |
| TypeScript | Passed |
| React unit tests | 27 files, 82 tests passed |
| Production build | Passed; 210 modules transformed |
| Focused assessment backend tests | 8 passed |
| Full backend regression | 125 passed; 3 existing deprecation warnings |
| Focused learner Playwright | 2 passed: desktop Chromium and Pixel 5 |
| Full isolated Playwright | 153 passed, 3 intentional project-specific skips |
| Dedicated ports/database | Frontend 5174, backend 8010, temporary SQLite database |
| AI/email | Mock AI, live processing disabled, fake email |
| Horizontal overflow | None in the affected desktop/mobile acceptance flows |

The three existing Playwright skips are intentional: the Bible visual suite and UI/UX audit own explicit viewport matrices in their Chromium projects, and the public desktop Kito-sidebar test does not apply to mobile navigation.

## 14. Visual evidence

### Coding & Technology Coming Soon

![Coding Coming Soon desktop](evidence/coding-coming-soon-desktop.jpg)

![Coding Coming Soon mobile](evidence/coding-coming-soon-mobile.jpg)

### Required-answer validation

![Required answer validation desktop](evidence/required-answer-validation-desktop.jpg)

![Required answer validation mobile](evidence/required-answer-validation-mobile.jpg)

### Real My Progress metrics and milestones

![Real progress desktop](evidence/real-progress-desktop.jpg)

![Real progress mobile](evidence/real-progress-mobile.jpg)

## 15. Active database preservation

All automated tests used disposable databases. Hashes were captured before implementation and after all tests; every active SQLite artifact remained byte-for-byte unchanged:

| File | Before and after SHA-256 |
| --- | --- |
| `digital_kids_assistant.db` | `0e5122090cee2375987cd9ae51aef2e7a88d240b475987edc744128aa61111bd` |
| `digital_kids_assistant.db-wal` | `69efa98f9edf0a6d898b51121f0f0d0fb65bb1b62fd96f73f0d9c2884e0b10ea` |
| `digital_kids_assistant.db-shm` | `d6b5be96c0bd3a461067d71f58634466931c52b13ec1904c10f5b0cab6db803b` |

The active database was not opened for migration, restored, checkpointed, reset, deleted or copied over.

## 16. Known limitations

- The current assessment generator exposes text questions only. Backend nonblank enforcement covers the existing schema; a future multiple-choice UI must add option-specific rendering before that question type is enabled.
- Legacy Profile, Achievements, Help, Settings and Coding implementation source files remain in the repository but are no longer routed to learners. Keeping them avoids a broad unrelated deletion.
- Visual rendering was exercised in Playwright Chromium/Desktop Chrome and Pixel 5 emulation, not physical devices or other browser engines.
- Automated screen-reader and axe-core testing remain future accessibility work.

## 17. Exact controlled staging scope

### Full-file candidates

- `frontend/src/components/learner/ComingSoonPage.tsx`
- `frontend/src/components/layout/Header.tsx`
- `frontend/src/components/layout/Sidebar.tsx`
- `frontend/src/pages/ProfilePage.tsx`
- `frontend/src/pages/ProgressPage.tsx`
- `frontend/src/pages/ProfilePage.test.tsx`
- `frontend/src/pages/ProgressPage.test.tsx`
- `frontend/src/pages/PracticeAnswerValidation.test.tsx`
- `frontend/src/pages/PracticeLearningModes.test.tsx`
- `frontend/src/styles/learner-experience.css`
- `frontend/tests/coding-technology.layout.spec.ts`
- `frontend/tests/learner-mvp-cleanup.spec.ts`
- `frontend/tests/learner-pages.spec.ts`
- `docs/mvp1-integration/learner-experience/01-mvp-learner-experience-cleanup.md`
- The six named JPEG files under `docs/mvp1-integration/learner-experience/evidence/`

### Selective-hunk candidates

These files contained unrelated work before this milestone and must not be staged wholesale:

- `backend/app/routes/assessment_workflow.py`: answer normalization, canonical retry comparison and required-answer rejection only.
- `frontend/src/App.tsx`: Coming Soon/protected learner route changes and obsolete imports only.
- `frontend/src/components/layout/AppLayout.tsx`: learner Coding, AI, Achievements and Profile destinations only; preserve earlier Bible/scroll/skip-link work separately.
- `frontend/src/pages/PracticePage.tsx`: remove technical mode state/UI and submit the existing approved general lesson mode; preserve earlier loading work separately.
- `frontend/src/pages/PracticeQuestionPage.tsx`: required-answer validation, focus recovery and unanswered styling hooks only; preserve earlier Bible/loading work separately.
- `frontend/src/styles/index.css`: the `learner-experience.css` import only.
- `frontend/tests/cbc-practice.spec.ts`: hidden-mode assertions only; preserve the earlier authentication expectation separately.
- `frontend/tests/learner-banner-layout-fixes.spec.ts`: Coding Coming Soon assertions only; preserve unrelated Bible layout work separately.
- `tests/test_assessment_workflow.py`: required-answer, whitespace normalization and idempotency regression hunks only.

### Explicit exclusions

- Active SQLite, WAL and SHM files.
- All migrations.
- Unrelated backend, Phase 4, Bible, authentication, assessment, UI/UX and discovery changes.
- Existing Phase 3D screenshots and documents.
- `frontend/dist`, Playwright reports, test-results, traces, Vite caches and TypeScript build metadata.
- The pre-existing untracked `PracticeQuestionPage.test.tsx`; this milestone's validation was isolated in `PracticeAnswerValidation.test.tsx`.

Nothing is staged, committed or pushed.

## 18. Acceptance recommendation

**GO.** The learner journey is simpler, unfinished features are contained, blank answers are blocked in both UI and API, displayed learner data is authoritative, assessment integrity and role boundaries remain intact, and the complete automated regression baseline passes.
