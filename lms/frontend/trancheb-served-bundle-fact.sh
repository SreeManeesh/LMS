#!/usr/bin/env bash
# DECISIVE: which index.html does the SITE serve for the lms frontend,
# what bundle does IT request, and does THAT bundle contain Tranche B?
# Uses only container-authoritative serve roots.
set -u
cd /home/frappe/frappe-bench/sites || exit 1

echo "================ 1) every index.html actually under SERVED roots (www + assets + public) ================"
find assets apps/lms/lms/www apps/lms/lms/templates -maxdepth 3 -iname 'index.html' 2>/dev/null | sed 's/^/     /' | head -n 8

echo
echo "================ 2) for each served index.html: what <script>/<link> does it request? ================"
for i in $(find assets apps/lms/lms/www -maxdepth 3 -iname 'index.html' 2>/dev/null | head -n 3); do
  echo "     -- $i --"
  grep -oE '(src|href)="[^"]+\.(js|css)[^"]*"' "$i" | sed 's/^/          /' | head -n 6
done

echo
echo "================ 3) THE served bundle content check (decisive) ================"
# authoritative served-frontend assets dir for the lms site
A=sites/assets
[ -d assets ] && A=assets
echo "     assets root = $A"
BUNDLE=$(find "$A" -maxdepth 6 -iname 'index-*.js' 2>/dev/null | grep -viE 'node_modules|undici' | xargs ls -t 2>/dev/null | head -n 1)
echo "     newest Tranche B-capable bundle under served assets = ${BUNDLE:-none}"
if [ -z "${BUNDLE:-}" ]; then
  echo "     !! NO index-*.js under served assets -> the built bundle was never placed where the site reads it"
  echo "     (this is THE classic 'student view not working' root cause: source passes tests, but the")
  echo "      server is either serving the OLD bundle or a dev entry with no dev-server running)"
else
  echo "     -- content check on $BUNDLE --"
  for pat in studentView problemBlock discussionBlock htmlBlock sanitizeEditorJs FORBID_TAGS "No attempts remaining"; do
    echo "          \"$pat\" -> $(grep -oF "$pat" "$BUNDLE" | wc -l) hit(s)"
  done
fi

echo
echo "================ 4) is there a vite DEV server running (dev entry /src/main.js path)? ================"
ps aux 2>/dev/null | grep -iE 'vite|node .*dev' | grep -v grep | sed 's/^/     /' | head -n 3
echo "     (empty = no dev server; then a served /src/main.js entry would 404 -> blank student view)"
echo
echo "================ 5) which index.html does nginx actually mount for /lms? ================"
grep -rnE "lms|frontend|index.html|try_files|root " /home/frappe/frappe-bench/config/nginx.conf 2>/dev/null | sed 's/^/     /' | head -n 10
