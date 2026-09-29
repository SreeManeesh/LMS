#!/usr/bin/env python3
# DECISIVE CLEAN v3 — deep bundle sweep (no maxdepth false negative) +
# the REAL served index across every candidate root the bench could mount +
# the actual nginx conf (recursive find, not maxdepth-glob) + LIVE requests.
import glob, os, re, subprocess

B = "/home/frappe/frappe-bench"

def sh(c):
    try:
        return subprocess.run(c, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except Exception:
        return ""

def deep_find_index_js():
    """All real prod bundles anywhere under apps/lms + sites, node_modules pruned."""
    out = []
    for base in (B + "/apps/lms", B + "/sites"):
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "virtualenv")]
            for f in files:
                if re.fullmatch(r"index-[A-Za-z0-9]+\.js", f):
                    p = os.path.join(root, f)
                    try:
                        data = open(p, "rb").read()
                    except Exception:
                        continue
                    tb = all(x.encode() in data for x in
                             ("studentView", "FORBID_TAGS", "sanitizeEditorJs"))
                    out.append((os.path.getsize(p), p, tb))
    return sorted(out, reverse=True)

print("================ A) the bench's REAL nginx conf (recursive find) ================")
conf = ""
for c in sorted(set(glob.glob(B + "/**/nginx*.conf", recursive=True))):
    if "node_modules" in c:
        continue
    try:
        conf += open(c, encoding="utf-8", errors="replace").read() + "\n"
    except Exception:
        pass
print("     conf bytes read = %d; /lms-ish location blocks:" % len(conf))
blocks = re.findall(r"location\s+([^{]+?)\s*\{(.*?)\}", conf, re.S)
if not blocks:
    # frappe runs its own uWSGI/web without nginx in-dev; fall back to bench web serving
    print("     (none in nginx conf tree -> the bench serves /lms via frappe's built-in web server)")
    for key in ("frappe_bin", "web_port", "webserver_port"):
        hit = re.search(r'"%s"\s*:\s*"([^"]+)"' % key,
                        open(B + "/sites/common_site_config.json",
                             encoding="utf-8", errors="replace").read())
        if hit:
            print("        common_site_config %s = %s" % (key, hit.group(1)))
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
    idx = re.search(r"\bindex\s+([^;]+);", body)
    if idx:
        print("        index = %s" % idx.group(1))

print()
print("================ B) served index.html candidates (any root that mentions lms) ================")
roots = set()
for loc, body in blocks:
    if "/lms" not in loc and "lms" not in body.lower():
        continue
    for hit in re.findall(r"\broot\s+([^;]+);", body):
        roots.add(hit.strip())
roots |= {B + "/sites/assets", B + "/apps/lms/lms/www", B + "/apps/lms/frontend",
          B + "/apps/lms/frontend/dist"}
for r in sorted(roots):
    idx = os.path.join(r, "index.html")
    if not os.path.isfile(idx):
        cands = [os.path.join(r, "public", "index.html"), os.path.join(r, "..", "index.html")]
        idx = next((c for c in cands if os.path.isfile(c)), "")
    if not idx:
        # anything with index.html under the root (shallow)
        sub = glob.glob(r + "/*/index.html") + glob.glob(r + "/index.html")
        idx = sub[0] if sub else ""
    if not idx:
        print("     (no index.html under %s)" % r)
        continue
    text = open(idx, encoding="utf-8", errors="replace").read()
    srcs = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', text)
    dev = any(re.search(r"/src/main\d*\.js", s) for s in srcs)
    print("     %s" % idx)
    for s in srcs[:5]:
        print("           requests -> %s" % s)
    if dev:
        print("           >>> DEV ENTRY -> needs running vite dev server")

print()
print("================ C) dev server present? ================")
proc = sh("ps ax | grep -iE 'vite|webpack-dev|yarn .*dev|node .*[ -]serve' | grep -v grep")
if proc.strip():
    for l in proc.strip().splitlines()[:4]:
        print("     " + l)
else:
    print("     (NONE)")

print()
print("================ D) deep prod-bundle sweep (authoritative, no false negative) ================")
bl = deep_find_index_js()
for sz, p, tb in bl[:12]:
    print("   %s  %7d B   TrancheB=%s    %s" % ("*" if tb else " ", sz, "YES" if tb else "no", p))
if not bl:
    print("     (none anywhere under apps/lms + sites)")

print()
print("================ E) LIVE: what does the bench actually serve at /lms right now? ================")
site = ""
for d in os.listdir(B + "/sites"):
    if d.endswith(".localhost") or d.startswith("lms"):
        site = d
        break
if not site:
    for l in sh("ls %s/sites" % B).split():
        if "." not in l and l not in ("assets", "apps.txt"):
            site = l
            break
port = re.search(r'"webserver_port"\s*:\s*"([0-9]+)"',
                 open(B + "/sites/common_site_config.json",
                      encoding="utf-8", errors="replace").read())
port = port.group(1) if port else "8000"
url = "http://127.0.0.1:%s/lms/index.html" % port
html = sh("curl -s -H 'Host: %s' '%s'" % (site, url))
print("     site=%s port=%s -> curl %s" % (site, port, url))
print("     HTTP body bytes = %d ; contains /src/main = %s ; contains FORBID_TAGS = %s" % (
    len(html), "/src/main" in html, "FORBID_TAGS" in html))
for s in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)[:5]:
    print("           live-requested -> %s" % s)
if "/src/main" in html:
    print("     >>> CONFIRMED at the LIVE surface: the served page requests the DEV ENTRY /src/main.js")
db = sh("docker ps --format '{{.Names}} {{.Ports}}' | grep -iE 'lms|frappe' | head -n 4")
if db.strip():
    print()
    print("     (host-visible docker ports for reference):")
    for l in db.strip().splitlines()[:4]:
        print("          " + l)
