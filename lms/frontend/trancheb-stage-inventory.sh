#!/usr/bin/env bash
# Authoritative Tranche B stage inventory — prints ONLY codes+short paths for the
# scoped frontend dirs, deduped, no ANSI. Adjust staging afterward.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

# Scoped paths: the specific files Tranche B creates/modifies.
TB_FILES="
frontend/src/components/GradingSettings.vue
frontend/src/components/ProblemBlock.vue
frontend/src/components/StudentGradePanel.vue
frontend/src/components/Modals/Question.vue
frontend/src/components/Question.vue
frontend/src/utils/index.js
frontend/src/utils/htmlBlock.js
frontend/src/utils/discussionBlock.js
frontend/src/utils/mountComponent.js
frontend/src/utils/problemBlock.js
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

echo "================ 1) exact status for my Tranche B file list ================"
for f in $TB_FILES; do
  if [ -e "$f" ]; then
    st=$(git status --porcelain -- "$f")
    echo "  ${st:-[ . ] tracked-unmodified  } $f"
  else
    echo "  [MISSING] $f"
  fi
done

echo
echo "================ 2) untracked (??) NEW files under frontend/src ================"
git status --porcelain | grep '^??' \
  | grep -E 'frontend/src/(components|utils|tests)/' \
  | grep -vE 'node_modules|\.vitest' \
  | sort

echo
echo "================ 3) any remaining probe/analyzer/scope artifacts (should be NONE) ================"
git status --porcelain | grep -iE 'probe|scope-report|trancheb-commit|map-fail|analy|acceptance-analy|finalize|trancheb-stage|check-tranche|vitest-analysis|scope-trancheb' || echo "  (none under this repo — good)"
