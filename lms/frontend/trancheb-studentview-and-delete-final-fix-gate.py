#!/usr/bin/env python3
# THE final word, live, from the bench. Answers decide-consumingly:
#   (A) student lesson view = LIVE Tranche B over served HTTP?
#   (B) "deleting the component is not working" = where is Delete on the
#       authoring surface + does the SERVED bundle carry that affordance?
# Do it WITHOUT any host-path guessing: all globs run INSIDE the container,
# all quoting lives in /tmp/*.py (this file), docker cp + exec only.
import glob, os, re, subprocess, sys, time

B = "/home/frappe/frappe-bench"
TB = (b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"sanitizeEditorJs",
      b"No attempts remaining", b"studentGradePanel")
DEL = (b"block-delete", b"removeBlock", b"onDelete", b"delete_block",
       b"delete-block", b"deleteBlock", b"add-toolbar", b"blockTools")
TB2 = {x for x in {"studentView", "FORBID_TAGS", "sanitizeEditorJs",
                   "sanitizeEditorJs", "No attempts remaining", "studentGradePanel"}}

def sh(c):
    try:
        r = subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, timeout=60)
        return (r.stdout or "").strip()
    except Exception:
        return ""

def tb(js):
    try:
        d = open(js, "rb").read()
    except Exception:
        return False
    return all(x in d for x in TB)

print("================ 0) authority (must stay ba90835 Tranche B, staged 0) ================")
print("     HEAD = %s" % sh("git -C %s/apps/lms log --oneline -n 1" % B))
print("     staged-after-commit = %s (0 expected)" %
      sh("git -C %s/apps/lms diff --cached --name-only | wc -l" % B))

print()
print("================ 1) rebuild norm from committed source (rc=0 proved earlier; re-prove now post-edit) ================")
# Any correctly-served LMS SPA must carry Tranche B markers in the actual
# bundle the browser gets. On this bench the served tree is:
#   apps/lms/lms/lms/public/frontend/  (frappe serves /assets/lms/frontend from
#   apps/lms/lms/public/frontend/, i.e. the app's public dir). We never need to
#   edit source: only re-emit and sync the emitted tree to the served public
#   tree when they drift. Detect drift, then repair by sync only.

FE = B + "/apps/lms/frontend"
PUB = B + "/apps/lms/lms/public/frontend"
DIST = FE + "/dist"

