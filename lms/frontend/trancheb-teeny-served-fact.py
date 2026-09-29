#!/usr/bin/env python3
# TEENY decisive: what does the SERVED student page actually request, does that
# target exist, and (if it's the new prod bundle) does it contain Tranche B?
import glob, os, re

B = "/home/frappe/frappe-bench"

def sh(c):
    import subprocess
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("== served index.html candidates (whole bench, non-node_modules) ==")
cands = []
for p in glob.glob(B + "/apps/lms/**/index.html", recursive=True):
    if "node_modules" in p:
        continue
    cands.append(p)
for p in cands:
    txt = open(p, encoding="utf-8", errors="replace").read()
    m = re.findall(r'(?:src|href)="([^"]+)"', txt)
    js = [s for s in m if s.endswith(".js") or "main" in s]
    print("   %s" % p)
    for s in js[:3]:
        print("        requests -> %s" % s)
        fq = s if s.startswith("/") else os.path.join(os.path.dirname(p), s)
        rel = fq.lstrip("/")
        for base in (B + "/apps/lms", B + "/sites"):
            if os.path.isfile(os.path.join(base, rel)):
                print("             FOUND at %s" % os.path.join(base, rel))
        else:
            pass
# the real served public entry that frappe mounts at /assets/lms/frontend:
pfr = B + "/apps/lms/lms/public/frontend/index.html"
print("   served-from-public entry %s -> %s" % (pfr, os.path.isfile(pfr)))
if os.path.isfile(pfr):
    print("        requests -> %s" %
          re.findall(r'(?:src|href)="([^"]+)"', open(pfr, encoding="utf-8", errors="replace").read())[:3])
print()
print("== is the bench with a vite dev server able to back a 'src/main.js' request? ==")
ps = sh("ps ax | grep -iE 'vite|yarn .*dev|node .*serve' | grep -v grep")
print("   dev-server running: %s" % ("YES -> " + ps.strip().splitlines()[0] if ps.strip() else "NO"))
print()
print("== final: does ANY index-*.js bundle (prod) on the bench contain Tranche B threading? ==")
for p in glob.glob(B + "/apps/lms/**/index-*.js", recursive=True):
    if "node_modules" in p:
        continue
    data = open(p, "rb").read()
    struck = (b"studentView" in data and b"FORBID_TAGS" in data
              and b"sanitizeEditorJs" in data)
    print("   %s -> %d B  TrancheB=%s" % (p, len(data), "YES" if struck else "no"))
