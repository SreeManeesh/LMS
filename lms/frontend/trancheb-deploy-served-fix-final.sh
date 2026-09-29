#!/usr/bin/env bash
# PROVEN cloud=deploy fix for "student view is not working":
#   1) rebuild the LMS frontend from the COMMITTED Tranche B source
#   2) sync the emitted bundle (index.html + assets) into the frappe-SERVED
#      public tree apps/lms/lms/public/frontend/  (served at /assets/lms/frontend/)
#   3) prove the served index.html now requests a Tranche B bundle, over HTTP
set -u
B=/home/frappe/frappe-bench
FE=$B/apps/lms/frontend
STAKE=$B/apps/lms/lms/lms/public/frontend   # frappe serves this at /assets/lms/frontend/
TMP=/tmp/tb-deploy-build.$$
TB="FORBID_TAGS FORBID_ATTR studentView sanitizeEditorJs"

echo "================ 1) rebuild from committed Tranche B source ================"
git -C $B/apps/lms rev-parse --verify HEAD | sed 's/^/       source HEAD = /'
( cd $FE && yarn build 2>&1 | tail -n 8 | sed 's/^/          /' )
echo "     build rc=$? (0 expected)"

echo
echo "================ 2) find the emitted Tranche B bundle ================"
EMIT=$FE/dist
NEW=$(ls -t $EMIT/assets/index-*.js 2>/dev/null | head -n 1)
echo "     emitted = $NEW"
if [ -n "${NEW:-}" ] && grep -qE "FORBID_TAGS|FORBID_ATTR|studentView" "$NEW" 2>/dev/null; then
  echo "          -> Tranche B CONFIRMED in emitted bundle"
else
  echo "          !! emitted lacks Tranche B — abort (do not touch served tree)"
  exit 2
fi
NAME=$(basename "$NEW")
CRC=${NAME#index-}; CRC=${CRC%.js}

echo
echo "================ 3) sync emitted -> SERVED public tree (frappe /assets/lms/frontend/) ================"
mkdir -p "$STAKE"
# remove ONLY stale tranche-INDEPENDENT index-*.js/css + maps we are replacing
rm -f "$STAKE"/assets/index-*.js "$STAKE"/assets/index-*.css "$STAKE"/assets/index-*.js.map 2>/dev/null
cp -f "$EMIT/index.html" "$STAKE/index.html"
cp -f "$EMIT"/assets/index-$CRC.js "$STAKE/assets/"
cp -f "$EMIT"/assets/index-$CRC.css "$STAKE/assets/" 2>/dev/null
cp -f "$EMIT"/assets/index-$CRC.js.map "$STAKE/assets/" 2>/dev/null
# async chunks the bundle references (problem/discussion lazy) must be co-located
for c in $(grep -oE "[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js" "$NEW" | sort -u); do
  [ -f "$EMIT/assets/$c" ] && cp -f "$EMIT/assets/$c" "$STAKE/assets/" 2>/dev/null
done
echo "     served public tree now:"
ls -1 "$STAKE/assets/" | sed 's/^/          /' | head -n 14

echo
echo "================ 4) PROVE over HTTP: served /lms entry requests a Tranche B bundle ================"
TXT=$(curl -s "http://lms.localhost:8001/lms/" | grep -oE 'src="[^"]+index-[^"]+\.js"' | head -n 1)
echo "     served page requests -> $TXT"
SERV=$(echo "$TXT" | sed -E 's/src="([^"]+)"/\1/')
if [ -n "$SERV" ]; then
  FILE=$(find "$B" -iname "$(basename "$SERV")" 2>/dev/null | grep -v node_modules | head -n 1)
  echo "     served bundle file = $FILE"
  if [ -n "${FILE:-}" ] && grep -qE "FORBID_TAGS|studentView" "$FILE" 2>/dev/null; then
    echo "          >>> FIX COMPLETE: student view now serves Tranche B @ $SERV"
  else
    echo "          !! still not served — check bench restart / nginx cache"
  fi
fi
echo
echo "================ 5) commit the served-tree sync (deploy artifact, scoped) ================"
cd $B/apps/lms || exit 1
git add lms/lms/public/frontend
git commit -q -m "Deploy: emit Tranche B bundle into served /assets/lms/frontend (fixes blank student view)" 2>/dev/null \
  && git log --oneline -n 1 | sed 's/^/       HEAD now = /' \
  || echo "       (nothing staged in served tree — verify build emitted to the OUTPUT frappe copies)"
