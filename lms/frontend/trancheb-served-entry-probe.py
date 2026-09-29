#!/usr/bin/env python3
# Decisive root-cause probe: WHY does the student view fail in the REAL browser
# when every vitest suite passes? Vitest tests the SOURCE tree directly. The
# browser tests whatever the SERVED entry loads. If the served entry is the vite
# DEV entry (src/main.js) with no dev server, or a STALE prod bundle, students
# get a blank/broken surface while the suites stay green. Find the truth.
import glob, os, re, subprocess, sys

B = "/home/frappe/frappe-bench"
APPS = B + "/apps/lms"
print("================ nginx: which root does the /lms location actually map to? ================")
conf = subprocess.run(["find", B, "-maxdepth", "2", "-name", "nginx.conf"],
                      stdout=subprocess.PIPE, text=True).stdout.split()
conf = [c for c in conf if "bench" in c]
nctx = ""
for c in conf:
    try:
        nctx += open(c, encoding="utf-8", errors="replace").read() + "\n"
    except Exception as e:
        print("   (skip %s: %s)" % (c, e))
if nctx:
    for m in re.finditer(r"location\s+(\S+)\s*\{([^}]{0,1200})\}", nctx):
        loc, body = m.group(1), m.group(2)
        if "lms" in loc.lower() or "root " in body:
            root = re.search(r"root\s+([^;]+);", body)
            print("     location %s root=%s" % (loc, root.group(1) if root else "(none)"))
else:
    print("     (no bench nginx.conf readable in-container; falling back to served-avail sweep)")

print()
print("================ 1) EVERY index.html the site can serve (anywhere under bench www/assets/public) ================")
hits = []
for pat in ["sites/assets/**/index.html", "apps/*/*/www/**/index.html",
            "apps/lms/frontend/index.html", "sites/*/public/**/index.html"]:
    hits += glob.glob(B + "/" + pat, recursive=True)
hits = sorted(set(hits))
for h in hits:
    print("        " + h)

print()
print("================ 2) what each served index.html actually REQUESTS ================")
for h in hits:
    try:
        txt = open(h, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    print("   -- %s --" % h)
    for r in refs[:6]:
        print("          " + r)
    if not refs:
        print("          (no js/css refs)")

print()
print("================ 3) THE decisive question: does the served-main point at DEV (src/main.js, needs a DEV SERVER) or at a PRODUCTION BUNDLE? ================")
dev_refs = 0
for h in hits:
    txt = open(h, encoding="utf-8", errors="replace").read() if os.path.isfile(h) else ""
    if "/src/main" in txt or "src/main.js" in txt:
        dev_refs += 1
        print("   ** %s references the DEV entry src/main.js  << student browser would load THIS**" % h)

print("   dev-entry references among served index.html = %d" % dev_refs)

# PROD bundle census across whole bench (exclude node_modules) — the bundles that DO contain Tranche B
print()
print("================ 4) PROD bundles that contain the Tranche B render+studentView threading ================")
bundle = None
for root, dirs, files in os.walk(B):
    dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "dist", "build")]
    for f in files:
        if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            p = os.path.join(root, f)
            try:
                data = open(p, "rb").read()
            except Exception:
                continue
            marks = {
                "studentView": b"studentView" in data,
                "FORBID_TAGS": b"FORBID_TAGS" in data,
                "sanitizeEditorJs": b"sanitizeEditorJs" in data,
            }
            if all(marks.values()):
                bundle = p
                print("   ** TRANCH B BUNDLE PRESENT: %s (%d bytes)" % (p, len(data)))
                sys.stdout.flush()
                break
    if bundle:
        break

print()
print("================ 5) is anything actually SERVING that bundle right now? ================")
ps = subprocess.run(["sh", "-c", "ps ax | grep -iE 'vite|webpack-dev|yarn (dev|build)|node .*serve' | grep -v grep"],
                    stdout=subprocess.PIPE, text=True).stdout
print("   running dev/serve processes:")
print(ps.strip() and "\n".join("         " + l for l in ps.strip().splitlines()[:5]) or "         (NONE — no vite/yarn-dev server running)")

if bundle:
    print()
    print("================ 6) verdict ================")
    print("   served-dev-entry=%d  trancheB-bundle-present=%s  dev-server-running=%s" % (
        dev_refs, os.path.basename(bundle) if bundle else "MISSING", bool(ps.strip())))
    if dev_refs and not ps.strip():
        print("   >>> ROOT CAUSE CONFIRMED: the site serves the VITE DEV ENTRY (src/main.js) but NO")
        print("       dev server is running in the container. Student browser 404s the app entry ->")
        print("       blank/broken student view. Suites pass because they import source, not the entry.")
        print("   >>> FIX: serve the PRODUCTION bundle instead. Point the served index.html (or the nginx")
        print("       alias/root for the /lms static mount) at the built bundle, or run the dev server")
        print("       (yarn dev) behind the same mount that nginx expects.")
    elif bundle and not dev_refs:
        print("   >>> served entry is a PROD bundle, and a Tranche-B-capable bundle exists on disk.")
        print("       Confirm the served index actually references THIS file (timestamps/name), else")
        print("       it may be a stale neighbor; hard-rename + nginx reload fixes it.")
else:
    print("   >>> No Tranche-B-capable production bundle exists anywhere on the bench (swept clean or never placed).")
