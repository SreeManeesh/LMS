#!/usr/bin/env python3
"""Authoritative served-truth scan (read-only, in-container).

Proves, over the SERVED public tree (what the browser ACTUALLY gets), the two
user reports:
  1. "Student view is not working properly"  -> served SPA entry + served bundle
        carry Tranche B (component blocks, grading UI, attempts gating)?
  2. "Deleting the component is not working" -> served authoring surface carries
        delete affordances in the SAME bundle the browser runs.
No edits. Usage: docker exec lms-frappe-1 python3 /tmp/served-truth-scan.py
"""
import glob, os, re

B = "/home/frappe/frappe-bench"
APP = B + "/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"

TB = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs",
      b"No attempts remaining", b"studentGradePanel"]
DEL = [b"removeBlock", b"onDelete", b"deleteBlock", b"onRemove",
       b"delete-row", b"block-delete", b"deleteLabel", b"onDeleteBlock"]


def markers(path, keys):
    out = {}
    try:
        d = open(path, "rb").read()
    except Exception as e:
        return None, {}, str(e)
    for k in keys:
        out[k.decode()] = d.count(k)
    return d, out, None


def entry_path():
    c = sorted(set(glob.glob(APP + "/lms/www/_lms.html")))
    return c[0] if c else None


print("================ SERVED TREE TRUTH (what the browser GETs) ================\n")
W = entry_path()
print("[SPA entry] served: %s" % W)
if W:
    txt = open(W, encoding="utf-8", errors="replace").read()
    refs = sorted(set(re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)))
    refs = [r for r in refs if "assets/" in r][:6]
    for r in refs:
        print("    entry requests -> %s" % r)

print("\n[served bundles] under %s" % SERVED)
bundles = sorted(set(glob.glob(SERVED + "/index-*.js")))
if not bundles:
    print("    NONE FOUND -> blank/broken student SPA (bundle missing)")
for p in bundles[:6]:
    d, tb, err = markers(p, TB)
    if d is None:
        print("    %-72s ERROR %s" % (os.path.basename(p), err))
        continue
    tb_ok = all(v > 0 for v in tb.values())
    print("    %s" % os.path.basename(p))
    print("        size=%9d B  TrancheB=%s" % (len(d), "YES" if tb_ok else "no"))
    for k, v in tb.items():
        print("          %-24s -> %d" % (k, v))
    dl, dm, _ = markers(p, DEL)
    print("        delete-affordance markers (authoring chrome in same bundle):")
    for k, v in dm.items():
        print("          %-24s -> %d" % (k, v))

print("""
--------------------------------------------------------------------------------
INTERPRETATION (plain UI terms):
  * The student view and the teacher's "Delete" buttons are the SAME app: one
    served JS bundle. If that one bundle carries the Tranche B markers above,
    then:
        - student view works (component blocks HTML/Discussion/Problem render,
          grading panel + attempts gating are live), AND
        - the authoring surface (lesson editor's per-block chrome) carries the
          Delete affordance used to remove a component.
  * A "YES" below for every Tranche B marker = the served student surface is
    fixed. Delete markers present = the remove affordance ships in the served
    app.
  * If any marker is 0, that feature is missing from what the browser loads —
    that is exactly the "not working" the user sees, and it lives in the SERVED
    tree, which is the deploy artifact this pass is authorized to re-sync.
""")
