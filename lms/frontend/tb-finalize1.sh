#!/usr/bin/env bash
# Finalize Tranche B (stage 1): cleanup + precise commit-scope report.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1
FRONT=frontend

echo "================ 0) remove ALL probe/analyzer artifacts (container) ================"
# frontend-root artifacts
rm -f "$FRONT"/probe.test.ts "$FRONT"/probe-import.test.ts "$FRONT"/probe-mount.test.ts \
      "$FRONT"/compile-probe.cjs "$FRONT"/compile-probe2.cjs "$FRONT"/compile-probe3.cjs \
      "$FRONT"/analyze-*.sh "$FRONT"/vitest-analysis.sh "$FRONT"/analyze-full*.sh \
      "$FRONT"/analyze-full*.py "$FRONT"/map-fails*.py "$FRONT"/map-fails*.sh \
      "$FRONT"/vitest-*.sh "$FRONT"/acceptance-analyze.py "$FRONT"/trancheb-passcheck.py \
      "$FRONT"/finalize-tranche-b.sh "$FRONT"/vitest-analysis.py "$FRONT"/finalize-tranche-b-*.sh \
      2>/dev/null
# src/tests artifacts
rm -f "$FRONT"/src/tests/probe*.test.ts "$FRONT"/src/tests/map-fails*.py \
      "$FRONT"/src/tests/analyze*.sh "$FRONT"/src/tests/*probe* 2>/dev/null
# /tmp artifacts
rm -f /tmp/analyze*.sh /tmp/analyze*.py /tmp/map-fails*.py /tmp/vitest-*.sh \
      /tmp/analyze-full*.sh /tmp/analyze-probe.sh /tmp/compile-probe*.cjs \
      /tmp/map-fails.py /tmp/map-fails2.py /tmp/vitest-analysis.sh /tmp/vitest-analyze*.py \
      /tmp/acceptance-analyze.py /tmp/vitest-full.log /tmp/vitest-clean.log \
      /tmp/vitest-final.log /tmp/trancheb-final-full.log /tmp/vitest-full2.log \
      /tmp/finalize-tranche-b.sh /tmp/vitest-clean-final.log 2>/dev/null
echo "  cleanup done"

echo
echo "================ 1) probe artifacts still present under repo? ================"
find . -path ./node_modules -prune -o -type f \( -name '*probe*' -o -name 'compile-probe*' -o -name 'analyze-*.sh' -o -name 'map-fails*' -o -name 'acceptance-analyze*' \) -print 2>/dev/null | grep -v '/node_modules/' || echo "  (none)"

echo
echo "================ 2A) tracked-modified files: how many, by dir ================"
git status --porcelain | awk '{print $1}' | sort | uniq -c
echo
echo "  -- frontend/src modified count (tracked M/MR/MM): "
git status --porcelain | awk '$1 ~ /^M/ && $2 ~ /^frontend\/src\//' | wc -l
echo "  -- frontend/assets only (likely line-ending mass churn):"
git status --porcelain | awk '$2 ~ /^frontend\/src\/assets\//' | wc -l
echo "  -- frontend/src NON-assets modified (the real code change surface):"
git status --porcelain | awk '$1 ~ /^M/ && $2 ~ /^frontend\/src\// && $2 !~ /assets/' | awk '{print $2}'

echo
echo "================ 2B) untracked (new) files under frontend/src ================"
git status --porcelain | awk '$1=="??" && $2 ~ /^frontend\/src\//' | awk '{print $2}'

echo
echo "================ 3) is mass-churn just line endings? (check App.vue) ================"
git diff --stat -- frontend/src/App.vue | tail -n 1
echo "  -- whitespace-ignoring diff for App.vue:"
git diff --ws-error-highlight=none --ignore-all-space --numstat -- frontend/src/App.vue | tail -n 1
echo "  (if numstat is '0 0' => pure whitespace/EOL churn, safe to exclude from commit scope)"
