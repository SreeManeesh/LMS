#!/usr/bin/env bash
# ROOT-CAUSE PROBE: why does the STUDENT lesson view not work at runtime,
# when the same tree passes vitest in isolation? Hypothesis to test FIRST:
# the running site is serving a STALE production bundle (or the new async
# session/discussion/problem chunks were never copied to where nginx serves),
# so students load the OLD surface — which is exactly "student view broken".
# Authoritative container worktree; favor git-truth over host mirrors.
set -u
B=/home/frappe/frappe-bench/apps/lms/frontend/src
H=$(find /home/frappe/frappe-bench -maxdepth 4 -type d \( -name assets -o -name dist -o -name www \) 2>/dev/null | head -n 4)
echo "================ 0) git truth (container, authoritative) ================"
git -C /home/frappe/frappe-bench/apps/lms log --oneline -n 1 | sed 's/^/     /'
echo "     staged-after-commit = $(git -C /home/frappe/frappe-bench/apps/lms diff --cached --name-only | wc -l) (0 expected)"
echo
echo "================ 1) candidate SERVED roots discovered under bench ================"
echo "$H" | sed 's/^/     /'
echo
echo "================ 2) the production bundle the site ACTUALLY serves ================"
# script src in served index.html is authoritative. find it under the served roots.
SERVE=$(find /home/frappe/frappe-bench -maxdepth 5 -iname 'index.html' 2>/dev/null | grep -iE 'lms|frontend' | head -n 3)
echo "   served index.html candidates:"
echo "$SERVE" | sed 's/^/        /'
echo
echo "   <script src=...> bundles referenced (this is what the browser loads):"
for i in $SERVE; do
  echo "     -- $(basename "$(dirname "$i")")/$(basename "$i") --"
  grep -oE '(src|href)="[^"]+\.js"' "$i" 2>/dev/null | sed 's/^/          /' | head -n 4
done
echo
NEW=$(find /home/frappe/frappe-bench -maxdepth 5 -iname 'index-*.js' -path '*lms*' 2>/dev/null | xargs ls -t 2>/dev/null | head -n 1)
echo "   newest lms index-*.js on the bench = ${NEW:-none}"
echo
echo "   !! does the SERVED bundle actually contain the Tranche B threading? !!"
for b in $NEW $(grep -rhoE '(src)="[^"]+\.js"' $(echo "$SERVE" | head -n 1) 2>/dev/null | sed -E 's/(src)="([^"]+\.js)"/\2/'); do
  P=$(find /home/frappe/frappe-bench -maxdepth 6 -iname "$b" -o -iname "$(basename "$b")" 2>/dev/null | head -n 1)
  [ -z "$P" ] && { echo "        (bundle not found on bench: $b)"; continue; }
  echo "   -- $(basename "$P") ($(stat -c %s "$P" 2>/dev/null) bytes) --"
  for pat in 'studentView' 'problemBlock' 'discussionBlock' 'htmlBlock' 'No attempts remaining' 'FORBID_TAGS' 'getEditorTools'; do
    c=$(grep -oF "$pat" "$P" 2>/dev/null | wc -l)
    echo "          \"$pat\" -> $c hit(s)"
  done
  echo "          async chunk refs in this bundle: $(grep -oE '[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js' "$P" 2>/dev/null | sort -u | wc -l)"
done
echo
echo "================ 3) are the LAZY async chunks actually PRESENT on the bench (missing chunk = blank page) ================"
NEW2=$(find /home/frappe/frappe-bench -maxdepth 5 -iname 'index-*.js' -path '*lms*' 2>/dev/null | xargs ls -t 2>/dev/null | head -n 1)
if [ -n "$NEW2" ]; then
  refs=$(grep -oE '[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js' "$NEW2" 2>/dev/null | sort -u)
  miss=0
  printf '%s\n' "$refs" | while read -r c; do
    [ -z "$c" ] && continue
    f=$(find /home/frappe/frappe-bench -maxdepth 6 -iname "$c" 2>/dev/null | head -n 1)
    [ -z "$f" ] && { echo "        MISSING CHUNK: $c"; miss=$((miss+1)); }
  done
  echo "     (missing-list above; count semantics covered by per-file echo)"
  echo "     total distinct chunk refs = $(printf '%s\n' "$refs" | sed '/^$/d' | wc -l)"
fi
echo
echo "================ 4) backend student endpoints respond (Tranche A) ================"
for ep in /api/method/lms.lms.grading.get_problem_state /api/method/lms.lms.grading.get_grade_summary; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://lms.localhost:8001$ep" -H 'Content-Type: application/json' -d '{}' 2>/dev/null)
  echo "     $ep -> HTTP $code"
done
echo
echo "================ 5) last errors logged by the site around the lesson student surface ================"
LF=$(find /home/frappe/frappe-bench/sites -maxdepth 4 -iname '*.error.log' 2>/dev/null | head -n 2)
echo "$LF" | sed 's/^/     log: /'
for l in $LF; do
  echo "     -- $(basename "$l") tail (last 12 non-ping lines) --"
  tail -n 60 "$l" 2>/dev/null | grep -viE 'GET /api/method/|ping|Heartbeat|capture' | tail -n 12 | sed 's/^/          /'
done
