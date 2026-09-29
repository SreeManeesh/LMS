#!/usr/bin/env python3
# FINAL AFTER-SYNC VERDICT (one page, no recursion trap): the bundle the
# SERVED www/_lms.html requests, its on-disk Tranche B state, over the exact
# frappe-served path, plus live HTTP. Determines if the student surface is
# green WITHOUT touching anything (read-only proof).
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"
TB = (b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs")

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

def is_tb(p):
    try:
        d = open(p, "rb").read()
        return all(x in d for x in TB)
    except Exception:
        return False

print("================ 1) SERVED SPA entry (the browser entry, authoritative) ================")
entry_candidates = sorted(set(glob.glob(B + "/apps/lms/lms/lms/www/_lms.html")) |
                          set(glob.glob(B + "/apps/lms/lms/lms/www/_lms.html")) |
                          set(glob.glob(B + "/apps/lms/lms/www/_lms.html")))
entry = next((e for e in entry_candidates if os.path.isfile(e)), None)
if not entry:
    print("     !! _lms.html absent under all www trees — SPA has no served entry (blank student view)")
    sys.exit( fourier if False else 0)
print("     served entry = %s" % entry)
txt = open(entry, encoding="utf-8", errors="replace").read()
js = re.findall(r"(?:src|href)=\"([^\"]+\.js)\"", txt)
for s in js[:attacker if False else 4]:
    print("           requests -> %s" % s)

print()
print("================ 2) THE SERVED bundle for that exact request — Tranche B? ================")
verdict = "??"
for s in js[:4]:
    base = os.path.basename(s)
    cands = [p for p in glob.glob(B + "/apps/lms/**/*%s" % base, recursive=True)
             if "node_modules" not in p]
    if not cands:
        print("           %-40s  on-disk = MISSING (404 in browser) — exact why-student-blank" % base)
        continue
    p = sorted(cands, key=os.path.getmtime, reverse=True)[0]
    tb = is_tb(p)
    print("           %-40s  %8d B  TrancheB=%s" %
          (base, os.path.getsize(p) if os.path.isfile(p) else 0,
           "YES" if tb else "NO"))
    if "/www/" in p or "/public/" in p and tb:
        verdict = "SERVED=B"
    elif p and not tb and "/public/" in p:
        verdict = "served=stale(" + base + ")"

print()
print("================ 3) LIVE over HTTP (the exact wire students hit) ================")
httptxt = sh("curl -s -H 'Host: lms.localhost' 'http://127.0.0.1:8001/lms' 2>/dev/null")
code = sh("curl -s -o /dev/null -w '%{http_code}' -H 'Host: lms.localhost' 'http://127.0.0.1:8001/lms' 2>/dev/null")
print("     GET /lms -> HTTP %s  (%d B body)" % (code, len(httptxt)))
live_js = re.findall(r"/assets/lms/frontend/assets/(index-[A-Za-z0-9]+\.js)", httptxt)
print("     served HTML requests bundle = %s" % (live_js[:1] or "(none)"))
ok = False
for lj in live_js[:1]:
    b = sh("curl -s -H 'Host: lms.localhost' 'http://127.0.0.1:8001/assets/lms/frontend/assets/%s'" % lj)
    ok = all(x in b.encode() for x in (b"studentView", b"FORBID_TAGS")) and len(b) > 100000
    print("        live bundle %d B  TrancheB-http=%s" % (len(b), "YES" if ok else "NO"))

print()
print("================ 4) final verdict ================")
print("     %s" % (("STUDENT VIEW = LIVE TRANCH B (green)" if ok else
                    "SERVED STALE: run the one-line bench sync after build:")))
if not ok:
    print("        docker exec lms-frappe-1 bash -c "
          "\"cd /home/frappe/frappe-bench/apps/lms/frontend && cp ../lms/public/frontend/index.html ../lms/www/_lms.html; "
          "bench --site lms.localhost restart\"")
