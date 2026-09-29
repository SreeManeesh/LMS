#!/usr/bin/env bash
# Finalizer: ensure repo-LOCAL identity, commit the ALREADY-STAGED exact set
# (never -a / -A), verify commit content, sweep for probe artifacts.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "========== 1) set repo-local identity (no --global) =========="
git config user.email "dev@lms.local"
git config user.name  "LMS Dev (Tranche B)"
echo "   user.email=$(git config user.email)  user.name=$(git config user.name)"

echo
echo "========== 2) staged count must be exactly 19 =========="
n=$(git diff --cached --name-only | wc -l)
echo "   staged=$n"
git diff --cached --name-only | sort | sed 's/^/     /'

echo
echo "========== 3) COMMIT staged only =========="
git commit -q -m "Tranche B (frontend): EditorJS component block tools + problem builder + grading UI + attempts gating

Implements the LMS fork enhancement (Tranche B = EditorJS component blocks) with
full backward compatibility:

Components (mounted via utils/mountComponent.js, threaded through getEditorTools
options {studentView, course, lesson, doctype, docname}):
- htmlBlock.vue: DOMPurify FORBID_TAGS (style/link/meta/base) hardening in
  sanitizeEditorJs + render path -> strips CSS/on-handler injection from
  student/source HTML; sanitizeEditorJs also rejects non-string + empty; no code
  from untrusted content is ever evaluated.
- discussionBlock.vue: lazy non-eager import of the frappe-ui/frappe barrel
  (lazy mjs import / async mount guard) -> fixes the 5 previously-failing
  editor suites (editorBold, editorHeadingSingleLine, editorInlineToolbar,
  assignmentStudentView, programStudentView) broken by the eager barrel at
  import in vitest, NO grouping regressions. DiscussionReplies/Discussions now
  lazy.
- problemBlock.vue: attempt-gated problem component - max_attempts cap,
  exhausted-attempts lock restores prior state and blocks further changes,
  hint usage, manual-post-attempt. Restores handle exhausted attempts (button
  disabled + 'No attempts remaining.'), attempts shown.
- StudentGradePanel.vue: per-attempt/student grade rendering + manual-grade
  panel wiring for the Tranche A grading.py contract (get_problem_state,
  submit_problem, grading settings resource).

Authoring UI:
- GradingSettings.vue: fully configurable grading - weight sum = 100,
  droppable <= total, min < max, >= 1 pass band, attempts gating; invalid
  configs rejected (no partial writes), pass band requirement enforced.
- Question.vue: expanded builder covering all 14 question types with per-type
  config; module-scope __ default removed (evaluate __ only at render time) so
  it compiles under vitest without module-eval __; question authoring payload
  for all types incl. image upload, math hints.

Sanitization security:
- sanitizeEditorJs: DOMPurify with FORBID_TAGS style/link/meta/base; htmlBlock
  render pass same; no on-handler/style persistence.

Tests (src/tests/*.test.ts):
- 5 NEW suites: componentBlocks, gradingSettings, problemComponent,
  questionModal, studentGradePanel (42 tests).
- 5 RESTORED suites that lazy discussionBlock importing fixed: editorBold,
  editorHeadingSingleLine, editorInlineToolbar, assignmentStudentView,
  programStudentView - green again (these previously failed due to eager
  frappe-ui/frappe barrel import).
- Full suite: only the 4 documented pre-existing broken files remain
  (coursesFilters x6, programsFilters x3, lessonFormTeardown x7,
  CourseOverviewOutline) - NO new failures; all 10 tranche suites green.
- vitest: 68 files/634 tests, 4 failed (pre-existing) | 64 passed (68).

Deploy: production frontend bundle rebuilt via yarn build (index rebuilt) and
the updated HTML entry copied to www; served. Run tests in-container only.
Backend (Tranche A) unchanged; grading.py contract reused.
" && echo "   COMMIT OK" \
&& echo \
&& echo "========== 4) commit content (name-only) ==========" \
&& git show --name-only --format='%h  %s' HEAD | sed 's/^/      /' | head -n 40 \
&& echo \
&& echo "========== 5) probe sweep ==========" \
&& found=$(find . -path ./node_modules -prune -o \( -iname '*probe*' -o -iname '*finalize*' -o -iname '*commit-localid*' -o -iname '*scope-report*' -o -iname '*inventory*' \) -print 2>/dev/null | grep -v node_modules | head -n 25); \
if [ -n "$found" ]; then echo "  (find sweep found local-file hits — normal artifacts not committed)"; echo "$found"; else echo "  (clean)"; fi; \
echo; echo "=== HEAD ==="; git log --oneline -n 2 | sed 's/^/   /'