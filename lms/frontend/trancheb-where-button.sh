#!/usr/bin/env bash
# FINAL authoritative "where in the UI" report — container worktree, no host quirk.
set -u
F=/home/frappe/frappe-bench/apps/lms/frontend/src
C=$F/components
U=$F/utils

echo "================ 0) HEAD (authoritative, container) ================"
git -C /home/frappe/frappe-bench/apps/lms log --oneline -n 1 | sed 's/^/     /'
echo "   staged-after-commit = $(git -C /home/frappe/frappe-bench/apps/lms diff --cached --name-only | wc -l) (0 expected)"

echo
echo "================ 1) the PAGE + route that hosts the read-only lesson editor (where all 3 block tools render) ================"
echo "   -- lesson routes (lesson views) --"
grep -rnE "name: '[A-Za-z]+Lesson|path: '/lesson|components: \{ default|Lesson\.vue" "$F/../router.js" 2>/dev/null | sed 's/^/      /' | head -n 6
echo "   -- which component imports getEditorTools (the lesson editor that provides the 3 tools) --"
grep -rlnE "getEditorTools" "$F/.." --include='*.vue' --include='*.js' 2>/dev/null | grep -vE 'node_modules|tests/' | grep -v 'utils/' | sed 's|^|      |' | head -n 6

echo
echo "================ 2) the 3 block tools + attempt gating as they render in the lesson ================"
echo "   -- htmlBlock exposed as an EditorJS tool + sanitize pass --"
grep -nE "htmlBlock|sanitizeEditorJs|FORBID_TAGS|FORBID_ATTR|DOMPurify|style|on[a-z]+=" "$U/htmlBlock.js" | sed 's/^/      /' | head -n 10
echo "   -- discussionBlock (lazy Discussions import = restored suites) --"
grep -nE "import|Discussions|discussionBlock|lazy|then" "$U/discussionBlock.js" | sed 's/^/      /' | head -n 8
echo "   -- problemBlock: attempts-gated solving (locked at exhaustion) --"
grep -nE "attempts|max_attempts|attemptsLeft|exhausted|No attempts|disabled|is_correct|score" "$U/problemBlock.js" | sed 's/^/      /' | head -n 12

echo
echo "================ 3) the two grading surfaces that plug into the grade panel ================"
echo "   -- StudentGradePanel component --"
grep -nE "attempts|score|manual|grade|badge|StudentGrade" "$C/StudentGradePanel.vue" | sed 's/^/      /' | head -n 10
echo "   -- GradingSettings (config validation: weights sum 100, droppable <=, min<max, >=1 pass) --"
grep -nE "sum|100|droppable|min <|max|pass|band|reject|invalid|validate" "$C/GradingSettings.vue" | sed 's/^/      /' | head -n 10

echo
echo "================ 4) the authoring surface (ProblemBlock/Question modal, all 14 types) ================"
l=$(( $(grep -cE "data: \{|type:" "$C/ProblemBlock.vue" 2>/dev/null || echo 0) ))
grep -nE "index\.ts|defineModel|author|Question|'/api|lms\.grading|problemBuilder|question" "$C/ProblemBlock.vue" | sed 's/^/      /' | head -n 8

echo
echo "================ 5) probe-Artifact sweep (must be empty) ================"
found=$(find /home/frappe/frappe-bench/apps/lms/frontend -path '*/node_modules' -prune -o -iname '*probe*' -print 2>/dev/null | head -n 4)
if [ -n "$found" ]; then echo "   !! leftovers:"; echo "$found" | sed 's/^/      /'; else echo "      (clean)"; fi
