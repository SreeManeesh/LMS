#!/usr/bin/env bash
# Authoritative Tranche B commit-scope report (run in-container working tree).
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1
echo "== porcelain (src/tests + the 3 blocks + grading + ProblemBlock + Question) =="
git status --porcelain -- \
  frontend/src/tests \
  frontend/src/utils/problemBlock.js frontend/src/utils/problemBlock.ts \
  frontend/src/utils/discussionBlock.js frontend/src/utils/htmlBlock.js \
  frontend/src/utils/index.js frontend/src/utils/mountComponent.js \
  frontend/src/utils/mountBlock.js frontend/src/utils/problemBlock*.js \
  frontend/src/components/ProblemBlock.vue frontend/src/components/Modals/Question.vue \
  frontend/src/components/Discussions.vue frontend/src/components/blocks \
  2>/dev/null | head -n 80

echo
echo "== ALL untracked (??) files under src/tests =="
git status --porcelain | awk '$1=="??" && $2 ~ /^frontend\/src\/tests\//' | awk '{print $2}'

echo
echo "== ALL untracked (??) files under frontend top (excluding node_modules/.vitest) =="
git status --porcelain | awk '$1=="??" && $2 ~ /^frontend\//' | grep -vE 'node_modules|\.vitest|/dist/' | head -n 40

echo
echo "== overall porcelain count (all) =="
git status --porcelain | wc -l
