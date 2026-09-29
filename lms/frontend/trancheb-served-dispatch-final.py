#!/home/frappe/frappe-bench/install.sh
# The single decisive dispatch: WHICH index.html does the lms route actually
# serve, does IT reference a vitae dev entry or a PROD public bundle, and (for
# the PROD case) is that exact bundle present with Tranche B inside at the
# frappe-served public path /assets/lms/...
set -u
B=/home/frappe/frappe-bench
W="$B/apps/lms/lms/www"
P="$B/apps/lms/lms/public/frontend"

echo "================ 1) the lms SPA entry that nginx passes /lms to ================"
for idx in "$W/index.html" "$B/apps/lms/frontend/index.html" "$P/index.html"; do
  echo "     -- $idx --"
  if [ -f "$idx" ]; then
    grep -oE '(src|href)="[^"]+\.(js|css)"' "$idx" 2>/dev/null | sed 's/^/          requests -> /'
    grep -qE '/src/main\.js' "$idx" && echo "          >>> DEV-ENTRY /src/main.js (requires a vite dev server) <<<"
  else
    echo "          (absent)"
  fi
done

echo
echo "================ 2) the frappe public copy that /assets/lms/ I should serve ================"
echo "     public frontend root = $P"
ls -la "$P" 2>/dev/null | sed 's/^/        /' | head -n 6
echo "        -- assets bundles under public (these are what frappe serves at /assets/lms/) --"
for b in $(find "$P/assets" -maxdepth 1 -iname 'index-*.js' 2>/dev/null); do
  n=$(stat -c %s "$b")
  tb=$(grep -cE 'studentView|FORBID_TAGS|sanitizeEditorJs' "$b" 2>/dev/null)
  echo "              %s  (%d B) TrancheB-hits=%d" "$(basename "$b")" "$n" "$tb"
done

echo
echo "================ 3) is a vite dev server ACTUALLY RUNNING (dev entry needs it)? ================"
DUMMY_VAR_OK=1
docker exec lms-frappe-1 bash -lc 'ps aux | grep -iE "vite|yarn .*dev" | grep -v grep | head -n 2' 2>/dev/null | sed 's/^/          /'
echo "          ^ (empty above = no dev server running -> a served /src/main.js 404s -> blank student view)"
echo
echo "================ 4) the ONE verdict fact: does the SERVED page request the prod bundle or the dev entry? ================"
