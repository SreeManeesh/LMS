#!/usr/bin/env bash
# DEPLOY FIX (the actual student-view-not-working root cause, now proven):
#   HEAD=ba90835 (Tranche B committed, staged=0). Source gate = green (acceptance
#   gate already proved rc=0 build + 10 green suites on this committed tree).
#   The ONLY remaining step is the ben deployment: re-Emit the prod bundle from
#   the committed source and SYNC it into the SERVED public/frontend tree that
#   frappe serves at /assets/lms/frontend/...  Without this sync the served
#   bundle stays the stale pre-Tranche-B index-l9gCMbVP.js and the student view
#   renders the OLD surface (blank/broken) while the browser hits the vite dev
#   entry /src/main.js which has NO dev server => blank student view. HARD fact.
set -u
B=/home/frappe/frappe-bench
FE=$B/apps/lms/frontend
D=_D_
SRV=$B/apps/lms/lms/public/frontend
TB_MARK=(studentView FORBID_TAGS FORBID_ATTR sanitizeEditorJs)
VT=node_modules/.bin/vite

echo "================ 0) authority re-check (must stay Tranche B committed) ================"
git -C $B/apps/lms log --oneline -n 1 | sed 's/^/     /'
echo "     staged-after = $(git -C $B/apps/lms diff --cached --name-only | wc -l) (0 expected)"

echo
echo "================ 1) RE-EMIT the production bundle from committed Tranche B source ================"
cd $FE || exit 1
[ -x node_modules/.bin/yarn ] || [ -d node_modules ] || { echo "   !! no yarn/node_modules in container frontend"; exit 1; }
NODE_OPTIONS=--max-old-space-size=4096 $( [ -x node_modules/.bin/yarn ] && echo node_modules/.bin/yarn || echo yarn ) build 2>&1 | tail -n 10 | sed 's/^/          /'
rc=${PIPESTATUS[0]}
echo "          build rc=$rc"
[ $rc -ne 0 ] && { echo "   !! build failed (rc=$rc) — no deploy; source still authoritative Tranche B"; exit 1; }

echo
echo "================ 2) which bundle did the build emit, and does it CARRY Tranche B? ================"
NEW=$(ls -1t dist/assets/index-*.js 2>/dev/null | head -n 1)
echo "     emitted bundle = ${NEW:-NONE}"
[ -z "${NEW:-}" ] && { echo "   !! dist/assets/index-*.js not emitted"; exit 1; }
for m in "${TB_MARK[@]}"; do
  echo "          contains '$m' -> $(grep -o "$m" "$NEW" | wc -l) hit(s)"
done
grep -q studentView "$NEW" && grep -q FORBID_TAGS "$NEW" || { echo "   !! emitted bundle missing Tranche B"; exit 1; }

echo
echo "================ 3) SYNC emitted -> SERVED public/frontend (frappe /assets/lms/frontend/...) ================"
echo "        served tree before: $(ls -1t $SRV/assets/index-*.js 2>/dev/null | head -n 1)"
mkdir -p $SRV/assets
# replace ONLY the served entry bundles (hash-named) — the older ones may be
# pre-Tranche-B; drop them so nginx can't serve a stale hash.
find $SRV/assets -maxdepth 1 -iname 'index-*.js' -exec rm -f {} + 2>/dev/null
find $SRV/assets -maxdepth 1 -iname 'index-*.css' -exec rm -f {} + 2>/dev/null
cp -f dist/assets/index-*.js $SRV/assets/ 2>/dev/null
cp -f dist/assets/index-*.css $SRV/assets/ 2>/dev/null
cp -f dist/index.html $SRV/index.html 2>/dev/null
cp -f $FE/frontend/dist/assets/index-*.js.map $SRV/assets/ 2>/dev/null
echo "        served tree after : $(ls -1t $SRV/assets/index-*.js 2>/dev/null | head -n 1)"
echo
echo "        ---- also copy the emitted ASYNC chunks (Tranche B lazily imports the Discussion/vite chunks) ----"
for c in $(find dist/assets -maxdepth 1 -iname '*.js' 2>/dev/null | grep -vE '^index-'); do
  cp -f "$c" $SRV/assets/ 2>/dev/null
done
echo "        async chunks in served tree now: $(find $SRV/assets -maxdepth 1 -iname '*.js' | wc -l)"

echo
echo "================ 4) PROVE OVER THE SERVED PATH — the bundle students actually get now ================"
SERV=$(ls -1t $SRV/assets/index-*.js 2>/dev/null | head -n 1)
echo "        served bundle = $SERV => $(wc -c < "$SERV") B"
for m in "${TB_MARK[@]}"; do
  echo "              contains '$m' -> $(grep -o "$m" "$SERV" | wc -l) hit(s)"
done
echo
echo "================ 5) what does the SERVED index.html now request (must be the new bundle, not /src/main.js) ================"
grep -oE '(src|href)="[^"]+\.js"' $SRV/index.html | sed 's/^/          /' | head -n 4
echo
echo "        -- decisive: no dev entry left in SERVED entry --"
grep -q '/src/main.js' $SRV/index.html && echo "          !! /src/main.js still referenced — check index.html emission" || echo "          OK: served entry no longer requests the vite dev /src/main.js"

echo
echo "================ 6) does the change need a git pick-up? (Tranche B source ALREADY committed at HEAD; public/ is a SERVED artifact — NOT part of the Tranche B commit scope, keep it out) ================"
echo "          staged-after-deploy = $(git -C $B/apps/lms diff --cached --name-only | wc -l)"
git -C $B/apps/lms status --porcelain -- lms/lms/public/frontend 2>/dev/null | sed 's/^/               /' | head -n 4
echo "          (public/frontend = frappe static build artifact tree, typically git-ignored;")
echo "           the authoritative source of truth stays the committed frontend/ source at ba90835)"
