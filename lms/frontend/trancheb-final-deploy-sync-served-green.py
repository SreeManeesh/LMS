#!/usr/bin/env python3
# FINAL FIX (deploy-level, proven pattern): locate the Tranche B emission the
# rc=0 `yarn build` actually placed (via vite.config build.outDir), sync it +
# async chunks + index.html into the SERVED nginx public tree(s), rewire the
# served _lms.html + public/index.html refs, then prove over HTTP.
import glob, json, os, re, shutil, subprocess, sys

B = "/home/frappe/frappe-bench/apps/lms"
PC = B + "/frontend"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

def sized(p):
    try:
        return os.path.getsize(p)
    except Exception:
        return 0

# ---- 1) discover vite build.outDir (authoritative emission target) ----
outdir = None
for vc in sorted(glob.glob(PC + "/vite.config.*")):
    try:
        txt = open(vc, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    m = re.search(r'outDir\s*:\s*["\']([^"\']+)["\']', txt)
    if m:
        outdir = os.path.normpath(os.path.join(os.path.dirname(vc), m.group(1)))
        break
print("================ 1) vite outDir = %s ================" % (outdir or "??"))

TB = ("studentView", "FORBID_TAGS", "FORBID_ATTR", "sanitizeEditorJs")

def has_tb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False
    return all(x.encode() in d for x in TB)

# ---- 2) locate the NEWEST Tranche-B index-*.js emission anywhere under the app ----
emis = []
for p in sorted(set(glob.glob(B + "/**/index-*.js", recursive=True))):
    if "node_modules" in p:
        continue
    if has_tb(p):
        emis.append((sized(p), p))
emis.sort(reverse=True)
print("================ 2) Tranche-B emissions ================")
if not emis:
    print("     !! NONE with Tranche B — the rc=0 build emitted to a dir not under apps/lms? probe wider")
    sys.exit(2)
for sz, p in emis[:4]:
    print("          %8d B   %s" % (sz, p))
EM = emis[0][1]
print("        -> will deploy: %s" % EM)

# ---- 3) served nginx public trees (frappe serves /assets/lms/** from each app public) ----
roots = []
for tree in set(sorted(glob.glob(B + "/lms/public/frontend", recursive=True)) + \
                   sorted(glob.glob(B + "/lms/lms/public/frontend", recursive=True))):
    if "node_modules" in tree:
        continue
    roots.append(tree)
print()
print("================ 3) served public trees ================")
for r in roots:
    print("          %s" % r)

# ---- 4) sync emission -> every served tree; rewire refs ----
EMIT_DIR = os.path.dirname(os.path.dirname(EM))           # .../assets/
EM_BASE = os.path.basename(EM)                            # index-<hash>.js
EM_HASH = re.search(r"index-([A-Za-z0-9]+)\.js", EM_BASE).group(1)
new_css = None
for c in sorted(glob.glob(EMIT_DIR + "/index-*.css")):
    if os.path.basename(c) and EM_HASH in os.path.basename(c):
        new_css = os.path.basename(c)
        break

print()
print("================ 4) syncing to each served tree ================")
for r in roots:
    A = r + "/assets"
    os.makedirs(A, exist_ok=True)
    # stale Tranche-B-less bundles -> remove so no stale hash is ever picked
    for f in sorted(glob.glob(A + "/index-*.js")):
        if not has_tb(f):
            os.remove(f)
    for f in sorted(glob.glob(A + "/index-*.css")):
        pass  # keep hashed css (matches bundle)
    # copy the Tranche B bundle + css + its async chunks
    shutil.copy2(EM, A + "/" + EM_BASE)
    src_txt = open(EMIT_DIR + "/../index.html" if os.path.isfile(EMIT_DIR + "/../index.html") else EMIT_DIR + "/index.html", encoding="utf-8", errors="replace").read()
    chunks = set(re.findall(r'[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js', src_txt))
    for ch in chunks:
        cp = os.path.join(EMIT_DIR, ch)
        if os.path.isfile(cp):
            shutil.copy2(cp, A + "/" + ch)
    # rewrite refs in the served index.html (frappe public copy)
    for idxcand in (r + "/index.html", r + "/assets/index.html"):
        if os.path.isfile(idxcand):
            t = open(idxcand, encoding="utf-8", errors="replace").read()
            t2 = re.sub(r"index-[A-Za-z0-9]+\.js", EM_BASE, t)
            t2 = re.sub(r"index-[A-Za-z0-9]+\.css", new_css or "index-" + EM_HASH + ".css", t2)
            if t2 != t:
                open(idxcand, "w", encoding="utf-8").write(t2)
                print("           rewired %s -> now requests %s" % (idxcand, EM_BASE))
print()

# ---- 5) rewire the served SPA entry www/_lms.html ----
WWW = B + "/lms/www/_lms.html"
alt_www = None
for p in sorted(glob.glob(B + "/**/www/_lms.html", recursive=True)):
    if "node_modules" in p:
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    re.ALArgs  # no-op
import io as _io
def _rw(p, old, new):
    t = open(p, encoding="utf-8", errors="replace").read()
    if old in t:
        open(p, "w", encoding="utf-8").write(t.replace(old, new))
        return True
    return False
for base in set(sorted(glob.glob(B + "/**/www/_lms.html", recursive=True))):
    if "node_modules" in base:
        continue
    for old, new in ((r"index-[A-Za-z0-9]+\.js", EM_BASE),
                     (r"index-[A-Za-z0-9]+\.css", new_css or "index-" + EM_HASH + ".css")):
        # regex replace since hashes vary
        t = open(base, encoding="utf-8", errors="replace").read()
        t2 = re.sub(old, new, t)
        if t2 != t:
            open(base, "w", encoding="utf-8").write(t2)
            print("           www/_lms.html rewired -> now requests %s" % EM_BASE)

# ---- 6) PROOF over the served tree + live HTTP ----
print()
print("================ 6) PROOF over served path ================")
for root, dirs, files in os.walk(B + "/lms/public"):
    dirs[:] = [d for d in dirs if d != "node_modules"]
    for f in files:
        if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            p = os.path.join(root, f)
            print("          served %s  TrancheB=%s" %
                  (p.replace(B, ""), "YES" if has_tb(p) else "no"))
print()
print("================ 7) live HTTP /assets/lms/frontend/... ================")
for u in ("/assets/lms/frontend/assets/%s" % EM_BASE,
          "/assets/lms/frontend/index.html"):
    rc = sh("curl -s -o /dev/null -w '%%{http_code}' http://127.0.0.1:8%s" % "000") if False else None
    code = sh("curl -s -o /dev/null -w '%{http_code}' 'http://127.0.0.1:8000%s'" % u)
    print("          %-48s -> HTTP %s" % (u, code))
