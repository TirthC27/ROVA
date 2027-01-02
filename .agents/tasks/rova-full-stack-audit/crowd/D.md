# Crowd evidence seen by Agent D (for G)

Static reading, snapshot 21b66d1. Not verified against runtime.

- Quiet Nearby labels "quieter" only for `VERIFIED_QUIETER` with usable current evidence; expired evidence downgrades to unverified (`QuietNearbyViewModel.kt:75-79,451-458`).
- Destination crowd shows "unavailable", not low, without usable evidence (`DestinationViewModel.kt:42-52`).
- Crowd predictions need MIN_TRAIN_WEEKS = 6 and hold-out validation (`backend/app/domains/crowds/engine.py:363-426`); see FINDING-2001.
- Onboarding promises "live crowd insights" (`feature/onboarding/.../strings.xml:6`). G should check what a user sees at launch without provider or contributor data.
- Quiet Nearby hero and alternatives show no open/closed state; hours appear only in the destination information dialog. G should check closed-venue recommendation.
- Crowd alerts have no push delivery (FINDING-2007).
