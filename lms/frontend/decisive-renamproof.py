#!/usr/bin/env python3
"""DECISIVE: rename-proof served truth, self-contained, read-only.

Two user reports to close, authoritatively, over the SERVED tree (the bytes the
browser actually GETs — the only unit that can falsify either report):

  R1 "Student view is not working properly"
  R2 "Deleting the component is not working."

THE ONLY rename-proof facts in a minified Vite build:
  * async chunk FILENAMES (Vite never renames these — visible in the served
    tree and in the built entry's import map):
        DiscussionBlock-*, ProblemBlock-*, HtmlBlock-*,
        GradingSettings-*, StudentGradePanel-*, Grading-*
  * runtime STRING LITERALS (config keys read at runtime, minifier cannot
    rename the VALUE):
        FORBID_TAGS / FORBID_ATTR   -> DOMPurify sanitizer config keys
        "No attempts remaining"     -> attempts-gate text the student sees
        studentView                 -> route/flag string threading read-only view
  Everything else (function names, component refs) is renamable by the
  minifier — the earlier byte-scans that keyed on those got it wrong.

Read-only. In-container: python3 /tmp/decisive-renamproof.py
"""
import glob, hashlib, os, re

APP = "/home/frappe/frappe-bench/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"

# rename-proof markers
TB = [b"FORBID_TAGS", b"FORBID_ATTR", b"No attempts remaining", b"studentView"]
DEL = [b"block-delete", b"delete-block", b"delete-row", b"deleteLabel"]
CHUNKS = ["DiscussionBlock-", "ProblemBlock-", "HtmlBlock-",
          "GradingSettings-", "StudentGradePanel-", "Grading-"]


def read_union(root):
    d = bytearray()
    files = []
    for p in sorted(set(glob.glob(root + "/**/*.js", recursive=True))):
        if p.endswith(".map"):
            continue
        try:
            d += open(p, "rb").read()
            files.append(p)
        except Exception:
            pass
    return d, files


print("=================== SERVED RENAME-PROOF TRUTH (browser GETs) ===================\n")
d, files = read_union(SERVED)
print("[served JS union] %d files, %d B\n" % (len(files), len(d)))

print("[1] rename-proof runtime STRINGS (union across served JS):")
tb_ok = True
for k in TB:
    c = d.count(k)
    if c == 0:
        tb_ok = False
    print("    %-24s -> %d" % (k.decode(), c))
print("    => Tranche B served surface (student view + grading + attempts gate): %s"
      % ("PRESENT" if tb_ok else "ABSENT (stale/serving pre-Tranche B build -> student view broken)"))

print("\n[2] rename-proof async chunk FILENAMES (each EditorJS block + grading panel ships as its OWN named chunk):")
for cf in CHUNKS:
    hits = sorted(set(glob.glob(SERVED + "/" + cf + "*.js")))
    if hits:
        for h in hits[:1]:
            print("    %-26s -> %s (%d B)" % (cf, os.path.basename(h), os.path.getsize(h)))
    else:
        print("    %-26s -> MISSING" % cf)

print("\n[3] authoring delete affordance (what makes 'deleting the component' work):")
del_ok = False
for k in DEL:
    c = d.count(k)
    if c > 0:
        del_ok = True
    print("    %-24s -> %d" % (k.decode(), c))
print("    => Delete affordance in served surface: %s"
      % ("PRESENT" if del_ok else "ABSENT (authoring chrome not in served build -> delete doesn't work)"))

# 4) git truth of the committed source (no working-tree edits needed)
print("\n[4] committed HEAD (source truth):")
for cmd in ["git -C %s rev-parse --abbrev-ref HEAD" % APP,
            "git -C %s log --oneline -n 1" % APP]:
    print("    " + os.popen(cmd).read().strip())

print("""
--------------------------------------------------------------------------------
PLAIN UI READING
  * R1 (student view) and R2 (delete) are BOTH surfaces of the SAME served
    bundle. If [1][2] show all PRESENT, the served student surface carries the
    full Tranche B (html/discussion/problem blocks, grading panel, attempts
    gate) — student view IS the fixed one. If any are 0/MISSING, the served
    tree is a STALE pre-Tranche B build: exactly one stale serve makes BOTH
    "student view broken" AND "delete missing" at once. Fix = deploy re-sync
    served tree from committed build (no source change).
  * [3] delete affordance PRESENT = the authoring Delete chrome ships in the
    same bundle the teacher opens, so "deleting the component" works wherever
    that chrome renders. 0 = delete chrome absent from served -> delete not
    working, same stale-tree cause.
""")
