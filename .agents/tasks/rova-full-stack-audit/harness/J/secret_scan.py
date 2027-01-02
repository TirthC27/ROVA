"""Agent J secret scan over AUD and TMP. Prints counts only (pattern, classification, file path); never a
matched value. 'synthetic' = the match or its line carries an obvious test/placeholder marker."""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOTS = [Path(p) for p in sys.argv[1:]]
PATTERNS = {
    "pem_private_key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "google_api_key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "github_token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "slack_token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "stripe_live": re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}"),
    "besttime_key": re.compile(r"\b(?:pri|pub)_[a-f0-9]{32}\b"),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    "generic_assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|password|passwd|signing[_-]?key|private[_-]?key)\b\"?\s*[:=]\s*[\"']?"
        r"([A-Za-z0-9/+_\-]{20,})"
    ),
}
MARKERS = re.compile(r"(?i)test|example|fake|dummy|placeholder|redacted|sample|synthetic|changeme|demo|x{8,}|y{8,}|z{8,}|0{16,}")
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "build", ".gradle", ".kotlin"}

counts: Counter = Counter()
files: Counter = Counter()
for root in ROOTS:
    for p in root.rglob("*"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts) or p.stat().st_size > 20_000_000:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for name, rx in PATTERNS.items():
                for m in rx.finditer(line):
                    val = m.group(1) if m.groups() else m.group(0)
                    kind = "synthetic" if MARKERS.search(val) or MARKERS.search(line) else "unclassified"
                    counts[(name, kind)] += 1
                    files[(str(p), name, kind, lineno)] += 1

total = sum(counts.values())
print(f"total_matches={total}")
for (name, kind), n in sorted(counts.items()):
    print(f"  {name:20s} {kind:12s} {n}")
for (path, name, kind, lineno), n in sorted(files.items()):
    if kind == "unclassified":
        print(f"  REVIEW {path}:{lineno} {name} x{n}")
