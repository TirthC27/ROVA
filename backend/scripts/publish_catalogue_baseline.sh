#!/usr/bin/env bash
# Upload the canonical catalogue dump to the PRIVATE repository TirthC27/ROVA-DEV-DATA as release assets, then
# download it again and verify the checksum (docs/backend/DATABASE_RESTORE.md). Never commits the dump to git.
#
#   ROVA_DEVDATA_GITHUB_TOKEN=<secret from the environment> \
#     scripts/publish_catalogue_baseline.sh /projects/sandbox/.runtime/backup/rova_catalogue_sprint2.dump
#
# Talks to api.github.com / uploads.github.com directly with a fine-grained token limited to this repository
# (Contents: read and write). The Kiro sandbox GitHub connector cannot upload release assets. The token is read from
# the environment only and is never printed. Refuses to run unless the repository is private.
set -euo pipefail
DUMP="${1:?dump file}"
REPO="${ROVA_DEVDATA_REPO:-TirthC27/ROVA-DEV-DATA}"
TAG="${ROVA_DEVDATA_TAG:-catalogue-2026-12-26}"
TOKEN="${ROVA_DEVDATA_GITHUB_TOKEN:?set ROVA_DEVDATA_GITHUB_TOKEN (fine-grained, this repository only)}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BASE="$HERE/../../docs/backend/venues/catalogue_baseline"
API=https://api.github.com; UP=https://uploads.github.com
AUTH=(-H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28")
gh_get() { curl -fsS "${AUTH[@]}" "$API/$1"; }

expected="$(awk '{print $1}' "$BASE/rova_catalogue_sprint2.dump.sha256")"
[[ "$(sha256sum "$DUMP" | awk '{print $1}')" == "$expected" ]] || { echo "local checksum mismatch" >&2; exit 2; }
vis="$(gh_get "repos/$REPO" | python3 -c 'import json,sys; print(json.load(sys.stdin)["visibility"])')"
[[ "$vis" == "private" ]] || { echo "$REPO is $vis, not private: refusing to upload" >&2; exit 4; }
echo "repository $REPO is private"

# Release by tag, including drafts (the tags endpoint does not return drafts).
rid="$(gh_get "repos/$REPO/releases?per_page=100" | TAG="$TAG" python3 -c '
import json, os, sys
r = [x for x in json.load(sys.stdin) if x["tag_name"] == os.environ["TAG"]]
print(r[0]["id"] if r else "")')"
if [[ -z "$rid" ]]; then
  rid="$(curl -fsS "${AUTH[@]}" -X POST "$API/repos/$REPO/releases" \
    -d "{\"tag_name\":\"$TAG\",\"name\":\"Venue catalogue baseline 2026-12-26\",\"draft\":true}" |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')"
fi
echo "release id $rid"

upload() {  # replaces an existing asset of the same name
  local f="$1" name; name="$(basename "$f")"
  local old; old="$(gh_get "repos/$REPO/releases/$rid/assets?per_page=100" | NAME="$name" python3 -c '
import json, os, sys
print(next((str(a["id"]) for a in json.load(sys.stdin) if a["name"] == os.environ["NAME"]), ""))')"
  [[ -n "$old" ]] && curl -fsS "${AUTH[@]}" -X DELETE "$API/repos/$REPO/releases/assets/$old"
  curl -fsS "${AUTH[@]}" -H "Content-Type: application/octet-stream" --data-binary @"$f" \
    "$UP/repos/$REPO/releases/$rid/assets?name=$name" | python3 -c '
import json, sys; a = json.load(sys.stdin); print("uploaded", a["name"], a["size"], a["state"])'
}
for f in "$BASE/rova_catalogue_sprint2.dump.sha256" "$BASE/source_checksums.txt" "$BASE/verify_catalogue.sql" "$DUMP"; do
  upload "$f"
done

# Download the dump again and verify it.
aid="$(gh_get "repos/$REPO/releases/$rid/assets?per_page=100" | NAME="$(basename "$DUMP")" python3 -c '
import json, os, sys
print(next(str(a["id"]) for a in json.load(sys.stdin) if a["name"] == os.environ["NAME"]))')"
TMP="$(mktemp -d "$(dirname "$DUMP")/verify.XXXX")"; trap 'rm -rf "$TMP"' EXIT
curl -fsSL "${AUTH[@]}" -H "Accept: application/octet-stream" -o "$TMP/dump" "$API/repos/$REPO/releases/assets/$aid"
got="$(sha256sum "$TMP/dump" | awk '{print $1}')"
[[ "$got" == "$expected" ]] || { echo "remote copy checksum mismatch: $got" >&2; exit 5; }
echo "remote copy verified: $expected (release $rid, asset $aid)"

# Publish (still private: the repository is private). Creates the tag on the default branch.
curl -fsS "${AUTH[@]}" -X PATCH "$API/repos/$REPO/releases/$rid" \
  -d "{\"draft\":false,\"body\":\"Catalogue-only pg_dump (OpenStreetMap-derived, ODbL; no user, BestTime or credential data). Private. sha256 $expected. Restore: TirthC27/ROVA docs/backend/DATABASE_RESTORE.md\"}" |
  python3 -c 'import json,sys; r = json.load(sys.stdin); print("release", r["tag_name"], "draft", r["draft"], r["html_url"])'
