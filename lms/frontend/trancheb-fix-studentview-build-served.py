#!/usr/bin/env python3
# Root-cause fix = REBUILD the served public bundle from committed Tranche B source.
# Facts first, then the build, then verify the SERVED pair is Tranche B.
import glob, json, os, re, subprocess, time

B = "/home/frappe/frappe-bench"
FE = B + "/apps/lms/frontend"
PUB = B + "/apps/lms/lms/lms/public/frontend"   # the frappe-served /assets/lms/frontend

TB = (b"studentView", b"FORBID_TAGS", b"sanitizeEditorJs")

def sh(c, t=3600):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True,
                              timeout=t).stdout
    except Exception as e:
        return "(%s)" % e

print("== 0) where does the app's OWN build script emit? (frappe's standard: yarn build -> dist, then bench copies dist into app public) ==")
pkg = json.load(open(FE + "/package.json"))
for k, v in pkg.get("scripts", {}).items():
    if "build" in k.lower():
        print("     %-16s -> %s" % (k, v))
for root, dirs, files in os.walk(FE):
    dirs[:] = [d for d in dirs if d != "node_modules"]
    if os.path.basename(root) == "dist":
        for f in files[:5]:
            print("          dist/ contains: %s" % f)
        break

print()
print("== 1) THE FIX: rebuild from committed Tranche B source (in-place, bench-standard) ==")
if os.path.isfile(FE + "/package.json") and os.path.isdir(FE + "/node_modules"):
    t0 = time.time()
    out = sh("cd %s && yarn build 2>&1" % FE, t=900)
    dur = int(time.time() - t0)
    rc_line = [l for l in out.splitlines() if "built in" in l or "error" in l.lower()]
    print("     build finished in %ds -> %s" % (dur, out.strip().splitlines()[-1][:110] if out.strip() else "(no output)"))
    for l in rc_line[:6]:
        print("          %s" % l[:110])
else:
    print("     (frontend/node_modules missing -> cannot build here; will note as blocked)")

print()
print("== 2) what did the build emit, and does it (or anything now in the SERVED public dir) contain Tranche B? ==")
emitted = sorted(glob.glob(FE + "/dist/**/index-*.js") + glob.glob(FE + "/dist/assets/index-*.js"))
public = sorted(glob.glob(PUB + "/assets/index-*.js"))
for p in emitted[-3:] + public[-3:]:
    if not os.path.isfile(p):
        continue
    ok = all(x in open(p, "rb").read() for x in TB)
    print("     %8d B  TrancheB=%s   %s" % (os.path.getsize(p), "YES" if ok else "no ", p))

print()
print("== 3) DECISIVE: the SERVED index.html -> which bundle does it now request, does THAT bundle = Tranche B? ==")
idx = PUB + "/index.html"
if os.path.isfile(idx):
    txt = open(idx, encoding="utf-8", errors="replace").read()
    js = re.findall(r'src="([^"]+\.js)"', txt)
    for s in js[:4]:
        f = PUB + s.split("/assets")[-1] if "/assets" in s else None
        ok = bool(f and os.path.isfile(f) and all(x in open(f, "rb").read() for x in TB))
        print("     served index requests -> %s   TrancheB=%s" % (s, "YES" if ok else "NO"))
else:
    print("     (no served public index.html)")

print()
print("== 4) does ANY Vite Bundled Tranche B bundle now exist anywhere on bench (post-build sweep)? ==")
hits = []
for root, dirs, files in os.walk(B + "/apps/lms"):
    dirs[:] = [d for d in dirs if d != "node_modules"]
    for f in files:
        if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
            p = os.path.join(root, f)
            ok = all(x in open(p, "rb").read() for x in TB)
            if ok:
                hits.append(p)
for p in hits[:10]:
    print("     ** %s" % p)
if not hits:
    print("     (none -> build didn't emit a Tranche B bundle; will need to copy dist/assets/index-*.js into the served public dir)")
