"""Agent B audit harness: enumerate registered routes and dump OpenAPI from the audited app (no lifespan, no DB)."""
import inspect
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
from fastapi.routing import APIRoute  # noqa: E402
from starlette.routing import Mount  # noqa: E402

from app.main import app  # noqa: E402

OUT = Path(os.environ["AUDIT_TMP"]) / "B"
SRC = Path(os.getcwd()).resolve()


def deps_of(dependant, acc):
    for d in dependant.dependencies:
        call = d.call
        name = getattr(call, "__qualname__", None) or type(call).__name__
        mod = getattr(call, "__module__", "")
        closure = {}
        if getattr(call, "__closure__", None):
            for var, cell in zip(call.__code__.co_freevars, call.__closure__):
                v = cell.cell_contents
                if isinstance(v, (str, int, float, bool, tuple)):
                    closure[var] = v
        acc.append({"name": name, "module": mod, "closure": closure})
        deps_of(d, acc)
    return acc


def loc(fn):
    fn = inspect.unwrap(fn)
    path = Path(inspect.getsourcefile(fn)).resolve()
    lines, start = inspect.getsourcelines(fn)
    return {"path": "backend/" + str(path.relative_to(SRC)), "start": start, "end": start + len(lines) - 1}


def params(lst):
    return [
        {"name": p.alias, "required": p.field_info.is_required(), "type": str(p.field_info.annotation),
         "default": None if p.field_info.is_required() else repr(p.field_info.default),
         "constraints": [repr(m) for m in p.field_info.metadata]}
        for p in lst
    ]


from fastapi.routing import iter_route_contexts  # noqa: E402

routes = []
for ctx in iter_route_contexts(app.routes):
    r = ctx.original_route
    if isinstance(r, APIRoute):
        r = ctx  # effective (prefixed) route context
        flat = r.dependant
        acc = deps_of(flat, [])
        q, h, b, pp = [], [], [], []

        def walk(d):
            q.extend(d.query_params)
            h.extend(d.header_params)
            pp.extend(d.path_params)
            b.extend(d.body_params)
            for s in d.dependencies:
                walk(s)

        walk(flat)
        routes.append({
            "methods": sorted(r.methods), "path": r.path, "name": r.name, "source": loc(r.endpoint),
            "status_code": r.status_code, "include_in_schema": r.include_in_schema, "deprecated": r.deprecated,
            "response_model": None if r.response_model is None else str(r.response_model),
            "return_annotation": str(inspect.signature(r.endpoint).return_annotation),
            "tags": r.tags, "dependencies": acc,
            "query": params(q), "headers": params(h), "path_params": params(pp), "body": params(b),
            "response_model_exclude_none": r.response_model_exclude_none,
        })
    elif isinstance(r, Mount):
        routes.append({"mount": r.path, "app": type(r.app).__name__})
    else:
        routes.append({"methods": sorted(getattr(r, "methods", []) or []), "path": getattr(r, "path", None),
                       "name": getattr(r, "name", None), "plain_route": True})

(OUT / "routes.json").write_text(json.dumps(routes, indent=1))
(OUT / "openapi.json").write_text(json.dumps(app.openapi(), indent=1, sort_keys=True))
api = [r for r in routes if "source" in r]
print("APIRoutes", len(api), "plain", len(routes) - len(api))
print("in schema", sum(r["include_in_schema"] for r in api))
for r in routes:
    if "source" not in r:
        print("non-api:", r)
print("middleware", [m.cls.__name__ for m in app.user_middleware])
