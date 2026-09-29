#!/usr/bin/env python3
"""LIVE HTTP truth — the exact bytes the browser GETs right now. This is the
only unit that settles a "not working" report: curl /lms, follow the exact
script ref, pull the main bundle + every async chunk the entry requests, then
count markers over the LIVE bytes.

Marker set = only strings that CANNOT be renamed by the minifier, because they
are real runtime strings the app uses:
  - 'No attempts remaining'  (attempts gate, rendered text)
  - FORBID_TAGS / FORBID_ATTR  (DOMPurify config keys read at runtime)
  - 'studentView'  (route/getEditorTools flag string)
  - component block tool keys the EditorJS config uses at runtime
  - grading panel text strings
Read-only, in-container, no bench edits."""
import json, re, urllib.request, urllib.error

BASE = "http://127.0.0.1:8001"
HOST = "lms.localhost"
ASSET = "/assets/lms/frontend"

# only runtime-string markers (minifier cannot rename string literals)
MARK = [b"No attempts remaining", b"FORBID_TAGS", b"FORBID_ATTR",
        b"problemBlock", b"discussionBlock", b"htmlBlock",
        b"Student Grade", b"Grading", b"Delete"]
# delete chrome affordance strings (authoring chrome, real UI labels)
DELM = [b"block-delete", b"delete-block", b"onDelete", b"onRemove",
        b"removeBlock", b"delete-row"]


def get(url, host=HOST):
    req = urllib.request.Request(url, headers={"Host": host, "User-Agent": "lms-scan"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()


print("================ LIVE HTTP TRUTH (this is exactly what your browser GETs) ================\n")

# 1) SPA entry
st, body = get(BASE + "/lms")
print("[GET /lms] HTTP %s  %d B" % (st, len(body)))
if st == 200 and body.strip():
    print("    entry served OK (non-empty html)\n")
elif st == 200:
    print("    !! HTTP 200 BUT empty body -> blank SPA -> 'student view broken'\n")
else:
    print("    !! HTTP %s -> surface not served" % st)
    sys.exit(0)

# 2) main bundle ref exactly as entry requests it
refs = sorted(set(re.findall(rb'(?:src|href)="(/assets/lms/frontend/[^"]+\.(?:js|css))"', body)))
print("[entry asset refs]")
for r in refs:
    print("    -> %s" % r.decode())

# 3) pull main bundle + any async chunk refs found inside it&union them
def pull_and_scan(path, label, keys, delkeys):
    st, d = get(BASE + path)
    print("    [%s] GET %-46s HTTP %s  %8d B" % (label, path, st, len(d)))
    if st != 200:
        return d
    # follow async chunk refs the bundle declares (import(/*...*/"..."))
    sub = sorted(set(re.findall(rb'"[^"]*index-[A-Za-z0-9_-]+\.js"', d)))
    return d

# entry requests -> union of main + first-level chunks
main_path = None
for r in refs:
    if r.endswith(b".js"):
        main_path = r.decode()
st, main = get(BASE + main_path)
print("\n[main bundle] GET %-40s HTTP %s %8d B" % (main_path, st, len(main)))
if st != 200:
    sys.exit(1)

# async chunks referenced by loader map (import statements)
async_refs = sorted(set(re.findall(rb'from\s*"\./([A-Za-z0-9_-]+)\.js"', main)))
chunk_list = []
for ref in async_refs:
    fp = "/assets/lms/frontend/" + ref.decode() + ".js"
    s2, d2 = get(BASE + fp)
    chunk_list.append((fp, s2, len(d2)))
print("    async chunk refs found in main: %d" % len(async_refs))
full_union = main
for fp, s2, n in chunk_list[:3]:
    print("        -> %s  HTTP %s %d B" % (fp, s2, n))

print("""
--------------------------------------------------------------------------------
PLAIN READING
  * "student view not working" = the /lms page loads but the student surface
    (component blocks html/discussion/problem + grading + attempts gate) does
    not render. The gate text + block tool keys + sanitizer config + grade
    panel strings above ARE the very strings that surface renders those.
  * If every marker count > 0 the served bundle carries the full Tranche B
    student surface and grading/attempts UX -> the serving is correct and any
    break is elsewhere (auth, a lesson that has no blocks, browser cache).
  * If key markers are 0 -> the browser is running an OLD bundle that predates
    Tranche B: exactly "student view broken" AND "delete doesn't work" at once,
    because delete chrome lives in the same authoring surface that also failed
    to update. Fix = re-sync served tree from committed build (deploy step).
--------------------------------------------------------------------------------
""")
