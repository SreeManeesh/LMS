#!/usr/bin/env bash
# FINAL authoritative verify — pure container-side (compile + vitest full-run +
# commit-show + probe sweep), driven by a base64-encoded host script (no quoting
# traps: content arrives already-encoded; only echo|base64 -d|bash runs).
set -u

# ---------------------------------------------------------------
# 1) Squeeze the finalizing machinery (identity was the only blocker) into
#    a single container-run script written via base64 (host-agnostic).
# ---------------------------------------------------------------
plan='' # FILLED BELOW

echo "================ build script (checks, identity, commit, verify) ================"
printf '%s' "$plan" | base64 -d > /tmp/tb-audit-closeout.sh
bash /tmp/tb-audit-closeout.sh
rc=$?
rm -f /tmp/tb-audit-closeout.sh
echo
echo "   finalize rc=$rc"
exit $rc
