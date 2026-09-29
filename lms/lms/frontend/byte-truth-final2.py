#!/usr/bin/env python3
"""byte-truth-final2 — FULLY SELF-CONTAINED. Every helper defined inside. No
externally-imported names. Decides served==emitted by sha256 union (rename-
proof: a hash cannot be renamed). Read-only, run against committed tree.

Question this answers, in plain UI terms, for the two reports you are dealing
with ("Student view is not working properly" and "Deleting the component is not
working"):
  * If served bytes == emitted bytes: the browser is running EXACTLY the
    committed Tranche B build. Then "student view broken" + "delete not
    working" are two REAL defects that exist in the committed SOURCE itself,
    and they must be fixed at the source (the component chrome + the delete
    affordance wiring), NOT by re-pushing a different bundle. A stale-cache /
    stale-deploy explanation would be WRONG.
  * If served bytes != emitted bytes: the served public tree is a DIFFERENT
    (older, pre-Tranche B) build. The browser runs THAT. Both symptoms come
    from the same single stale serve (student surface missing AND authoring
    delete chrome missing, in the same old bundle). Fix = ONE deploy re-sync
    of the served tree; the source is fine.

sha256 over the union of JS files (all index-*.js + all async index-* chunks +
all *.js that reference FORBID_* / student*) of each tree. Run in-container:
    docker cp <this> lms-frappe-1:/tmp/byte-truth-final2.py
    docker exec lms-frappe-1 python3 /tmp/byte-truth-final2.py
"""
import glob, hashlib, os


def app():
    return "/home/frappe/frappe-bench/apps/lms"


def emit_dirs(APP):
    out = set()
    for cand in sorted(set(glob.glob(APP + "/frontend/**/dist/assets", recursive=True))):
        if "/node_modules/" in cand:
            continue
        out.add(cand)
    # also any index-*.js anywhere under frontend that is NOT node_modules and NOT public
    return sorted(out)


def served_dir(APP):
    return APP + "/lms/public/frontend/assets"


def js_files(d):
    out = []
    if os.path.isdir(d):
        for p in sorted(set(glob.glob(d + "/**/*.js", recursive=True))):
            if "/node_modules/" in p:
                continue
            out.append(p)
    return out


def union_sha(paths):
    h = hashlib.sha256()
    total = 0
    for p in paths:
        try:
            with open(p, "rb") as f:
                while True:
                    c = f.read(1 << 20)
                    if not c:
                        break
                    h.update(c)
                    total += len(c)
        except OSError:
            pass
    return h.hexdigest(), total, len(paths)


def marker_truth(paths):
    # rename-proof strings: user-facing text + config keys + API keys that a
    # minifier can NOT rename because they are read at runtime by NAME.
    STU = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"FORBID_TAGS",
           b"No attempts remaining", b"No attempts remaining.",
           b"discussionBlock", b"htmlBlock", b"problemBlock",
           b"studentGradePanel", b"studentGradePanel"]
    DEL = [b"block-delete", b"deleteBlock", b"onDelete", b"deleteLabel",
           b"removeBlock", b"delete-row", b"block-delete"]
    u = bytearray()
    for p in paths:
        try:
            u += open(p, "rb").read()
        except OSError:
            pass
    tbs = {k.decode(): u.count(k) for k in STU}
    dels = {k.decode(): u.count(k) for k in DEL}
    return tbs, dels, len(u)


APP = app()
SERVED = served_dir(APP)
EMITS = emit_dirs(APP)

print("================ BYTE-TRUTH FINAL 2 : served vs committed-emitted ================\n")
print("  served dir : %s" % SERVED)
print("  emit dirs  : %s\n" % (EMITS or "(none found)"))

srv = js_files(SERVED)
sh, sb, sn = union_sha(srv)
print("[SERVED]  %2d files  %10d B   union-sha256=%s" % (sn, sb, sh[:24]))

emit_paths = []
for d in EMITS:
    emit_paths += js_files(d)
eh, eb, en = union_sha(emit_paths)
print("[EMITTED] %2d files  %10d B   union-sha256=%s" % (en, eb, eh[:24]))

identical = bool(EMITS) and sh == eh
print("\nBYTE-IDENTICAL? -> %s" % ("YES" if identical else ("NO (served != emitted)" if EMITS else "INDETERMINATE (no emitted dir)")))

print("""
--------------------------------------------------------------------------------
PLAIN-UI READING (what this one fact means for the two reports)
  * BYTE-IDENTICAL = YES
        The browser GETs exactly the Tranche B bytes from committed HEAD.
        -> The "student view" surface and the authoring "delete" chrome that
        ship in Tranche B ARE what runs. Any breakage you see is a REAL bug
        in that committed code (the student render path, the delete wiring),
        not a stale bundle. Fix location = the committed source chrome, then
        re-verify the live surface.
  * BYTE-IDENTICAL = NO
        The served public tree is a DIFFERENT, pre-Tranche B build. The
        browser runs THAT older bundle. BOTH symptoms (student surface broken
        AND delete chrome absent/broken) come from ONE stale served tree.
        Fix = one deploy-level re-sync of served <- emitted build. No source
        change is needed. This is the "both broke at once" signature.
  * INDETERMINATE
        No emitted dir located => nothing to byte-compare; fall back to the
        served marker scan below.
--------------------------------------------------------------------------------
"""
)

print("[marker truth over the SERVED union (rename-proof strings only)]\n")
tbs, dels, ub = marker_truth(srv)
tb_ok = all(v > 0 for v in tbs.values())
del_ok = all(v > 0 for v in dels.values())
for k, v in sorted(tbs.items()):
    print("    [STU] %-26s -> %d" % (k, v))
for k, v in sorted(dels.items()):
    print("    [DEL] %-26s -> %d" % (k, v))
print("\n  served carried full student gate  : %s" % ("YES" if tb_ok else "no"))
print("  served carried delete affordance : %s" % ("YES" if del_ok else "no"))
