# Offline map and premium entitlement policy

## Free 2D maps

* `GET /maps/regions/{id}/manifest` returns signed URLs (1 h) for every asset: PMTiles archive, style JSON,
  glyphs and sprites, each with a size and SHA-256.
* Downloads are resumable with HTTP `Range`, which both the local backend and S3/R2 support. If a URL expires
  mid-download, fetch a new manifest and resume at the same byte offset.
* Verify the SHA-256 after download. A mismatch means the file must be discarded.
* Once verified, the 2D package works fully offline. MapLibre reads it with `pmtiles://` and makes no server or
  tile requests. There is no expiry for free packages.
* Updates: compare `version` in `GET /maps/regions` with the stored package and offer an update. The old
  package keeps working until it is replaced.

## Plus (3D terrain, Hidden Gems cache, predictions cache)

* `GET /entitlements` returns `offline_proof`, an EdDSA (Ed25519) JWT with these claims:
  `iss=rova`, `aud=rova-android-offline`, `sub=<user id>`, `tier=plus`, `features[]`, `iat`, and
  `exp = min(now + 7 days, end of current Plus access)`.
* Android verifies it offline against `GET /entitlements/keys` (JWKS, cached), checks `sub` equals the signed-in
  user, and checks `exp`, using the device clock with ±5 min leeway.
* While the proof is valid, downloaded terrain packages and cached Plus content may be displayed offline.
* After `exp`, Plus-only offline content is hidden until the app is online and refreshes `/entitlements`.
  The files are kept so no re-download is needed. Free 2D maps are unaffected.
* The proof only affects the offline UI. Every online Plus API request is authorized server-side.
* Refresh the proof whenever the app is online and the proof is more than 24 h old.

## Routing

Map packages contain no routing graph, and the API advertises `offline_routing: false`. The
"navigation action" hands off to an installed navigation app via the `geo:` URI in destination details.
ROVA does not claim offline turn-by-turn routing.
