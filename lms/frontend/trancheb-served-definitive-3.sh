#!/home/frappe/frappe-bench/install.sh
# THE DECISIVE ONE — no glob guessing, fatally correct:
set -u
B=/home/frappe/frappe-bench
echo "================ 1) DOES the entry the site serves request a live vite dev server? ================"
for idx in $(find "$B/apps/lms" -maxdepth 4 -iname 'index.html' 2>/dev/null | grep -v node_modules); do
  echo "     $idx"
  grep -oE '(src|href)="[^"]+\.js"' "$idx" 2>/dev/null | sed 's/^/          requests -> /'
  grep -qE '/src/main\.js' "$idx" && echo "          >>> VITE DEV ENTRY (needs dev server)" 
done
echo
echo "================ 2) is a vite dev server RUNNING (dev entry would 404 w/o it)? ================"
if ps aux | grep -iE 'vite|yarn .*dev|node .*serve' | grep -v grep > /dev/null 2>&1; then
  echo "     YES dev server running"
else
  echo "     NO  dev server running -> a src/main.js request from the student browser 404s"
fi
echo
echo "================ 3) THE CHECKMARK: does the app public copy (served /assets/lms/...) ================"
echo "       contain a bundle with Tranche B (that students get)?"
T=$(find "$B/apps/lms/lms/public/frontend/assets" -maxdepth 2 -iname 'index-*.js' 2>/dev/null | head -n 75)
echo "$T" | sed 's/^/     /' | head -n 55
if echo "$T" | grep -q .; then
  for b in $T; do
    if grep -qE 'studentView|FORBID_TAGS|sanitizeEditorJs' "$b" 2>/dev/null; then
      echo "        ** $b == CONTAINS TRANCH B **"
    fi
  done
fi
