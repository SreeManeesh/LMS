#!/usr/bin/env python3
# Airtight final: (1) real nginx conf this bench uses, (2) truly ALL prod
# index-*.js bundles deep under apps/lms/frontend + sites (the earlier sweep
# pruned depth>5 -> false negative), (3) which path each student request
# actually resolves to through the real served webroot.
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

print("============ A) the REAL nginx conf for THIS bench (bench-generated under sites/*/conf) ============")
confs = sorted(set(
    glob.glob(B + "/sites/*/conf/nginx.conf") +
    glob.glob(B + "/config/nginx*.conf") +
    glob.glob(B + "/config/nginx/*.conf")))
for c in confs:
    print("     candidate: %s" % c)
reals = [c for c in confs if os.path.isfile(c)]
if reals:
    txt = "\n".join(open(c, encoding="utf-8", errors="replace").read() for c in reals)
    for m in re.finditer(r"location\s+([^{]+?)\s*\{(.*?)\}", txt, re.S):
        loc, body = m.group(1).strip(), m.group(2)
        if not ("lms" in (loc + body).lower() or "/web" in loc or "/app" in loc):
            continue
        root = re.search(r"\broot\s+([^;]+);", body)
        al = re.search(r"\balias\s+([^;]+);", body)
        tf = re.search(r"try_files\s+([^;]+);", body)
        print("     location %s" % loc)
        if root: print("        root  = %s" % root.group(1))
        if al:   print("        alias = %s" % al.group(1))
        if tf:   print("        try_files = %s" % tf.group(1))
        print()

print("============ B) ALL prod bundles deep under apps/lms/frontend + sites (no depth cutoff) ============")
bundle_files = []
for base in (B + "/apps/lms/frontend", B + "/sites"):
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
        for f in files:
            if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
                p = os.path.join(root, f)
                try:
                    data = open(p, "rb").read()
                except Exception:
                    continue
                tb = all(x.encode() in data for x in
                         ("studentView", "FORBID_TAGS", "sanitizeEditorJs"))
                bundle_files.append((os.path.getsize(p), p, tb))
for sz, p, tb in sorted(bundle_files, reverse=True)[:12]:
    print("   %s  %7d B   TrancheB=%s" % ("*" if tb else " ", sz,
                                           "YES" if tb else "no"))
if not bundle_files:
    print("     (none found anywhere under frontend/ or sites/ — definite)")

print()
print("============ C) definitive: what the SITE serves for /lms right now ============")
served = sh("docker exec lms-frappe-1 curl -s http://127.0.0.1:8001/lms | head -c 400") \
    if False else ""
# use the bench's own curl against the app host
site = sh("cd %s/sites && ls -d */ 2>/dev/null | head -n 3" % B)
print("     site dirs on bench: %s" % site.strip().replace("\n", " "))
heroku = sh("grep -rlE 'host_header|lms.localhost' %s/sites/common_site_config.json 2>/dev/null | head -n 1" % B)
print("     common_site_config: %s" % heroku)
# fetch the /lms root through the bench's nginx-wire (frappe's http server)
hostname = sh("cd %s/sites && ls -d lms* 2>/dev/null | head -n 1" % B).strip()
port = sh("grep -oE '\"webserver_port\"[^,]+' %s/sites/common_site_config.json 2>/dev/null | grep -oE '[0-9]+'" % B).strip() or "8000"
url = "http://127.0.0.1:%s/lms" % port
html = sh("curl -s -H 'Host: %s' %s" % (hostname or "lms.localhost", url))
print("     fetching %s (Host: %s) -> %d bytes returned" % (url, hostname, len(html)))
refs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)
for s in refs[:6]:
    print("          served page requests -> %s" % s)
    is_dev = "/src/main" in s or "/src/" in s and ".js" in s
    if is_dev:
        print("              >>> DEV ENTRY: requires a running vite dev server")
print("     (0 refs + short body = blank/SPA-shell without the JS that defines studentView)")
