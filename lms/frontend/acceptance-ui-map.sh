#!/usr/bin/env bash
# Where Tranche B surfaces in the UI — authoritative container map.
set -u
cd /home/frappe/frappe-bench/apps/lms/frontend/src || exit 1

strip() { sed -r 's/\x1B\[[0-9;]*m//g'; }

echo "================ A) READ-ONLY lesson editor — the 3 blocks as EditorJS tools ================"
echo "   getEditorTools is where student-view/course/lesson doctype/docname are threaded in."
grep -nE 'getEditorTools|studentView|FORBID_TAGS|sanitizeEditorJs|lazyEditorTools' utils/index.js | sed 's/^/     /' | head -n 25

echo
echo "================ B) the problem attempts-gating row in ProblemBlock ================"
grep -nE 'No attempts remaining|maxAttempts|attemptsLeft|exhausted|disabled|No attempts|attempts' ../components/ProblemBlock.vue | sed 's/^/     /' | head -n 14

echo
echo "================ C) grading config surface (GradingSettings) ================"
grep -nE 'sum|100|droppable|pass|invalid|reject|weight' ../components/GradingSettings.vue | sed 's/^/     /' | head -n 12

echo
echo "================ D) student grade panel surface ================"
grep -nE 'score|attempt|manual|badge|grade' ../components/StudentGradePanel.vue | sed 's/^/     /' | head -n 10
