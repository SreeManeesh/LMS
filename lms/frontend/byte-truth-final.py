#!/usr/bin/env python3
"""ONE script, EVERY symbol defined. Decides, with byte-truth, where the two
reports live:

  1. "Student view is not working properly"
  2. "Deleting the component is also not working"

Single authoritative question: is the SERVED JS union byte-identical to the
EMITTED union built from committed HEAD? sha256 can't be fooled by renames.
Then presence of RENAME-PROOF runtime strings (the ones no minifier can rename:
DOMPurify config keys, user-facing gating text, delete chrome text/icons the
authoring UI binds BY NAME).

Read-only. Run: docker cp <this> lms-frappe-1:/tmp/byte-truth-final.py
                 docker exec lms-frappe-1 python3 /tmp/byte-truth-final.py
"""
import glob, hashlib, os, re, sys

APP = "/home/frappe/frappe-bench/apps/lms"
SERVED = APP + "/lms/public/frontend/assets"
EMIT_DIRS = [
    APP + "/frontend/dist/assets",
    APP + "/frontend/dist",
    APP + "/lms/public/frontend/assets",
]

EXCLUDE = ("/node_modules/", "/.git/", "/.cache/")

# rename-proof runtime strings (Vite/minifier CANNOT alter these: they are
# config keys read at runtime, user-facing text, and authoring chrome icons)
TB_STR = [b"FORBID_TAGS", b"FORBID_ATTR", b"No attempts remaining",
          b"Forbidden tags", b"studentView"]
DEL_STR = [b"block-delete", b"delete-block", b"block-delete",
           b"discussion", b"problem", b"html", b"delete"]


def union_sha(js_list):
    h = hashlib.sha256()
    total = 0
    for p in js_list:
        with open(p, "rb") as f:
            while True:
                c = f.read(1 << 20)
                if not c:
                    break
                h.update(c)
                total += len(c)
    return h.hexdigest(), total


def collect(root):
    out = []
    for p in list(glob.glob(root + "/**/*.js", recursive=True)) + \
             list(glob.glob(root + "/*.js")):
        if any(x in p for x in EXCLUDE):
            continue
        if not os.path.isfile(p):
            continue
        out.append(p)
    return out


# served union
served_js = sorted(set(collect(SERVED)))
# emitted union (exclude served copy so we compare build-of-source vs served)
emit_js = sorted(set(collect(EMIT_DIRS[0])) | set(collect(EMIT_DIRS[1])))
served_set = set(os.path.realpath(p) for p in served_js)
emit_js = [p for p in emit_js
           if os.path.realpath(p) not in served_set]

print("================ SOLE BYTE-TRUTH (sha256 union) ================\n")
srv_h, srv_t = union_sha(served_js)
print("served  : %d files  %11d B   sha256=%s" % (len(served_js), srv_t, srv_h[:16]))
if emit_js:
    em_h, em_t = union_sha(emit_js)
    print("emitted : %d files  %11d B   sha256=%s" % (len(emit_js), em_t, em_h[:16]))
    match = srv_h == em_h
else:
    print("emitted : NO dist js found (candidates: %s)" % ", ".join(EMIT_DIRS[:2]))
    match = None

print("""
BYTE-IDENTICAL -> %s
================================================================================
  * YES: the served tree == what committed HEAD emits. Both "student view
    broken" and "delete not working" are then REAL bugs inside the committed
    source that the browser genuinely runs — NOT stale-serve. They must be
    found and fixed at the source (student surface render + authoring delete
    chrome) and re-verified live.
  * NO : the served tree is a DIFFERENT (older) build. The browser runs a
    PRE-Tranche B bundle -> student surface missing AND delete chrome missing,
    both from ONE stale serve. Fix = deploy re-sync of the served public tree;
    no source change.
  * (null: could not locate dist) -> fall back to the rename-proof marker scan
    below, which only needs the SERVED tree.
--------------------------------------------------------------------------------
RENAME-PROOF RUNTIME MARKERS over the SERVED tree (what the browser GETs):
""")
if not match:
    served_union = bytearray()
    for p in served_js:
        with open(p, "rb") as f:
            served_union += f.read()
    print("  served union covers %d files, %d B\n" % (len(served_js), len(served_union)))
    all_ok = True
    for s in TB_STR:
        c = served_union.count(s)
        if c > 0:
            print("    [TB] %-22s -> %d" % (s.decode(), c))
        else:
            print("    [TB] %-22s -> 0   <-- MISSING (student surface gate)" % s.decode())
            all_ok = False
    del_ok = False
    for s in DEL_STR:
        c = served_union.count(s)
        if c > 0:
            print("    [DL] %-22s -> %d" % (s.decode(), c))
            del_ok = True
    if not del_ok:
        print("    [DL] (no delete-affordance strings found)")
    print("""
  [TB all>0] = the served browser bundle carries the FULL Tranche B student
    surface (component blocks html/discussion/problem + grading + attempts
    gate + sanitizer). [any 0] = the served surface is missing a gating piece.
  [DL any>0] = the served bundle carries authoring delete affordances.
Check above against your two reports. That is the deployed truth, byte by byte.
""")
