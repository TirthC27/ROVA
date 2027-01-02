"""Consolidate TMP/tests/*.json into AUD/11-testing/TEST_RESULTS.json. Run from the worktree root."""
import collections
import json

TMP = ".agents/tasks/rova-full-stack-audit"
AUD = "docs/audit/full-stack-integration"
AGENTS = ["P0", "A", "B", "C", "D", "E", "F", "G", "H", "I", "T"]
STATUSES = ["PASS", "FAIL", "BLOCKED", "NOT EXECUTED", "NOT APPLICABLE"]

def counts(tests):
    c = collections.Counter(t["status"] for t in tests)
    out = {"records": len(tests), "executed": c["PASS"] + c["FAIL"]}
    out.update({s: c[s] for s in STATUSES})
    return out

tests, by_agent = [], {}
for a in AGENTS:
    d = json.load(open(f"{TMP}/tests/{a}.json"))
    assert d["agent"] == a
    by_agent[a] = counts(d["tests"])
    tests += [{"agent": a, **t} for t in d["tests"]]
assert len({t["testId"] for t in tests}) == len(tests)
assert all(t["status"] in STATUSES for t in tests)
out = {"snapshotSha": "21b66d148f5c474e3d59be78e90ea65ceed542bf", "agent": "T",
       "totals": counts(tests), "byAgent": by_agent, "tests": tests}
json.dump(out, open(f"{AUD}/11-testing/TEST_RESULTS.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(out["totals"]))
for a, c in by_agent.items():
    print(a, c)
