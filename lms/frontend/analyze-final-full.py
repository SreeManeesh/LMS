#!/usr/bin/env python3
import re
from collections import Counter

raw = open("/tmp/trancheb-full.log", "rb").read().decode("utf-8", "replace")
s = re.sub(r"\x1b\[[0-9;]*m", "", raw)

summary = re.findall(r"(Test Files[^\n]*|Tests[^\n]*)", s)
print("== summary ==")
for l in summary[-3:]:
    print("   ", l.strip())

# Suite-level FAIL markers:  FAIL  src/tests/<file>.test.ts > ...
fails = re.findall(r"FAIL\s+(src/tests/[A-Za-z0-9]+\.test\.ts)", s)
cnt = Counter(fails)
print("\n== failing FILES (FAIL markers) ==")
for f, c in cnt.most_common():
    print("   %3d  %s" % (c, f))

pre_existing = {
    "coursesFilters", "programsFilters", "lessonFormTeardown", "CourseOverviewOutline",
}
others = set(cnt) - pre_existing
print("\n== failing files NOT in pre-existing set %s ==" % sorted(pre_existing))
for f in sorted(others):
    print("   !!  %s" % f)
if not others:
    print("   (none — good: only pre-existing broken files fail)")

# My suites present as PASSED suite headers (✓ line)
passed = set(re.findall(r"\u2713\s+(src/tests/[A-Za-z0-9]+\.test\.ts)", s))
mine_new = ["problemComponent", "componentBlocks", "gradingSettings", "questionModal", "studentGradePanel"]
mine_restored = ["assignmentStudentView", "editorBold", "editorHeadingSingleLine", "editorInlineToolbar", "programStudentView"]
print("\n== my 10 suites present-as-✓ ==")
for n in mine_new + mine_restored:
    file_n = "src/tests/%s.test.ts" % n
    print("   %-26s %s" % (n, "PASSED" if file_n in passed else "NOT-PASSED"))
