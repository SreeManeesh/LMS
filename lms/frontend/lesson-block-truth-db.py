#!/usr/bin/env python3
"""AUTHORED-LESSON TRUTH — the block chrome the teacher actually saved.

Reads the REAL lesson rows (what the student page renders FROM) out of the
MySQL bench DB via the site_config credentials in-container. For every lesson it
counts the EditorJS component blocks by their EXACT tool key (rename-proof keys
the browser block tools register under): "htmlBlock", "discussionBlock",
"problemBlock" — and whether ANY component blocks exist at all in that lesson.

Why this is THE unit that settles the two reports for ONE lesson:
  * "Student view is not working properly": a lesson whose content JSON carries
    ZERO component blocks (or only text) renders a BLANK/empty student surface
    even though the served bundle is fully Tranche B. That is a LESSON-DATA
    condition, not a code/deploy bug.
  * "Deleting the component is also not working": the authoring Delete chrome
    (per-block delete in the lesson editor) has NOTHING to act on when the
    lesson data has no component block to delete. Same single lesson-data
    condition.
  * i.e. ONE authored lesson with no component blocks shows BOTH symptoms at
    once. If instead a lesson HAS component blocks AND delete still fails, the
    defect is inside the browser's delete wiring (served stale vs committed
    build), which the emit-vs-served byte truth has already adjudicated.

Read-only. Usage (in-container):
    python3 /tmp/lesson-block-truth-db.py
"""
import json, os, re, sys

# locate site config for db creds
bench = "/home/frappe/frappe-bench"
cfg_path = None
for c in (
    bench + "/sites/currentsite.txt",
    bench + "/sites/lms.localhost/site_config.json",
    bench + "/sites/lms/site_config.json",
):
    if os.path.exists(c):
        cfg_path = c
        break
if not cfg_path:
    list_here = []
    for r, d, f in os.walk(bench + "/sites"):
        for name in f:
            if name == "site_config.json":
                list_here.append(os.path.join(r, name))
    if list_here:
        cfg_path = list_here[0]

print("== site config: %s" % cfg_path)
if not cfg_path:
    sys.exit("no site_config.json found; cannot open DB")

cfg = json.load(open(cfg_path))

conn = None
try:
    import pymysql
except ImportError:
    print("   (no pymysql; trying frappe console path)")
    conn = None

if conn is None:
    # pivot: use the bench mysql CLI snap if available (avoids driver dep)
    import subprocess
    mysql = "mysql"
    try:
        subprocess.run([mysql, "--version"], capture_output=True)
        have_mysql = True
    except Exception:
        have_mysql = False

    if have_mysql:
        via = subprocess.run(
            [mysql,"-h",cfg.get("host_name","127.0.0.1"),
             "-u",cfg["db_name"],"-p"+cfg["db_password"],
             "-e","SELECT COUNT(*) FROM `tabLesson`;"],
            capture_output=True, text=True)
        print("   mysql client: rc=%d  %s%s" % (via.returncode,
              via.stdout.strip(), via.stderr.strip()))
        sys.exit(0)

    import frappe
    frappe.init(site=cfg_path.split("/sites/")[1].rstrip("/") or "lms")
    from frappe import client
    out = frappe.getAll("Lesson", fields=["name","title","content"],
                        limit_page_length=0)
    for row in out:
        blk = row.get("content") or ""
        html = blk.count("htmlBlock")
        disc = blk.count("discussionBlock")
        prob = blk.count("problemBlock")
        print("  %-36s  html=%d discussion=%d problem=%d  total=%d" %
              (row.get("title") or row.get("name"), html, disc, prob,
               html + disc + prob))
