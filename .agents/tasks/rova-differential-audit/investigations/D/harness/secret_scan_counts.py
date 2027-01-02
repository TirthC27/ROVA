"""Counts-only secret scan of investigations/D (prints counts per pattern, never the matched values)."""
import pathlib, re, sys
ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PAT = {
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "aws_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    "bearer_literal": re.compile(r"Bearer [A-Za-z0-9_\-\.]{20,}"),
    "rova_secret_assignment": re.compile(r"ROVA_[A-Z_]*(KEY|SECRET|TOKEN|PASSWORD)[A-Z_]*=[^\s\"']{8,}"),
    "password_in_url": re.compile(r"://[^/\s:@]+:[^/\s@]{4,}@"),
}
total = 0
for k, p in PAT.items():
    n = sum(len(p.findall(f.read_text(errors="ignore"))) for f in ROOT.rglob("*") if f.is_file())
    total += n
    print(f"{k}={n}")
print(f"total={total}")
