"""Validate the handle corpus with the real ApplicationCreate model of the exported backend (cwd = backend/).
Prints one JSON line per (field, value): accepted flag and the normalised value or the first error type."""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.getcwd())
from app.domains.creators.router import ApplicationCreate  # noqa: E402

corpus = json.load(open(sys.argv[1]))
ref = sys.argv[2]
base = {"full_name": "Synthetic", "contact_email": "a@example.com", "audience_range": "1k_10k",
        "accepted_terms_version": "v1"}
# The other field gets a value that every backend variant accepts, so only the field under test can fail.
other_ok = {"instagram_handle": "synthetic", "x_handle": "synthetic_x"}
for field in ("instagram_handle", "x_handle"):
    for value in corpus:
        other = "x_handle" if field == "instagram_handle" else "instagram_handle"
        try:
            m = ApplicationCreate(**base, **{field: value, other: other_ok[other]})
            out = {"accepted": True, "normalised": getattr(m, field)}
        except Exception as exc:  # pydantic ValidationError
            errs = getattr(exc, "errors", lambda: [{"type": type(exc).__name__}])()
            out = {"accepted": False, "error": errs[0].get("type"), "loc": list(errs[0].get("loc", []))}
        print(json.dumps({"side": "backend", "ref": ref, "field": field, "value": value, **out}))
