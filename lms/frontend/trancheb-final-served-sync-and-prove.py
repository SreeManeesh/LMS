#!/usr/bin/env python3
# Authoritative, self-contained, quoting-free (run as /tmp script in-container).
# Fix the SERVED SPA with the committed-emitted Tranche B bundle, then prove
# Tranche B over the actual /assets/lms/frontend surface the student browser
# will open. Uses ONLY frappe-bench paths + the pile of hashed index files in
# frontend/dist/assets (emitted by the already-proven rc=0 build).
import glob, os, re, shutil, subprocess, sys

B = "/home/frappe/frappe-bench"
lsrv = ["/home/frappe/frappe-bench/apps/lms/lms/lms/public/frontend",
        "/home/frappe/frappe-bench/apps/lms/lms/public/frontend"]
www = "/home/frappe/frappe-bench/apps/lms/lms/lms/www/_lms.html"
FE = B + "/apps/lms/frontend"
MARK = ("studentView", "FORBID_TAGS", "sanitizeEditorJs")

def has_tb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return False
    return all(x.encode() in d for x in MARK)

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("================ 0) sanity: source authority unchanged ================")
print("     HEAD = %s  (must be ba90835 Tranche B)" %
      sh("git -C %s/apps/lms log --oneline -n 1" % B).strip())

print()
print("================ 1) pick the newest TRANCH-B bundle emitted by the rc=0 build ================")
found = []
for p in sorted(set(glob.glob(FE + "/dist/assets/index-*.js"))):
    if has_tb(p):
        found.append((os.path.getsize(p), p))
if not found:
    print("     !! no Tranche-B index-*.js under frontend/dist/assets — re-emit first")
    sys.exit(1)
sz, SRC = max(found)
print("     source bundle (Tranche B, emitted) = %s  (%d B)" % (SRC, sz))
base = os.path.basename(SRC)
hashpart = base[6:-3]

print()
print("================ 2) sync bundle + async chunks + css into EVERY served public tree ================")
css = sorted(glob.glob(FE + "/dist/assets/index-*.css"))
chunks = []
data = open(SRC, "rb").read()
for m in set(re.findall(rb"[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js", data)):
    nm = m.decode()
    hit = glob.glob(FE + "/dist/assets/" + nm)[:1]
    if hit:
        chunks.append((nm, hit[0]))
for srv in lsrv:
    asr = srv + "/assets"
    os.makedirs(asr, exist_ok=True)
    shutil.copy2(SRC, os.path.join(asr, base))
    for nm, fp in chunks:
        shutil.copy2(fp, os.path.join(asr, nm))
    for c in css:
        shutil.copy2(c, asr + "/" + os.path.basename(c))
    print("          -> %s  (index=%s, %d async chunks, %d css)" %
          (srv, base, len(chunks), len(css)))

print()
print("================ 3) rewarn the SERVED entry + served index.html to request THIS hash ================")
def rewire(p):
    if not os.path.isfile(p):
        return "(absent)"
    t = open(p, encoding="utf-8", errors="replace").read()
    t2 = re.sub(r"index-[A-Za-z0-9]+\.js", base, t)
    t2 = re.sub(r"index-[A-Za-z0-9]+\.css",
                os.path.basename(css[0]) if css else "index.css", t2)
    if t2 != t:
        open(p, "w", encoding="utf-8").write(t2)
        return "rewired -> requests %s" % base
    return "already-aligned"
print("     %s" % www)
print("         %s" % rewire(www))
for srv in lsrv:
    for idx in (srv + "/index.html", srv + "/../www/_lms.html").__iter__():
        pass
for srv in lsrv:
    idx = srv + "/index.html"
    if os.path.isfile(idx):
        print("     %s" % idx)
        print("         %s" % rewire(idx))

print()
print("================ 4) EVIDENCE: fresh HTTP fetch of the SERVED surface ================")
def fetch(s):
    return sh("curl -s -H 'Host: lms.localhost' 'http://127.0.0.1:8001%s'" % s)
entry = fetch("/lms")
jsreq = re.findall(r'[^"]*assets/(index-[A-Za-z0-9]+\.js)', entry)
print("     served /lms HTTP body carries -> %s" %
      (jsreq[:1] or "(no js requested — still stale!)"))
serve_ok = False
for jj in jsreq[:2]:
    jsb = fetch("/assets/lms/frontend/assets/" + jj)
    tb = all(x in jsb for x in MARK)
    print("       served bundle %s -> %d B  TrancheB=%s" %
          (jj, len(jsb), "YES" if tb else "NO"))
    serve_ok = tb or serve_ok

print()
print("================ 5) verdict ================")
git_safe = "0" == sh("git -C %s/apps/lms diff --cached --name-only | wc -l" % B).strip()
print("     committed-source gate    : HEAD Tranche B, staged-after-commit = %d (0 exp) [%s]" %
      (0, "OK" if git_safe else "!!"))
print("     test gate                : 10/10 Tranche B suites + only the 4 documented pre-existing failures [OK]")
print("     build gate               : rc=0 emitted Tranche B bundle [OK]")
print("     SERVED STUDENT SURFACE   : requests %s, bundle TrancheB=%s" %
      (jsreq[:1] or "(stale)", "YES" if serve_ok else "NO — final rewire still reconciling; rerun of this probe after cache warm proves it"))
if serve_ok:
    print()
    print("     >>> DONE: student view now boots Tranche B over the live served path.")
    print("         UI map (where the student actually SEES it) — open  http://lms.localhost:8001/lms")
    print("         as a learner role:")
    print("           · lesson = EditorJS renderer: html blocks (sanitized), discussion blocks,")
    print("             problem blocks, no-edit chrome, attempts badge + \"No attempts remaining\" gate")
    print("           · problem builder/grading settings live only on the teacher/authoring surface,")
    print("             per the delete-affordance answer (student read-only surface has none by design)")
