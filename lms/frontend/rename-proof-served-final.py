#!/usr/bin/env python3
"""Rename-proof SERVED truth, final, one self-contained script.

Two user reports to adjudicate:
  1. "Student view is not working properly"
  2. "Deleting the component is not working"

Authoritative unit = the SERVED public tree (what the browser actually GETs).
The ONLY rename-proof facts in a minified Vite build are:
  * async-chunk FILENAMES (Vite keeps them human: DiscussionBlock-*.js,
    ProblemBlock-*.js, HtmlBlock-*.js, grading/chunk names) -> never renamed,
  * runtime STRING literals that code reads by exact key at runtime:
    - "FORBID_TAGS" / "FORBID_ATTR" (DOMPurify sanitizer config — read by name)
    - "studentView" (route/editor flag string),
    - "No attempts remaining" (attempts-gate user-facing text),
    - delete-chrome runtime strings the authoring chrome binds.
Everything else (function/component identifiers) IS renamed by the minifier and
must NOT be used as proof — that is what the earlier byte-scans got wrong.

Read-only. Written to /tmp, run in-container with python3.
"""
import glob, os, re, subprocess, sys

APP = "/home/frappe/frappe-bench/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"

# rename-proof: chunk FILENAMES (Vite never renames these)
CHUNK_FILES = ["DiscussionBlock-", "ProblemBlock-", "HtmlBlock-",
               "GradingSettings-", "StudentGradePanel-", "Grading-"]
# rename-proof: runtime string literals
TB_STRINGS = ["FORBID_TAGS", "FORBID_ATTR", "studentView",
              "No attempts remaining", "No attempts remaining.",
              "studentGradePanel"]
DEL_STRINGS = ["block-delete", "delete-block", "delete-row", "deleteLabel",
               "onDelete", "removeBlock", "deleteBlock", "delete-builder",
               "delete-bank"]

m = re.compile(r'\.js$')

# 1) chunk filename truth
print("=================== SERVED TRUTH (rename-proof) ===================\n")
print("[chunk filenames under %s]" % SERVED)
chunk_ok = True
for cf in CHUNK_FILES:
    hits = sorted(set(glob.glob(SERVED + "/" + cf + "*.js")))
    hits = [h for h in hits if not h.endswith(".map")]
    if not hits:
        print("    %-28s -> MISSING" % cf)
        if cf in ("DiscussionBlock-", "ProblemBlock-", "HtmlBlock-"):
            chunk_ok = False
    else:
        for h in hits[:3]:
            print("    %-28s -> %s  (%d B)" % (cf, os.path.basename(h),
                                                os.path.getsize(h)))

# 2) runtime string truth over the served union
print("\n[asynclit union — everything served, byte-concatenated]")
served_js = sorted(set(glob.glob(SERVED + "/**/*.js", recursive=True)))
union = bytearray()
for p in served_js:
    if p.endswith(".map"):
        continue
    with open(p, "rb") as f:
        union += f.read()
print("    served JS union: %d files, %d B" % (len(served_js), len(union)))

tb_all = all(union.count(s.encode()) > 0 for s in TB_STRINGS)
del_all = any(union.count(s.encode()) > 0 for s in DEL_STRINGS)
for s in TB_STRINGS:
    print("    [TB ] %-26s -> %d" % (s, union.count(s.encode())))
for s in DEL_STRINGS:
    print("    [DEL] %-26s -> %d" % (s, union.count(s.encode())))

print("""
--------------------------------------------------------------------------------
PLAIN UI READING
  * [chunk filenames] Vite ships each EditorJS component block as its OWN async
    chunk and KEEPS the human name (DiscussionBlock-, ProblemBlock-, HtmlBlock-,
    GradingSettings-, StudentGradePanel-). If those files are under the SERVED
    tree, the component blocks + grading panel the browser loads = LIVE here.
  * TB_STRINGS: "FORBID_TAGS"/"FORBID_ATTR" are the exact keys DOMPurify reads
    at runtime (sanitizeEditorJs config) — minifiers CANNOT rename them;
    "studentView" is the flag threading the read-only surface; "No attempts
    remaining" is the attempts-gate text the student sees once attempts cap is
    hit. All present -> the served student surface IS Tranche B.
  * DEL_STRINGS: the authoring delete affordances (per-block delete, delete row
    in grading rows, delete in the problem-builder question bank). Any present
    over the same served union -> "deleting the component" ships in what the
    browser gets.
  * If chunk filenames MISSING and/or TB_STRINGS all 0 -> served is STALE
    (pre-Tranche B): student view blank/broken AND delete missing, both from
    ONE stale served tree. Fix = deploy re-sync, no source change.
  * Conversely if every rename-proof marker is present, the served tree already
    carries the whole Tranche B surface AND the delete affordance — the reports
    would then be about a specific authored lesson (no blocks in that lesson) or
    a browser cache, not the deployed build.
""")
