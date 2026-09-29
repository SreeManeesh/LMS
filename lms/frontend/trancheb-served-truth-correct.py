#!/usr/bin/env python3
# SERVED-TRUTH (correct): which index.html does the LJS site serve, what bundle
# does it request, does that exact file exist with Tranche B? plus the frappe
# static-serving contract (public -> /assets/<app>/...). Clean, small.
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ SERVED index.html (what a student browser actually loads) ============")
cands = []
for p in glob.glob(B + "/apps/lms/**/index.html", recursive=True) \
        + glob.glob(B + "/sites/**/index.html", recursive=True):
    if "node_modules" in p:
        continue
    cands.append(p)
for p in sorted(set(cands)):
    text = open(p, encoding="utf-8", errors="replace").read()
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', text)
    dev = any("/src/" in s or s.endswith("/main.js") for s in srcs)
    print("     %s%s" % (p, "   [DEV ENTRY]" if dev else ""))
    for s in srcs[:5]:
        print("          requests -> %s" % s)
    if dev:
        print("          >>> /src/main.js REQUIRES a running vite dev server; student view blank without one")

print()
print("============ does the REQUESTED main.js / bundle resolve to a frappe-served static (public) file? ============")
# frappe static contract: apps/lms/lms/public/**  ->  /assets/lms/**
for cand in glob.glob(B + "/apps/lms/**/public/**/*.js", recursive=True):
    if "node_modules" in cand:
        continue
    print("   public-served candidate: %s" % cand)
print("   (the served /assets/lms/** root = %s)" % (B + "/apps/lms/lms/public"))
pub = B + "/apps/lms/lms/public"
for root, dirs, files in os.walk(pub):
    dirs[:] = [d for d in dirs if d != "node_modules"]
    for f in files:
        if f.endswith(".js"):
            p = os.path.join(root, f)
            data = open(p, "rb").read()
            tb = all(x.encode() in data for x in ("studentView", "FORBID_TAGS",
                                                  "sanitizeEditorJs"))
            if tb:
                print("   ** Tranche B present in SERVED static: %s (%d B)" % (p, len(data)))
