#!/usr/bin/env python3
"""Sprint 4.5 Stage I to Stage L: derive the measured comparison inputs for cost/cost_model.py from the replay evidence.

Reads <run>/evidence/i/<X>_30d/{snapshot_delta.json, metrics.json} and writes <run>/evidence/i/measured_inputs.json:
  forecast_credits  charged forecast_new credits (paid forecast fetches)
  live_credits      charged live credits
  query_credits     charged query-bucket credits (0 when the replay made no query call)
  cache_hit_ratio   BestTime cache hits / (hits + misses), summed over operations in besttime_counters
  blocked           calls refused by budget, cooldown or circuit (counted, not charged)
  daily_budget_reached  charged total reached the 50-credit daily forecast budget (Sprint 4 setting)
  active_users, period_days

The replay is a compressed run. Its charged credits are capped by the daily budget, so they measure the budget, not
demand. cost_model.py therefore labels its extrapolation as an upper bound on a capped sample, not as a projection.

  python3 validation/sprint4_5/simulation/measured_inputs.py --run <run-dir>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

PROFILES = {"concentrated": "A_30d", "dispersed": "B_30d"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    base = Path(a.run) / "evidence" / "i"
    out = {}
    for geo, key in PROFILES.items():
        d = json.loads((base / key / "snapshot_delta.json").read_text(encoding="utf-8"))
        m = json.loads((base / key / "metrics.json").read_text(encoding="utf-8"))
        hits = sum(v for k, v in d.items() if k.startswith("counters.") and k.endswith(".cache_hits"))
        misses = sum(v for k, v in d.items() if k.startswith("counters.") and k.endswith(".cache_misses"))
        blocked = sum(v for k, v in d.items() if k.startswith("counters.") and ".blocked_" in k)
        out[geo] = {
            "forecast_credits": d.get("usage.bucket.forecast.forecast_new.charged_credits", 0),
            "live_credits": d.get("usage.bucket.forecast.live.charged_credits", 0),
            "query_credits": sum(v for k, v in d.items() if k.startswith("usage.bucket.query.")
                                 and k.endswith(".charged_credits")),
            "cache_hit_ratio": round(hits / (hits + misses), 4) if hits + misses else None,
            "blocked": blocked,
            "active_users": m["plan_summary"]["active_users"],
            "period_days": m["days"],
            "source": f"evidence/i/{key}",
            "charged_credits_total": d.get("usage.status.completed.charged_credits", 0),
            "daily_budget_reached": d.get("usage.status.completed.charged_credits", 0) >= 50,
        }
    (base / "measured_inputs.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
