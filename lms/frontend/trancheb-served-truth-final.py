#!/usr/bin/env python3
# DECISIVE + CLEAN: for the /lms route that STUDENTS hit, find (a) the nginx
# location's root/alias, (b) the index.html that resolves there and what it
# requests, (c) whether that requested entry exists, (d) whether a vite dev
# server is running to back the dev entry. Vitest is source-truth; the BROWSER
# is served-truth. The two can diverge — that divergence IS the bug report.
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ A) nginx: the /lms location + its root/alias + try_files ============")
confs = []
for pat in (B + "/config/nginx.conf", B + "/config/nginx/nginx.conf",
            B + "/config/proxy.conf"):
    confs += glob.glob(pat)
txt = ""
for c in confs:
    txt += open(c, encoding="utf-8", errors="replace").read() + "\n"
if not txt.strip():
    # fall back: search the whole bench config tree for an nginx conf
    for c in glob.glob(B + "/**/nginx*.conf", recursive=True):
        if "node_modules" in c:
            continue
        try:
            txt += open(c, encoding="utf-8", errors="replace").read() + "\n"
        except Exception:
            pass
for m in re.finditer(r"location\s+([^{]+?)\s*\{([^}]{0,1500})\}", txt):
    loc = m.group(1).strip()
    body = m.group(2)
    if "/lms" not in loc and "apps/lms" not in body and "lms" not in body.lower():
        continue
    root = re.search(r"\broot\s+([^;]+);", body)
    alias = re.search(r"\balias\s+([^;]+);", body)
    tf = re.search(r"try_files\s+([^;]+);", body)
    print("     location %s" % loc)
    if root:  print("        root  = %s" % root.group(1))
    if alias: print("        alias = %s" % alias.group(1))
    if tf:    print("        try_files = %s" % tf.group(1))
    inde = re.search(r"\bindex\s+([^;]+);", body)
    if inde:  print("        index = %s" % inde.group(1))

print()
print("============ B) served index.html candidates + what each requests ============")
roots = [r for m in re.finditer(r"location\s+([^{]+?)\s*\{([^}]{0,1500})\}", txt)
         if (m := m) and "lms" in (m.group(1) + m.group(2)).lower()
         for r in re.findall(r"\broot\s+([^;]+);", m.group(2))]
roots += [B + "/sites/assets", B + "/apps/lms/lms/www", B + "/apps/lms/frontend"]
seen = set()
for r in roots:
    r = r.strip()
    if not r or r in seen:
        continue
    seen.add(r)
    idx = os.path.join(r, "index.html")
    if not os.path.isfile(idx):
        # try public/ or the app's www
        for sub in (os.path.join(r, "public", "index.html"),
                    os.path.join(r, "lms", "index.html")):
            if os.path.isfile(sub):
                idx = sub
                break
    if not os.path.isfile(idx):
        print("     (no index.html under %s)" % r)
        continue
    txt_i = open(idx, encoding="utf-8", errors="replace").read()
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt_i)
    entry = re.findall(r'src="([^"]+\.js)"', txt_i)
    print("     %s" % idx)
    for s in srcs[:6]:
        print("          requests -> %s" % s)
    dev = any("main" in s and ".js" in s for s in srcs)
    if dev:
        print("          >>> DEV ENTRY (/src/main.js family): needs a running vite dev server")

print()
print("============ C) is a vite/yarn dev server running to back that dev entry? ============")
proc = sh("ps ax | grep -iE 'vite|webpack-dev|yarn .*dev|node .*serve' | grep -v grep")
if proc.strip():
    for l in proc.strip().splitlines()[:5]:
        print("     " + l)
else:
    print("     (NONE) -> /src/main.js dev entry would 404 -> BLANK student view")

print()
print("============ D) does a PROD bundle with Tranche B actually EXIST to serve? ============")
found = []
for root, dirs, files in os.walk(B):
    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "dist")]
    for f in files:
        if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            p = os.path.join(root, f)
            try:
                data = open(p, "rb").read()
            except Exception:
                continue
            marks = all(x.encode() in data for x in
                        ("studentView", "FORBID_TAGS", "sanitizeEditorJs"))
            found.append((os.path.getsize(p), p, marks))
for sz, p, marks in sorted(found, reverse=True)[:8]:
    print("     %s  %s bytes  TrancheB=%s" % ("*" if marks else " ", sz, "YES" if marks else "no"))
if not found:
    print("     (no index-*.js anywhere on the bench outside node_modules)")
