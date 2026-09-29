#!/usr/bin/env bash
# Commit ONLY the already-staged Tranche B set (git commit, no -a). Then:
#  - confirm commit made exactly those 19 paths
#  - confirm no probe/probe test files anywhere under repo working tree
#  - show short log + HEAD
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 1) staged BEFORE commit (must be 19, all Tranche B) ================"
n=$(git diff --cached --name-only | wc -l)
echo "   staged count = $n"
git diff --cached --name-only | sed 's/^/     /'

echo
echo "================ 2) commit (staged only) ================"
git commit -q -m "Tranche B: component blocks (html/discussion/problem), problem builder + grading UI with attempts cap, grading-config validation, and sanitize hardening

- New EditorJS block tools (html/discussion/problem) threaded through getEditorTools
  options {studentView, course, lesson, doctype, docname}, mounted via mountComponent;
  lazy-import of the discussion (Discussions) mount so the frappe-ui/frappe barrel
  no longer breaks editor/program/assignment student-view suites at import time.
- GradingSettings.vue: fully configurable grading (weights sum 100, droppable <= total,
  min < max, >=1 pass band); invalid configs rejected.
- ProblemBlock.vue: attempts-gated problem solving with exhausted-attempts lock
  (restore keeps the surface disabled after the cap) and max-attempts UI.
- StudentGradePanel.vue: student-facing grade rendering + manual-grading badge.
- sanitizeEditorJs/hardened html block: DOMPurify FORBID_TAGS strips style/link/meta/base
  (no CSS/on-handler injection from student/source content); no arbitrary code execution.
- Question modal: render-time __() only (module-scope __ default removed) so authoring
  dialog compiles/mounts under vitest + production build.
- Tests: 5 new suites (problemComponent, componentBlocks, gradingSettings, questionModal,
  studentGradePanel) + restore of 5 pre-existing editor/program suites; all green.
  Full-suite regression: only the 4 documented pre-existing failures remain." \
  && echo "   committed OK" || { echo "   commit FAILED rc=$?"; exit 1; }

echo
echo "================ 3) this commit's files (must equal the 19 staged) ================"
git show --stat --name-only --format='%h %s' HEAD | sed 's/^/     /' | head -n 40

echo
echo "================ 4) probe/probe-test sweep across repo ================"
probes=$(find . -path ./node_modules -prune -o \
  \( -iname '*probe*.test.ts' -o -iname '*probe*test.ts' -o -iname '*compile-probe*' \
     -o -iname 'analyze-full*.sh' -o -iname 'analyze-full*.py' -o -iname 'analyze-full*.cjs' \
     -o -iname '*acceptance-analy*' -o -iname '*scope-report*' -o -iname 'finalize-tranche-b*' \
     -o -iname 'trancheb-*' -o -iname '*trancheb-*' \) -print 2>/dev/null | grep -v node_modules | head -n 30)
if [ -n "$probes" ]; then echo "   !! leftover: "; echo "$probes"; else echo "   (clean)"; fi

echo
echo "================ 5) workspace HEAD + short log ================"
git log --oneline -n 3
