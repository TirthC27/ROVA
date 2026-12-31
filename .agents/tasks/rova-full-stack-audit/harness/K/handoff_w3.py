#!/usr/bin/env python3
"""Agent K part 2: build the Workflow 3 handoff from the roadmap JSON and findings. Run from the worktree root."""
import json

A = "docs/audit/full-stack-integration"
batches = json.load(open(f"{A}/13-roadmap/IMPLEMENTATION_BATCHES.json"))
master = json.load(open(f"{A}/MASTER_FINDINGS.json"))
canon = {f["id"]: f for f in master["findings"]}
tasks = {t["id"]: t for t in batches["tasks"]}


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


head = open(".agents/tasks/rova-full-stack-audit/harness/K/handoff_w3_head.md").read()
tail = open(".agents/tasks/rova-full-stack-audit/harness/K/handoff_w3_tail.md").read()

lines = [head, "## 3. Prioritised batches", "",
         "Priority: MANDATORY first, in execution-step order; then CONDITIONAL once decided; then RECOMMENDED and OPTIONAL. B0 and B1 belong to Workflow 2; B12 and B13 to Workflow 4.", "",
         "| Step | Task | Class | Title | Findings | Depends on | Decision |", "|---|---|---|---|---|---|---|"]
w3 = [t for t in batches["tasks"] if t["batch"] not in ("B0", "B1", "B12", "B13")]
for t in sorted(w3, key=lambda t: (t["launchClass"] != "MANDATORY", t["executionStep"] or 0, t["id"])):
    fs = ", ".join(f.replace("FINDING-", "") for f in t["findingIds"]) or "-"
    lines.append(f"| {t['executionStep'] or 'each fix'} | {t['id']} | {t['launchClass']} | {cell(t['title'])} | {fs} | {', '.join(t['dependencies']) or '-'} | {', '.join(t['decisions']) or '-'} |")

lines += ["", "## 4. Approved findings", "",
          "These are the canonical findings the audit accepted after review (0 rejected, 0 unresolved). **Accepted by the audit does not mean the product owner has approved a fix:** rows with a decision in section 3 wait for it. Full 29-field records are in `MASTER_FINDINGS.json`. P0: none. P1 and P2 are listed below; P3 are in `MASTER_FINDINGS.json` and their tasks.", "",
          "| Finding | Sev | Blocks launch | Task | Title |", "|---|---|---|---|---|"]
task_of = {f: t["id"] for t in batches["tasks"] for f in t["findingIds"]}
for f in sorted(master["findings"], key=lambda f: (f["severity"], int(f["id"].split("-")[1]))):
    if f["severity"] in ("P1", "P2"):
        bl = {True: "yes", False: "no"}.get(f["blocksLaunch"], "unknown")
        lines.append(f"| {f['id']} | {f['severity']} | {bl} | {task_of[f['id']]} | {cell(f['title'])} |")

lines += ["", "## 5. Acceptance tests for mandatory tasks", "",
          "Each fix ships with the tests below (B11-3). The full list for every task is in `13-roadmap/IMPLEMENTATION_BATCHES.md`.", ""]
for t in sorted(w3, key=lambda t: (t["executionStep"] or 0, t["id"])):
    if t["launchClass"] != "MANDATORY" or t["id"] == "B11-3":
        continue
    lines += [f"### {t['id']} {t['title']}", ""]
    lines += [f"- Accept: {a}" for a in t["acceptanceCriteria"]]
    lines += [f"- Test: {a}" for a in t["regressionTests"]]
    lines.append("")

lines.append(tail)
open(f"{A}/14-handoffs/WORKFLOW_3_INTEGRATION_IMPLEMENTATION.md", "w").write("\n".join(lines))
print("ok", len(w3), sum(f["severity"] in ("P1", "P2") for f in master["findings"]))
