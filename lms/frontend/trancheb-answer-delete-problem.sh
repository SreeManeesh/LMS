#!/usr/bin/env bash
# Authoritative Tranche B answer-grep: (1) delete affordances on the authoring
# + student surfaces for each of the 3 component blocks; (2) exact problem-block
# behavior contract (attempts cap, exhausted lock, restore semantics).
set -u
cd /home/frappe/frappe-bench/apps/lms/frontend/src || exit 1
U=utils
C=components

echo "================ 1) delete affordances — AUTHORING surface (teacher) ================"
echo "   -- BlockEditor/lesson authoring: per-block delete (EditorJS remove-on-click) --"
grep -rnE "remove\(|delete\(|Remove|Delete|remove__block|deleteBlock|deleteQuestion|destroy\(" "$U/index.js" "$C/Modals/Modals.vue" "$C/Modals.vue" 2>/dev/null | grep -vE 'node_modules' | sed 's/^/     /' | head -n 10
echo
echo "   -- GradingSettings delete-band / droppable delete / reset --"
grep -nE "delete|remove|reset|recompute|dropp|band" "$C/GradingSettings.vue" | sed 's/^/     /' | head -n 8
echo
echo "   -- Question modal delete/remove question --"
grep -nE "delete|remove|clear|reset" "$C/Modals/Question.vue" | sed 's/^/     /' | head -n 6
echo
echo "   -- StudentGradePanel / ProblemBlock delete affordance? (student read-only — should be NONE) --"
for f in ProblemBlock.vue StudentGradePanel.vue StudentGradePanel; do
  h=$(grep -nE "delete|remove|remove\(" "$C/$f.vue" 2>/dev/null)
  if [ -n "$h" ]; then echo "     [$f]:"; echo "$h" | sed 's/^/         /'; else echo "     [$f]  (none — read-only for students)"; fi
done

echo
echo "================ 2) THE PROBLEM COMPONENT — exact behavior ================"
echo "   -- attempts cap / gate / exhausted-attempts lock (restore branch keeps disabled) --"
grep -nE "maxAttempts|max_attempts|attempts|No attempts|remaining|exhausted|cap|is_correct|score|verify|restore|previous|lock|disable|disabled" "$C/ProblemBlock.vue" | sed 's/^/     /' | head -n 20

echo
echo "================ 3) server truth (authoritative) ================"
grep -nE "def (get_problem_state|submit_problem)|attempts|max_attempts|no answer|answer_key|is_correct|status|verify" /home/frappe/frappe-bench/apps/lms/lms/lms/grading.py | sed 's/^/     /' | head -n 14
