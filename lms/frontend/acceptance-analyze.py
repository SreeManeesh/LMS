#!/usr/bin/env python3
import re
from collections import Counter

def clean(path):
    raw = open(path, "rb").read().decode("utf-8", "replace")
    return re.sub(r"\x1b\[[0-9;]*m", "", raw)

s = clean("/tmp/trancheb-final-full.log")

summary = re.findall(r"(Test Files[^\n]*|Tests [^\n]*)", s)
print("== SUMMARY ==")
for l in summary[-3:]:
    print("   ", l.strip())

# suite-level FAIL markers
fails = re.findall(r"FAIL\s+(src/tests/[A-Za-z0-9]+\.test\.ts)", s)
cnt = Counter(fails)
print("\n== FAILING FILES (from 'FAIL ' suite markers) ==")
for f, c in cnt.most_common():
    print("   %3d  %s" % (c, f))

pre = {"coursesFilters", "programsFilters", "lessonFormTeardown", "CourseOverviewOutline"}
others = set(cnt) - pre
print("\n== failing files OUTSIDE the 4 pre-existing set ==")
if others:
    for f in sorted(others):
        print("   !!  %s" % f)
else:
    print("   (none) => ONLY pre-existing failures remain")

# any of MY suites in FAIL set?
for n in ["problemComponent","componentBlocks","gradingSettings","questionModal","studentGradePanel",
          "assignmentStudentView","editorBold","editorHeadingSingleLine","editorInlineToolbar","programStudentView"]:
    if n in cnt:
        print("   !!MY SUITE FAILING: %s" % n)

# per-suite ✓ header presence
ok = re.findall(r"\u2713\s+(src/tests/[A-Za-z0-9]+\.test\.ts)", s)
passed = set(ok)
print("\n== MY 10 SUITES: present-as-PASSED in full run ==")
mine = ["problemComponent","componentBlocks","gradingSettings","questionModal","studentGradePanel",
        "assignmentStudentView","editorBold","editorHeadingSingleLine","editorInlineToolbar","programStudentView"]
for n in mine:
    p = "src/tests/%s.test.ts" % n
    print("   %-32s %s" % (n, "PASSED" if p in passed else "NOT-PASSED"))
