# Security exceptions

Every accepted exception names the advisory, why ROVA is not exposed, the compensating control, and when it
is removed. CI (`.github/workflows/backend.yml`, dependency audit) ignores only the IDs listed here.

| Advisory | Package | Status of upstream fix | Why ROVA is not exposed | Compensating control | Remove when |
|---|---|---|---|---|---|
| CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 (medium): `ImageMath` integer divide/modulo of INT32_MIN by -1 raises SIGFPE; a mode-I image can come from a crafted TIFF | Pillow 13.0.0 | No patched release (13.0.0 is the latest release, checked 2026-12-25; GitHub advisory lists "first patched: none") | ROVA never calls `ImageMath`. Pillow decodes only JPEG/PNG/WebP uploads and JPEG photo-book pages | `Image.open(..., formats=[...])` restricts decoders, so TIFF is never parsed (`app/domains/media/service.py`, `app/domains/creators/catalogue.py`); tests in `backend/tests/test_image_decoders.py` | A fixed Pillow release exists: upgrade, drop `--ignore-vuln CVE-2026-137940` from the workflow, delete this row |
