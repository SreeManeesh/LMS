#!/usr/bin/env python3
# Fix-plan facts: (a) is frontend/index.html git-tracked or a served artifact?
# (b) what lives in the frappe public dir (served at /assets/<app>/...) — is the
# WHOLE Tranche B surface (index + all async chunks) copied there?
# (c) the EXACT URL frappe will serve the bundle at, live-verify 200 + content.
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ A) served index.html — tracked or artifact? and where git says it belongs ============")
idx = B + "/apps/lms/frontend/index.html"
tracked = sh("cd %s/apps/lms && git ls-files --error-unmatch frontend/index.html >/dev/null 2>&1 && echo yes || echo no" % B).strip()
print("     frontend/index.html git-tracked? %s" % tracked)
if tracked == "yes":
    print("     it commits with the frontend tree; a wiring edit here is an in-scope frontend change")
else:
    print("     it is an untracked served artifact (same class as a build output)")

print()
print("============ B) the frappe public dir = served at /assets/<app>/... — full Tranche B copy? ============")
pub = B + "/apps/lms/lms/public/frontend"
print("     public frontend dir = %s" % pub)
for root, dirs, files in os.walk(pub):
    dirs[:] = [d for d in dirs if d not in ("node_modules",)]
    for f in files:
        if re.search(r"\.(js|css|html|map)$", f):
            print("        %s  (%d B)" % (os.path.relpath(os.path.join(root, f), pub),
                                          os.path.getsize(os.path.join(root, f))))
print()
print("     count of async JS chunks under public/frontend =", sum(
    1 for root, dirs, files in os.walk(pub) for f in files
    if re.fullmatch(r"[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js", f)))

print()
print("============ C) exact served-URL contract via bench's own web server ============")
for path in ("/assets/lms/frontend/index.html",
             "/assets/lms/frontend/assets/index-l9gCMbVP.js",
             "/lms/assets/frontend/index.html"):
    code = sh("curl -s -o /dev/null -w '%%{http_code}' 'http://127.0.0.1:8001%s'" % path)
    print("     %-48s -> HTTP %s" % (path, code))

print()
print("============ D) does the public copy contain the FULL Tranche B threading? ============")
b = pub + "/assets/index-l9gCMbVP.js"
if os.path.isfile(b):
    data = open(b, "rb").read()
    for pat in ("studentView", "FORBID_TAGS", "sanitizeEditorJs", "sanitizeEditorJs",
                "discussionBlock", "problemBlock", "mountComponent"):
        print("        %-18s -> %d hit(s)" % (pat, data.count(pat.encode())))
    # lazy chunks referenced by it that MUST be co-located in the public copy
    refs = set(re.findall(rb"[A-Za-z0-9_.-]+-[A-Za-z0-9]{8}\.js", data))
    miss = 0
    for r in sorted(refs):
        found = glob.glob(pub + "/**/" + r.decode(), recursive=True)
        if not found:
            print("        MISSING CHUNK in public copy: %s" % r.decode())
            miss += 1
    print("     distinct async chunk refs = %d ; missing in public copy = %d (0 expected)"
          % (len(refs), miss))
