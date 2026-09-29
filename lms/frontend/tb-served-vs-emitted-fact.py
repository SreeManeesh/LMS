#!/usr/bin/env python3
# The ONE confusion-free fact-set: served index requests X; does bundle X ==
# Tranche B; if not, which OTHER bundle (that we control) IS Tranche B, so the
# fix = point served index.html at THAT file (or rebuild into its dir).
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"
FE = B + "/apps/lms/frontend"
PUB = B + "/apps/lms/lms/public/frontend"

def fileb(p):
    try:
        d = open(p, "rb").read()
    except Exception:
        return b""
    return d

MARK = (b"studentView", b"FORBID_TAGS", b"sanitizeEditorJs")

def tb(p):
    d = fileb(p)
    return all(k in d for k in MARK)

ent = PUB + "/index.html"
served = re.findall(r'src="([^"]+\.js)"', fileb(ent).decode("utf-8", "replace")) if os.path.isfile(ent) else []
print("=== served public/index.html requests: %s ===" % (served or "(none)"))

print()
print("=== ALL index-*.js bundles that ARE Tranche B (source of truth: the actual emitted bundles we own) ===")
cands = []
for p in set(glob.glob(B + "/apps/lms/**/index-*.js", recursive=True)):
    if "node_modules" in p or "/test/" in p:
        continue
    cands.append((os.path.getsize(p), p, tb(p)))
for sz, p, isb in sorted(cands, reverse=True)[:10]:
    served_txt = "  <<< SERVED" if served and any(s.endswith(os.path.basename(p)) for s in served) else ""
    print("     %7d B  TrancheB=%s  %s%s" % (sz, "YES" if isb else "no", p, served_txt))

print()
print("=== decisive: is the SERVED bundle Tranche B? ===")
m = None
for s in served:
    base = s.split("/")[-1]
    for p in glob.glob(PUB + "/**/" + base, recursive=True):
        m = p
        if tb(p):
            print("     SERVED  %s  ->  TrancheB=YES  GOOD (student view WILL work)" % p)
        else:
            print("     SERVED  %s  ->  TrancheB=NO   >>> ROOT CAUSE: served bundle predates Tranche B" % p)
if m is None:
    print("     served bundle not found under public/ -> the served index requests a file that does not exist")
