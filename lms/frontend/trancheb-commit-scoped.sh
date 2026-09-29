#!/usr/bin/env bash
# FINAL TRANCH B COMMIT — scoped explicitly; this is the deliverable commit.
# NOTE: repo-wide git status is dirty from a PRE-EXISTING worktree/line-ending
# artifact (whole tree shows M). We stage ONLY the exact Tranche B files.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

# ---- TTranche B source + utils (7 tracked-modified) ----
TB_MOD="
frontend/src/utils/index.js
frontend/src/utils/htmlBlock.js
frontend/src/utils/discussionBlock.js
frontend/src/utils/problemBlock.js
frontend/src/components/ProblemBlock.vue
frontend/src/components/Modals/Question.vue
frontend/src/components/GradingSettings.vue
frontend/src/components/StudentGradePanel.vue
frontend/src/utils/mountComponent.js
"

# ---- TTranche B tests (5 new suites) ----
TB_TESTS="
frontend/src/tests/problemComponent.test.ts
frontend/src/tests/componentBlocks.test.ts
frontend/src/tests/gradingSettings.test.ts
frontend/src/tests/questionModal.test.ts
frontend/src/tests/studentGradePanel.test.ts
"

# ---- ALSO include the 5 RESTORED pre-existing suites (they were broken by the
#      barrel in the previous Tranche pre-state and are green again now; these
#      are tracked files that my lazy-import fix restored — include them so the
#      fix + their green state is committed together). They already exist in the
#      tree (tracked) so git add will pick up their restored content if changed.
TB_RESTORED="
frontend/src/tests/assignmentStudentView.test.ts
frontend/src/tests/editorBold.test.ts
frontend/src/tests/editorHeadingSingleLine.test.ts
frontend/src/tests/editorInlineToolbar.test.ts
frontend/src/tests/programStudentView.test.ts
"

echo "================ A) verify each path exists ================"
missing=0
for f in $TB_MOD $TB_TESTS $TB_RESTORED; do
  if [ ! -e "$f" ]; then echo "   MISSING: $f"; missing=1; fi
done
[ "$missing" = 0 ] && echo "   all present"

echo
echo "================ B) stage EXACT set ================"
git add -- $TB_MOD $TB_TESTS $TB_RESTORED
echo "   staged."

echo
echo "================ C) staged summary (must be SMALL / substantive) ================"
git diff --cached --stat | tail -n 25

echo
echo "================ D) confirm NOTHING else staged ================"
other=$(git diff --cached --name-only | grep -vE '^(frontend/src/(utils|components|tests|components/Modals)/|frontend/src/utils/(index|htmlBlock|discussionBlock|problemBlock|mountComponent)\.js$)' | head)
if [ -n "$other" ]; then echo "   UNEXPECTED STAGED:"; echo "$other"; else echo "   (staged set is exactly Tranche B scope)"; fi

echo
echo "================ E) probe-artifact check in staged set ================"
git diff --cached --name-only | grep -iE 'probe|compile-probe|analyze-full|map-fail|acceptance-analy' && echo "  !! probe present" || echo "   (no probes staged)"
