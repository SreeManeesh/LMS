#!/usr/bin/env bash
# Clean Tranche B finalization report — NO fancy grep, just clean summary lines.
set -u
cd /home/frappe/frappe-bench/apps/lms || { echo "apps/lms missing"; exit 1; }

echo "======== 1) container frontend/src/tests — file inventory ========"
ls -1 frontend/src/tests/ 2>/dev/null | grep -E '\.test\.ts$' | sort

echo
echo "======== 2) container frontend ROOT — non-package artifacts (probes/scripts) ========"
ls -1 frontend/ 2>/dev/null | grep -viE 'node_modules|\.git|dist|package|yarn|vite|tsconfig|index\.html|src$|public|README' 

echo
echo "======== 3) git scope: M / A / ?? counts by top area (container worktree) ========"
git status --porcelain | awk '{code=substr($0,1,2); path=$0; sub(/^.. /,"",path);
  if (path ~ /^frontend\/src\/(tests|utils|components)\//) area="tests+utils+components";
  else if (path ~ /^frontend\/src\/assets\//) area="assets";
  else if (path ~ /^frontend\/src\//) area="src-other";
  else if (path ~ /^frontend\//) area="frontend-other";
  else area="non-frontend";
  cnt[area"|"code]++} END{for (k in cnt) print cnt[k], k}' | sort -k2

echo
echo "======== 4) ACTUAL M/A/?? under my 3 scoped dirs (full paths) ========"
git status --porcelain -- frontend/src/tests frontend/src/utils frontend/src/components |
  while IFS= read -r l; do
    code="${l:0:2}"; path="${l:3}"
    case "$path" in
      *node_modules*|*\.vitest*|*/dist/*) continue;;
    esac
    printf "  [%s] %s\n" "$code" "$path"
  done

echo
echo "======== 5) full frontend/src/tests git scope (all codes) ========"
git status --porcelain -- frontend/src/tests | while IFS= read -r l; do
  code="${l:0:2}"; path="${l:3}"
  case "$path" in *node_modules*|*\.vitest*) continue;; esac
  printf "  [%s] %s\n" "$code" "$path"
done
