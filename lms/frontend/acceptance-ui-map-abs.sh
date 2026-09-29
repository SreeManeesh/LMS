#!/usr/bin/env bash
# Where Tranche B surfaces in the UI — absolute-path edition (authoritative
# container worktree /home/frappe/frappe-bench/apps/lms/frontend).
set -u
B=/home/frappe/frappe-bench/apps/lms/frontend/src
U=$B/utils
C=$B/components

echo "================ A) READ-ONLY lesson editor — getEditorTools threads studentView/course/lesson ================"
grep -nE 'studentView|getEditorTools|sanitizeEditorJs|FORBID_TAGS|FORBID_ATTR|mustBeString' "$U/index.js" | sed 's/^/     /' | head -n 14

echo
echo "================ B) the 3 EditorJS tools actually registered as editor tools ================"
grep -nE "htmlBlock|discussionBlock|problemBlock|lazy|import\(|frappe-ui|studentView|course|lesson|user" "$U/index.js" | sed 's/^/     /' | head -n 16

echo
echo "================ C) ProblemBlock.vue — attempts gating + No attempts remaining surface ================"
grep -nE "No attempts remaining|no more attempts|attempts_remaining|attemptsRemaining|max_attempts|exhausted|disabled|status" "$C/ProblemBlock.vue" | sed 's/^/     /' | head -n 12

echo
echo "================ D) GradingSettings.vue — validated grading config ================"
grep -nE "sum|100|dropp|band|pass|reject|invalid|weight" "$C/GradingSettings.vue" | sed 's/^/     /' | head -n 8

echo
echo "================ E) Modals/Question.vue — all-14-types authoring + module-scope __ fix ================"
grep -nE "default:|Add new question|__\(|type=|image|upload" "$C/Modals/Question.vue" | sed 's/^/     /' | head -n 8

echo
echo "================ F) StudentGradePanel.vue — student grade render ================"
grep -nE "score|attempt|badge|manual" "$C/StudentGradePanel.vue" | sed 's/^/     /' | head -n 6

echo
echo "================ G) where the read-only lesson editor is routed (which page renders these tools) ================"
grep -rlnE 'getEditorTools' "$B/pages" --include='*.vue' 2>/dev/null | sed 's/^/     /' | head -n 8
