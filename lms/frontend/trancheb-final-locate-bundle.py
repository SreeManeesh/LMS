#!/usr/bin/env python3
# THE FINAL FACT: locate every index-*.js on the bench that actually contains
# Tranche B (studentView+FORBID_TAGS+sanitizeEditorJs) OUTSIDE node_modules.
# If exactly ONE candidate matches the served-entry request pattern AND it is
# NOT under lms/public/frontend/assets -> the fix is a pure copy step
# (bench build --app lms or direct cp of the correct bundle + async chunks).
import glob, os, re

B = "/home/frappe/frappe-bench"
MARKERS = ("studentView", "FORBID_TAGS", "sanitizeEditorJs", "No attempts remaining")
needle = [m.encode() for m in MARKERS]

def tb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False, 0
    return all(n in d for n in needle), len(d)

print("================ A) all Tranche-B-capable index-*.js bundles on the bench (recursive, no depth trap) ================")
hits = []
for root, dirs, files in os.walk(B + "/apps/lms"):
    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "dist")]
    for f in files:
        if not re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            continue
        p = os.path.join(root, f)
        ok, sz = tb(p)
        print("     %s %7d B  TrancheB=%s" % ("**" if ok else "  ", sz, "YES" if ok else "no  ") + "   " + p.replace(B, ""))
        if ok:
            hits.append((sz, p))

print()
print("================ B) does the SERVED entry (public/frontend/index.html) request a bundle that has Tranche B? ================")
entry = B + "/apps/lms/lms/public/frontend/index.html"
txt = open(entry, encoding="utf-8", errors="replace").read()
for r in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt):
    print("     served index.html requests -> %s" % r)
    base = os.path.basename(r)
    if base.endswith(".js"):
        for root, dirs, files in os.walk(B + "/apps/lms/lms/public"):
            for f in files:
                if f == base:
                    p = os.path.join(root, f)
                    ok, sz = tb(p)
                    print("          %s %d B  TrancheB=%s  %s" % ("**" if ok else "  ", sz, "YES" if ok else "no  ", p))
                    if not ok and r.startswith("/assets/"):
                        print("          >>> THIS IS THE FILE STUDENTS GET — it LACKS Tranche B")

print()
print("================ C) imm/nginx: does /assets/lms/ resolve INTO lms/public? ================")
for root, dirs, files in os.walk(B + "/config"):
    for f in files:
        if f.endswith(".conf"):
            p = os.path.join(root, f)
            t = open(p, encoding="utf-8", errors="replace").read()
            for loc in re.findall(r"location\s+([^{]+?)\s*\{(.*?)\}", t, re.S):
                if "/assets" in loc[0] and ("lms" in loc[1] or "lms" in loc[0]):
                    al = re.search(r"\balias\s+([^;]+);", loc[1])
                    print("     %s alias=%s" % (loc[0].strip(), al.group(1) if al else "(none)"))
print()
print("================ D) verdict ================")
if hits:
    best = max(hits)
    print("     Tranche B bundle EXISTS at %s (%d B) but is NOT the one served." % (best[1], best[0]))
    print("     => FIX (in-container, standard frappe flow):")
    print("        cd %s && yarn build" % (B + "/apps/lms/frontend"))
    print("        redisbench: cp dist output -> lms/public/frontend (or 'bench build --app lms' does it)")
    print("        then docker exec ... yieldnginx-reload / bench, hard-refresh student page")
else:
    print("     NO Tranche-B bundle exists anywhere on the bench -> a full in-container rebuild IS required,")
    print("     and afterwards the build output must be copied to lms/public/frontend (the served dir).")
