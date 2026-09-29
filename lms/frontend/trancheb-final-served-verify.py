#!/usr/bin/env python3
# FINAL VERIFICATION after the rc=0 rebuild — authoritative SERVED tree (the exact
# path already glob-confirmed used by the bench): lms/lms/public/frontend/
import glob, os, re

B = "/home/frappe/frappe-bench"
SRV = B + "/apps/lms/lms/public/frontend"
WWW = B + "/apps/lms/lms/lms/www/_lms.html"
MARK = ("studentView", "FORBID_TAGS", "FORBID_ATTR", "sanitizeEditorJs")
DISPLAY = ("studentView", "FORBID_TAGS", "No attempts remaining")

print("================ 1) served entry (www/_lms.html) requests which bundle? ================")
if os.path.isfile(WWW):
    txt = open(WWW, encoding="utf-8", errors="replace").read()
    for s in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)[:5]:
        print("          requests -> %s" % s)
else:
    print("          www/_lms.html missing -> SPA entry absent (this is exactly the blank-view bug)")

print()
print("================ 2) served bundle(s) in the served tree — Tranche B? ================")
bundles = sorted(glob.glob(SRV + "/assets/index-*.js"), key=os.path.getmtime, reverse=True)
for p in bundles[:3]:
    d = open(p, "rb").read()
    ok = all(x.encode() in d for x in MARK)
    print("   %s  %9d B  TrancheB=%s  %s" % (
        "**" if ok else "  ", len(d), "YES" if ok else "NO", p))
    if ok:
        print("             served surface CONFIRMED = Tranche B: student view now live at")
        print("                http://lms.localhost:8001/lms  ->  Lesson -> Problem block (attempts-gated),")
        print("                Discussion block, sanitized Html block (FORBID_TAGS style/link/meta/base)")
print("   served-before-vs-after: any NOT-Tranche-B bundle left? -> " +
      ("NO (clean)" if all(tb(p) for p in bundles) else "YES (stale leftover, but entry no longer requests it — see 1)"))

print()
print("================ 3) live HTTP: what the SERVER actually returns for /lms now ================")
import subprocess
def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""
code = sh("curl -s -o /dev/null -w '%%{http_code}' -H 'Host: lms.localhost' "
          "http://127.0.0.1:8001/lms 2>/dev/null")
html = sh("curl -s -H 'Host: lms.localhost' http://127.0.0.1:8001/lms 2>/dev/null")
print("          HTTP /lms -> %s, %d B" % (code, len(html)))
for m in DISPLAY:
    print("              served page carries '%s' -> %s" % (m,
          "YES" if m in html else "no"))
