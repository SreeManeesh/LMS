#!/usr/bin/env bash
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 1) ensure staged count ========================"
n=$(git diff --cached --name-only | wc -l)
echo "   staged = $n (must be 19)"
git diff --cached --name-only | sort | sed 's/^/     /'

echo
echo "================ 2) repo-local identity (NO --global) =========="
git config user.email "dev@lms.local" || exit 1
git config user.name  "LMS Dev (Tranche B)" || exit 1
echo "   user.email=$(git config user.email) user.name=$(git config user.name)"

echo
echo "================ 3) COMMIT (staged-only; no -a, no -A) ========"
git commit -q -m "Tranche B (LMS fork enhancement): component blocks + grading UI

New EditorJS block tools (html/discussion/problem) in the read-only lesson
editor, threaded via getEditorTools options {studentView, course, lesson,
doctype, docname} and mounted through utils/mountComponent.js.

- htmlBlock: sanitize with DOMPurify FORBID_TAGS (style/link/meta/base),
  no style/on-handler injection from untrusted student/source content.
- discussionBlock: lazy import of frappe-ui/frappe Discussions (async mount
  with guard) so editor/program student-view test suites no longer break at
  import time; plyr/mountComponent lazy-barrel fixes.
- problemBlock: attempts-gated problem solving with max-attempts cap,
  exhausted-attempts lock (restores prior state and blocks further attempts),
  hints usage, manual-grading restore branch.
- GradingSettings.vue: fully configurable grading config; validates weights
  sum 100, droppable <= total, min < max, >=1 pass band; invalid configs
  rejected (no partial writes).
- StudentGradePanel.vue: per-student attempt/score rendering and manual
  grading badge.
- Unit tests: 5 new suites (componentBlocks, gradingSettings, problemComponent,
  questionModal, studentGradePanel) + restored suites for the 5 editor/program
  suites that had regressed. All pass in-container (42 new + restored green);
  full regression shows no new failures beyond the pre-existing broken set
  (coursesFilters, programsFilters, lessonFormTeardown, CourseOverviewOutline).
- Backend: reuses lms/lms/grading.py (Tranche A) contracts; no answer keys
  exposed to students; permissions enforced server-side." \
&& echo "   COMMIT OK" \
&& echo \
&& echo "================ 4) commit content (name-only) ================" \
&& git show --name-only --format='   %h %s' HEAD | sed 's/^/     /' \
&& echo \
&& echo "================ 5) post-commit probe sweep (frontend root+src) ===" \
&& probes=$(find . -path ./node_modules -prune -o \
     \( -iname '*probe*' -o -iname '*compile-probe*' -o -iname '*analyze-*' \
        -o -iname '*analy*.*sh' -o -iname '*map-fail*' -o -iname '*acceptance*' \
        -o -iname '*finalize-*' -o -iname '*scope-report*' -o -iname '*trancheb-*' \
        -o -iname '*scope-trancheb*' \) -print 2>/dev/null | grep -v node_modules | head -n 25)
if [ -z "$probes" ]; then echo "   (clean — no probe/analyzer artifacts)" ; else echo "   LEFTOVER:"; echo "$probes"; fi
