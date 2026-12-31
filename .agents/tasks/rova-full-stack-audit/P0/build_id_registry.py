"""Phase 0: write the preliminary FEAT/SCREEN registry from Routes.kt, NavHost registrations and the bottom bar.

Run from the worktree root. Overwrites ID_REGISTRY.json, so it is only for Phase 0.
"""

import json
import pathlib
import re
import subprocess

SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
ROOT = pathlib.Path(".")
NAV = "android/core/navigation/src/main/kotlin/com/rova/core/navigation/Routes.kt"
SHELL = "android/app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt"
TABS = {"ExploreRoute": "EXPLORE", "QuietNearbyRoute": "QUIET_NEARBY", "OfflineMapsRoute": "OFFLINE_MAPS"}
NAMES = {
    "app": "Start gate and app shell", "onboarding": "Onboarding intro", "auth": "Sign-in", "setup": "Account setup",
    "explore": "Explore feed", "search": "Search", "localawareness": "Local Awareness",
    "footprints": "Community Footprints and points", "hiddengems": "Hidden Gems",
    "destination": "Destination details and map discovery", "quietnearby": "Quiet Nearby and crowd insights",
    "offlinemaps": "Offline maps", "terrain": "3D terrain", "profile": "Profile", "wishlist": "Wishlist",
    "notifications": "Notifications", "settings": "Settings and privacy", "support": "Help and support",
    "plus": "ROVA Plus and Trip Pass", "billing": "Subscription management", "creator": "Creator programme",
    "debug": "Debug-only tools",
}
RANGES = {
    "P0": [1, 499], "A": [500, 999], "B": [1000, 1499], "C": [1500, 1999], "D": [2000, 2499], "E": [2500, 2999],
    "F": [3000, 3499], "G": [3500, 3999], "H": [4000, 4499], "I": [4500, 4999], "T": [5000, 5499],
    "J": [5500, 5999], "R": [6000, 6499], "K": [6500, 6999],
}


def lines(path):
    return enumerate((ROOT / path).read_text().splitlines(), 1)


routes = [(m.group(1), n) for n, l in lines(NAV)
          if (m := re.match(r"@Serializable data (?:object|class) (\w+Route)\b", l))]

registrations = {}
sources = [f for f in subprocess.check_output(["git", "ls-files", "android"], text=True).split()
           if f.endswith(".kt") and "/src/" in f and "/test/" not in f and "/androidTest/" not in f]
for f in sources:
    for n, l in lines(f):
        if m := re.search(r"\b(composable|dialog|bottomSheet)<(\w+Route)>", l):
            registrations[m.group(2)] = (m.group(1), f, n)


def module_of(route):
    if route in registrations:
        m = re.match(r"android/feature/(\w+)/", registrations[route][1])
        return m.group(1) if m else "app"
    return "terrain" if route == "TerrainRoute" else "debug" if route.startswith("Debug") else "unknown"


screens, modules = [], []
for i, (route, line) in enumerate(routes, 1):
    mod = module_of(route)
    if mod not in modules:
        modules.append(mod)
    reg = registrations.get(route)
    screens.append({
        "id": f"SCREEN-{i:03d}", "name": route.removesuffix("Route"), "route": route,
        "presentation": reg[0] if reg else None, "registered": bool(reg),
        "sourcePath": f"{reg[1]}:{reg[2]}" if reg else f"{NAV}:{line}", "routeDeclaration": f"{NAV}:{line}",
        "bottomNavTab": TABS.get(route), "module": mod, "preliminary": True, "issuedBy": "P0",
    })

features = []
for i, mod in enumerate(modules, 1):
    mine = [s for s in screens if s["module"] == mod]
    src = f"android/feature/{mod}" if (ROOT / f"android/feature/{mod}").is_dir() else (SHELL if mod == "app" else NAV)
    feature = {
        "id": f"FEAT-{i:03d}", "name": NAMES.get(mod, mod), "sourcePath": src, "screenIds": [s["id"] for s in mine],
        "bottomNavTab": next((s["bottomNavTab"] for s in mine if s["bottomNavTab"]), None),
        "preliminary": True, "issuedBy": "P0",
    }
    if mod == "hiddengems":
        feature.update(hiddenGems=True, status="UNDER DEVELOPMENT — INTENTIONALLY DEFERRED")
    features.append(feature)
    for s in mine:
        s["featureId"] = feature["id"]

registry = {
    "snapshotSha": SHA,
    "note": "Preliminary, enumerated from Routes.kt, NavHost registrations and the bottom bar (RovaAppShell.kt). "
            "One FEAT per module that owns a route. IDs are stable: owners extend, rename or mark merged, "
            "never renumber.",
    "ranges": RANGES,
    "FEAT": features, "SCREEN": screens, "JOURNEY": [], "API": [], "DTO": [], "DB": [], "CONTRACT": [], "DEP": [],
    "FINDING": [], "TEST": [{"id": "TEST-001", "name": "Harness smoke: tests/test_contract.py", "issuedBy": "P0"},
             {"id": "TEST-002", "name": "Harness keeps BestTime disabled", "issuedBy": "P0"}],
}
out = ROOT / ".agents/tasks/rova-full-stack-audit/ID_REGISTRY.json"
out.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n")

print(len(features), "features,", len(screens), "screens")
print("unregistered:", [s["route"] for s in screens if not s["registered"]])
print("unknown module:", [s["route"] for s in screens if s["module"] == "unknown"])
for f in features:
    print(f["id"], f["name"], len(f["screenIds"]))
