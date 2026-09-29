#!/usr/bin/env python3
"""Full ground-truth pass: locate EVERY real app index-*.js bundle (excluding
node_modules) and diff each against the complete Tranche B marker set. No path
guesswork — discover, then scan. Read-only."""
import glob, os, re

APP = "/home/frappe/frappe-bench/apps/lms"

# Complete Tranche B surface (source-independent truth list)
TB = [b"studentView", b"sanitizeEditorJs", b"FORBID_TAGS", b"FORBID_ATTR",
      b"htmlBlock", b"discussionBlock", b"problemBlock", b"studentGradePanel",
      b"GradingSettings", b"No attempts remaining", b"studentView"]
DEL = [b"removeBlock", b"deleteBlock", b"onDelete", b"onRemove",
       b"block-delete", b"delete-row", b"delete-block"]

print("================ FULL DISCOVERY + MARKER TRUTH (no path guesses) ================\n")
print("Scanning whole app tree for real bundles (excl node_modules) ...\n")

found = []
for root, dirs, files in os.walk(APP):
    # prune heavy dirs
    if "node_modules" in root or "/.git" in root or "/dist/" in root and "frontend" not in root:
        dirs[:] = [d for d in dirs if d != "node_modules"]
        continue
    for f in files:
        if f.startswith("index-") and f.endswith(".js") and "node_modules" not in root:
            found.append(os.path.join(root, f))

real_emit = []
for p in sorted(set(found)):
    try:
        d = open(p, "rb").read()
    except Exception as e:
        continue
    tb = {k.decode(): d.count(k) for k in TB}
    tb_ok = all(v > 0 for v in tb.values())
    dl = {k.decode(): d.count(k) for k in DEL}
    print("  %-88s %9d B  TrancheB=%s  deleteChrome=%s" %
          (p.replace(APP + "/", ""), len(d),
           "YES" if tb_ok else "no",
           "YES" if any(v > 0 for v in dl.values()) else "no"))
    if tb_ok:
        real_emit.append(p)
    # only show marker detail for the healthy ones + the served one
    if tb_ok or "public/frontend" in p:
        for k, v in tb.items():
            if v:
                print("        [TB] %-24s -> %d" % (k, v))
        for k, v in dl.items():
            if v:
                print("        [DEL] %-24s -> %d" % (k, v))

print("""
--------------------------------------------------------------------------------
SUMMARY (plains)
  * A bundle with TrancheB=YES carries the complete student-view Tranche B:
    the three component blocks (html block / discussion block / problem block),
    FORBID_TAGS/FORBID_ATTR sanitization + sanitizeEditorJs, the grading
    settings UI and the student grade panel, plus the "No attempts remaining"
    gating message.
  * deleteChrome=YES = the served bundle ships the authoring delete affordances
    (per-component delete button in the lesson editor chrome, delete row in the
    grading panel). That is the exact surface the user is testing when they say
    "deleting the component is not working."
  * If the SERVED bundle (the one in lms/public/frontend, which the browser
    actually GETs) does NOT carry all of these while an emitted/build bundle
    DOES, then the served tree is STALE and the browser is running an old
    pre-Tranche B bundle: student view broken + delete missing/broken, both at
    once, from one stale serve. Fix = deploy-level re-sync, no source change.
""")
print("Healthy (TrancheB=YES) bundles found:", len(real_emit))
for p in real_emit:
    print("    ", p)
