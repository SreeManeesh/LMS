#!/usr/bin/env bash
# Diagnostic: why might STUDENT view fail at runtime, when the same component
# tree passes vitest in isolation? Focus ONLY on the studentView=true threading
# + lazy mount + sanitize path. Authoritative container worktree.
set -u
B=/home/frappe/frappe-bench/apps/lms/frontend/src
U=$B/utils
C=$B/components

echo "================ 1) getEditorTools — the {studentView,...} threading (Lesson.vue -> BlockEditor -> tools) ================"
grep -nE 'studentView|getEditorTools|if \(studentView|else|doctype|docname|course|lesson|lazy|mountComponent|sanitizeEditorJs' "$U/index.js" | sed 's/^/     /' | head -n 20

echo
echo "================ 2) mountComponent — async/lazy mount guard; anything that could throw only in one mode ================"
grep -nE 'lazy|import\(|async|await|nextTick|studentView|config|mount|toRefs|onMounted|catch|then' "$U/mountComponent.js" | sed 's/^/     /' | head -n 16

echo
echo "================ 3) the 3 tools under studentView=true — any branch touching fields that only exist for teacher ================"
for t in htmlBlock discussionBlock problemBlock; do
  echo "   -- $t --"
  grep -nE 'studentView|course\.|lesson\.|doctype|docname|\.config|author|edit|delete|course_manager|is_moderator|teacher|owner|perms|role|user' "$U/$t.js" 2>/dev/null | sed 's/^/        /' | head -n 9
done

echo
echo "================ 4) ProblemBlock.vue — student branch render hazards ================"
grep -nE 'v-if|v-else|v-for|studentView|attempts|max_attempts|maxAttempts|done|exhausted|disabled|remaining|status|state\.|props\.|defineProps' "$C/ProblemBlock.vue" | sed 's/^/     /' | head -n 22

echo
echo "================ 5) Lesson.vue read-only branch — does it pass everything getEditorTools needs? ================"
grep -nE 'getEditorTools|studentView|doctype|docname|lesson|course|doctype|sanitize|BlockEditor|readOnly|read-only|disabled' "$B/pages/Lesson.vue" | sed 's/^/     /' | head -n 14
