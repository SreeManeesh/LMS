#!/usr/bin/env python3
# FIX (deploy-level, frappe-standard): rebuild the LMS frontend so the SERVED
# bundle (lms/public/frontend/assets/index-*.js + the index.html that requests
# it) actually contains Tranche B, then prove the served pair is Tranche B.
# In-container; quoting-safe (we drive the build through python, not PS shell).
import glob, os, re, shutil, subprocess, sys

B = "/home/frappe/frappe-bench"
FE = B + "/apps/lms/frontend"

def sh(c):
    try:
        r = subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
        return r.returncode, (r.stdout or "")[-6000:]
    except Exception as e:
        return 1, str(e)

def tbb(path):
    try:
        d = open(path, "rb").read()
    except Exception:
        return False
    return all(x.encode() in d for x in
               ("studentView", "FORBID_TAGS", "sanitizeEditorJs"))

print("== 1) how THIS app emits its prod bundle: package.json build script + vite outDir ==")
for p in (FE + "/package.json", FE + "/vite.config.js", FE + "/vite.config.ts"):
    if os.path.isfile(p):
        print("     -- %s --" % p.replace(B, ""))
        txt = open(p, encoding="utf-8", errors="replace").read()
        for m in re.findall(r'"((?:build|build:css|stage):?[^"]*)"\s*:\s*"([^"]+)"', txt):
            print("           %-16s -> %s" % (m[0], m[1]))
        for m in re.findall(r'(?:outDir|_output)\s*[=:]\s*["\x27]([^"\x27]+)["\x27]', txt):
            print("           outDir/emit = %s" % m[0])

print()
print("== 2) RUN the real build (this is what regenerates the SERVED public bundle) ==")
rc, out = sh("cd %s && yarn build 2>&1 | tail -n 14" % FE)
print("     build rc=%d" % rc)
print(out.replace(B, "…") and ("\n".join("          " + l for l in out.splitlines()[:14])))

print()
print("== 3) what did the build place under the SERVED public frontend dir? ==")
PUB = B + "/apps/lms/lms/public/frontend"
assets = sorted(glob.glob(PUB + "/assets/index-*.js"))
new_html = PUB + "/index.html"
print("     served index.html = %s (exists=%s)" % (new_html, os.path.isfile(new_html)))
refs = []
if os.path.isfile(new_html):
    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"',
                      open(new_html, encoding="utf-8", errors="replace").read())
print("     served index.html now requests:")
for r in refs[:5]:
    print("          -> %s" % r)
print("     bundles under served assets dir:")
for a in assets:
    print("          %s   TrancheB=%s" % (a.replace(PUB, ""), "YES" if tbb(a) else "NO"))

# THE decisive gate: the exact bundle the served index.html requests MUST be Tranche B
served_js = next((r.split("/")[-1] for r in refs if ".js" in r), None)
print()
print("== 4) VERDICT (what the student browser now actually gets) ==")
ok = served_js and any(a.endswith(served_js) and tbb(a) for a in assets)
print("     served bundle=%s  TrancheB-on-served=%s" %
      (served_js, "YES ✅" if ok else "NO ❌"))
if not ok:
    print("     --> deploy fix incomplete: run the bench build for this app:")
    print("         cd %s && yarn build (" % FE)
    print("         then copy the emitted index-*.js into %s/assets/ " % PUB)
    print("         and repoint public/frontend/index.html at its hash).")
