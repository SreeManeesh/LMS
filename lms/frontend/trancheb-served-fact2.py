#!/usr/bin/env python3
# DECISIVE + CLEAN v2 (no walrus-in-comprehension bug this time).
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

# read all nginx confs under the bench config tree
txt = ""
for c in sorted(set(glob.glob(B + "/config/*.conf") + glob.glob(B + "/**/nginx*.conf",
                                                              recursive=True))):
    if "node_modules" in c:
        continue
    try:
        txt += open(c, encoding="utf-8", errors="replace").read() + "\n"
    except Exception:
        pass

print("============ A) nginx: every /lms-ish location + root/alias/try_files ============")
blocks = re.findall(r"location\s+([^{]+?)\s*\{(.*?)\}", txt, re.S)
for loc, body in blocks:
    if "/lms" not in loc and "lms" not in body.lower():
        continue
    print("     location %s" % loc.strip())
    for key in ("root", "alias"):
        hit = re.search(r"\b%s\s+([^;]+);" % key, body)
        if hit:
            print("        %s = %s" % (key, hit.group(1)))
    tf = re.search(r"try_files\s+([^;]+);", body)
    if tf:
        print("        try_files = %s" % tf.group(1))

print()
print("============ B) served index.html candidates + what they request ============")
roots = set()
for loc, body in blocks:
    if "/lms" not in loc and "lms" not in body.lower():
        continue
    for hit in re.findall(r"\broot\s+([^;]+);", body):
        roots.add(hit.strip())
roots |= {B + "/sites/assets", B + "/apps/lms/lms/www", B + "/apps/lms/frontend"}
for r in sorted(roots):
    idx = os.path.join(r, "index.html")
    if not os.path.isfile(idx):
        cands = [os.path.join(r, "public", "index.html"), os.path.join(r, "lms", "index.html")]
        idx = next((c for c in cands if os.path.isfile(c)), "")
    if not idx:
        print("     (no index.html under %s)" % r)
        continue
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"',
                      open(idx, encoding="utf-8", errors="replace").read())
    print("     %s" % idx)
    dev = False
    for s in srcs[:6]:
        print("           requests -> %s" % s)
        if re.search(r"(^|/)src/main\d*\.js|/src/main\.js", s):
            dev = True
    if dev:
        print("           >>> DEV ENTRY (src/main.js): requires a running vite dev server")

print()
print("============ C) is a vite/yarn dev server running? ============")
proc = sh("ps ax | grep -iE 'vite|webpack-dev|yarn .*dev|node .*[ -]serve' | grep -v grep")
if proc.strip():
    for l in proc.strip().splitlines()[:4]:
        print("     " + l)
else:
    print("     (NONE) -> a dev entry would 404 -> blank student view")

print()
print("============ D) prod Tranche-B bundles that EXIST but are NOT being served ============")
bundle_files = []
for root, dirs, files in os.walk(B):
    depth = root[len(B):].count(os.sep)
    if depth > 5:
        dirs[:] = []
        continue
    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
    for f in files:
        if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            p = os.path.join(root, f)
            try:
                data = open(p, "rb").read()
            except Exception:
                continue
            trancheb = all(x.encode() in data for x in
                           ("studentView", "FORBID_TAGS", "sanitizeEditorJs"))
            bundle_files.append((os.path.getsize(p), p, trancheb))
for sz, p, tb in sorted(bundle_files, reverse=True)[:10]:
    print("   %s  %7d B   TrancheB=%s" % ("*" if tb else " ", sz, "YES" if tb else "no"))
if not bundle_files:
    print("     (no index-*.js found on bench outside node_modules)")
