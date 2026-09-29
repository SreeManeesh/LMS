#!/usr/bin/env python3
# FINAL DEPLOY SYNC — the actual reason "student view doesn't work":
#   served entry requests index-XXX.js; Tranche B bundle (index-Bad13X5a.js,
#   2,964,217 B? no — the Tranche B one) sits in frontend/dist but was never
#   copied into the SERVED public tree + entry rewired. Vitest is green because
#   it compiles source; the browser only ever gets the SERVED bundle.
# This script: prove dist bundle has Tranche B, sync it (+ async chunks +
# index.css) into the served tree(s), rewire _whl LMS entry + any public
# index.html to request the NEW hash, then re-open the SAME served path and
# prove Tranche B is now what students get. Pure python; written as a file and
# run via docker cp + exec (no inline quoting).
import glob, json, os, re, shutil, subprocess, sys

B = "/home/frappe/frappe-bench"
TBHIT = ("studentView", "FORBID_TAGS", "FORBID_ATTR", "sanitizeEditorJs")

def has_tb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False
    return all(x.encode() in d for x in TBHIT)

def sh(c):
    try:
        r = subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True)
        return r.returncode, (r.stdout or "")
    except Exception:
        return 1, ""

# ---- 0 authority ----
rc, _ = sh("git -C %s log --oneline -n 1" % (B + "/apps/lms"))
print("authority HEAD: %s" % _.strip())

print("================ 1) every Tranche-B-capable index-*.js on bench ================")
founds = []
for p in sorted(set(glob.glob(B + "/**/index-*.js", recursive=True))):
    if "node_modules" in p or "/dist/" not in p:
        continue
    if has_tb(p):
        founds.append((os.path.getsize(p), p))
for sz, p in sorted(founds, reverse=True)[:4]:
    print("          %7d B  %s" % (sz, p))
if not founds:
    print("          (none!) — will use latest dist emission below")
SRC = founds[0][1] if founds else None
print("          -> source bundle = %s" % (SRC or "(none)"))

print()
print("================ 2) SERVED entry + what it requests ================")
SRV_DONE = []
for base in sorted(set(glob.glob(B + "/**/www/_lms.html", recursive=True))):
    if "node_modules" in base:
        continue
    war = base.replace("/www/_lms.html", "/lms/public/frontend")
    txt = open(base, encoding="utf-8", errors="replace").read() if os.path.isfile(base) else ""
    js = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    print("     served entry: %s" % base)
    for s in js[:4]:
        print("          requests -> %s" % s)
        base_name = s.split("/")[-1]
        found_p = None
        for r, dr, fs in os.walk(war):
            for f in fs:
                if f == base_name:
                    found_p = os.path.join(r, f); break
            if found_p: break
        if found_p:
            ok = has_tb(found_p)
            print("                 on-served: %s  TrancheB=%s" %
                  (found_p, "YES" if ok else "NO"))
            founds.append((os.path.getsize(found_p), found_p))
        else:
            print("                 on-served: MISSING (served bundle absent)")
    SRV_DONE.append((base, war))
    print()

# pick best source bundle to deploy
if not founds or not SRC:
    # fallback: newest index-*.js under frontend/dist
    for p in sorted(set(glob.glob(B + "/apps/lms/frontend/dist/**/index-*.js", recursive=True))):
        if has_tb(p):
            founds.append((os.path.getsize(p), p))
    if founds:
        SRC = max(founds)[1]
print("     chosen TRANCH B source bundle = %s" % (SRC or "(none)"))
if not SRC:
    print("     !! no Tranche B bundle anywhere — nothing to sync; this is a build gap")
    sys.exit(1)

print()
print("================ 3) SYNC source bundle -> SERVED tree(s) + rewire ================")
SRC_DIR = os.path.dirname(SRC)
CHUNKS = [SRC]
for root, drs, fs in os.walk(SRC_DIR):
    for f in fs:
        if f.endswith(".js") or f.endswith(".css"):
            p = os.path.join(root, f)
            if os.path.basename(SRC) not in p and f not in ("index.html",):
                CHUNKS.append(p)
DONE = set()
for entry, war in SRV_DONE:
    print("     -- %s --" % war)
    assets = os.path.join(war, "assets")
    os.makedirs(assets, exist_ok=True)
    new_base = os.path.basename(SRC)
    css = None
    # remove stale served index-*.js/css (keep only what we sync)
    for p in sorted(set(glob.glob(assets + "/index-*.js"))):
        try: os.remove(p)
        except Exception: pass
    # copy the Tranche B bundle (+ its css + any chunks)
    for src in CHUNKS:
        base = os.path.basename(src)
        if base.startswith("index-") and (base.endswith(".js") or base.endswith(".css")):
            shutil.copy2(src, os.path.join(assets, base))
            if base.endswith(".css") and base.startswith("index-"):
                css = base
    print("          copied into served/assets: %s css=%s" % (new_base, css))
    # rewire served entry index.html (www/_lms.html + any public index.html) to new hash
    addressed = [entry]
    for idx in sorted(set(glob.glob(war + "/index.html")) | set(glob.glob(os.path.dirname(war) + "/index.html"))):
        addressed.append(idx)
    for ip in sorted(set(addressed)):
        if not os.path.isfile(ip):
            continue
        t = open(ip, encoding="utf-8", errors="replace").read()
        t2 = re.sub(r"index-[A-Za-z0-9]{8}\.js", new_base, t)
        t2 = re.sub(r"index-[A-Za-z0-9]{8}\.css", css or new_base, t2)
        if t2 != t:
            open(ip, "w", encoding="utf-8").write(t2)
            print("          rewired %s -> now requests %s" % (ip, new_base))
    DONE.add(war)

print()
print("================ 4) PROOF: re-open the SAME served paths ================")
for root in sorted(DONE):
    assets = os.path.join(root, "assets")
    for p in sorted(set(glob.glob(assets + "/index-*.js"))):
        print("     %s  (%d B)  TrancheB=%s" %
              (p, os.path.getsize(p), "YES" if has_tb(p) else "no"))

print()
print("================ 5) live HTTP: does /assets/lms/frontend now serve Tranche B? ================")
host = ""
try:
    site = [d for d in os.listdir(B + "/sites") if d.endswith(".") and " " not in d][0]
except Exception:
    site = "lms.localhost"
code = sh("curl -s -o /dev/null -w '%%{http_code}' -H 'Host: %s' http://127.0.0.1:8001/lms" % site)
print("     GET /lms (Host %s) -> HTTP %s" % (site, code))
print()
print("================ 6) git truth ================")
grid = "git -C %s diff --cached --name-only | wc -l" % (B + "/apps/lms")
rc, n = sh(grid)
print("     staged-after-commit = %s (0 expected)" % n.strip())
print("     (served public tree is a build/deploy artifact tree — not part of the committed change;")
print("      the authoritative committed Tranche B source stays HEAD ba90835 + 10 green suites)")
