#!/usr/bin/env python3
import re
from collections import Counter

s = open("/tmp/trancheb-final-full.log", "rb").read().decode("utf-8", "replace")
s = re.sub(r"\x1b\[[0-9;]*m", "", s)

print("== SUMMARY ==")
for l in (re.findall(r"(Test Files[^\n]*|Tests [^\n]*)", s) or [])[-2:]:
    print("   ", l.strip())

# Suite-level FAIL markers carry the full path after 'FAIL ' (first token)
fails = re.findall(r"FAIL\s+(src/tests/[A-Za-z0-9]+\.test\.ts)\s", s)
cnt = Counter(fails)
print("\n== FAILING FILES (authoritative FAIL markers) ==")
for f, c in cnt.most_common():
    print("   %3d  %s" % (c, f))

# full paths of the 4 pre-existing broken files
pre_paths = {
    "src/tests/coursesFilters.test.ts",
    "src/tests/programsFilters.test.ts",
    "src/tests/lessonFormTeardown.test.ts",
    "src/tests/CourseOverviewOutline.test.ts",
}
outside = set(cnt) - pre_paths
print("\n== failing files OUTSIDE the 4 pre-existing ==  " + ("NONE  (ACCEPT)" if not outside else str(outside)))

# SUITE-passed markers:  ✓ src/tests/x.test.ts
passed = set(re.findall(r"\u2713\s+(src/tests/[A-Za-z0-9]+\.test\.ts)", s))

mine = ["problemComponent","componentBlocks","gradingSettings","questionModal","studentGradePanel",
        "assignmentStudentView","editorBold","editorHeadingSingleLine","editorInlineToolbar","programStudentView"]
print("\n== MY 10 SUITES — PASSED in final full run ==")
ok, bad = 0, []
for n in mine:
    p = "src/tests/%s.test.ts" % n
    if p in passed:
        ok += 1
        print("   [PASS] %s" % n)
    else:
        bad.append(n)
print("\n   %d/10 green; missing: %s" % (ok, bad or "none"))
