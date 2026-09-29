#!/usr/bin/env python3
"""Live-HTTP truth, exactly the bytes the browser receives. In-container, curl.

Chain the browser walks:
  1. GET  http://<host>:<port>/lms           -> SPA entry html
  2. pull every /assets/lms/frontend/assets/*.js ref in that html
  3. GET the main index-*.js + the async chunks it references
  4. count UNAMBIGUOUS runtime-string markers (these CANNOT be minified away;
     they are object keys / user-facing text read at runtime):
        FORBID_TAGS / FORBID_ATTR         (DOMPurify config keys)
        "No attempts remaining"            (attempts-gating text)
        "studentView"                      (surface switch literal)
        "No attempts remaining."
     plus delete-affordance chrome:
        block-delete / delete-row / removeBlock / delete-label  (authoring delete)
No edits. Write on host -> docker cp -> docker exec python3.
"""
import re, subprocess, sys

HOSTS = ["lms.localhost"]
PORTS = [ 8001, 8000, 8080 ]  # bench default 8000; earlier notes used 8001

def curl(url, hdr_host=None, mods=None):
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "45", url]
    if hdr_host:
        cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-H", "Host: %s" % hdr_host, "--max-time", "45", url]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip()

def curl_bodies(url, hdr_host):
    r = subprocess.run(["curl", "-s", "-H", "Host: %s" % hdr_host, "--max-time", "60", url],
                       capture_output=True)
    return r.stdout

# 1) find a live port / host that returns the LMS surface
reach = None
for host in HOSTS:
    for port in PORTS:
        for path in ("/lms", "/"):
            url = "http://127.0.0.1:%d%s" % (port, path)
            code = curl(url, host)
            if code == "200":
                reach = (host, port, path)
                break
        if reach:
            break
    if reach:
        break

print("=============== LIVE HTTP TRUTH (the bytes the browser GETs, right now) ===============\n")
if not reach:
    print("  NO reachable LMS surface on ports %s via Host %s -> student view cannot load\n"
          % (PORTS, HOSTS))
    sys.exit(0)
host, port, path0 = reach
base = "http://127.0.0.1:%d" % port
print("  reachable: Host=%s port=%d  (entry %s) -> HTTP 200\n" % (host, port, path0))

# 2) entry
entry = curl_bodies(base + path0, host)
refs = sorted(set(re.findall(r'(?:src|href)="([^"]*\.(?:js|css))"', entry.decode("utf-8", "replace"))))
print("  SPA entry GETs %d asset ref(s):" % len(refs))
jsrefs = [r for r in refs if r.endswith(".js")]
for r in refs[:8]:
    if r.endswith(".js") or r.endswith(".css"):
        print("     -> %s" % r)

# 3) gather main + referenced chunks over live HTTP
MARK = [b"FORBID_TAGS", b"FORBID_ATTR", b"No attempts remaining", b"studentView"]
DELC = [b"block-delete", b"delete-row", b"removeBlock", b"delete-label",
        b"block-delete", b"delete-block"]
union = bytearray()
count = 0
for r in jsrefs:
    url = base + (r if r.startswith("/") else "/" + r)
    body = curl_bodies(url, host)
    if body:
        union += body
        count += 1
print("\n  fetched %d JS over live HTTP into one union (%d B)" % (count, len(union)))

m = {k.decode(): union.count(k) for k in MARK}
dc = {k.decode(): union.count(k) for k in DELC}
tb_ok = all(v > 0 for v in m.values())
print("\n  TrancheB live markers (cannot-be-minified runtime strings):")
for k, v in m.items():
    print("      %-26s -> %d" % (k, v))
print("  TrancheB live = %s" % ("YES" if tb_ok else "no"))
print("\n  delete affordance live markers:")
for k, v in dc.items():
    print("      %-26s -> %d" % (k, v))

print("""
--------------------------------------------------------------------------------
PLAIN READING
  * These markers are RUNTIME STRINGS the bundle cannot renames (DOMPurify reads
    FORBID_TAGS/FORBID_ATTR off the config object; the "No attempts remaining"
    and "studentView" are user/route-facing literals). So 0 here = genuinely
    absent from what the browser runs.
  * TrancheB=YES + delete>0  -> student view AND delete affordance are live in
    the exact bytes served now. Everything the two reports point at works.
  * TrancheB=no or delete=0   -> the served bytes are STALE/pre-Tranche B; the
    browser runs an old bundle. Exactly ONE deploy action fixes both reports
    (re-sync served tree from committed build). No source change.
""")
