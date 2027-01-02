"""Phase 5 round 1 re-review helper (Agent J): print findings by ID from the owning findings files.

Usage: python3 r1_show.py [--history] [--fields a,b] FINDING-504 ...
Read-only; writes nothing.
"""
import glob
import json
import os
import sys

AUD = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "docs", "audit", "full-stack-integration")


def load_all():
    out = {}
    for f in sorted(glob.glob(os.path.join(AUD, "*", "*FINDINGS.json"))):
        if "12-review" in f:
            continue
        d = json.load(open(f))
        items = d if isinstance(d, list) else d.get("findings", [])
        for x in items:
            out[x["id"]] = (os.path.relpath(f, AUD), x)
    return out


def main(argv):
    history = "--history" in argv
    fields = None
    ids = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--fields":
            fields = argv[i + 1].split(",")
            i += 2
            continue
        if not a.startswith("--"):
            ids.append(a)
        i += 1
    allf = load_all()
    for fid in ids:
        f, x = allf[fid]
        print("=====", f, fid)
        y = {k: v for k, v in x.items() if k != "revisionHistory" and (fields is None or k in fields)}
        print(json.dumps(y, indent=0, ensure_ascii=False))
        if history:
            for h in x.get("revisionHistory", []):
                print("-- history", json.dumps(h, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
