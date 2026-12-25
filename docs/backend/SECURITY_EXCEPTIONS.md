# Security exceptions

Every accepted exception names the advisory, why ROVA is not exposed, the compensating control, and when it
is removed. CI (`.github/workflows/backend.yml`, dependency audit) ignores only the IDs listed here.

| Advisory | Package | Status of upstream fix | Why ROVA is not exposed | Compensating control | Remove when |
|---|---|---|---|---|---|
| CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 (medium): `ImageMath` integer divide/modulo of INT32_MIN by -1 raises SIGFPE; a mode-I image can come from a crafted TIFF | Pillow 13.0.0 | No patched release (re-checked 2026-12-25: PyPI latest is 13.0.0; GitHub advisory range `<= 13.0.0`, first patched version none, not withdrawn) | ROVA never calls `ImageMath` (or `ImageMath.lambda_eval`/`unsafe_eval`). Pillow is a direct dependency only (no other package depends on it) and decodes only JPEG/PNG/WebP uploads and JPEG photo-book pages | Every `Image.open` passes `formats=[...]`, so TIFF and other decoders never run (`app/domains/media/service.py` probe and pixel decode, `app/domains/creators/catalogue.py`); tests in `backend/tests/test_image_decoders.py` | See [Removing the CVE-2026-137940 exception](#removing-the-cve-2026-137940-exception) |

## CVE-2026-137940: verification (2026-12-25)

| Check | Result |
|---|---|
| Upstream fix | `https://pypi.org/pypi/pillow/json`: latest 13.0.0. `gh api /advisories/GHSA-rr9w-vmjp-9cg9`: vulnerable `<= 13.0.0`, `first_patched_version` null, `withdrawn_at` null |
| Audit without the ignore | `pip-audit` on `uv export --frozen`: 1 known vulnerability, `pillow 13.0.0 CVE-2026-137940`, no fix version |
| Audit as CI runs it | `--ignore-vuln CVE-2026-137940`: "No known vulnerabilities found, 1 ignored". No other advisory is ignored |
| Reachability | `grep` over `backend/app` and `backend/scripts`: no `ImageMath`; three `Image.open` calls, all with `formats=`. `uv tree --invert --package pillow`: only `rova-backend` depends on Pillow |
| Gap fixed | The upload pixel decode in `process_image` re-opened the bytes **without** `formats=` after the restricted probe, so a polyglot file could have been sniffed as another format on the second open. It now opens with the probed format only (`formats=[fmt]`) |
| Tests | `tests/test_image_decoders.py`: TIFF (mode I), BMP and GIF uploads rejected with 415; JPEG, PNG, WebP accepted and re-encoded; photo books accept only JPEG; every `Image.open` in `process_image` receives an allow-listed `formats` and the pixel decode uses only the probed format |

## Removing the CVE-2026-137940 exception

Remove the ignore as soon as **any** of these is true, in the same pull request:

1. A Pillow release fixes the advisory (the GitHub advisory or PyPI shows a patched version). Upgrade Pillow in
   `backend/pyproject.toml` and `uv.lock`, run the backend tests, then remove the ignore.
2. The advisory is withdrawn, or `pip-audit` no longer reports it for the locked version.
3. Pillow is removed from the backend.

The exception must also be re-assessed (and the ignore removed unless the new code is covered by the same
controls) when any of these happens:

* code calls `ImageMath` or accepts an image format outside JPEG/PNG/WebP (for example TIFF or JPEG 2000);
* an `Image.open` call is added without `formats=`;
* another dependency starts depending on Pillow (`uv tree --invert --package pillow`).

To remove it: delete `--ignore-vuln CVE-2026-137940` and its comment from `.github/workflows/backend.yml`, delete
the table row and these sections, and confirm the CI dependency audit reports "No known vulnerabilities found"
with nothing ignored. Keep the `formats=` restrictions: they limit decoders regardless of this advisory.
