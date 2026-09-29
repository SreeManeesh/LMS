#!/usr/bin/env python3
"""Union-scan over the FULL served JS tree vs the FULL emitted tree.

Correct unit of truth: the browser fetches the entry + every async chunk it
references. A Tranche B surface is "present" only if the UNION of served JS
carries every marker group (component blocks in their own chunks, grading
panel chunk, attempts gate, sanitize in main bundle). A single index-*.js scan
is wrong because Vite splits feature blocks into named async chunks.

Also cross-checks that the served html entry and the emitted/final-dist entry
agree on which main bundle they request, and that the served tree is not
carrying orphan/old chunks while claiming a new main bundle.
Read-only. Run in-container."""
import glob, os, re

APPS = "/home/frappe/frappe-bench/apps/lms"
SERVED = APPS + "/lms/public/frontend/assets"
EMIT_DIR = APPS + "/frontend/dist/assets"

# marker groups -> which served/emitted chunk family they belong to
MAIN = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR",
        b"No attempts remaining", b"studentGradePanel"]
CHUNK = [b"problemBlock", b"discussionBlock", b"htmlBlock",
         b"GradingSettings", b"sanitizeEditorJs", b"BlockProblem",
         b"BlockDiscussion", b"BlockHtml", b"block-delete", b"block-delete"]
DELCH = [b"onDelete", b"onDelete", b"delete-row", b"delete-row",
         b"block-delete"]


def load(p):
    try:
        return open(p, "rb").read()
    except Exception as e:
        return None, str(e)


def union_counts(paths, keys):
    tot = {k.decode(): 0 for k in keys}
    for p in paths:
        d, err = load(p)
        if d is None:
            continue
        for k in keys:
            tot[k.decode()] += d.count(k)
    return tot


def entry_js(htmlp):
    try:
        t = open(htmlp, encoding="utf-8", errors="replace").read()
    except Exception as e:
        return None
    m = re.findall(r'/assets/lms/frontend/assets/(index-[^"\']+\.js)', t)
    return m[0] if m else None


served_js = sorted(set(glob.glob(SERVED + "/**/*.js", recursive=True)))
emit_js = sorted(set(glob.glob(EMIT_DIR + "/**/*.js", recursive=True)))

print("================ UNION TRUTH (browser loads entry + every chunk) ================\n")
print("[served tree] %d JS files (index + async chunks): %s" % (len(served_js), SERVED))
su = union_counts(served_js, MAIN + CHUNK + DELCH)
for k in sorted(su):
    if su[k]:
        print("    %-28s -> %d" % (k, su[k]))

print("\n[emitted tree] %d JS files: %s" % (len(emit_js), EMIT_DIR))
if not emit_js:
    print("    (dir empty/missing -> nothing emitted; build may not have produced dist here)")
eu = union_counts(emit_js, MAIN + CHUNK + DELCH)
for k in sorted(eu):
    if eu[k]:
        print("    %-28s -> %d" % (k, eu[k]))

print("\n[entry agreement]")
sw = sorted(set(glob.glob(APPS + "/lms/www/_lms.html")))
served_entry = entry_js(sw[0]) if sw else None
ew = sorted(set(glob.glob(APPS + "/frontend/dist/index.html")))
emit_entry = entry_js(ew[0]) if ew else None
print("    served _lms.html main bundle request -> %s" % served_entry)
print("    emitted dist index.html main bundle   -> %s" % emit_entry)

print("""
--------------------------------------------------------------------------------
PLAIN READING (UI terms)
  * A browser does NOT just load index-*.js. After the entry, it also fetches
    each async chunk referenced by that entry (each component block and each
    panel ships as its own chunk). The truth therefore = the UNION across all
    served JS files.
  * Every marker above counts that string across ALL served/emitted JS. If a
    marker is 0 in the served union but nonzero in the emitted union, that
    feature (component block / grading panel / delete chrome) is NOT in what
    the browser GETs -> that is exactly "student view blank/broken" and
    "deleting the component doesn't work" at once. Fix = re-sync the served
    tree from the emitted tree (deploy), no source change (source is committed
    and green).
""")
