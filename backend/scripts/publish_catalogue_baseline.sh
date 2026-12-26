#!/usr/bin/env bash
# Upload the canonical catalogue dump to the PRIVATE repository TirthC27/ROVA-DEV-DATA as release assets, download it
# again and verify the checksum, and publish the draft release only after a restore test of the downloaded copy
# (docs/backend/DATABASE_RESTORE.md). Never commits the dump to git.
#
#   # 1. upload the four assets, download the dump again, verify sha256; the release stays a draft
#   scripts/publish_catalogue_baseline.sh /projects/sandbox/.runtime/backup/rova_catalogue_2026-12-26.dump upload
#   # 2. restore test of the downloaded copy (printed by step 1), e.g.
#   scripts/with_local_pg.sh scripts/restore_catalogue.sh <downloaded copy> rova_restore_test
#   # 3. re-check the remote asset and publish the release
#   scripts/publish_catalogue_baseline.sh /projects/sandbox/.runtime/backup/rova_catalogue_2026-12-26.dump publish
#
# Talks to api.github.com / uploads.github.com directly with a fine-grained token limited to this repository
# (Contents: read and write), read from ROVA_DEVDATA_GITHUB_TOKEN. The Kiro sandbox GitHub connector cannot upload
# release assets. The token is passed to curl through a mode-600 header file, never on the command line, and is
# never printed. Refuses to run unless the repository is private.
set -euo pipefail
DUMP="${1:?dump file}"; MODE="${2:-upload}"
[[ "$MODE" == "upload" || "$MODE" == "publish" ]] || { echo "mode must be upload or publish" >&2; exit 1; }
REPO="${ROVA_DEVDATA_REPO:-TirthC27/ROVA-DEV-DATA}"
TAG="${ROVA_DEVDATA_TAG:-catalogue-2026-12-26}"
: "${ROVA_DEVDATA_GITHUB_TOKEN:?set ROVA_DEVDATA_GITHUB_TOKEN (fine-grained, this repository only)}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BASE="$HERE/../../docs/backend/venues/catalogue_baseline"
API=https://api.github.com; UP=https://uploads.github.com
NAME="$(basename "$DUMP")"; OUT="$(dirname "$DUMP")/remote"

# Two header files: API calls (JSON) and asset downloads (octet-stream; a second -H Accept would not override the
# file's Accept, and GitHub would answer with the asset's JSON metadata instead of its bytes).
HDR="$(mktemp)"; DLH="$(mktemp)"; chmod 600 "$HDR" "$DLH"; trap 'rm -f "$HDR" "$DLH"' EXIT
printf 'Authorization: Bearer %s\nAccept: application/vnd.github+json\nX-GitHub-Api-Version: 2022-11-28\n' \
  "$ROVA_DEVDATA_GITHUB_TOKEN" > "$HDR"
printf 'Authorization: Bearer %s\nAccept: application/octet-stream\nX-GitHub-Api-Version: 2022-11-28\n' \
  "$ROVA_DEVDATA_GITHUB_TOKEN" > "$DLH"
gh_get() { curl -fsS -H @"$HDR" "$API/$1"; }
asset_field() {  # asset_field <asset name> <field>: field of the named asset of release $rid, empty if absent
  gh_get "repos/$REPO/releases/$rid/assets?per_page=100" | NAME="$1" FIELD="$2" python3 -c '
import json, os, sys
print(next((str(a[os.environ["FIELD"]]) for a in json.load(sys.stdin) if a["name"] == os.environ["NAME"]), ""))'
}

SHAFILE="$BASE/$NAME.sha256"
[[ -f "$SHAFILE" ]] || { echo "no committed checksum $SHAFILE" >&2; exit 2; }
expected="$(awk '{print $1}' "$SHAFILE")"
[[ "$(sha256sum "$DUMP" | awk '{print $1}')" == "$expected" ]] || { echo "local checksum mismatch" >&2; exit 2; }
vis="$(gh_get "repos/$REPO" | python3 -c 'import json,sys; print(json.load(sys.stdin)["visibility"])')"
[[ "$vis" == "private" ]] || { echo "$REPO is $vis, not private: refusing to continue" >&2; exit 4; }
echo "repository $REPO is private"

# Release by tag, including drafts (the tags endpoint does not return drafts).
rid="$(gh_get "repos/$REPO/releases?per_page=100" | TAG="$TAG" python3 -c '
import json, os, sys
r = [x for x in json.load(sys.stdin) if x["tag_name"] == os.environ["TAG"]]
print(r[0]["id"] if r else "")')"

if [[ "$MODE" == "upload" ]]; then
  if [[ -z "$rid" ]]; then
    rid="$(curl -fsS -H @"$HDR" -X POST "$API/repos/$REPO/releases" \
      -d "{\"tag_name\":\"$TAG\",\"name\":\"Venue catalogue baseline $TAG\",\"draft\":true}" |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')"
  fi
  echo "release id $rid"
  upload() {  # replaces an existing asset of the same name; streams the file (-T), no in-memory copy
    local f="$1" n old; n="$(basename "$f")"
    old="$(asset_field "$n" id)"
    if [[ -n "$old" ]]; then curl -fsS -H @"$HDR" -X DELETE "$API/repos/$REPO/releases/assets/$old"; fi
    curl -fsS -H @"$HDR" -H "Content-Type: application/octet-stream" -X POST -T "$f" \
      "$UP/repos/$REPO/releases/$rid/assets?name=$n" | python3 -c '
import json, sys; a = json.load(sys.stdin); print("uploaded", a["name"], a["size"], a["state"])'
  }
  for f in "$SHAFILE" "$BASE/source_checksums.txt" "$BASE/verify_catalogue.sql" "$DUMP"; do
    upload "$f"
  done
  # Download the dump again and verify it. The copy is kept for the restore test.
  aid="$(asset_field "$NAME" id)"
  mkdir -p "$OUT"; rm -f "$OUT/$NAME"
  curl -fsSL -H @"$DLH" -o "$OUT/$NAME" "$API/repos/$REPO/releases/assets/$aid"
  got="$(sha256sum "$OUT/$NAME" | awk '{print $1}')"
  [[ "$got" == "$expected" ]] || { echo "remote copy checksum mismatch: $got" >&2; exit 5; }
  echo "remote copy verified: $expected (release $rid, asset $aid, $(stat -c %s "$OUT/$NAME") bytes)"
  echo "downloaded copy for the restore test: $OUT/$NAME (release is still a draft)"
  exit 0
fi

# publish: the asset must still be the verified one (size and GitHub's sha256 digest where reported)
[[ -n "$rid" ]] || { echo "no release $TAG" >&2; exit 6; }
size="$(asset_field "$NAME" size)"; digest="$(asset_field "$NAME" digest)"
[[ "$size" == "$(stat -c %s "$DUMP")" ]] || { echo "remote asset size '$size' differs from the local dump" >&2; exit 6; }
[[ -z "$digest" || "$digest" == "None" || "$digest" == "sha256:$expected" ]] || { echo "remote digest $digest differs" >&2; exit 6; }
curl -fsS -H @"$HDR" -X PATCH "$API/repos/$REPO/releases/$rid" \
  -d "{\"draft\":false,\"body\":\"Catalogue-only pg_dump (OpenStreetMap-derived, ODbL; no user, BestTime or credential data). Private. sha256 $expected. Re-downloaded, checksum verified and restore-tested before publishing. Restore: TirthC27/ROVA docs/backend/DATABASE_RESTORE.md\"}" |
  python3 -c 'import json,sys; r = json.load(sys.stdin); print("release", r["tag_name"], "draft", r["draft"], r["html_url"])'
