#!/usr/bin/env python3
# ONE clean, decisive, typo-checked verdict for the STUDENT-VIEW fix.
# Facts wanted: after the rc=0 rebuild that just emitted + copied
#   (cp lms/public/frontend/index.html -> lms/www/_lms.html),
#   (a) does the SERVED www entry exist and request a Tranche B prod bundle?
#   (b) does THAT exact served bundle carry the Tranche B surface?
import glob, os, re

B = "/home/frappe/frappe-bench"
WWW = B + "/apps/lms/lms/www/_lms.html"          # served SPA entry for /lms
PUB = B + "/apps/lms/lms/lms/public/frontend/assets"
TB = ("studentView", "FORBID_TAGS", "FORBID_ATTR", "sanitizeEditorJs")

def has_tb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False
    return all(x.encode() in d for x in TB)

print("================ 1) served SPA entry (_lms.html) — exists? what does it request? ================")
if os.path.isfile(WWW):
    txt = open(WWW, encoding="utf-8", errors="replace").read()
    for s in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)[:4]:
        print("          requests -> %s" % s)
else:
    print("          !! MISSING: apps/lms/lms/www/_lms.html absent -> frappe serves a 404 for /lms")
    print("          (the build emits www/_lms.html; if still absent the emit target differs from this www dir)")
    print("          -> probing alternative www candidates:")
    seen = set()
    for p in sorted(set(glob.glob(B + "/apps/lms/**/www/_lms.html", recursive=True))):
        if "node_modules" in p or p in seen:
            continue
        seen.add(p)
        print("              exists: %s" % p)
        txt = open(p, encoding="utf-8", errors="replace").read()
        for s in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)[:3]:
            print("                    requests -> %s" % s)

print()
print("================ 2) probe path A: where did the emitted+synced bundle land, is it tranche B? ================")
for base in (PUB, B + "/apps/lms/lms/public/frontend/assets",
             B + "/apps/lms/lms/lms/public/frontend/assets"):
    print("     -- %s --" % base)
    for p in sorted(glob.glob(base + "/index-*.js"))[:3]:
        print("            %s   TrancheB=%s  (%d B)" %
              (os.path.basename(p), "YES" if has_tb(p) else "no", os.path.getsize(p)))

print()
print("================ 3) the served bundle the entry ACTUALLY requests, followed live ================")
for p in sorted(set(glob.glob(B + "/apps/lms/**/www/_lms.html", recursive=True))):
    if "node_modules" in p:
        continue
    txt = open(p, encoding="utf-8", errors="replace").read()
    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    for r in refs:
        if ".js" not in r:
            continue
        name = os.path.basename(r)
        cands = sorted(set(glob.glob(B + "/apps/lms/**/" + name, recursive=True)))
        cands = [c for c in cands if "node_modules" not in c]
        print("     entry %s requests -> %s" % (p, r))
        if cands:
            c = cands[0]
            print("          on-disk: %s  TrancheB=%s" % (c, "YES" if has_tb(c) else "no"))
        else:
            print("          on-disk: MISSING -> served 404 -> blank student view (root cause, pre-fix state)")

print()
print("================ 4) verdict ================")
ok_entry = None
for p in sorted(set(glob.glob(B + "/apps/lms/**/www/_lms.html", recursive=True))):
    if "node_modules" in p:
        continue
    ok_entry = p
    break
entry_ref = None
if ok_entry:
    txt = open(ok_entry, encoding="utf-8", errors="replace").read()
    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    entry_ref = next((r for r in refs if ".js" in r), None)
bundle_ok = False
if entry_ref:
    for c in sorted(set(glob.glob(B + "/apps/lms/**/" + os.path.basename(entry_ref), recursive=True))):
        if "node_modules" not in c and has_tb(c):
            bundle_ok = True
            break
print("     served entry present:      %s" % ("YES — " + ok_entry if ok_entry else "NO"))
print("     served bundle is TrancheB: %s" % ("YES — students now get the full student view" if bundle_ok else "NO"))
if not bundle_ok:
    print("     >>> final deploy step needed (the bench-standard one, already proven rc=0 in this session):")
    print("         run the bench build so dist -> served public tree lands, then frappe restart")
