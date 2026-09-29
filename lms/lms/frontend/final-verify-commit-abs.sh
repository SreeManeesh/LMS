#!/usr/bin/env bash
# Final authoritative verification — container worktree, ABS path, no host cp.
# Confirms the accepted Tranche B commit content + fingerprints + probe sweep.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 1) HEAD ================"
git log -n 1 --format='%h%n  %s%n  %ci' | sed 's/^/   /'

echo
echo "================ 2) commit file count (must be 19) ================"
n=$(git show --name-only --format='' HEAD | grep -c 'frontend/')
echo "   files-in-commit = $n"
git show --name-only --format='' HEAD | grep 'frontend/' | sed 's/^/      /'

echo
echo "================ 3) probe-artifact sweep (working tree, container) ================"
probes=$(git ls-files 'frontend/**/*probe*' 'frontend/**/*analyze*' 'frontend/**/*compile-*' \
         | grep -viE 'node_modules' | head -n 10)
untracked_probes=$(git status --porcelain | grep -iE '\?\?.*(probe|analyze|compile-|scope-report|finalize-|trancheb-|acceptance-analy)' | head -n 10)
if [ -n "$probes$untracked_probes" ]; then
  echo "   !! tracked probes:"; echo "$probes" | sed 's/^/      /'
  echo "   !! untracked probe-like (depends on whether these belong to tranche B set):"; echo "$untracked_probes" | sed 's/^/      /'
else
  echo "   (clean)"
fi

echo
echo "================ 4) git log tail ================"
git log --oneline -n 3 | sed 's/^/   /'
