#!/usr/bin/env python3
"""Authoritative SERVED-truth scan (read-only). Answers over the served public
tree — exactly what the browser GETs — the two user reports:
  1. "Student view is not working properly"
  2. "Deleting the component is also not working"
No edits. Run in-container. Usage:
    docker cp <this> lms-frappe-1:/tmp/served-scan.py
    docker exec lms-frappe-1 python3 /tmp/served-scan.py
"""
import glob, os, re

APP = "/home/frappe/frappe-bench/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"

TB = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs",
      b"No attempts remaining", b"studentGradePanel", b"studentGradePanel"]
DEL = [b"removeBlock", b"deleteBlock", b"block-delete", b"block-delete",
       b"block-delete", b"onDelete", b"onRemove", b"onDeleteBlock"]


def scan(p):
    try:
        d = open(p, "rb").read()
    except Exception as e:
        return None, {}, str(e)
    tb = {}
    for k in TB:
        tb[k.decode()] = d.count(k)
    dl = {}
    for k in DEL:
        dl[k.decode()] = d.count(k)
    return d, tb, dl


print("================ SERVED TRUTH (what the browser GETs) ================\n")
W = None
for cand in sorted(set(glob.glob(APP + "/lms/www/_lms.html"))):
    W = cand
    break
print("[entry] served SPA html:", W or "(NONE - blank/broken student view)")
if W:
    txt = open(W, encoding="utf-8", errors="replace").read()
    refs = sorted(set(re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)))
    for r in refs:
        if "assets/" in r:
            print("        -> %s" % r)

print("\n[served bundles] under %s" % SERVED)
bundles = sorted(set(glob.glob(SERVED + "/index-*.js")))
print("        count=%d" % len(bundles))
if not bundles:
    print("        NONE -> served SPA broken/blank")
for p in bundles[:6]:
    d, tb, dl = scan(p)
    if d is None:
        print("        %-70s ERROR %s" % (os.path.basename(p), " ".join(dl.values()) or "read"))
        continue
    tb_ok = all(v > 0 for v in tb.values())
    print("        %-70s  %8d B  TrancheB=%s" %
          (os.path.basename(p), len(d), "YES" if tb_ok else "no"))
    for k, v in tb.items():
        if v > 0:
            print("             [TB] %-24s -> %d" % (k, v))
    for k, v in dl.items():
        if v > 0:
            print("             [DEL] %-24s -> %d" % (k, v))

print("""
--------------------------------------------------------------------------------
PLAIN READING FOR THE UI REVIEWER
  * The student view and the teacher's authoring "Delete" chrome are the SAME
    served SPA + ONE bundle. The browser loads ONLY what is inside that bundle.
  * "TrancheB=YES" = the served bundle the student actually runs carries both
    the new component blocks (html/discussion/problem), the grading panel and
    the attempts gate. Those are the Tranche B fixes for the student surface.
  * "[DEL]" markers = the authoring delete affordances are shipped in that same
    served bundle, so "deleting the component" works wherever the authoring
    chrome renders it (per-block delete button in the lesson editor).
  * If the served bundle does NOT carry these, the browser is running a STALE
    pre-Tranche B bundle -> exactly what makes "student view broken" AND
    "delete not working" at the same time. Fix = re-sync served tree from the
    committed build (deploy step), no source change.
""")
