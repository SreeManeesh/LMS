#!/usr/bin/env python3
"""Authoritative served-truth scan (read-only), run in-container.

Answers, over the SERVED public tree (exactly what the browser GETs), the two
reports:
  1. "Student view is not working properly"   -> served SPA entry + served bundle
        Tranche B markers (component blocks, grading UI, attempts gating).
  2. "Deleting the component is not working"  -> served bundle delete affordance
        markers (authoring chrome ships in the SAME bundle).
No edits. Usage: docker exec lms-frappe-1 python3 /tmp/served-truth-scan.py
"""
import glob, os, re

B = "/home/frappe/frappe-bench"
APP = B + "/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"

TB = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs",
      b"No attempts remaining", b"studentGradePanel", b"GradingSettings"]
DEL = [b"removeBlock", b"onDelete", b"deleteBlock", b"onRemove",
       b"block-delete", b"delete-row", b"deleteLabel", b"onDeleteBlock"]


def scan(path):
    try:
        d = open(path, "rb").read()
    except Exception as e:
        return None, {}, {}, str(e)
    tb = {k.decode(): d.count(k) for k in TB}
    dl = {k.decode(): d.count(k) for k in DEL}
    return d, tb, dl, None


def entry_html():
    hits = sorted(set(glob.glob(APP + "/lms/www/_lms.html")))
    if hits:
        return hits[0]
    hits = sorted(set(glob.glob(APP + "/lms/www/*.html")))
    return hits[0] if hits else None


print("============== SERVED TREE TRUTH — what the browser actually GETs ==============")

W = entry_html()
print("\n[SPA entry] served: %s" % W)
if W:
    try:
        txt = open(W, encoding="utf-8", errors="replace").read()
    except Exception as e:
        txt = ""
        print("    (unreadable: %s)" % e)
    refs = sorted(set(re.findall(r'(?:src|href)="([^"]+)"', txt)))
    for r in refs:
        if "index-" in r and (r.endswith(".js") or r.endswith(".css")):
            print("    entry requests -> %s" % r)

print("\n[served bundles] under %s" % SERVED)
served = sorted(set(glob.glob(SERVED + "/index-*.js")))
if not served:
    print("    NONE FOUND -> blank/broken student SPA (bundle missing)")
for p in served[:6]:
    d, tb, dl, err = scan(p)
    if d is None:
        print("    %-72s ERROR %s" % (os.path.basename(p), err))
        continue
    tb_ok = all(v > 0 for v in tb.values())
    print("    %s" % os.path.basename(p))
    print("        size=%9d B   TrancheB=%s" % (len(d), "YES" if tb_ok else "no"))
    for k, v in tb.items():
        print("            %-24s -> %d" % (k, v))
    print("        delete-affordance markers:")
    for k, v in dl.items():
        print("            %-24s -> %d" % (k, v))

print("""
--------------------------------------------------------------------------------
PLAIN-UI READING
  * Student view and the teacher's authoring Delete buttons are part of ONE
    served bundle. If that single served bundle carries all Tranche B markers
    above (studentView / FORBID_TAGS/ATTR sanitize / 'No attempts remaining'
    gating / grading panel), then the served student surface is CORRECT.
  * The Delete affordance is authoring chrome that lives in that SAME bundle.
    Its marker counts above show whether the browser can render the per-block
    delete buttons (component blocks, grading rows, problem-builder rows).
  * Marker 0 on the served surface = feature missing from what students/teachers
    actually load = "not working". That is a deploy-level (served tree) issue,
    not a source issue.
""")
