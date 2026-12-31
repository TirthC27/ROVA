"""Phase 0: write 00-preflight/REPOSITORY_SNAPSHOT.json from git and read-only `gh api` queries.

Run from the worktree root. Reads remote-tracking refs only; never fetches or checks out.
"""

import datetime
import json
import pathlib
import re
import subprocess

SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
ROOT = pathlib.Path(".")
OUT = ROOT / "docs/audit/full-stack-integration/00-preflight/REPOSITORY_SNAPSHOT.json"


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, check=check)
    return r.stdout.strip()


def ok(*args):
    return subprocess.run(["git", *args], capture_output=True).returncode == 0


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)


def tracked(*paths):
    return git("ls-files", *paths).split()


def contained(sha):
    if not ok("cat-file", "-e", f"{sha}^{{commit}}"):
        return {"inMain": False, "objectPresentLocally": False}
    return {"inMain": ok("merge-base", "--is-ancestor", sha, "main"), "objectPresentLocally": True}


prs = []
for n in (11, 12, 13, 14):
    p = gh(f"repos/TirthC27/ROVA/pulls/{n}")
    if p is None:
        prs.append({"number": n, "verification": "UNVERIFIABLE", "reason": "gh api call failed"})
        continue
    prs.append({
        "number": n, "title": p["title"], "state": p["state"], "draft": p["draft"], "merged": p["merged"],
        "mergedAt": p["merged_at"], "baseRef": p["base"]["ref"], "headRef": p["head"]["ref"],
        "headSha": p["head"]["sha"], "mergeCommitSha": p["merge_commit_sha"],
        "headInMain": contained(p["head"]["sha"]),
        "mergeCommitInMain": contained(p["merge_commit_sha"]) if p["merge_commit_sha"] else None,
        "mergeCommitNote": "For an unmerged PR this is GitHub's test-merge commit, not a commit on the base branch.",
        "verification": "VERIFIED (gh api, git merge-base)",
    })

live = gh("repos/TirthC27/ROVA/branches?per_page=100") or []
live_heads = {b["name"]: b["commit"]["sha"] for b in live}

absent = {
    "android/initial": "1 commit added after PR #3 merged: six legal documents and renderer under rova-landing/ (not on "
                       "main), LegalLinks.kt and Legal entries in Settings, sign-in and ROVA Plus, and backend deletion "
                       "of a post's photo when the post is deleted or the photo detached (media.discard/remove_file).",
    "backend/p0-connection-lifecycle": "Includes all of fix/sprint4-5-validation-defects plus DB connection release "
                                       "during single-flight waits, pool and idle-transaction bounds, BestTime "
                                       "paid-call holds and PostgreSQL trigger counters (migration 0015), "
                                       "contract 0.12.0.",
    "backend/perf-batch2": "Superset of p0-connection-lifecycle: BestTime week-hours array (migration 0016), auth and "
                           "discovery query reductions, short-query search, Quiet Nearby primary_photo, cross-process "
                           "circuit breaker and in-flight cap, 3 admin operations, metrics, contract 0.13.0.",
    "fix/sprint4-5-validation-defects": "Sprint 4.5 defect fixes: forwarded-header trust, paid-call safety (DEF-01/02), "
                                        "sign-in required for paid demand, Android presence consent generation "
                                        "(12 files in android/core), migration 0014, request body limit, contract 0.12.0.",
    "docs/backend-architecture-audit": "One file: docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md.",
}
branches = []
for ref in git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin").split():
    name = ref.removeprefix("origin/")
    if ref in ("origin", "origin/HEAD", "origin/main"):
        continue
    sha = git("rev-parse", ref)
    subjects = git("log", "--format=%h %s", f"main..{ref}").splitlines()
    stat = git("diff", "--stat", f"main...{ref}").splitlines()
    branches.append({
        "ref": ref, "sha": sha, "lastCommit": git("log", "-1", "--format=%cI", ref),
        "matchesGitHubAtQueryTime": (live_heads.get(name) == sha) if live_heads else None,
        "commitsAheadOfMain": len(subjects), "commitsBehindMain": int(git("rev-list", "--count", f"{ref}..main")),
        "commitSubjects": subjects, "diffStat": stat[-1].strip() if stat else "no changes",
        "changedFiles": git("diff", "--name-only", f"main...{ref}").splitlines(),
        "absentFromMain": absent.get(name, "Nothing: every commit is contained in main."),
    })

settings = (ROOT / "android/settings.gradle.kts").read_text()
modules = re.findall(r'^include\("(:[^"]+)"\)', settings, re.M)


def test_count(pattern):
    out = git("grep", "-hE", r"^\s*@Test\b", "--", pattern, check=False)
    return len(out.splitlines())


