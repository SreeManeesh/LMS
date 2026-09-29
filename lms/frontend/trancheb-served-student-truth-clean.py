#!/usr/bin/env python3
# CLEAN minimal: is the served student surface backed by the Tranche B bundle,
# and does that bundle live at the /assets/lms path frappe actually serves?
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ 1) served /lms entry candidates (index.html that nginx/frappe serves) ============")
hits = []
for p in sorted(set(glob.glob(B + "/apps/lms/**/index.html", recursive=True))):
    if "node_modules" in p:
        continue
    hits.append(p)
for p in hits:
    txt = open(p, encoding="utf-8", errors="replace").read()
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    print("     %s" % p)
    for s in srcs[:4]:
        print("           -> %s" % s)

print()
print("============ 2) the /assets/lms served bundle = Tranche B? (frappe public dir) ============")
tb = None
for p in sorted(glob.glob(B + "/apps/lms/lms/public/**/*.js", recursive=True)):
    if "node_modules" in p or not re.search(r"index-[A-Za-z0-9]+\.js$", p):
        continue
    data = open(p, "rb").read()
    ok = all(x.encode() in data for x in ("studentView", "FORBID_TAGS",
                                          "sanitizeEditorJs", "No attempts remaining"))
    print("     %s  (%d B)  TrancheB=%s" % (p, len(data), "YES" if ok else "no"))
    if ok and not tb:
        tb = p
if not tb:
    print("     !! served bundle does NOT contain the studentView threading")
    print("     !! -> students 404/blank: serve surfaces because the served entry requests src/main.js (vite dev)")
else:
    print()
    print("     >>> served bundle CONTAINS Tranche B. Verifying its async chunks are present beside it:")
    data = open(tb, "rb").read()
    refs = set(re.findall(rb"[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js", data))
    miss = 0
    d = os.path.dirname(tb)
    for r in sorted(refs):
        hit = glob.glob(d + "/**/" + r.decode(), recursive=True)
        if not hit:
            print("           MISSING chunk: %s" % r.decode())
            miss += 1
    print("           %d distinct chunk refs, %d missing (0 expected)" % (len(refs), miss))

print()
print("============ 3) is a vite dev server up (required only for src/main.js entries)? ============")
out = sh("ps ax | grep -iE 'vite|yarn .*dev|node .*serve' | grep -v grep")
print("     %s" % (out.strip() if out.strip() else "(none)"))

print()
print("============ 4) LIVE: what does the site answer for a student lesson request? ============")
port = sh("grep -oE '\"webserver_port\" *: *\"[0-9]+\"' %s/sites/common_site_config.json" % B)
port = (re.search(r"\"([0-9]+)\"", port) or [None, "8000"])[1] if port else "8000"
for path in ("/lms",):
    code = sh("curl -s -o /dev/null -w '%%{http_code}' -H 'Host: lms.localhost' "
              "http://127.0.0.1:%s%s" % (port, path))
    print("     /lms  -> HTTP %s" % code)
