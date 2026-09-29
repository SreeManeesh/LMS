#!/usr/bin/env python3
"""AUTHORED-DATA TRUTH — the unit that ties BOTH reports to ONE lesson.

Plain question, decided by the actual rows in the LMS doctype (what the
teacher authored AND what the student view renders from):

  * A lesson is composed from EditorJS component blocks. A "lesson with a
    non-working student view" is very often a lesson whose `content` block
    JSON contains NO component blocks at all (blank -> "student view broken");
    and a lesson with NO component blocks has NO per-block chrome -> there is
    nothing to DELETE ("deleting the component is not working"). That makes
    both reports ONE authored-data problem, not two code bugs.

Read-only, runs in-container as the frappe bench CLI with the lms app:
    docker copy -> /tmp; docker exec lms python3 /tmp/<name>.py
(uses the frappe bench python that already has the DB connection)
"""
from __future__ import print_function
import json, os, re, sys

# in the lms app, lessons are the "Lesson" doctype; their editor content is the
# "content" field holding EditorJS JSON with block "type" values like
# "htmlBlock", "discussionBlock", "problemBlock" (Tranche B block tools).

SYSCMD = ["bench", "--site", SITE, "execute", "lms.api._lesson_block_surface",
          "--kwargs", '{"method": "count"}']
