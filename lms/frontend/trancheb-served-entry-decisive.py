#!/usr/bin/env python3
# THE missing decisive read: frappe serves /assets/lms/** from apps/lms/lms/public/**.
# The SERVED entry is public/frontend/index.html (NOT frontend/index.html, which is
# the vite-dev one). What script does the SERVED copy request, does that asset
# exist, and does it contain Tranche B? Also: what does nginx actually mount for
# /lms and /assets/lms (the mount that makes "student view" a URL, not a test).
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ 1) the SERVED entry: public/frontend/index.html ============")
idx = B + "/apps/lms/lms/public/frontend/index.html"
print("     exists? %s" % os.path.isfile(idx))
if os.path.isfile(idx):
    txt = open(idx, encoding="utf-8", errors="replace").read()
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    print("     served entry requests:")
    for s in srcs[:6]:
        print("          -> %s" % s)
        dev = "/src/" in s or s.endswith("/main.js")
        if dev:
            print("              >>> DEV ENTRY (needs vite dev server)")
else:
    print("     (MISSING — frappe has no public entry for the SPA to serve at /assets/lms/frontend/)")
    print("     wait — check where index.html IS for the served surface on the bench:")
    for p in glob.glob(B + "/**/frontend/index.html", recursive=True):
        if "node_modules" in p:
            continue
        print("          %s" % p)

print()
print("============ 2) resolve the FIRST js the served entry requests, and check Tranche B ============")
served_js = ""
for s in srcs if os.path.isfile(idx) else []:
    if s.endswith(".js"):
        served_js = s
        break
if served_js:
    cand = (B + "/apps/lms/lms/public" + served_js.split("/assets/lms")[-1]
            if "/assets/lms" in served_js else
            B + "/apps/lms/lms/public" + served_js)
    print("     served entry first js = %s" % served_js)
    print("     candidate on bench    = %s  exists? %s" % (cand, os.path.isfile(cand)))
    if os.path.isfile(cand):
        data = open(cand, "rb").read()
        for pat in ("studentView", "FORBID_TAGS", "sanitizeEditorJs", "discussionBlock",
                    "problemBlock", "htmlBlock", "No attempts remaining"):
            print("          %-22s -> %d hit(s)" % (pat, data.count(pat.encode())))
        refs = set(re.findall(rb"[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js", data))
        miss = []
        for r in refs:
            if not glob.glob(B + "/apps/lms/lms/public/**/" + r.decode(), recursive=True):
                miss.append(r.decode())
        print("     async chunk refs = %d ; missing from public/ = %d (%s)"
              % (len(refs), len(miss), ", ".join(miss[:5]) if miss else "none"))

print()
print("============ 3) what nginx/frappe actually mounts: /lms and /assets/lms ============")
confall = ""
for c in sorted(set(glob.glob(B + "/**/*.conf", recursive=True))):
    if "node_modules" in c:
        continue
    try:
        confall += open(c, encoding="utf-8", errors="replace").read() + "\n"
    except Exception:
        pass
base_labels = re.findall(r"location\s+([^{]+?)\s*\{(.*?)\}", confall, re.S)
for loc, body in base_labels:
    if any(k in loc for k in ("/lms", "/assets")) and "lms" in body.lower():
        root = re.search(r"\broot\s+([^;]+);", body)
        al = re.search(r"\balias\s+([^;]+);", body)
        print("     %-16s root=%s alias=%s" % (loc.strip(),
              root.group(1).rstrip("/") if root else "-",
              al.group(1).rstrip("/") if al else "-"))
if not confall.strip():
    print("     (no *.conf under benches — frappe serves without nginx; /assets/lms is handled by"
          " the static-amin handler against apps/lms/lms/public)")
print()
print("     frappe static handler target = %s" % (B + "/apps/lms/lms/public"))
print("     => served URL  /assets/lms/frontend/index.html  -> this file: %s" %
      (B + "/apps/lms/lms/public/frontend/index.html"))
