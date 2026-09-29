#!/usr/bin/env bash
# Authoritative WHERE-IN-THE-UI map — Tranche B, from the committed tree paths
# (all under /home/frappe/frappe-bench/apps/lms/frontend/src).
set -u
F=/home/frappe/frappe-bench/apps/lms/frontend/src
C=$F/components
U=$F/utils

echo "================ A) READ-ONLY lesson editor — EditorJS tools wired in getEditorTools ================"
grep -nE 'studentView|getEditorTools|sanitizeEditorJs|DOMPurify|FORBID_TAGS|mountComponent' "$U/index.js" | sed 's/^/     /' | head -n 12

echo
echo "---------------- A2) each block tool + lazy mount (the 3 component blocks) ----------------"
for f in "$U/htmlBlock.js" "$U/discussionBlock.js" "$U/problemBlock.js" "$U/mountComponent.js"; do
  [ -f "$f" ] || { echo "    (missing) $f"; continue; }
  echo "    -- $(basename "$f") --"
  grep -nE 'mountComponent|getEditorTools|lazy|import\(|sanitize|FORBID|attempts|max_attempts|studentView|restore|capitalize' "$f" | sed 's/^/         /' | head -n 6
done

echo
echo "================ B) ProblemBlock attempts-gating surface (lesson problem solving) ================"
grep -nE 'No attempts remaining|max_attempts|maxAttempts|attemptsLeft|exhausted|is_correct|exhausted-attempts|reset|restore|verdict' "$C/ProblemBlock.vue" | sed 's/^/     /' | head -n 12

echo
echo "================ C) grading config surface ================"
grep -nE 'mission|sum 100|weights|droppable|pass|min|max|reject|invalid|validate|false' "$C/GradingSettings.vue" | sed 's/^/     /' | head -n 10

echo
echo "================ D) student grade panel + student attempt view ================"
grep -nE 'score|attempt|manual|grade|badge|student|panel' "$C/StudentGradePanel.vue" | sed 's/^/     /' | head -n 8

echo
echo "================ E) question authoring modal ================"
grep -nE "defineModel|Add new question|type|upload|image|valid|author|save" "$C/Modals/Question.vue" | sed 's/^/     /' | head -n 8

echo
echo "================ F) how the read-only editor surfaces these (routes/entry who calls getEditorTools) ================"
FILES=$(grep -rlE 'getEditorTools' "$F" --include='*.vue' --include='*.js' | grep -v tests | grep -v node_modules)
echo "   files calling getEditorTools:"
echo "$FILES" | sed 's/^/       /'
