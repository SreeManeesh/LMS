#!/usr/bin/env python3
# MINIMAL DECISIVE — printed BY the bench, read INTO the bench process via stdin.
# Q1: what does the served entry request?
# Q2: does the bench's OWN served bundle contain Tranche B?
# Q3: does a dev-server-less entry even make sense (frappe serves prod /assets)?
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("Q1  served entry request:")
for p in sorted(set(glob.glob(B + "/**/index.html", recursive=True))):
    if "node_modules" in p or "test" in p.lower():
        continue
    txt = open(p, encoding="utf-8", errors="replace").read()
    js = re.findall(r'(?:src|href)="([^"]+\.js)"', txt)
    dev = any(re.search(r"/src/main\.js$", s) for s in js)
    print("     %s  %s" % (p, "DEV-ENTRY" if dev else "PROD"))
    for s in js[:4]:
        print("           -> " + s)

print()
print("Q2  Tranche B in the served public bundle:")
cands = []
for p in sorted(set(glob.glob(B + "/apps/lms/lms/public/**/*.js", recursive=True))):
    if "node_modules" in p:
        continue
    try:
        data = open(p, "rb").read()
    except Exception:
        continue
    if all(x.encode() in data for x in ("studentView", "FORBID_TAGS", "sanitizeEditorJs")):
        cands.append((len(data), p))
for sz, p in sorted(cands, reverse=True)[:3]:
    print("   ** %7d B  %s" % (sz, p))
if not cands:
    print("   (none in lms/public)")

print()
print("Q3  frappe static contract: is /assets/lms served from apps/lms/lms/public?")
conf = sh("grep -rnE 'assets|lms' %s/config/nginx*.conf 2>/dev/null | grep -iE 'alias|root' | head -n 4" % B) \
    or sh("grep -rnE 'assets\\|lms' %s/sites/*/conf/nginx.conf 2>/dev/null | grep -iE 'alias|root' | head -n 4" % B)
print(conf.strip() and ("     " + conf.strip().replace("\n", "\n     ")) or "     (no explicit assets alias in conf; frappe default mounts /assets/<app>/ -> apps/<app>/<app>/public)")