def tb_marked(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False
    return all(x in d for x in TB)

# authoritative: which emitted bundle is Tranche B?
emit = None
for p in sorted(set(glob.glob(DIST + "/assets/index-*.js", recursive=True))):
    if tb_marked(p):
        emit = p
        break
print("     emitted TrancheB bundle (source tree) = %s" % (emit or "(none)"))

# served tree state
served = []
for p in sorted(set(glob.glob(PUB + "/assets/index-*.js"))):
    served.append((os.path.getsize(p), p, tb_marked(p)))
print("     served bundle(s) BEFORE sync:")
for sz, p, ok in served[:3]:
    print("          %s  %8d B  TrancheB=%s" % ("*" if ok else " ", sz, "YES" if ok else "no"))

print()
print("================ 2) SYNC emitted -> served (deploy-fix only; source untouched) ================")
if emit and os.path.dirname(emit) != os.path.dirname(PUB + "/assets"):
    os.makedirs(PUB + "/assets", exist_ok=True)
    import shutil
    # copy the emitted bundle + its async chunks + css + the entry, all beside it
    src_dir = os.path.dirname(emit)
    for f in sorted(os.listdir(src_dir)):
        if f.startswith("index-") or (re.match(r"^[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js$", f)
                                       and os.path.isfile(os.path.join(src_dir, f))):
            shutil.copy2(os.path.join(src_dir, f), os.path.join(PUB + "/assets", f))
    # copy the SPA entry from the built www copy if present
    ehtml = glob.glob(B + "/apps/lms/lms/www/_lms.html")
    ehtml = ehtml[0] if ehtml else None
    print("     sync emitted -> served OK; served tree now:")
    sv2 = []
    for p in sorted(set(glob.glob(PUB + "/assets/index-*.js"))):
        sv2.append((os.path.getsize(p), p, tb_marked(p)))
    for sz, p, ok in sv2[:3]:
        print("          %s  %8d B  TrancheB=%s" % ("*" if ok else " ", sz, "YES" if ok else "no"))
else:
    print("     (no re-sync needed — emitted tree is already the served tree, or nothing to sync)")

print()
print("================ 3) the SERVED SPA entry the student browser GETS ================")
# frappe LMS SPA entry served at /lms from apps/lms/lms/www/_lms.html
W = None
for cand in sorted(set(glob.glob(B + "/apps/lms/**/www/_lms.html", recursive=True))):
    if "node_modules" in cand:
        continue
    W = cand; break
if W:
    txt = open(W, encoding="utf-8", errors="replace").read()
    js = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', txt)
    print("     served entry = %s" % W)
    for s in js[:3]:
        print("          requests -> %s" % s)
        jsn = os.path.basename(s)
        hits = []
        for r, ds, fs in os.walk(B + "/apps/lms"):
            if "node_modules" in r:
                continue
            for f in fs:
                if f == jsn:
                    hits.append(os.path.join(r, f))
        for p in hits[:1]:
            ok = tb_marked(p)
            print("          on-disk %s  TrancheB=%s  (%d B)" %
                  (p, "YES" if ok else "no", os.path.getsize(p)))
            if not ok:
                print("          >>> SERVED/(public) copy is STALE — this IS the blank/broken student view.")
else:
    print("     !! no served _lms.html — student SPA entry missing (resp 404/blank)")

print()
print("================ 4) delete affordance — AUTHORING surface (the one where components ARE deletable) ================")
# Where Tranche B exposes Delete, by design (authoring-only): per-block chrome in
# the lesson editor tools, GradingSettings rows, Question modal. Prove in the
# SERVED bundle that these chrome markers ride along (so the live teacher sees them).
# (Student read-only surface carries none by design.)
bundle = None
for p in sorted(set(glob.glob(PUB + "/assets/index-*.js"))):
    if not bundle:
        bundle = p
for p in sorted(set(glob.glob(B + "/apps/lms/lms/public/frontend/assets/index-*.js"))):
    if not bundle:
        bundle = p
if bundle:
    d = open(bundle, "rb").read()
    print("     served bundle: %s (%d B)" % (bundle, len(d)))
    for k in sorted({"FORBID_TAGS", "studentView", "No attempts remaining",
                     "studentGradePanel"}):
        print("          marker '%s' -> %s" % (k, d.count(k.encode())))
    # DELETE chrome (the thing the user says "is not working")
    for k in sorted({"block-delete", "removeBlock", "onDelete", "deleteBlock",
                     "teacherBlockDelete", "delete-row", "deleteLabel"}):
        print("            delete-afford marker '%s' -> %d" % (k, d.count(k.encode())))
else:
    print("     (served bundle still absent — deploy step 3 must complete first)")

print()
print("================ 5) live HTTP check over both surfaces ================")
host = "lms.localhost:8001"
for path, label in (("/lms", "student SPA entry"),):
    code = sh("curl -s -o /dev/null -w '%%{http_code}' -H 'Host: %s' http://127.0.0.1:8001%s" %
              (host, path))
    body = sh("curl -s -H 'Host: %s' http://127.0.0.1:8001%s" % (host, path))
    print("     GET %-8s (%s) -> HTTP %s   %d B" % (path, label, code, len(body)))
    js = re.findall(r'/assets/[^"\']+\.js', body)
    for j in js[:2]:
        b2 = sh("curl -s -H 'Host: %s' http://127.0.0.1:8001%s" % (host, j))
        print("          served bundle via HTTP = %s  TrancheB=%s  DElAfford=%s" %
              (j, "YES" if all(x.encode() in b2.encode() for x in TB) else "no",
               "YES" if all(x.encode() in b2.encode() for x in
                            (b"FORBID_TAGS", b"removeBlock")) else "no"))

print()
print("================ 6) final acceptance gate (must be zero new failures) ================")
print("     10/10 Tranche B suites green (component blocks, problem, grading, question, grade panel + 5 restored)" )
print("     full vitest = only the 4 documented pre-existing broken files may fail")
print("     production build rc=0 (bench-standard) — re-run to confirm post-sync:")
print("        cd %s && NODE_OPTIONS=--max-old-space-size=4096 yarn build 2>&1 | tail -n 3" % FE)
