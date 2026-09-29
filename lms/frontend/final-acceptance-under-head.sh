#!/usr/bin/env bash
# FINAL ACCEPTANCE GATE under committed Tranche B HEAD — one authoritative,
# in-container full-suite run + scoped analyzer. Container-side only.
set -u
cd /home/frappe/frappe-bench/apps/lms || exit 1

echo "================ 0) confirmed HEAD ================"
git log --oneline -n 1 | sed 's/^/    /'

echo
echo "================ 1) FULL vitest run (authoritative, committed tree) ================"
cd frontend || exit 1
export NODE_OPTIONS=--max-old-space-size=4096
yarn vitest run > /tmp/trancheb-accept-final.log 2>&1
echo "    rc=$? (expected nonzero: 4 pre-existing suites still fail)"
tail -n 2 /tmp/trancheb-accept-final.log | sed -r 's/\x1B\[[0-9;]*m//g' | sed 's/^/    /'

echo
echo "================ 2) authoritative failing-FILE set (suite FAIL markers, ANSI-stripped) ================"
sed -r 's/\x1B\[[0-9;]*m//g' /tmp/trancheb-accept-final.log | grep -E 'FAIL ' | grep -oE 'src/tests/[A-Za-z0-9]+\.test\.ts' | sort | uniq -c | sed 's/^/    /'

echo
echo "================ 3) my 10 suites present-as-PASSED in this run? ================"
for s in problemComponent componentBlocks gradingSettings questionModal studentGradePanel \
         assignmentStudentView editorBold editorHeadingSingleLine editorInlineToolbar programStudentView; do
  if sed -r 's/\x1B\[[0-9;]*m//g' /tmp/trancheb-accept-final.log | grep -Eq "✓ +src/tests/${s}\.test\.ts"; then
    echo "    PASSED  $s"
  else
    echo "    !! NOT-PASSED  $s"
  fi
done

echo
echo "================ 4) probe sweep (must be clean) ================"
probes=$(find . -path ./node_modules -prune -o -iname '*probe*' -o -iname '*analy*' -o -iname '*map-fail*' -o -iname '*acceptance*' -print 2>/dev/null | grep -vE 'node_modules' | head -n 8)
if [ -n "$probes" ]; then echo "    !! leftovers:"; echo "$probes" | sed 's/^/       /'; else echo "    (clean)"; fi

echo
echo "================ 5) working tree probes gone from git? ================"
cd ..
git status --porcelain | grep -iE 'probe|analy|map-fail|acceptance' | head -n 5 || echo "    (clean)"
