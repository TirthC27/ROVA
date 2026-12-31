#!/usr/bin/env python3
"""Agent K part 1: JSON syntax, finding-ID and referenced-file checks over the top-level deliverables."""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
AUD = os.path.abspath(os.path.join(HERE, "../../../../docs/audit/full-stack-integration"))
bad = []
for f in glob.glob(AUD + "/**/*.json", recursive=True):
    try:
        json.load(open(f))
    except Exception as e:
        bad.append((f, str(e)))
M = json.load(open(AUD + "/MASTER_FINDINGS.json"))
ids = {x["id"] for x in M["findings"]} | {x["id"] for x in M["duplicates"]}
tests = {t["testId"] for t in json.load(open(AUD + "/11-testing/TEST_RESULTS.json"))["tests"]}
later = ("13-roadmap", "14-handoffs", "IMPLEMENTATION_ROADMAP")
for f in glob.glob(AUD + "/*.md") + glob.glob(AUD + "/MASTER*.json"):
    s = open(f).read()
    for i in set(re.findall(r"FINDING-\d+", s)) - ids:
        bad.append((f, i))
    for i in set(re.findall(r"TEST-\d+", s)) - tests - {"TEST-001", "TEST-002"} :
        bad.append((f, i))
    for p in set(re.findall(r"`((?:\d\d-[a-z-]+/)?[A-Z0-9_]+\.(?:md|json))`", s)):
        if p.startswith(later):
            continue
        if not os.path.exists(os.path.join(AUD, p)) and not glob.glob(AUD + "/*/" + p):
            bad.append((f, p))
print("json files:", len(glob.glob(AUD + "/**/*.json", recursive=True)), "problems:", len(bad))
for b in bad:
    print(b)
