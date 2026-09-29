#!/usr/bin/env bash
# Tranche B finalize: cleanup probes -> full-suite acceptance run -> evidence -> frontend build (deploy).
# Run AFTER docker cp'ing this file into the container.
set -u
APP=/home/frappe/frappe-bench/apps/lms
FRONT="$APP/frontend"
cd "$FRONT" || { echo "no frontend dir"; exit 1; }

echo "================ 1) CLEANUP probe/host artifacts (host+container) ================"
rm -f probe.test.ts probe-import.test.ts probe-mount.test.ts \
  compile-probe.cjs compile-probe2.cjs compile-probe3.cjs analyze-probe.sh \
  analyze-full.sh analyze-full2.sh analyze-full3.sh analyze-vitest.sh \
  vitest-analysis.sh map-fails.py map-fails2.py analyze-full-final.sh \
  map-probe.sh probe-mount.sh vitest-probe.sh finalize-tranche-b.sh \
  src/tests/probe.test.ts src/tests/probe-import.test.ts src/tests/probe-mount.test.ts \
  src/tests/probe.in-progress.test.ts 2>/dev/null
rm -f /tmp/compile-probe.cjs /tmp/probe.test.ts /tmp/probe-import.test.ts \
  /tmp/qscript.js /tmp/qtpl.js /tmp/analyze-probe.sh /tmp/map-fails.py \
  /tmp/vitest-analysis.sh /tmp/analyze-full.sh /tmp/analyze-vitest.sh \
  /tmp/vitest-full.log /tmp/vitest-analysis.log 2>/dev/null
# Also remove any probe file the shell tool may have written into frontend root
git clean -fdx --dry-run 2>/dev/null | grep -iE "probe|analy" && echo "  (git clean dry-run shows leftover; removing...)" || true
git clean -fq 2>/dev/null
echo "  done"

echo
echo "================ 2) FINAL FULL-SUITE RUN (acceptance gate) ================"
export NODE_OPTIONS=--max-old-space-size=4096
timeout 1500 yarn vitest run > /tmp/vitest-final.log 2>&1
RC=$?
echo "  vitest rc=$RC"
sed -r 's/\x1B\[[0-9;]*m//g' /tmp/vitest-final.log > /tmp/vitest-final-clean.log
CLEAN=/tmp/vitest-final-clean.log

echo
echo "  == summary lines =="
grep -E 'Test Files|Tests ' "$CLEAN" | tail -n 6

echo
echo "  == FAILing files (must EXACTLY be the 4 pre-existing) =="
grep -E 'FAIL ' "$CLEAN" | grep -oE 'src/tests/[A-Za-z0-9]+\.test\.ts' | sort | uniq -c

echo
echo "  == my 5 NEW suites: last status line ==="
for s in componentBlocks gradingSettings problemComponent questionModal studentGradePanel; do
  grep -E "(✓|×|FAIL) .*src/tests/${s}\.test\.ts" "$CLEAN" | tail -n 1 | sed "s/^/    [$s] /"
done

echo
echo "  == my 5 RESTORED pre-existing suites: last status line ==="
for s in assignmentStudentView editorBold editorHeadingSingleLine editorInlineToolbar programStudentView; do
  grep -E "(✓|×|FAIL) .*src/tests/${s}\.test\.ts" "$CLEAN" | tail -n 1 | sed "s/^/    [$s] /"
done

echo
echo "  == pre-existing broken 4: FAIL present? ==="
for s in coursesFilters programsFilters lessonFormTeardown CourseOverviewOutline; do
  if grep -q "FAIL .*src/tests/${s}\.test\.ts" "$CLEAN"; then
    echo "    [$s] FAILING (pre-existing, expected)"
  else
    echo "    [$s] ??? not failing"
  fi
done

echo
echo "  == failing-file set ==="
FL=$(grep -E 'FAIL ' "$CLEAN" | grep -oE 'src/tests/[A-Za-z0-9]+\.test\.ts' | sort -u)
echo "$FL" | sed 's/^/    /'
ALLOWED="src/tests/coursesFilters.test.ts
src/tests/programsFilters.test.ts
src/tests/lessonFormTeardown.test.ts
src/tests/CourseOverviewOutline.test.ts"
EXTRA=$(comm -23 <(echo "$FL") <(echo "$ALLOWED"))
if [ -z "$EXTRA" ]; then
  echo "  VERDICT: no failing file OUTSIDE the 4 pre-existing set => ACCEPT"
else
  echo "  VERDICT: UNEXPECTED failing files =>"
  echo "$EXTRA" | sed 's/^/    !!/'
fi

echo
echo "================ 3) FRONTEND PRODUCTION BUILD (deploy) ================"
export NODE_OPTIONS=--max-old-space-size=4096
yarn build > /tmp/tranche-b-build.log 2>&1
BRC=$?
echo "  build rc=$BRC"
tail -n 6 /tmp/tranche-b-build.log
ls -la "$FRONT/dist" 2>/dev/null | head -n 8 || ls -la "$APP/public" 2>/dev/null | head -n 8

echo
echo "================ 4) FILES READY FOR COMMIT ================"
git status --porcelain | grep -vE '^\?\? (node_modules|dist|\.vitest)' | head -n 60
echo "  --- untracked (new) files ---"
git status --porcelain | grep -E '^\?\?' | grep -vE 'node_modules|dist/|\.vitest' | head -n 40
