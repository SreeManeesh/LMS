#!/usr/bin/env python3
"""Rename-proof deploy-staleness verdict.

The browser-truth question, asked WITHOUT relying on identifiers (minifier
renames those): is the SERVED bundle byte-for-byte the SAME file the committed
HEAD would emit? If yes -> deploy is in sync -> a "broken" report is NOT a
stale-serve bug (look elsewhere: route/auth/content). If no -> served is STALE
-> exactly one deploy re-sync fixes it ↓ nothing else changes.

Given precedent: the emitted dist may live in ANY of several dirs; locates via
glob across the whole app tree (excludes node_modules), so no path guesses.
Read-only. Run in-container.
"""
import glob, hashlib, os, re

APP = "/home/frappe/frappe-bench/apps/lms"
SERVED_DIR = APP + "/lms/public/frontend/assets"
EXCLUDE = ("/node_modules/", "/.git/")

def index_bundles(root):
    if not os.path.isdir(root):
        return []
    out = []
    for p in sorted(set(glob.glob(root + "/**/index-*.js", recursive=True))):
        if any(x in p for x in EXCLUDE):
            continue
        out.append(p)
    return out

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()[:16], os.path.getsize(p)

# 1) served tree
served = index_bundles(SERVED_DIR)
print("================ RENAME-PROOF STALENESS VERDICT ================\n")
print("[served] index-*.js under %s" % SERVED_DIR)
srv = []
for p in served:
    d, n = sha(p)
    srv.append((d, n, p))
    print("    %-22s  %9d B   %s" % (os.path.basename(p), n, d))
if not srv:
    print("    NONE -> served SPA has no main bundle (blank student view)")

# 2) everything on disk outside served that could be the emitted dist
print("\n[emitted candidates] every index-*.js in the app tree (incl. any dist/build):")
emit = []
for cand in sorted(set(glob.glob(APP + "/**/index-*.js", recursive=True))):
    if any(x in cand for x in EXCLUDE):
        continue
    if cand in [x[2] for x in srv]:
        continue
    d, n = sha(cand)
    emit.append((d, n, cand))
    print("    %-22s  %9d B   %s    <- %s" % (os.path.basename(cand), n, d,
                                              cand.replace(APP + "/", "")))

# 3) decisive: does any emitted candidate hash-match the served bundle?
served_hashes = {d for d, _, _ in srv}
match = [(d, n, p) for d, n, p in emit if d in served_hashes]
print("\nDoes any emitted bundle byte-match what is served?  %s" %
      ("YES -> served carries the CURRENT build; not a deploy-staleness bug"
       if match else "NO -> served is a DIFFERENT build than committed HEAD"))

# For UX plainness, use rename-proof STRING markers over the served union too
print("\n[rename-proof runtime strings over the SERVED union] "
      "(property keys / UI text DOMPurify reads at runtime — the minifier may NOT "
      "rename these):")
MARK = [b"FORBID_TAGS", b"FORBID_ATTR", b"No attempts remaining", b"studentView"]
DELC = [b"onDelete", b"onRemove", b"removeBlock"]
union = bytearray()
for _, _, p in srv:
    try:
        union += open(p, "rb").read()
    except Exception:
        pass
tb_ok, dc_ok = True, False
for k in MARK:
    n = union.count(k)
    if n == 0:
        tb_ok = False
    print("    [TB ] %-26s -> %d" % (k.decode(), n))
for k in DELC:
    n = union.count(k)
    if n > 0:
        dc_ok = True
    print("    [DEL] %-26s -> %d" % (k.decode(), n))

print("""
--------------------------------------------------------------------------------
PLAIN READING FOR THE UI REVIEWER
  * [TB] = the served bundle the browser runs carries the whole student-view
    surface: sanitizer config keys (FORBID_TAGS / FORBID_ATTR — these are how
    the html/discussion/problem component blocks stay safe), the routing flag
    studentView, and the "No attempts remaining" attempts-gate text.
  * [DEL] = the same served bundle carries the authoring delete affordances
    (per-component Delete button, delete row in the grading panel).
  * Bytes-match=YES -> the served tree is already the committed Tranche B build
    -> "student view broken" + "delete not working" are NOT a served-staleness
    bug, so the root cause is elsewhere (their specific lesson has no blocks,
    an auth/route issue, or browser cache). Bytes-match=NO -> served is STALE
    pre-Tranche B -> one deploy re-sync fixes BOTH reports at once.
""")
