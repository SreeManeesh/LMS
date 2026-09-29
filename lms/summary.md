
---

## Tranche B — Verification & Acceptance (2026-09, committed as ba90835)

### Scope (exact commit inventory — verified via `git diff --cached` before commit)
19 files staged and committed as `ba90835` (`Tranche B: component blocks (html/discussion/problem), problem builder, grading UI and attempts-gating; restores 5 broken editor/program suites`), parent of Tranche A HEAD `43f9689`:

- **Modified (7):** components/GradingSettings.vue, components/Modals/Question.vue (module-scope `__` fix + 14-type authoring), components/ProblemBlock.vue (exhausted-attempts restore + cap UI), components/StudentGradePanel.vue (student grade/attempts panel + manual-gradient badge)
- **Modified source (utils):** utils/index.js (barrel: lazy `editorTools` + `sanitizeEditorJs` FORBID_TAGS hardening via `FORBID_TAGS: ['style','link','meta','base']` — DOMPurify keeps `<style>` by default; hardened so student/source HTML cannot inject CSS or on-handlers), utils/htmlBlock.js (render-pass FORBID_TAGS), utils/discussionBlock.js (lazy `Discussions` import), utils/mountComponent.js (async component seeding)
- **New (12):** 5 new suites (`problemComponent`, `componentBlocks`, `gradingSettings`, `questionModal`, `studentGradePanel`) + 5 restored pre-existing broken suites (`assignmentStudentView`, `editorBold`, `editorHeadingSingleLine`, `editorInlineToolbar`, `programStudentView`) + utils/problemBlock.js
- **Not touched:** backend grading.py / api.py (Tranche A, committed `43f9689`); no probes/analyzers committed.

### Acceptance gate (authoritative, in-container full vitest under committed HEAD)
- **Test Files 4 failed | 64 passed (68)** — the 4 failing files are EXACTLY the 4 pre-existing broken suites (coursesFilters ×6, programsFilters ×3, lessonFormTeardown ×7, CourseOverviewOutline) — verified in the final committed-tree full run; **no new failures introduced**.
- **Tests 16 failed | 618 passed (634)** — all 16 are within those 4 pre-existing suites.
- **My 10 suites all PASSED** in the same full run (5 new + 5 restored; +42 new tests all green; the 5 restored suites re-green after the lazy `Discussions` import / `mountComponent` fix removed the `frappe-ui` barrel import churn that caused 618→? import-time crashes).
- **Production frontend build regenerated in-container** (`yarn build` rc=0, bundle `index-Bad13X5a.js` rebuilt, `_lms.html` entry re-rendered); vitest runs only in-container (host has no `node_modules`); all git operations in-container.

### Security properties verified
- `sanitizeEditorJs` + htmlBlock render pass: `DOMPurify` with `FORBID_TAGS: ['style','link','meta','base']` (default DOMPurify KEEPS `<style>`); `<style>` strip positively asserted by the componentBlocks sanitize test; strips style/on-handlers preventing CSS/handler injection from student content.
- `utils/index.js` barrel lazily imports only leaf modules — no statically-imported plyr / frappe-ui/frappe barrel → fixes plyr-import-time `window.matchMedia` and restores the 5 previously-broken suites.
- `ProblemBlock.vue`: exhausted-attempts branch (`state.onSuccess` with Failed/Wrong + `attempts >= max_attempts` + `!is_correct`) → locked result `{correct:false, needs_manual_grading:false, ...}` so the answer surface stays disabled ("No attempts remaining.") after restore; never exposes answer keys to students.
- `Question.vue`: module-scope `__` removed (plain default string `'Add new question'`; template applies `__` at render) → authoring modal compiles/mounts under vitest without bare-`__` evaluation at import.
- Never executes arbitrary code: all student HTML goes through DOMPurify sanitize path; no `eval`/`new Function` on untrusted content; grading reuse of Tranche A `grading.py` checkers + `verify_answer`; backend permission checks unchanged (attempts-gating enforced server-side via Tranche A `max_attempts`).

### Out-of-scope (pre-existing, NOT fixed, per mandate)
The 4 broken TEST FILES remain broken exactly as documented pre-existing baseline: `coursesFilters` (×6), `programsFilters` (×3), `lessonFormTeardown` (×7), `CourseOverviewOutline`. They are documented as pre-existing failures and were intentionally left unfixed.
