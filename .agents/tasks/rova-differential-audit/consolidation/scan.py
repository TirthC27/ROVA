"""Counts-only secret scan of staged files; matched values are never printed."""
import re, subprocess, pathlib
P = {"private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "aws_access_key": r"AKIA[0-9A-Z]{16}", "google_api_key": r"AIza[0-9A-Za-z_\-]{35}",
     "jwt": r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}", "bearer_literal": r"Bearer [A-Za-z0-9_\-\.]{20,}",
     "rova_secret_assignment": r"ROVA_[A-Z_]*(KEY|SECRET|TOKEN|PASSWORD)[A-Z_]*=[^\s\"']{8,}", "password_in_url": r"://[^/\s:@]+:[^/\s@]{4,}@",
     "github_token": r"gh[pousr]_[A-Za-z0-9]{30,}", "slack_token": r"xox[abprs]-[A-Za-z0-9-]{10,}", "stripe_live": r"sk_live_[A-Za-z0-9]{16,}"}
files = subprocess.check_output(["git", "diff", "--cached", "--name-only", "--diff-filter=d"], text=True).split("\n")
texts = [(f, pathlib.Path(f).read_text(errors="ignore")) for f in files if f]
print("files=%d" % len(texts))
for k, p in P.items():
    hits = [(f, len(re.findall(p, t))) for f, t in texts]
    hits = [(f, n) for f, n in hits if n]
    print("%s=%d" % (k, sum(n for _, n in hits)), *(f for f, _ in hits))
