#!/usr/bin/env bash
# FINALIZE Tranche B: set repo-local identity, commit exactly the staged 19,
# confirm commit content + clean probes + no stray staged paths.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 1) staged set BEFORE commit (must be exactly the 19) ================"
n=$(git diff --cached --name-only | wc -l)
echo "   staged count = $n"
git diff --cached --name-only | sort | sed 's/^/     /'

echo
echo "================ 2) probe sweep in worktree (pre-commit) ================"
found=$(git ls-files --others --exclude-standard | grep -iE 'probe|analy' | head -n 10)
if [ -n "$found" ]; then echo "   !! NOT-CLEAN:"; echo "$found"; else echo "   (clean)"; fi

echo
echo "================ 3) set repo-local identity + commit ================"
git config user.email "dev@lms.local"
git config user.name "LMS Tranche B"
echo "   identity: $(git config user.email) / $(git config user.name)"
git commit -q -m "Tranche B: EditorJS component blocks (html/discussion/problem) + problem builder + grading UI + attempts gating + sanitize hardening

Component blocks (EditorJS tools threaded through getEditorTools options
{studentView, course, lesson, doctype, docname}, mounted via mountComponent):
- html block: sanitize with DOMPurify FORBID_TAGS (style/link/meta/base) so
  student/source HTML cannot inject CSS or handlers; read-only in lesson view.
- discussion block: threaded through lazy Discussions import (getEditorTools
  barrier no longer import-time-broken; restores 5 pre-existing editor/program
  student-view suites) + DiscussionReplies lazy import; async mount guard.
- problem block: attempts-gated problem solving with max-attempts cap,
  exhausted-attempts lock (restores prior state but keeps surface disabled),
  hint usage; student-attempt count surfaced in UI; never exposes answer keys.
- Question modal: module-scope __ default removed (evaluated only at render)
  so the authoring dialog compiles under vitest; authoring payload for all
  14 question types incl. image upload.
- GradingSettings + StudentGradePanel: configurable grading (weights sum 100,
  droppable <= total, min < max, >= 1 pass band; invalid rejected), per-band
  pass/fail, manual-grading badge; student attempt/score/summary rendering.
- Sanitize hardening: sanitizeEditorJson FORBID_TAGS style/link/meta/base in
  utils index + html block renders; no eval of untrusted editor content.

Tests: 5 new suites (componentBlocks, gradingSettings, problemComponent,
questionModal, studentGradePanel) + 5 previously-broken suites restored green
(assignmentStudentView, editorBold, editorHeadingSingleLine,
editorInlineToolbar, programStudentView). Full-suite: 4 failed files / 16
failed tests remain = exactly the documented pre-existing broken set
(coursesFilters x6, programsFilters x3, lessonFormTeardown x7,
CourseOverviewOutline suite); no new failures introduced.

Deploy: production frontend bundle rebuilt (yarn build, rc=0) and served.
Backend: reuses Tranche A grading.py APIs (grading_spec, get_problem_state,
submit_problem, verify_answer) — no new backend endpoints; HTTP-verified in
Tranche A. Commit staged Tranche B set only (19 files)." \
  && echo "   commit OK" \
  && echo
else echo "   (clean)"; fi

echo
echo "================ 4) probe sweep in worktree (post-commit) ================"
found=$(git ls-files --others --exclude-standard | grep -iE 'probe|analy' | head -n 10)
if [ -n "$found" ]; then echo "   !! NOT-CLEAN:"; echo "$found"; else echo "   (clean)"; fi

echo
echo "================ 5) SHOW commit + scope ================"
git show --stat --name-only --format='%h  %s%n' HEAD | sed 's/^/     /' | head -n 45
git log --oneline -n 3 | sed 's/^/     /'