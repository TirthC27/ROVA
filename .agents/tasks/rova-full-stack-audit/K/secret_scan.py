#!/usr/bin/env python3
"""Count secret-pattern matches under AUD and TMP. Prints counts and file names only, never values."""
import os, re, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
P = {
 "private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
 "aws_key": r"\b(AKIA|ASIA)[0-9A-Z]{16}\b",
 "google_api_key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
 "github_token": r"\b(ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{30,}\b|\bgithub_pat_[0-9A-Za-z_]{40,}\b",
 "slack": r"\bxox[baprs]-[0-9A-Za-z\-]{10,}",
 "sk_key": r"\bsk[-_](live|test|proj)?[-_]?[0-9A-Za-z]{20,}\b",
 "besttime_key": r"\b(pri|pub)_[0-9a-f]{32}\b",
 "jwt": r"\beyJ[0-9A-Za-z_\-]{10,}\.[0-9A-Za-z_\-]{10,}\.[0-9A-Za-z_\-]{10,}\b",
 "bearer": r"[Bb]earer\s+[0-9A-Za-z_\-\.=]{24,}",
 "conn_string": r"\b(postgres(ql)?(\+\w+)?|redis|amqp)://[^\s:/@'\"`]+:[^\s@'\"`]+@",
 "password_assign": r"(?i)\b(password|passwd|secret|api[_-]?key|token)\b[\"']?\s*[:=]\s*[\"'][^\"'\s<>{}$]{12,}[\"']",
}
hits = collections.Counter(); files = 0; where = collections.defaultdict(collections.Counter)
for base in ("docs/audit/full-stack-integration", ".agents/tasks/rova-full-stack-audit"):
    for d, dirs, fs in os.walk(os.path.join(ROOT, base)):
        dirs[:] = [x for x in dirs if x != "__pycache__"]
        for f in fs:
            path = os.path.join(d, f); files += 1
            s = open(path, errors="replace").read()
            for k, rx in P.items():
                n = sum(1 for _ in re.finditer(rx, s))
                if n:
                    hits[k] += n; where[k][os.path.relpath(path, ROOT)] += n
print("files scanned:", files, "matches:", sum(hits.values()))
for k in hits:
    print(k, hits[k], dict(where[k]))
