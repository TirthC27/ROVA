#!/usr/bin/env bash
# Run a command inside the production image built by .github/workflows/docker-timezones.yml (B-34).
#   in_image.sh <database-url | -> <command...>
# Mounts backend/scripts/ci at /ci (read-only; scripts/ is not in the image), $OUT at /out and the timezone
# release zip at /data/tz.zip (read-only). Host networking reaches the PostGIS service on 127.0.0.1:5432.
set -euo pipefail
db=$1
shift
args=(--rm --network host -e PYTHONPATH=/app -v "$CI_DIR:/ci:ro" -v "$OUT:/out")
if [ -f "${TZ_ZIP:-}" ]; then args+=(-v "$TZ_ZIP:/data/tz.zip:ro"); fi
if [ "$db" != "-" ]; then args+=(-e "ROVA_DATABASE_URL=$db"); fi
exec docker run "${args[@]}" "$IMAGE" "$@"
