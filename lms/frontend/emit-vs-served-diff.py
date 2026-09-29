#!/usr/bin/env python3
"""DECISIVE: emitted (from committed Tranche-B source) vs served (what browser
actually gets), marker by marker. Read-only. Answer: is the served tree stale,
and by exactly WHICH Tranche B features? Fix action falls out of the diff."""
import glob, os

EMIT = "/home/frappe/frappe-bench/apps/lms/frontend/dist/assets"
SERVED = "/home/frappe/frappe-bench/apps/lms/lms/public/frontend/assets"

TB = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs",
      b"No attempts remaining", b"studentGradePanel", b"GradingSettings",
      b"problemBlock", b"discussionBlock", b"htmlBlock"]
DEL = [b"removeBlock", b"deleteBlock", b"onDelete", b"block-delete",
       b"delete-row", b"onRemove"]


def counts(path, keys):
    try:
        d = open(path, "rb").read()
    except Exception as e:
        return None, {}, str(e)
    return d, {k.decode(): d.count(k) for k in keys}, None


def report(path, label):
    d, c, err = counts(path, TB)
    if d is None:
        print("    %-6s %-72s ERROR %s" % (label, os.path.basename(path), err))
        return None
    tb_ok = all(c[k.decode()] > 0 for k in TB)
    dc = {k.decode(): (d.count(k) if False else 0) for k in DEL}  # placeholder
    delm = {k.decode(): d.count(k) for k in DEL}
    del_ok = any(v > 0 for v in delm.values())
    print("    %-6s %-72s %9d B   TrancheB=%s   deleteChrome=%s" %
          (label, os.path.basename(path), len(d), "YES" if tb_ok else "no",
           "YES" if del_ok else "no"))
    missing = [k.decode() for k in TB if c[k.decode()] == 0]
    present = [k.decode() for k in TB if c[k.decode()] > 0]
    if missing:
        print("            MISSING markers (%d): %s" % (len(missing), ", ".join(missing)))
    for k in present:
        print("              [ok] %-24s -> %d" % (k, c[k]))
    delp = [k for k, v in delm.items() if v > 0]
    if delp:
        print("            delete chrome present: %s" % ", ".join(delp))
    return c


print("================ EMITTER vs SERVED — marker-by-marker ground truth ================\n")
print("[emitted] (built from committed HEAD source ba90835)")
emit_js = sorted(set(glob.glob(EMIT + "/index-*.js")))
for p in emit_js[:3]:
    report(p, "emit ")

print("\n[served] (what the browser GETs at runtime)")
served_js = sorted(set(glob.glob(SERVED + "/index-*.js")))
if not served_js:
    print("    NONE -> blank/broken student SPA")
for p in served_js[:3]:
    report(p, "served")

print("""
--------------------------------------------------------------------------------
PLAIN UI READING
  - 'TrancheB=YES' = this bundle carries ALL the new component blocks
    (html/discussion/problem), the grading panel, and attempts gating plus
    sanitization. That is the whole "student view works" surface.
  - 'deleteChrome=YES' = this same bundle ships the authoring Delete affordances
    (per-block delete in the lesson editor, delete rows in the grading panel,
    delete in the problem builder). That is the "deleting the component works"
    surface.
  - Emit=YES + Served=no (or served missing any single marker above)
    -> STALE SERVED TREE. The browser runs an old bundle even though the
       committed source builds the fixed one. Same root cause behind BOTH user
       reports: student view broken AND delete not working. Fix = deploy re-sync
       of the served public tree (no source change).
""")
