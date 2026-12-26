#!/usr/bin/env bash
# Upload the canonical catalogue dump to the PRIVATE repository TirthC27/ROVA-DevData as a release asset, then
# download it again and verify the checksum (docs/backend/DATABASE_RESTORE.md). Never commits the dump to git.
#
#   scripts/publish_catalogue_baseline.sh /projects/sandbox/.runtime/backup/rova_catalogue_sprint2.dump
#
# Refuses to run unless the target repository exists and is private.
set -euo pipefail
DUMP="${1:?dump file}"
REPO="${ROVA_DEVDATA_REPO:-TirthC27/ROVA-DevData}"
TAG="${ROVA_DEVDATA_TAG:-catalogue-2026-12-26}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BASE="$HERE/../../docs/backend/venues/catalogue_baseline"
expected="$(awk '{print $1}' "$BASE/rova_catalogue_sprint2.dump.sha256")"
[[ "$(sha256sum "$DUMP" | awk '{print $1}')" == "$expected" ]] || { echo "local checksum mismatch" >&2; exit 2; }
vis="$(gh api "repos/$REPO" --jq '.visibility')" || { echo "cannot access $REPO" >&2; exit 3; }
[[ "$vis" == "private" ]] || { echo "$REPO is $vis, not private: refusing to upload" >&2; exit 4; }
DIR="$(dirname "$DUMP")"
gh release view "$TAG" --repo "$REPO" >/dev/null 2>&1 || gh release create "$TAG" --repo "$REPO" \
  --title "Venue catalogue baseline 2026-12-26" \
  --notes "Catalogue-only pg_dump (OSM-derived, ODbL; no user, BestTime or credential data). Private. Restore: ROVA docs/backend/DATABASE_RESTORE.md. sha256 $expected"
gh release upload "$TAG" --repo "$REPO" --clobber "$DUMP" "$BASE/rova_catalogue_sprint2.dump.sha256" "$BASE/source_checksums.txt" "$BASE/verify_catalogue.sql"
TMP="$(mktemp -d "$DIR/verify.XXXX")"
gh release download "$TAG" --repo "$REPO" --pattern "$(basename "$DUMP")" --dir "$TMP"
[[ "$(sha256sum "$TMP/$(basename "$DUMP")" | awk '{print $1}')" == "$expected" ]] && echo "remote copy verified: $expected"
rm -rf "$TMP"
