#!/usr/bin/env bash
# Targeted existing backend tests (catalogue ingestion, incremental refresh, engagement, discovery, migrations via
# conftest). test_demo_live.py is excluded because it runs the demo seed. Inside drun.sh.
set -u
ref="$1"; OUT="$DSCR/out/$ref"; mkdir -p "$OUT"
T="tests/test_venue_pipeline.py tests/test_venue_refresh.py tests/test_osm_ingestion.py tests/test_ingestion.py tests/test_venue_corrections.py tests/test_venue_open_data.py tests/test_venue_classification.py tests/test_catalogue_geofences.py tests/test_sprint4_5_catalogue.py tests/test_engagement.py tests/test_discovery.py tests/test_venue_api.py"
[[ -f tests/besttime/test_week_hours.py ]] && T="$T tests/besttime/test_week_hours.py"
python -m pytest -q -p no:cacheprovider $T >"$OUT/pytest.log" 2>&1; echo "[$ref] pytest rc=$?"
tail -n 3 "$OUT/pytest.log"; grep -E '^(FAILED|ERROR)' "$OUT/pytest.log" | head -20
