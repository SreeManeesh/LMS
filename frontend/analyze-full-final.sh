#!/bin/bash
LOG=/tmp/vitest-full.log
echo "== full summary =="
grep -E 'Test Files|Tests ' "$LOG" | tail -n 2
echo
echo "== FAIL suite lines (paths of failing suites) =="
grep -E '^\s*FAIL ' "$LOG" | grep -oE 'src/tests/[A-Za-z0-9]+\.test\.ts' | sort | uniq -c
echo
echo "== my 5 new suites - result line per suite =="
for s in problemComponent componentBlocks gradingSettings questionModal studentGradePanel; do
  line=$(grep -E "(✓|×) .*${s}\.test\.ts" "$LOG" | tail -n 1)
  echo "[$s] $line"
done
echo
echo "== 5 restored pre-existing suites (should be ✓) =="
for s in assignmentStudentView editorBold editorHeadingSingleLine editorInlineToolbar programStudentView; do
  line=$(grep -E "(✓|×) .*${s}\.test\.ts" "$LOG" | tail -n 1)
  echo "[$s] $line"
done
