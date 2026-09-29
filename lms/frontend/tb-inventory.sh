#!/usr/bin/env bash
# Print a CLEAN, ANSI-free, sorted inventory of Tranche B scope from the
# container worktree (git repo lives here). No fancy awk, no cross-host paths.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "== A) ALL tracked-modified + untracked under frontend/src, sorted =="
git status --porcelain -- frontend/src | sort | uniq
