#!/usr/bin/env python3
"""THE LIVE HTTP TRUTH — exactly the bytes the browser GETs right now, fetched
over real HTTP inside the container (curl, Host header). Single self-contained
file, no undefined names. Read-only. Run in-container:
    docker cp <this> lms-frappe-1:/tmp/live-truth.py
    docker exec lms-frappe-1 python3 /tmp/live-truth.py
"""
import re, subprocess, sys

# discovery: find which local HTTP port + Host actually serves the LMS SPA.
PORTS = [8001, 8000, 8080]
HOSTS = ["lms.localhost", "lms.test:8001", "lms.localhost:8001"]


def http(path, host, port, want_body=False):
    url = "http://127.0.0.1:%d%s" % (port, path)
    cmd = ["curl", "-s", "-o", "-", "-w", "\n%{http_code}", "--max-time", "40",
           "-H", "Host: %s" % host, url]
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = r.stdout
    # last line = code
    code = out.rsplit("\n", 1)[-1].strip()
    body = out[: out.rfind("\n")]
    return code, body


# 1) find a 200 surface
found = None
for host in HOSTS:
    for port in PORTS:
        code, _ = http("/lms", host, port)
        if code == "200":
            found = (host, port)
            break
    if found:
        break

print("================ LIVE HTTP TRUTH (browser truth, what it GETs now) ================\n")
if not found:
    print("  NO 200 surface found on ports %s for hosts %s" % (PORTS, HOSTS))
    sys.exit(0)
host, port = found
print("  serving: Host=%s port=%s\n" % (host, port))

code, entry = http("/lms", host, port, want_body=True)
print("[1] GET /lms -> HTTP %s  (%d B html)" % (code, len(entry.encode())))

refs = sorted(set(re.findall(r'/assets/lms/frontend/(?:assets/)?([^"\']+\.(?:js|css))', entry)))
print("    entry asset refs: %d" % len(refs))
for r in refs[:5]:
    print("        -> %s" % r)

# 2) fetch the main bundle
MAIN = [b"studentView", b"FORBID_TAGS", b"FORBID_ATTR", b"No attempts remaining",
        b"studentGradePanel", b"sanitizeEditorJs"]
DEL = [b"onDelete", b"onRemove", b"removeBlock", b"deleteBlock", b"block-delete"]

union = bytearray()
for r in refs:
    if not r.endswith(".js"):
        continue
    code2, body = http("/assets/lms/frontend/assets/" + r, host, port, want_body=True)
    union += body.encode()

print("\n[2] live-bundle marker counts over fetched bytes (%d B total):" % len(union))
tb_ok, dc_ok = True, False
for k in MAIN:
    c = union.count(k)
    if c == 0:
        tb_ok = False
    print("      [TB] %-22s -> %d" % (k.decode(), c))
for k in DEL:
    c = union.count(k)
    if c > 0:
        dc_ok = True
    print("      [DEL] %-22s -> %d" % (k.decode(), c))

print("""
--------------------------------------------------------------------------------
PLAIN-UI READING (Student view + Delete, same served bytes)
  * TrancheB=%s   -> the served bundle the BROWSER loads now carries the
       student grading panel, the component blocks, and the attempts gate.
       If no, the served bundle is STALE (pre-Tranche B) -> student view broken.
  * deleteChrome=%s -> those same served bytes carry the authoring delete
       affordances. If no, the served bundle lacks delete chrome -> the Delete
       button the teacher clicks isn't in what runs.
  * Both fix together by re-syncing the served tree from the committed build.
""" % ("YES" if tb_ok else "no", "YES" if dc_ok else "no"))
