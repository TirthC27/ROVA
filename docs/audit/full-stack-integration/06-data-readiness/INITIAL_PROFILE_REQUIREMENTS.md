# Initial profile requirements (Agent F)

Snapshot `21b66d1`. The planned ~100 initial profiles cannot be represented or shown with the current product. This file states what exists, what each option would require, and the rules any option must keep. It does not choose an option: that is a product-owner decision (FINDING-2008, FINDING-1015, FINDING-1502).

## 1. What a profile is today

| Item | State | Evidence |
|---|---|---|
| Account fields | `id`, `display_name` (60), `status`, `market`, `onboarding_completed_at`, timestamps | TEST-3007; `backend/app/domains/users/models.py:29-43` |
| Sign-in | Google only in live; demo identities refused in live | FINDING-1502; `core/mode.py:20-27` |
| Account without identity | Insertable at database level (TEST-3007: 0 identities); cannot sign in | TEST-3007 |
| Account type (user, editorial, demo) | None | FINDING-1502 |
| Handle, bio, avatar, interests, home region | None (travel theme beach or mountain only) | FINDING-1502 |
| Public profile endpoint or screen | None | FINDING-508, 1015 |
| Where another user's identity is shown | Local Awareness author `display_name` only. Community footprints are anonymous ("Anonymous traveller", `feature/footprints/src/main/res/values/strings.xml:18`) | TEST-3003 |
| Profile photo | No media purpose for avatars (`media/router.py:32`) | |

## 2. Options and their requirements

| Option | What users see | Schema and API | Android | Moderation and privacy | Fits current approved scope? |
|---|---|---|---|---|---|
| (a) No seeded profiles; editorial destination content only | Imagery and descriptions, labelled with their sources | None | None | None new | Yes |
| (b) A small number of editorial accounts (for example one "ROVA Editorial" author per region) for labelled tips | Tips with an editorial author label | Account type; content provenance; validity rule for editorial tips; seed command | Render the editorial label wherever an author is shown | Editorial owner accountable for each item | Partly: tips exist, the label does not |
| (c) ~100 public contributor profiles with posts | Profiles, posts, images | New profile fields, post entity, multiple images, possibly follows and comments, public profile API | New screens | Public profile privacy, reporting, moderation staffing | No (not in `ROVA_UI/KIRO_LOCAL.md`); new scope |

Count guidance: option (b) needs one editorial account per editorial voice, not 100. Nothing in the app's displays grows with the number of profiles (section 5 of `SEEDING_READINESS_AUDIT.md`).

## 3. Rules that apply to every option

- An editorial or demonstration account is never presented as a traveller. Its type is stored and shown.
- Editorial accounts never save places, react, vote, flag, record footprints or crowd data, earn points or appear in counts used for community signal (cohort of 3).
- Real contributor profiles are created only by real people signing in.
- Demo accounts ("(demo)" names, `provider = 'demo'`) stay in demo databases; live startup refuses them (`core/mode.py:39-48`).
- Account deletion cascades remove an editorial account's content; Workflow 2 must decide whether editorial content is owned by an account or by a data source to avoid accidental loss.

## 4. Minimum fields if option (b) or (c) is approved

| Field | Option (b) | Option (c) |
|---|---|---|
| `account_type` (`user`, `editorial`, `demo`) | Required | Required |
| Public display name | Existing `display_name` | Existing |
| Provenance (`source_id`, `source_ref`) for seeded rows | Required | Required |
| Handle, bio, avatar, interests | Not needed | Required, with avatar storage and moderation |
| Public profile endpoint | Not needed | Required, with privacy review (Agent I) |
