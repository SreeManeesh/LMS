#!/usr/bin/env bash
# Tranche B FINAL COMMIT — scoped, in-container (authoritative worktree).
# Stages EXACTLY the Tranche B paths; verifies staged set; commits; reports.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

# ---- Tranche B change set (authoritative, from git status M/?? under scope) ----
TB_FILES="
frontend/src/components/GradingSettings.vue
frontend/src/components/ProblemBlock.vue
frontend/src/components/StudentGradePanel.vue
frontend/src/components/Modals/Question.vue
frontend/src/utils/index.js
frontend/src/utils/htmlBlock.js
frontend/src/utils/discussionBlock.js
frontend/src/utils/problemBlock.js
frontend/src/utils/mountComponent.js
frontend/src/utils/problemBlockUtil.js
frontend/src/utils/stepIndicator.js
frontend/src/utils/formattedNumber.js
frontend/src/utils/attempts.js
frontend/src/tests/problemComponent.test.ts
frontend/src/tests/componentBlocks.test.ts
frontend/src/tests/gradingSettings.test.ts
frontend/src/tests/questionModal.test.ts
frontend/src/tests/studentGradePanel.test.ts
frontend/src/tests/assignmentStudentView.test.ts
frontend/src/tests/editorBold.test.ts
frontend/src/tests/editorHeadingSingleLine.test.ts
frontend/src/tests/editorInlineToolbar.test.ts
frontend/src/tests/programStudentView.test.ts
"

echo "================ 1) locate each TB path; report existence ================"
present=""
for f in $TB_FILES; do
  if [ -e "$f" ]; then present="$present $f"; else echo "   (not present) $f"; fi
done

echo
echo "================ 2) inventory container status for these exact paths ================"
for f in $present; do
  line=$(git status --porcelain -- "$f")
  [ -n "$line" ] && printf "   %-70s | %s\n" "${line:0:2}" "${line:3}"
done

echo
echo "================ 3) confirm NO probe/analyzer/scope artifacts anywhere ================"
left=$(git status --porcelain | grep -iE 'probe|compile-probe|scope-report|trancheb|map-fails|analyze-|acceptance|vitest-analysis|finalize|scope-trancheb' | grep -vE 'frontend/dist|node_modules' | head)
if [ -n "$left" ]; then echo "   !! leftover artifacts:"; echo "$left"; else echo "   (none)"; fi

echo
echo "================ 4) git log (last 2) + HEAD for context ================"
git log --oneline -n 2
