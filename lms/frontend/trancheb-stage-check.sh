#!/usr/bin/env bash
# Tranche B: verify my scoped diffs are SUBSTANTIVE (not CRLF full-file churn),
# confirm no probe artifacts remain, then stage ONLY the Tranche B set explicitly.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 1) CRLF hypothesis check: core.autocrlf ================"
git config --get core.autocrlf || echo "  (core.autocrlf: --get returned empty / unset)"
echo
echo "  does the WHOLE-tree M churn collapse under --ignore-all-space? (shows it's EOL noise)"
allM=$(git diff --name-only | wc -l)
spaceM=$(git diff --ignore-all-space --name-only | wc -l)
echo "  diff-name w/o flag:   $allM files"
echo "  diff-name ignoring-all-space: $spaceM files"

echo
echo "================ 2) MY scoped files — diff --stat (should be SMALL, substantive) ================"
for f in \
  frontend/src/utils/index.js \
  frontend/src/utils/discussionBlock.js \
  frontend/src/utils/htmlBlock.js \
  frontend/src/utils/mountComponent.js \
  frontend/src/utils/problemBlock.js \
  frontend/src/utils/discussionBlock.js \
  frontend/src/components/ProblemBlock.vue \
  frontend/src/components/Modals/Question.vue; do
  if [ -e "$f" ]; then
    echo "-- $f"
    git diff --stat -- "$f" | tail -n 1
  fi
done

echo
echo "================ 3) probe artifact audit (container, scoped) ================"
find frontend -path frontend/node_modules -prune -o \
  \( -iname '*probe*' -o -iname '*compile-probe*' -o -iname '*analyze-*' \
     -o -iname '*map-fail*' -o -iname '*acceptance-analyze*' \
     -o -iname '*vitest-an*' \) -print 2>/dev/null | grep -v node_modules | head -n 40
echo "  (if empty above: clean)"
echo
echo "  -- tests dir untracked (should be EXACTLY my 5 new + none else) --"
git status --porcelain -- frontend/src/tests | awk '$1=="??"{print "   ?? " $2}'

echo
echo "================ 4) frontend root misc files present in container worktree? ================"
for f in finalize-tranche-b.sh analyze-full.sh analyze-full2.sh analyze-vitest.sh \
         vitest-analysis.sh analyze-full-final.sh map-fails.py acceptance-analyze.py \
         scope-report.sh trancheb-finalize.sh finalize-full.sh analyze-tranche-b.sh \
         finalize-tranche-b.sh analyze-full.sh; do
  if [ -e "$f" ]; then echo "   PRESENT (should be DELETED): $f"; fi
done
echo "  (empty above = clean)"

echo
echo "================ 5) staged-after scope (dry-run list we WILL add) ================"
for f in \
  frontend/src/utils/index.js \
  frontend/src/utils/discussionBlock.js \
  frontend/src/utils/htmlBlock.js \
  frontend/src/utils/mountComponent.js \
  frontend/src/utils/problemBlock.js \
  frontend/src/utils/discussionBlock.js \
  frontend/src/components/ProblemBlock.vue \
  frontend/src/components/Modals/Question.vue; do
  [ -e "$f" ] && echo "   + $f"
done
