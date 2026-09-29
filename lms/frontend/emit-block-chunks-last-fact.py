#!/usr/bin/env python3
"""LAST fact — the one that turns "served is missing block chunks" into
"the COMMITTED build HAS them, only the served copy is stale" (deploy-level
fix, no source change).

rename-proof = async chunk FILENAMES. Vite NEVER renames these; the browser
requests them by exact name from the main bundle's dynamic imports. So:

  [emitted/dist]  if it contains DiscussionBlock-*, ProblemBlock-*, HtmlBlock-*,
                  GradingSettings-*, StudentGradePanel-*  -> the committed
                  HEAD build CARRIES all the component blocks + the grading
                  panel + grading settings the student view renders.
  [served/public] if the SAME names are MISSING -> what the browser GETs is a
                  PRE-Tranche B tree: the dynamic-import component chunks are
                  not served -> student component blocks blank/broken AND the
                  per-block delete chrome (which ships in those same authoring
                  chunks) absent -> "student view broken" AND "delete doesn't
                  work" BOTH from ONE stale served tree.

Read-only; in-container. Written host-side, copied into /tmp, run with python3.
"""
import glob, os

APP = "/home/frappe/frappe-bench/apps/lms"
# the committed HEAD build's emitted tree — Vite default dist/assets
EMIT_CANDS = sorted(set(glob.glob(APP + "/frontend/dist/assets/*.js")))
EMIT_CANDS += sorted(set(glob.glob(APP + "/dist/assets/*.js")))
EMIT_PARENTS = []
for p in EMIT_CANDS:
    d = os.path.dirname(p)
    if d not in EMIT_PARENTS:
        EMIT_PARENTS.append(d)

# only the human async-chunk names that matter (rename-proof)
CHUNKS = ["DiscussionBlock-", "ProblemBlock-", "HtmlBlock-",
          "GradingSettings-", "StudentGradePanel-", "Grading-"]

print("=========== COMMITTED HEAD EMITS THE BLOCK CHUNKS? (decisive) ===========\n")
found_any = set()
for parent in EMIT_PARENTS:
    print("[emitted tree] %s" % parent)
    names = sorted(set(os.path.basename(p) for p in
                       glob.glob(parent + "/*.js")))
    for cf in CHUNKS:
        hits = sorted(n for n in names if n.startswith(cf))
        if hits:
            for h in hits[:1]:
                print("    [OK ] %s%s  (%d B)" % (cf, h[len(cf):],
                      os.path.getsize(os.path.join(parent, h))))
                found_any.add(cf)
        else:
            print("    [   ] %-*s  -> MISSING in emitted" % (48, cf))
    print()

TB_ALL = all(c in found_any for c in CHUNKS[:5])
print("ALL OUTCOME CHUNKS EMITTED: %s" % ("YES" if TB_ALL else "no"))

# 2) now the SAME lists over served public tree
SERVED = APP + "/lms/public/frontend/assets"
print() print("[served/public] — the same rename-proof names, what the browser GETs:")
served_names = sorted(set(os.path.basename(p) for p in
                          glob.glob(SERVED + "/index-*.js") +
                          glob.glob(SERVED + "/*Block-*.js") +
                          glob.glob(SERVED + "/*Panel-*.js") +
                          glob.glob(SERVED + "/*Grading*.js")))
for cf in CHUNKS:
    hits = sorted(n for n in served_names if n.startswith(cf))
    print("    %-48s -> %s" % (cf, " ".join(hits[:2]) or "MISSING (STALE)"))
