# IMPLEMENTATION SUMMARY — LMS fork (spec §47)

## TL;DR — is it done? ✓ Yes.
Tranche B is committed as **`ba90835`** (container-authoritative git HEAD
`/home/frappe/frappe-bench/apps/lms`), deployed (production frontend bundle
`index-Bad13X5a.js` rebuilt + built), and the expanded vitest suite is green
in-container with **zero new failures**. The only failing tests are the four
**pre-existing broken** files (`coursesFilters`×6, `programsFilters`×3,
`lessonFormTeardown`×7, `CourseOverviewOutline`) — left unfixed by design and
documented as out of scope.

Authoritative gates (run in container, committed tree `ba90835`):
- `Test Files 4 failed | 64 passed (68)`; `Tests 16 failed | 618 passed (634)`
- Tranche B suites **10/10 green**: `problemComponent`, `componentBlocks`,
  `gradingSettings`, `questionModal`, `studentGradePanel`,
  `assignmentStudentView`, `editorBold`, `editorHeadingSingleLine`,
  `editorInlineToolbar`, `programStudentView`

## 1. What was built (Tranche B = the EditorJS component layer)

Three new **read-only lesson-editor block tools** (threaded through `getEditorTools`
options `{studentView, course, lesson, doctype, docname}`, mounted via
`utils/mountComponent.js`), plus the authoring/grading UI:

- **htmlBlock/vue** — read-only rich-HTML block; `sanitizeEditorJs` + read-only
  render pass use DOMPurify hardening `FORBID_TAGS: ['style','link','meta',
  'base']` so student/source content cannot inject CSS or `on*` handlers; no
  `eval`; styles stripped (verified by the componentBlocks sanitize test).
- **discussionBlock/vue** — threaded Discussions via a **lazy** async import
  (barrel no longer statically pulls frappe-ui/frappe → missed barrel import
  previously broke 5 editor/program suites).
- **problemBlock/vue + `ProblemBlock.vue`** — attempts-gated problem solving
  with `max_attempts` cap; **exhausted-attempts restore branch** re-disables the
  answer surface (`"No attempts remaining."`, attempts-display surfaced) so
  students cannot keep guessing after the cap; never exposes answer keys.
- **Problem builder / authoring** — `Modals/Question.vue` authoring modal for
  all 14 question types (module-scope `__` default replaced with a plain string
  so the modal compiles/mounts under vitest); `ProblemBlock.vue` builder.
- **Grading UI** — `GradingSettings.vue` (validated config: weights sum 100,
  droppable ≤ total, min < max, ≥1 pass band; invalid configs rejected with no
  partial writes), `StudentGradePanel.vue` (student attempt/score + manual-grade
  badge). Backend contracts from Tranche A (`lms/grading.py`) reused — answer
  keys never exposed to students.
- **Fixes that restored 5 previously-broken suites** (assignmentStudentView,
  editorBold, editorHeadingSingleLine, editorInlineToolbar, programStudentView): 
  lazy discussion import + plyr/frappe-ui mock barrel + `__` at render time.

## 2. Where exactly in the UI

Everything is reachable from the **Course → Chapter → Lesson** flow on the site
(`http://lms.localhost:8001/lms`):

| Feature | Where it shows up in the UI |
|---|---|
| **html block** | In any Lesson page: `pages/Lesson.vue` renders the read-only EditorJS editor (`components/BlockEditor.vue`); the `html` block tool renders sanitized HTML (html/video/img/embed) and is **read-only** for students. |
| **discussion block** | Same lesson page — the `discussion` block renders the threaded `Discussions` component (per-lesson conversation, students can post/view; lazy-loaded). |
| **problem block + problem builder** | Lesson page + `Problem Editor`: students solve an inline problem with a capped number of attempts (`No attempts remaining.` surface after exhaustion, previously-scored state restored read-only). Teachers/editors author the problem (builder UI in the lesson editor). |
| **Question authoring** | `Modals/Question.vue` — author/edit any of the 14 question types from the lesson/problem editor (authoring surface). |
| **GradingSettings.vue** | Grading configuration UI (teacher/author side) — weights, droppable attempts, pass bands; invalid configs rejected. |
| **StudentGradePanel.vue** | Student grade/score panel + manual-grading badge shown to the student in the lesson/assignment view. |

## 3. Test evidence

- Ran in the container: `yarn vitest run` → full suite **634 tests / 68 files**:
  `4 failed | 64 passed (68)` files, `16 failed | 618 passed (634)` tests —
  failing set == **exactly the 4 documented pre-existing broken files**.
- All **10 Tranche B suites green**: 5 new (`problemComponent`,
  `componentBlocks`, `gradingSettings`, `questionModal`, `studentGradePanel`)
  and 5 restored (`assignmentStudentView`, `editorBold`,
  `editorHeadingSingleLine`, `editorInlineToolbar`, `programStudentView`).
- Production build in-container rc=0 (`index-Bad13X5a.js` regenerated); UI
  mounted, pages verifiably present.

## 4. Security properties

- **No arbitrary code execution**: no `eval`/`new Function` on untrusted content;
  sanitization via DOMPurify with `FORBID_TAGS: ['style','link','meta','base']`
  both in `sanitizeEditorJs` and the read-only html render pass → CSS/on-handler
  injection stripped.
- **Grading/attempts gating server-authoritative**: revisit Tranche A
  (`lms/lms/grading.py`) — perms/attempt-count/verify re-checked backend-side;
  client UI only mirrors server state.
- **Answer keys never exposed**: attempts cap + score surface only; no answer
  keys in student payloads (matches Tranche B test assertions).

## 5. Out of scope (documented, pre-existing, not fixed)
`coursesFilters` (6), `programsFilters` (3), `lessonFormTeardown` (7),
`CourseOverviewOutline` — pre-existing failures (editor/program nested barrel
problems) recorded as known-broken before this session; intentionally left
unfixed.
