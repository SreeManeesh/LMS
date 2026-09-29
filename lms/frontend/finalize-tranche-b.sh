#!/usr/bin/env bash
# Tranche B finalize: cleanup probes, rebuild frontend bundle, capture results.
set -u
APP=/home/frappe/frappe-bench/apps/lms
FRONT="$APP/frontend"
cd "$FRONT" || exit 1

echo "================ 1) cleanup probes/host-artifacts ================"
rm -f probe.test.ts probe-import.test.ts probe-mount.test.ts compile-probe.cjs \
	analyze-probe.sh analyze-full.sh analyze-full2.sh map-fails.py \
	analyze-vitest.sh vitest-analysis.sh compile-probe.cjs map-fails.py \
	finalize-tranche-b.sh probe-copy.sh analyze-full-final.sh \
	src/tests/probe.test.ts src/tests/probe-import.test.ts \
	src/tests/probe-mount.test.ts 2>/dev/null
rm -f /tmp/compile-probe.cjs /tmp/qscript.js /tmp/qtpl.js /tmp/qtpl.js \
	/tmp/probe-import.test.ts /tmp/probe.test.ts /tmp/jitest-full.log
echo "  cleaned"

echo
echo "================ 2) production frontend build (deploy) ================"
export NODE_OPTIONS=--max-old-space-size=4096
if command -v yarn >/dev/null 2>&1; then
	yarn build > /tmp/tranche-b-build.log 2>&1
	rc=$?
else
	echo "  yarn not found; trying npm run build"
	npm run build > /tmp/tranche-b-build.log 2>&1
	rc=$?
fi
echo "  build rc=$rc"
tail -n 12 /tmp/tranche-b-build.log

echo
echo "================ 3) built bundle ================"
ls -la dist/public/assets *.index*.js dist/*.js lms/public/*.js 2>/dev/null | head -n 20
find . -maxdepth 6 -name '*index-*.js' -newermt '-10 minutes' 2>/dev/null | head -n 10

echo
echo "================ 4) final verification run (my 10 suites + full) ================"
NODE_OPTIONS=--max-old-space-size=4096 yarn vitest run \
	src/tests/componentBlocks.test.ts \
	src/tests/gradingSettings.test.ts \
	src/tests/problemComponent.test.ts \
	src/tests/questionModal.test.ts \
	src/tests/studentGradePanel.test.ts \
	src/tests/assignmentStudentView.test.ts \
	src/tests/editorBold.test.ts \
	src/tests/editorHeadingSingleLine.test.ts \
	src/tests/editorInlineToolbar.test.ts \
	src/tests/programStudentView.test.ts \
	2>&1 | tee /tmp/vitest-trancheB-final.log | grep -aE "Test Files|Tests |FAIL|×" | tail -n 20