spec = (ROOT / "contracts/openapi.yaml").read_text()
snapshot = {
    "generatedAt": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
    "generatedBy": "P0 (.agents/tasks/rova-full-stack-audit/P0/build_snapshot_json.py)",
    "classification": "PARTIALLY COMPLETE",
    "repository": {
        "root": "/projects/sandbox/ROVA", "auditWorktree": "/projects/sandbox/ROVA/.worktrees/full-stack-audit",
        "auditBranch": "audit/full-stack-integration", "baseBranch": "main", "snapshotSha": SHA,
        "snapshotCommitDate": git("log", "-1", "--format=%cI", SHA),
        "snapshotSubject": git("log", "-1", "--format=%s", SHA),
        "localMain": git("rev-parse", "main"), "originMain": git("rev-parse", "origin/main"),
        "shallow": git("rev-parse", "--is-shallow-repository") == "true",
        "tags": [{"name": t, "commit": git("rev-list", "-n1", t), "inMain": ok("merge-base", "--is-ancestor", t, "main")}
                 for t in git("tag").split()],
        "uncommittedChangesAtStart": [], "untrackedAppFilesAtStart": [],
        "remoteRefsFetched": False,
    },
    "pullRequests": prs,
    "remoteBranches": branches,
    "components": {
        "androidModules": modules,
        "backendPackages": sorted({str(pathlib.Path(f).parent) for f in tracked("backend/app") if f.endswith(".py")}),
        "migrations": tracked("backend/migrations/versions"),
        "apiContract": {
            "path": "contracts/openapi.yaml",
            "version": re.search(r"^  version: (\S+)", spec, re.M).group(1),
            "operations": len(re.findall(r"^\s+operationId:", spec, re.M)),
            "paths": len(re.findall(r"^  /", spec, re.M)),
            "sha256": (ROOT / "contracts/openapi.sha256").read_text().split()[0],
            "androidPinPath": "android/contract/CONTRACT_PIN",
            "androidPinSha256": re.search(r"^sha256=(\S+)", (ROOT / "android/contract/CONTRACT_PIN").read_text(), re.M).group(1),
        },
        "androidSdk": {"minSdk": 26, "targetSdk": 36, "compileSdk": "37.2",
                       "source": "android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt",
                       "minSdk33FoundInAnyRefOrHistory": False},
        "architectureDocs": ["docs/ARCHITECTURE_DECISIONS.md", "docs/android", "docs/backend", ".kiro/steering/rova-backend-rules.md"],
        "integrationDocs": ["docs/INTEGRATION_MATRIX.md", "docs/DEVELOPMENT_STATUS.md", "docs/ARCHITECTURE_DECISIONS.md",
                            "docs/BLOCKERS.md", "docs/DEMO_AND_LIVE_MODES.md", "docs/HANDOVER_KIRO_LOCAL.md"],
        "performanceDocs": {"onSnapshot": ["docs/validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md (section G)",
                                           "validation/sprint4_5/benchmark"],
                            "branchOnly": ["docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md",
                                           "docs/backend/performance/P0_BATCH_2026-12-29.md",
                                           "docs/backend/performance/BATCH2_2026-12-29.md"],
                            "androidPerformanceAudit": "NOT FOUND in any local or remote-tracking ref"},
        "testSuites": {
            "backend": {"files": [f for f in tracked("backend/tests") if re.search(r"/test_\w+\.py$", f)],
                        "collectedByPytest": 547, "selectedByDefaultMarkers": 545},
            "androidUnitTestAnnotations": test_count("android/*/src/test/*"),
            "androidInstrumentedTestAnnotations": test_count("android/*/src/androidTest/*"),
        },
        "infrastructure": ["backend/Dockerfile", "backend/docker-compose.yml", "backend/docker"],
        "deploymentConfig": tracked("deploy"),
        "ci": tracked(".github"),
        "androidCi": None,
        "testEnvironments": {"demo": "ROVA_MODE=demo, database rova_demo", "live": "ROVA_MODE=live, database rova_live",
                             "source": "docs/DEMO_AND_LIVE_MODES.md"},
        "devTools": ["android/scripts", "android/devtools", "backend/scripts", "validation/sprint4_5"],
        "designReferences": "ROVA_UI/",
    },
    "previouslyReferencedWork": [
        {"item": "Backend PRs #11-#14", "status": "OPEN, not merged, absent from snapshot"},
        {"item": "Android performance optimisation batches", "status": "NOT FOUND as identifiable batches in any ref"},
        {"item": "Android minSdk 33 decision", "status": "NOT PRESENT: snapshot sets 26 (ADR-A003)"},
        {"item": "API contract 0.4.0 or newer", "status": "PRESENT: 0.11.0 on snapshot; 0.12.0 and 0.13.0 on unmerged branches"},
        {"item": "Backend architecture audit", "status": "Branch only (PR #12), absent from snapshot"},
        {"item": "Android performance audit", "status": "NOT FOUND in any ref"},
        {"item": "Integration handoff docs", "status": "PRESENT on snapshot; DEVELOPMENT_STATUS.md header lags (cites contract 0.9.0)"},
    ],
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n")

for p in prs:
    print(p["number"], p.get("state"), p.get("merged"), p.get("headInMain"), p.get("mergeCommitInMain"))
for b in branches:
    print(b["ref"], b["commitsAheadOfMain"], b["matchesGitHubAtQueryTime"], b["diffStat"])
c = snapshot["components"]
print("modules", len(modules), "migrations", len(c["migrations"]), "contract", c["apiContract"])
print("tests", len(c["testSuites"]["backend"]["files"]), c["testSuites"]["androidUnitTestAnnotations"],
      c["testSuites"]["androidInstrumentedTestAnnotations"], snapshot["repository"]["tags"])
